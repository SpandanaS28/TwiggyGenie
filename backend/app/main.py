from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .catalog import load_catalog
from .auth import router as auth_router
from .cart import router as cart_router
from .orders import router as orders_router
from .chat import router as chat_router
from .database import Base, engine
from .mcp_server import mcp, authenticated_mcp_app


# Project paths

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


# Application lifespan

@asynccontextmanager
async def lifespan(app):

    Base.metadata.create_all(bind=engine)

    async with mcp.session_manager.run():
        yield


# FastAPI application

app = FastAPI(
    title="Twiggy Genie Commerce API",
    description="AI-powered food ordering platform with MCP and Groq AI",
    version="1.0.0",
    lifespan=lifespan
)


# Register API routers

app.include_router(auth_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(chat_router)


# Home endpoint

@app.get("/", tags=["System"])
def home():

    frontend_index = FRONTEND_DIST / "index.html"

    if frontend_index.is_file():
        return FileResponse(frontend_index)

    return {
        "message": "Welcome to Twiggy Genie",
        "status": "running",
        "mcp_endpoint": "/mcp"
    }


# Health check

@app.get("/health", tags=["System"])
def health():

    restaurants, dishes = load_catalog()

    return {
        "status": "ok",
        "restaurants": len(restaurants),
        "dishes": len(dishes)
    }


# Search restaurants

@app.get("/api/restaurants", tags=["Restaurants"])
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float = Query(0, ge=0, le=5),
    open_only: bool = True,
    limit: int = Query(30, ge=1, le=120)
):

    restaurants, _ = load_catalog()

    results = []

    for restaurant in restaurants.values():

        if city and restaurant["city"].casefold() != city.casefold():
            continue

        if cuisine and cuisine.casefold() not in restaurant["cuisine"].casefold():
            continue

        if restaurant["rating"] < min_rating:
            continue

        if open_only and not restaurant["is_open"]:
            continue

        results.append({
            key: value
            for key, value in restaurant.items()
            if key != "description"
        })

    results.sort(
        key=lambda item: item["rating"],
        reverse=True
    )

    return {
        "count": len(results),
        "restaurants": results[:limit]
    }


# Get restaurant menu

@app.get(
    "/api/restaurants/{restaurant_id}/menu",
    tags=["Restaurants"]
)
def get_menu(restaurant_id: str):

    restaurants, dishes = load_catalog()

    restaurant = restaurants.get(restaurant_id)

    if restaurant is None:

        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    menu = [
        dish
        for dish in dishes.values()
        if dish["restaurant_id"] == restaurant_id
    ]

    return {
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant["name"],
        "is_open": restaurant["is_open"],
        "dishes": menu
    }


# Serve React production assets

ASSETS_DIR = FRONTEND_DIST / "assets"

if ASSETS_DIR.is_dir():

    app.mount(
        "/assets",
        StaticFiles(directory=str(ASSETS_DIR)),
        name="frontend_assets"
    )


# Application favicon

@app.get("/favicon.svg", include_in_schema=False)
def favicon():

    path = FRONTEND_DIST / "favicon.svg"

    if not path.is_file():
        raise HTTPException(status_code=404)

    return FileResponse(path)


# Application icons

@app.get("/icons.svg", include_in_schema=False)
def icons():

    path = FRONTEND_DIST / "icons.svg"

    if not path.is_file():
        raise HTTPException(status_code=404)

    return FileResponse(path)


# Mount authenticated MCP server
# Keep this at the bottom.

app.mount("/", authenticated_mcp_app)