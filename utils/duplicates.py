import csv
import re
from pathlib import Path

from models.paper import Paper


def normalize_title(title):
    title = (title or "").lower().strip()
    title = re.sub(r"[^\w\s]", "", title)
    title = re.sub(r"\s+", " ", title)
    return title


def deduplicate_papers(papers: list[Paper]) -> list[Paper]:
    deduped: dict[str, Paper] = {}

    for paper in papers:
        normalized_title = normalize_title(paper.title)
        if not normalized_title:
            continue

        existing = deduped.get(normalized_title)
        if existing is None:
            deduped[normalized_title] = paper
            continue

        if paper.metadata_quality() > existing.metadata_quality():
            paper.merge_from(existing)
            deduped[normalized_title] = paper
        else:
            existing.merge_from(paper)

    return list(deduped.values())


def remove_duplicates_by_title(input_file, output_file):
    input_path = Path(input_file)
    if not input_path.exists():
        print(f"Skipping deduplication because {input_file} does not exist")
        return

    seen = set()
    unique_rows = []

    with open(input_file, "r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)

        for row in reader:
            normalized_title = normalize_title(row.get("title", ""))
            if normalized_title not in seen:
                seen.add(normalized_title)
                unique_rows.append(row)

    with open(output_file, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=reader.fieldnames)
        writer.writeheader()
        writer.writerows(unique_rows)

    print(f"Removed duplicates. Final count: {len(unique_rows)}. Saved to {output_file}")
