from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import razorpay
import json

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------
# CONFIG
# --------------------------



client = razorpay.Client(auth=("rzp_test_SLWcACt2XT4fF8", "AH2r6tKIucRLk4fdciDXI0b6"))

# 1️⃣ Create Order
@app.get("/create-order")
def create_order():

    order = client.order.create({
        "amount": 5000,  # ₹50 in paise
        "currency": "INR",
        "payment_capture": 1
    })

    return {
        "order_id": order["id"],
        "amount": order["amount"],
        "currency": order["currency"],
        "key": "rzp_test_SLWcACt2XT4fF8"
    }