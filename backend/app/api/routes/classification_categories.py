from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row

from ai_engine.database.connection import get_connection
from ai_engine.classification.category_store import get_categories
from backend.app.core.security import require_roles


router = APIRouter()


class CreateCategoryRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=10, max_length=1000)


@router.get("/classification-categories")
def list_classification_categories(
    user: dict = Depends(require_roles("supervisor", "support_team")),
):
    try:
        categories = get_categories()
        return {
            "success": True,
            "categories": [
                {"name": name, "description": description}
                for name, description in categories.items()
            ],
        }
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Classification categories are unavailable.",
        )


@router.post("/classification-categories", status_code=201)
def create_classification_category(
    request: CreateCategoryRequest,
    user: dict = Depends(require_roles("supervisor")),
):
    name = request.name.strip()
    description = request.description.strip()

    if not name or not description:
        raise HTTPException(
            status_code=400,
            detail="Category name and description cannot be blank.",
        )

    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    INSERT INTO classification_categories (name, description)
                    VALUES (%s, %s)
                    RETURNING id, name, description, created_at
                    """,
                    (name, description),
                )
                category = cursor.fetchone()

        return {
            "success": True,
            "message": "Classification category created.",
            "category": category,
        }

    except UniqueViolation:
        raise HTTPException(
            status_code=409,
            detail="A category with this name already exists.",
        )
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Could not create the classification category.",
        )
