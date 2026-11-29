import re
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from db import get_db
from test_admin import AdminChecks


class SlotSetup:
    upgrade = False
    use_day3_schema = False
    initialize = AdminChecks.initialize
    post = AdminChecks.post
    login = AdminChecks.login
    course = AdminChecks.course
    exam = AdminChecks.exam
    exam_values = AdminChecks.exam_values
    exam_row = AdminChecks.exam_row

    def setUp(self):
        if self.use_day3_schema:
            fixture = Path(__file__).parent / 'fixtures' / 'day3_schema.sql'
            with patch('flask.Flask.open_resource', side_effect=lambda name: fixture.open('rb')):
                AdminChecks.setUp(self)
        else:
            AdminChecks.setUp(self)
        clock = patch('examiner.now_ist', return_value='2035-01-02T09:00')
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.admin_client = self.client
        self.course_id = self.course()
        self.exam_id = self.exam(self.course_id)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE users SET status = 'Approved' WHERE email = 'examiner@example.test'")
                self.owner = db.execute("SELECT id FROM users WHERE email = 'examiner@example.test'").fetchone()[0]
                self.other = db.execute(
                    'INSERT INTO users (name, email, password_hash, role, status) '
                    "SELECT 'Other Examiner', 'other@example.test', password_hash, 'Examiner', 'Approved' "
                    'FROM users WHERE id = ?', (self.owner,),
                ).lastrowid
        self.set_phase('Slot Creation')
        self.assertEqual(self.post(f'/admin/exams/{self.exam_id}/assign', {'examiner_id': self.owner}).status_code, 302)
        self.client = self.app.test_client()
        self.login('examiner@example.test')

    def set_phase(self, phase):
        previous, self.client = self.client, self.admin_client
        try:
            self.assertEqual(self.post(f'/admin/exams/{self.exam_id}/phase', {'phase': phase}).status_code, 302)
        finally:
            self.client = previous

    def create(self, exam_id=None, **values):
        fields = {'start_at': '2035-01-04T09:00', 'end_at': '', 'capacity': '2', **values}
        return self.post(f'/examiner/exams/{exam_id or self.exam_id}/slots/new', fields)

    def rows(self):
        with self.app.app_context():
            return [dict(row) for row in get_db().execute('SELECT * FROM slots ORDER BY id')]

    def create_slot(self):
        self.assertEqual(self.create().status_code, 302)
        return self.rows()[0]['id']


class SlotTests(SlotSetup, unittest.TestCase):
    def test_create_default_duration_and_read_day4_pages(self):
        path = f'/examiner/exams/{self.exam_id}/slots/new'
        self.assertIn(path.encode(), self.client.get('/examiner/dashboard').data)
        self.assertIn(b'30 minutes', self.client.get(path).data)
        self.assertIn(b'No slots yet', self.client.get('/examiner/slots').data)
        self.assertIn(b'No slots have been created', self.admin_client.get('/admin/slots').data)
        slot_id = self.create_slot()
        slot = self.rows()[0]
        self.assertEqual((slot['start_at'], slot['end_at'], slot['capacity'], slot['status']),
                         ('2035-01-04T09:00', '2035-01-04T09:30', 2, 'Scheduled'))
        self.assertIn(b'2035-01-04 09:30', self.client.get('/examiner/slots').data)
        self.assertIn(b'Student booking is not available yet', self.client.get(f'/examiner/slots/{slot_id}/roster').data)
        self.assertIn(b'DBMS Practical', self.admin_client.get('/admin/slots').data)
        self.assertIn(b'<th scope="row">Slots</th><td>1</td>', self.admin_client.get('/admin/dashboard').data)

    def test_creation_phase_window_and_assignment(self):
        self.set_phase('Draft')
        self.assertEqual(self.create().status_code, 403)
        self.set_phase('Slot Creation')
        for now in ('2035-01-02T08:59', '2035-01-03T09:00', '2035-01-03T09:01'):
            with self.subTest(now=now):
                self.clock.return_value = now
                self.assertEqual(self.create().status_code, 403)
        self.clock.return_value = '2035-01-02T09:00'
        self.login('other@example.test')
        self.assertEqual(self.create().status_code, 404)
        self.assertEqual(self.rows(), [])

    def test_invalid_dates_capacity_and_booking_deadline(self):
        invalid = (
            {'start_at': ''}, {'start_at': '2035-02-30T09:00'},
            {'start_at': '2035-01-04T09:00+05:30'}, {'start_at': '2035-01-04T08:59'},
            {'end_at': '2035-01-04T09:00'}, {'end_at': '2035-01-04T08:59'},
            {'end_at': 'invalid'}, {'start_at': '9999-12-31T23:55'},
            {'capacity': '0'}, {'capacity': '1.5'}, {'capacity': '10001'},
        )
        for values in invalid:
            with self.subTest(values=values):
                self.assertEqual(self.create(**values).status_code, 400)
        self.assertEqual(self.rows(), [])

    def test_overlap_across_exams_back_to_back_and_other_examiner(self):
        self.create_slot()
        self.client = self.admin_client
        second_exam = self.exam(self.course_id)
        self.post(f'/admin/exams/{second_exam}/phase', {'phase': 'Slot Creation'})
        self.post(f'/admin/exams/{second_exam}/assign', {'examiner_id': self.owner})
        self.post(f'/admin/exams/{self.exam_id}/assign', {'examiner_id': self.other})
        self.client = self.app.test_client()
        self.login('examiner@example.test')
        self.assertIn(b'overlaps', self.create(second_exam, start_at='2035-01-04T09:29').data)
        self.assertEqual(self.create(second_exam, start_at='2035-01-04T09:30').status_code, 302)
        slot_id = self.rows()[1]['id']
        self.assertEqual(self.post(f'/examiner/slots/{slot_id}/edit', {
            'start_at': '2035-01-04T09:15', 'end_at': '2035-01-04T10:00', 'capacity': '2',
        }).status_code, 400)
        self.login('other@example.test')
        self.assertEqual(self.create().status_code, 302)
        self.assertEqual(len(self.rows()), 3)

    def test_edit_remove_before_booking_and_lock_at_start(self):
        slot_id = self.create_slot()
        path = f'/examiner/slots/{slot_id}'
        self.set_phase('Closed')
        self.clock.return_value = '2035-01-03T08:59'
        self.assertIn(b'Edit slot', self.client.get(path + '/edit').data)
        update = {'start_at': '2035-01-04T09:00', 'end_at': '2035-01-04T09:45', 'capacity': '5'}
        self.assertEqual(self.post(path + '/edit', update).status_code, 302)
        self.assertEqual(self.rows()[0]['capacity'], 5)
        self.assertEqual(self.rows()[0]['end_at'], '2035-01-04T09:45')
        self.clock.return_value = '2035-01-03T09:00'
        self.assertEqual(self.client.get(path + '/edit').status_code, 403)
        self.assertEqual(self.post(path + '/edit', update).status_code, 403)
        self.assertEqual(self.post(path + '/remove').status_code, 403)
        self.assertNotIn((path + '/edit').encode(), self.client.get('/examiner/slots').data)
        self.clock.return_value = '2035-01-03T08:59'
        self.assertEqual(self.post(path + '/remove').status_code, 302)
        self.assertEqual(self.rows(), [])

    def test_other_examiner_cannot_list_read_edit_or_remove_slot(self):
        slot_id = self.create_slot()
        self.login('other@example.test')
        path = f'/examiner/slots/{slot_id}'
        self.assertIn(b'No slots yet', self.client.get('/examiner/slots').data)
        for action in ('roster', 'edit'):
            self.assertEqual(self.client.get(f'{path}/{action}').status_code, 404)
        for action in ('edit', 'remove'):
            self.assertEqual(self.post(f'{path}/{action}').status_code, 404)
        self.assertEqual(len(self.rows()), 1)

    def test_role_status_and_csrf_guards(self):
        slot_id = self.create_slot()
        new = f'/examiner/exams/{self.exam_id}/slots/new'
        paths = ['/examiner/slots', new, f'/examiner/slots/{slot_id}/roster', f'/examiner/slots/{slot_id}/edit']
        self.assertEqual(self.client.get('/admin/slots').status_code, 403)
        for path in (new, f'/examiner/slots/{slot_id}/edit', f'/examiner/slots/{slot_id}/remove'):
            self.assertEqual(self.client.post(path).status_code, 400)
        for path in paths:
            self.assertEqual(self.admin_client.get(path).status_code, 403)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE users SET status = 'Inactive' WHERE id = ?", (self.owner,))
                db.execute("UPDATE users SET status = 'Pending' WHERE id = ?", (self.other,))
        for path in paths:
            self.assertEqual(self.client.get(path).status_code, 403)
        self.login('other@example.test')
        self.assertEqual(self.create().status_code, 403)
        self.login('student@example.test')
        self.assertEqual(self.create().status_code, 403)

    def test_referenced_slot_survives_remove_and_archival(self):
        slot_id = self.create_slot()
        with self.app.app_context():
            db = get_db()
            with db:
                # Stand-in for a later history FK. Day 4 creates no bookings.
                db.execute('CREATE TABLE slot_history (slot_id INTEGER REFERENCES slots(id) ON DELETE RESTRICT)')
                db.execute('INSERT INTO slot_history VALUES (?)', (slot_id,))
        self.assertIn(b'referenced by history', self.post(f'/examiner/slots/{slot_id}/remove').data)
        examiner_client, self.client = self.client, self.admin_client
        self.assertEqual(self.post(f'/admin/exams/{self.exam_id}/remove').status_code, 302)
        self.assertIn(b'Archived exam', self.client.get('/admin/slots').data)
        self.client = examiner_client
        self.assertEqual(self.create().status_code, 403)
        self.assertEqual(self.post(f'/examiner/slots/{slot_id}/remove').status_code, 403)
        self.assertEqual(self.client.get(f'/examiner/slots/{slot_id}/roster').status_code, 200)
        self.assertEqual(len(self.rows()), 1)

    def test_admin_cannot_move_deadline_past_saved_slot(self):
        self.create_slot()
        self.client = self.admin_client
        path = f'/admin/exams/{self.exam_id}/edit'
        response = self.post(path, self.exam_values(self.course_id, booking_end='2035-01-04T09:01'))
        self.assertEqual(response.status_code, 400)
        self.assertIn(b'start of an existing slot', response.data)
        self.assertEqual(self.exam_row(self.exam_id)['booking_end'], '2035-01-04T09:00')
        self.assertEqual(self.post(path, self.exam_values(self.course_id, booking_end='2035-01-04T08:59')).status_code, 302)

    def test_concurrent_overlapping_creates_save_only_one(self):
        path = f'/examiner/exams/{self.exam_id}/slots/new'
        clients = [self.client, self.app.test_client()]
        self.client = clients[1]
        self.login('examiner@example.test')
        requests = []
        for client in clients:
            page = client.get(path).data
            token = re.search(rb'name="csrf_token" value="([^"]+)"', page).group(1).decode()
            requests.append((client, token))

        def submit(client_and_token):
            client, token = client_and_token
            return client.post(path, data={'start_at': '2035-01-04T09:00', 'capacity': '1', 'csrf_token': token}).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(submit, requests), [302, 400])
        self.assertEqual(len(self.rows()), 1)


class SlotUpgradeTests(SlotSetup, unittest.TestCase):
    use_day3_schema = True

    def test_upgrade_from_day3_preserves_assignments_and_rubrics_then_adds_slots(self):
        with self.app.app_context():
            db = get_db()
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name = 'slots'").fetchone())
            with db:
                db.execute('INSERT INTO rubrics (exam_id, name, maximum_marks) VALUES (?, ?, ?)', (self.exam_id, 'Query', 15))
            tables = ('users', 'courses', 'exams', 'examiner_assignments', 'rubrics')
            before = {table: db.execute(f'SELECT * FROM {table}').fetchall() for table in tables}
        self.initialize()
        self.initialize()
        with self.app.app_context():
            db = get_db()
            self.assertEqual(before, {table: db.execute(f'SELECT * FROM {table}').fetchall() for table in tables})
        self.create_slot()
        self.initialize()
        self.assertEqual(len(self.rows()), 1)
