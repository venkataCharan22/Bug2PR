"""Vector store service using ChromaDB for semantic code search."""

import logging
import os
from typing import Dict, List, Optional

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import settings as app_settings

logger = logging.getLogger(__name__)

_client: Optional[chromadb.PersistentClient] = None


def get_chroma_client() -> chromadb.PersistentClient:
    """Get or create ChromaDB persistent client (singleton)."""
    global _client
    if _client is None:
        os.makedirs(app_settings.CHROMA_DB_DIR, exist_ok=True)
        _client = chromadb.PersistentClient(
            path=app_settings.CHROMA_DB_DIR,
        )
        logger.info(f"ChromaDB client initialized at {app_settings.CHROMA_DB_DIR}")
    return _client


def _collection_name(project_id: int) -> str:
    return f"project_{project_id}_code"


def get_or_create_collection(project_id: int) -> chromadb.Collection:
    """Get or create a ChromaDB collection for a project."""
    client = get_chroma_client()
    name = _collection_name(project_id)
    try:
        collection = client.get_collection(name)
        logger.debug(f"Retrieved collection: {name}")
    except Exception:
        collection = client.create_collection(
            name=name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(f"Created collection: {name}")
    return collection


def index_code_chunks(project_id: int, chunks: List[Dict]) -> int:
    """
    Index code chunks into ChromaDB.

    Each chunk: {"chunk_id", "relative_path", "content", "start_line"}
    Returns number of chunks indexed.
    """
    if not chunks:
        return 0

    collection = get_or_create_collection(project_id)

    # Clear existing documents
    try:
        existing = collection.get()
        if existing["ids"]:
            collection.delete(ids=existing["ids"])
    except Exception:
        pass

    # Batch index
    batch_size = 50
    total_indexed = 0

    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]
        ids = [c["chunk_id"] for c in batch]
        documents = [c["content"] for c in batch]
        metadatas = [
            {
                "file_path": c.get("relative_path", ""),
                "start_line": c.get("start_line", 0),
            }
            for c in batch
        ]

        try:
            collection.add(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
            )
            total_indexed += len(batch)
        except Exception as e:
            logger.error(f"Error indexing batch {i}: {e}")

    logger.info(f"Indexed {total_indexed} chunks for project {project_id}")
    return total_indexed


def search_code(project_id: int, query: str, top_k: int = 5) -> List[Dict]:
    """
    Semantic search over indexed code chunks.

    Returns list of {"content", "file_path", "start_line", "distance"}
    """
    try:
        collection = get_or_create_collection(project_id)
        count = collection.count()
        if count == 0:
            logger.warning(f"Collection for project {project_id} is empty")
            return []

        results = collection.query(
            query_texts=[query],
            n_results=min(top_k, count),
            include=["documents", "metadatas", "distances"],
        )

        output = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            output.append({
                "content": doc,
                "file_path": meta.get("file_path", ""),
                "start_line": meta.get("start_line", 0),
                "distance": round(dist, 4),
            })

        return output

    except Exception as e:
        logger.error(f"Search error for project {project_id}: {e}")
        return []


def delete_project_collection(project_id: int) -> bool:
    """Delete a project's ChromaDB collection."""
    try:
        client = get_chroma_client()
        name = _collection_name(project_id)
        client.delete_collection(name)
        logger.info(f"Deleted collection: {name}")
        return True
    except Exception as e:
        logger.error(f"Error deleting collection: {e}")
        return False


def get_collection_stats(project_id: int) -> Dict:
    """Get statistics about a project's collection."""
    try:
        collection = get_or_create_collection(project_id)
        return {
            "project_id": project_id,
            "total_chunks": collection.count(),
            "collection_name": _collection_name(project_id),
        }
    except Exception as e:
        logger.error(f"Error getting collection stats: {e}")
        return {"project_id": project_id, "total_chunks": 0, "error": str(e)}
