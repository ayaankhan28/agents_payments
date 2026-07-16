"""
Test script for the complete AgentPay flow with Canteeno integration
"""
import requests
import json
import time

BASE_URL = "http://localhost:8000"
USER_ID = "user_001"

def print_response(title, response):
    print(f"\n{'='*60}")
    print(f"{title}")
    print(f"{'='*60}")
    print(f"Status Code: {response.status_code}")
    try:
        print(json.dumps(response.json(), indent=2))
    except:
        print(response.text)

def test_wallet_system():
    """Test wallet balance and transactions"""
    print("\n🔹 Testing Wallet System...")
    
    # Get wallet balance
    response = requests.get(f"{BASE_URL}/user/{USER_ID}/wallet")
    print_response("Wallet Balance", response)
    
    # Get wallet transactions
    response = requests.get(f"{BASE_URL}/user/{USER_ID}/wallet/transactions")
    print_response("Wallet Transactions", response)

def test_canteeno_integration():
    """Test Canteeno store integration"""
    print("\n🔹 Testing Canteeno Integration...")
    
    # Get all stores
    response = requests.get(f"{BASE_URL}/stores")
    print_response("All Stores", response)
    
    # Get enabled stores for user
    response = requests.get(f"{BASE_URL}/user/{USER_ID}/stores/enabled")
    print_response("Enabled Stores for User", response)
    
    # Get Canteeno products (this will fetch from Canteeno API)
    print("\n⏳ Fetching Canteeno products from API...")
    try:
        response = requests.get(f"{BASE_URL}/store/canteeno/products")
        print_response("Canteeno Products", response)
        
        if response.status_code == 200:
            products = response.json()
            if products:
                return products[0]  # Return first product for order test
    except Exception as e:
        print(f"❌ Error fetching Canteeno products: {e}")
        print("Note: This may fail if Canteeno API token is expired or network issues")
    
    return None

def test_canteeno_order_and_payment(product):
    """Test creating order and payment for Canteeno"""
    if not product:
        print("\n⚠️  Skipping Canteeno order test - no product available")
        return
    
    print(f"\n🔹 Testing Canteeno Order & Payment...")
    print(f"   Using product: {product['name']} (₹{product['amount']})")
    
    # Create order
    order_payload = {
        "user_id": USER_ID,
        "store_id": "canteeno",
        "product_id": product["product_id"],
        "quantity": 1
    }
    
    try:
        response = requests.post(f"{BASE_URL}/order/create", json=order_payload)
        print_response("Create Canteeno Order", response)
        
        if response.status_code == 200:
            order = response.json()
            order_id = order["order_id"]
            
            # Initiate payment with Cashfree
            payment_payload = {
                "user_id": USER_ID,
                "order_id": order_id
            }
            
            print("\n⏳ Processing Cashfree payment...")
            response = requests.post(f"{BASE_URL}/payment/initiate", json=payment_payload)
            print_response("Payment with Cashfree", response)
            
            # Check updated wallet balance
            response = requests.get(f"{BASE_URL}/user/{USER_ID}/wallet")
            print_response("Updated Wallet Balance", response)
    except Exception as e:
        print(f"❌ Error in order/payment flow: {e}")

def test_generic_merchant_payment():
    """Test generic merchant payment"""
    print("\n🔹 Testing Generic Merchant Payment...")
    
    payment_payload = {
        "user_id": USER_ID,
        "amount": 50.00,
        "merchant_name": "Test Merchant",
        "bank_account_number": "00011020001775",
        "bank_ifsc": "HDFC0000001",
        "description": "Test payment to generic merchant"
    }
    
    try:
        response = requests.post(f"{BASE_URL}/payment/merchant", json=payment_payload)
        print_response("Generic Merchant Payment", response)
        
        # Check updated wallet
        response = requests.get(f"{BASE_URL}/user/{USER_ID}/wallet/transactions")
        print_response("Updated Wallet Transactions", response)
    except Exception as e:
        print(f"❌ Error in merchant payment: {e}")

def test_zepto_order_with_cashfree():
    """Test Zepto order with Cashfree payment"""
    print("\n🔹 Testing Zepto Order with Cashfree Payment...")
    
    # Create Zepto order
    order_payload = {
        "user_id": USER_ID,
        "store_id": "zepto",
        "product_id": "zep_001",  # Fresh Milk
        "quantity": 2
    }
    
    response = requests.post(f"{BASE_URL}/order/create", json=order_payload)
    print_response("Create Zepto Order", response)
    
    if response.status_code == 200:
        order = response.json()
        order_id = order["order_id"]
        
        # Initiate payment
        payment_payload = {
            "user_id": USER_ID,
            "order_id": order_id
        }
        
        print("\n⏳ Processing Cashfree payment for Zepto...")
        response = requests.post(f"{BASE_URL}/payment/initiate", json=payment_payload)
        print_response("Zepto Payment with Cashfree", response)

if __name__ == "__main__":
    print("🚀 Starting AgentPay Integration Tests")
    print(f"   Base URL: {BASE_URL}")
    print(f"   User ID: {USER_ID}")
    
    # Test 1: Wallet System
    test_wallet_system()
    time.sleep(1)
    
    # Test 2: Canteeno Integration
    canteeno_product = test_canteeno_integration()
    time.sleep(1)
    
    # Test 3: Canteeno Order & Payment (only if product available)
    if canteeno_product:
        test_canteeno_order_and_payment(canteeno_product)
        time.sleep(1)
    
    # Test 4: Generic Merchant Payment
    test_generic_merchant_payment()
    time.sleep(1)
    
    # Test 5: Zepto with Cashfree
    test_zepto_order_with_cashfree()
    
    print("\n\n✨ All tests completed!")
