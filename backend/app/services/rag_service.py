from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

import numpy as np

from app.config import settings
from app.services.knowledge_base import MEDICAL_KNOWLEDGE_DOCS

logger = logging.getLogger(__name__)

COLLECTION_NAME = "medexplain_trusted_kb"

_STOP_WORDS = {
    "what", "does", "this", "that", "with", "from", "have", "about", "mean", "means",
    "when", "should", "take", "report", "value", "values", "test", "tests", "level",
    "levels", "high", "low", "normal", "doctor", "explain", "simple", "please", "tell",
    "there", "which", "would", "could", "your", "mine", "help", "read", "medicine",
    "medicines", "tablet", "tablets", "prescription", "slip", "used", "for", "and",
    "the", "are", "how", "why", "can", "you", "list", "show", "give",
}


def _extract_meaningful_terms(text: str) -> set[str]:
    tokens = re.findall(r"[a-zA-Z0-9]+", (text or "").lower())
    return {t for t in tokens if len(t) >= 3 and t not in _STOP_WORDS}


def _local_hash_embedding(text: str, dim: int = 256) -> list[float]:
    """Deterministic lightweight bag-of-tokens + n-gram embedding fallback."""
    vec = np.zeros(dim, dtype=np.float32)
    cleaned = re.sub(r"[^a-zA-Z0-9\u0C00-\u0C7F\s]+", " ", (text or "").lower())
    tokens = [t for t in cleaned.split() if len(t) > 1]
    if not tokens:
        return vec.tolist()
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "little") % dim
        sign = 1.0 if (digest[2] % 2 == 0) else -1.0
        vec[idx] += sign
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                gram = tok[i : i + 3]
                gd = hashlib.md5(gram.encode("utf-8")).digest()
                gidx = int.from_bytes(gd[:2], "little") % dim
                vec[gidx] += 0.35 if (gd[2] % 2 == 0) else -0.35
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec.tolist()


class RAGService:
    def __init__(self) -> None:
        self._client = None
        self._collection = None
        self._initialized = False
        self._using_chroma = False

    def initialize(self) -> None:
        if self._initialized:
            return
        try:
            import chromadb

            self._client = chromadb.PersistentClient(path=str(settings.CHROMA_DIR))
            self._collection = self._client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
            self._using_chroma = True
            self.seed_knowledge_base()
            self._initialized = True
            logger.info(
                "ChromaDB initialized at %s with %d docs",
                settings.CHROMA_DIR,
                self._collection.count(),
            )
        except Exception as exc:
            logger.warning("ChromaDB unavailable, using in-memory KB search fallback: %s", exc)
            self._using_chroma = False
            self._initialized = True

    def seed_knowledge_base(self) -> int:
        if not self._using_chroma or self._collection is None:
            return 0
        existing_count = self._collection.count()
        if existing_count >= len(MEDICAL_KNOWLEDGE_DOCS):
            return existing_count

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, str]] = []
        embeddings: list[list[float]] = []

        for doc in MEDICAL_KNOWLEDGE_DOCS:
            combined = (
                f"{doc['title']} ({doc['category']}). "
                f"{doc['simple_en']} {doc['detailed_en']} "
                f"Note: {doc['high_low_note']}"
            )
            ids.append(doc["id"])
            documents.append(combined)
            metadatas.append(
                {
                    "title": doc["title"],
                    "category": doc["category"],
                    "canonical_name": doc["canonical_name"],
                    "source": doc["source"],
                    "simple_te": doc["simple_te"],
                }
            )
            embeddings.append(_local_hash_embedding(combined))

        try:
            self._collection.upsert(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
                embeddings=embeddings,
            )
        except Exception as exc:
            logger.warning("Failed seeding ChromaDB: %s", exc)
        return self._collection.count()

    def _is_genuinely_relevant(
        self,
        query: str,
        title: str,
        canonical_name: str,
        category: str,
        content: str,
        score: float,
        min_score: float,
        strict: bool = False,
    ) -> bool:
        q_low = (query or "").lower()
        q_terms = _extract_meaningful_terms(query)
        canonical_phrase = (canonical_name or "").replace("_", " ").lower()
        title_terms = _extract_meaningful_terms(f"{title} {canonical_phrase} {category}")

        # Direct match on test canonical name or title word (e.g. "ldl", "hba1c", "tsh", "hemoglobin")
        direct_canonical = bool(
            canonical_phrase and re.search(rf"\b{re.escape(canonical_phrase)}\b", q_low)
        )
        # Also catch short lab abbreviations like "hb", "wbc", "rbc", "ldl", "hdl", "tsh", "alt", "ast"
        title_hits = len(q_terms & title_terms)
        abbr_hit = any(
            re.search(rf"\b{re.escape(ab)}\b", q_low)
            for ab in ("hb", "wbc", "rbc", "plt", "mcv", "ldl", "hdl", "tsh", "t3", "t4", "a1c", "fbs", "bun", "alt", "ast", "sgpt", "sgot")
            if ab in title.lower() or ab == canonical_name.lower()
        )

        if direct_canonical or abbr_hit:
            return True
        if strict:
            # For prescriptions, require an explicit title/canonical match — never pull unrelated lab tests
            return title_hits >= 1 and score >= max(min_score, 0.22)
        if title_hits >= 1 and score >= min_score:
            return True
        # Require strong semantic similarity + at least 2 content term matches
        content_terms = _extract_meaningful_terms(content)
        content_hits = len(q_terms & content_terms)
        return content_hits >= 2 and score >= max(min_score, 0.28)

    def retrieve(
        self,
        query: str,
        top_k: int = 3,
        min_score: float = 0.16,
        strict: bool = False,
    ) -> list[dict[str, Any]]:
        if not self._initialized:
            self.initialize()

        q_clean = (query or "").strip()
        if not q_clean:
            return []

        results: list[dict[str, Any]] = []
        if self._using_chroma and self._collection is not None and self._collection.count() > 0:
            try:
                q_emb = _local_hash_embedding(q_clean)
                n_fetch = min(max(top_k * 3, 6), self._collection.count())
                res = self._collection.query(
                    query_embeddings=[q_emb],
                    n_results=n_fetch,
                    include=["documents", "metadatas", "distances"],
                )
                docs = (res.get("documents") or [[]])[0]
                metas = (res.get("metadatas") or [[]])[0]
                dists = (res.get("distances") or [[]])[0]
                for doc, meta, dist in zip(docs, metas, dists):
                    score = round(max(0.0, 1.0 - float(dist)), 3)
                    title = meta.get("title", "Medical Reference")
                    category = meta.get("category", "General")
                    canonical_name = meta.get("canonical_name", "")
                    if self._is_genuinely_relevant(
                        q_clean, title, canonical_name, category, doc, score, min_score, strict=strict
                    ):
                        results.append(
                            {
                                "title": title,
                                "source": meta.get("source", "MedlinePlus (NIH)"),
                                "category": category,
                                "canonical_name": canonical_name,
                                "content": doc,
                                "simple_te": meta.get("simple_te", ""),
                                "score": score,
                            }
                        )
                    if len(results) >= top_k:
                        break
                return results
            except Exception as exc:
                logger.warning("ChromaDB query failed, falling back to keyword search: %s", exc)

        # Keyword fallback with strict relevance check
        q_terms = _extract_meaningful_terms(q_clean)
        scored = []
        for doc in MEDICAL_KNOWLEDGE_DOCS:
            hay_terms = _extract_meaningful_terms(
                f"{doc['title']} {doc['category']} {doc['canonical_name']} {doc['simple_en']}"
            )
            overlap = len(q_terms & hay_terms)
            if overlap > 0:
                score = min(1.0, overlap / max(len(q_terms), 1))
                if self._is_genuinely_relevant(
                    q_clean,
                    doc["title"],
                    doc["canonical_name"],
                    doc["category"],
                    f"{doc['simple_en']} {doc['detailed_en']}",
                    score,
                    min_score,
                    strict=strict,
                ):
                    scored.append((overlap, score, doc))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        for _, score, doc in scored[:top_k]:
            results.append(
                {
                    "title": doc["title"],
                    "source": doc["source"],
                    "category": doc["category"],
                    "canonical_name": doc["canonical_name"],
                    "content": f"{doc['simple_en']} {doc['detailed_en']}",
                    "simple_te": doc["simple_te"],
                    "score": round(score, 3),
                }
            )
        return results

    def status(self) -> dict[str, Any]:
        if not self._initialized:
            self.initialize()
        count = 0
        if self._using_chroma and self._collection is not None:
            try:
                count = self._collection.count()
            except Exception:
                count = 0
        return {
            "chromadb_active": self._using_chroma,
            "document_count": count or len(MEDICAL_KNOWLEDGE_DOCS),
            "collection": COLLECTION_NAME,
            "embedding_mode": "local-hash (ChromaDB)",
        }


rag_service = RAGService()
