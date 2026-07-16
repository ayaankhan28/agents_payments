from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict
from fuzzywuzzy import fuzz
import uvicorn
import requests
import json
import os
import uuid
import time
import re
from pathlib import Path

app = FastAPI(title="AgentPay API")

# Wallet file path
WALLET_FILE = Path(__file__).parent / "wallet.json"

# Cashfree Configuration
CASHFREE_CLIENT_ID = os.getenv("CASHFREE_CLIENT_ID", "")
CASHFREE_CLIENT_SECRET = os.getenv("CASHFREE_CLIENT_SECRET", "")
CASHFREE_BASE_URL = "https://payout-gamma.cashfree.com/payout"
CASHFREE_API_VERSION = "2024-01-01"

CASHFREE_HEADERS = {
    "x-client-id": CASHFREE_CLIENT_ID,
    "x-client-secret": CASHFREE_CLIENT_SECRET,
    "x-api-version": CASHFREE_API_VERSION,
    "Content-Type": "application/json"
}

# Mock Data
USERS = {
    "user_001": {
        "user_id": "user_001",
        "name": "Ayaan Khan",
        "email": "ayaan@example.com",
        "verified": True,
        "wallet_balance": 5000.00
    },
    "user_002": {
        "user_id": "user_002",
        "name": "Zaira Ali",
        "email": "zaira@example.com",
        "verified": False,
        "wallet_balance": 3500.50
    }
}

STORES = {
    "zomato": {
        "store_id": "zomato",
        "name": "Zomato",
        "description": "Food delivery service",
        "merchant_account": {
            "bank_account_number": "00011020001773",
            "bank_ifsc": "HDFC0000001",
            "beneficiary_name": "Zomato Merchant"
        }
    },
    "zepto": {
        "store_id": "zepto",
        "name": "Zepto",
        "description": "Quick commerce grocery delivery",
        "merchant_account": {
            "bank_account_number": "00011020001774",
            "bank_ifsc": "HDFC0000001",
            "beneficiary_name": "Zepto Merchant"
        }
    },
    "canteeno": {
        "store_id": "canteeno",
        "name": "Canteeno",
        "description": "College canteen food ordering",
        "canteen_id": "6888ed0f31e006114ad1472b",
        "api_base_url": "https://api.canteeno.in",
        "merchant_account": {
            "bank_account_number": "00011020001772",
            "bank_ifsc": "HDFC0000001",
            "beneficiary_name": "Canteeno Merchant"
        }
    }
}

# Canteeno JWT token (should be refreshed periodically)
CANTEENO_AUTH_TOKEN = os.getenv("CANTEENO_AUTH_TOKEN", "")

# User-specific enabled stores
USER_ENABLED_STORES = {
    "user_001": ["zepto", "canteeno"],
    "user_002": []
}

# Wallet helper functions
def load_wallet():
    """Load wallet data from JSON file"""
    if WALLET_FILE.exists():
        with open(WALLET_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_wallet(wallet_data):
    """Save wallet data to JSON file"""
    with open(WALLET_FILE, 'w') as f:
        json.dump(wallet_data, f, indent=2)

def get_user_wallet_balance(user_id: str) -> float:
    """Get wallet balance for a user from JSON file"""
    wallet_data = load_wallet()
    return wallet_data.get(user_id, {}).get("balance", 0.0)

def update_user_wallet_balance(user_id: str, amount: float):
    """Update wallet balance for a user"""
    wallet_data = load_wallet()
    if user_id not in wallet_data:
        wallet_data[user_id] = {"balance": 0.0, "transactions": []}
    wallet_data[user_id]["balance"] += amount
    save_wallet(wallet_data)

def add_wallet_transaction(user_id: str, transaction_type: str, amount: float, description: str, reference_id: str = None):
    """Add a transaction to user's wallet history"""
    wallet_data = load_wallet()
    if user_id not in wallet_data:
        wallet_data[user_id] = {"balance": 0.0, "transactions": []}
    
    transaction = {
        "timestamp": time.time(),
        "type": transaction_type,
        "amount": amount,
        "description": description,
        "reference_id": reference_id
    }
    wallet_data[user_id]["transactions"].append(transaction)
    save_wallet(wallet_data)

# Initialize wallet file with default users if it doesn't exist
if not WALLET_FILE.exists():
    initial_wallet = {
        "user_001": {
            "balance": 5000.00,
            "transactions": [
                {
                    "timestamp": time.time(),
                    "type": "credit",
                    "amount": 5000.00,
                    "description": "Initial wallet balance",
                    "reference_id": "INIT_001"
                }
            ]
        },
        "user_002": {
            "balance": 3500.50,
            "transactions": [
                {
                    "timestamp": time.time(),
                    "type": "credit",
                    "amount": 3500.50,
                    "description": "Initial wallet balance",
                    "reference_id": "INIT_002"
                }
            ]
        }
    }
    save_wallet(initial_wallet)

# Products for each store
PRODUCTS = {
    "zomato": [
        {"product_id": "zom_001", "name": "Margherita Pizza", "description": "Classic cheese pizza with tomato sauce", "amount": 299.00},
        {"product_id": "zom_002", "name": "Chicken Biryani", "description": "Aromatic rice with tender chicken", "amount": 349.00},
        {"product_id": "zom_003", "name": "Paneer Tikka", "description": "Grilled cottage cheese with spices", "amount": 249.00},
        {"product_id": "zom_004", "name": "Butter Chicken", "description": "Creamy tomato-based chicken curry", "amount": 399.00},
        {"product_id": "zom_005", "name": "Masala Dosa", "description": "Crispy rice crepe with potato filling", "amount": 149.00},
        {"product_id": "zom_006", "name": "Veg Hakka Noodles", "description": "Stir-fried noodles with vegetables", "amount": 199.00},
        {"product_id": "zom_007", "name": "Chicken Fried Rice", "description": "Fried rice with chicken and vegetables", "amount": 229.00},
        {"product_id": "zom_008", "name": "Gulab Jamun", "description": "Sweet milk dumplings in sugar syrup", "amount": 99.00},
        {"product_id": "zom_009", "name": "Tandoori Chicken", "description": "Grilled chicken marinated in yogurt and spices", "amount": 449.00},
        {"product_id": "zom_010", "name": "Caesar Salad", "description": "Fresh romaine lettuce with caesar dressing", "amount": 179.00}
    ],
    "zepto": [
        {"product_id": "zep_001", "name": "Fresh Milk", "description": "Full cream fresh milk 1L", "amount": 65.00},
        {"product_id": "zep_002", "name": "Brown Bread", "description": "Whole wheat bread loaf", "amount": 45.00},
        {"product_id": "zep_003", "name": "Organic Eggs", "description": "Farm fresh organic eggs (6 pack)", "amount": 85.00},
        {"product_id": "zep_004", "name": "Basmati Rice", "description": "Premium basmati rice 5kg", "amount": 450.00},
        {"product_id": "zep_005", "name": "Olive Oil", "description": "Extra virgin olive oil 500ml", "amount": 599.00},
        {"product_id": "zep_006", "name": "Tomatoes", "description": "Fresh red tomatoes 1kg", "amount": 40.00},
        {"product_id": "zep_007", "name": "Onions", "description": "Fresh onions 1kg", "amount": 35.00},
        {"product_id": "zep_008", "name": "Potato Chips", "description": "Crispy salted potato chips", "amount": 20.00},
        {"product_id": "zep_009", "name": "Mineral Water", "description": "Packaged drinking water 1L", "amount": 20.00},
        {"product_id": "zep_010", "name": "Dark Chocolate", "description": "Premium dark chocolate bar 100g", "amount": 150.00}
    ]
}

# Orders storage
ORDERS = {}
order_counter = 1

# Response Models
class UserDetails(BaseModel):
    user_id: str
    name: str
    email: str
    verified: bool

class WalletBalance(BaseModel):
    user_id: str
    balance: float

class Store(BaseModel):
    store_id: str
    name: str
    description: str

class Product(BaseModel):
    product_id: str
    name: str
    description: str
    amount: float

class CreateOrderRequest(BaseModel):
    user_id: str
    store_id: str
    product_id: str
    quantity: int = 1

class Order(BaseModel):
    order_id: str
    user_id: str
    store_id: str
    product_id: str
    quantity: int
    total_amount: float
    status: str

class PaymentRequest(BaseModel):
    user_id: str
    order_id: str

class PaymentResponse(BaseModel):
    payment_id: str
    order_id: str
    user_id: str
    amount: float
    status: str
    transfer_id: Optional[str] = None
    cashfree_response: Optional[dict] = None

class MerchantPaymentRequest(BaseModel):
    user_id: str
    amount: float
    merchant_name: str
    bank_account_number: str
    bank_ifsc: str
    description: Optional[str] = "Payment to merchant"

class MerchantPaymentResponse(BaseModel):
    payment_id: str
    user_id: str
    amount: float
    merchant_name: str
    status: str
    transfer_id: Optional[str] = None
    beneficiary_id: Optional[str] = None

# API Endpoints

@app.get("/")
def root():
    return {"message": "AgentPay API Server", "version": "1.0"}

@app.get("/user/{user_id}", response_model=UserDetails)
def get_user_details(user_id: str):
    """Get user details by user ID"""
    if user_id not in USERS:
        raise HTTPException(status_code=404, detail="User not found")
    
    user = USERS[user_id]
    return UserDetails(
        user_id=user["user_id"],
        name=user["name"],
        email=user["email"],
        verified=user["verified"]
    )

@app.get("/user/{user_id}/wallet", response_model=WalletBalance)
def get_wallet_balance(user_id: str):
    """Get wallet balance for a user"""
    if user_id not in USERS:
        raise HTTPException(status_code=404, detail="User not found")
    
    balance = get_user_wallet_balance(user_id)
    
    return WalletBalance(
        user_id=user_id,
        balance=balance
    )

@app.get("/stores", response_model=List[Store])
def get_available_stores():
    """Get all available stores"""
    return [Store(**store) for store in STORES.values()]

@app.get("/user/{user_id}/stores/enabled", response_model=List[Store])
def get_enabled_stores(user_id: str):
    """Get enabled stores for a specific user"""
    if user_id not in USERS:
        raise HTTPException(status_code=404, detail="User not found")
    
    enabled_store_ids = USER_ENABLED_STORES.get(user_id, [])
    enabled_stores = [Store(**STORES[store_id]) for store_id in enabled_store_ids if store_id in STORES]
    return enabled_stores

@app.get("/store/{store_id}/products", response_model=List[Product])
def get_store_products(store_id: str, search: Optional[str] = None):
    """
    Get all products from a store with optional fuzzy search.
    Use ?search=query parameter to search products by name or description.
    """
    if store_id not in STORES:
        raise HTTPException(status_code=404, detail="Store not found")
    
    # Handle Canteeno store - fetch from API
    if store_id == "canteeno":
        try:
            products = fetch_canteeno_products()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to fetch Canteeno products: {str(e)}")
    else:
        products = PRODUCTS.get(store_id, [])
    
    if search:
        # Fuzzy search on product name and description
        scored_products = []
        for product in products:
            name_score = fuzz.partial_ratio(search.lower(), product["name"].lower())
            desc_score = fuzz.partial_ratio(search.lower(), product["description"].lower())
            max_score = max(name_score, desc_score)
            
            if max_score > 50:
                scored_products.append((max_score, product))
        
        scored_products.sort(key=lambda x: x[0], reverse=True)
        products = [p[1] for p in scored_products]
    
    return [Product(**product) for product in products]

def fetch_canteeno_products():
    """Fetch products from Canteeno API"""
    canteen_id = STORES["canteeno"]["canteen_id"]
    api_base = STORES["canteeno"]["api_base_url"]
    
    headers = {
        "accept": "application/json, text/plain, */*",
        "authorization": f"Bearer {CANTEENO_AUTH_TOKEN}"
    }
    
    # Fetch categories
    categories_url = f"{api_base}/canteens/{canteen_id}/categories"
    categories_response = requests.get(categories_url, headers=headers)
    categories_response.raise_for_status()
    categories = categories_response.json()
    
    # Fetch items for each category
    all_products = []
    for category in categories:
        category_id = category["_id"]
        items_url = f"{api_base}/categories/{category_id}/items"
        items_response = requests.get(items_url, headers=headers)
        items_response.raise_for_status()
        items = items_response.json()
        
        for item in items:
            if item.get("is_available", False):
                product = {
                    "product_id": item["_id"],
                    "name": item["name"],
                    "description": item.get("description", ""),
                    "amount": float(item["price"]),
                    "category": category["name"],
                    "is_veg": item.get("is_veg", True)
                }
                all_products.append(product)
    
    return all_products

@app.post("/order/create", response_model=Order)
def create_order(order_request: CreateOrderRequest):
    """Create a new order for a product from a store"""
    global order_counter
    
    # Validate user
    if order_request.user_id not in USERS:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Validate store
    if order_request.store_id not in STORES:
        raise HTTPException(status_code=404, detail="Store not found")
    
    # Handle Canteeno orders differently
    if order_request.store_id == "canteeno":
        try:
            canteen_id = STORES["canteeno"]["canteen_id"]
            api_base = STORES["canteeno"]["api_base_url"]
            
            headers = {
                "Content-Type": "application/json",
                "authorization": f"Bearer {CANTEENO_AUTH_TOKEN}"
            }
            
            payload = {
                "canteen_id": canteen_id,
                "items": [
                    {
                        "menu_item": order_request.product_id,
                        "quantity": order_request.quantity
                    }
                ],
                "payment_method": "offline",
                "has_room_delivery": False,
                "room_number": "",
                "delivery_fee": 0
            }
            
            # Create order on Canteeno
            # NOTE: Canteeno API returns 500 with empty JSON as success response
            response = requests.post(f"{api_base}/create-payment-order", headers=headers, json=payload)
            
            # Canteeno API quirk: 500 status with empty/minimal JSON means success
            if response.status_code == 500:
                try:
                    canteeno_order = response.json()
                    # If we get empty dict or minimal response, treat as success
                    if canteeno_order == {} or canteeno_order == None:
                        pass  # Success case
                except:
                    pass  # Empty response is also success
            elif response.status_code in [200, 201]:
                canteeno_order = response.json()
            else:
                # Only raise for other error codes
                response.raise_for_status()
            
            # Get product details for amount
            products = fetch_canteeno_products()
            product = next((p for p in products if p["product_id"] == order_request.product_id), None)
            
            if not product:
                raise HTTPException(status_code=404, detail="Product not found in Canteeno")
            
            total_amount = product["amount"] * order_request.quantity
            
            # Create local order record
            order_id = f"ORD_{order_counter:06d}"
            order_counter += 1
            
            order = {
                "order_id": order_id,
                "user_id": order_request.user_id,
                "store_id": order_request.store_id,
                "product_id": order_request.product_id,
                "quantity": order_request.quantity,
                "total_amount": total_amount,
                "status": "created",
                "external_order_id": uuid.uuid4().hex[:8]
            }
            
            ORDERS[order_id] = order
            return Order(**order)
            
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to create Canteeno order: {str(e)}")
    
    # Validate product for other stores
    store_products = PRODUCTS.get(order_request.store_id, [])
    product = next((p for p in store_products if p["product_id"] == order_request.product_id), None)
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found in this store")
    
    # Create order
    order_id = f"ORD_{order_counter:06d}"
    order_counter += 1
    
    total_amount = product["amount"] * order_request.quantity
    
    order = {
        "order_id": order_id,
        "user_id": order_request.user_id,
        "store_id": order_request.store_id,
        "product_id": order_request.product_id,
        "quantity": order_request.quantity,
        "total_amount": total_amount,
        "status": "created"
    }
    
    ORDERS[order_id] = order
    
    return Order(**order)

def create_cashfree_beneficiary(bene_id: str, name: str, bank_account: str, bank_ifsc: str, email: str = "merchant@example.com", phone: str = "9876543210", retry_count: int = 0):
    """Create a beneficiary in Cashfree"""
    url = f"{CASHFREE_BASE_URL}/beneficiary"
    
    payload = {
        "beneficiary_id": bene_id,
        "beneficiary_name": name,
        "beneficiary_instrument_details": {
            "bank_account_number": bank_account,
            "bank_ifsc": bank_ifsc
        },
        "beneficiary_contact_details": {
            "beneficiary_email": email,
            "beneficiary_phone": phone,
            "beneficiary_address": "Test Address",
            "beneficiary_city": "Bangalore",
            "beneficiary_state": "Karnataka",
            "beneficiary_postal_code": "560001"
        }
    }
    
    res = requests.post(url, headers=CASHFREE_HEADERS, json=payload)
    result = res.json()
    
    if res.status_code == 201:
        return True, result
    elif res.status_code == 409 and result.get('code') == 'conflict_with_existing_beneficiary':
        # Beneficiary with same account exists, try with a different unique ID
        if retry_count < 5:
            new_bene_id = f"{bene_id}{retry_count + 1}"
            return create_cashfree_beneficiary(new_bene_id, name, bank_account, bank_ifsc, email, phone, retry_count + 1)
        return False, result
    else:
        return False, result

def get_cashfree_beneficiary(bene_id: str = None, bank_account: str = None, bank_ifsc: str = None):
    """Get beneficiary details from Cashfree"""
    url = f"{CASHFREE_BASE_URL}/beneficiary"
    
    params = {}
    if bene_id:
        params["beneficiary_id"] = bene_id
    elif bank_account and bank_ifsc:
        params["bank_account_number"] = bank_account
        params["bank_ifsc"] = bank_ifsc
    
    res = requests.get(url, headers=CASHFREE_HEADERS, params=params)
    result = res.json()
    
    if res.status_code == 200:
        return True, result
    else:
        return False, result

def create_cashfree_transfer(bene_id: str, amount: float):
    """Create a transfer in Cashfree"""
    url = f"{CASHFREE_BASE_URL}/transfers"
    
    transfer_id = f"txn_{int(time.time())}_{uuid.uuid4().hex[:8]}"
    
    payload = {
        "transfer_id": transfer_id,
        "transfer_amount": amount,
        "transfer_mode": "banktransfer",
        "beneficiary_details": {
            "beneficiary_id": bene_id
        }
    }
    
    res = requests.post(url, headers=CASHFREE_HEADERS, json=payload)
    result = res.json()
    
    if res.status_code in [200, 201]:
        return True, transfer_id, result
    else:
        return False, None, result

@app.post("/payment/initiate", response_model=PaymentResponse)
def initiate_payment(payment_request: PaymentRequest):
    """Initiate payment for an order using Cashfree"""
    # Validate user
    if payment_request.user_id not in USERS:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Validate order
    if payment_request.order_id not in ORDERS:
        raise HTTPException(status_code=404, detail="Order not found")
    
    order = ORDERS[payment_request.order_id]
    
    # Verify order belongs to user
    if order["user_id"] != payment_request.user_id:
        raise HTTPException(status_code=403, detail="Order does not belong to this user")
    
    # Check if order is already paid
    if order["status"] == "paid":
        raise HTTPException(status_code=400, detail="Order already paid")
    
    # Check wallet balance
    user_balance = get_user_wallet_balance(payment_request.user_id)
    if user_balance < order["total_amount"]:
        raise HTTPException(status_code=400, detail="Insufficient wallet balance")
    
    # Get merchant account details
    store_id = order["store_id"]
    merchant_account = STORES.get(store_id, {}).get("merchant_account")
    
    if not merchant_account:
        raise HTTPException(status_code=400, detail=f"No merchant account configured for store {store_id}")
    
    # Create beneficiary ID (only alphanumeric characters)
    clean_store_id = re.sub(r'[^a-zA-Z0-9]', '', store_id)
    bene_id = f"bene{clean_store_id}{uuid.uuid4().hex[:8]}"
    
    # Create beneficiary in Cashfree
    success, bene_result = create_cashfree_beneficiary(
        bene_id=bene_id,
        name=merchant_account.get("beneficiary_name", store_id),
        bank_account=merchant_account["bank_account_number"],
        bank_ifsc=merchant_account["bank_ifsc"]
    )
    
    if not success:
        raise HTTPException(status_code=500, detail=f"Failed to create beneficiary: {bene_result}")
    
    # Get the actual beneficiary ID (might be existing one)
    actual_bene_id = bene_result.get("beneficiary_id", bene_id)
    
    # Create transfer
    transfer_success, transfer_id, transfer_result = create_cashfree_transfer(
        bene_id=actual_bene_id,
        amount=order["total_amount"]
    )
    
    if not transfer_success:
        raise HTTPException(status_code=500, detail=f"Failed to create transfer: {transfer_result}")
    
    # Deduct from wallet
    update_user_wallet_balance(payment_request.user_id, -order["total_amount"])
    add_wallet_transaction(
        user_id=payment_request.user_id,
        transaction_type="debit",
        amount=order["total_amount"],
        description=f"Payment for order {payment_request.order_id}",
        reference_id=transfer_id
    )
    
    # Update order status
    order["status"] = "paid"
    order["transfer_id"] = transfer_id
    
    payment_id = f"PAY_{payment_request.order_id}"
    
    return PaymentResponse(
        payment_id=payment_id,
        order_id=payment_request.order_id,
        user_id=payment_request.user_id,
        amount=order["total_amount"],
        status="success",
        transfer_id=transfer_id,
        cashfree_response=transfer_result
    )

@app.get("/order/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get order details by order ID"""
    if order_id not in ORDERS:
        raise HTTPException(status_code=404, detail="Order not found")
    
    return Order(**ORDERS[order_id])

@app.post("/payment/merchant", response_model=MerchantPaymentResponse)
def pay_merchant(payment_request: MerchantPaymentRequest):
    """
    Make a direct payment to any merchant using their bank account details.
    This is a generic payment endpoint that works with any merchant.
    """
    # Validate user
    if payment_request.user_id not in USERS:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Check wallet balance
    user_balance = get_user_wallet_balance(payment_request.user_id)
    if user_balance < payment_request.amount:
        raise HTTPException(status_code=400, detail="Insufficient wallet balance")
    
    # Create beneficiary ID (only alphanumeric characters)
    # Use timestamp to ensure uniqueness
    clean_name = re.sub(r'[^a-zA-Z0-9]', '', payment_request.merchant_name)[:20]
    bene_id = f"bene{clean_name}{int(time.time())}"
    
    # Create beneficiary in Cashfree
    success, bene_result = create_cashfree_beneficiary(
        bene_id=bene_id,
        name=payment_request.merchant_name,
        bank_account=payment_request.bank_account_number,
        bank_ifsc=payment_request.bank_ifsc
    )
    
    if not success:
        raise HTTPException(status_code=500, detail=f"Failed to create beneficiary: {bene_result}")
    
    # Get the actual beneficiary ID
    actual_bene_id = bene_result.get("beneficiary_id", bene_id)
    
    # Create transfer
    transfer_success, transfer_id, transfer_result = create_cashfree_transfer(
        bene_id=actual_bene_id,
        amount=payment_request.amount
    )
    
    if not transfer_success:
        raise HTTPException(status_code=500, detail=f"Failed to create transfer: {transfer_result}")
    
    # Deduct from wallet
    update_user_wallet_balance(payment_request.user_id, -payment_request.amount)
    add_wallet_transaction(
        user_id=payment_request.user_id,
        transaction_type="debit",
        amount=payment_request.amount,
        description=f"{payment_request.description} - {payment_request.merchant_name}",
        reference_id=transfer_id
    )
    
    payment_id = f"PAY_MERCHANT_{int(time.time())}_{uuid.uuid4().hex[:8]}"
    
    return MerchantPaymentResponse(
        payment_id=payment_id,
        user_id=payment_request.user_id,
        amount=payment_request.amount,
        merchant_name=payment_request.merchant_name,
        status="success",
        transfer_id=transfer_id,
        beneficiary_id=actual_bene_id
    )

@app.get("/user/{user_id}/wallet/transactions")
def get_wallet_transactions(user_id: str, limit: int = 10):
    """Get wallet transaction history for a user"""
    if user_id not in USERS:
        raise HTTPException(status_code=404, detail="User not found")
    
    wallet_data = load_wallet()
    user_wallet = wallet_data.get(user_id, {})
    transactions = user_wallet.get("transactions", [])
    
    # Return most recent transactions
    transactions.sort(key=lambda x: x["timestamp"], reverse=True)
    
    return {
        "user_id": user_id,
        "balance": user_wallet.get("balance", 0.0),
        "transactions": transactions[:limit]
    }

@app.post("/user/{user_id}/wallet/credit")
def credit_wallet(user_id: str, amount: float, description: str = "Wallet credit"):
    """Add money to user's wallet"""
    if user_id not in USERS:
        raise HTTPException(status_code=404, detail="User not found")
    
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")
    
    update_user_wallet_balance(user_id, amount)
    add_wallet_transaction(
        user_id=user_id,
        transaction_type="credit",
        amount=amount,
        description=description,
        reference_id=f"CREDIT_{int(time.time())}"
    )
    
    return {
        "user_id": user_id,
        "amount": amount,
        "new_balance": get_user_wallet_balance(user_id),
        "status": "success"
    }


