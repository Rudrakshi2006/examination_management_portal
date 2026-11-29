import re
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from db import get_db
from test_slots import SlotSetup


class BookingSetup(SlotSetup):
    use_day4_schema = False

    def setUp(self):
        if self.use_day4_schema:
            fixture = Path(__file__).parent / 'fixtures' / 'day4_schema.sql'
            with patch('flask.Flask.open_resource', side_effect=lambda name: fixture.open('rb')):
                super().setUp()
        else:
            super().setUp()
        self.examiner_client = self.client
        self.assertEqual(self.create(capacity='1').status_code, 302)
        self.assertEqual(self.create(start_at='2035-01-04T09:30').status_code, 302)
        self.slot_id, self.second_slot_id = [row['id'] for row in self.rows()]
        self.set_phase('Booking Open')
        clock = patch('student.now_ist', return_value='2035-01-03T09:00')
        self.student_clock = clock.start()
        self.addCleanup(clock.stop)
        with self.app.app_context():
            db = get_db()
            with db:
                self.first_student = db.execute("SELECT id FROM users WHERE role = 'Student'").fetchone()[0]
                self.second_student = db.execute(
                    'INSERT INTO users (name, email, password_hash, role, status) '
                    "SELECT 'Second Student', 'second@example.test', password_hash, 'Student', 'Active' "
                    'FROM users WHERE id = ?', (self.first_student,),
                ).lastrowid
        self.client = self.app.test_client()
        self.login('second@example.test')
        self.second_client = self.client
        self.client = self.app.test_client()
        self.login('student@example.test')

    def book(self, slot_id=None):
        return self.post(f'/student/slots/{slot_id or self.slot_id}/book')

    def cancel(self, booking_id):
        return self.post(f'/student/bookings/{booking_id}/cancel')

    def booking_rows(self):
        with self.app.app_context():
            return get_db().execute('SELECT * FROM bookings ORDER BY id').fetchall()

    def event_rows(self):
        with self.app.app_context():
            return get_db().execute('SELECT * FROM booking_events ORDER BY id').fetchall()

    def exam_page(self, client=None):
        return (client or self.client).get(f'/student/exams/{self.exam_id}')


class BookingTests(BookingSetup, unittest.TestCase):
    def test_booking_fills_slot_and_connects_dashboard_schedule_roster_and_admin(self):
        self.assertIn(b'Exams open for booking', self.client.get('/student/dashboard').data)
        self.assertIn(b'Available', self.exam_page().data)
        response = self.book()
        self.assertEqual((response.status_code, response.location), (302, '/student/schedule'))
        booked = self.booking_rows()[0]
        event = self.event_rows()[0]
        self.assertEqual((booked['student_id'], booked['slot_id'], booked['status']), (self.first_student, self.slot_id, 'Booked'))
        self.assertEqual((event['booking_id'], event['actor_id'], event['action'], event['new_slot_id']),
                         (booked['id'], self.first_student, 'Booked', self.slot_id))
        self.assertIn(b'DBMS Practical', self.client.get('/student/schedule').data)
        self.assertIn(b'DBMS Practical', self.client.get('/student/dashboard').data)
        self.assertIn(b'Full', self.exam_page(self.second_client).data)
        self.assertNotIn(f'/student/slots/{self.slot_id}/book'.encode(), self.exam_page(self.second_client).data)
        roster = self.examiner_client.get(f'/examiner/slots/{self.slot_id}/roster').data
        self.assertIn(b'student@example.test', roster)
        self.assertIn(b'Booked', roster)
        self.assertIn(b'<th scope="row">Bookings</th><td>1</td>', self.admin_client.get('/admin/dashboard').data)

    def test_two_students_competing_for_last_seat(self):
        barrier = Barrier(2)
        clients_and_tokens = []
        for client in (self.client, self.second_client):
            token = re.search(rb'name="csrf_token" value="([^"]+)"', self.exam_page(client).data).group(1).decode()
            clients_and_tokens.append((client, token))

        def submit(client_and_token):
            client, token = client_and_token
            barrier.wait(timeout=5)
            return client.post(f'/student/slots/{self.slot_id}/book', data={'csrf_token': token})

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(submit, clients_and_tokens))
        self.assertCountEqual([result.status_code for result in responses], [302, 400])
        self.assertIn(b'This slot is full', next(result.data for result in responses if result.status_code == 400))
        self.assertEqual(len(self.booking_rows()), 1)
        self.assertEqual(len(self.event_rows()), 1)

    def test_duplicate_across_slots_and_database_constraints(self):
        self.assertEqual(self.book().status_code, 302)
        self.assertIn(b'already have a booking', self.book(self.second_slot_id).data)
        self.assertEqual(len(self.booking_rows()), 1)
        self.assertEqual(len(self.event_rows()), 1)
        with self.app.app_context():
            db = get_db()
            sql = 'INSERT INTO bookings (student_id, exam_id, slot_id, created_at) VALUES (?, ?, ?, ?)'
            with self.assertRaises(sqlite3.IntegrityError), db:
                db.execute(sql, (self.first_student, self.exam_id, self.second_slot_id, self.student_clock.return_value))
            with self.assertRaises(sqlite3.IntegrityError), db:
                db.execute(sql, (self.second_student, self.exam_id + 1, self.second_slot_id, self.student_clock.return_value))

    def test_cancel_releases_seat_preserves_history_and_allows_rebooking(self):
        self.assertEqual(self.book().status_code, 302)
        booking_id = self.booking_rows()[0]['id']
        self.assertEqual(self.cancel(booking_id).location, '/student/history')
        self.assertIn(b'Cancelled', self.client.get('/student/history').data)
        self.assertIn(b'No upcoming bookings', self.client.get('/student/schedule').data)
        self.assertIn(f'/student/slots/{self.slot_id}/book'.encode(), self.exam_page(self.second_client).data)
        self.assertIn(b'No students booked for this slot', self.examiner_client.get(f'/examiner/slots/{self.slot_id}/roster').data)
        self.assertEqual(self.cancel(booking_id).status_code, 400)
        self.assertEqual(self.book(self.second_slot_id).status_code, 302)
        bookings = self.booking_rows()
        self.assertEqual([(row['slot_id'], row['status']) for row in bookings],
                         [(self.slot_id, 'Cancelled'), (self.second_slot_id, 'Booked')])
        events = self.event_rows()
        self.assertEqual([row['action'] for row in events], ['Booked', 'Cancelled', 'Booked'])
        self.assertEqual(events[1]['old_slot_id'], self.slot_id)
        self.assertIn(b'<th scope="row">Bookings</th><td>2</td>', self.admin_client.get('/admin/dashboard').data)

    def test_wrong_phase_and_half_open_booking_window(self):
        self.set_phase('Closed')
        self.assertEqual(self.book().status_code, 400)
        self.assertIn(b'Booking is closed', self.exam_page().data)
        self.set_phase('Booking Open')
        for now in ('2035-01-03T08:59', '2035-01-04T09:00', '2035-01-04T09:01'):
            with self.subTest(now=now):
                self.student_clock.return_value = now
                self.assertEqual(self.book().status_code, 400)
        self.assertEqual(self.booking_rows(), [])
        self.student_clock.return_value = '2035-01-03T09:00'
        self.assertEqual(self.book().status_code, 302)

    def test_ineligible_slots_archived_exam_and_unknown_ids(self):
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE slots SET status = 'Closed' WHERE id = ?", (self.slot_id,))
        self.assertIn(b'unavailable', self.book().data)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE users SET status = 'Inactive' WHERE id = ?", (self.owner,))
        self.assertIn(b'unavailable', self.book(self.second_slot_id).data)
        self.assertIn(b'No eligible slots', self.exam_page().data)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE users SET status = 'Approved' WHERE id = ?", (self.owner,))
                db.execute("UPDATE slots SET start_at = '2035-01-04T08:59' WHERE id = ?", (self.second_slot_id,))
        self.assertIn(b'unavailable', self.book(self.second_slot_id).data)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute('UPDATE exams SET archived = 1 WHERE id = ?', (self.exam_id,))
        self.assertEqual(self.exam_page().status_code, 404)
        self.assertEqual(self.book().status_code, 404)
        self.assertEqual(self.book(10**30).status_code, 404)
        self.assertEqual(self.booking_rows(), [])

    def test_cancel_cutoff_includes_deadline_and_slot_start(self):
        self.assertEqual(self.book(self.second_slot_id).status_code, 302)
        booking_id = self.booking_rows()[0]['id']
        self.student_clock.return_value = '2035-01-04T09:00'
        self.assertEqual(self.cancel(booking_id).status_code, 400)
        self.assertNotIn(f'/student/bookings/{booking_id}/cancel'.encode(), self.client.get('/student/schedule').data)
        # Exercise the independent start check with a historical row whose slot precedes the deadline.
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE slots SET start_at = '2035-01-04T08:59' WHERE id = ?", (self.second_slot_id,))
        self.student_clock.return_value = '2035-01-04T08:59'
        self.assertEqual(self.cancel(booking_id).status_code, 400)
        self.assertEqual(self.booking_rows()[0]['status'], 'Booked')
        self.assertEqual(len(self.event_rows()), 1)

    def test_owner_can_cancel_after_manual_close_before_deadline(self):
        self.assertEqual(self.book().status_code, 302)
        self.set_phase('Closed')
        self.assertEqual(self.cancel(self.booking_rows()[0]['id']).status_code, 302)
        self.assertEqual(self.booking_rows()[0]['status'], 'Cancelled')
        self.assertEqual(self.book(self.second_slot_id).status_code, 400)

    def test_completed_booking_consumes_capacity_and_cannot_be_cancelled(self):
        self.assertEqual(self.book().status_code, 302)
        booking_id = self.booking_rows()[0]['id']
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE bookings SET status = 'Completed' WHERE id = ?", (booking_id,))
        self.assertEqual(self.cancel(booking_id).status_code, 400)
        self.assertEqual(self.book(self.second_slot_id).status_code, 400)
        self.assertIn(b'Full', self.exam_page(self.second_client).data)
        self.assertIn(b'Completed', self.examiner_client.get(f'/examiner/slots/{self.slot_id}/roster').data)

    def test_ownership_roles_post_only_and_csrf(self):
        self.assertEqual(self.book().status_code, 302)
        booking_id = self.booking_rows()[0]['id']
        cancel = f'/student/bookings/{booking_id}/cancel'
        book = f'/student/slots/{self.slot_id}/book'
        own_client, self.client = self.client, self.second_client
        self.assertEqual(self.cancel(booking_id).status_code, 404)
        self.assertIn(b'No upcoming bookings', self.client.get('/student/schedule').data)
        self.assertIn(b'No booking history yet', self.client.get('/student/history').data)
        self.assertEqual(self.client.get(f'/examiner/slots/{self.slot_id}/roster').status_code, 403)
        self.assertEqual(self.examiner_client.get('/student/history').status_code, 403)
        self.assertEqual(self.app.test_client().get('/student/profile').location, '/auth/login')
        for path in (book, cancel):
            self.assertEqual(own_client.get(path).status_code, 405)
        for path in (book, cancel, '/student/profile'):
            self.assertEqual(own_client.post(path).status_code, 400)
            self.assertEqual(own_client.post(path, data={'csrf_token': 'invalid'}).status_code, 400)
        self.client = self.app.test_client()
        self.login('other@example.test')
        self.assertEqual(self.client.get(f'/examiner/slots/{self.slot_id}/roster').status_code, 404)
        self.assertEqual(self.post(book).status_code, 403)
        self.assertEqual(self.booking_rows()[0]['status'], 'Booked')

    def test_exam_search_filters_hide_archived_exams(self):
        student_client, self.client = self.client, self.admin_client
        other_course_id = self.course('CS202')
        self.assertEqual(self.post('/admin/exams/new', self.exam_values(other_course_id, name='Networks Oral', exam_type='Oral')).status_code, 302)
        self.assertEqual(self.post('/admin/exams/new', self.exam_values(self.course_id, name='Archived Project')).status_code, 302)
        with self.app.app_context():
            db = get_db()
            with db:
                db.execute("UPDATE exams SET archived = 1 WHERE name = 'Archived Project'")
        page = student_client.get('/student/exams').data
        self.assertIn(b'Networks Oral', page)
        self.assertIn(b'DBMS Practical', page)
        self.assertNotIn(b'Archived Project', page)
        for query in ({'q': 'dbms'}, {'course': self.course_id}, {'type': 'practical'},
                      {'q': 'pract', 'course': self.course_id, 'type': 'Practical'}):
            with self.subTest(query=query):
                page = student_client.get('/student/exams', query_string=query).data
                self.assertIn(b'DBMS Practical', page)
                self.assertNotIn(b'Networks Oral', page)
        self.assertIn(b'No exams match', student_client.get('/student/exams', query_string={'q': '%'}).data)

    def test_profile_validates_and_updates_only_signed_in_student(self):
        self.assertIn(b'student@example.test', self.client.get('/student/profile').data)
        values = {'name': 'Updated Student', 'email': ' NEW@EXAMPLE.TEST ', 'contact': '1234', 'department': 'CS',
                  'id': self.second_student, 'role': 'Admin', 'status': 'Inactive'}
        self.assertIn(b'already registered', self.post('/student/profile', {**values, 'email': 'second@example.test'}).data)
        self.assertEqual(self.post('/student/profile', {**values, 'name': '', 'contact': '1' * 31}).status_code, 400)
        self.assertEqual(self.post('/student/profile', values).status_code, 302)
        self.assertIn(b'new@example.test', self.client.get('/student/profile').data)
        self.assertIn(b'Updated Student', self.client.get('/student/dashboard').data)
        self.assertIn(b'second@example.test', self.second_client.get('/student/profile').data)
        self.login('new@example.test')
        with self.app.app_context():
            row = get_db().execute('SELECT * FROM users WHERE id = ?', (self.first_student,)).fetchone()
            self.assertEqual((row['contact'], row['department'], row['role'], row['status']), ('1234', 'CS', 'Student', 'Active'))


class BookingUpgradeTests(BookingSetup, unittest.TestCase):
    use_day4_schema = True

    def test_populated_day4_upgrade_and_repeat_init(self):
        tables = ('users', 'courses', 'exams', 'examiner_assignments', 'rubrics', 'slots')

        def snapshot():
            with self.app.app_context():
                db = get_db()
                return {table: sorted(tuple(row) for row in db.execute(f'SELECT * FROM {table}')) for table in tables}

        with self.app.app_context():
            db = get_db()
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name = 'bookings'").fetchone())
            with db:
                db.execute('INSERT INTO rubrics (exam_id, name, maximum_marks) VALUES (?, ?, ?)', (self.exam_id, 'Query', 15))
        before = snapshot()
        self.initialize()
        self.assertEqual(snapshot(), before)
        self.assertEqual(self.book().status_code, 302)
        self.initialize()
        self.assertEqual(snapshot(), before)
        self.assertEqual(len(self.booking_rows()), 1)
        self.assertEqual(len(self.event_rows()), 1)
