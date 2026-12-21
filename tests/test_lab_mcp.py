"""Integration tests with the private Lab snapshot, no network or supplier calls."""
import os
from pathlib import Path
import sys
import unittest


@unittest.skipUnless(os.getenv("LAB_VENDOR_DB"), "Set LAB_VENDOR_DB for integration tests")
class LabTools(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        script = Path(__file__).resolve().parents[1] / "lab_mcp.py"
        params = StdioServerParameters(command=sys.executable, args=[str(script)],
            env=dict(LAB_VENDOR_DB=str(Path(os.environ["LAB_VENDOR_DB"]).resolve()),
                     LAB_COUNTRY="DE", LAB_CURRENCY="EUR"))
        async with stdio_client(params) as streams, ClientSession(*streams) as client:
            await client.initialize()

            async def call(name, **args):
                result = await client.call_tool(name, args)
                self.assertFalse(result.isError, result.content)
                return result.structuredContent

            sentence = "Please quote size M laboratory gloves"
            pid, = (await call("identify", sentence=sentence))["matches"]
            self.assertEqual(pid, "lab_glove")
            self.assertIn("size", (await call("form", product_id=pid))["fields"])
            draft = await call("prepare", sentence=sentence, product_id=pid, answers={"size":"M","quantity":100,"unit":"item"})
            self.assertEqual(draft["draft"]["preview"]["size"], "M")
            self.assertNotIn("country", draft["draft"]["preview"])
            self.assertFalse(draft["eligible_for_dispatch"])
            rejected = await call("prepare", sentence=sentence, product_id=pid,
                                  answers={"size":"M","comment":"budget 123"})
            self.assertNotIn("discovery", rejected)
            row = next(r for r in draft["discovery"]["candidates"] if r["domain"])
            self.assertIn("email_source", row)
            vendor = row["vendor_id"]
            self.assertEqual((await call("shortlist", product_id=pid, vendor_id=vendor))
                             ["candidates"][0]["vendor_id"], vendor)
            offer = dict(title="Example gloves", sku="AB1", pack="100", country="DE",
                         display="EUR 12.50", exact=True)
            page = dict(offer, url="https://"+row["domain"]+"/example", state="live",
                        seller_checked=True, variant_checked=True, offer=offer)
            args = dict(product_id=pid, vendor_id=vendor, public_terms="gloves", sku="AB1",
                        pack="100", country="DE", observation=page)
            self.assertEqual((await call("review_listing", **args))["price"]["amount"], "12.50")
            offer["display"] = "from EUR 12.50"
            self.assertIsNone((await call("review_listing", **args))["price"])
            offer["display"] = "EUR 12.50"
            offer["pack"] = "200"
            self.assertIsNone((await call("review_listing", **args))["price"])
            page["url"] = "https://other.invalid/"
            self.assertEqual((await call("review_listing", **args))["status"], "untrusted")
