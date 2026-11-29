import unittest

from db import get_db
from test_slots import SlotSetup


class ExamProfileTests(SlotSetup, unittest.TestCase):
    def setUp(self):
        super().setUp()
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
