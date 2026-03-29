import re
import yaml
from pathlib import Path
from typing import Optional
from dataclasses import dataclass


CHUNK_SIZE = 500
CHUNK_OVERLAP = 90


@dataclass
class PolicyChunk:
    chunk_id: str
    company: str
    policy_category: str
    section: str
    region: str
    source_url: str
    doc_type: str
    text: str


def _parse_frontmatter(content: str) -> tuple[dict, str]:
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            try:
                meta = yaml.safe_load(parts[1]) or {}
                return meta, parts[2].strip()
            except yaml.YAMLError:
                pass
    return {}, content


SECTION_PATTERN = re.compile(r"^(#{1,4})\s+(.+)$", re.MULTILINE)

EXCEPTION_PATTERNS = [
    re.compile(r"(except|unless|however|provided that|notwithstanding|excluding|not eligible)[^.]+\.", re.IGNORECASE),
    re.compile(r"(final sale|non-returnable|no refund|not covered|exception)[^.]+\.", re.IGNORECASE),
]


def _split_into_sections(text: str) -> list[tuple[str, str]]:
    matches = list(SECTION_PATTERN.finditer(text))
    if not matches:
        return [("General", text)]

    sections = []
    for i, match in enumerate(matches):
        title = match.group(2).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            sections.append((title, body))


    pre = text[: matches[0].start()].strip()
    if pre:
        sections.insert(0, ("Introduction", pre))

    return sections


def _exception_boundary(text: str, pos: int) -> bool:
    for pat in EXCEPTION_PATTERNS:
        for m in pat.finditer(text):
            if m.start() < pos < m.end():
                return True
    return False


def _split_section(section_text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    if len(section_text) <= size:
        return [section_text]

    chunks = []
    start = 0
    while start < len(section_text):
        end = min(start + size, len(section_text))

        if end < len(section_text) and _exception_boundary(section_text, end):

            next_period = section_text.find(".", end)
            if next_period != -1 and next_period - end < 200:
                end = next_period + 1


        if end < len(section_text):

            for punct in [". ", ".\n", "\n\n"]:
                idx = section_text.rfind(punct, start + overlap, end)
                if idx != -1:
                    end = idx + len(punct)
                    break

        chunk = section_text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(section_text):
            break
        start = max(start + 1, end - overlap)

    return chunks


def chunk_document(file_path: Path) -> list[PolicyChunk]:
    content = file_path.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(content)

    company = meta.get("company", file_path.parent.name)
    category = meta.get("category", file_path.stem)
    region = meta.get("region", "US")
    source_url = meta.get("source_url", "")
    doc_type = meta.get("doc_type", "policy")

    sections = _split_into_sections(body)
    chunks: list[PolicyChunk] = []

    for section_title, section_body in sections:
        sub_chunks = _split_section(section_body)
        for i, sub in enumerate(sub_chunks):
            prefix = f"[Company: {company.title()} | Category: {category.title()} | Section: {section_title}]\n"
            full_text = prefix + sub

            chunk_id = f"{company}-{category}-{_slugify(section_title)}-{i}"
            chunks.append(
                PolicyChunk(
                    chunk_id=chunk_id,
                    company=company,
                    policy_category=category,
                    section=section_title,
                    region=region,
                    source_url=source_url,
                    doc_type=doc_type,
                    text=full_text,
                )
            )

    return chunks


def chunk_all_documents(processed_dir: Path) -> list[PolicyChunk]:
    all_chunks: list[PolicyChunk] = []
    md_files = list(processed_dir.rglob("*.md"))
    for path in md_files:
        try:
            chunks = chunk_document(path)
            all_chunks.extend(chunks)
        except Exception as e:
            print(f"Warning: failed to chunk {path}: {e}")
    return all_chunks


def _slugify(text: str) -> str:
    slug = re.sub(r"[^\w\s-]", "", text.lower())
    slug = re.sub(r"[\s_]+", "-", slug).strip("-")
    return slug[:40]
