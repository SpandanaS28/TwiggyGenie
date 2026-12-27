from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    field_validator
)


DietType = Literal[
    "veg",
    "nonveg",
    "jain",
    "eggetarian"
]


class ProfileInput(BaseModel):
    city: str
    diet: DietType = "nonveg"

    allergens: list[str] = Field(default_factory=list)

    budget: int = Field(
        default=500,
        gt=0,
        le=100000
    )

    address: str = Field(
        default="",
        max_length=500
    )

    latitude: float | None = Field(
        default=None,
        ge=-90,
        le=90
    )

    longitude: float | None = Field(
        default=None,
        ge=-180,
        le=180
    )

    @field_validator("city")
    @classmethod
    def validate_city(cls, value):
        cities = [
            "Bengaluru",
            "Mumbai",
            "Delhi",
            "Hyderabad",
            "Chennai",
            "Pune"
        ]

        for city in cities:
            if value.strip().casefold() == city.casefold():
                return city

        raise ValueError("Unsupported city")

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values):
        aliases = {
            "peanuts": "peanut",
            "tree nuts": "tree_nut",
            "tree_nuts": "tree_nut",
            "eggs": "egg",
            "milk": "dairy",
            "wheat": "gluten"
        }

        normalized = []

        for value in values:
            value = value.strip().lower()
            value = aliases.get(value, value)

            if value:
                normalized.append(value)

        return sorted(set(normalized))


class RegisterRequest(ProfileInput):
    name: str = Field(min_length=1, max_length=100)

    email: str = Field(
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )

    password: str = Field(
        min_length=8,
        max_length=128
    )

    address: str = Field(
        min_length=1,
        max_length=500
    )


class LoginRequest(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=128)


class TokenResponse(BaseModel):
    token: str
    token_type: str = "bearer"


class UserResponse(ProfileInput):
    id: str
    name: str
    email: str

    model_config = ConfigDict(
        from_attributes=True
    )