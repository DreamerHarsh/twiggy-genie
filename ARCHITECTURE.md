# Twiggy Genie – System Architecture

## 1. Overview

Twiggy Genie is an AI-powered food ordering assistant that combines a FastAPI-based commerce backend, Model Context Protocol (MCP), and Google Gemini.

The system allows users to interact with a conversational assistant to discover restaurants, retrieve menus, manage shopping carts, place orders, and track deliveries.

The architecture is organized into four main layers:

1. Frontend Layer
2. AI Assistant Layer
3. MCP Integration Layer
4. Commerce API and Data Layer

## 2. High-Level Architecture

```text
                 USER
                   |
                   v
          GENIE WEB INTERFACE
             HTML / CSS / JS
                   |
                   v
            FASTAPI BACKEND
                   |
                   v
             GENIE AI MODULE
              (genie.py)
                   |
                   v
             GOOGLE GEMINI
                   |
           Function Calling
                   |
                   v
              MCP CLIENT
                   |
          Streamable HTTP
                   |
                   v
             MCP SERVER
            (mcp_server.py)
                   |
          Registered MCP Tools
                   |
                   v
             COMMERCE API
              (main.py)
                   |
          ---------------------
          |         |         |
          v         v         v
      RESTAURANTS  CARTS    ORDERS
          |         |         |
          ---------------------
                   |
                   v
             JSON DATASETS
```

## 3. Frontend Layer

**File:** `static/index.html`

The frontend provides the user-facing conversational interface.

Responsibilities:

- Collect user preferences, including city, diet, allergens, and budget.
- Create user sessions using the evaluation token endpoint.
- Send user messages to the backend.
- Display Gemini responses.
- Display MCP tool execution activity.
- Show current cart information.
- Allow users to preview orders.

Technologies:

- HTML
- CSS
- JavaScript

## 4. Backend Layer

**File:** `app/main.py`

FastAPI provides the central commerce API and handles application-level operations.

Responsibilities:

- Generate evaluation tokens.
- Authenticate users through Bearer tokens.
- Search restaurants.
- Retrieve menus.
- Manage shopping carts.
- Validate dietary and allergen restrictions.
- Enforce user budgets and maximum order limits.
- Generate order previews and confirmation IDs.
- Place, track, and cancel orders.
- Maintain user-specific chat sessions.

### In-Memory Data Stores

The application currently maintains:

- `USERS` – User profiles and preferences.
- `CARTS` – User shopping carts.
- `ORDERS` – Placed orders.
- `CONFIRMATIONS` – Pending order confirmations.
- `WEB_SESSIONS` – Conversational history.

Restaurant, dish, and intent information is loaded from JSON datasets.

## 5. AI Assistant Layer

**File:** `app/genie.py`

The Genie module connects the conversational interface to Google Gemini.

Responsibilities:

1. Receive user messages and conversation history.
2. Connect to the MCP server using Streamable HTTP.
3. Discover available MCP tools.
4. Convert MCP tool definitions into Gemini function declarations.
5. Send user requests and tool definitions to Gemini.
6. Execute requested tool calls through MCP.
7. Return tool results to Gemini.
8. Generate the final conversational response.

The implementation uses a function-calling loop to support multi-step interactions.

## 6. MCP Integration Layer

**File:** `app/mcp_server.py`

The MCP server exposes commerce operations as tools that can be discovered and invoked by the AI assistant.

It uses Streamable HTTP transport and authenticates requests using user-specific Bearer tokens.

### Registered MCP Tools

| Tool | Responsibility |
|---|---|
| search_restaurants | Discover restaurants |
| get_menu | Retrieve restaurant menus |
| add_to_cart | Add dishes to cart |
| view_cart | Retrieve cart information |
| preview_order | Generate order preview |
| place_order | Place confirmed orders |
| track_order | Retrieve order status |
| cancel_order | Cancel eligible orders |
| discard_order_preview | Discard pending confirmation |

The MCP layer allows Gemini to interact with commerce functionality through structured tool calls instead of directly modifying application data.

## 7. Authentication and User Isolation

Each user creates a profile through:

`POST /api/eval/token`

The generated token is used for subsequent authenticated requests.

The authentication process:

1. User submits dietary preferences, allergens, city, and budget.
2. Backend generates a unique token and user ID.
3. Token is stored with the user's profile.
4. Subsequent API and MCP requests provide the token in the Authorization header.
5. Backend validates the token and retrieves the corresponding user profile.
6. Cart and order operations are performed within the authenticated user's context.

Order ownership is checked during tracking and cancellation.

## 8. Order Processing Workflow

The order process follows these steps:

1. User searches for restaurants.
2. Genie retrieves available restaurants through MCP.
3. User selects a restaurant.
4. Genie retrieves its menu.
5. User selects dishes.
6. Backend validates dietary restrictions, allergens, restaurant availability, and budget.
7. Eligible dishes are added to the cart.
8. User requests an order preview.
9. Backend validates the cart and generates a confirmation ID.
10. Genie asks the user for explicit confirmation.
11. After confirmation, the place_order tool submits the confirmation ID.
12. Backend revalidates the order and creates the order record.
13. The cart is cleared after successful placement.

## 9. Order Validation and Safety

The system applies multiple validation checks:

- Dietary preference validation.
- Allergen restriction validation.
- Restaurant availability validation.
- City matching.
- Personal budget enforcement.
- Maximum order amount of ₹2,000.
- Order preview validation.
- Confirmation ID validation.
- Confirmation expiration after five minutes.
- Single-use confirmation enforcement.
- Cart consistency validation before placement.
- User-specific order ownership checks.

## 10. Order Lifecycle Simulation

Order tracking uses a simulated status progression:

```text
PLACED
   |
   v
ACCEPTED
   |
   v
PREPARING
   |
   v
OUT_FOR_DELIVERY
   |
   v
DELIVERED
```

The status advances through periodic updates when the tracking endpoint is called.

Orders can be cancelled while their status is `PLACED` or `ACCEPTED`.

## 11. Data Layer

The project uses JSON datasets for restaurant, dish, and intent information.

| Dataset | Purpose |
|---|---|
| restaurants.json | Restaurant details |
| dishes.json | Menu and dish information |
| intents.json | Intent-related dataset |

Dynamic user information, carts, orders, confirmations, and sessions are stored in application memory.

This is a development implementation and does not provide persistent database storage.

## 12. API and MCP Communication

The frontend communicates with the FastAPI backend through HTTP requests.

The Genie module communicates with Google Gemini through the Google GenAI SDK.

The MCP client communicates with the MCP server through Streamable HTTP.

The MCP server invokes the corresponding commerce API operations.

The results are returned to Gemini, which generates a natural-language response for the user.

## 13. Current Limitations

- User and order data are stored in memory.
- Order status progression is simulated.
- Delivery ETA is approximate.
- The current chat flow is request-response based unless incremental streaming is separately implemented.
- No external delivery service is integrated.

## 14. Future Enhancements

- Persistent database integration.
- Incremental streaming responses.
- External MCP client support.
- Production deployment.
- Real-time delivery tracking.
- Improved ETA calculation.
- Expanded evaluation and monitoring.

## 15. Conclusion

Twiggy Genie demonstrates the integration of conversational AI, structured tool calling, and commerce APIs through the Model Context Protocol.

The architecture separates conversational reasoning from business operations, allowing Gemini to interact with application functionality through authenticated and structured MCP tools.