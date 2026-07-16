import requests
from requests.auth import HTTPBasicAuth
import uuid
import time

# 🔑 Your TEST credentials
KEY_ID = "rzp_test_ST1RZk9PANnzPn"
KEY_SECRET = "Y3oytAlFaIhBuvdcY3ExRcJq"
ACCOUNT_NUMBER = "2323230045696566"
API_BASE_URL = "https://api.razorpay.com/v1"


def create_test_payout(vpa_address, scenario_name):
    """Create a test payout with specific VPA to simulate different scenarios."""
    idempotency_key = str(uuid.uuid4())
    
    payload = {
        "account_number": ACCOUNT_NUMBER,
        "amount": 100,  # ₹1 for testing
        "currency": "INR",
        "mode": "UPI",
        "purpose": "cashback",
        "fund_account": {
            "account_type": "vpa",
            "vpa": {"address": vpa_address},
            "contact": {
                "name": "Test User",
                "email": "test@example.com",
                "contact": "9999999999",
                "type": "self",
                "reference_id": f"test_{int(time.time())}"
            }
        },
        "queue_if_low_balance": True,
        "reference_id": f"test_{idempotency_key[:8]}",
        "narration": scenario_name
    }
    
    headers = {
        "Content-Type": "application/json",
        "X-Payout-Idempotency": idempotency_key
    }
    
    response = requests.post(
        f"{API_BASE_URL}/payouts",
        auth=HTTPBasicAuth(KEY_ID, KEY_SECRET),
        headers=headers,
        json=payload
    )
    
    if response.status_code in [200, 201]:
        return response.json()
    else:
        print(f"❌ Error: {response.text}")
        return None


def check_payout_status(payout_id):
    """Check the status of a payout."""
    response = requests.get(
        f"{API_BASE_URL}/payouts/{payout_id}",
        auth=HTTPBasicAuth(KEY_ID, KEY_SECRET)
    )
    
    if response.status_code == 200:
        return response.json()
    return None


def main():
    print("\n" + "=" * 70)
    print("🧪 RAZORPAY TEST MODE - PAYOUT STATUS EXPLANATION")
    print("=" * 70)
    
    print("\n📚 Understanding Test Mode Payouts:")
    print("-" * 70)
    print("In TEST MODE, Razorpay provides special VPA addresses to simulate")
    print("different payout scenarios WITHOUT transferring real money.\n")
    
    print("🎯 Test VPA Addresses:")
    print("   • success@razorpay  → Simulates SUCCESSFUL payout")
    print("   • failure@razorpay  → Simulates FAILED payout")
    print("   • Any other VPA     → May stay in 'processing' (no real transfer)\n")
    
    print("📊 Payout Status Flow:")
    print("   1. queued      → Payout is queued (if low balance)")
    print("   2. processing  → Being processed by the bank")
    print("   3. processed   → ✅ Successfully completed")
    print("   4. reversed    → ❌ Failed, money returned to your account")
    print("   5. cancelled   → Cancelled before processing\n")
    
    print("⚠️  WHY YOUR PAYOUT SHOWS 'PROCESSING':")
    print("-" * 70)
    print("When you use a real UPI ID (like ayaan.khan2812@oksbi) in TEST mode,")
    print("Razorpay doesn't actually send money, so it stays in 'processing'.")
    print("This is EXPECTED behavior in test mode!\n")
    
    print("✅ SOLUTION - Use Test VPAs:")
    print("-" * 70)
    print("To see complete payout flow in test mode, use:")
    print("   vpa_address='success@razorpay'\n")
    
    print("=" * 70)
    print("\n🔬 Running Test Scenarios...\n")
    
    # Test 1: Success scenario
    print("Test 1: Creating payout with success@razorpay")
    print("-" * 70)
    payout1 = create_test_payout("success@razorpay", "Test Success")
    if payout1:
        print(f"✅ Created: {payout1['id']}")
        print(f"   Initial Status: {payout1['status']}")
        
        # Wait and check again
        print("   Waiting 3 seconds to check status...")
        time.sleep(3)
        
        updated = check_payout_status(payout1['id'])
        if updated:
            print(f"   Updated Status: {updated['status']}")
            if updated['status'] == 'processed':
                print("   🎉 Payout completed successfully!")
            elif updated['status'] == 'processing':
                print("   ⏳ Still processing (may take a few moments)")
    
    print("\n" + "=" * 70)
    print("💡 KEY TAKEAWAYS:")
    print("=" * 70)
    print("1. In TEST mode, use 'success@razorpay' to simulate successful payouts")
    print("2. Real UPI IDs in test mode will stay in 'processing' - this is normal")
    print("3. In LIVE mode with real keys, actual payouts will complete properly")
    print("4. Test mode is for integration testing, not real money transfers")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
