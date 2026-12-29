import json
import unittest
from unittest.mock import patch
import httpx
import culture
import test_app


class CultureTests(unittest.TestCase):
    setUp = test_app.App.setUp
    client = test_app.App.client

    def test_guest(self):
        c = self.client(False)
        async def model(client, url, json):
            self.assertEqual(url,"http://ollama:11434/api/chat")
            self.assertFalse(json["stream"])
            return httpx.Response(200,request=httpx.Request("POST",url),
                json={"message":{"content":'{"answer":"20 February 1948","confident":true}'}})
        with patch.object(httpx.AsyncClient,"post",model):
            data = c.post("/api/culture",json={"question":"Why 20 February?"}).json()
            self.assertEqual(data["engine"],"ollama")
            self.assertIn("1948",data["answer"])
            self.assertEqual(len(data["sources"]),2)

    def test_offline(self):
        c=self.client(False)
        with patch.object(httpx.AsyncClient,"post",side_effect=httpx.ConnectError("offline")):
            for q, name in [("Khuado Pawi","khuado"),("Tediim","language"),("Lawm Annek","reunion"),
                            ("traditional clothing","weaving"),("important dates","calendar"),
                            ("who are the Zomi?","identity"),("weather tomorrow","unknown")]:
                data=c.post("/api/culture",json={"question":q}).json()
                self.assertEqual(data["topic"],name)
                self.assertEqual(data["engine"],"guide")
            self.assertIn("ဖေဖော်ဝါရီ", c.post("/api/culture",json={"question":"အမျိုးသားနေ့","lang":"my"}).json()["answer"])

    def test_limits(self):
        c=self.client(False)
        for q in [" ", "x"*321, []]:
            self.assertEqual(c.post("/api/culture",json={"question":q}).status_code,400)
        self.assertEqual(c.post("/api/culture",json={"question":"hi"},headers={"Origin":"https://other.invalid"}).status_code,403)
        with patch.object(httpx.AsyncClient,"post",side_effect=httpx.ConnectError("offline")):
            for i in range(10):
                r=c.post("/api/culture",json={"question":"Khuado"})
            self.assertEqual(r.status_code,429)
