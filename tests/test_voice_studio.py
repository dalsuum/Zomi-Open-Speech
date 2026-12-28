import unittest
from unittest.mock import patch, AsyncMock
import httpx
from fastapi.testclient import TestClient
import server


class StudioNavigation(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.app, base_url=server.ORIGIN)
        self.addCleanup(self.client.close)
        self.headers = {"Origin":server.ORIGIN, "X-Zomi":"1"}

    def test_inline(self):
        for page in ("login.html", "index.html"):
            html = (server.SITE / page).read_text(encoding="utf-8")
            self.assertEqual(html.count('href="#voice-studio"'), 1)
            self.assertNotIn('target="_blank"', html.split('class="voiceStudioLink"')[1].split(">")[0])
            self.assertIn('id="voice-studio"', html)
            for item in ("dashboard", "record", "words", "mine"):
                self.assertEqual(f'data-nav="{item}"' in html, page == "index.html")
        r = self.client.get("/voice-studio", follow_redirects=False)
        self.assertEqual(r.headers["location"], "/#voice-studio")
        for extension in ("webp", "css", "html", "js"):
            r = self.client.get("/static/voice-studio." + extension)
            self.assertEqual(r.status_code, 200)
            self.assertNotIn(b"github.com/", r.content)

    def test_fixed_routes_and_limits(self):
        url = "/api/studio/"
        self.assertEqual(self.client.post(url+"listen").status_code, 403)
        self.assertEqual(self.client.post(url+"other", headers=self.headers).status_code, 404)
        self.assertEqual(self.client.post(url+"listen", headers=self.headers,json={}).status_code, 415)
        self.assertEqual(self.client.post(url+"speak",headers=self.headers,json={"line":"a"*2048}).status_code,413)
        with patch("httpx.AsyncClient.post",new_callable=AsyncMock) as send:
            send.return_value=httpx.Response(200,json=[["ctd","hi",0.2]])
            self.client.cookies.set("volunteer","private")
            r=self.client.post(url+"preview",headers=self.headers,json={"text":"hi"})
            self.assertEqual(r.json()[0][1],"hi")
            self.assertEqual(send.call_args.kwargs["headers"],{"Content-Type":"application/json"})
            self.assertEqual(send.call_args.args[0],server.SPEECH+"/preview")
