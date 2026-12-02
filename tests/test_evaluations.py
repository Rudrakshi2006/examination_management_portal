import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from db import get_db
from test_bookings import BookingSetup


class EvaluationSetup(BookingSetup):
    use_day6_schema = False

    def setUp(self):
        if self.use_day6_schema:
            fixture = Path(__file__).parent / 'fixtures' / 'day6_schema.sql'
            with patch('flask.Flask.open_resource', side_effect=lambda name: fixture.open('rb')):
                super().setUp()
        else:
            super().setUp()
        self.assertEqual(self.book().status_code, 302)
        self.booking_id = self.booking_rows()[0]['id']
        self.clock.return_value = '2035-01-04T09:30'
        with self.app.app_context():
            db = get_db()
            with db:
                self.criteria = [db.execute(
                    'INSERT INTO rubrics (exam_id, name, maximum_marks) VALUES (?, ?, ?)',
                    (self.exam_id, name, maximum),
                ).lastrowid for name, maximum in [('Query Correctness', 15), ('Execution', 10), ('Explanation', 5)]]

    def post_as(self, client, path, values=None):
        previous, self.client = self.client, client
        try:
            return self.post(path, values)
        finally:
            self.client = previous

    def evaluation_url(self, booking_id):
        return f'/examiner/bookings/{booking_id}/evaluate'

    def submit(self, *, client=None, booking_id=None, fields=None):
        if fields is None:
            fields = {f'score_{rubric_id}': value for rubric_id, value in zip(self.criteria, ('13', '8', '4'))}
            fields['remarks'] = '  Correct joins and clear explanation.  '
            fields['total'] = '30'  # The server derives the total.
        return self.post_as(client or self.examiner_client, self.evaluation_url(booking_id or self.booking_id), fields)

    def publish(self, now='2035-01-04T10:00'):
        with patch('admin.now_ist', return_value=now):
            return self.post_as(self.admin_client, f'/admin/exams/{self.exam_id}/publish')

    def saved_evaluations(self):
        with self.app.app_context():
            return get_db().execute('SELECT * FROM evaluations ORDER BY id').fetchall()

    def saved_scores(self):
        with self.app.app_context():
            return get_db().execute('SELECT * FROM evaluation_scores ORDER BY evaluation_id, rubric_id').fetchall()


class EvaluationTests(EvaluationSetup, unittest.TestCase):
    def test_25_of_30_completed_and_visible_only_after_publication(self):
        roster_url = f'/examiner/slots/{self.slot_id}/roster'
        self.assertIn(self.evaluation_url(self.booking_id).encode(), self.examiner_client.get(roster_url).data)
        form = self.examiner_client.get(self.evaluation_url(self.booking_id))
        self.assertEqual(form.status_code, 200)
        self.assertEqual(len(form.data.split(b'name="score_')), 4)
        response = self.submit()
        self.assertEqual((response.status_code, response.location), (302, roster_url))
        saved = self.saved_evaluations()[0]
        self.assertEqual((saved['total'], saved['remarks'], saved['examiner_id'], saved['submitted_at']),
                         (25, 'Correct joins and clear explanation.', self.owner, '2035-01-04T09:30'))
        self.assertEqual([row['marks'] for row in self.saved_scores()], [13, 8, 4])
        self.assertEqual(self.booking_rows()[0]['status'], 'Completed')
        self.assertEqual(self.rows()[0]['status'], 'Closed')
        event = self.event_rows()[-1]
        self.assertEqual((event['booking_id'], event['actor_id'], event['action'], event['created_at']),
                         (self.booking_id, self.owner, 'Completed', '2035-01-04T09:30'))
        self.assertIn(b'Submitted', self.examiner_client.get(roster_url).data)
        result_url = f'/student/results/{self.booking_id}'
        self.assertIn(b'No published results', self.client.get('/student/results').data)
        self.assertEqual(self.client.get(result_url).status_code, 404)
        self.assertNotIn(b'Correct joins', self.client.get('/student/history').data)
        self.set_phase('Closed')
        with patch('admin.now_ist', return_value='2035-01-04T10:00'):
            self.assertIn(b'Publish results', self.admin_client.get(f'/admin/exams/{self.exam_id}').data)
        self.assertEqual(self.publish().status_code, 302)
        exam = self.exam_row(self.exam_id)
        self.assertEqual((exam['phase'], exam['published_at']), ('Completed', '2035-01-04T10:00'))
        self.assertEqual(self.rows()[1]['status'], 'Closed')  # The elapsed empty slot closes at publication.
        self.assertIn(result_url.encode(), self.client.get('/student/results').data)
        result = self.client.get(result_url).data
        for text in (b'Total: 25 / 30', b'Query Correctness', b'<td>13</td><td>15</td>', b'<td>8</td><td>10</td>',
                     b'<td>4</td><td>5</td>', b'Correct joins and clear explanation.'):
            self.assertIn(text, result)
        self.assertEqual(self.second_client.get(result_url).status_code, 404)
        self.assertIn(b'No published results', self.second_client.get('/student/results').data)
        self.assertEqual(self.post_as(self.admin_client, f'/admin/exams/{self.exam_id}/remove').status_code, 302)
        self.assertEqual(self.client.get(result_url).status_code, 200)

    def test_invalid_missing_duplicate_and_extra_scores_do_not_write(self):
        first, second, third = [f'score_{rubric_id}' for rubric_id in self.criteria]
        valid = {first: '13', second: '8', third: '4'}
        for fields in ({second: '8', third: '4'}, {**valid, first: '16'}, {**valid, first: '-1'},
                       {**valid, first: '1.5'}, {**valid, first: 'abc'}, {**valid, first: ['13', '12']},
                       {**valid, 'score_9999': '1'}, {**valid, 'remarks': 'x' * 2001}):
            with self.subTest(fields=tuple(fields)):
                self.assertEqual(self.submit(fields=fields).status_code, 400)
        self.assertEqual(self.saved_evaluations(), [])
        self.assertEqual(self.saved_scores(), [])
        self.assertEqual(self.booking_rows()[0]['status'], 'Booked')
        self.assertEqual(len(self.event_rows()), 1)

    def test_zero_and_exact_maxima_accepted_duplicate_submission_rejected(self):
        scores = {f'score_{rubric_id}': marks for rubric_id, marks in zip(self.criteria, (0, 10, 5))}
        self.assertEqual(self.submit(fields=scores).status_code, 302)
        self.assertEqual(self.submit().status_code, 400)
        self.assertEqual(self.examiner_client.get(self.evaluation_url(self.booking_id)).status_code, 400)
        self.assertEqual(len(self.saved_evaluations()), 1)
        self.assertEqual(self.saved_evaluations()[0]['total'], 15)
        self.assertEqual([row['marks'] for row in self.saved_scores()], [0, 10, 5])
        self.assertEqual([row['action'] for row in self.event_rows()], ['Booked', 'Completed'])

    def test_wrong_examiner_and_before_end_denied_on_get_and_post(self):
        evaluation = self.evaluation_url(self.booking_id)
        self.clock.return_value = '2035-01-04T09:29'
        self.assertNotIn(evaluation.encode(), self.examiner_client.get(f'/examiner/slots/{self.slot_id}/roster').data)
        self.assertEqual(self.examiner_client.get(evaluation).status_code, 400)
        self.assertEqual(self.submit().status_code, 400)
        self.clock.return_value = '2035-01-04T09:30'
        self.assertEqual(self.post_as(self.admin_client, f'/admin/exams/{self.exam_id}/assign', {'examiner_id': self.other}).status_code, 302)
        previous, self.client = self.client, self.app.test_client()
        self.login('other@example.test')
        other_client, self.client = self.client, previous
        self.assertEqual(other_client.get(evaluation).status_code, 404)
        self.assertEqual(self.submit(client=other_client).status_code, 404)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE users SET status = 'Inactive' WHERE id = ?", (self.owner,))
        self.assertEqual(self.examiner_client.get(evaluation).status_code, 403)
        self.assertEqual(self.submit().status_code, 403)
        self.assertEqual(self.saved_evaluations(), [])

    def test_rubric_maxima_must_match_exam_maximum(self):
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute('UPDATE rubrics SET maximum_marks = 4 WHERE id = ?', (self.criteria[2],))
        self.assertEqual(self.examiner_client.get(self.evaluation_url(self.booking_id)).status_code, 400)
        response = self.submit()
        self.assertEqual(response.status_code, 400)
        self.assertIn(b'must sum to the exam maximum', response.data)
        self.assertEqual(self.booking_rows()[0]['status'], 'Booked')
        self.assertEqual(self.saved_evaluations(), [])

    def test_rubric_and_maximum_frozen_after_first_evaluation(self):
        self.assertEqual(self.submit().status_code, 302)
        exam_url = f'/admin/exams/{self.exam_id}'
        path = f'{exam_url}/rubrics'
        page = self.admin_client.get(exam_url).data
        self.assertIn(b'locked after the first evaluation', page)
        self.assertNotIn(b'Add criterion', page)
        for action in (f'{path}/new', f'{path}/{self.criteria[0]}/edit'):
            self.assertEqual(self.admin_client.get(action).status_code, 400)
            self.assertEqual(self.post_as(self.admin_client, action, {'name': 'Changed', 'maximum_marks': '15'}).status_code, 400)
        self.assertEqual(self.post_as(self.admin_client, f'{path}/{self.criteria[0]}/delete').status_code, 400)
        edit = f'{exam_url}/edit'
        self.assertIn(b'readonly', self.admin_client.get(edit).data)
        self.assertEqual(self.post_as(self.admin_client, edit, self.exam_values(self.course_id, maximum_marks='40')).status_code, 400)
        self.assertEqual(self.exam_row(self.exam_id)['maximum_marks'], 30)
        self.assertEqual(self.post_as(self.admin_client, edit, self.exam_values(self.course_id, name='Renamed Practical')).status_code, 302)
        self.assertEqual(self.saved_evaluations()[0]['total'], 25)
        self.assertEqual([row['marks'] for row in self.saved_scores()], [13, 8, 4])

    def test_early_wrong_phase_pending_and_repeat_publication_rejected(self):
        self.assertEqual(self.publish().status_code, 400)  # Booking Open after its deadline.
        self.set_phase('Closed')
        self.assertEqual(self.publish('2035-01-04T08:59').status_code, 400)
        response = self.publish()
        self.assertEqual(response.status_code, 400)
        self.assertIn(b'must be evaluated', response.data)
        self.assertIsNone(self.exam_row(self.exam_id)['published_at'])
        self.assertEqual(self.submit().status_code, 302)
        self.assertEqual(self.publish().status_code, 302)
        self.assertEqual(self.publish('2035-01-04T10:01').status_code, 400)
        self.assertEqual(self.exam_row(self.exam_id)['published_at'], '2035-01-04T10:00')
        self.assertEqual(self.post_as(self.admin_client, f'/admin/exams/{self.exam_id}/phase', {'phase': 'Booking Open'}).status_code, 400)
        self.assertEqual(self.exam_row(self.exam_id)['phase'], 'Completed')

    def test_completion_event_failure_rolls_back_evaluation_scores_and_booking(self):
        with self.app.app_context():
            db = get_db()
            db.executescript(
                "CREATE TRIGGER reject_test_completion BEFORE INSERT ON booking_events WHEN NEW.action = 'Completed' "
                "BEGIN SELECT RAISE(ABORT, 'test completion event failure'); END;"
            )
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'test completion event failure'):
            self.submit()
        self.assertEqual(self.saved_evaluations(), [])
        self.assertEqual(self.saved_scores(), [])
        self.assertEqual(self.booking_rows()[0]['status'], 'Booked')
        self.assertEqual(self.rows()[0]['status'], 'Scheduled')
        self.assertEqual([row['action'] for row in self.event_rows()], ['Booked'])

    def test_authorship_and_privacy_when_examiner_replaced_after_first_evaluation(self):
        self.assertEqual(self.cancel(self.booking_id).status_code, 302)
        self.assertEqual(self.book(self.second_slot_id).status_code, 302)
        first_booking_id = self.booking_rows()[-1]['id']
        self.assertEqual(self.post_as(self.second_client, f'/student/slots/{self.second_slot_id}/book').status_code, 302)
        second_booking_id = self.booking_rows()[-1]['id']
        self.clock.return_value = '2035-01-04T10:00'
        self.assertEqual(self.submit(booking_id=first_booking_id).status_code, 302)
        self.assertEqual(self.rows()[1]['status'], 'Scheduled')  # A second evaluation is pending.
        self.assertEqual(self.post_as(self.admin_client, f'/admin/exams/{self.exam_id}/assign', {'examiner_id': self.other}).status_code, 302)
        replace_url = f'/admin/slots/{self.second_slot_id}/replace-examiner'
        self.assertEqual(self.post_as(self.admin_client, replace_url, {'examiner_id': self.other}).status_code, 302)
        self.assertEqual(self.submit(booking_id=second_booking_id).status_code, 404)
        previous, self.client = self.client, self.app.test_client()
        self.login('other@example.test')
        replacement, self.client = self.client, previous
        second_scores = {f'score_{rubric_id}': marks for rubric_id, marks in zip(self.criteria, (10, 5, 5))}
        second_scores['remarks'] = 'Consider stronger examples.'
        self.assertEqual(self.submit(client=replacement, booking_id=second_booking_id, fields=second_scores).status_code, 302)
        self.assertEqual(self.rows()[1]['status'], 'Closed')
        self.assertEqual([row['examiner_id'] for row in self.saved_evaluations()], [self.owner, self.other])
        self.set_phase('Closed')
        self.assertEqual(self.publish().status_code, 302)
        first_url, second_url = f'/student/results/{first_booking_id}', f'/student/results/{second_booking_id}'
        first = self.client.get(first_url).data
        self.assertIn(b'Evaluated by Examiner', first)
        self.assertNotIn(b'Evaluated by Other Examiner', first)
        second = self.second_client.get(second_url).data
        self.assertIn(b'Evaluated by Other Examiner', second)
        self.assertNotIn(b'Correct joins', second)
        self.assertEqual(self.client.get(second_url).status_code, 404)
        self.assertEqual(self.second_client.get(first_url).status_code, 404)
        self.assertNotIn(second_url.encode(), self.client.get('/student/results').data)
        self.assertNotIn(first_url.encode(), self.second_client.get('/student/results').data)

    def test_role_csrf_and_mutation_guards(self):
        evaluation = self.evaluation_url(self.booking_id)
        publish_url = f'/admin/exams/{self.exam_id}/publish'
        self.assertEqual(self.client.get(evaluation).status_code, 403)
        self.assertEqual(self.post_as(self.admin_client, evaluation).status_code, 403)
        self.assertEqual(self.post_as(self.examiner_client, publish_url).status_code, 403)
        self.assertEqual(self.examiner_client.post(evaluation).status_code, 400)
        self.assertEqual(self.admin_client.post(publish_url).status_code, 400)
        self.assertEqual(self.admin_client.get(publish_url).status_code, 405)
        self.assertEqual(self.admin_client.get('/student/results').status_code, 403)
        self.assertEqual(self.examiner_client.get(f'/student/results/{self.booking_id}').status_code, 403)
        self.assertEqual(self.app.test_client().get('/student/results').location, '/auth/login')


class EvaluationUpgradeTests(EvaluationSetup, unittest.TestCase):
    use_day6_schema = True

    def test_populated_day6_upgrade_and_repeat_init(self):
        previous_tables = ('users', 'courses', 'exams', 'examiner_assignments', 'rubrics', 'slots', 'bookings', 'booking_events')

        def snapshot():
            with self.app.app_context():
                db = get_db()
                return {table: sorted(tuple(row) for row in db.execute(f'SELECT * FROM {table}')) for table in previous_tables}

        move = f'/admin/bookings/{self.booking_id}/reschedule'
        self.assertEqual(self.post_as(self.admin_client, move, {'slot_id': self.second_slot_id, 'reason': 'Day 6 room change'}).status_code, 302)
        with self.app.app_context():
            db = get_db()
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name IN ('evaluations', 'evaluation_scores')").fetchone())
        before = snapshot()
        self.initialize()
        self.assertEqual(snapshot(), before)
        self.clock.return_value = '2035-01-04T10:00'
        self.assertEqual(self.submit().status_code, 302)
        self.set_phase('Closed')
        self.assertEqual(self.publish().status_code, 302)
        self.assertIn(b'25 / 30', self.client.get('/student/results').data)
        self.initialize()
        self.assertEqual(self.saved_evaluations()[0]['total'], 25)
        self.assertEqual([row['action'] for row in self.event_rows()], ['Booked', 'Rescheduled', 'Completed'])
        self.assertEqual([row['marks'] for row in self.saved_scores()], [13, 8, 4])
        with self.app.app_context():
            self.assertEqual(get_db().execute('PRAGMA foreign_key_check').fetchall(), [])
