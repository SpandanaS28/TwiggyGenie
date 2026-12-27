import hashlib
import secrets
import time

from uuid import uuid4
from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from pydantic import BaseModel, Field

from sqlalchemy import (
    String,
    Integer,
    BigInteger,
    JSON,
    Boolean,
    ForeignKey,
    select
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    Session
)

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from .database import Base, get_db
from .models import User
from .security import get_current_user

from .cart import Cart, calculate_cart

from .guardrails import (
    validate_dish,
    validate_budget
)

from .delivery import estimate_cart_delivery


CONFIRMATION_TTL = 300
HIGH_VALUE_LIMIT = 2000


# Confirmation database model
class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True
    )

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        index=True
    )

    cart_version: Mapped[int] = mapped_column(
        Integer
    )

    items: Mapped[dict] = mapped_column(
        JSON
    )

    total: Mapped[int] = mapped_column(
        Integer
    )

    expires_at: Mapped[int] = mapped_column(
        BigInteger
    )

    consumed: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    additional_confirmation_hash: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False
    )

    __mapper_args__ = {
        "version_id_col": version
    }


# Order database model
class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4())
    )

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        index=True
    )

    confirmation_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False
    )

    items: Mapped[list] = mapped_column(
        JSON
    )

    total: Mapped[int] = mapped_column(
        Integer
    )

    address: Mapped[str] = mapped_column(
        String(500)
    )

    eta_minutes: Mapped[int] = mapped_column(
        Integer
    )

    created_at: Mapped[int] = mapped_column(
        BigInteger
    )

    cancelled_at: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True
    )


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(
        min_length=1,
        max_length=256
    )

    additional_confirmation_id: str | None = Field(
        default=None,
        max_length=256
    )


router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"]
)


def current_time():
    return int(time.time())


def hash_confirmation(value):
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def commit_changes(db):
    try:
        db.commit()

    except (IntegrityError, StaleDataError):
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Order or cart changed. Please retry."
        )


def validate_cart(db, user):
    cart = db.get(Cart, user.id)

    if cart is None or not cart.items:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty"
        )

    for dish_id in cart.items:
        validate_dish(user, dish_id)

    summary = calculate_cart(cart.items)

    validate_budget(
        user,
        summary["total"]
    )

    return cart, summary


# Generate confirmation
def preview_order(db, user):
    cart, summary = validate_cart(
        db,
        user
    )

    confirmation_id = secrets.token_urlsafe(32)

    expires_at = (
        current_time() + CONFIRMATION_TTL
    )

    confirmation = OrderConfirmation(
        id=hash_confirmation(confirmation_id),
        user_id=user.id,
        cart_version=cart.version,
        items=dict(cart.items),
        total=summary["total"],
        expires_at=expires_at,
        consumed=False
    )

    db.add(confirmation)

    commit_changes(db)

    return {
        **summary,
        "confirmation_id": confirmation_id,
        "expires_in_seconds": CONFIRMATION_TTL,
        "eta_minutes": estimate_cart_delivery(
            user,
            cart.items
        ),
        "requires_additional_confirmation": (
            summary["total"] > HIGH_VALUE_LIMIT
        ),
        "message": (
            "Please review and confirm your order"
        )
    }


# Delivery lifecycle simulator
def get_order_status(order):
    if order.cancelled_at is not None:
        return "CANCELLED"

    elapsed = max(
        0,
        current_time() - order.created_at
    )

    if elapsed < 15:
        return "PLACED"

    if elapsed < 60:
        return "ACCEPTED"

    if elapsed < 110:
        return "PREPARING"

    if elapsed < 180:
        return "OUT_FOR_DELIVERY"

    return "DELIVERED"


def serialize_order(order):
    return {
        "order_id": order.id,
        "status": get_order_status(order),
        "items": order.items,
        "total": order.total,
        "currency": "INR",
        "address": order.address,
        "eta_minutes": order.eta_minutes,
        "created_at": datetime.fromtimestamp(
            order.created_at,
            tz=timezone.utc
        ).isoformat()
    }


# Confirm and place an order
def place_order(
    db,
    user,
    confirmation_id,
    additional_confirmation_id=None
):
    confirmation_hash = hash_confirmation(
        confirmation_id
    )

    confirmation = db.get(
        OrderConfirmation,
        confirmation_hash
    )

    if (
        confirmation is None
        or confirmation.user_id != user.id
    ):
        raise HTTPException(
            status_code=404,
            detail="Invalid confirmation ID"
        )

    if confirmation.consumed:
        raise HTTPException(
            status_code=409,
            detail="Confirmation has already been used"
        )

    if current_time() >= confirmation.expires_at:
        raise HTTPException(
            status_code=400,
            detail="Confirmation has expired"
        )

    cart, summary = validate_cart(
        db,
        user
    )

    if (
        cart.version != confirmation.cart_version
        or cart.items != confirmation.items
        or summary["total"] != confirmation.total
    ):
        raise HTTPException(
            status_code=409,
            detail="Cart changed. Generate a new preview."
        )

    # Require a second confirmation above Rs. 2000
    if summary["total"] > HIGH_VALUE_LIMIT:

        if additional_confirmation_id is None:

            additional_id = secrets.token_urlsafe(32)

            confirmation.additional_confirmation_hash = (
                hash_confirmation(additional_id)
            )

            commit_changes(db)

            return {
                "status": "ADDITIONAL_CONFIRMATION_REQUIRED",
                "total": summary["total"],
                "confirmation_id": confirmation_id,
                "additional_confirmation_id": additional_id,
                "message": (
                    "Order exceeds Rs. 2000. "
                    "Please explicitly confirm again."
                )
            }

        expected_hash = (
            confirmation.additional_confirmation_hash
        )

        provided_hash = hash_confirmation(
            additional_confirmation_id
        )

        if (
            expected_hash is None
            or not secrets.compare_digest(
                expected_hash,
                provided_hash
            )
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid additional confirmation"
            )

    # Create the actual order
    order = Order(
        user_id=user.id,
        confirmation_hash=confirmation_hash,
        items=summary["items"],
        total=summary["total"],
        address=user.address or user.city,
        eta_minutes=estimate_cart_delivery(
            user,
            cart.items
        ),
        created_at=current_time()
    )

    confirmation.consumed = True

    # Clear the user's cart
    cart.items = {}

    db.add(order)

    commit_changes(db)

    db.refresh(order)

    return serialize_order(order)


# Track only the authenticated user's order
def track_order(db, user, order_id):
    order = db.get(Order, order_id)

    if order is None or order.user_id != user.id:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return serialize_order(order)


# Cancel an eligible order
def cancel_order(db, user, order_id):
    order = db.get(Order, order_id)

    if order is None or order.user_id != user.id:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    status = get_order_status(order)

    if status == "CANCELLED":
        return serialize_order(order)

    if status not in {
        "PLACED",
        "ACCEPTED"
    }:
        raise HTTPException(
            status_code=400,
            detail="This order can no longer be cancelled"
        )

    order.cancelled_at = current_time()

    commit_changes(db)

    return serialize_order(order)


# REST API endpoints
@router.post("/preview")
def preview_endpoint(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return preview_order(db, user)


@router.post("/place")
def place_endpoint(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return place_order(
        db,
        user,
        request.confirmation_id,
        request.additional_confirmation_id
    )


@router.get("")
def list_orders(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    orders = db.scalars(
        select(Order)
        .where(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
    ).all()

    return {
        "orders": [
            serialize_order(order)
            for order in orders
        ]
    }


@router.get("/{order_id}")
def track_endpoint(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return track_order(
        db,
        user,
        order_id
    )


@router.post("/{order_id}/cancel")
def cancel_endpoint(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return cancel_order(
        db,
        user,
        order_id
    )