import sqlite3
import unittest
from unittest.mock import patch

from db import get_db
from scheduling import occupied_seats
from test_bookings import BookingSetup


class AdminOverrideTests(BookingSetup, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.book().status_code, 302)
        self.booking_id = self.booking_rows()[0]['id']
        self.detail_url = f'/admin/bookings/{self.booking_id}'
        self.move_url = f'{self.detail_url}/reschedule'
        self.replace_url = f'/admin/slots/{self.slot_id}/replace-examiner'

    def admin_post(self, path, fields=None):
        previous, self.client = self.client, self.admin_client
        try:
            return self.post(path, fields)
        finally:
            self.client = previous

    def move(self, target, reason='Room change'):
        return self.admin_post(self.move_url, {'slot_id': target, 'reason': reason})

    def replace(self, examiner_id):
        return self.admin_post(self.replace_url, {'examiner_id': examiner_id})

    def assign_replacement(self):
        response = self.admin_post(f'/admin/exams/{self.exam_id}/assign', {'examiner_id': self.other})
        self.assertEqual(response.status_code, 302)

    def counts(self):
        with self.app.app_context():
            return occupied_seats(self.slot_id), occupied_seats(self.second_slot_id)

    def test_search_by_name_and_id_keeps_historical_rows(self):
        self.assertEqual(self.cancel(self.booking_id).status_code, 302)
        previous, self.client = self.client, self.second_client
        self.assertEqual(self.book(self.second_slot_id).status_code, 302)
        self.client = previous
        second_id = self.booking_rows()[1]['id']
        self.assertEqual(self.admin_post(f'/admin/exams/{self.exam_id}/remove').status_code, 302)
        url = '/admin/bookings'
        page = self.admin_client.get(url).data
        for text in (b'Archived', b'Cancelled', b'Booked', b'DBMS Practical', b'2035-01-04 09:30', b'Examiner'):
            self.assertIn(text, page)
        by_name = self.admin_client.get(url, query_string={'q': 'sEcOnD stu'}).data
        self.assertIn(f'/admin/bookings/{second_id}'.encode(), by_name)
        self.assertNotIn(self.detail_url.encode(), by_name)
        by_id = self.admin_client.get(url, query_string={'q': str(self.booking_id)}).data
        self.assertIn(self.detail_url.encode(), by_id)
        self.assertNotIn(f'/admin/bookings/{second_id}'.encode(), by_id)
        self.assertIn(b'No bookings match', self.admin_client.get(url, query_string={'q': '%'}).data)
        detail = self.admin_client.get(self.detail_url).data
        self.assertIn(b'Booking history', detail)
        self.assertIn(b'Cancelled', detail)
        self.assertNotIn(b'Move booking', detail)

    def test_move_after_deadline_preserves_booking_id_and_records_reason(self):
        self.set_phase('Closed')
        # The booking deadline and original start have passed. The target is still in the future.
        with patch('admin.now_ist', return_value='2035-01-04T09:01'):
            detail = self.admin_client.get(self.detail_url).data
            self.assertIn(self.move_url.encode(), detail)
            self.assertIn(f'value="{self.second_slot_id}"'.encode(), detail)
            response = self.move(self.second_slot_id, '  Room change  ')
        self.assertEqual((response.status_code, response.location), (302, self.detail_url))
        self.assertEqual(self.counts(), (0, 1))
        self.assertEqual(len(self.booking_rows()), 1)
        booking = self.booking_rows()[0]
        self.assertEqual((booking['id'], booking['student_id'], booking['exam_id'], booking['slot_id'], booking['status']),
                         (self.booking_id, self.first_student, self.exam_id, self.second_slot_id, 'Booked'))
        event = self.event_rows()[-1]
        self.assertEqual((event['booking_id'], event['old_slot_id'], event['new_slot_id'], event['action'], event['reason'], event['created_at']),
                         (self.booking_id, self.slot_id, self.second_slot_id, 'Rescheduled', 'Room change', '2035-01-04T09:01'))
        with self.app.app_context():
            self.assertEqual(get_db().execute('SELECT role FROM users WHERE id = ?', (event['actor_id'],)).fetchone()['role'], 'Admin')
        detail = self.admin_client.get(self.detail_url).data
        self.assertIn(b'Rescheduled', detail)
        self.assertIn(b'Room change', detail)
        self.assertIn(b'2035-01-04 09:30', self.client.get('/student/schedule').data)
        self.assertIn(b'No students booked', self.examiner_client.get(f'/examiner/slots/{self.slot_id}/roster').data)
        self.assertIn(b'student@example.test', self.examiner_client.get(f'/examiner/slots/{self.second_slot_id}/roster').data)

    def test_full_target_leaves_bookings_events_and_seat_counts_intact(self):
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute('UPDATE slots SET capacity = 1 WHERE id = ?', (self.second_slot_id,))
        previous, self.client = self.client, self.second_client
        self.assertEqual(self.book(self.second_slot_id).status_code, 302)
        self.client = previous
        before = self.booking_rows(), self.event_rows(), self.counts()
        self.assertIn(b'No other eligible future slots', self.admin_client.get(self.detail_url).data)
        response = self.move(self.second_slot_id)
        self.assertEqual(response.status_code, 400)
        self.assertIn(b'The target slot is full', response.data)
        self.assertEqual((self.booking_rows(), self.event_rows(), self.counts()), before)

    def test_another_exam_same_slot_invalid_id_and_missing_reason_rejected(self):
        other_slot = self.create_slot_for_replacement('2035-01-04T10:00', '2035-01-04T10:30')
        before = self.booking_rows(), self.event_rows(), self.counts()
        for target, reason in ((other_slot, 'Different exam'), (self.slot_id, 'Same slot'),
                               (10**30, 'Invalid ID'), (self.second_slot_id, '   '),
                               (self.second_slot_id, 'x' * 501)):
            with self.subTest(target=target, reason_length=len(reason)):
                self.assertEqual(self.move(target, reason).status_code, 400)
        self.assertEqual((self.booking_rows(), self.event_rows(), self.counts()), before)

    def test_closed_elapsed_inactive_and_completed_options_rejected(self):
        with patch('admin.now_ist', return_value='2035-01-04T09:30'):
            self.assertEqual(self.move(self.second_slot_id).status_code, 400)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE slots SET status = 'Closed' WHERE id = ?", (self.second_slot_id,))
        self.assertEqual(self.move(self.second_slot_id).status_code, 400)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE slots SET status = 'Scheduled' WHERE id = ?", (self.second_slot_id,))
                db.execute("UPDATE users SET status = 'Inactive' WHERE id = ?", (self.owner,))
        self.assertEqual(self.move(self.second_slot_id).status_code, 400)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE users SET status = 'Approved' WHERE id = ?", (self.owner,))
                db.execute("UPDATE bookings SET status = 'Completed' WHERE id = ?", (self.booking_id,))
        self.assertEqual(self.move(self.second_slot_id).status_code, 400)
        self.assertNotIn(b'Move booking', self.admin_client.get(self.detail_url).data)
        self.assertEqual(self.booking_rows()[0]['slot_id'], self.slot_id)
        self.assertEqual(len(self.event_rows()), 1)

    def test_cancelled_and_archived_bookings_cannot_be_moved(self):
        self.assertEqual(self.admin_post(f'/admin/exams/{self.exam_id}/remove').status_code, 302)
        self.assertEqual(self.move(self.second_slot_id).status_code, 400)
        self.assertEqual(self.cancel(self.booking_id).status_code, 302)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute('UPDATE exams SET archived = 0 WHERE id = ?', (self.exam_id,))
        self.assertEqual(self.move(self.second_slot_id).status_code, 400)
        self.assertEqual(self.booking_rows()[0]['status'], 'Cancelled')
        self.assertEqual(self.booking_rows()[0]['slot_id'], self.slot_id)
        self.assertEqual([event['action'] for event in self.event_rows()], ['Booked', 'Cancelled'])

    def test_event_insert_failure_rolls_back_move_and_seat_changes(self):
        with self.app.app_context():
            db = get_db()
            db.executescript(
                "CREATE TRIGGER reject_test_move_event BEFORE INSERT ON booking_events WHEN NEW.action = 'Rescheduled' "
                "BEGIN SELECT RAISE(ABORT, 'test event write failure'); END;"
            )
        before = self.booking_rows(), self.event_rows(), self.counts()
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'test event write failure'):
            self.move(self.second_slot_id)
        self.assertEqual((self.booking_rows(), self.event_rows(), self.counts()), before)

    def create_slot_for_replacement(self, start_at, end_at):
        previous, self.client = self.client, self.admin_client
        try:
            exam_id = self.exam(self.course_id)
        finally:
            self.client = previous
        self.assertEqual(self.admin_post(f'/admin/exams/{exam_id}/assign', {'examiner_id': self.other}).status_code, 302)
        with self.app.app_context():
            db = get_db()
            with db:
                return db.execute(
                    'INSERT INTO slots (exam_id, examiner_id, start_at, end_at, capacity) VALUES (?, ?, ?, ?, 1)',
                    (exam_id, self.other, start_at, end_at),
                ).lastrowid

    def test_replacement_eligibility_checks_exam_assignment_and_approval(self):
        self.assertIn(b'No other approved examiner', self.admin_client.get(self.replace_url).data)
        for examiner_id in (self.other, self.owner, self.first_student, 10**30, 'unknown'):
            with self.subTest(examiner_id=examiner_id):
                self.assertEqual(self.replace(examiner_id).status_code, 400)
        self.assign_replacement()
        self.assertIn(b'Other Examiner', self.admin_client.get(self.replace_url).data)
        for status in ('Inactive', 'Pending'):
            with self.app.app_context():
                db = get_db()
                with db:
                    db.execute('UPDATE users SET status = ? WHERE id = ?', (status, self.other))
            self.assertEqual(self.replace(self.other).status_code, 400)
        self.assertEqual(self.rows()[0]['examiner_id'], self.owner)
        self.assertEqual(self.booking_rows()[0]['slot_id'], self.slot_id)

    def test_overlap_rejected_back_to_back_allowed_and_roster_follows_replacement(self):
        self.assign_replacement()
        conflict = self.create_slot_for_replacement('2035-01-04T09:29', '2035-01-04T10:00')
        before_slot = self.rows()[0]
        before_bookings = self.booking_rows()
        path = f'/examiner/slots/{self.slot_id}/roster'
        previous, self.client = self.client, self.app.test_client()
        self.login('other@example.test')
        replacement_client, self.client = self.client, previous
        self.assertEqual(replacement_client.get(path).status_code, 404)
        self.assertIn(b'student@example.test', self.examiner_client.get(path).data)
        self.assertIn(self.replace_url.encode(), self.admin_client.get('/admin/slots').data)
        response = self.replace(self.other)
        self.assertEqual(response.status_code, 400)
        self.assertIn(b'overlaps', response.data)
        self.assertEqual(self.rows()[0], before_slot)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE slots SET start_at = '2035-01-04T09:30' WHERE id = ?", (conflict,))
        self.assertEqual(self.replace(self.other).location, '/admin/slots')
        self.assertEqual(self.rows()[0], dict(before_slot, examiner_id=self.other))
        self.assertEqual(self.booking_rows(), before_bookings)
        self.assertEqual(self.counts(), (1, 0))
        self.assertEqual(self.examiner_client.get(path).status_code, 404)
        self.assertIn(b'student@example.test', replacement_client.get(path).data)
        self.assertIn(b'Other Examiner', self.client.get('/student/schedule').data)

    def test_role_csrf_and_id_guards(self):
        for path in ('/admin/bookings', self.detail_url, self.replace_url):
            self.assertEqual(self.client.get(path).status_code, 403)
            self.assertEqual(self.examiner_client.get(path).status_code, 403)
            self.assertEqual(self.app.test_client().get(path).location, '/auth/login')
        for path in (self.move_url, self.replace_url):
            self.assertEqual(self.post(path, {'slot_id': self.second_slot_id, 'reason': 'Test'}).status_code, 403)
            self.assertEqual(self.admin_client.post(path).status_code, 400)
        self.assertEqual(self.admin_client.get(self.move_url).status_code, 405)
        self.assertEqual(self.admin_client.get(f'/admin/bookings/{10**30}').status_code, 404)
        self.assertEqual(self.admin_client.get(f'/admin/slots/{10**30}/replace-examiner').status_code, 404)
