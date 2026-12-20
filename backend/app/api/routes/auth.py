import re

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row

from ai_engine.database.connection import get_connection
from backend.app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)


router = APIRouter()


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class SupportUserRequest(RegisterRequest):
    pass


def _create_user(name: str, email: str, password: str, role: str) -> dict:
    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    """
                    INSERT INTO users (name, email, password_hash, role)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, name, email, role, is_active, created_at
                    """,
                    (name.strip(), email.strip().lower(), hash_password(password), role),
                )
                return cursor.fetchone()
    except UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register_client(request: RegisterRequest):
    user = _create_user(request.name, request.email, request.password, "client")
    token = create_access_token(user["id"], user["role"])
    return {"success": True, "access_token": token, "token_type": "bearer", "user": user}


@router.post("/auth/login")
def login(request: LoginRequest):
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT id, name, email, password_hash, role, is_active
                FROM users
                WHERE LOWER(email) = LOWER(%s)
                """,
                (request.email.strip(),),
            )
            user = cursor.fetchone()

    if (
        not user
        or not user["is_active"]
        or not verify_password(request.password, user["password_hash"])
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user["id"], user["role"])
    user.pop("password_hash", None)
    return {"success": True, "access_token": token, "token_type": "bearer", "user": user}


@router.get("/auth/me")
def current_user(user: dict = Depends(get_current_user)):
    return {"success": True, "user": user}


@router.post("/auth/support-users", status_code=status.HTTP_201_CREATED)
def create_support_user(
    request: SupportUserRequest,
    supervisor: dict = Depends(require_roles("supervisor")),
):
    user = _create_user(request.name, request.email, request.password, "support_team")
    return {"success": True, "user": user, "created_by": supervisor["id"]}


@router.get("/auth/support-users")
def list_support_users(
    supervisor: dict = Depends(require_roles("supervisor")),
):
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT id, name, email, is_active, created_at
                FROM users
                WHERE role = 'support_team'
                ORDER BY name
                """
            )
            users = cursor.fetchall()
    return {"success": True, "users": users}
