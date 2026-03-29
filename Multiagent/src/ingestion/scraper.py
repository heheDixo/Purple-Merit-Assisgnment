import os
import re
import time
import json
import logging
from dataclasses import dataclass, asdict
from datetime import date
from pathlib import Path
from typing import Optional

import requests
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger(__name__)

RAW_DIR = Path("./data/raw")
PROCESSED_DIR = Path("./data/processed")
SOURCES_LOG = Path("./data/sources_log.json")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; PolicyResearchBot/1.0; "
        "+https://github.com/research)"
    )
}


@dataclass
class PolicyTarget:
    company: str
    category: str
    url: str
    region: str = "US"
    doc_type: str = "policy"


POLICY_TARGETS: list[PolicyTarget] = [

    PolicyTarget("amazon", "returns", "https://www.amazon.com/gp/help/customer/display.html?nodeId=GKM69DUUYKQWKWX7"),
    PolicyTarget("amazon", "shipping", "https://www.amazon.com/gp/help/customer/display.html?nodeId=GI7E3NZAVFZQ5UUT"),
    PolicyTarget("amazon", "cancellations", "https://www.amazon.com/gp/help/customer/display.html?nodeId=G9ZB37J4JBXHQXXX"),
    PolicyTarget("amazon", "promotions", "https://www.amazon.com/gp/help/customer/display.html?nodeId=G9JJEKRJH4RNYMTY"),
    PolicyTarget("amazon", "disputes", "https://www.amazon.com/gp/help/customer/display.html?nodeId=G2UQTSNFCN3CQJQL"),

    PolicyTarget("ebay", "returns", "https://www.ebay.com/help/policies/member-behavior-policies/return-policy?id=4201"),
    PolicyTarget("ebay", "shipping", "https://www.ebay.com/help/buying/returns-refunds/returns-refunds?id=4008"),
    PolicyTarget("ebay", "disputes", "https://www.ebay.com/help/policies/member-behavior-policies/buyer-protection?id=4204"),
    PolicyTarget("ebay", "cancellations", "https://www.ebay.com/help/buying/getting-help/order-cancel?id=4002"),

    PolicyTarget("walmart", "returns", "https://www.walmart.com/help/article/walmart-com-return-policy/1857780"),
    PolicyTarget("walmart", "shipping", "https://www.walmart.com/help/article/shipping-and-delivery/92"),
    PolicyTarget("walmart", "promotions", "https://www.walmart.com/help/article/promo-codes/5e4d8b4c-0e6b-4b4c-8b4c-5e4d8b4c0e6b"),
]


def _clean_html(soup: BeautifulSoup, company: str) -> str:

    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()


    main = (
        soup.find("main")
        or soup.find("article")
        or soup.find(id=re.compile(r"(content|main|policy)", re.I))
        or soup.find(class_=re.compile(r"(content|main|policy|help)", re.I))
        or soup.body
    )
    if main is None:
        main = soup

    lines = []
    for elem in main.find_all(["h1", "h2", "h3", "h4", "p", "li", "td"]):
        text = elem.get_text(" ", strip=True)
        if not text or len(text) < 20:
            continue
        tag = elem.name
        if tag == "h1":
            lines.append(f"\n# {text}\n")
        elif tag == "h2":
            lines.append(f"\n## {text}\n")
        elif tag in ("h3", "h4"):
            lines.append(f"\n### {text}\n")
        elif tag == "li":
            lines.append(f"- {text}")
        else:
            lines.append(text)

    return "\n".join(lines).strip()


def scrape_policy(target: PolicyTarget, delay: float = 2.0) -> Optional[str]:
    log.info(f"Scraping {target.company}/{target.category}: {target.url}")
    try:
        resp = requests.get(target.url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        log.warning(f"Failed to fetch {target.url}: {e}")
        return None


    raw_path = RAW_DIR / f"{target.company}_{target.category}.html"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_text(resp.text, encoding="utf-8")

    soup = BeautifulSoup(resp.text, "html.parser")
    cleaned = _clean_html(soup, target.company)

    if len(cleaned) < 200:
        log.warning(f"Too little content from {target.url} ({len(cleaned)} chars)")
        return None

    time.sleep(delay)
    return cleaned


def save_processed(text: str, target: PolicyTarget) -> Path:
    out_dir = PROCESSED_DIR / target.company
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{target.category}.md"
    header = (
        f"---\n"
        f"company: {target.company}\n"
        f"category: {target.category}\n"
        f"region: {target.region}\n"
        f"source_url: {target.url}\n"
        f"doc_type: {target.doc_type}\n"
        f"scraped_date: {date.today().isoformat()}\n"
        f"---\n\n"
    )
    out_path.write_text(header + text, encoding="utf-8")
    log.info(f"Saved {out_path} ({len(text)} chars)")
    return out_path


def run_scraper(targets: list[PolicyTarget] = POLICY_TARGETS) -> list[dict]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    sources = []
    for target in targets:
        text = scrape_policy(target)
        if text:
            path = save_processed(text, target)
            sources.append({
                **asdict(target),
                "file": str(path),
                "char_count": len(text),
                "scraped_date": date.today().isoformat(),
            })
        else:
            log.warning(f"Skipping {target.company}/{target.category} — scrape failed")


    SOURCES_LOG.parent.mkdir(parents=True, exist_ok=True)
    SOURCES_LOG.write_text(json.dumps(sources, indent=2), encoding="utf-8")
    log.info(f"Scraped {len(sources)}/{len(targets)} policies. Log: {SOURCES_LOG}")
    return sources


if __name__ == "__main__":
    run_scraper()
