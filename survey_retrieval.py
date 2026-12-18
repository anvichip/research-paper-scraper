#!/usr/bin/env python3
"""Collect raw arXiv results reproducibly; record partial searches as failures."""
import argparse
import csv
import hashlib
import json
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

URL = "https://export.arxiv.org/api/query"
NS = {"a":"http://www.w3.org/2005/Atom","o":"http://a9.com/-/spec/opensearch/1.1/"}
DAY = timedelta(days=1)
COLUMNS = ["id","title","abstract","authors","published","updated","doi","query","window_start","window_end","raw_page"]
CAP = 2000
PAGE = 100

class Client:
    def __init__(self, output):
        self.output = output
        self.attempt = 0
        self.last = 0.0

    def fetch(self, params):
        for i in range(4):
            time.sleep(max(0, self.last + 3.1 - time.monotonic()))
            self.last = time.monotonic()
            self.attempt += 1
            try:
                req = Request(URL+"?"+urlencode(params), headers={"User-Agent":"survey-retrieval-audit/1.0"})
                with urlopen(req, timeout=30) as resp:
                    data = resp.read()
                path = f"page-{self.attempt:06}.xml"
                (self.output/path).write_bytes(data)
                return ET.fromstring(data), path, hashlib.sha256(data).hexdigest()
            except (HTTPError, URLError, TimeoutError) as e:
                if isinstance(e, HTTPError) and e.code not in (429, 500, 502, 503, 504):
                    raise
                if i == 3:
                    raise
                retry = getattr(e, "headers", {}).get("Retry-After", "") if getattr(e, "headers", None) else ""
                time.sleep(max(3.1 * 2**i, int(retry) if retry.isdigit() else 0))

def total(root):
    v = root.findtext("o:totalResults", namespaces=NS)
    if v is None or not v.strip().isdigit():
        raise ValueError("No valid totalResults")
    return int(v)

def parse(entry):
    text = lambda key: " ".join((entry.findtext(key, namespaces=NS) or "").split())
    ident, title = text("a:id"), text("a:title")
    if "/abs/" not in ident or not title:
        raise ValueError(f"Invalid arXiv entry: {ident!r}")
    return dict(id=ident,title=title,abstract=text("a:summary"),published=text("a:published"),
                updated=text("a:updated"),authors="; ".join(a.text or "" for a in entry.findall("a:author/a:name", NS)),
                doi=next((x.text or "" for x in entry if x.tag.endswith("}doi")), ""))

def collect(client, base, since, until, writer, log):
    term = f"({base}) AND submittedDate:[{since:%Y%m%d}0000 TO {until:%Y%m%d}2359]"
    params = dict(search_query=term,start=0,max_results=PAGE,sortBy="submittedDate",sortOrder="ascending")
    event = {"query":base,"effective_query":term,"start":str(since),"end":str(until),"pages":[],"returned":0}
    try:
        root,path,sha = client.fetch(params)
        event["pages"].append({"path":path,"sha256":sha,"start":0})
        expected = event["reported_total"] = total(root)
        if expected > CAP:
            if since == until:
                raise RuntimeError("Single day exceeds shard ceiling; split query by category or term")
            event["status"] = "split"
        else:
            seen = set()
            validated = []
            for off in range(0,max(1,expected),PAGE):
                if off:
                    root,path,sha = client.fetch(dict(params,start=off))
                    event["pages"].append({"path":path,"sha256":sha,"start":off})
                if total(root) != expected:
                    raise RuntimeError("Provider result count changed during pagination")
                entries = root.findall("a:entry", NS)
                if len(entries) != min(PAGE,expected-off):
                    raise RuntimeError(f"Unexpected page length {len(entries)} at offset {off}")
                for item in entries:
                    parsed = parse(item)
                    if parsed["id"] in seen:
                        raise RuntimeError(f"Duplicate within shard: {parsed['id']}")
                    seen.add(parsed["id"])
                    validated.append(dict(parsed,query=base,window_start=since,window_end=until,raw_page=path))
            for candidate in validated:
                writer.writerow(candidate)
                event["returned"] += 1
            event["status"] = "complete"
    except Exception as exc:
        event.update(status="failed",error=f"{type(exc).__name__}: {exc}")
    log.write(json.dumps(event,ensure_ascii=False)+"\n")
    log.flush()
    if event["status"] == "split":
        mid = since + (until-since)//2
        left = collect(client,base,since,mid,writer,log)
        right = collect(client,base,mid+DAY,until,writer,log)
        return left and right
    return event["status"] == "complete"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--query",action="append",required=True)
    p.add_argument("--from",dest="since",type=date.fromisoformat,required=True)
    p.add_argument("--through",type=date.fromisoformat,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    if args.since>args.through:
        p.error("--from is later than --through")
    args.out.mkdir(parents=True)
    pages=args.out/"responses"
    pages.mkdir()
    client=Client(pages)
    (args.out/"run.json").write_text(json.dumps(dict(provider=URL,started_utc=datetime.now(timezone.utc).isoformat(),queries=args.query,since=str(args.since),through=str(args.through),shard_ceiling=CAP,page_size=PAGE),indent=2)+"\n")
    with (args.out/"papers.csv").open("w",encoding="utf-8",newline="") as raw,(args.out/"queries.jsonl").open("w",encoding="utf-8") as log:
        writer=csv.DictWriter(raw,fieldnames=COLUMNS)
        writer.writeheader()
        completed=[collect(client,q,args.since,args.through,writer,log) for q in args.query]
    return 0 if all(completed) else 1

if __name__=="__main__":
    raise SystemExit(main())

# These searches seed the retrieval audit; they do not determine eligibility.
def phrases(*terms):
    return "(" + " OR ".join(f'{field}:"{term}"' for term in terms for field in ('ti','abs')) + ")"

RL = phrases("reinforcement learning")
MODEL = phrases("language model","language models","LLM","code generation")
SURVEY_QUERIES = (
    ("sql", phrases("text-to-sql") + " AND " + RL),
    ("formal-proof", phrases("proof assistant","theorem proving") + " AND " + RL),
    ("compiler-tests", phrases("compiler feedback","unit test feedback") + " AND " + phrases("language model","code generation")),
    ("verifier-errors", phrases("imperfect verifier","reward misspecification","verifier errors") + " AND " + phrases("verifiable rewards","RLVR")),
    ("instructions", phrases("instruction following") + " AND " + phrases("verification engineering","verifiable rewards")),
    ("interactive-agents", phrases("tool use","interactive environments","web agents","device control","multi-turn RL") + " AND " + RL + " AND " + MODEL),
    ("process-reward", phrases("process reward","process supervision","outcome-based feedback","credit assignment") + " AND " + RL + " AND " + MODEL),
    ("execution-retrieval", phrases("execution feedback","code generation","query rewriting","search engine") + " AND " + RL + " AND " + MODEL),
    ("early-text-proxies", phrases("summarization","sentence compression","text generation")
       + " AND " + RL + " AND " + phrases("entailment","reward","factual consistency","unlikelihood")),
    ("translation-feedback", phrases("machine translation","entity translation","multilingual translation")
       + " AND (" + RL + ' OR abs:"GRPO" OR ti:"GRPO") AND '
       + phrases("reward","verification","verifiable rewards","quality estimation")),
    ("structured-multimodal", phrases("table understanding","table reasoning","chart reasoning","table-to-latex")
       + " AND (" + RL + ' OR abs:"GRPO" OR ti:"GRPO") AND '
       + phrases("reward","verifiable","verification")),

)

def export_unique_arxiv_ids(input_csv, output_csv):
    """Keep distinct arXiv IDs even if titles collide; coalesce only their versions."""
    ids = {}
    with Path(input_csv).open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        for index, row in enumerate(reader):
            parsed = urlsplit(row["url"])
            ident = parsed.path.removeprefix("/abs/")
            known = parsed.hostname in {"arxiv.org", "www.arxiv.org", "export.arxiv.org"} and parsed.path.startswith("/abs/") and bool(ident)
            if known:
                match = re.search(r"v([0-9]+)$", ident)
                version = int(match[1]) if match else 0
                key = ("arxiv", ident[:match.start()] if match else ident)
            else:
                # Preserve malformed/unidentified rows rather than guessing an identity.
                version, key = 0, ("unidentified", index)
            priority = (row.get("query_status") == "complete", version)
            if key not in ids or priority > ids[key][0]:
                ids[key] = (priority, row)
        fields = reader.fieldnames
    with Path(output_csv).open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        writer.writerows(row for _, row in ids.values())
    return len(ids)


class IncompleteArxivSearch(RuntimeError):
    """Carries rows from fully validated sibling windows of a failed query."""
    def __init__(self, papers):
        super().__init__("Incomplete arXiv search. See arxiv-audit/queries.jsonl for incomplete windows.")
        self.papers = papers


class PaginatedArxivScraper:
    """Adapter for the normal scraper entry point. Errors are never empty success."""
    def __init__(self, *, cutoff=None, since=None, audit_dir=None):
        from tempfile import TemporaryDirectory
        self.cutoff = cutoff
        self.since = since or date(1991, 1, 1)
        self.audit_dir = Path(audit_dir) if audit_dir is not None else None
        self.tmp = TemporaryDirectory(prefix="arxiv-search-") if self.audit_dir is None else None
        root = self.audit_dir if self.audit_dir is not None else Path(self.tmp.name)
        self.raw = root / "responses"
        # Do not overwrite evidence in a previous run.
        self.raw.mkdir(exist_ok=False, parents=True)
        self.log = root / "queries.jsonl"
        self.client = Client(self.raw)

    def search(self, query):
        from models.paper import Paper
        first, last = self.since, self.cutoff or datetime.now(timezone.utc).date()
        # The previously documented form specifies complete UTC days.
        # Accept it without appending a second independent date constraint.
        m = re.search(r"\s+AND\s+submittedDate:\[(\d{8})0000\s+TO\s+(\d{8})2359\]\s*$",query,re.I)
        if m:
            first = max(first, datetime.strptime(m[1],"%Y%m%d").date())
            last = min(last, datetime.strptime(m[2],"%Y%m%d").date())
            query = query[:m.start()]
        elif re.search(r"submittedDate\s*:",query,re.I):
            raise ValueError("Use whole UTC days via --arxiv-since and --arxiv-cutoff, or a trailing submittedDate range")
        if first > last:
            raise ValueError("arXiv query has an empty date intersection")
        class Collector:
            def __init__(self): self.rows = []
            def writerow(self,row): self.rows.append(row)
        writer = Collector()
        with self.log.open("a",encoding="utf-8") as log:
            complete = collect(self.client,query,first,last,writer,log)
        result=[]
        for r in writer.rows:
            first_pub = r["published"][:10]
            result.append(Paper(r["title"],r["authors"].split("; ") if r["authors"] else [],r["abstract"],"arxiv",
                                r["id"],int(first_pub[:4]) if first_pub else None,
                                doi=r["doi"],publication_date=first_pub,
                                open_access_url=r["id"].replace("/abs/","/pdf/",1)))
        if not complete:
            raise IncompleteArxivSearch(result)
        return result
