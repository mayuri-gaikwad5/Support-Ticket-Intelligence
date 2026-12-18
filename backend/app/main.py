from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.router import api_router

app = FastAPI(
    title="Support Ticket Intelligence API",
    description="AI-powered support ticket analysis and retrieval.",
    version="1.0.0"
)

# Allow React frontend to communicate with FastAPI.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/")
def home():
    return {"message": "Support Ticket Intelligence API is running!"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}
