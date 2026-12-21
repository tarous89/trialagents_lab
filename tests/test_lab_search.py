import os
import unittest
from unittest.mock import patch
from lxml import html
import lab_search as s

class Search(unittest.TestCase):
    def test_isolation(self):
        for url in ("https://supplier.org.invalid/", "https://supplier.org@other.com/",
                    "https://supplier.org/cart/add","https://supplier.org/?add-to-cart=5",
                    "https://supplier.org/submit","https://supplier.org:80/","file:///tmp/x"):
            self.assertIsNone(s.safe("supplier.org",url))
        self.assertEqual(s.safe("supplier.org","https://www.supplier.org/contact"),"https://www.supplier.org/contact")

    def test_scoped(self):
        doc=html.fromstring("""<html><script type="application/ld+json">
          {"@type":"ProductGroup","hasVariant":[{"@type":"Product","sku":"A1",
           "name":"Test tubes 10 pcs","offers":{"@type":"Offer","price":"25","priceCurrency":"EUR","eligibleRegion":"DE"}},
           {"@type":"Product","sku":"B2","name":"Other","offers":{"@type":"AggregateOffer","lowPrice":2}}]}
           </script><body>sales@supplier.org</body></html>""")
        result=s.extract(doc,"https://supplier.org/","supplier.org")
        self.assertEqual(result["emails"],["sales@supplier.org"])
        self.assertEqual(len(result["offers"]),1)
        p=dict(sku="A1",terms="tubes",country="DE",pack="10 pcs")
        offers=result["offers"]
        self.assertEqual(s.select(p,offers)[0]["amount"],"25")
        for change in (dict(country="GB"),dict(sku="B2"),dict(pack="1 pcs"),dict(pack="")):
            self.assertIsNone(s.select({**p,**change},offers)[0])
        self.assertIsNone(s.select(p,offers+[dict(offers[0],amount="26")])[0])

    @unittest.skipUnless(os.getenv("LAB_VENDOR_DB"),"Needs snapshot")
    def test_membership(self):
        with self.assertRaises(ValueError):
            s.plan("lab_flask","web-gloveclub-co-uk","GB")
        self.assertFalse(s.plan("lab_tube","ss-esslab","GB")["eligible_for_dispatch"])

    def test_incorrect_product_category(self):
        offer=dict(title="Centrifuge tubes",sku="229430",currency="GBP",amount="228",region="GB")
        request=dict(product_id="lab_closure",aliases=["Tube caps"],label="Caps, seals and septa",sku="229430",terms="",pack="",country="GB")
        self.assertEqual(s.select(request,[offer]),(None,[]))
        self.assertTrue(s.select(dict(request,product_id="lab_tube",label="Laboratory tubes"),[offer])[1])

    def test_visible_price_is_only_evidence(self):
        page=html.fromstring('<html><table><tr><td>Flask 25 mL</td><td>£25</td></tr></table></html>')
        info=s.extract(page,"https://supplier.org","supplier.org")
        self.assertEqual(len(info["snippets"]),1)
        self.assertFalse(info["offers"])

class LiveBatch(unittest.IsolatedAsyncioTestCase):
    async def test_unstructured_row(self):
        doc=html.fromstring('<html><table><tr><td>Flask 25 mL</td><td>£25</td></tr></table></html>')
        info=s.extract(doc,'https://supplier.org/','supplier.org')
        plan=dict(domain='supplier.org',sku='',label='Flasks',terms='',country='GB',
                  pack='',catalogue=None,contact=None,eligible_for_dispatch=False)
        with patch.object(s,'page',return_value=info), patch.object(s,'fallback'):
            result=await s.check(plan)
        self.assertEqual(len(result['price_rows']),1)
        self.assertIsNone(result['price'])
        self.assertFalse(result['eligible_for_dispatch'])

    @unittest.skipUnless(os.getenv('LAB_VENDOR_DB'),'Needs snapshot')
    async def test_batch_isolation(self):
        with patch.object(s,'check',side_effect=[ValueError(),dict(status='ok')]):
            result=await s.search_vendors('lab_flask','DE',limit=2)
        self.assertEqual(result['results'][0]['price_status'],'lookup failed')
        self.assertEqual(result['results'][1]['status'],'ok')
        self.assertEqual(result['next_offset'],2)
