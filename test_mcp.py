
import asyncio
import json
import httpx2

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


BASE_URL = "http://127.0.0.1:8000"

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
    "discard_order_preview"
}


def tool_has_error(result):
    """Support both MCP SDK naming conventions."""
    return getattr(
        result,
        "isError",
        getattr(result, "is_error", False)
    )


def parse_tool_result(result):
    """Safely parse an MCP tool response."""
    if tool_has_error(result):
        return None

    if not result.content or not hasattr(result.content[0], "text"):
        return None

    try:
        return json.loads(result.content[0].text)
    except (json.JSONDecodeError, TypeError):
        return None


async def main():

    # Step 1: Create a test user
    async with httpx2.AsyncClient() as http:
        response = await http.post(
            f"{BASE_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanuts"],
                "city": "Bengaluru",
                "budget": 500
            }
        )

        response.raise_for_status()
        token = response.json()["token"]

    print("Test user created.")

    # Step 2: Connect to MCP server
    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {token}"}
    ) as http:

        async with streamable_http_client(
            f"{BASE_URL}/mcp",
            http_client=http
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream, write_stream
            ) as session:

                await session.initialize()

                print("MCP connected.")

                # Step 3: Discover all MCP tools
                tools_result = await session.list_tools()

                discovered_tools = {
                    tool.name for tool in tools_result.tools
                }

                print("\n========== MCP TOOL DISCOVERY ==========")

                for tool_name in sorted(discovered_tools):
                    print("[FOUND]", tool_name)

                print("\nTotal tools discovered:", len(discovered_tools))

                missing_tools = EXPECTED_TOOLS - discovered_tools
                unexpected_tools = discovered_tools - EXPECTED_TOOLS

                if missing_tools:
                    print("[MISSING TOOLS]", sorted(missing_tools))

                if unexpected_tools:
                    print("[ADDITIONAL TOOLS]", sorted(unexpected_tools))

                assert not missing_tools, (
                    f"Missing required MCP tools: {missing_tools}"
                )

                print("\nSUCCESS: All 9 required MCP tools are registered!")

                # Step 4: Add a dish to cart
                print("\n========== CART TEST ==========")

                add_result = await session.call_tool(
                    "add_to_cart",
                    arguments={
                        "dish_id": "D0005",
                        "quantity": 1
                    }
                )

                add_data = parse_tool_result(add_result)

                print("Add to cart:", add_data)

                assert add_data and add_data.get("total") == 286, (
                    "Failed to add the expected dish to cart."
                )

                # Step 5: Preview order
                print("\n========== ORDER PREVIEW TEST ==========")

                preview = await session.call_tool(
                    "preview_order",
                    arguments={}
                )

                preview_data = parse_tool_result(preview)

                print("Preview result:", preview_data)

                assert preview_data and "confirmation_id" in preview_data, (
                    "Order preview failed!"
                )

                confirmation_id = preview_data["confirmation_id"]

                # Step 6: Attempt placement without approval
                print("\n========== ORDER APPROVAL SAFETY TEST ==========")

                placed = await session.call_tool(
                    "place_order",
                    arguments={
                        "confirmation_id": confirmation_id
                    }
                )

                print("Placement rejected:", tool_has_error(placed))

                assert tool_has_error(placed), (
                    "SECURITY FAILURE: Order was placed without explicit approval!"
                )

                print(
                    "SUCCESS: Direct order placement rejected "
                    "without explicit user approval."
                )

                # Step 7: Verify cart remains unchanged
                print("\n========== CART PRESERVATION TEST ==========")

                cart_result = await session.call_tool(
                    "view_cart",
                    arguments={}
                )

                cart_data = parse_tool_result(cart_result)

                print("Cart after rejected placement:", cart_data)

                assert cart_data is not None, (
                    "Could not retrieve cart after rejected placement."
                )

                assert cart_data.get("total") == 286, (
                    "Cart total changed after rejected placement!"
                )

                assert cart_data.get("items"), (
                    "Cart should remain intact after rejected placement!"
                )

                print("SUCCESS: Cart preserved after rejected placement.")

                # Step 8: Discard the pending preview
                print("\n========== DISCARD PREVIEW TEST ==========")

                discard_result = await session.call_tool(
                    "discard_order_preview",
                    arguments={}
                )

                discard_data = parse_tool_result(discard_result)

                print("Discard result:", discard_data)

                assert discard_data is not None, (
                    "Failed to discard pending preview."
                )

                # Step 9: Verify cart is still preserved
                cart_result = await session.call_tool(
                    "view_cart",
                    arguments={}
                )

                cart_data = parse_tool_result(cart_result)

                assert cart_data and cart_data.get("total") == 286, (
                    "Discarding preview should not clear the cart."
                )

                print("SUCCESS: Preview discarded; cart preserved.")

                # Step 10: Final summary
                print("\n========== FINAL TEST SUMMARY ==========")
                print("[PASSED] MCP connection")
                print("[PASSED] All 9 MCP tools registered")
                print("[PASSED] Add to cart")
                print("[PASSED] Order preview")
                print("[PASSED] Direct placement rejected without approval")
                print("[PASSED] Cart preserved after rejection")
                print("[PASSED] Discard order preview")
                print("[PASSED] Cart preserved after discarding preview")

                print("\nALL MCP SAFETY TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    asyncio.run(main())
