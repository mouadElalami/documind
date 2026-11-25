"""BM25 (Best Matching 25) ranking and retrieval engine for DocuMind documents.

Calculates Okapi BM25 relevance scores over extracted document fields, line items,
file names, and OCR text, returning ranked documents with match snippets.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from typing import Any


def normalize_text(text: str) -> str:
    """Lower-case, normalize unicode accents, and strip non-alphanumeric noise."""
    if not text:
        return ""
    # Remove accents (e.g., é -> e, ç -> c)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower()


def tokenize(text: str) -> list[str]:
    """Tokenize normalized text into alphanumeric words/tokens."""
    clean = normalize_text(text)
    return re.findall(r"[a-z0-9]+", clean)


def document_to_searchable_text(doc: dict[str, Any]) -> str:
    """Extract all meaningful searchable text from a history row or extraction result."""
    parts: list[str] = []

    # File name and doc type
    if "file" in doc:
        parts.append(str(doc["file"]))
    if "doc_type" in doc:
        parts.append(str(doc["doc_type"]))

    # Parse result payload if string
    result = doc.get("result")
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except (ValueError, TypeError):
            result = {}
    elif not isinstance(result, dict):
        result = doc

    # Extracted fields (label + text)
    for f in result.get("fields", []):
        if isinstance(f, dict):
            label = f.get("label", "")
            val = f.get("text", "")
            if val:
                parts.append(f"{label} {val}")

    # Line items (description, qty, price, amount)
    for it in result.get("items", []):
        if isinstance(it, dict):
            desc = it.get("description", "")
            amt = it.get("amount", "")
            qty = it.get("qty", "")
            if desc:
                parts.append(f"item: {desc} {qty} {amt}")

    # Row summaries
    row = result.get("row", {})
    if isinstance(row, dict):
        for k, v in row.items():
            if v and isinstance(v, str):
                parts.append(f"{k}: {v}")

    # Pages OCR words if available
    for p in result.get("pages", []):
        if isinstance(p, dict) and "text" in p:
            parts.append(p["text"])

    return " \n ".join(parts)


def extract_snippet(text: str, query_tokens: list[str], max_chars: int = 140) -> str:
    """Find the best text snippet surrounding the matched query terms."""
    if not text or not query_tokens:
        return ""

    lines = [line.strip() for line in text.split("\n") if line.strip()]
    best_line = ""
    best_count = 0

    q_set = set(query_tokens)
    for line in lines:
        line_tokens = set(tokenize(line))
        hits = len(q_set & line_tokens)
        if hits > best_count:
            best_count = hits
            best_line = line

    if not best_line and lines:
        best_line = lines[0]

    if len(best_line) > max_chars:
        # Center around first matching token
        norm_line = normalize_text(best_line)
        first_pos = -1
        for qt in query_tokens:
            pos = norm_line.find(qt)
            if pos != -1 and (first_pos == -1 or pos < first_pos):
                first_pos = pos

        if first_pos != -1:
            start = max(0, first_pos - 30)
            end = min(len(best_line), start + max_chars)
            prefix = "..." if start > 0 else ""
            suffix = "..." if end < len(best_line) else ""
            return f"{prefix}{best_line[start:end]}{suffix}"
        return best_line[:max_chars] + "..."

    return best_line


class BM25Index:
    """Okapi BM25 Index for fast, memory-efficient in-memory document search."""

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.doc_ids: list[Any] = []
        self.doc_metadata: list[dict[str, Any]] = []
        self.doc_lengths: list[int] = []
        self.doc_term_freqs: list[Counter[str]] = []
        self.doc_raw_texts: list[str] = []
        self.doc_freqs: dict[str, int] = {}
        self.avg_doc_len: float = 0.0
        self.N: int = 0

    def add_document(self, doc_id: Any, text: str, metadata: dict[str, Any] | None = None) -> None:
        """Add a document to the index."""
        tokens = tokenize(text)
        length = len(tokens)
        tf = Counter(tokens)

        self.doc_ids.append(doc_id)
        self.doc_metadata.append(metadata or {})
        self.doc_lengths.append(length)
        self.doc_term_freqs.append(tf)
        self.doc_raw_texts.append(text)

        for term in tf:
            self.doc_freqs[term] = self.doc_freqs.get(term, 0) + 1

    def build(self) -> BM25Index:
        """Finalize indexing statistics (total docs, average doc length)."""
        self.N = len(self.doc_ids)
        self.avg_doc_len = (sum(self.doc_lengths) / self.N) if self.N > 0 else 0.0
        return self

    @classmethod
    def from_records(cls, records: list[dict[str, Any]], k1: float = 1.5, b: float = 0.75) -> BM25Index:
        """Build an index from a list of history records."""
        idx = cls(k1=k1, b=b)
        for r in records:
            doc_id = r.get("id")
            text = document_to_searchable_text(r)
            idx.add_document(doc_id, text, metadata=r)
        return idx.build()

    def idf(self, term: str) -> float:
        """Calculate Okapi Inverse Document Frequency with floor threshold to avoid negative weights."""
        df = self.doc_freqs.get(term, 0)
        # Standard Okapi IDF with smoothing + 1
        return math.log((self.N - df + 0.5) / (df + 0.5) + 1.0)

    def search(self, query: str, top_k: int = 20) -> list[dict[str, Any]]:
        """Search query against index, returning ranked results with score, matched terms, and snippet."""
        if not self.N or not query.strip():
            return []

        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        # Find query terms present in corpus
        q_weights = {qt: self.idf(qt) for qt in query_tokens if qt in self.doc_freqs}
        if not q_weights:
            return []

        scores: list[float] = [0.0] * self.N
        k1, b = self.k1, self.b
        avgdl = self.avg_doc_len or 1.0

        for i in range(self.N):
            tf_map = self.doc_term_freqs[i]
            doc_len = self.doc_lengths[i]
            len_norm = 1.0 - b + b * (doc_len / avgdl)

            score = 0.0
            for qt, weight in q_weights.items():
                freq = tf_map.get(qt, 0)
                if freq > 0:
                    score += weight * ((freq * (k1 + 1.0)) / (freq + k1 * len_norm))
            scores[i] = score

        # Rank documents with positive scores
        ranked = [
            (i, scores[i])
            for i in range(self.N)
            if scores[i] > 0.0
        ]
        ranked.sort(key=lambda x: x[1], reverse=True)

        results: list[dict[str, Any]] = []
        for i, score in ranked[:top_k]:
            tf_map = self.doc_term_freqs[i]
            matched = [qt for qt in query_tokens if tf_map.get(qt, 0) > 0]
            snippet = extract_snippet(self.doc_raw_texts[i], matched)

            item = dict(self.doc_metadata[i])
            item["bm25_score"] = round(score, 3)
            item["matched_terms"] = matched
            item["snippet"] = snippet
            results.append(item)

        return results
