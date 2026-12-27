from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .models import User

from .schemas import (
    RegisterRequest,
    LoginRequest,
    ProfileInput,
    TokenResponse,
    UserResponse
)

from .security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user
)


router = APIRouter(
    prefix="/api",
    tags=["Authentication"]
)


@router.post(
    "/auth/register",
    response_model=TokenResponse,
    status_code=201
)
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db)
):
    email = request.email.strip().lower()

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    data = request.model_dump(
        exclude={"email", "password"}
    )

    user = User(
        **data,
        email=email,
        password_hash=hash_password(
            request.password
        )
    )

    db.add(user)

    try:
        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    db.refresh(user)

    return {
        "token": create_access_token(user.id)
    }


@router.post(
    "/auth/login",
    response_model=TokenResponse
)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.scalar(
        select(User).where(
            User.email == request.email.strip().lower()
        )
    )

    if (
        user is None
        or user.password_hash is None
        or not verify_password(
            request.password,
            user.password_hash
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    return {
        "token": create_access_token(user.id)
    }


@router.get(
    "/auth/me",
    response_model=UserResponse
)
def get_profile(
    user: User = Depends(get_current_user)
):
    return user


@router.post(
    "/eval/token",
    response_model=TokenResponse
)
def create_eval_token(
    profile: ProfileInput,
    db: Session = Depends(get_db)
):
    user = User(
        name="Evaluation User",
        email=f"eval-{uuid4().hex}@twiggy.invalid",
        password_hash=None,
        **profile.model_dump()
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "token": create_access_token(user.id)
    }