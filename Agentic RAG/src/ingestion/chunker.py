import hashlib
import os
import re
from typing import Optional
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from src.config import CHUNK_SIZE, CHUNK_OVERLAP, DATA_DIR, DATA_PROCESSED_DIR


def _make_chunk_id(course_code: str, section: str, index: int) -> str:
    safe_code = re.sub(r"[^\w]", "_", course_code) if course_code else "doc"
    safe_section = re.sub(r"[^\w]", "_", section)[:20] if section else "content"
    return f"{safe_code}-{safe_section}-{index}"


def _content_hash(text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()[:8]


class CourseCatalogSplitter:

    def __init__(
        self,
        chunk_size: int = CHUNK_SIZE,
        chunk_overlap: int = CHUNK_OVERLAP,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " "],
            keep_separator=True,
            strip_whitespace=True,
        )

    def _extract_course_code(self, text: str) -> str:
        m = re.search(r"\b([\d]+[.\-][\w]+[A-Z]?)\b", text[:200])
        return m.group(1) if m else ""

    def _extract_title(self, text: str) -> str:
        m = re.match(r"Course:\s*[\d.\-\w]+\s*[—-]\s*(.+)", text)
        if m:
            return m.group(1).strip()[:80]
        m2 = re.match(r"#\s*(.+?)[\n$]", text)
        if m2:
            return m2.group(1).strip()[:80]
        return text[:60].strip()

    def _determine_section(self, text: str) -> str:
        lower = text.lower()
        if "prereq" in lower:
            return "Prerequisites"
        if "coreq" in lower:
            return "Corequisites"
        if "description" in lower or "introduces" in lower or "covers" in lower:
            return "Description"
        if "units" in lower or "credits" in lower:
            return "Credits"
        return "Content"

    def split_document(self, doc: Document) -> list[Document]:
        text = doc.page_content
        base_meta = dict(doc.metadata)
        doc_type = base_meta.get("doc_type", base_meta.get("document_type", "course"))
        source_url = base_meta.get("source_url", "")
        department = base_meta.get("department", "")

        if doc_type == "course":
            return self._split_course_doc(text, base_meta, source_url, department)
        else:
            return self._split_generic_doc(text, base_meta, doc_type, source_url, department)

    def _split_course_doc(
        self, text: str, base_meta: dict, source_url: str, department: str
    ) -> list[Document]:

        blocks = re.split(r"\n---\n", text)
        chunks = []

        for block in blocks:
            block = block.strip()
            if not block:
                continue

            course_code = self._extract_course_code(block)
            title = self._extract_title(block)

            if len(block) <= self.chunk_size:

                section = self._determine_section(block)
                chunk_id = _make_chunk_id(course_code, section, 0)
                meta = {
                    **base_meta,
                    "chunk_id": chunk_id,
                    "course_id": course_code,
                    "page_title": title,
                    "section": section,
                    "department": department,
                    "source_url": source_url,
                    "doc_type": "course",
                }
                chunks.append(Document(page_content=block, metadata=meta))
            else:

                header = f"[{course_code} - {title}]\n"
                sub_chunks = self._splitter.split_text(block)
                for i, sub in enumerate(sub_chunks):
                    content = header + sub
                    section = self._determine_section(sub)
                    chunk_id = _make_chunk_id(course_code, section, i)
                    meta = {
                        **base_meta,
                        "chunk_id": chunk_id,
                        "course_id": course_code,
                        "page_title": title,
                        "section": section,
                        "department": department,
                        "source_url": source_url,
                        "doc_type": "course",
                    }
                    chunks.append(Document(page_content=content, metadata=meta))

        return chunks

    def _split_generic_doc(
        self,
        text: str,
        base_meta: dict,
        doc_type: str,
        source_url: str,
        department: str,
    ) -> list[Document]:
        title = self._extract_title(text)
        sub_texts = self._splitter.split_text(text)
        chunks = []
        for i, sub in enumerate(sub_texts):
            section = self._determine_section(sub)
            chunk_id = _make_chunk_id(title[:20], section, i)
            meta = {
                **base_meta,
                "chunk_id": chunk_id,
                "course_id": "",
                "page_title": title,
                "section": section,
                "department": department,
                "source_url": source_url,
                "doc_type": doc_type,
            }
            chunks.append(Document(page_content=sub, metadata=meta))
        return chunks

    def split_documents(self, documents: list[Document]) -> list[Document]:
        all_chunks = []
        for doc in documents:
            all_chunks.extend(self.split_document(doc))
        return all_chunks


def load_markdown_documents(data_dir: Optional[str] = None) -> list[Document]:
    import re as _re

    if data_dir is None:
        data_dir = DATA_DIR

    documents = []
    for root, _, files in os.walk(data_dir):
        for fname in sorted(files):
            if not fname.endswith(".md"):
                continue
            fpath = os.path.join(root, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                raw = f.read()


            if "courses" in root:
                doc_type = "course"
                dept = "EECS" if "6_" in fname else "Math"
            elif "programs" in root:
                doc_type = "program"
                dept = "EECS"
            elif "policies" in root:
                doc_type = "policy"
                dept = ""
            else:
                doc_type = "unknown"
                dept = ""

            url_m = _re.search(r"\*\*URL:\*\*\s*(https?://\S+)", raw)
            source_url = url_m.group(1) if url_m else ""

            title_m = _re.match(r"#\s*(.+?)(?:\n|$)", raw)
            title = title_m.group(1).strip() if title_m else fname

            code_m = _re.search(r"#\s*([\d]+[.\-][\w]+)", raw)
            course_code = code_m.group(1) if code_m else ""

            meta = {
                "source": fpath,
                "source_url": source_url,
                "doc_type": doc_type,
                "document_type": doc_type,
                "section_heading": title,
                "page_title": title,
                "department": dept,
                "course_id": course_code,
            }
            documents.append(Document(page_content=raw, metadata=meta))

    return documents


def load_processed_documents(processed_dir: Optional[str] = None) -> list[Document]:
    if processed_dir is None:
        processed_dir = DATA_PROCESSED_DIR

    if not os.path.isdir(processed_dir):
        return []

    documents = []
    for fname in sorted(os.listdir(processed_dir)):
        if not fname.endswith(".txt"):
            continue
        fpath = os.path.join(processed_dir, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            text = f.read()

        if "program" in fname:
            doc_type = "program"
        elif "policy" in fname:
            doc_type = "policy"
        else:
            doc_type = "course"

        dept = "EECS" if "eecs" in fname or "_6" in fname else ("Math" if "math" in fname else "")

        meta = {
            "source": fpath,
            "source_url": "",
            "doc_type": doc_type,
            "document_type": doc_type,
            "section_heading": fname.replace("_", " ").replace(".txt", ""),
            "page_title": fname.replace("_", " ").replace(".txt", ""),
            "department": dept,
            "course_id": "",
        }
        documents.append(Document(page_content=text, metadata=meta))

    return documents
