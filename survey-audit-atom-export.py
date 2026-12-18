"""Compare arXiv Atom captures to a survey scraper export without rerunning a search.

Usage: python survey-audit-atom-export.py <one run output directory> [<another> ...]
Reads <run>/arxiv-audit/{queries.jsonl,responses/}, papers.csv and papers_dedup.csv.
"""
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

ATOM = '{http://www.w3.org/2005/Atom}'


def work_id(url):
    path = urlparse(url).path
    if not path.startswith('/abs/'):
        raise ValueError(f'Unexpected paper identifier: {url!r}')
    return re.sub(r'v[0-9]+$', '', path.removeprefix('/abs/'))


def ids_in_csv(path):
    with path.open(encoding='utf-8', newline='') as f:
        return [(row['query'], work_id(row['url'])) for row in csv.DictReader(f)]


def check(run):
    audit = run / 'arxiv-audit'
    entries = Counter()
    from_nonfinal_windows = set()
    read_pages = 0
    bad_counts = []
    with (audit / 'queries.jsonl').open(encoding='utf-8') as log:
        for line in log:
            event = json.loads(line)
            n = 0
            for page in event['pages']:
                raw = (audit / 'responses' / Path(page['path']).name).read_bytes()
                if hashlib.sha256(raw).hexdigest() != page['sha256']:
                    raise ValueError(f'Checksum mismatch for {page["path"]}')
                read_pages += 1
                for entry in ET.fromstring(raw).findall(ATOM + 'entry'):
                    ident = work_id(entry.findtext(ATOM + 'id', default=''))
                    if event['status'] == 'complete':
                        entries[(event['query'], ident)] += 1
                    else:
                        from_nonfinal_windows.add((event['query'], ident))
                    n += 1
            if event['status'] == 'complete' and n != event['reported_total']:
                bad_counts.append({'query': event['query'], 'start': event['start'], 'end': event['end'],
                                   'parsed_entries': n, 'reported_total': event['reported_total']})

    raw = Counter(ids_in_csv(run / 'papers.csv'))
    dedup = set(x[1] for x in ids_in_csv(run / 'papers_dedup.csv'))
    raw_ids = set(x[1] for x in raw)
    return {
        'atom_pages_checked': read_pages,
        'validated_atom_entry_count': entries.total(),
        'raw_export_entry_count': raw.total(),
        'raw_export_unique_work_ids': len(raw_ids),
        'dedup_export_unique_work_ids': len(dedup),
        'bad_validated_window_counts': bad_counts,
        'validated_atom_but_not_raw_export': [
            {'query': q, 'arxiv_id': ident, 'occurrences': n}
            for (q, ident), n in sorted((entries - raw).items())
        ],
        'raw_export_but_not_validated_atom': [
            {'query': q, 'arxiv_id': ident, 'occurrences': n}
            for (q, ident), n in sorted((raw - entries).items())
        ],
        'raw_export_ids_missing_from_title_dedup': sorted(raw_ids - dedup),
        'ids_seen_only_in_nonfinal_windows_in_their_query': sorted({ref[1] for ref in from_nonfinal_windows - entries.keys()}),
    }


if __name__ == '__main__':
    print(json.dumps({Path(name).name: check(Path(name)) for name in sys.argv[1:]}, indent=2))
