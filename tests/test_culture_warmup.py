import asyncio
import unittest
from unittest.mock import patch

import httpx
import culture


class Warmup(unittest.IsolatedAsyncioTestCase):
    async def test_slow_start_survives_and_does_not_queue(self):
        release = asyncio.Event()
        calls = []

        async def slow(client, url, json):
            calls.append(url)
            await release.wait()
            return httpx.Response(200, request=httpx.Request("POST", url),
                                  json={"message":{"content":'{"answer":"Zomi","confident":true}'}})

        with patch.object(httpx.AsyncClient, "post", slow), patch.object(culture, "ANSWER_WAIT", 0.1):
            first = await culture.answer("Who are the Zomi?", "en", "")
            self.assertEqual(first["engine"], "guide")
            self.assertEqual(len(culture.running), 1)
            second = await culture.answer("Khuado", "en", "")
            self.assertEqual(second["topic"], "khuado")
            self.assertEqual(len(calls), 1)
            release.set()
            await asyncio.gather(*culture.running)
            self.assertFalse(culture.running)
            warm = await culture.answer("Who are the Zomi?", "en", "")
            self.assertEqual(warm["engine"], "ollama")
