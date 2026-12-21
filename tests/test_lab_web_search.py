import unittest
from lab_web_search import fallback


class Fallback(unittest.IsolatedAsyncioTestCase):
    async def test_only_missing(self):
        for price in (True, False):
            for contact in (True, False):
                data = dict(price=price, contacts=contact)
                await fallback(dict(search=["price query", "contact query"]), data)
                self.assertEqual(data["web_search"]["provider"], "chat_session")
                checks = data["web_search"]["checks"]
                self.assertEqual("price" in checks, not price)
                self.assertEqual("contact" in checks, not contact)
