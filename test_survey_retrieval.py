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


class CommandLineRetrievalTests(unittest.TestCase):
    def test_incomplete_query_keeps_only_validated_sibling(self):
        import csv
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import main

        def fetch(_client, params):
            query, off = params['search_query'], params['start']
            if '202506010000 TO 202506022359' in query:
                expected, id = 3, '2506.00001'
            elif '202506010000 TO 202506012359' in query:
                expected, id = 1, '2506.00001'
            elif '202506020000 TO 202506022359' in query:
                if off: raise TimeoutError("fixture timeout on second page")
                expected, id = 2, '2506.00002'
            else: raise AssertionError(query)
            xml = f'''<feed xmlns="http://www.w3.org/2005/Atom"
              xmlns:o="http://a9.com/-/spec/opensearch/1.1/">
              <o:totalResults>{expected}</o:totalResults>
              <entry><id>https://arxiv.org/abs/{id}</id><title>Paper {id}</title>
              <published>2025-06-01T00:00:00Z</published></entry></feed>'''
            return ET.fromstring(xml), 'fixture.xml', 'fixture-hash'
        with TemporaryDirectory() as directory, patch.object(r,'PAGE',1), patch.object(r,'CAP',2), patch.object(r.Client,'fetch',fetch):
            args=['main.py','--source','arxiv','--query','ti:RL','--arxiv-since','2025-06-01','--arxiv-cutoff','2025-06-02','--output-dir',directory]
            with patch('sys.argv',args):
                self.assertEqual(main.main(),1)
            root=Path(directory)
            for name in ('papers.csv','papers_dedup.csv'):
                with (root/name).open() as f: rows=list(csv.DictReader(f))
                self.assertEqual(len(rows),1)
                self.assertTrue(rows[0]['url'].endswith('2506.00001'))
                self.assertEqual(rows[0]['query_status'],'partial')
            with (root/'search_log.csv').open() as f: log=list(csv.DictReader(f))
            self.assertEqual((log[0]['retrieved_count'],log[0]['query_status']),('1','partial'))
            shard_log=[json.loads(z) for z in (root/'arxiv-audit'/'queries.jsonl').read_text().splitlines()]
            self.assertEqual([(e['status'],e['returned']) for e in shard_log],[('split',0),('complete',1),('failed',0)])

class ExportIdentityTests(unittest.TestCase):
    def test_same_title_distinct_ids_are_not_merged(self):
        import csv
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            source = Path(directory) / "papers.csv"
            target = Path(directory) / "dedup.csv"
            source.write_text(
                "title,url,query_status\n"
                "Same title,http://arxiv.org/abs/2506.00001v1,partial\n"
                "Same title,https://arxiv.org/abs/2506.00002v1,complete\n"
                "Updated title,https://arxiv.org/abs/2506.00001v2,complete\n"
                "Later draft,https://arxiv.org/abs/2506.00001v3,partial\n",
                encoding="utf-8",
            )
            self.assertEqual(r.export_unique_arxiv_ids(source, target), 2)
            with target.open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(
                [(row["title"], row["url"].rsplit("/", 1)[-1]) for row in rows],
                [("Updated title", "2506.00001v2"), ("Same title", "2506.00002v1")],
            )


if __name__=='__main__': unittest.main()
