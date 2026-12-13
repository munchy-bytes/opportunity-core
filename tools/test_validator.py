"""Offline regression tests for starter validator; no real offers."""
import json,tempfile,shutil,unittest
from pathlib import Path
from validate import ROOT,validate,dt
NOW=dt('2026-12-14T12:00:00Z')
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);shutil.copytree(ROOT/'examples',self.p,dirs_exist_ok=True)
    def tearDown(self):self.tmp.cleanup()
    def change(self,name,fn):
        p=self.p/(name+'.json');x=json.loads(p.read_text());fn(x);p.write_text(json.dumps(x))
    def test_seed(self):self.assertFalse(validate(ROOT/'data',NOW))
    def test_examples(self):self.assertFalse(validate(self.p,NOW))
    def test_duplicate(self):
        self.change('opportunities',lambda x:x.append(x[0]));self.assertTrue(any('duplicate' in e for e in validate(self.p,NOW)))
    def test_invalid_field(self):
        self.change('opportunities',lambda x:x[0]['details'].update(discount_percent=110));self.assertTrue(validate(self.p,NOW))
    def test_enabled_unreviewed(self):
        self.change('sources',lambda x:x[0].update(enabled=True));self.assertTrue(any('approved access' in e for e in validate(self.p,NOW)))
    def test_unverified_publish(self):
        self.change('opportunities',lambda x:x[1]['publication'].update(status='published'));e=validate(self.p,NOW);self.assertTrue(any('cash payment' in z for z in e));self.assertTrue(any('primary evidence' in z for z in e))
    def test_wrong_reference(self):
        self.change('opportunities',lambda x:x[0].update(program_id='prog-missing'));self.assertTrue(any('entity reference' in e for e in validate(self.p,NOW)))
    def test_fixed_date_missing(self):
        self.change('opportunities',lambda x:x[0]['application']['deadline'].update(kind='fixed'));self.assertTrue(any('exactly one' in e for e in validate(self.p,NOW)))
    def make_publishable_writing(self):
        self.change('sources',lambda x:x[0].update(role='primary',access_status='allowed',reuse_status='metadata_allowed',reviewed_at='2026-12-14T00:00:00Z',reviewer='synthetic-reviewer',terms_url='https://example.org/terms'))
        def promote(x):
            r=x[1];r['lifecycle']='rolling';r['eligibility']['geography']='global';r['application']['apply_url']='https://example.org/apply';r['application']['deadline']['kind']='rolling';r['verification'].update(status='automated',last_attempt='2026-12-14T00:00:00Z',last_verified='2026-12-14T00:00:00Z');r['publication']['status']='published';r['details']['compensation_status']='confirmed_paid';r['details']['compensation'].update(unit='article',basis='not_applicable');r['evidence']=[dict(source_id='src-example',url='https://example.org/',locator='Synthetic section',observed_at='2026-12-14T00:00:00Z',paths=['/title','/organization_id','/application/apply_url','/application/deadline','/lifecycle','/eligibility','/details/subtype','/details/compensation_status','/details/compensation'],observation='Synthetic support only',relation='supports')]
        self.change('opportunities',promote)
    def test_valid_synthetic_publication(self):
        self.make_publishable_writing();self.assertFalse(validate(self.p,NOW))
    def test_stale_synthetic_publication(self):
        self.make_publishable_writing();self.assertTrue(any('stale verification' in e for e in validate(self.p,dt('2027-02-15T12:00:00Z'))))
    def test_conflict(self):
        self.make_publishable_writing()
        self.change('opportunities',lambda x:x[1]['evidence'].append({**x[1]['evidence'][0],'relation':'contradicts'}))
        self.assertTrue(any('contradiction' in e for e in validate(self.p,NOW)))
if __name__=='__main__':unittest.main()
