import unittest
from unittest.mock import patch
import server
import test_app

URL = "/api/team/chat/words"


class Dictionary(unittest.TestCase):
    setUp = test_app.App.setUp
    client = test_app.App.client

    def ask(self,q,lang="en"):
        return self.a.post("/api/culture",json={"question":q,"lang":lang,"cloud":True}).json()

    def test_translation(self):
        with patch("culture.answer") as ai:
            for q in ("how to say dinner in teddim?", "ညစာကို တီးတိန်လို ဘယ်လိုပြောလဲ", "What does nitak an mean?"):
                r = self.ask(q)
                self.assertEqual(r["engine"],"dictionary")
                self.assertIn("nitak an",r["answer"])
                self.assertIn("ညစာ",r["answer"])
            self.assertIn("Tui",self.ask("translate water into Zomi")["answer"])
            self.assertIn("Laibu",self.ask("စာအုပ်ကို တီးတိန်လို ဘယ်လိုပြောလဲ","my")["answer"])
            ai.assert_not_called()
            ai.return_value = {"engine":"ollama"}
            for q in ("how to say dinner in French?", "how to say dinner is ready in Tedim?", "Tell me about Tedim"):
                self.assertEqual(self.ask(q)["engine"],"ollama")

    def test_editor(self):
        data={"en":"sample word","tedim":"test value"}
        self.assertEqual(self.a.post(URL,json=data).status_code,401)
        reviewer=self.client(False)
        reviewer.post("/api/team/login",json={"key":test_app.REVIEW})
        self.assertEqual(reviewer.post(URL,json=data).status_code,403)
        self.assertEqual(reviewer.get(URL).status_code,403)
        self.assertEqual(self.team.post(URL,json=data).status_code,200)
        row=self.team.get(URL+"?q=sample").json()["words"][0]
        row["tedim"]="updated value"
        self.assertEqual(self.team.post(URL,json=row).status_code,200)
        self.assertEqual(self.team.post(URL,json=row).status_code,409)
        server.boot()
        self.assertIn("updated value",self.ask("Sample word in Tedim")["answer"])
        self.team.post("/api/team/login",json={"key":test_app.KEY})
        row.update(remove=True,version=2)
        self.assertEqual(self.team.post(URL,json=row).status_code,200)
        self.assertFalse(self.team.get(URL+"?q=sample").json()["words"])
