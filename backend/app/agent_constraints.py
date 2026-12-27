import re

from .catalog import load_catalog
from .guardrails import validate_dish, validate_budget
from .delivery import estimate_delivery


ALLERGEN_ALIASES = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "nuts": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "shellfish": "shellfish",
    "egg": "egg",
    "eggs": "egg"
}


def extract_constraints(message, previous=None):

    constraints = dict(previous or {})

    text = message.lower().strip()

    # Extract budget
    budget_pattern = (
        r"(?:under|below|less than|at most|"
        r"up to|within|maximum|budget(?: of| is)?)"
        r"\s*(?:₹|rs\.?|inr)?\s*"
        r"(\d[\d,]*)\b"
    )

    for match in re.finditer(budget_pattern, text):

        remaining = text[match.end():]

        if re.match(
            r"\s*(?:minutes?|mins?|hours?|people)\b",
            remaining
        ):
            continue

        budget = int(
            match.group(1).replace(",", "")
        )

        if budget > 0:
            constraints["max_total"] = budget

    # Extract delivery time
    eta_match = re.search(
        r"(?:within|in|under|at most|below)\s*"
        r"(\d+)\s*(?:minutes?|mins?)\b",
        text
    )

    if eta_match:
        constraints["max_eta_minutes"] = int(
            eta_match.group(1)
        )

    # Extract dietary requirements
    if re.search(r"\bjain\b", text):
        constraints["jain_only"] = True
        constraints["vegetarian_only"] = True

    if re.search(
        r"(?<!non-)(?<!non )\b(?:vegetarian|veg)\b",
        text
    ):
        constraints["vegetarian_only"] = True

    # Extract spice preference
    if re.search(
        r"\b(?:not spicy|less spicy|mild|low spice)\b",
        text
    ):
        constraints["max_spice_level"] = 2

        constraints.pop(
            "min_spice_level",
            None
        )

    elif re.search(r"\bspicy\b", text):

        constraints["min_spice_level"] = 3

        constraints.pop(
            "max_spice_level",
            None
        )

    # Extract allergens
    excluded = set(
        constraints.get("exclude_allergens", [])
    )

    for alias, normalized in ALLERGEN_ALIASES.items():

        escaped = re.escape(alias)

        patterns = [
            rf"\b(?:no|without|avoid|allergic to|allergy to|free from)\s+{escaped}\b",
            rf"\b{escaped}[- ]free\b"
        ]

        if any(
            re.search(pattern, text)
            for pattern in patterns
        ):
            excluded.add(normalized)

    if excluded:
        constraints["exclude_allergens"] = sorted(
            excluded
        )

    return constraints


def apply_search_constraints(
    arguments,
    constraints,
    tool_name
):

    result = dict(arguments)

    # Apply maximum price
    if "max_total" in constraints:

        existing = result.get("max_price")

        result["max_price"] = min(
            existing
            if existing is not None
            else constraints["max_total"],
            constraints["max_total"]
        )

    # Apply maximum delivery ETA
    if "max_eta_minutes" in constraints:

        existing = result.get("max_eta_minutes")

        result["max_eta_minutes"] = min(
            existing
            if existing is not None
            else constraints["max_eta_minutes"],
            constraints["max_eta_minutes"]
        )

    # Preserve dietary preferences
    if constraints.get("vegetarian_only"):
        result["vegetarian_only"] = True

    if constraints.get("jain_only"):
        result["jain_only"] = True

    # Combine allergen exclusions
    excluded = set(
        result.get("exclude_allergens") or []
    )

    excluded.update(
        constraints.get("exclude_allergens", [])
    )

    if excluded:
        result["exclude_allergens"] = sorted(
            excluded
        )

    # Spice filters are supported by search_restaurants
    if tool_name == "search_restaurants":

        if "min_spice_level" in constraints:

            existing = result.get("min_spice_level")

            result["min_spice_level"] = max(
                existing if existing is not None else 0,
                constraints["min_spice_level"]
            )

        if "max_spice_level" in constraints:

            existing = result.get("max_spice_level")

            result["max_spice_level"] = min(
                existing if existing is not None else 5,
                constraints["max_spice_level"]
            )

    return result


def proposed_cart(
    current_items,
    dish_id,
    quantity,
    operation="add"
):

    items = {
        item["dish_id"]: item["quantity"]
        for item in current_items
    }

    existing = items.get(dish_id, 0)

    if operation == "remove":
        items.pop(dish_id, None)

    elif operation == "set":

        if quantity == 0:
            items.pop(dish_id, None)

        else:
            items[dish_id] = quantity

    elif operation == "add":
        items[dish_id] = existing + quantity

    else:
        raise ValueError("Invalid cart operation")

    return [
        {
            "dish_id": current_id,
            "quantity": count
        }
        for current_id, count in items.items()
    ]


def validate_cart_constraints(
    user,
    items,
    constraints
):

    total = 0

    excluded = set(
        constraints.get("exclude_allergens", [])
    )

    for item in items:

        dish_id = item["dish_id"]
        quantity = item["quantity"]

        if quantity <= 0 or quantity > 99:
            raise ValueError("Invalid dish quantity")

        # Existing backend guardrails
        dish, restaurant = validate_dish(
            user,
            dish_id
        )

        total += dish["price"] * quantity

        # Additional vegetarian restriction
        if (
            constraints.get("vegetarian_only")
            and dish["veg_type"] != "veg"
        ):
            raise ValueError(
                "Dish violates the requested vegetarian diet"
            )

        # Additional Jain restriction
        if constraints.get("jain_only"):

            if (
                dish["veg_type"] != "veg"
                or not dish["jain_friendly"]
            ):
                raise ValueError(
                    "Dish is not Jain-friendly"
                )

        # Additional allergen restriction
        dish_allergens = set(
            dish["allergens"]
        )

        if dish["veg_type"] == "egg":
            dish_allergens.add("egg")

        conflicts = excluded.intersection(
            dish_allergens
        )

        if conflicts:
            raise ValueError(
                "Requested allergen restriction violated: "
                + ", ".join(sorted(conflicts))
            )

        # Delivery ETA restriction
        if "max_eta_minutes" in constraints:

            delivery = estimate_delivery(
                user,
                dish,
                restaurant
            )

            if (
                delivery["eta_minutes"]
                > constraints["max_eta_minutes"]
            ):
                raise ValueError(
                    "Dish exceeds requested delivery time"
                )

        # Spice restriction
        if "min_spice_level" in constraints:

            if (
                dish["spice_level"]
                < constraints["min_spice_level"]
            ):
                raise ValueError(
                    "Dish is not spicy enough"
                )

        if "max_spice_level" in constraints:

            if (
                dish["spice_level"]
                > constraints["max_spice_level"]
            ):
                raise ValueError(
                    "Dish is too spicy"
                )

    validate_budget(user, total)

    if "max_total" in constraints:

        if total > constraints["max_total"]:

            raise ValueError(
                f"Cart exceeds requested budget of INR "
                f"{constraints['max_total']}"
            )

    return total