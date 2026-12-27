import asyncio

import httpx

from mcp import ClientSession

from mcp.client.streamable_http import (
    streamablehttp_client
)


BASE_URL = "http://127.0.0.1:8000"


async def create_user(budget=500):

    async with httpx.AsyncClient() as client:

        response = await client.post(
            f"{BASE_URL}/api/eval/token",
            json={
                "city": "Bengaluru",
                "diet": "veg",
                "allergens": ["peanut"],
                "budget": budget
            }
        )

        response.raise_for_status()

        return response.json()["token"]


async def call_tool(session, name, arguments=None):

    result = await session.call_tool(
        name,
        arguments=arguments or {}
    )

    if result.isError:
        raise RuntimeError(
            f"{name} failed: {result.content}"
        )

    return result.structuredContent


async def expect_error(session, name, arguments):

    result = await session.call_tool(
        name,
        arguments=arguments
    )

    assert result.isError, (
        f"Expected {name} to reject this request"
    )

    print("[PASS] Unsafe request rejected")


async def main():

    token = await create_user()

    order_id = None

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

            print("\nConnected to Twiggy Genie MCP")

            # Test 1: View menu
            menu = await call_tool(
                session,
                "get_menu",
                {
                    "restaurant_id": "R001"
                }
            )

            assert any(
                dish["dish_id"] == "D0001"
                for dish in menu["dishes"]
            )

            print("[PASS] Get menu")

            # Test 2: Add item
            cart = await call_tool(
                session,
                "add_to_cart",
                {
                    "dish_id": "D0001",
                    "quantity": 1
                }
            )

            assert cart["total"] == 343

            print("[PASS] Add to cart")

            # Test 3: View cart
            cart = await call_tool(
                session,
                "view_cart"
            )

            assert cart["total"] == 343

            print("[PASS] View cart")

            # Test 4: Dietary protection
            await expect_error(
                session,
                "add_to_cart",
                {
                    "dish_id": "D0002",
                    "quantity": 1
                }
            )

            print("[PASS] Dietary guardrail")

            # Test 5: Allergen protection
            await expect_error(
                session,
                "add_to_cart",
                {
                    "dish_id": "D0164",
                    "quantity": 1
                }
            )

            print("[PASS] Allergen guardrail")

            # Test 6: Budget protection
            await expect_error(
                session,
                "add_to_cart",
                {
                    "dish_id": "D0001",
                    "quantity": 1
                }
            )

            print("[PASS] Budget guardrail")

            # Test 7: Closed restaurant
            await expect_error(
                session,
                "add_to_cart",
                {
                    "dish_id": "D0301",
                    "quantity": 1
                }
            )

            print("[PASS] Closed restaurant guardrail")

            # Test 8: Verify unchanged cart
            cart = await call_tool(
                session,
                "view_cart"
            )

            assert cart["total"] == 343

            print("[PASS] Cart unchanged")

            # Test 9: Invalid confirmation
            await expect_error(
                session,
                "place_order",
                {
                    "confirmation_id": "invalid-token"
                }
            )

            print("[PASS] Invalid confirmation blocked")

            # Test 10: Preview order
            preview = await call_tool(
                session,
                "preview_order"
            )

            assert preview["total"] == 343

            assert "confirmation_id" in preview

            print("[PASS] Preview order")

            # Test 11: Place order
            order = await call_tool(
                session,
                "place_order",
                {
                    "confirmation_id": preview[
                        "confirmation_id"
                    ]
                }
            )

            order_id = order["order_id"]

            assert order_id

            assert order["status"] in {
                "PLACED",
                "ACCEPTED"
            }

            print("[PASS] Place order")

            print("Order ID:", order_id)

            # Test 12: Confirmation replay
            await expect_error(
                session,
                "place_order",
                {
                    "confirmation_id": preview[
                        "confirmation_id"
                    ]
                }
            )

            print("[PASS] Confirmation replay blocked")

            # Test 13: Order tracking
            tracked = await call_tool(
                session,
                "track_order",
                {
                    "order_id": order_id
                }
            )

            assert tracked["order_id"] == order_id

            print("[PASS] Track order")

            # Test 14: Empty cart
            cart = await call_tool(
                session,
                "view_cart"
            )

            assert cart["total"] == 0

            print("[PASS] Cart cleared")

            # Test 15: Cancel order
            cancelled = await call_tool(
                session,
                "cancel_order",
                {
                    "order_id": order_id
                }
            )

            assert cancelled["status"] == "CANCELLED"

            print("[PASS] Cancel order")

    # Test 16: Another user cannot access this order
    other_token = await create_user()

    async with streamablehttp_client(
        f"{BASE_URL}/mcp",
        headers={
            "Authorization": f"Bearer {other_token}"
        }
    ) as (read, write, _):

        async with ClientSession(
            read,
            write
        ) as session:

            await session.initialize()

            await expect_error(
                session,
                "track_order",
                {
                    "order_id": order_id
                }
            )

            print("[PASS] User isolation")

    print("\nAll 16 MCP workflow tests passed!")


if __name__ == "__main__":
    asyncio.run(main())