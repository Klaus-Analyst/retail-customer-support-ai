from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List

from django.conf import settings

from catalog.models import FAQ, Product


SNAPSHOT_PATH = Path(settings.BASE_DIR) / "chroma_db" / "demo_documents.json"


def build_documents() -> List[Dict[str, Any]]:
    documents: List[Dict[str, Any]] = []

    for product in Product.objects.all().order_by("name"):
        documents.append(
            {
                "id": f"product-{product.id}",
                "kind": "product",
                "title": product.name,
                "text": (
                    f"Product: {product.name}. Category: {product.category}. "
                    f"Price: ${product.price}. Stock: {product.stock}. "
                    f"Description: {product.description}"
                ),
                "metadata": {
                    "product_id": product.id,
                    "name": product.name,
                    "category": product.category,
                    "price": str(product.price),
                    "stock": product.stock,
                },
            }
        )

    for faq in FAQ.objects.all().order_by("question"):
        documents.append(
            {
                "id": f"faq-{faq.id}",
                "kind": "faq",
                "title": faq.question,
                "text": f"FAQ: {faq.question}\nAnswer: {faq.answer}",
                "metadata": {
                    "faq_id": faq.id,
                    "category": faq.category,
                },
            }
        )

    return documents


def save_snapshot(documents: List[Dict[str, Any]]) -> Path:
    SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_PATH.write_text(json.dumps(documents, indent=2), encoding="utf-8")
    return SNAPSHOT_PATH


def load_snapshot() -> List[Dict[str, Any]]:
    if not SNAPSHOT_PATH.exists():
        return []

    return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))


def get_documents() -> List[Dict[str, Any]]:
    documents = build_documents()
    return documents or load_snapshot()


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _score_text(query_terms: Iterable[str], *parts: str) -> int:
    haystack_terms = _tokenize(" ".join(parts))
    return sum(2 if term in haystack_terms else 0 for term in query_terms)


def search_documents(query: str, limit: int = 3) -> List[Dict[str, Any]]:
    documents = get_documents()
    if not documents:
        return []

    terms = _tokenize(query)
    if not terms:
        return documents[:limit]

    scored: List[tuple[int, Dict[str, Any]]] = []
    for document in documents:
        haystack = f"{document['title']} {document['text']}".lower()
        score = sum(1 for term in terms if term in haystack)
        if score:
            scored.append((score, document))

    scored.sort(key=lambda item: (-item[0], item[1]["title"]))
    return [document for _, document in scored[:limit]]


def search_faqs(query: str, limit: int = 3, categories: List[str] | None = None) -> List[FAQ]:
    query_terms = _tokenize(query)
    faqs = FAQ.objects.all().order_by("question")
    if categories:
        faqs = faqs.filter(category__in=categories)

    scored: List[tuple[int, FAQ]] = []
    for faq in faqs:
        score = _score_text(query_terms, faq.question, faq.answer, faq.category)
        if faq.question.lower() in query.lower():
            score += 4
        if score:
            scored.append((score, faq))

    scored.sort(key=lambda item: (-item[0], item[1].question))
    return [faq for _, faq in scored[:limit]]


def list_products(limit: int = 10) -> List[Product]:
    return list(Product.objects.all().order_by("name")[:limit])


def search_products(query: str, limit: int = 5, max_price: float | None = None) -> List[Product]:
    query_terms = _tokenize(query)
    products = Product.objects.all().order_by("name")
    if max_price is not None:
        products = products.filter(price__lte=max_price)

    scored: List[tuple[int, Product]] = []
    for product in products:
        score = _score_text(query_terms, product.name, product.description, product.category)
        if product.name.lower() in query.lower():
            score += 4
        if score:
            scored.append((score, product))

    scored.sort(key=lambda item: (-item[0], item[1].name))
    if scored:
        return [product for _, product in scored[:limit]]

    return list(products[:limit]) if max_price is not None else []