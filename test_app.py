import os
import unittest

import app as app_module


class GurukrupaAppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app_module.init_db()
        app_module.app.config.update(TESTING=True)
        cls.client = app_module.app.test_client()

    def test_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")

    def test_course_can_be_added_and_used_by_chat(self):
        old_key = os.environ.pop("OPENAI_API_KEY", None)
        response = self.client.post("/courses", data={
            "name": "Test Python Course",
            "duration": "2 months",
            "fee": "Rs. 5000",
            "eligibility": "Any student",
            "description": "Python basics and projects",
            "is_active": "yes",
        })
        self.assertEqual(response.status_code, 302)

        course_context = app_module.get_course_context()
        self.assertIn("Test Python Course", course_context)

        chat_response = self.client.post("/api/chat", json={
            "message": "Python course ke baare mein batayein",
        })
        self.assertEqual(chat_response.status_code, 200)
        self.assertIn("Test Python Course", chat_response.get_json()["reply"])
        if old_key is not None:
            os.environ["OPENAI_API_KEY"] = old_key

    def test_inbound_voice_route(self):
        response = self.client.post("/voice/inbound")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"course details", response.data)

    def test_setup_status_does_not_expose_secrets(self):
        response = self.client.get("/api/setup-status")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertIn(payload["openai"], {"configured", "missing"})
        self.assertIn(payload["twilio"], {"configured", "missing"})
        self.assertNotIn("secret", str(payload).lower())

    def test_missed_call_status_is_logged(self):
        response = self.client.post("/voice/status", data={
            "CallSid": "CA_TEST_MISSED",
            "CallStatus": "no-answer",
            "From": "+919999999999",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")


if __name__ == "__main__":
    unittest.main()
