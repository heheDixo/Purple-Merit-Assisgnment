import os
import re
import time
import requests
from bs4 import BeautifulSoup
from src.config import DATA_RAW_DIR, DATA_PROCESSED_DIR


BASE_URL = "https://catalog.mit.edu"


SCRAPE_TARGETS = [

    ("/subjects/6/", "course", "eecs_6"),

    ("/subjects/18/", "course", "math_18"),

    ("/degree-charts/computer-science-engineering-course-6-3/", "program", "program_6_3"),
    ("/degree-charts/computer-science-artificial-intelligence-decision-making-course-6-4/", "program", "program_6_4"),
    ("/degree-charts/electrical-engineering-and-computer-science-course-6-2/", "program", "program_6_2"),

    ("/mit/procedures/academic-performance-grades/", "policy", "policy_grades"),
    ("/mit/undergraduate-education/general-institute-requirements/", "policy", "policy_gir"),
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (educational research bot; "
        "MIT Course Planning Assistant — Purple Merit assessment)"
    )
}


def fetch_page(url: str) -> str | None:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        return resp.text
    except requests.RequestException as e:
        print(f"  ERROR fetching {url}: {e}")
        return None


def parse_course_blocks(html: str, source_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    courses = []

    for block in soup.find_all(class_="courseblock"):
        title_el = block.find(class_="courseblocktitle")
        desc_el = block.find(class_="courseblockdesc")

        if not title_el:
            continue

        title_text = title_el.get_text(" ", strip=True)

        m = re.match(r"^([\d]+[.\-][\w]+[A-Z]?)\s+(.+)$", title_text)
        course_code = m.group(1) if m else ""
        course_name = m.group(2) if m else title_text

        desc_text = desc_el.get_text(" ", strip=True) if desc_el else ""


        credits_match = re.search(r"(\d+(?:-\d+)?)\s+units?", desc_text, re.IGNORECASE)
        credits = credits_match.group(0) if credits_match else ""


        prereq_match = re.search(r"Prereq(?:uisite)?[s]?:\s*(.+?)(?:Coreq|$)", desc_text, re.IGNORECASE | re.DOTALL)
        prereqs = prereq_match.group(1).strip() if prereq_match else ""

        coreq_match = re.search(r"Coreq(?:uisite)?[s]?:\s*(.+?)(?:Prereq|$)", desc_text, re.IGNORECASE | re.DOTALL)
        coreqs = coreq_match.group(1).strip() if coreq_match else ""

        raw_text = block.get_text("\n", strip=True)

        courses.append(
            {
                "course_code": course_code,
                "title": course_name,
                "credits": credits,
                "prereqs": prereqs,
                "coreqs": coreqs,
                "description": desc_text,
                "source_url": source_url,
                "raw_text": raw_text,
            }
        )

    return courses


def parse_program_page(html: str, source_url: str) -> str:
    soup = BeautifulSoup(html, "html.parser")


    for tag in soup.find_all(["nav", "header", "footer", "script", "style"]):
        tag.decompose()

    main = soup.find("main") or soup.find(id="main-content") or soup.find("article") or soup.body
    return main.get_text("\n", strip=True) if main else soup.get_text("\n", strip=True)


def course_to_text(course: dict) -> str:
    lines = [
        f"Course: {course['course_code']} — {course['title']}",
        f"Credits: {course['credits']}" if course["credits"] else "",
        f"Prerequisites: {course['prereqs']}" if course["prereqs"] else "Prerequisites: None",
        f"Corequisites: {course['coreqs']}" if course["coreqs"] else "",
        f"Description: {course['description']}",
        f"Source URL: {course['source_url']}",
    ]
    return "\n".join(line for line in lines if line)


def run_scraper(delay: float = 1.5) -> dict:
    os.makedirs(DATA_RAW_DIR, exist_ok=True)
    os.makedirs(DATA_PROCESSED_DIR, exist_ok=True)

    summary = {"pages_fetched": 0, "courses_extracted": 0, "errors": 0}

    for url_path, doc_type, prefix in SCRAPE_TARGETS:
        full_url = BASE_URL + url_path
        print(f"  Fetching {full_url} ...")

        html = fetch_page(full_url)
        if not html:
            summary["errors"] += 1
            continue


        raw_path = os.path.join(DATA_RAW_DIR, f"{prefix}.html")
        with open(raw_path, "w", encoding="utf-8") as f:
            f.write(html)


        processed_path = os.path.join(DATA_PROCESSED_DIR, f"{prefix}.txt")

        if doc_type == "course":
            courses = parse_course_blocks(html, full_url)
            summary["courses_extracted"] += len(courses)
            text_blocks = [course_to_text(c) for c in courses]
            processed_text = "\n\n---\n\n".join(text_blocks)
        else:
            processed_text = parse_program_page(html, full_url)

        with open(processed_path, "w", encoding="utf-8") as f:
            f.write(processed_text)

        summary["pages_fetched"] += 1
        print(f"    Saved: {raw_path}")

        time.sleep(delay)

    return summary
