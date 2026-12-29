import unittest
from unittest.mock import patch
import os
import httpx
import culture
import guide_relay


@patch.dict(os.environ, ASK_ZOMI_RELAY="1")
class Hybrid(unittest.IsolatedAsyncioTestCase):
    async def test_new_question(self):
        with patch.object(culture,"local",return_value="A router forwards packets.") as local, patch.object(culture,"remote") as remote:
            r = await culture.answer("Explain a network router","en","")
            self.assertEqual(r["answer"],"A router forwards packets.")
            self.assertEqual(r["engine"],"ollama")
            remote.assert_not_called()
            self.assertIn("router",local.call_args.args[0][-1]["content"])

    async def test_low_confidence(self):
        async def uncertain(client,url,json):
            return httpx.Response(200, request=httpx.Request("POST",url),
                json={"message":{"content":'{"answer":"guess","confident":false}'}})
        with patch.object(httpx.AsyncClient,"post",uncertain),patch.object(culture,"remote",return_value="A remote answer") as remote:
            r = await culture.answer("Explain DHCP","en","",cloud=False)
            remote.assert_not_called()
            r = await culture.answer("Explain DHCP","en","",cloud=True,history=["what?", "answer"])
            self.assertEqual(r["engine"],"openrouter")
            self.assertEqual(len(remote.call_args.args[0]),4)

    async def test_both_offline(self):
        with patch.object(httpx.AsyncClient,"post",side_effect=httpx.ConnectError("offline")):
            result = await culture.answer("How are you in Tedim?","en","")
            self.assertIn("Na dam maw",result["answer"])

    async def test_relay(self):
        async def provider(client,url,json,headers):
            self.assertEqual(url,"https://openrouter.ai/api/v1/chat/completions")
            self.assertEqual(headers["Authorization"],"Bearer dummy")
            self.assertEqual(json["model"],"openrouter/free")
            return httpx.Response(200,request=httpx.Request("POST",url),
                json={"choices":[{"finish_reason":"stop","message":{"content":"Reply"}}]})
        query=guide_relay.Query(messages=[{"role":"system","content":"Answer"},{"role":"user","content":"Question"}])
        with patch.dict(os.environ,OPENROUTER_API_KEY="dummy",OPENROUTER_MODEL="openrouter/free"),patch.object(httpx.AsyncClient,"post",provider):
            self.assertEqual(await guide_relay.answer(query),{"answer":"Reply"})

    async def test_live_question_path(self):
        async def dispatch(client,url,json):
            if url.startswith("http://ollama:"):
                raise httpx.ConnectError("offline")
            self.assertEqual(url,"http://guide-relay:8120/answer")
            self.assertIn("Tedim",json["messages"][-1]["content"])
            return httpx.Response(200,request=httpx.Request("POST",url),json={"answer":"Mock translation"})
        with patch.object(httpx.AsyncClient,"post",dispatch):
            r=await culture.answer("ဒီနေ့ဘယ်သွားမလဲကို Teddim လိုဘယ်လိုပြောလဲ","my","",cloud=True)
            self.assertEqual(r["engine"],"openrouter")
            self.assertEqual(r["answer"],"Mock translation")
