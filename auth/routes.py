
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field

from database.mysql import get_connection
from auth.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest):
    email = str(data.email).strip().lower()
    hashed = hash_password(data.password)

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "INSERT INTO users (email, password_hash) VALUES (%s, %s)",
            (email, hashed),
        )
        connection.commit()

        return {"message": "User registered successfully"}

    except Exception as exc:
        connection.rollback()

        # MySQL duplicate-entry error
        if getattr(exc, "args", [None])[0] == 1062:
            raise HTTPException(
                status_code=409,
                detail="Email is already registered",
            )

        raise

    finally:
        cursor.close()
        connection.close()


@router.post("/login")
def login(data: LoginRequest):
    email = str(data.email).strip().lower()

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id, email, password_hash FROM users WHERE email = %s",
            (email,),
        )
        user = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    if not user or not verify_password(
        data.password,
        user["password_hash"],
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user["id"], user["email"])

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": 1800,
        "user": {
            "id": user["id"],
            "email": user["email"],
        },
    }


@router.get("/me")
def read_me(
    current_user: Annotated[dict, Depends(get_current_user)],
):
    return current_user
