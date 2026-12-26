"""Bounded, traceable market documents used to condition synthetic personas."""

import hashlib
import re
from datetime import date

MAX_REPORTS = 3
MAX_TEXT_CHARS = 30000


class MarketContextError(ValueError):
    pass


def build_market_documents(manifest, extracted_documents):
    try:
        return _build_market_documents(manifest, extracted_documents)
    except ValueError as exc:
        raise MarketContextError(str(exc)) from exc


def _build_market_documents(manifest, extracted_documents):
    if not isinstance(manifest, list) or not 1 <= len(manifest) <= MAX_REPORTS:
        raise ValueError("Chỉ nhận từ 1 đến 3 báo cáo thị trường mỗi nghiên cứu.")
    documents = []
    seen = set()
    for item in manifest:
        if not isinstance(item, dict):
            raise ValueError("Thông tin nguồn báo cáo không hợp lệ.")
        filename = item.get("filename", "")
        if not isinstance(filename, str) or not re.fullmatch(r"market-report-[1-3]\.(pdf|txt|md|markdown)", filename) or filename in seen:
            raise ValueError("Tên file báo cáo bị trùng hoặc không hợp lệ.")
        seen.add(filename)
        metadata = {}
        for field in ("title", "publisher", "market"):
            value = item.get(field)
            if not isinstance(value, str) or not value.strip() or len(value) > 300:
                raise ValueError("Cần tên báo cáo, nguồn phát hành và thị trường áp dụng (tối đa 300 ký tự mỗi trường).")
            metadata[field] = value.strip()
        published = item.get("published_date", "")
        if not isinstance(published, str):
            raise ValueError("Ngày báo cáo không hợp lệ.")
        if published:
            try:
                date.fromisoformat(published)
            except ValueError as exc:
                raise ValueError("Ngày báo cáo phải có dạng YYYY-MM-DD.") from exc
        matches = [doc for doc in extracted_documents if doc.get("filename") == filename]
        if len(matches) != 1 or not isinstance(matches[0].get("text"), str) or not matches[0]["text"].strip():
            raise ValueError(f"Không đọc được nội dung {metadata['title']}. Hãy dùng PDF có văn bản, TXT hoặc Markdown.")
        text = matches[0]["text"].strip()
        documents.append({**metadata, "source_id": f"market_{len(documents) + 1}",
                          "filename": filename, "published_date": published,
                          "text": text, "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()})
    if sum(len(doc["text"]) for doc in documents) > MAX_TEXT_CHARS:
        raise ValueError("Báo cáo vượt 30.000 ký tự trích xuất. Hãy tải phần liên quan hoặc bản tóm tắt có nguồn để hạn chế tải model.")
    return documents


def validate_grounding(grounding, personas, documents):
    """Verify citations exist; this does not certify that a source's claims are true."""
    if not isinstance(grounding, list) or len(grounding) != len(personas):
        raise ValueError("grounding must have one entry per persona")
    sources = {doc["source_id"]: doc["text"] for doc in documents}
    expected = {persona["name"] for persona in personas}
    seen = set()
    for item in grounding:
        if not isinstance(item, dict) or set(item) != {"name", "evidence", "assumptions"}:
            raise ValueError("grounding entries require name, evidence and assumptions")
        name = item["name"]
        if not isinstance(name, str) or name not in expected or name in seen:
            raise ValueError("grounding must match distinct persona names")
        seen.add(name)
        evidence = item["evidence"]
        if not isinstance(evidence, list) or len(evidence) > 3:
            raise ValueError("Each persona may cite up to three excerpts")
        for citation in evidence:
            if not isinstance(citation, dict):
                raise ValueError("Market citation must be an object")
            source_id, quote = citation.get("source_id"), citation.get("quote")
            if not isinstance(source_id, str) or source_id not in sources or not isinstance(quote, str) or not 15 <= len(quote.strip()) <= 500:
                raise ValueError("Market citations require a valid source and 15–500 character excerpt")
            if " ".join(quote.split()) not in " ".join(sources[source_id].split()):
                raise ValueError("Market citation was not found in the supplied source")
        assumptions = item["assumptions"]
        if not isinstance(assumptions, list) or not 1 <= len(assumptions) <= 6 or any(
            not isinstance(value, str) or not value.strip() or len(value) > 300 for value in assumptions
        ):
            raise ValueError("List 1–6 assumptions per persona, including fictional identity")


def market_provenance(documents, grounding):
    return {"mode": "market_documents", "source_verification": "user_supplied_not_independently_verified",
            "sources": [{key: value for key, value in doc.items() if key != "text"} for doc in documents],
            "grounding": grounding,
            "grounded_personas": sum(bool(item["evidence"]) for item in grounding),
            "trained_model": False}
