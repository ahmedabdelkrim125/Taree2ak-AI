import json
from typing import Dict, List

from sqlalchemy.orm import Session

from app.models.knowledge import KnowledgeDocument
from app.services.ai.embeddings import compute_embedding, cosine_similarity


def retrieve_relevant_docs(
    db: Session,
    query: str,
    top_k: int = 3,
    min_score: float = 0.22,
) -> List[Dict[str, str]]:
    """Lightweight RAG retrieval over approved knowledge_documents with source citations."""
    docs = db.query(KnowledgeDocument).all()
    if not docs:
        return []
    q_emb = compute_embedding(query)
    scored = []
    for doc in docs:
        try:
            d_emb = json.loads(doc.embedding_json)
        except (ValueError, TypeError):
            continue
        score = cosine_similarity(q_emb, d_emb)
        if score >= min_score:
            scored.append((score, doc))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "id": doc.id,
            "title": doc.title,
            "source": doc.source,
            "publisher": doc.publisher,
            "excerpt": doc.chunk_text[:280],
            "score": str(round(score, 3)),
        }
        for score, doc in scored[:top_k]
    ]
