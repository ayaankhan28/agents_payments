# AgentPay - Canteeno Integration & Enhanced Payment System

## Overview

This update adds:
1. **Canteeno Store Integration** - Live product fetching from Canteeno API
2. **Cashfree Payment Gateway** - Real payment processing via Cashfree Payout V2 API
3. **Wallet System** - JSON-based wallet with transaction history
4. **Generic Merchant Payments** - Pay any merchant with bank account details

## New Features

### 1. Canteeno Store Integration

The system now integrates with Canteeno's API to fetch real-time product data.

**API Endpoints Used:**
- `GET /canteens/{canteen_id}/categories` - Fetch all categories
- `GET /categories/{category_id}/items` - Fetch items in a category
- `POST /create-payment-order` - Create order on Canteeno

**Configuration:**
```python
CANTEENO_AUTH_TOKEN = os.getenv("CANTEENO_AUTH_TOKEN", "your_jwt_token")
```

**Merchant Account:**
- Bank Account: `00011020001772`
- IFSC Code: `HDFC0000001`
- Beneficiary: Canteeno Merchant

### 2. Cashfree Payment Integration

Replaced mock payments with real Cashfree Payout V2 API integration.

**Features:**
- Automatic beneficiary creation/lookup
- Bank transfer processing
- Transfer status tracking
- Sandbox testing support

**Configuration:**
```python
CASHFREE_CLIENT_ID = os.getenv("CASHFREE_CLIENT_ID")
CASHFREE_CLIENT_SECRET = os.getenv("CASHFREE_CLIENT_SECRET")
```

### 3. Wallet System

JSON-based wallet system with persistent storage.

**File Location:** `dev/wallet.json`

**Structure:**
```json
{
  "user_001": {
    "balance": 5000.00,
    "transactions": [
      {
        "timestamp": 1774346141.966797,
        "type": "credit",
        "amount": 5000.00,
        "description": "Initial wallet balance",
        "reference_id": "INIT_001"
      }
    ]
  }
}
```

**Features:**
- Persistent balance tracking
- Complete transaction history
- Automatic debit/credit recording
- Reference ID linking to Cashfree transfers

### 4. Generic Merchant Payments

New endpoint to pay any merchant directly using bank account details.

**Endpoint:** `POST /payment/merchant`

**Use Case:** Agents can now make payments to any merchant by providing:
- Merchant name
- Bank account number
- IFSC code
- Amount
- Description

## API Endpoints

### Canteeno Endpoints

#### Get Canteeno Products
```bash
GET /store/canteeno/products
```

Returns all available items from Canteeno with live data.

### Payment Endpoints

#### Initiate Payment (with Cashfree)
```bash
POST /payment/initiate
{
  "user_id": "user_001",
  "order_id": "ORD_000001"
}
```

**Response:**
```json
{
  "payment_id": "PAY_ORD_000001",
  "order_id": "ORD_000001",
  "user_id": "user_001",
  "amount": 130.0,
  "status": "success",
  "transfer_id": "txn_1774346419_89a3da77",
  "cashfree_response": {
    "cf_transfer_id": "665941503",
    "status": "RECEIVED"
  }
}
```

#### Pay Merchant (Generic)
```bash
POST /payment/merchant
{
  "user_id": "user_001",
  "amount": 50.00,
  "merchant_name": "Test Merchant",
  "bank_account_number": "00011020001775",
  "bank_ifsc": "HDFC0000001",
  "description": "Payment for services"
}
```

### Wallet Endpoints

#### Get Wallet Balance
```bash
GET /user/{user_id}/wallet
```

#### Get Wallet Transactions
```bash
GET /user/{user_id}/wallet/transactions?limit=10
```

#### Credit Wallet
```bash
POST /user/{user_id}/wallet/credit?amount=1000&description=Top%20up
```

## MCP Server Tools

### New MCP Tools

#### `pay_merchant`
Make direct payments to any merchant using bank account details.

```python
pay_merchant(
    merchant_name="Canteeno Merchant",
    bank_account_number="00011020001772",
    bank_ifsc="HDFC0000001",
    amount=100.0,
    description="Payment for food order"
)
```

#### `get_wallet_transactions`
Retrieve wallet transaction history.

```python
get_wallet_transactions(user_id="user_001", limit=10)
```

#### `credit_wallet`
Add money to user's wallet.

```python
credit_wallet(amount=500.0, description="Wallet top-up")
```

## Store Configuration

All stores now have merchant account details for Cashfree payouts:

```python
STORES = {
    "zomato": {
        "merchant_account": {
            "bank_account_number": "00011020001773",
            "bank_ifsc": "HDFC0000001",
            "beneficiary_name": "Zomato Merchant"
        }
    },
    "zepto": {
        "merchant_account": {
            "bank_account_number": "00011020001774",
            "bank_ifsc": "HDFC0000001",
            "beneficiary_name": "Zepto Merchant"
        }
    },
    "canteeno": {
        "merchant_account": {
            "bank_account_number": "00011020001772",
            "bank_ifsc": "HDFC0000001",
            "beneficiary_name": "Canteeno Merchant"
        }
    }
}
```

## Testing

Run the test suite:

```bash
cd dev
python test_canteeno_flow.py
```

**Test Coverage:**
- Wallet balance and transactions
- Canteeno product fetching
- Generic merchant payments
- Zepto orders with Cashfree
- End-to-end payment flow

## Environment Variables

```bash
# Cashfree Configuration (Sandbox)
export CASHFREE_CLIENT_ID=""
export CASHFREE_CLIENT_SECRET=""

# Canteeno Configuration
export CANTEENO_AUTH_TOKEN="your_jwt_token_here"

# API Configuration
export AGENTPAY_API_URL="http://localhost:8000"
export AGENTPAY_USER_ID="user_001"
```

## Payment Flow

### Standard Order Payment Flow

1. User creates order: `POST /order/create`
2. System validates user, store, and product
3. Order created with status "created"
4. User initiates payment: `POST /payment/initiate`
5. System checks wallet balance
6. Creates Cashfree beneficiary (if not exists)
7. Initiates Cashfree transfer
8. Deducts from wallet
9. Records transaction
10. Updates order status to "paid"

### Generic Merchant Payment Flow

1. Agent calls `pay_merchant` with bank details
2. System validates user and balance
3. Creates Cashfree beneficiary
4. Initiates transfer
5. Deducts from wallet
6. Records transaction
7. Returns payment confirmation

## Cashfree Integration Details

**API Version:** V2 (2024-01-01)
**Base URL (Sandbox):** `https://payout-gamma.cashfree.com/payout`

**Key Features:**
- Automatic beneficiary management
- Duplicate beneficiary handling
- Transfer status tracking
- Bank account validation

**Transfer Modes:**
- `banktransfer` - Direct bank transfer (IMPS/NEFT/RTGS)

## Error Handling

The system handles:
- Insufficient wallet balance
- Invalid user/order/store
- Duplicate beneficiaries (reuses existing)
- Cashfree API failures
- Network errors
- Expired Canteeno tokens

## Notes

1. **Canteeno Token:** The JWT token expires periodically and needs to be refreshed
2. **Cashfree Sandbox:** Currently using test credentials for sandbox testing
3. **Wallet Persistence:** All wallet data is stored in `wallet.json`
4. **Transaction History:** Complete audit trail of all wallet operations

## Future Enhancements

- Automatic Canteeno token refresh
- Webhook integration for Cashfree status updates
- Wallet recharge via payment gateway
- Multi-currency support
- Transaction export functionality
