import unittest

from test_bookings import BookingSetup


class AdminOverrideTests(BookingSetup, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.book().status_code, 302)
        self.booking_id = self.booking_rows()[0]['id']
        self.detail_url = f'/admin/bookings/{self.booking_id}'

    def admin_post(self, path, fields=None):
        previous, self.client = self.client, self.admin_client
        try:
            return self.post(path, fields)
        finally:
            self.client = previous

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

    def test_role_csrf_and_id_guards(self):
        for path in ('/admin/bookings', self.detail_url):
            self.assertEqual(self.client.get(path).status_code, 403)
            self.assertEqual(self.examiner_client.get(path).status_code, 403)
            self.assertEqual(self.app.test_client().get(path).location, '/auth/login')
        self.assertEqual(self.admin_client.get(f'/admin/bookings/{10**30}').status_code, 404)
