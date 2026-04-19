import csv
import json

from scrapers.arxiv import ArxivScraper
from scrapers.dblp import DBLPScraper
# from scrapers.connected_papers import ConnectedPapersScraper
from scrapers.researchgate import ResearchGateScraper   
from scrapers.google_scholar import GoogleScholarScraper
from utils.duplicates import remove_duplicates_by_title

SCRAPERS = {
    "arxiv": ArxivScraper(),
    "dblp": DBLPScraper(),
    # "connected_papers": ConnectedPapersScraper(),
    "researchgate": ResearchGateScraper(),
    "google_scholar": GoogleScholarScraper()
}

def run_pipeline(keywords, sources):
    all_papers = []
    for keyword in keywords:
        for source in sources:
            scraper = SCRAPERS[source]
            try:
                papers = scraper.search(keyword)
                all_papers.extend(papers)
            except Exception as e:
                print(f"Error in {source} for '{keyword}': {e}")
    return all_papers

def save_to_csv(papers, filename="papers.csv"):
    if not papers:
        return
    keys = papers[0].to_dict().keys()
    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        for paper in papers:
            writer.writerow(paper.to_dict())
    print("Saved to papers.csv ✅")

if __name__ == "__main__":
    keywords = [
        "Reinforcement Learning in LLMs",
        "In-context Reinforcement Learning",
        "Reinforcement Learning Fine-tuning",
        "Reinforcement Pre-Training",
        "RPT",
        "RL"
    ]

    sources = [
        "arxiv",
        "dblp",
        "google_scholar",
        "researchgate"
    ]

    papers = run_pipeline(keywords, sources)
    print(f"Collected {len(papers)} papers")

    save_to_csv(papers, "papers.csv")
    remove_duplicates_by_title("papers.csv", "papers_dedup.csv")

   