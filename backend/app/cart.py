from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from pydantic import BaseModel, Field

from sqlalchemy import (
    String,
    Integer,
    JSON,
    ForeignKey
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
from .catalog import load_catalog
from .guardrails import (
    validate_dish,
    validate_budget
)


# Database model
class Cart(Base):
    __tablename__ = "carts"

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        primary_key=True
    )

    items: Mapped[dict] = mapped_column(
        JSON,
        default=dict
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False
    )

    __mapper_args__ = {
        "version_id_col": version
    }


# Request schemas
class CartAddRequest(BaseModel):
    dish_id: str

    quantity: int = Field(
        default=1,
        ge=1,
        le=99
    )


class CartUpdateRequest(BaseModel):
    quantity: int = Field(
        ge=0,
        le=99
    )


router = APIRouter(
    prefix="/api/cart",
    tags=["Shopping Cart"]
)


def calculate_cart(items):
    restaurants, dishes = load_catalog()

    result = []
    total = 0

    for dish_id, quantity in items.items():

        dish = dishes.get(dish_id)

        if dish is None:
            raise HTTPException(
                status_code=400,
                detail="Invalid dish in cart"
            )

        restaurant = restaurants[
            dish["restaurant_id"]
        ]

        line_total = dish["price"] * quantity

        total += line_total

        result.append({
            "dish_id": dish_id,
            "name": dish["name"],
            "restaurant_id": restaurant["id"],
            "restaurant_name": restaurant["name"],
            "quantity": quantity,
            "unit_price": dish["price"],
            "line_total": line_total,
            "veg_type": dish["veg_type"],
            "allergens": dish["allergens"]
        })

    return {
        "items": result,
        "total": total,
        "currency": "INR"
    }


def view_cart(db, user):
    cart = db.get(Cart, user.id)

    items = dict(cart.items) if cart else {}

    result = calculate_cart(items)

    result["budget"] = user.budget

    result["budget_remaining"] = (
        user.budget - result["total"]
    )

    result["version"] = (
        cart.version if cart else 0
    )

    result["high_value_confirmation_required"] = (
        result["total"] > 2000
    )

    return result


def change_cart(
    db,
    user,
    dish_id,
    quantity,
    increment=False
):
    if (
        not isinstance(quantity, int)
        or isinstance(quantity, bool)
        or quantity < 0
        or quantity > 99
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid quantity"
        )

    if increment and quantity == 0:
        raise HTTPException(
            status_code=400,
            detail="Quantity must be positive"
        )

    cart = db.get(Cart, user.id)

    items = dict(cart.items) if cart else {}

    old_quantity = items.get(dish_id, 0)

    new_quantity = (
        old_quantity + quantity
        if increment
        else quantity
    )

    if new_quantity > 99:
        raise HTTPException(
            status_code=400,
            detail="Maximum quantity is 99"
        )

    if new_quantity == old_quantity:
        return view_cart(db, user)

    if new_quantity == 0:
        items.pop(dish_id, None)

    else:
        items[dish_id] = new_quantity

    # Validate every item before increasing the cart
    if new_quantity > old_quantity:
        for current_dish_id in items:
            validate_dish(user, current_dish_id)

        summary = calculate_cart(items)

        validate_budget(
            user,
            summary["total"]
        )

    if cart is None:
        cart = Cart(
            user_id=user.id,
            items=items
        )

        db.add(cart)

    else:
        cart.items = items

    try:
        db.commit()

    except (IntegrityError, StaleDataError):
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Cart changed. Please retry."
        )

    return view_cart(db, user)


def add_to_cart(
    db,
    user,
    dish_id,
    quantity=1
):
    return change_cart(
        db,
        user,
        dish_id,
        quantity,
        increment=True
    )


@router.get("")
def get_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return view_cart(db, user)


@router.post("/items")
def add_item(
    request: CartAddRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return add_to_cart(
        db,
        user,
        request.dish_id,
        request.quantity
    )


@router.put("/items/{dish_id}")
def update_item(
    dish_id: str,
    request: CartUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return change_cart(
        db,
        user,
        dish_id,
        request.quantity
    )


@router.delete("/items/{dish_id}")
def remove_item(
    dish_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    return change_cart(
        db,
        user,
        dish_id,
        0
    )