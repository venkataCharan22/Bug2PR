"""Embedding service using sentence-transformers."""

import logging
from typing import List, Optional
from functools import lru_cache

logger = logging.getLogger(__name__)

_model = None


def get_embedding_model():
    """Lazy-load the sentence transformer model (singleton)."""
    global _model
    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer
            from app.config import settings
            logger.info(f"Loading embedding model: {settings.EMBEDDING_MODEL}")
            _model = SentenceTransformer(settings.EMBEDDING_MODEL)
            logger.info("Embedding model loaded")
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            _model = None
    return _model


def embed_texts(texts: List[str]) -> Optional[List[List[float]]]:
    """
    Generate embeddings for a list of texts.

    Returns a list of embedding vectors, or None if model unavailable.
    """
    model = get_embedding_model()
    if model is None:
        logger.warning("Embedding model not available, returning None")
        return None

    try:
        # Filter out empty texts
        valid_texts = [t for t in texts if t and t.strip()]
        if not valid_texts:
            return []

        embeddings = model.encode(valid_texts, batch_size=32, show_progress_bar=False)
        return embeddings.tolist()
    except Exception as e:
        logger.error(f"Embedding error: {e}")
        return None


def embed_query(query: str) -> Optional[List[float]]:
    """Generate a single query embedding."""
    result = embed_texts([query])
    if result and len(result) > 0:
        return result[0]
    return None
