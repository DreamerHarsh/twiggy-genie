
from mcp.server.mcpserver import MCPServer, Context
from fastapi import HTTPException

from app import main as api


# Initialize MCP server
mcp = MCPServer(
    name="Twiggy Genie MCP Server",
    version="1.0.0",
    instructions=(
        "MCP server for Twiggy Genie food ordering. "
        "Always respect user dietary preferences and allergens. "
        "Never place an order without explicit user confirmation."
    )
)


# Authenticate every incoming MCP request
def authenticate(ctx: Context):
    headers = ctx.headers or {}
    authorization = headers.get("authorization")

    if not authorization:
        raise ValueError("Bearer token required")

    try:
        token, user = api.get_current_user(authorization)
        return token, user
    except HTTPException as exc:
        raise ValueError(exc.detail)


# Tool 1: Search restaurants
@mcp.tool()
def search_restaurants(
    ctx: Context,
    city: str = "",
    cuisine: str = "",
    diet: str = "",
    min_rating: float = 0,
    max_price: float = 0
) -> dict:
    """
    Search open restaurants in the authenticated user's city.

    Use diet for dietary preferences:
    veg, jain, eggetarian, or nonveg.
    Use cuisine only for cuisine types such as South Indian,
    North Indian, Chinese, or Italian.

    Dietary and allergen restrictions from the user's profile
    are always enforced automatically.
    """
    token, user = authenticate(ctx)

    return api.search_restaurants(
        city=city or None,
        cuisine=cuisine or None,
        diet=diet or None,
        min_rating=min_rating or None,
        max_price=max_price or None,
        auth=(token, user)
    )


# Tool 2: Get restaurant menu
@mcp.tool()
def get_menu(
    restaurant_id: str,
    ctx: Context
) -> dict:
    """
    Retrieve a restaurant's menu with dietary and allergen eligibility.
    Each dish indicates whether it is allowed for the user.
    """
    token, user = authenticate(ctx)

    return api.get_menu(
        restaurant_id=restaurant_id,
        auth=(token, user)
    )



# Tool 3: Add dish to cart
@mcp.tool()
def add_to_cart(
    dish_id: str,
    ctx: Context,
    quantity: int = 1
) -> dict:
    """
    Add a dish to the authenticated user's cart.
    Enforces dietary, allergen, restaurant availability and city restrictions.
    """

    token, user = authenticate(ctx)

    try:
        return api.add_to_cart(
            item=api.CartItem(
                dish_id=dish_id,
                quantity=quantity
            ),
            auth=(token, user)
        )

    except HTTPException as exc:
        return {
            "success": False,
            "error": exc.detail,
            "status_code": exc.status_code
        }



# Tool 4: View cart
@mcp.tool()
def view_cart(ctx: Context) -> dict:
    """View the authenticated user's cart and total amount."""

    token, user = authenticate(ctx)

    return api.view_cart(auth=(token, user))


# Tool 5: Preview order
@mcp.tool()
def preview_order(ctx: Context) -> dict:
    """
    Preview the cart and generate a temporary confirmation ID.
    The user must explicitly confirm before placing the order.
    """

    token, user = authenticate(ctx)

    return api.preview_order(
        request=api.PreviewRequest(),
        auth=(token, user)
    )


# Tool 6: Place order
@mcp.tool()
def place_order(
    confirmation_id: str,
    ctx: Context
) -> dict:
    """
    Place an order only with a valid, unexpired confirmation ID.
    """

    token, user = authenticate(ctx)

    return api.place_order(
        request=api.PlaceRequest(
            confirmation_id=confirmation_id
        ),
        auth=(token, user)
    )


# Tool: Discard pending order preview
@mcp.tool()
def discard_order_preview(ctx: Context) -> dict:
    """
    Discard a pending order preview when the user declines
    or decides not to proceed with an order.
    This does not cancel an already placed order.
    """

    token, user = authenticate(ctx)

    return api.discard_order_preview(
        auth=(token, user)
    )



# Tool 7: Track order
@mcp.tool()
def track_order(
    order_id: str,
    ctx: Context
) -> dict:
    """Track an order belonging to the authenticated user."""

    token, user = authenticate(ctx)

    try:
        return api.track_order(
            order_id=order_id,
            auth=(token, user)
        )

    except HTTPException as exc:
        return {
            "success": False,
            "error": exc.detail,
            "status_code": exc.status_code
        }




# Tool 8: Cancel order
@mcp.tool()
def cancel_order(
    order_id: str,
    ctx: Context
) -> dict:
    """Cancel an eligible order belonging to the authenticated user."""

    token, user = authenticate(ctx)

    try:
        return api.cancel_order(
            order_id=order_id,
            auth=(token, user)
        )

    except HTTPException as exc:
        return {
            "success": False,
            "error": exc.detail,
            "status_code": exc.status_code
        }
