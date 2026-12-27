import json
from functools import lru_cache
from pathlib import Path

DATA_DIR = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "twiggy_genie_v1"
)


@lru_cache(maxsize=1)
def load_catalog():
    restaurants = json.loads(
        (DATA_DIR / "restaurants.json").read_text(
            encoding="utf-8"
        )
    )

    dishes = json.loads(
        (DATA_DIR / "dishes.json").read_text(
            encoding="utf-8"
        )
    )

    restaurants_by_id = {
        item["id"]: item for item in restaurants
    }

    dishes_by_id = {
        item["id"]: item for item in dishes
    }

    if len(restaurants_by_id) != len(restaurants):
        raise ValueError("Duplicate restaurant IDs")

    if len(dishes_by_id) != len(dishes):
        raise ValueError("Duplicate dish IDs")

    if any(
        dish["restaurant_id"] not in restaurants_by_id
        for dish in dishes
    ):
        raise ValueError("Invalid restaurant reference")

    return restaurants_by_id, dishes_by_id