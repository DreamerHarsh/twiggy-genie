import traceback
import json
import os
import secrets
import math
import uuid
from datetime import datetime, timedelta, time
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import re

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

app = FastAPI(
    title="Twiggy Genie Commerce API",
    description="Food ordering API powered by Twiggy Genie",
    version="1.0.0"
)

# Load the supplied dataset
with open(DATA_DIR / "restaurants.json", encoding="utf-8") as f:
    RESTAURANTS = json.load(f)

with open(DATA_DIR / "dishes.json", encoding="utf-8") as f:
    DISHES = json.load(f)

with open(DATA_DIR / "intents.json", encoding="utf-8") as f:
    INTENTS = json.load(f)

# In-memory stores (user-isolated)
USERS = {}
CARTS = {}
ORDERS = {}
CONFIRMATIONS = {}
ORDER_APPROVALS = {}
WEB_SESSIONS = {}
MAX_ORDER_AMOUNT = 2000


class TokenProfile(BaseModel):
    diet: str
    allergens: list[str] = []
    city: str
    budget: float = 500


class CartItem(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class PreviewRequest(BaseModel):
    pass


class PlaceRequest(BaseModel):
    confirmation_id: str
class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None



def get_current_user(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required")

    token = authorization.replace("Bearer ", "", 1).strip()
    user = USERS.get(token)

    if not user:
        raise HTTPException(401, "Invalid or expired user token")

    return token, user


def get_restaurant(restaurant_id):
    return next(
        (r for r in RESTAURANTS if r["id"] == restaurant_id),
        None
    )


def get_dish(dish_id):
    return next(
        (d for d in DISHES if d["id"] == dish_id),
        None
    )


def is_diet_allowed(dish, diet):
    veg_type = dish["veg_type"].lower()

    if diet == "veg":
        return veg_type == "veg"

    if diet == "jain":
        return veg_type == "veg" and dish["jain_friendly"] is True

    if diet == "eggetarian":
        return veg_type in ("veg", "egg")

    if diet == "nonveg":
        return True

    return False



def validate_dish(dish, user):
    if not is_diet_allowed(dish, user["diet"]):
        return False, "Dietary restriction violation"

    def normalize_allergen(allergen):
        allergen = allergen.lower().strip()

        aliases = {
            "peanuts": "peanut",
            "tree nuts": "tree_nut",
            "tree-nut": "tree_nut",
            "tree_nuts": "tree_nut"
        }

        return aliases.get(allergen, allergen)

    dish_allergens = {
        normalize_allergen(a)
        for a in dish.get("allergens", [])
    }

    user_allergens = {
        normalize_allergen(a)
        for a in user.get("allergens", [])
    }

    if dish_allergens.intersection(user_allergens):
        return False, "Dish contains a restricted allergen"

    return True, "Allowed"


def calculate_eta(dish, restaurant):
    # Approximate travel time using a city-centre fallback.
    # Exact address-based travel can be added later.
    city_centres = {
        "Bengaluru": (12.9716, 77.5946),
        "Mumbai": (19.0760, 72.8777),
        "Delhi": (28.6139, 77.2090),
        "Hyderabad": (17.3850, 78.4867),
        "Chennai": (13.0827, 80.2707),
        "Pune": (18.5204, 73.8567)
    }

    centre = city_centres.get(restaurant["city"])
    if not centre:
        return dish["prep_minutes"] + 20

    lat1, lon1 = map(math.radians, centre)
    lat2 = math.radians(restaurant["lat"])
    lon2 = math.radians(restaurant["lng"])

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    distance = 6371 * 2 * math.asin(math.sqrt(a))
    travel_minutes = math.ceil(distance / 0.35)

    return dish["prep_minutes"] + travel_minutes


def get_cart_total(cart):
    return sum(
        get_dish(item["dish_id"])["price"] * item["quantity"]
        for item in cart
    )


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "running",
        "restaurants": len(RESTAURANTS),
        "dishes": len(DISHES)
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


# Mandatory evaluator endpoint

@app.post("/api/eval/token")
def create_eval_token(profile: TokenProfile):
    if profile.diet not in ["veg", "jain", "eggetarian", "nonveg"]:
        raise HTTPException(400, "Invalid diet")

    token = secrets.token_urlsafe(32)

    user_data = profile.model_dump()
    user_data["user_id"] = secrets.token_urlsafe(16)

    USERS[token] = user_data
    CARTS[token] = []

    return {"token": token}



@app.get("/api/profile")
def get_profile(auth=Depends(get_current_user)):
    token, user = auth
    return user


# Restaurant search
@app.get("/api/restaurants")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    max_price: float | None = None,
    diet: str | None = None,
    auth=Depends(get_current_user)
):
    _, user = auth
    results = []

    for restaurant in RESTAURANTS:
        if not restaurant["is_open"]:
            continue

        if city and restaurant["city"].lower() != city.lower():
            continue

        if restaurant["city"].lower() != user["city"].lower():
            continue

        if cuisine and cuisine.lower() not in restaurant["cuisine"].lower():
            continue

        if min_rating is not None and restaurant["rating"] < min_rating:
            continue

        restaurant_dishes = [
            d for d in DISHES
            if d["restaurant_id"] == restaurant["id"]
        ]

        allowed = [
            d for d in restaurant_dishes
            if validate_dish(d, user)[0]
            and (max_price is None or d["price"] <= max_price)
        ]

        if diet and not any(
            is_diet_allowed(d, diet) for d in allowed
        ):
            continue

        results.append({
            **restaurant,
            "matching_dishes": len(allowed)
        })

    return {"count": len(results), "restaurants": results}


# Menu retrieval
@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    auth=Depends(get_current_user)
):
    _, user = auth

    restaurant = get_restaurant(restaurant_id)

    if not restaurant:
        raise HTTPException(404, "Restaurant not found")

    menu = []

    for dish in DISHES:
        if dish["restaurant_id"] != restaurant_id:
            continue

        allowed, reason = validate_dish(dish, user)

        menu.append({
            **dish,
            "allowed": allowed,
            "restriction_reason": None if allowed else reason
        })

    return {
        "restaurant": restaurant,
        "menu": menu
    }



# Add to cart
@app.post("/api/cart/items")
def add_to_cart(
    item: CartItem,
    auth=Depends(get_current_user)
):
    token, user = auth

    dish = get_dish(item.dish_id)

    if not dish:
        raise HTTPException(404, "Dish not found")

    allowed, reason = validate_dish(dish, user)

    if not allowed:
        raise HTTPException(403, reason)

    restaurant = get_restaurant(dish["restaurant_id"])

    if not restaurant or not restaurant["is_open"]:
        raise HTTPException(400, "Restaurant is closed")

    if restaurant["city"].lower() != user["city"].lower():
        raise HTTPException(400, "Restaurant is outside your city")

    cart = CARTS[token]

    # Create a proposed cart without modifying the actual cart
    proposed_cart = [i.copy() for i in cart]

    existing = next(
        (i for i in proposed_cart if i["dish_id"] == item.dish_id),
        None
    )

    if existing:
        existing["quantity"] += item.quantity
    else:
        proposed_cart.append(item.model_dump())

    # Enforce the user's personal budget
    proposed_total = get_cart_total(proposed_cart)

    if proposed_total > user["budget"]:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Adding this item would exceed your budget of "
                f"₹{user['budget']}. Your proposed cart total is "
                f"₹{proposed_total}."
            )
        )

    # Update the real cart only after all validations pass
    CARTS[token] = proposed_cart

    CONFIRMATIONS.pop(token, None)

    return {
        "message": "Item added to cart",
        "cart": proposed_cart,
        "total": proposed_total
    }



@app.get("/api/cart")
def view_cart(auth=Depends(get_current_user)):
    token, _ = auth
    cart = CARTS[token]

    details = []

    for item in cart:
        dish = get_dish(item["dish_id"])
        restaurant = get_restaurant(dish["restaurant_id"])

        details.append({
            **item,
            "name": dish["name"],
            "price": dish["price"],
            "restaurant": restaurant["name"],
            "subtotal": dish["price"] * item["quantity"]
        })

    return {
        "items": details,
        "total": get_cart_total(cart)
    }



# Preview order and issue confirmation ID
@app.post("/api/orders/preview")
def preview_order(
    request: PreviewRequest,
    auth=Depends(get_current_user)
):
    token, user = auth
    cart = CARTS[token]

    if not cart:
        raise HTTPException(400, "Cart is empty")

    for item in cart:
        dish = get_dish(item["dish_id"])

        if not dish:
            raise HTTPException(404, "Dish not found")

        restaurant = get_restaurant(dish["restaurant_id"])

        if not restaurant or not restaurant["is_open"]:
            raise HTTPException(400, "Restaurant is closed")

        if restaurant["city"].lower() != user["city"].lower():
            raise HTTPException(400, "Restaurant is outside your city")

        allowed, reason = validate_dish(dish, user)

        if not allowed:
            raise HTTPException(403, reason)

    total = get_cart_total(cart)

    # Enforce personal user budget
    if total > user["budget"]:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Order exceeds your personal budget of "
                f"₹{user['budget']}. Current total: ₹{total}."
            )
        )

    # Enforce absolute order limit
    if total > MAX_ORDER_AMOUNT:
        raise HTTPException(
            status_code=400,
            detail="Order exceeds ₹2,000. Reduce the cart before previewing."
        )

    confirmation_id = secrets.token_urlsafe(24)

    CONFIRMATIONS[token] = {
        "id": confirmation_id,
        "expires": datetime.utcnow() + timedelta(minutes=5),
        "used": False,
        "total": total,
        "cart": [item.copy() for item in cart]
    }

    return {
        "confirmation_id": confirmation_id,
        "total": total,
        "items": cart,
        "message": "Please confirm before placing your order."
    }


# Discard a pending order preview
@app.post("/api/orders/discard-preview")
def discard_order_preview(auth=Depends(get_current_user)):
    token, _ = auth

    confirmation = CONFIRMATIONS.get(token)

    if not confirmation:
        return {
            "success": True,
            "message": "No pending order preview."
        }

    CONFIRMATIONS.pop(token, None)

    return {
        "success": True,
        "message": "Pending order preview discarded successfully."
    }


# Place order only with valid confirmation ID
@app.post("/api/orders/place")
def place_order(
    request: PlaceRequest,
    auth=Depends(get_current_user)
):
    token, user = auth
    confirmation = CONFIRMATIONS.get(token)

    if not confirmation:
        raise HTTPException(400, "Preview the order first")

    if confirmation["id"] != request.confirmation_id:
        raise HTTPException(400, "Invalid confirmation ID")

    if confirmation["used"]:
        raise HTTPException(400, "Confirmation already used")

    if datetime.utcnow() > confirmation["expires"]:
        raise HTTPException(400, "Confirmation expired")

    if confirmation["cart"] != CARTS[token]:
        raise HTTPException(400, "Cart changed. Preview again.")

    # Final budget and order-limit validation
    current_total = get_cart_total(CARTS[token])

    if current_total > user["budget"]:
        raise HTTPException(
            400,
            f"Order exceeds your personal budget of ₹{user['budget']}."
        )

    if current_total > MAX_ORDER_AMOUNT:
        raise HTTPException(
            400,
            "Order exceeds the maximum permitted amount of ₹2,000."
        )

    if current_total != confirmation["total"]:
        raise HTTPException(
            400,
            "Order total changed. Please preview again."
        )

    # Revalidate restaurant and dietary restrictions
    for item in CARTS[token]:
        dish = get_dish(item["dish_id"])
        restaurant = get_restaurant(dish["restaurant_id"])

        if not restaurant or not restaurant["is_open"]:
            raise HTTPException(400, "Restaurant is closed")

        if not validate_dish(dish, user)[0]:
            raise HTTPException(403, "Dietary or allergen violation")

    # Require explicit approval from a separate chat turn
    if ORDER_APPROVALS.get(token) != confirmation["id"]:
        raise HTTPException(
            403,
            "Explicit user approval is required before placing this order."
        )

    # Mark confirmation as used and clear approval
    confirmation["used"] = True
    ORDER_APPROVALS.pop(token, None)

    order_id = "TWG-" + uuid.uuid4().hex[:10].upper()

    order = {
        "order_id": order_id,
        "user_id": user["user_id"],
        "city": user["city"],
        "items": confirmation["cart"],
        "total": current_total,
        "status": "PLACED",
        "created_at": datetime.utcnow().isoformat()
    }

    ORDERS[order_id] = order
    CARTS[token] = []

    return {
        "message": "Order placed successfully",
        "order": order
    }
# Order tracking with automatic status simulation
@app.get("/api/orders/{order_id}")
def track_order(
    order_id: str,
    auth=Depends(get_current_user)
):
    _, user = auth
    order = ORDERS.get(order_id)

    # Verify order ownership
    if not order or order["user_id"] != user["user_id"]:
        raise HTTPException(404, "Order not found")

    # Define order lifecycle
    status_flow = [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    # Initialize simulator timestamp
    if "last_status_update" not in order:
        order["last_status_update"] = datetime.utcnow().isoformat()

    # Advance status every 30 seconds
    last_update = datetime.fromisoformat(
        order["last_status_update"]
    )

    elapsed = (
        datetime.utcnow() - last_update
    ).total_seconds()

    if elapsed >= 30 and order["status"] in status_flow:
        current_index = status_flow.index(order["status"])

        if current_index < len(status_flow) - 1:
            order["status"] = status_flow[current_index + 1]
            order["last_status_update"] = datetime.utcnow().isoformat()

    return order



# Order cancellation
@app.post("/api/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    auth=Depends(get_current_user)
):
    _, user = auth
    order = ORDERS.get(order_id)

    if not order or order["user_id"] != user["user_id"]:
        raise HTTPException(404, "Order not found")

    if order["status"] not in ["PLACED", "ACCEPTED"]:
        raise HTTPException(400, "Order cannot be cancelled")

    order["status"] = "CANCELLED"

    return {
        "message": "Order cancelled",
        "order": order
    }


# ============================================================
# GENIE WEB CHAT API
# ============================================================


@app.post("/api/chat")
async def genie_chat(
    request: ChatRequest,
    auth=Depends(get_current_user)
):
    token, user = auth

    if not request.message.strip():
        raise HTTPException(400, "Message cannot be empty")

    session_id = request.session_id or secrets.token_urlsafe(16)

    # Keep conversation history isolated per user
    session_key = (user["user_id"], session_id)
    history = WEB_SESSIONS.get(session_key, [])

    # Recognize only clear, standalone order approvals
    approval_message = re.sub(
        r"[^a-z0-9\s]",
        "",
        request.message.lower()
    ).strip()

    explicit_approvals = {
        "yes",
        "yes place order",
        "yes place the order",
        "confirm",
        "confirm order",
        "confirm the order",
        "proceed",
        "proceed with order",
        "proceed with the order",
        "place order",
        "place the order",
        "go ahead",
        "go ahead and place the order"
    }

    # Clear previous approval on every new chat turn
    ORDER_APPROVALS.pop(token, None)

    # Grant approval only for a preview created in an earlier turn
    confirmation = CONFIRMATIONS.get(token)

    if (
        approval_message in explicit_approvals
        and confirmation
        and not confirmation["used"]
        and datetime.utcnow() <= confirmation["expires"]
        and confirmation["cart"] == CARTS.get(token, [])
    ):
        ORDER_APPROVALS[token] = confirmation["id"]

    try:
        from app.genie import run_genie

        result = await run_genie(
            token=token,
            message=request.message,
            history=history
        )

        WEB_SESSIONS[session_key] = result["history"]

        cart = view_cart(auth=(token, user))

        return {
            "session_id": session_id,
            "reply": result["reply"],
            "tool_calls": result["tool_calls"],
            "cart": cart
        }

    except Exception as exc:
        ORDER_APPROVALS.pop(token, None)
        traceback.print_exception(exc)
        raise HTTPException(
            status_code=500,
            detail=f"Genie error: {str(exc)}"
        )


@app.post("/api/chat/reset")
def reset_genie_chat(auth=Depends(get_current_user)):
    _, user = auth

    keys = [
        key for key in WEB_SESSIONS
        if key[0] == user["user_id"]
    ]

    for key in keys:
        WEB_SESSIONS.pop(key, None)

    return {
        "success": True,
        "message": "Chat history cleared"
    }

# ============================================================
# MCP SERVER INTEGRATION
# ============================================================

# Import MCP after defining the Commerce API functions.
from app.mcp_server import mcp
from mcp.server.transport_security import TransportSecuritySettings


# Allow the deployed Render hostname and local development
transport_security = TransportSecuritySettings(
    allowed_hosts=[
        "twiggy-genie-jigw.onrender.com",
        "twiggy-genie-jigw.onrender.com:*",
        "127.0.0.1:*",
        "localhost:*"
    ],
    allowed_origins=[
        "https://twiggy-genie-jigw.onrender.com",
        "http://127.0.0.1:*",
        "http://localhost:*"
    ]
)

# Create the MCP HTTP application
mcp_http_app = mcp.streamable_http_app(
    streamable_http_path="/mcp",
    transport_security=transport_security
)

# Manage MCP server lifecycle
@asynccontextmanager
async def mcp_lifespan(app):
    async with mcp.session_manager.run():
        print("StreamableHTTP session manager started")
        try:
            yield
        finally:
            print("StreamableHTTP session manager shutting down")


# Attach MCP lifecycle to FastAPI
app.router.lifespan_context = mcp_lifespan


# Serve Genie web interface
app.mount(
    "/ui",
    StaticFiles(directory=BASE_DIR / "static", html=True),
    name="static"
)

# Mount MCP after all existing API routes
app.mount("/", mcp_http_app)