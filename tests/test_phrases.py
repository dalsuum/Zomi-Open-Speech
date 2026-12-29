import unittest
from unittest.mock import patch
import culture


class TedimPhrases(unittest.IsolatedAsyncioTestCase):
    async def test_greeting(self):
        for q in ("နေကောင်းလားကို Teddim လိုဘယ်လိုပြောလဲ","နေကောင်းလားကို Tedim လိုဘယ်လိုပြောလဲ",
                  "တီးတိန်လို နေကောင်းလား ဘယ်လိုပြောလဲ", "How do I say ‘how are you?’ in Tediim?", "How are you in Tedim?"):
            result = culture.reference(q, "my", "")
            self.assertEqual(result["engine"], "phrase")
            self.assertIn("Na dam maw?", result["answer"])
            self.assertIn("Ka dam", result["answer"])
            self.assertTrue(result["sources"])

    async def test_other(self):
        self.assertIn("Lungdam", (culture.reference("Thank you in Zomi","en",""))["answer"])
        self.assertIsNone(culture.phrase_answer("Tedim language","en"))
        self.assertIsNone(culture.phrase_answer("What is Khuado?","en"))

    async def test_love(self):
        with patch.object(culture,"local") as local, patch.object(culture,"remote") as remote:
            for q in ['how to say "i love you" in teddim', 'iloveyou', 'I love you in Tediim',
                      'Translate I love you into Zomi', 'ချစ်တယ်ကို တီးတိန်လို ဘယ်လိုပြောလဲ',
                      'What does Hong ngai ing mean?', 'Hong it ing']:
                r = await culture.answer(q, "en", "")
                self.assertEqual(r["engine"], "phrase", q)
                self.assertIn("Hong it ing", r["answer"])
                self.assertIn("Hong ngai ing", r["answer"])
            local.assert_not_called()
            remote.assert_not_called()

    async def test_keep_open_translation(self):
        for q in ("Translate I love you into Spanish", "How to say I love you too in Teddim",
                  "How to say thank you for coming in Tedim"):
            with patch.object(culture,"local",return_value="Longer translation"):
                self.assertEqual((await culture.answer(q,"en",""))["engine"],"ollama")

    async def test_reject_placeholder(self):
        with patch.object(culture,"local",return_value="Which [ADDRESS]?"):
            r = await culture.answer("Translate good luck into Teddim","en","",cloud=False)
            self.assertNotIn("[ADDRESS]",r["answer"])
            self.assertEqual(r["topic"],"translation")
