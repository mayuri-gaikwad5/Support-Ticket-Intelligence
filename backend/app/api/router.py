from fastapi import APIRouter

from backend.app.api.routes.analysis import router as analysis_router
from backend.app.api.routes.sentiment import router as sentiment_router
from backend.app.api.routes.priority import router as priority_router
from backend.app.api.routes.knowledge_base import router as knowledge_base_router
from backend.app.api.routes.recommendation_feedback import router as recommendation_feedback_router
from backend.app.api.routes.classification_confirmation import router as classification_confirmation_router
from backend.app.api.routes.summarization import router as summarization_router
from backend.app.api.routes.bulk_upload import router as bulk_upload_router
from backend.app.api.routes.tickets import router as tickets_router
from backend.app.api.routes.manual_analysis import router as manual_analysis_router
from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.classification_categories import router as classification_categories_router
from backend.app.api.routes.resolutions import router as resolutions_router

api_router = APIRouter()

api_router.include_router(auth_router, prefix="/api", tags=["Authentication"])
api_router.include_router(classification_categories_router, prefix="/api", tags=["Classification Categories"])
api_router.include_router(resolutions_router, prefix="/api", tags=["Resolutions and Knowledge Review"])

api_router.include_router(analysis_router, prefix="/api", tags=["Ticket Analysis"])
api_router.include_router(sentiment_router, prefix="/api", tags=["Sentiment Analysis"])
api_router.include_router(priority_router, prefix="/api", tags=["Priority Analysis"])
api_router.include_router(recommendation_feedback_router, prefix="/api", tags=["Recommendation Feedback"])
api_router.include_router(classification_confirmation_router, prefix="/api", tags=["Classification Confirmation"])
api_router.include_router(summarization_router, prefix="/api", tags=["Ticket Summarization"])
api_router.include_router(knowledge_base_router, prefix="/api", tags=["Knowledge Base"])

# Keep static batch routes before dynamic ticket routes.
api_router.include_router(bulk_upload_router, prefix="/api", tags=["Bulk Upload"])
api_router.include_router(tickets_router, prefix="/api", tags=["Ticket Management"])
api_router.include_router(manual_analysis_router, prefix="/api", tags=["Manual Ticket Analysis"])
