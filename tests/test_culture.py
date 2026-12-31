import os
import knowledge
import unittest
from unittest.mock import patch
import httpx
import culture
import test_app


class CultureTests(unittest.TestCase):
    setUp = test_app.App.setUp
    client = test_app.App.client

    path = "/api/team/chat/knowledge"

    def draft(self, lang, q, answer):
        return self.team.post(self.path,json=dict(action="draft",lang=lang,questions=q,
            answer=answer,source="Fixture",url="https://example.org/reference")).json()["id"]

    def test_public_phrase_approval(self):
        guest = self.client(False)
        question = "how to say i love you in tedim?"
        def ask(q, lang="en"):
            return guest.post("/api/culture",json=dict(question=q,lang=lang,cloud=True)).json()
        entries = self.team.get(self.path).json()["entries"]
        with patch.object(culture,"local") as local, patch.object(culture,"remote") as remote:
            for lang in ("en","my","ctd"):
                import server
                server.buckets.clear()
                row = next(r for r in entries if r["questions"]=="I love you" and r["lang"]==lang)
                self.assertEqual(ask(question,lang),knowledge.unknown(lang))
                self.assertTrue(self.team.post(self.path,json=dict(action="approve",id=row["id"])).is_success)
                for q in (question,"Translate I love you into Zomi","ချစ်တယ်ကို တီးတိန်လို ဘယ်လိုပြောလဲ"):
                    result = ask(q,lang)
                    self.assertIn("Hong it ing",result["answer"])
                    self.assertEqual(result["entry"],row["id"])
                    self.assertEqual(result["sources"][0][1],row["url"])
                for q in ("How to say I love you too in Tedim?", "Translate I love you into Spanish"):
                    self.assertEqual(ask(q,lang),knowledge.unknown(lang))
                self.team.post(self.path,json=dict(action="archive",id=row["id"]))
                self.assertEqual(ask(question,lang),knowledge.unknown(lang))
            local.assert_not_called()
            remote.assert_not_called()

    def test_languages(self):
        guest = self.client(False)
        for lang,q,answer in [
            ("ctd","Tedim pau code bang hiam?","CTD hi."),
            ("my","တီးတိန်ဘာသာစကားရဲ့ ကုဒ်က ဘာလဲ","CTD ဖြစ်ပါတယ်။"),
            ("en","What is the Tedim language code?","The code is CTD.")]:
            with self.subTest(language=lang):
                uid = self.draft(lang,q,answer)
                def ask():
                    return guest.post("/api/culture",json=dict(question=q,lang=lang)).json()
                self.assertEqual(ask(),knowledge.unknown(lang))
                change = dict(action="approve",id=uid)
                self.assertIn(guest.post(self.path,json=change).status_code,(401,403))
                self.assertEqual(self.team.post(self.path,json=change).status_code,200)
                result = ask()
                self.assertEqual(result["answer"],answer)
                self.assertEqual(result["sources"],[["Fixture","https://example.org/reference"]])
                self.assertTrue(guest.post("/api/culture/report",json={"id":uid}).is_success)
                rows = self.team.get(self.path).json()["entries"]
                self.assertEqual(next(r for r in rows if r["id"]==uid)["reports"],1)
                self.team.post(self.path,json=dict(action="archive",id=uid))
                self.assertEqual(ask(),knowledge.unknown(lang))

    def test_selection(self):
        guest = self.client(False)
        uid = self.draft("en","What is Khuado Pawi","Reviewed text")
        self.team.post(self.path,json=dict(action="approve",id=uid))
        def ask(cloud=False):
            return guest.post("/api/culture",json=dict(question="What is Khuado Pawi please",cloud=cloud)).json()
        with patch.dict(os.environ,ASK_ZOMI_RELAY="1"), patch.object(culture,"remote",return_value=str(uid)) as remote:
            with patch.object(culture,"local",return_value="invented text"):
                self.assertEqual(ask(),knowledge.unknown("en"))
            with patch.object(culture,"local",return_value=None):
                self.assertEqual(ask(),knowledge.unknown("en"))
                remote.assert_not_called()
                self.assertEqual(ask(True)["answer"],"Reviewed text")
            with patch.object(culture,"local",return_value=str(uid)):
                self.assertEqual(ask()["answer"],"Reviewed text")

    def test_bad_source(self):
        response = self.team.post(self.path,json=dict(action="draft",lang="en",questions="Example",
            answer="Test",source="Fixture",url="javascript:alert(1)"))
        self.assertEqual(response.status_code,400)

    def test_dictionary_report(self):
        guest = self.client(False)
        data = guest.post("/api/culture",json={"question":"dinner in Tedim"}).json()
        self.assertTrue(data["sources"])
        self.assertTrue(guest.post("/api/culture/report",json={"words":data["words"]}).is_success)
        first = self.team.get("/api/team/chat/words").json()["words"][0]
        self.assertEqual(first["reports"],1)

    def test_limits(self):
        c=self.client(False)
        for q in [" ", "x"*321, []]:
            self.assertEqual(c.post("/api/culture",json={"question":q}).status_code,400)
        self.assertEqual(c.post("/api/culture",json={"question":"hi"},headers={"Origin":"https://other.invalid"}).status_code,403)
        with patch.object(httpx.AsyncClient,"post",side_effect=httpx.ConnectError("offline")):
            for i in range(10):
                r=c.post("/api/culture",json={"question":"Khuado"})
            self.assertEqual(r.status_code,429)
