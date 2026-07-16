# import requests
# from requests.auth import HTTPBasicAuth
# import uuid
# import json

# # 🔑 Replace with your TEST keys
# KEY_ID = "rzp_test_ST1RZk9PANnzPn"
# KEY_SECRET = "Y3oytAlFaIhBuvdcY3ExRcJq"

# # 🏦 Replace with your RazorpayX virtual account number
# # Get this from: RazorpayX Dashboard → My Account & Settings → Banking → Customer Identifier
# # IMPORTANT: Use TEST MODE account number when using test keys!
# ACCOUNT_NUMBER = "2323230045696566"  # Replace with actual account number from dashboard

# # API endpoint
# API_BASE_URL = "https://api.razorpay.com/v1"


# def create_payout_to_vpa(vpa_address, amount, contact_name, contact_mobile, contact_email=None):
#     """
#     Create a payout to a UPI VPA using Composite Payout API.
#     This creates contact, fund account, and payout in a single API call.
    
#     Args:
#         vpa_address: UPI VPA address (e.g., "username@upi" or "success@razorpay" for testing)
#         amount: Amount in paise (e.g., 1000 for ₹10)
#         contact_name: Name of the contact
#         contact_mobile: 10-digit mobile number (e.g., "9876543210")
#         contact_email: Email for contact (optional)
#     """
#     idempotency_key = str(uuid.uuid4())
    
#     payload = {
#         "account_number": ACCOUNT_NUMBER,
#         "amount": amount,
#         "currency": "INR",
#         "mode": "UPI",
#         "purpose": "cashback",
#         "fund_account": {
#             "account_type": "vpa",
#             "vpa": {
#                 "address": vpa_address
#             },
#             "contact": {
#                 "name": contact_name,
#                 "email": contact_email or f"{contact_mobile}@example.com",
#                 "contact": contact_mobile,
#                 "type": "self",
#                 "reference_id": f"contact_{contact_mobile}",
#                 "notes": {
#                     "created_via": "composite_api"
#                 }
#             }
#         },
#         "queue_if_low_balance": True,
#         "reference_id": f"payout_{idempotency_key[:8]}",
#         "narration": "Payout Transfer",
#         "notes": {
#             "payout_type": "vpa_payout"
#         }
#     }
    
#     headers = {
#         "Content-Type": "application/json",
#         "X-Payout-Idempotency": idempotency_key
#     }
    
#     response = requests.post(
#         f"{API_BASE_URL}/payouts",
#         auth=HTTPBasicAuth(KEY_ID, KEY_SECRET),
#         headers=headers,
#         json=payload
#     )
    
#     if response.status_code in [200, 201]:
#         payout = response.json()
#         print("💸 Payout created:", payout["id"])
#         print("   Status:", payout["status"])
#         print("   Amount: ₹", payout["amount"] / 100)
#         if payout.get("fund_account_id"):
#             print("   Fund Account ID:", payout["fund_account_id"])
#         return payout
#     else:
#         print(f"❌ Error {response.status_code}:", response.text)
#         response.raise_for_status()
#         return None


# def get_payout_status(payout_id):
#     """
#     Fetch the current status of a payout.
    
#     Args:
#         payout_id: The payout ID (e.g., "pout_STMENTfH2XD108")
#     """
#     response = requests.get(
#         f"{API_BASE_URL}/payouts/{payout_id}",
#         auth=HTTPBasicAuth(KEY_ID, KEY_SECRET),
#         headers={"Content-Type": "application/json"}
#     )
    
#     if response.status_code == 200:
#         payout = response.json()
#         print(f"\n📊 Payout Status for {payout_id}:")
#         print(f"   Status: {payout['status']}")
#         print(f"   Amount: ₹{payout['amount'] / 100}")
#         print(f"   Mode: {payout['mode']}")
#         print(f"   UTR: {payout.get('utr', 'N/A')}")
#         if payout.get('failure_reason'):
#             print(f"   Failure Reason: {payout['failure_reason']}")
#         return payout
#     else:
#         print(f"❌ Error {response.status_code}:", response.text)
#         return None


# def main():
#     print("=" * 60)
#     print("🧪 TEST MODE - Understanding Payout Statuses")
#     print("=" * 60)
#     print("\n📝 In TEST MODE, payouts go through these statuses:")
#     print("   1. queued → Initial state")
#     print("   2. processing → Being processed by bank")
#     print("   3. processed → ✅ Successfully completed")
#     print("   4. reversed → ❌ Failed and money returned")
#     print("\n⚠️  IMPORTANT: In test mode, payouts may stay in 'processing'")
#     print("   because no real money transfer happens. This is expected!")
#     print("\n💡 To simulate success/failure in test mode:")
#     print("   • Use VPA: success@razorpay → simulates successful payout")
#     print("   • Use VPA: failure@razorpay → simulates failed payout")
#     print("=" * 60)
    
#     try:
#         # Using Razorpay's test VPA for testing
#         # Replace with actual UPI VPA for live mode (e.g., "user@paytm", "user@okaxis")
#         payout = create_payout_to_vpa(
#             vpa_address="success@razorpay",  # ✅ Test VPA - will complete successfully
#             # vpa_address="failure@razorpay",  # ❌ Test VPA - will simulate failure
#             # vpa_address="ayaan.khan2812@oksbi",  # Real UPI - stays in 'processing' in test mode
#             amount=1000,  # ₹10 in paise
#             contact_name="Ayaan Khan",
#             contact_mobile="9343282801",
#             contact_email="ayaan.khan2812@gmail.com"
#         )

#         if payout:
#             print("\n🎉 SUCCESS! Composite payout created.")
#             print("Payout ID:", payout["id"])
#             print("Payout Status:", payout["status"])
#             if payout.get("fund_account_id"):
#                 print("Fund Account ID:", payout["fund_account_id"])
            
#             # Optionally check status again after a few seconds
#             print("\n💡 You can check the status later using:")
#             print(f"   get_payout_status('{payout['id']}')")

#     except Exception as e:
#         print("❌ Error:", str(e))


# if __name__ == "__main__":
#     main()

import requests
from requests.auth import HTTPBasicAuth
import uuid

# 🔑 Test Keys
KEY_ID         = "rzp_test_ST1RZk9PANnzPn"
KEY_SECRET     = "Y3oytAlFaIhBuvdcY3ExRcJq"
ACCOUNT_NUMBER = "2323230045696566"
API_BASE_URL   = "https://api.razorpay.com/v1"


def create_payout(vpa_address, amount, contact_name, contact_mobile, contact_email=None):
    idempotency_key = str(uuid.uuid4())

    payload = {
        "account_number": ACCOUNT_NUMBER,
        "amount": amount,
        "currency": "INR",
        "mode": "UPI",
        "purpose": "cashback",
        "fund_account": {
            "account_type": "vpa",
            "vpa": {
                "address": vpa_address
            },
            "contact": {
                "name": contact_name,
                "email": contact_email or f"{contact_mobile}@example.com",
                "contact": contact_mobile,
                "type": "self",
                "reference_id": f"contact_{contact_mobile}",
                "notes": {"created_via": "composite_api"}
            }
        },
        "queue_if_low_balance": True,
        "reference_id": f"payout_{idempotency_key[:8]}",
        "narration": "Payout Transfer",
        "notes": {"payout_type": "vpa_payout"}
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
        payout = response.json()
        print(f"✅ Payout Created!")
        print(f"   ID     : {payout['id']}")
        print(f"   Status : {payout['status']}")
        print(f"   Amount : ₹{payout['amount'] / 100}")
        return payout
    else:
        print(f"❌ Error {response.status_code}: {response.text}")
        response.raise_for_status()


def get_payout_status(payout_id):
    response = requests.get(
        f"{API_BASE_URL}/payouts/{payout_id}",
        auth=HTTPBasicAuth(KEY_ID, KEY_SECRET),
        headers={"Content-Type": "application/json"}
    )

    if response.status_code == 200:
        payout = response.json()
        print(f"\n📋 Status for {payout_id}:")
        print(f"   Status : {payout['status']}")
        print(f"   Amount : ₹{payout['amount'] / 100}")
        print(f"   UTR    : {payout.get('utr', 'N/A')}")
        if payout.get("failure_reason"):
            print(f"   Reason : {payout['failure_reason']}")
        return payout
    else:
        print(f"❌ Error {response.status_code}: {response.text}")


if __name__ == "__main__":
    payout = create_payout(
        vpa_address="success@razorpay",   # ✅ simulates success in test mode
        # vpa_address="failure@razorpay", # ❌ simulates failure
        amount=1000,                       # ₹10 in paise
        contact_name="Ayaan Khan",
        contact_mobile="9343282801",
        contact_email="ayaan.khan2812@gmail.com"
    )

    if payout:
        get_payout_status(payout["id"])