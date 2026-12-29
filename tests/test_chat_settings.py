import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
import guide_relay
import server
import test_app

KEY = "sk-or-" + "x"*42
TOKEN = "t"*48
TEAM = "/api/team/chat/"


class Settings(unittest.TestCase):
    setUp = test_app.App.setUp
    client = test_app.App.client

    def test_access(self):
        for path in ("key","visibility"):
            self.assertEqual(self.a.post(TEAM+path,json={"enabled":False}).status_code,401)
        self.a.post("/api/team/login",json={"key":test_app.REVIEW})
        self.assertEqual(self.a.get(TEAM+"key").status_code,403)
        self.assertEqual(self.a.post(TEAM+"key",json={"key":KEY}).status_code,403)
        self.assertEqual(self.a.post(TEAM+"visibility",json={"enabled":False}).status_code,403)

    def test_switch(self):
        self.assertTrue(self.a.get("/api/culture/status").json()["enabled"])
        self.assertEqual(self.team.post(TEAM+"visibility",json={"enabled":"false"}).status_code,400)
        self.assertEqual(self.team.post(TEAM+"visibility",json={"enabled":False}).json(),{"enabled":False})
        server.boot()
        self.assertFalse(self.a.get("/api/culture/status").json()["enabled"])
        self.assertEqual(self.a.post("/api/culture",json={"question":"hi"}).status_code,403)
        self.team.post("/api/team/login",json={"key":test_app.KEY})
        self.assertTrue(self.team.post(TEAM+"visibility",json={"enabled":True}).json()["enabled"])

    @patch.dict(os.environ,GUIDE_ADMIN_TOKEN=TOKEN)
    def test_key_api(self):
        async def request(client,method,url,json,headers):
            self.assertEqual(headers["Authorization"],"Bearer "+TOKEN)
            self.assertEqual(json,{"key":KEY})
            return httpx.Response(200,request=httpx.Request(method,url),json={"configured":True,"key":KEY})
        with patch.object(httpx.AsyncClient,"request",request):
            self.assertEqual(self.team.post(TEAM+"key",json={"key":KEY}).json(),{"configured":True})
            self.assertEqual(self.team.post(TEAM+"key",json={"key":""}).status_code,400)
        with server.db() as c:
            self.assertNotIn(KEY,"".join(c.iterdump()))

    @patch.dict(os.environ,GUIDE_ADMIN_TOKEN=TOKEN,OPENROUTER_API_KEY="legacy")
    def test_relay(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(guide_relay,"KEY_PATH",Path(tmp)/"secret"), TestClient(guide_relay.app) as c:
            self.assertEqual(c.post("/settings",json={"key":KEY}).status_code,403)
            c.headers["Authorization"]="Bearer "+TOKEN
            self.assertEqual(guide_relay.current_key(),"legacy")
            def response(code):
                return httpx.Response(code,request=httpx.Request("GET","https://openrouter.ai/api/v1/key"),json={"data":{}})
            with patch.object(httpx.AsyncClient,"get",return_value=response(200)):
                self.assertEqual(c.post("/settings",json={"key":KEY}).json(),{"configured":True})
            self.assertEqual(guide_relay.KEY_PATH.stat().st_mode & 0o777,0o600)
            with patch.object(httpx.AsyncClient,"get",return_value=response(401)):
                self.assertEqual(c.post("/settings",json={"key":KEY+"invalid"}).status_code,400)
            self.assertEqual(guide_relay.current_key(),KEY)
            self.assertEqual(c.get("/settings").json(),{"configured":True})
            self.assertEqual(c.post("/settings",json={"key":""}).json(),{"configured":False})
            self.assertEqual(guide_relay.current_key(),"")

    @patch.dict(os.environ,GUIDE_ADMIN_TOKEN=TOKEN)
    def test_model_permissions(self):
        path = TEAM+"model"
        model = "google/gemini-3.5-flash"
        self.assertEqual(self.a.get(path).status_code,401)
        self.a.post("/api/team/login",json={"key":test_app.REVIEW})
        self.assertEqual(self.a.post(path,json={"model":model}).status_code,403)
        self.assertEqual(self.team.post(path,json={"model":KEY}).status_code,400)
        async def request(client,method,url,json,headers):
            self.assertEqual(headers["Authorization"],"Bearer "+TOKEN)
            self.assertEqual(url,"http://guide-relay:8120/model")
            self.assertEqual(json,{"model":model})
            return httpx.Response(200,request=httpx.Request(method,url),json={"model":model,"key":KEY})
        with patch.object(httpx.AsyncClient,"request",request):
            self.assertEqual(self.team.post(path,json={"model":" "+model+" "}).json(),{"model":model})

    @patch.dict(os.environ,GUIDE_ADMIN_TOKEN=TOKEN,OPENROUTER_MODEL="openrouter/free",OPENROUTER_API_KEY=KEY)
    def test_model_override(self):
        model = "google/gemini-3.5-flash"
        with tempfile.TemporaryDirectory() as tmp, patch.object(guide_relay,"MODEL_PATH",Path(tmp)/"model"), TestClient(guide_relay.app) as c:
            self.assertEqual(c.get("/model").status_code,403)
            c.headers["Authorization"]="Bearer "+TOKEN
            self.assertEqual(c.get("/model").json()["model"],"openrouter/free")
            r=httpx.Response(200,request=httpx.Request("GET","https://openrouter.ai/api/v1/models"),json={"data":[{"id":model}]})
            with patch.object(httpx.AsyncClient,"get",return_value=r):
                self.assertEqual(c.post("/model",json={"model":model}).status_code,200)
                self.assertEqual(c.post("/model",json={"model":"wrong/model"}).status_code,400)
            self.assertEqual(c.get("/model").json(),{"model":model})
            async def provider(client,url,headers,json):
                self.assertEqual(json["model"],model)
                return httpx.Response(200,request=httpx.Request("POST",url),json={"choices":[{"finish_reason":"stop","message":{"content":"OK"}}]})
            with patch.object(httpx.AsyncClient,"post",provider):
                self.assertEqual(c.post("/answer",json={"messages":[{"role":"system","content":"hello"},{"role":"user","content":"hi"}]}).json(),{"answer":"OK"})
            self.assertEqual(c.post("/model",json={"model":"openrouter/free"}).json(),{"model":"openrouter/free"})
