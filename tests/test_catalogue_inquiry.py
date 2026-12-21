"""Public commercial references are questions to vendors, not stock claims."""
import unittest
from lab_intake import build_draft, templates


class CatalogueInquiry(unittest.TestCase):
    def draft(self, product, **fields):
        answers = dict(quantity=1, **fields)
        return build_draft(product_id=product, answers=answers, country='DE', sentence='Quote request')['draft']

    def test_antibody_manual(self):
        for pid in ('primary_antibody','secondary_antibody'):
            for ref in (dict(product_name='Unlisted reference Q42'),dict(requested_rrid='AB_90755'),
                        dict(catalog_owner='Example supplier', catalog_id='ABC-001')):
                result = self.draft(pid, subtype='exact',unit='pack',pack_size=1,pack_unit='mg',**ref)
                self.assertIn('confirmation',result['preview'])
                self.assertEqual(result['lookup']['status'],'unavailable')
                for k,v in ref.items():
                    self.assertEqual(result['preview'][k],v)
            for ref in (dict(product_name='buyer@example.invalid'),dict(requested_rrid='bad'),
                        dict(catalog_id='ABC-001'),dict(product_name='Incomplete',pack_size=1),
                        dict(product_name='A',requested_rrid='AB_90755')):
                self.assertIsNone(self.draft(pid, subtype='exact',unit='pack' if 'pack_size' in ref else 'mg',**ref)['preview'])

    def test_goods(self):
        checked=0
        for pid,template in templates().items():
            if 'product_id' not in template or template.get('group')=='service':
                continue
            unit = next(f for f in template['fields'] if f['key']=='unit')
            choice = next(u for u in unit['choices'] if u not in ('box','pack','rack'))
            with self.subTest(pid=pid):
                r=self.draft(pid,catalog_owner='Example supplier',catalog_id='Q42',unit=choice)
                self.assertEqual(r['lookup']['status'],'unverified')
                self.assertIn('confirmation',r['preview'])
                self.assertNotIn('catalog_review',r['preview'])
            checked+=1
        self.assertEqual(checked,38)
