"""Tests for the BM25 retrieval and ranking module."""
import pytest
from documind.features.bm25 import BM25Index, document_to_searchable_text, extract_snippet, normalize_text, tokenize


def test_normalize_and_tokenize():
    text = "Facture No: 1234, électricité & pièces détachées!"
    norm = normalize_text(text)
    assert "electricite" in norm
    assert "pieces" in norm

    tokens = tokenize(text)
    assert "facture" in tokens
    assert "1234" in tokens
    assert "electricite" in tokens
    assert "pieces" in tokens


def test_document_to_searchable_text():
    doc = {
        "file": "invoice_001.pdf",
        "doc_type": "invoice",
        "fields": [
            {"label": "BUYER", "text": "Atlas Supplies"},
            {"label": "TOTAL", "text": "$1,450.00"},
        ],
        "items": [
            {"description": "Industrial drill bit 10mm", "qty": "5", "amount": "$250.00"},
            {"description": "Safety goggles", "qty": "2", "amount": "$50.00"},
        ],
    }
    text = document_to_searchable_text(doc)
    assert "invoice_001.pdf" in text
    assert "Atlas Supplies" in text
    assert "Industrial drill bit" in text
    assert "$1,450.00" in text


def test_extract_snippet():
    text = (
        "Invoice from Apex Corp\n"
        "Customer: Alice Walker\n"
        "Items: Replacement hydraulic brake cables 2x $40\n"
        "Total Amount: $80.00"
    )
    snippet = extract_snippet(text, ["brake", "cables"])
    assert "brake cables" in snippet.lower()


def test_bm25_index_ranking():
    doc1 = {
        "id": 1,
        "file": "inv_hardware.pdf",
        "result": {
            "fields": [{"label": "BUYER", "text": "Acme Corp"}],
            "items": [{"description": "Stainless steel screws and bolts", "amount": "$30"}],
        },
    }
    doc2 = {
        "id": 2,
        "file": "inv_cables.pdf",
        "result": {
            "fields": [{"label": "BUYER", "text": "Acme Corp"}],
            "items": [{"description": "Heavy duty brake cables for bike repair", "amount": "$120"}],
        },
    }
    doc3 = {
        "id": 3,
        "file": "inv_food.pdf",
        "result": {
            "fields": [{"label": "BUYER", "text": "Fresh Bakery"}],
            "items": [{"description": "Organic flour and yeast", "amount": "$50"}],
        },
    }

    index = BM25Index.from_records([doc1, doc2, doc3])

    # Search for brake cables
    results = index.search("brake cables")
    assert len(results) == 1
    assert results[0]["id"] == 2
    assert results[0]["bm25_score"] > 0
    assert "brake" in results[0]["matched_terms"]
    assert "cables" in results[0]["matched_terms"]
    assert "cables" in results[0]["snippet"].lower()

    # Search for Acme Corp (should match doc1 and doc2, but not doc3)
    results_acme = index.search("Acme Corp")
    assert len(results_acme) == 2
    matched_ids = {r["id"] for r in results_acme}
    assert matched_ids == {1, 2}

    # Empty or nonsense query
    assert index.search("") == []
    assert index.search("xyz123nonexistent") == []
