import csv
import re

def normalize_title(title):
    title = title.lower().strip()

    # remove punctuation
    title = re.sub(r"[^\w\s]", "", title)

    # collapse multiple spaces
    title = re.sub(r"\s+", " ", title)

    return title

def remove_duplicates_by_title(input_file, output_file):
    seen = set()
    unique_rows = []

    with open(input_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            title = row.get("title", "")

            # Normalize title
            normalized_title = normalize_title(title)

            if normalized_title not in seen:
                seen.add(normalized_title)
                unique_rows.append(row)

    # Write deduplicated data
    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=reader.fieldnames)
        writer.writeheader()
        writer.writerows(unique_rows)

    print(f"Removed duplicates. Final count: {len(unique_rows)}. Saved to {output_file}")