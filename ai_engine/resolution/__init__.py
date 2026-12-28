"""Resolution feature package.

The active resolution workflow is implemented in
`backend/app/api/routes/resolutions.py`. That router records resolution
attempts, handles verification and Supervisor approval/rejection, and manages
the promotion of approved resolutions into the historical retrieval corpus.

Approved historical resolutions are embedded and retrieved through
`ai_engine/knowledge_base/retriever.py`; this package does not currently
contain a separate resolution model.
"""
