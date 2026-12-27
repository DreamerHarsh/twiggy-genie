# Twiggy Genie – AI-Powered Food Ordering Assistant

Twiggy Genie is an AI-powered food ordering assistant built using FastAPI, Model Context Protocol (MCP), and Google Gemini. It enables users to discover restaurants, explore menus, manage carts, place orders, and track deliveries through a conversational web interface.

## 1. Features

- Restaurant discovery based on city, cuisine, ratings, and dietary preferences.
- Menu retrieval with dietary and allergen validation.
- User-specific authentication using evaluation tokens.
- Shopping cart management with quantity and budget validation.
- Order preview and explicit confirmation before placement.
- Order tracking with simulated delivery status updates.
- Order cancellation.
- Gemini-powered conversational assistant.
- MCP integration with nine registered tools.
- Visible tool execution activity in the web interface.
- User-isolated carts, orders, and chat sessions.

## 2. Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| AI Model | Google Gemini |
| AI Integration | Google GenAI SDK |
| Tool Integration | Model Context Protocol (MCP) |
| MCP Transport | Streamable HTTP |
| Frontend | HTML, CSS, JavaScript |
| Data Storage | JSON datasets and in-memory stores |
| Validation | Pydantic |

## 3. Project Structure

```text
twiggy-genie/
│
├── app/
│   ├── main.py
│   ├── mcp_server.py
│   └── genie.py
│
├── data/
│   ├── restaurants.json
│   ├── dishes.json
│   └── intents.json
│
├── static/
│   └── index.html
│
├── tests/
│
├── .env
├── .gitignore
├── requirements.txt
├── test_mcp.py
└── README.md
```

## 4. Prerequisites

- Python 3.12 or compatible Python version.
- pip package manager.
- Google Gemini API key.
- Windows, Linux, or macOS environment.

## 5. Installation

Clone or download the project and navigate to its root directory.

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## 6. Environment Configuration

Create a `.env` file in the project root directory and configure your Gemini API key:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Replace the placeholder with your own valid API key.

**Important:** Never commit your actual API key or `.env` file to version control.

## 7. Running the Application

Start the FastAPI application from the project root:

```bash
uvicorn app.main:app --reload
```

The application will be available at:

| Resource | URL |
|---|---|
| Genie Web Interface | http://127.0.0.1:8000/ui/ |
| API Root | http://127.0.0.1:8000/ |
| Health Check | http://127.0.0.1:8000/health |
| API Documentation | http://127.0.0.1:8000/docs |
| MCP Endpoint | http://127.0.0.1:8000/mcp |

## 8. Evaluation Token and Authentication

Create a user-specific evaluation token using the following endpoint:

**POST** `/api/eval/token`

Example request:

```json
{
  "diet": "veg",
  "allergens": [],
  "city": "Bengaluru",
  "budget": 500
}
```

Example response structure:

```json
{
  "token": "generated_user_token"
}
```

The generated token must be included in subsequent authenticated API requests using the Bearer authorization scheme:

```text
Authorization: Bearer YOUR_TOKEN
```

Each token represents a separate user profile.

### Supported Dietary Preferences

- `veg`
- `jain`
- `eggetarian`
- `nonveg`

The profile also supports allergen preferences, city, and a user-defined budget.

## 9. Commerce API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/eval/token` | Create evaluation token |
| GET | `/api/profile` | Retrieve user profile |
| GET | `/api/restaurants` | Search restaurants |
| GET | `/api/restaurants/{restaurant_id}/menu` | Retrieve restaurant menu |
| POST | `/api/cart/items` | Add items to cart |
| GET | `/api/cart` | View cart |
| POST | `/api/orders/preview` | Preview order |
| POST | `/api/orders/place` | Place confirmed order |
| POST | `/api/orders/discard-preview` | Discard pending preview |
| GET | `/api/orders/{order_id}` | Track order |
| POST | `/api/orders/{order_id}/cancel` | Cancel order |
| POST | `/api/chat` | Interact with Genie |
| POST | `/api/chat/reset` | Reset chat history |

## 10. MCP Server and Tools

Twiggy Genie uses the Model Context Protocol (MCP) to connect the Gemini-powered assistant with the commerce API.

The MCP server uses Streamable HTTP transport and user-specific Bearer token authentication.

The following nine tools are registered:

1. `search_restaurants` – Search available restaurants.
2. `get_menu` – Retrieve restaurant menus.
3. `add_to_cart` – Add dishes to the shopping cart.
4. `view_cart` – Retrieve current cart details.
5. `preview_order` – Generate an order preview.
6. `place_order` – Place an order using a valid confirmation ID.
7. `track_order` – Retrieve order status.
8. `cancel_order` – Cancel eligible orders.
9. `discard_order_preview` – Discard a pending order preview.

Tool execution details, arguments, and results are displayed in the Genie web interface.

## 11. Order Safety and Validation

The application implements multiple validation mechanisms:

- Dietary preferences are checked before adding dishes.
- Allergen restrictions are validated against dish ingredients.
- Restaurants must be open and located in the user's selected city.
- Cart additions are checked against the user's personal budget.
- Order preview revalidates the cart and budget.
- The maximum permitted order amount is ₹2,000.
- A valid confirmation ID is required before placing an order.
- Confirmation IDs expire after five minutes and cannot be reused.
- The cart is revalidated before order placement.
- Orders are associated with their respective users.

## 12. Order Lifecycle

The application provides a simulated order lifecycle:

```text
PLACED
   ↓
ACCEPTED
   ↓
PREPARING
   ↓
OUT_FOR_DELIVERY
   ↓
DELIVERED
```

Order status progression is simulated through periodic status updates. Eligible orders can also be cancelled.

## 13. Running MCP Tests

Ensure the virtual environment is activated and the application is running.

Execute the MCP test script:

```bash
python test_mcp.py
```

The test script checks MCP connectivity, tool registration, and supported commerce operations.

## 14. Data and Storage

Restaurant, dish, and intent information is loaded from JSON files in the `data/` directory.

The application currently maintains the following information in in-memory stores:

- User profiles
- Shopping carts
- Orders
- Pending order confirmations
- Web chat sessions

Consequently, these records are reset when the development server restarts. The JSON datasets remain available on disk.

## 15. Current Limitations

- Order status progression is simulated rather than connected to a real delivery provider.
- User, cart, and order information is maintained in memory rather than a persistent database.
- Delivery ETA is an approximation based on available restaurant and preparation information.
- AI-powered conversations require a valid Gemini API key.
- The current chat implementation should not be considered fully streaming unless incremental response delivery is implemented and verified.

## 16. Future Improvements

- Persistent database integration.
- Genuine incremental streaming responses.
- External MCP client integration.
- Production deployment and monitoring.
- Expanded automated evaluation and performance analysis.
- Improved delivery ETA estimation.

## 17. License

Developed as a project assessment implementation.