import asyncio
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import (
    streamablehttp_client
)


BASE_URL = "http://127.0.0.1:8000"


async def main():

    async with httpx.AsyncClient() as client:

        response = await client.post(
            f"{BASE_URL}/api/eval/token",
            json={
                "city": "Bengaluru",
                "diet": "veg",
                "allergens": ["peanut"],
                "budget": 500
            }
        )

        response.raise_for_status()

        token = response.json()["token"]

    async with streamablehttp_client(
        f"{BASE_URL}/mcp",
        headers={
            "Authorization": f"Bearer {token}"
        }
    ) as (read, write, _):

        async with ClientSession(
            read,
            write
        ) as session:

            await session.initialize()

            print("MCP connected successfully!")

            tools = await session.list_tools()

            print("\nAvailable MCP tools:")

            names = set()

            for tool in tools.tools:

                print("-", tool.name)

                names.add(tool.name)

            expected = {
                "search_restaurants",
                "get_menu",
                "add_to_cart",
                "view_cart",
                "preview_order",
                "place_order",
                "track_order",
                "cancel_order"
            }

            assert names == expected

            print("\nAll 8 mandatory tools found.")

            result = await session.call_tool(
                "search_restaurants",
                arguments={
                    "max_price": 300,
                    "max_eta_minutes": 30,
                    "vegetarian_only": True,
                    "min_spice_level": 3,
                    "exclude_allergens": ["peanut"],
                    "limit": 5
                }
            )

            assert not result.isError

            data = result.structuredContent

            print("\nMatching restaurants:")
            print(data["count"])

            for restaurant in data["restaurants"]:

                print(
                    "\nRestaurant:",
                    restaurant["name"]
                )

                for dish in restaurant["matching_dishes"]:

                    print(
                        dish["dish_id"],
                        dish["name"],
                        "INR", dish["price"],
                        "ETA", dish["eta_minutes"],
                        "min"
                    )


if __name__ == "__main__":
    asyncio.run(main())