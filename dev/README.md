# AgentPay Development Server

This directory contains the FastAPI server and MCP server for AgentPay.

## Setup

1. Install dependencies:
```bash
pip install -r ../requirements.txt
```

## Running the FastAPI Server

Start the FastAPI server:

```bash
python server.py
```

The server will run on `http://localhost:8000`

You can view the API documentation at `http://localhost:8000/docs`

## Running the MCP Server

The MCP server provides tools to interact with the FastAPI server.

### Environment Variables

- `AGENTPAY_USER_ID`: The default user ID to use for all operations (default: `user_001`)
- `AGENTPAY_API_URL`: The base URL of the FastAPI server (default: `http://localhost:8000`)

### Example Usage

```bash
# Set the user ID
export AGENTPAY_USER_ID=user_001

# Run the MCP server
python payments_mcp.py
```

## API Endpoints

### User Management
- `GET /user/{user_id}` - Get user details
- `GET /user/{user_id}/wallet` - Get wallet balance

### Stores
- `GET /stores` - Get all available stores
- `GET /user/{user_id}/stores/enabled` - Get enabled stores for a user

### Products
- `GET /store/{store_id}/products` - Get all products from a store
- `GET /store/{store_id}/products?search=query` - Fuzzy search products

### Orders & Payments
- `POST /order/create` - Create a new order
- `POST /payment/initiate` - Initiate payment for an order
- `GET /order/{order_id}` - Get order details

## Mock Data

### Users
- `user_001`: Ayaan Khan (verified, balance: 5000.00, enabled stores: Zepto)
- `user_002`: Zaira Ali (not verified, balance: 3500.50, no enabled stores)

### Stores
- `zomato`: Food delivery service (10 products)
- `zepto`: Quick commerce grocery delivery (10 products)

## MCP Tools

The `payments_mcp.py` server exposes the following tools:

1. `get_user_details` - Get user information
2. `get_wallet_balance` - Get wallet balance
3. `get_available_stores` - List all stores
4. `get_enabled_stores` - List enabled stores for user
5. `search_products` - Search products in a store (with fuzzy search)
6. `create_order` - Create an order
7. `initiate_payment` - Process payment for an order
8. `get_order_details` - Get order information

All tools use the `AGENTPAY_USER_ID` environment variable as the default user.
