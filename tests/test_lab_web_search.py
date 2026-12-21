import json
import unittest
from unittest.mock import AsyncMock,patch
import lab_search as lab
import lab_web_search as web


class Fallback(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.p=dict(domain='supplier.org',sku='',label='Flasks',terms='',country='GB',
                    pack='',catalogue=None,contact=None,eligible_for_dispatch=False)
        self.r=dict(contacts=[],pages=[],listings=[],price_rows=[],price=None)
        self.hit=('Flasks','https://supplier.org/products/flask','Flask 25 ml £35\nsales@supplier.org')

    async def run_fallback(self, hits,visit=None):
        with patch.object(web,'search',return_value=('ok',hits,'now',False)) as m:
            await web.fallback(self.p,self.r,visit or AsyncMock(),lab.safe,lab.compatible,lab.ROLE,lab.words)
            return m.await_count

    def test_wire(self):
        obj=json.dumps(dict(result=dict(content=[dict(type='text',text='Title: Flasks\nURL: https://supplier.org/\nHighlights:\n£35')])))
        for text in [obj,'event: message\ndata: '+obj+'\n']:
            status,items=web.parse(text)
            self.assertEqual(status,'ok')
            self.assertEqual(items[0][1],'https://supplier.org/')
        self.assertEqual(web.parse('{"result":{"isError":true,"content":[{"type":"text","text":"rate limit"}]}}')[0],'rate_limited')

    async def test_only_missing_fields(self):
        self.r['contacts']=[{}]
        self.assertEqual(await self.run_fallback([]),1)
        self.assertEqual(list(self.r['web_search']['checks']),['price'])
        self.r['listings']=[{}]
        self.assertEqual(await self.run_fallback([]),0)
        self.r['contacts']=[]
        self.assertEqual(await self.run_fallback([]),1)
        self.assertEqual(list(self.r['web_search']['checks']),['contact'])

    async def test_only_official_get_and_excerpt_unconfirmed(self):
        visit=AsyncMock()
        await self.run_fallback([self.hit,('x','https://evil.org/',self.hit[2]),
                                 ('x','https://supplier.org/submit',self.hit[2])],visit)
        visit.assert_awaited_once_with(self.hit[1])
        self.assertEqual(len(self.r['web_search']['price_leads']),1)
        self.assertFalse(self.r['contacts'])
        self.assertIsNone(self.r['price'])

    async def test_confirmation(self):
        async def open_page(url):
            self.r['pages'].append(url)
            self.r['listings'].append({'sku':'A1'})
            self.r['contacts'].append({'url':url})
        await self.run_fallback([self.hit],open_page)
        self.assertEqual(self.r['web_search']['additional_pages'],1)
        self.assertFalse(self.r['web_search']['price_leads'])
        self.assertFalse(self.r['web_search']['contact_leads'])

    async def test_identity_no_fetch(self):
        self.p.update(domain=None,vendor='Supplier')
        visit=AsyncMock()
        await self.run_fallback([self.hit],visit)
        visit.assert_not_awaited()
        self.assertEqual(self.r['web_search']['identity_candidates'],['supplier.org'])

    async def test_private_input_and_wrong_sku(self):
        self.p.update(sku="NO-123",terms="private buyer",pack="private pack")
        self.assertNotIn('private',str(web.queries(self.p,self.r)))
        await self.run_fallback([self.hit])
        self.assertFalse(self.r['web_search']['price_leads'])

    def test_category_and_price_guards(self):
        p=dict(product_id="cdna_clone",label="cDNA clones",terms="")
        self.assertFalse(lab.compatible(p,"DNA kit £105"))
        self.assertFalse(lab.compatible(p,"ORF clones $299 & up"))
        self.assertFalse(lab.compatible(p,"ORF clones $295 – $455"))
        self.assertTrue(lab.compatible(p,"cDNA clone £105"))

    async def test_throttle_leaves_existing_evidence(self):
        self.r['contacts']=[{'url':'https://supplier.org/contact'}]
        with patch.object(web,'search',return_value=('rate_limited',[],'now',False)):
            await web.fallback(self.p,self.r,AsyncMock(),lab.safe,lab.compatible,lab.ROLE,lab.words)
        self.assertTrue(self.r['contacts'])
        self.assertTrue(self.r['web_search']['checks']['price']['host_search_required'])
