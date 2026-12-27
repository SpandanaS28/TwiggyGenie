import math

from .catalog import load_catalog


CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567)
}


def calculate_distance(lat1, lon1, lat2, lon2):
    radius = 6371

    lat1, lon1, lat2, lon2 = map(
        math.radians,
        [lat1, lon1, lat2, lon2]
    )

    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )

    a = min(1, max(0, a))

    c = 2 * math.asin(math.sqrt(a))

    return radius * c


def estimate_delivery(user, dish, restaurant):
    if (
        user.latitude is not None
        and user.longitude is not None
    ):
        user_lat = user.latitude
        user_lon = user.longitude

    else:
        user_lat, user_lon = CITY_CENTERS[
            user.city
        ]

    distance = calculate_distance(
        user_lat,
        user_lon,
        restaurant["lat"],
        restaurant["lng"]
    )

    average_speed = 25

    travel_minutes = max(
        5,
        math.ceil(distance / average_speed * 60)
    )

    return {
        "distance_km": round(distance, 2),
        "prep_minutes": dish["prep_minutes"],
        "travel_minutes": travel_minutes,
        "eta_minutes": (
            dish["prep_minutes"] + travel_minutes
        )
    }


def estimate_cart_delivery(user, items):
    restaurants, dishes = load_catalog()

    estimates = []

    for dish_id in items:
        dish = dishes[dish_id]

        restaurant = restaurants[
            dish["restaurant_id"]
        ]

        estimate = estimate_delivery(
            user,
            dish,
            restaurant
        )

        estimates.append(
            estimate["eta_minutes"]
        )

    return max(estimates, default=0)