"""Compatibility placeholder for similarity-search functionality.

The production similarity and knowledge retrieval logic is implemented in
`ai_engine/knowledge_base/retriever.py` (MiniLM embeddings and pgvector
similarity search), with BM25 and reciprocal-rank fusion integrated by
`ai_engine/knowledge_base/hybrid_retriever.py`.

The production entry point is
`retrieve_hybrid_knowledge_base_issues()`, called by
`analyze_knowledge_base_ticket()` in
`ai_engine/knowledge_base/pipeline.py`. The API exposes that workflow through
`backend/app/api/routes/knowledge_base.py`.

This file intentionally contains documentation only; it does not define a
second similarity-search implementation.
"""
