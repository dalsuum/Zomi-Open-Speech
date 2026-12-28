import unittest
from fastapi.testclient import TestClient
import server


class StudioNavigation(unittest.TestCase):
    def test_public_studio(self):
        for page in ("login.html", "index.html"):
            html = (server.SITE / page).read_text(encoding="utf-8")
            self.assertEqual(html.count('href="/voice-studio"'), 1)
        client = TestClient(server.app, base_url=server.ORIGIN)
        self.addCleanup(client.close)
        page = client.get("/voice-studio")
        self.assertEqual(page.status_code, 200)
        self.assertIn("github.com/dalsuum/Zomi-Voice-Studio/archive/refs/heads/main.zip", page.text)
        self.assertIn("microphone=()", page.headers["permissions-policy"])
        for extension in ("webp", "css"):
            self.assertEqual(client.get("/static/voice-studio." + extension).status_code, 200)
