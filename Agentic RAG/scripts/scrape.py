import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ingestion.scraper import run_scraper


def main():
    print("=" * 60)
    print("MIT Course Catalog — Web Scraper")
    print("=" * 60)
    print()
    print("Targets:")
    print("  - catalog.mit.edu/subjects/6/  (EECS)")
    print("  - catalog.mit.edu/subjects/18/ (Math)")
    print("  - Degree charts: 6-2, 6-3, 6-4")
    print("  - Policies: grades, GIR")
    print()

    summary = run_scraper(delay=1.5)

    print()
    print("=" * 60)
    print("Scraping complete!")
    print(f"  Pages fetched:     {summary['pages_fetched']}")
    print(f"  Courses extracted: {summary['courses_extracted']}")
    print(f"  Errors:            {summary['errors']}")
    print()
    print("Next step: python scripts/ingest.py")
    print("=" * 60)


if __name__ == "__main__":
    main()
