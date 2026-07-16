# pip install razorpay

import razorpay
import time

# ─── CONFIG ───────────────────────────────────────────────
RAZORPAY_KEY_ID     = "rzp_live_SLiYme6ZEdtsk1"   # your live key
RAZORPAY_KEY_SECRET = "Qsp1XoUCxdAgTMLBqGh0eL1c"     # your live secret

# Payment details
AMOUNT_INR   = 2        # amount in ₹
CUSTOMER_NAME    = "Ayaan Khan"
CUSTOMER_PHONE   = "+919343282801"   # mandatory for sending SMS notification
CUSTOMER_EMAIL   = "ayaan.khan2812@gmail.com"
DESCRIPTION      = "Payment for Order #1"
REFERENCE_ID     = f"ref_{int(time.time())}"        # must be unique per link

# ─── CLIENT ───────────────────────────────────────────────
client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))
client.enable_retry(True)

# ─── CREATE UPI PAYMENT LINK ───────────────────────────────
def send_upi_payment_request():
    payload = {
        "upi_link": True,                        # REQUIRED: marks this as UPI Payment Link
        "amount": AMOUNT_INR * 100,              # amount in paise (₹1 = 100 paise)
        "currency": "INR",
        "accept_partial": False,
        "description": DESCRIPTION,
        "reference_id": REFERENCE_ID,
        "expire_by": int(time.time()) + 86400,   # expires in 24 hours (min 15 mins from now)
        "customer": {
            "name": CUSTOMER_NAME,
            "contact": CUSTOMER_PHONE,
            "email": CUSTOMER_EMAIL,
        },
        "notify": {
            "sms": True,        # Razorpay will SMS the link to the customer
            "email": True,      # Razorpay will email the link to the customer
        },
        "reminder_enable": True,    # send auto payment reminders
        "notes": {
            "order_info": "Order #1234"
        },
        "callback_url": "https://yourwebsite.com/payment/callback",   # optional
        "callback_method": "get"                                       # optional
    }

    try:
        response = client.payment_link.create(payload)

        print("✅ UPI Payment Link Created Successfully!")
        print(f"   Payment Link ID : {response['id']}")
        print(f"   Short URL       : {response['short_url']}")
        print(f"   Amount          : ₹{response['amount'] / 100}")
        print(f"   Status          : {response['status']}")
        print(f"   Expires at      : {response['expire_by']}")
        print()
        print(f"📲 Share this link with the customer: {response['short_url']}")
        return response

    except razorpay.errors.BadRequestError as e:
        print(f"❌ Bad Request Error: {e}")
    except razorpay.errors.ServerError as e:
        print(f"❌ Razorpay Server Error: {e}")
    except Exception as e:
        print(f"❌ Unexpected Error: {e}")


# ─── CHECK PAYMENT STATUS ──────────────────────────────────
def check_payment_status(payment_link_id: str):
    try:
        response = client.payment_link.fetch(payment_link_id)
        print(f"\n📋 Payment Link Status: {response['status']}")
        print(f"   Payments received: {len(response.get('payments', []) or [])}")
        if response.get("payments"):
            for p in response["payments"]:
                print(f"   - Payment ID: {p['payment_id']}, Amount: ₹{p['amount']/100}, Status: {p['status']}")
        return response
    except Exception as e:
        print(f"❌ Error fetching status: {e}")


# ─── MAIN ─────────────────────────────────────────────────
if __name__ == "__main__":
    result = send_upi_payment_request()

    if result:
        # Optionally poll for status after some time
        # check_payment_status(result["id"])
        pass