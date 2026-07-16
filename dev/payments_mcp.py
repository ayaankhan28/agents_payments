from mcp.server.fastmcp import FastMCP
import os
import requests
from typing import List, Optional

mcp = FastMCP("payments-server")

# Get the user ID from environment variable
DEFAULT_USER_ID = os.getenv("AGENTPAY_USER_ID", "user_001")
API_BASE_URL = os.getenv("AGENTPAY_API_URL", "http://localhost:8000")

def get_user_id() -> str:
    """Get the current user ID from environment"""
    return DEFAULT_USER_ID

@mcp.tool()
def get_user_details(user_id: Optional[str] = None) -> dict:
    """
    Get user details including name, email, verified status, and user ID.
    If user_id is not provided, uses the default user from AGENTPAY_USER_ID env variable.
    """
    uid = user_id or get_user_id()
    
    try:
        response = requests.get(f"{API_BASE_URL}/user/{uid}")
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to fetch user details: {str(e)}"}

@mcp.tool()
def get_wallet_balance(user_id: Optional[str] = None) -> dict:
    """
    Get wallet balance for a user.
    If user_id is not provided, uses the default user from AGENTPAY_USER_ID env variable.
    """
    uid = user_id or get_user_id()
    
    try:
        response = requests.get(f"{API_BASE_URL}/user/{uid}/wallet")
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to fetch wallet balance: {str(e)}"}

@mcp.tool()
def get_available_stores() -> dict:
    """
    Get all available stores (Zomato, Zepto, etc.)
    """
    try:
        response = requests.get(f"{API_BASE_URL}/stores")
        response.raise_for_status()
        return {"stores": response.json()}
    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to fetch available stores: {str(e)}"}

@mcp.tool()
def get_enabled_stores(user_id: Optional[str] = None) -> dict:
    """
    Get enabled stores for a specific user.
    If user_id is not provided, uses the default user from AGENTPAY_USER_ID env variable.
    """
    uid = user_id or get_user_id()
    
    try:
        response = requests.get(f"{API_BASE_URL}/user/{uid}/stores/enabled")
        response.raise_for_status()
        return {"enabled_stores": response.json()}
    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to fetch enabled stores: {str(e)}"}

@mcp.tool()
def search_products(store_id: str, search_query: Optional[str] = None) -> dict:
    """
    Get all products from a store with optional fuzzy search.
    Returns product name, description, product ID, and amount.
    
    Args:
        store_id: The store ID (e.g., 'zomato', 'zepto')
        search_query: Optional search query for fuzzy matching products
    """
    try:
        params = {}
        if search_query:
            params["search"] = search_query
        
        response = requests.get(f"{API_BASE_URL}/store/{store_id}/products", params=params)
        response.raise_for_status()
        return {"products": response.json()}
    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to search products: {str(e)}"}

@mcp.tool()
def create_order(store_id: str, product_id: str, quantity: int = 1, user_id: Optional[str] = None) -> dict:
    """
    Create an order for a product from a store.
    If user_id is not provided, uses the default user from AGENTPAY_USER_ID env variable.
    
    Args:
        store_id: The store ID
        product_id: The product ID to order
        quantity: Quantity of the product (default: 1)
        user_id: Optional user ID (uses env variable if not provided)
    """
    uid = user_id or get_user_id()
    
    try:
        payload = {
            "user_id": uid,
            "store_id": store_id,
            "product_id": product_id,
            "quantity": quantity
        }
        
        response = requests.post(f"{API_BASE_URL}/order/create", json=payload)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to create order: {str(e)}"}

@mcp.tool()
def initiate_payment(order_id: str, user_id: Optional[str] = None) -> dict:
    """
    Initiate payment for an order.
    If user_id is not provided, uses the default user from AGENTPAY_USER_ID env variable.
    
    Args:
        order_id: The order ID to pay for
        user_id: Optional user ID (uses env variable if not provided)
    """
    uid = user_id or get_user_id()
    
    try:
        payload = {
            "user_id": uid,
            "order_id": order_id
        }
        
        response = requests.post(f"{API_BASE_URL}/payment/initiate", json=payload)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to initiate payment: {str(e)}"}

@mcp.tool()
def get_order_details(order_id: str) -> dict:
    """
    Get order details by order ID.
    
    Args:
        order_id: The order ID to retrieve
    """
    try:
        response = requests.get(f"{API_BASE_URL}/order/{order_id}")
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to fetch order details: {str(e)}"}

@mcp.tool()
def pay_merchant(
    merchant_name: str,
    bank_account_number: str,
    bank_ifsc: str,
    amount: float,
    description: str = "Payment to merchant",
    user_id: Optional[str] = None
) -> dict:
    """
    Make a direct payment to any merchant using their bank account details.
    This is a generic payment tool that works with any merchant's bank account.
    
    Args:
        merchant_name: Name of the merchant/beneficiary
        bank_account_number: Merchant's bank account number
        bank_ifsc: Merchant's bank IFSC code
        amount: Amount to transfer
        description: Optional description for the payment
        user_id: Optional user ID (uses env variable if not provided)
    """
    uid = user_id or get_user_id()
    
    try:
        payload = {
            "user_id": uid,
            "amount": amount,
            "merchant_name": merchant_name,
            "bank_account_number": bank_account_number,
            "bank_ifsc": bank_ifsc,
            "description": description
        }
        
        response = requests.post(f"{API_BASE_URL}/payment/merchant", json=payload)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json()
                return {"error": f"Failed to pay merchant: {error_detail.get('detail', str(e))}"}
            except:
                return {"error": f"Failed to pay merchant: {str(e)}"}
        return {"error": f"Failed to pay merchant: {str(e)}"}

@mcp.tool()
def get_wallet_transactions(user_id: Optional[str] = None, limit: int = 10) -> dict:
    """
    Get wallet transaction history for a user.
    
    Args:
        user_id: Optional user ID (uses env variable if not provided)
        limit: Number of recent transactions to retrieve (default: 10)
    """
    uid = user_id or get_user_id()
    
    try:
        response = requests.get(f"{API_BASE_URL}/user/{uid}/wallet/transactions", params={"limit": limit})
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to fetch wallet transactions: {str(e)}"}

@mcp.tool()
def credit_wallet(amount: float, description: str = "Wallet credit", user_id: Optional[str] = None) -> dict:
    """
    Add money to user's wallet.
    
    Args:
        amount: Amount to add to wallet
        description: Optional description for the credit
        user_id: Optional user ID (uses env variable if not provided)
    """
    uid = user_id or get_user_id()
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/user/{uid}/wallet/credit",
            params={"amount": amount, "description": description}
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to credit wallet: {str(e)}"}

if __name__ == "__main__":
    mcp.run()
