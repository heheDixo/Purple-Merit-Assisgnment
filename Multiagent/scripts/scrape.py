import sys
import os


sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ingestion.scraper import run_scraper, POLICY_TARGETS

if __name__ == "__main__":
    print("Starting e-commerce policy scraper...")
    sources = run_scraper(POLICY_TARGETS)
    print(f"\nDone. Scraped {len(sources)} policy documents.")
    total_chars = sum(s.get("char_count", 0) for s in sources)
    print(f"Total content: {total_chars:,} characters")
    print("\nSources:")
    for s in sources:
        print(f"  [{s['company']}] {s['category']}: {s['char_count']:,} chars → {s['file']}")
