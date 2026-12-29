import unittest
import culture


class TedimPhrases(unittest.IsolatedAsyncioTestCase):
    async def test_greeting(self):
        for q in ("နေကောင်းလားကို Teddim လိုဘယ်လိုပြောလဲ","နေကောင်းလားကို Tedim လိုဘယ်လိုပြောလဲ",
                  "တီးတိန်လို နေကောင်းလား ဘယ်လိုပြောလဲ", "How do I say ‘how are you?’ in Tediim?", "How are you in Tedim?"):
            result = await culture.answer(q, "my", "")
            self.assertEqual(result["engine"], "phrase")
            self.assertIn("Na dam maw?", result["answer"])
            self.assertIn("Ka dam", result["answer"])
            self.assertTrue(result["sources"])

    async def test_other(self):
        self.assertIn("Lungdam", (await culture.answer("Thank you in Zomi","en",""))["answer"])
        self.assertIsNone(culture.phrase_answer("Tedim language","en"))
        self.assertIsNone(culture.phrase_answer("What is Khuado?","en"))
