import re

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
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


class SupportUserStatusRequest(BaseModel):
    is_active: bool
    new_password: str | None = Field(default=None, min_length=8, max_length=128)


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


def _authenticate_user(email: str, password: str) -> dict:
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                SELECT id, name, email, password_hash, role, is_active
                FROM users
                WHERE LOWER(email) = LOWER(%s)
                """,
                (email.strip(),),
            )
            user = cursor.fetchone()

    if (
        not user
        or not user["is_active"]
        or not verify_password(password, user["password_hash"])
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register_client(request: RegisterRequest):
    user = _create_user(request.name, request.email, request.password, "client")
    token = create_access_token(user["id"], user["role"])
    return {"success": True, "access_token": token, "token_type": "bearer", "user": user}


@router.post("/auth/login")
def login(request: LoginRequest):
    user = _authenticate_user(request.email, request.password)
    token = create_access_token(user["id"], user["role"])
    user.pop("password_hash", None)
    return {"success": True, "access_token": token, "token_type": "bearer", "user": user}


@router.post("/auth/token")
def issue_oauth2_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
):
    """Issue a bearer token using the OAuth2 form format expected by Swagger UI.

    OAuth2 calls the account identifier 'username'; SupportIQ accounts use email,
    so the submitted username is authenticated as an email address.
    """
    user = _authenticate_user(form_data.username, form_data.password)
    token = create_access_token(user["id"], user["role"])
    return {"access_token": token, "token_type": "bearer"}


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


@router.patch("/auth/support-users/{user_id}/status")
def update_support_user_status(
    user_id: int,
    request: SupportUserStatusRequest,
    supervisor: dict = Depends(require_roles("supervisor")),
):
    if request.is_active and not request.new_password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A new password is required when reactivating an account.",
        )

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(
                """
                UPDATE users
                SET is_active = %s,
                    password_hash = CASE
                        WHEN %s IS NOT NULL THEN %s
                        ELSE password_hash
                    END
                WHERE id = %s AND role = 'support_team'
                RETURNING id, name, email, role, is_active
                """,
                (
                    request.is_active,
                    hash_password(request.new_password) if request.new_password else None,
                    hash_password(request.new_password) if request.new_password else None,
                    user_id,
                ),
            )
            user = cursor.fetchone()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Support Team account not found.",
        )

    return {
        "success": True,
        "user": user,
        "message": "Support Team account reactivated and password updated."
        if request.is_active
        else "Support Team account deactivated.",
    }
