import re
import unittest
import httpx
from unittest.mock import patch
import test_app


class TeamLab(unittest.TestCase):
    setUp = test_app.App.setUp
    client = test_app.App.client

    def tag(self):
        page = self.team.get("/team/lab/")
        self.assertEqual(page.status_code, 200)
        return re.search('name="team-session" content="([a-f0-9]+)"', page.text)[1]

    def test_access(self):
        self.assertEqual(self.a.get("/team/lab/", follow_redirects=False).status_code, 303)
        self.a.post("/api/team/login", json={"key":test_app.REVIEW})
        self.assertEqual(self.a.get("/team/lab/").status_code, 403)
        tag = self.tag()
        self.assertEqual(self.team.get("/team/lab/app.js").status_code, 200)
        self.team.post("/api/team/login", json={"key":test_app.KEY})
        self.assertEqual(self.team.get("/team/lab/api/sources", headers={"X-Lab-Session":tag}).status_code, 409)
        self.team.post("/api/team/logout")
        self.assertEqual(self.team.get("/team/lab/api/sources", headers={"X-Lab-Session":tag}).status_code, 403)

    @patch.dict("os.environ", TEAM_LAB_KEY="s"*48)
    def test_proxy(self):
        headers = {"X-Lab-Session": self.tag(), "Authorization":"Bearer sample"}
        def handler(req):
            self.assertNotIn("cookie", req.headers)
            self.assertEqual(req.headers["authorization"], "Bearer " + "s"*48)
            self.assertEqual(req.url.host, "lab")
            self.assertEqual(req.url.port, 8000)
            self.assertEqual(req.url.path, "/api/sources")
            self.assertIn(b"testfile", req.content)
            return httpx.Response(202, stream=httpx.ByteStream(b"{}"))
        with patch("httpx.AsyncHTTPTransport",return_value=httpx.MockTransport(handler)):
            r = self.team.post("/team/lab/api/sources", headers=headers, files={"media":("x.wav",b"testfile")})
            self.assertEqual((r.status_code, r.content), (202, b"{}"))
            self.assertEqual(self.team.get("/team/lab/api/other", headers=headers).status_code,404)
        def offline(req):
            raise httpx.ConnectError("offline")
        with patch("httpx.AsyncHTTPTransport",return_value=httpx.MockTransport(offline)):
            self.assertEqual(self.team.get("/team/lab/api/sources", headers=headers).status_code,503)
