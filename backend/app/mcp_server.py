import os
import json

from contextlib import contextmanager
from typing import Literal, Annotated

from pydantic import BaseModel, Field
from fastapi import HTTPException

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from mcp.server.fastmcp import FastMCP, Context
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.transport_security import (
    TransportSecuritySettings
)

from .database import SessionLocal
from .models import User
from .security import decode_access_token

from .mcp_catalog import (
    search_catalog,
    get_filtered_menu
)

from .cart import (
    add_to_cart as cart_add,
    change_cart,
    view_cart as cart_view
)

from .orders import (
    preview_order as order_preview,
    place_order as order_place,
    track_order as order_track,
    cancel_order as order_cancel
)


# ===============================
# MCP RESPONSE SCHEMAS
# ===============================

class DishResult(BaseModel):
    id: str
    dish_id: str
    restaurant_id: str
    name: str
    price: int
    rating: float
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    distance_km: float
    prep_minutes: int
    travel_minutes: int
    eta_minutes: int


class RestaurantResult(BaseModel):
    id: str
    restaurant_id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    min_price: int
    min_eta_minutes: int
    matching_dishes: list[DishResult]


class SearchResult(BaseModel):
    count: int
    restaurants: list[RestaurantResult]


class MenuResult(BaseModel):
    restaurant_id: str
    restaurant_name: str
    is_open: bool
    count: int
    dishes: list[DishResult]


class CartItemResult(BaseModel):
    dish_id: str
    name: str
    restaurant_id: str
    restaurant_name: str
    quantity: int
    unit_price: int
    line_total: int
    veg_type: str
    allergens: list[str]


class CartResult(BaseModel):
    items: list[CartItemResult]
    total: int
    currency: str
    budget: int
    budget_remaining: int
    version: int
    high_value_confirmation_required: bool


class PreviewResult(BaseModel):
    items: list[CartItemResult]
    total: int
    currency: str
    confirmation_id: str
    expires_in_seconds: int
    eta_minutes: int
    requires_additional_confirmation: bool
    message: str


class OrderResult(BaseModel):
    order_id: str
    status: str
    items: list[CartItemResult]
    total: int
    currency: str
    address: str
    eta_minutes: int
    created_at: str


class PlacementResult(BaseModel):
    status: str
    total: int
    order_id: str | None = None

    items: list[CartItemResult] = Field(
        default_factory=list
    )

    currency: str = "INR"
    address: str | None = None
    eta_minutes: int | None = None
    created_at: str | None = None
    confirmation_id: str | None = None
    additional_confirmation_id: str | None = None
    message: str | None = None


# ===============================
# MCP SERVER CONFIGURATION
# ===============================

allowed_hosts = [
    "127.0.0.1:*",
    "localhost:*",
    "[::1]:*"
]

allowed_origins = [
    "http://127.0.0.1:*",
    "http://localhost:*"
]

allowed_hosts.extend([
    value.strip()
    for value in os.getenv(
        "MCP_ALLOWED_HOSTS", ""
    ).split(",")
    if value.strip()
])

allowed_origins.extend([
    value.strip()
    for value in os.getenv(
        "MCP_ALLOWED_ORIGINS", ""
    ).split(",")
    if value.strip()
])


mcp = FastMCP(
    "Twiggy Genie",
    instructions=(
        "Authenticated food commerce tools. "
        "Respect all dietary and allergen restrictions. "
        "Always preview orders and wait for explicit "
        "user confirmation before placing them."
    ),
    stateless_http=True,
    json_response=True,
    streamable_http_path="/mcp",
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed_hosts,
        allowed_origins=allowed_origins
    )
)


# ===============================
# MCP AUTHENTICATION
# ===============================

def extract_user_id(authorization):

    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Bearer token required"
        )

    scheme, _, token = authorization.partition(" ")

    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=401,
            detail="Invalid authorization header"
        )

    return decode_access_token(token.strip())


@contextmanager
def authenticated_session(ctx):

    try:
        request = ctx.request_context.request

        if request is None:
            raise HTTPException(
                status_code=401,
                detail="HTTP authentication required"
            )

        user_id = extract_user_id(
            request.headers.get("authorization")
        )

        with SessionLocal() as db:

            user = db.get(User, user_id)

            if user is None:
                raise HTTPException(
                    status_code=401,
                    detail="User not found"
                )

            yield db, user

    except HTTPException as exc:

        message = (
            json.dumps(exc.detail)
            if isinstance(exc.detail, dict)
            else str(exc.detail)
        )

        raise ToolError(message) from exc


# ===============================
# TOOL 1: SEARCH RESTAURANTS
# ===============================

@mcp.tool()
def search_restaurants(
    ctx: Context,
    query: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    max_price: Annotated[int, Field(gt=0)] | None = None,
    max_eta_minutes: Annotated[int, Field(gt=0)] | None = None,
    vegetarian_only: bool = False,
    jain_only: bool = False,
    min_rating: Annotated[float, Field(ge=0, le=5)] = 0,
    min_spice_level: Annotated[int, Field(ge=0, le=5)] | None = None,
    max_spice_level: Annotated[int, Field(ge=0, le=5)] | None = None,
    exclude_allergens: list[str] | None = None,
    limit: Annotated[int, Field(ge=1, le=30)] = 10
) -> SearchResult:

    """
    Search open restaurants and eligible dishes.
    Query may contain a restaurant or dish name.
    Max price is a per-dish price limit in INR.
    Delivery ETA includes preparation and travel.
    """

    with authenticated_session(ctx) as (db, user):

        result = search_catalog(
            user=user,
            city=city,
            cuisine=cuisine,
            min_rating=min_rating,
            limit=limit,
            query=query,
            max_price=max_price,
            max_eta_minutes=max_eta_minutes,
            vegetarian_only=vegetarian_only,
            jain_only=jain_only,
            min_spice_level=min_spice_level,
            max_spice_level=max_spice_level,
            exclude_allergens=exclude_allergens
        )

        return SearchResult.model_validate(result)


# ===============================
# TOOL 2: GET MENU
# ===============================

@mcp.tool()
def get_menu(
    ctx: Context,
    restaurant_id: str,
    query: str | None = None,
    max_price: Annotated[int, Field(gt=0)] | None = None,
    max_eta_minutes: Annotated[int, Field(gt=0)] | None = None,
    vegetarian_only: bool = False,
    jain_only: bool = False,
    exclude_allergens: list[str] | None = None
) -> MenuResult:

    """
    Retrieve eligible dishes from a restaurant.
    Use its original restaurant ID.
    """

    with authenticated_session(ctx) as (db, user):

        result = get_filtered_menu(
            user=user,
            restaurant_id=restaurant_id,
            query=query,
            max_price=max_price,
            max_eta_minutes=max_eta_minutes,
            vegetarian_only=vegetarian_only,
            jain_only=jain_only,
            exclude_allergens=exclude_allergens
        )

        return MenuResult.model_validate(result)


# ===============================
# TOOL 3: ADD TO CART
# ===============================

@mcp.tool()
def add_to_cart(
    ctx: Context,
    dish_id: str,
    quantity: Annotated[int, Field(ge=0, le=99)] = 1,
    operation: Literal[
        "add",
        "set",
        "remove"
    ] = "add"
) -> CartResult:

    """
    Add quantity to a dish, set its exact quantity,
    or remove the dish. Backend validates diet,
    allergens and budget.
    """

    with authenticated_session(ctx) as (db, user):

        if operation == "add":

            result = cart_add(
                db,
                user,
                dish_id,
                quantity
            )

        else:

            result = change_cart(
                db,
                user,
                dish_id,
                0 if operation == "remove" else quantity
            )

        return CartResult.model_validate(result)


# ===============================
# TOOL 4: VIEW CART
# ===============================

@mcp.tool()
def view_cart(ctx: Context) -> CartResult:

    """
    View the authenticated user's current cart,
    total and remaining budget.
    """

    with authenticated_session(ctx) as (db, user):

        result = cart_view(db, user)

        return CartResult.model_validate(result)


# ===============================
# TOOL 5: PREVIEW ORDER
# ===============================

@mcp.tool()
def preview_order(ctx: Context) -> PreviewResult:

    """
    Preview the cart and generate a single-use
    confirmation ID. Always wait for explicit
    user confirmation before placing the order.
    """

    with authenticated_session(ctx) as (db, user):

        result = order_preview(db, user)

        return PreviewResult.model_validate(result)


# ===============================
# TOOL 6: PLACE ORDER
# ===============================

@mcp.tool()
def place_order(
    ctx: Context,
    confirmation_id: str,
    additional_confirmation_id: str | None = None
) -> PlacementResult:

    """
    Place an order using a valid confirmation ID.
    Call only after explicit user confirmation.
    Orders above INR 2000 require a second
    confirmation.
    """

    with authenticated_session(ctx) as (db, user):

        result = order_place(
            db,
            user,
            confirmation_id,
            additional_confirmation_id
        )

        return PlacementResult.model_validate(result)


# ===============================
# TOOL 7: TRACK ORDER
# ===============================

@mcp.tool()
def track_order(
    ctx: Context,
    order_id: str
) -> OrderResult:

    """
    Track an order belonging to the authenticated user.
    """

    with authenticated_session(ctx) as (db, user):

        result = order_track(
            db,
            user,
            order_id
        )

        return OrderResult.model_validate(result)


# ===============================
# TOOL 8: CANCEL ORDER
# ===============================

@mcp.tool()
def cancel_order(
    ctx: Context,
    order_id: str
) -> OrderResult:

    """
    Cancel an eligible order belonging to the user.
    Only PLACED or ACCEPTED orders may be cancelled.
    """

    with authenticated_session(ctx) as (db, user):

        result = order_cancel(
            db,
            user,
            order_id
        )

        return OrderResult.model_validate(result)


# ===============================
# HTTP BEARER AUTHENTICATION
# ===============================

class MCPBearerMiddleware:

    def __init__(self, app):
        self.app = app

    async def __call__(
        self,
        scope,
        receive,
        send
    ):

        if (
            scope["type"] == "http"
            and scope["path"].rstrip("/") == "/mcp"
        ):

            try:
                headers = Headers(scope=scope)

                user_id = extract_user_id(
                    headers.get("authorization")
                )

                with SessionLocal() as db:

                    if db.get(User, user_id) is None:
                        raise HTTPException(
                            status_code=401,
                            detail="User not found"
                        )

            except HTTPException as exc:

                response = JSONResponse(
                    {
                        "detail": exc.detail
                    },
                    status_code=401,
                    headers={
                        "WWW-Authenticate": "Bearer"
                    }
                )

                await response(
                    scope,
                    receive,
                    send
                )

                return

        await self.app(
            scope,
            receive,
            send
        )


mcp_http_app = mcp.streamable_http_app()

authenticated_mcp_app = MCPBearerMiddleware(
    mcp_http_app
)