from fastapi import HTTPException

from .catalog import load_catalog
from .guardrails import validate_dish
from .delivery import estimate_delivery


def find_matching_dishes(
    user,
    restaurant,
    query=None,
    max_price=None,
    max_eta_minutes=None,
    vegetarian_only=False,
    jain_only=False,
    min_spice_level=None,
    max_spice_level=None,
    exclude_allergens=None
):
    _, dishes = load_catalog()

    results = []

    price_limit = min(
        user.budget,
        max_price if max_price is not None else user.budget
    )

    aliases = {
        "peanuts": "peanut",
        "tree nuts": "tree_nut",
        "tree_nuts": "tree_nut",
        "eggs": "egg",
        "milk": "dairy"
    }

    excluded = {
        aliases.get(
            value.strip().lower(),
            value.strip().lower()
        )
        for value in (exclude_allergens or [])
    }

    for dish in dishes.values():

        if dish["restaurant_id"] != restaurant["id"]:
            continue

        try:
            validate_dish(user, dish["id"])

        except HTTPException:
            continue

        if dish["price"] > price_limit:
            continue

        if vegetarian_only and dish["veg_type"] != "veg":
            continue

        if jain_only and (
            dish["veg_type"] != "veg"
            or not dish["jain_friendly"]
        ):
            continue

        if min_spice_level is not None:
            if dish["spice_level"] < min_spice_level:
                continue

        if max_spice_level is not None:
            if dish["spice_level"] > max_spice_level:
                continue

        dish_allergens = set(dish["allergens"])

        if dish["veg_type"] == "egg":
            dish_allergens.add("egg")

        if excluded.intersection(dish_allergens):
            continue

        if query:
            searchable = (
                dish["name"]
                + " "
                + restaurant["name"]
                + " "
                + restaurant["cuisine"]
            ).casefold()

            if query.casefold() not in searchable:
                continue

        delivery = estimate_delivery(
            user,
            dish,
            restaurant
        )

        if max_eta_minutes is not None:
            if delivery["eta_minutes"] > max_eta_minutes:
                continue

        results.append({
            "id": dish["id"],
            "dish_id": dish["id"],
            "restaurant_id": restaurant["id"],
            "name": dish["name"],
            "price": dish["price"],
            "rating": dish["rating"],
            "veg_type": dish["veg_type"],
            "jain_friendly": dish["jain_friendly"],
            "spice_level": dish["spice_level"],
            "allergens": sorted(dish_allergens),
            **delivery
        })

    results.sort(
        key=lambda item: (
            -item["rating"],
            item["price"],
            item["eta_minutes"]
        )
    )

    return results


def search_catalog(
    user,
    city=None,
    cuisine=None,
    min_rating=0,
    limit=10,
    **filters
):
    restaurants, _ = load_catalog()

    if city and city.casefold() != user.city.casefold():
        return {
            "count": 0,
            "restaurants": []
        }

    results = []

    for restaurant in restaurants.values():

        if restaurant["city"] != user.city:
            continue

        if not restaurant["is_open"]:
            continue

        if restaurant["rating"] < min_rating:
            continue

        if cuisine and cuisine.casefold() not in restaurant["cuisine"].casefold():
            continue

        matches = find_matching_dishes(
            user,
            restaurant,
            **filters
        )

        if not matches:
            continue

        results.append({
            "id": restaurant["id"],
            "restaurant_id": restaurant["id"],
            "name": restaurant["name"],
            "city": restaurant["city"],
            "cuisine": restaurant["cuisine"],
            "rating": restaurant["rating"],
            "is_open": restaurant["is_open"],
            "min_price": min(
                dish["price"] for dish in matches
            ),
            "min_eta_minutes": min(
                dish["eta_minutes"] for dish in matches
            ),
            "matching_dishes": matches[:8]
        })

    results.sort(
        key=lambda item: (
            -item["rating"],
            item["min_price"],
            item["min_eta_minutes"]
        )
    )

    return {
        "count": len(results),
        "restaurants": results[:limit]
    }


def get_filtered_menu(
    user,
    restaurant_id,
    **filters
):
    restaurants, _ = load_catalog()

    restaurant = restaurants.get(restaurant_id)

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    dishes = find_matching_dishes(
        user,
        restaurant,
        **filters
    )

    return {
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant["name"],
        "is_open": restaurant["is_open"],
        "count": len(dishes),
        "dishes": dishes
    }