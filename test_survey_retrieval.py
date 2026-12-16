import io, json, unittest
from datetime import date
from unittest.mock import patch
from xml.etree import ElementTree as ET
import survey_retrieval as r
class CollectorTests(unittest.TestCase):
    def run_case(self, fetch, start=date(2025,6,1), stop=date(2025,6,1)):
        class Fake:
            def fetch(self, p):
                expected, ids = fetch(p)
                entries = ''.join(
                    '<entry><id>https://arxiv.org/abs/'+i+'</id><title>A paper '+i+'</title>'
                    '<summary> Verifiable reward </summary><published>2025-06-01T02:00:00Z</published></entry>'
                    for i in ids
                )
                atom = '<feed xmlns="http://www.w3.org/2005/Atom" xmlns:o="http://a9.com/-/spec/opensearch/1.1/"><o:totalResults>'+str(expected)+'</o:totalResults>'+entries+'</feed>'
                return ET.fromstring(atom), 'fake.xml', 'sha'
        class Writer:
            def __init__(self): self.rows=[]
            def writerow(self, row): self.rows.append(row)
        w, log=Writer(), io.StringIO()
        ok=r.collect(Fake(),'ti:"RL"',start,stop,w,log)
        return ok,w.rows,[json.loads(x) for x in log.getvalue().splitlines()]
    def test_pages_to_reported_total(self):
        with patch.object(r,'PAGE',2):
            ok,rows,logs=self.run_case(lambda p:(3,['2506.00001','2506.00002'] if p['start']==0 else ['2506.00003']))
        self.assertTrue(ok)
        self.assertEqual(len(rows),3)
        self.assertEqual([p['start'] for p in logs[0]['pages']],[0,2])
    def test_splits_without_gaps_or_mutating_query(self):
        def fetch(p):
            q=p['search_query']
            if '202506010000 TO 202506022359' in q:
                return 3,['2506.00001']
            if '202506010000 TO 202506012359' in q:
                return 1,['2506.00001']
            if '202506020000 TO 202506022359' in q:
                return 1,['2506.00002']
            raise AssertionError(q)
        with patch.object(r,'CAP',2):
            ok,rows,logs=self.run_case(fetch,stop=date(2025,6,2))
        self.assertTrue(ok)
        self.assertEqual([l['status'] for l in logs],['split','complete','complete'])
        self.assertEqual(len(rows),2)
    def test_short_page_is_not_success(self):
        ok, rows, logs=self.run_case(lambda p:(2,['2506.00001']))
        self.assertFalse(ok)
        self.assertEqual(logs[0]['status'],'failed')
    def test_repeated_record_is_not_success(self):
        with patch.object(r,'PAGE',1):
            ok, rows, logs=self.run_case(lambda p:(2,['2506.00001']))
        self.assertFalse(ok)
        self.assertIn('Duplicate',logs[0]['error'])
    def test_provider_count_drift_is_not_success(self):
        with patch.object(r,'PAGE',1):
            ok, rows, logs=self.run_case(lambda p:(2 if p['start']==0 else 3,['2506.00001']))
        self.assertFalse(ok)
        self.assertIn('changed',logs[0]['error'])
if __name__=='__main__': unittest.main()
