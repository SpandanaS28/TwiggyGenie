from fastapi import HTTPException

from .catalog import load_catalog


def validate_dish(user, dish_id):
    restaurants, dishes = load_catalog()

    dish = dishes.get(dish_id)

    if dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found"
        )

    restaurant = restaurants.get(
        dish["restaurant_id"]
    )

    # Block closed restaurants
    if not restaurant["is_open"]:
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed"
        )

    # Block orders outside the user's city
    if restaurant["city"].casefold() != user.city.casefold():
        raise HTTPException(
            status_code=400,
            detail="Restaurant is outside your delivery city"
        )

    # Diet validation
    diet = user.diet
    veg_type = dish["veg_type"]

    allowed_types = {
        "veg": {"veg"},
        "jain": {"veg"},
        "eggetarian": {"veg", "egg"},
        "nonveg": {"veg", "egg", "nonveg"}
    }

    if veg_type not in allowed_types.get(diet, set()):
        raise HTTPException(
            status_code=400,
            detail="Dish violates your dietary preferences"
        )

    if diet == "jain" and not dish["jain_friendly"]:
        raise HTTPException(
            status_code=400,
            detail="Dish is not Jain-friendly"
        )

    # Allergen validation
    user_allergens = set(user.allergens or [])

    dish_allergens = set(
        dish.get("allergens", [])
    )

    if veg_type == "egg":
        dish_allergens.add("egg")

    conflicts = user_allergens.intersection(
        dish_allergens
    )

    if conflicts:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Allergen restriction violated",
                "allergens": sorted(conflicts)
            }
        )

    return dish, restaurant


def validate_budget(user, total):
    if total > user.budget:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Order exceeds your budget",
                "budget": user.budget,
                "total": total
            }
        )