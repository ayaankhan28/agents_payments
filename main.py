from fastapi import FastAPI, HTTPException, Query, Request, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import Any, Dict, List, Optional
import uvicorn
import uuid
import random
import datetime
import hmac
import hashlib
import razorpay
import requests as http_requests
import time
from database import (
    init_db, get_user, get_company,
    debit_user, credit_user, credit_company,
    list_users, list_companies,
)

app = FastAPI(
    title="Digital Products API",
    description="API for browsing and searching digital products",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Razorpay clients — test (checkout) and live (UPI payment links)
# ---------------------------------------------------------------------------
RZP_KEY_ID     = ""
RZP_KEY_SECRET = ""
rzp_client = razorpay.Client(auth=(RZP_KEY_ID, RZP_KEY_SECRET))

RZP_LIVE_KEY_ID     = ""
RZP_LIVE_KEY_SECRET = ""
rzp_live_client = razorpay.Client(auth=(RZP_LIVE_KEY_ID, RZP_LIVE_KEY_SECRET))
rzp_live_client.enable_retry(True)

# Ngrok public URL — update if your tunnel changes
NGROK_BASE_URL = "https://289d-2401-4900-88c9-fb19-b1ef-a0b2-a5d7-c4fe.ngrok-free.app"  # ← set via /config/ngrok if needed

# Initialise SQLite DB on startup
@app.on_event("startup")
def startup_event():
    init_db()


# ---------------------------------------------------------------------------
# In-memory OTP / payment-session store
# session_id -> { otp, product_id, user_id, amount, attempts, created_at }
# ---------------------------------------------------------------------------
_PAYMENT_SESSIONS: Dict[str, Dict[str, Any]] = {}
COMPANY_ID = "agentpay_inc"
MAX_OTP_ATTEMPTS = 3

# ---------------------------------------------------------------------------
# Canteeno config
# ---------------------------------------------------------------------------
CANTEENO_API_URL   = "https://api.canteeno.in/create-payment-order"
CANTEENO_JWT_TOKEN = ""
CANTEENO_CANTEEN_ID = "69033fc5ced1517885322be5"
CANTEENO_PLAIN_MAGGIE_ID = "6903436dced1517885322dce"

# In-memory store for payment events (for agent polling)
_PAYMENT_EVENTS: List[Dict[str, Any]] = []
# Dedup set — tracks payment IDs for which a Canteeno order was already placed
_CANTEENO_PLACED_PAYMENTS: set = set()

# ---------------------------------------------------------------------------
# Sample data – replace with a real DB/service in production
# ---------------------------------------------------------------------------

PRODUCTS = [
    # ── ElevenLabs ──────────────────────────────────────────────────────────
    {
        "id": "elevenlabs_free",
        "name": "ElevenLabs API — Free",
        "category": "Voice AI API Key",
        "price": 0.00,
        "currency": "INR",
        "description": (
            "Generate lifelike speech with state-of-the-art voice AI. "
            "Free tier: 10,000 characters/month. Access to 30+ pre-made voices "
            "and multilingual support. Includes text-to-speech and speech-to-speech."
        ),
        "tags": ["elevenlabs", "tts", "voice", "ai", "speech", "free", "api-key"],
        "rating": 4.7,
        "downloads": 42000,
        "created_at": "2022-11-01",
        "plan": "Free",
        "quota": "10,000 characters/month",
        "provider": "ElevenLabs",
    },
    {
        "id": "elevenlabs_starter",
        "name": "ElevenLabs API — Starter",
        "category": "Voice AI API Key",
        "price": 455.20,
        "currency": "INR",
        "description": (
            "30,000 characters/month + access to all standard voices and Voice Design. "
            "Create up to 10 custom cloned voices. Commercial usage rights included. "
            "Perfect for indie developers and small-scale apps."
        ),
        "tags": ["elevenlabs", "tts", "voice-clone", "ai", "speech", "starter", "api-key"],
        "rating": 4.8,
        "downloads": 29000,
        "created_at": "2023-01-01",
        "plan": "Starter (₹455/mo)",
        "quota": "30,000 characters/month",
        "provider": "ElevenLabs",
    },
    {
        "id": "elevenlabs_creator",
        "name": "ElevenLabs API — Creator",
        "category": "Voice AI API Key",
        "price": 2002.88,
        "currency": "INR",
        "description": (
            "100,000 characters/month. Up to 30 custom cloned voices, Professional Voice "
            "Cloning (PVC), and Dubbing Studio access. Priority API queue and 128 kbps "
            "audio quality. Ideal for content creators and SaaS products."
        ),
        "tags": ["elevenlabs", "tts", "voice-clone", "dubbing", "pvc", "creator", "api-key"],
        "rating": 4.9,
        "downloads": 17500,
        "created_at": "2023-06-01",
        "plan": "Creator (₹2,003/mo)",
        "quota": "100,000 characters/month",
        "provider": "ElevenLabs",
    },
    # ── Canteeno ────────────────────────────────────────────────────────────
    {
        "id": "canteeno_plain_maggie",
        "name": "Canteeno — Plain Maggie",
        "category": "Food Order",
        "price": 1.00,
        "currency": "INR",
        "description": (
            "Order a Plain Maggie from the Canteeno campus canteen. "
            "Pay ₹1 via Razorpay and the order is placed automatically. "
            "Pickup at the canteen counter. No room delivery."
        ),
        "tags": ["canteeno", "food", "maggie", "canteen", "campus", "order"],
        "rating": 4.5,
        "downloads": 320,
        "created_at": "2024-01-01",
        "plan": "Single Order",
        "quota": "1 serving per order",
        "provider": "Canteeno",
    },
]

# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class ProductSummary(BaseModel):
    id: str
    name: str
    category: str
    provider: str
    plan: str
    price: float
    currency: str
    quota: str
    rating: float
    downloads: int


class ProductDetail(ProductSummary):
    description: str
    tags: List[str]
    created_at: str


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _to_summary(p: dict) -> ProductSummary:
    return ProductSummary(**{k: p[k] for k in ProductSummary.model_fields})


def _to_detail(p: dict) -> ProductDetail:
    return ProductDetail(**p)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get(
    "/products",
    response_model=List[ProductSummary],
    summary="Get all products",
    tags=["Products"],
)
def get_all_products(
    category: Optional[str] = Query(None, description="Filter by category"),
    sort_by: str = Query("downloads", description="Sort by: downloads | rating | price"),
    order: str = Query("desc", description="Sort order: asc | desc"),
):
    """
    Returns a list of all digital products.

    - Optionally filter by **category**.
    - Sort by **downloads**, **rating**, or **price** in ascending or descending order.
    """
    results = list(PRODUCTS)

    # Filter
    if category:
        results = [p for p in results if p["category"].lower() == category.lower()]

    # Sort
    reverse = order.lower() != "asc"
    valid_sort_fields = {"downloads", "rating", "price"}
    if sort_by not in valid_sort_fields:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid sort_by field. Choose from: {valid_sort_fields}",
        )
    results.sort(key=lambda p: p[sort_by], reverse=reverse)

    return [_to_summary(p) for p in results]


@app.get(
    "/products/search",
    response_model=List[ProductSummary],
    summary="Search top-K products by keyword",
    tags=["Products"],
)
def search_products(
    q: str = Query(..., description="Search keyword"),
    k: int = Query(3, ge=1, le=50, description="Number of top results to return"),
):
    """
    Search products by **keyword** against their name, description, and tags.

    Returns the top **k** matches ranked by relevance (number of keyword hits).
    """
    keyword = q.lower()

    def relevance_score(p: dict) -> int:
        score = 0
        score += p["name"].lower().count(keyword) * 3
        score += p["description"].lower().count(keyword) * 2
        score += sum(1 for tag in p["tags"] if keyword in tag.lower())
        return score

    scored = [(p, relevance_score(p)) for p in PRODUCTS]
    scored = [(p, s) for p, s in scored if s > 0]
    scored.sort(key=lambda x: x[1], reverse=True)

    top_k = [p for p, _ in scored[:k]]
    return [_to_summary(p) for p in top_k]


@app.get(
    "/products/{product_id}",
    response_model=ProductDetail,
    summary="Get product details by ID",
    tags=["Products"],
)
def get_product_by_id(product_id: str):
    """
    Returns the **full details** of a single product identified by its `product_id`.
    """
    for p in PRODUCTS:
        if p["id"] == product_id:
            return _to_detail(p)

    raise HTTPException(
        status_code=404,
        detail=f"Product with id '{product_id}' not found.",
    )



# ---------------------------------------------------------------------------
# Payment Endpoints
# ---------------------------------------------------------------------------

class PaymentInitiateRequest(BaseModel):
    product_id: str
    user_id: str


class PaymentVerifyRequest(BaseModel):
    session_id: str
    otp: str


class PaymentInitiateResponse(BaseModel):
    session_id: str
    product_id: str
    product_name: str
    user_id: str
    amount: float
    currency: str
    otp_hint: str   # In a real system this would NOT be returned; here for demo
    message: str


class PaymentReceipt(BaseModel):
    session_id: str
    product_id: str
    product_name: str
    user_id: str
    company_id: str
    amount: float
    currency: str
    status: str
    timestamp: str


class BalanceResponse(BaseModel):
    id: str
    name: str
    balance: float
    currency: str = "INR"


@app.post(
    "/payment/initiate",
    response_model=PaymentInitiateResponse,
    summary="Initiate a payment for a product",
    tags=["Payments"],
)
def initiate_payment(req: PaymentInitiateRequest):
    """
    Starts a payment session for `product_id` on behalf of `user_id`.

    Steps performed:
    1. Look up product price.
    2. Verify user exists and has enough balance.
    3. Debit the user balance (hold).
    4. Generate a 6-digit OTP and store the session.
    5. Return `session_id` and `otp_hint` (simulates an SMS OTP).

    Call `POST /payment/verify` with the session_id and the OTP to complete.
    """
    # Validate product
    product = next((p for p in PRODUCTS if p["id"] == req.product_id), None)
    if not product:
        raise HTTPException(status_code=404, detail=f"Product '{req.product_id}' not found.")

    amount = product["price"]

    # At least $0.01 — free products don't need payment
    if amount <= 0:
        raise HTTPException(
            status_code=400,
            detail="This product is free. No payment required.",
        )

    # Validate user
    user = get_user(req.user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User '{req.user_id}' not found.")

    if user["balance"] < amount:
        raise HTTPException(
            status_code=402,
            detail=(
                f"Insufficient balance. "
                f"User has ₹{user['balance']:.2f} but product costs ₹{amount:.2f}."
            ),
        )

    # Debit user
    success = debit_user(req.user_id, amount)
    if not success:
        raise HTTPException(status_code=402, detail="Debit failed — please retry.")

    # Generate OTP + session
    otp = str(random.randint(100000, 999999))
    session_id = str(uuid.uuid4())
    _PAYMENT_SESSIONS[session_id] = {
        "otp": otp,
        "product_id": req.product_id,
        "product_name": product["name"],
        "user_id": req.user_id,
        "amount": amount,
        "currency": product["currency"],
        "attempts": 0,
        "created_at": datetime.datetime.utcnow().isoformat(),
    }

    print(f"\n[PAYMENT] OTP for session {session_id}: {otp}  (simulated SMS)\n")

    return PaymentInitiateResponse(
        session_id=session_id,
        product_id=req.product_id,
        product_name=product["name"],
        user_id=req.user_id,
        amount=amount,
        currency=product["currency"],
        otp_hint=otp,   # demo only
        message=(
            f"OTP sent to user {req.user_id}. "
            "Please verify with POST /payment/verify using the session_id and otp."
        ),
    )


@app.post(
    "/payment/verify",
    response_model=PaymentReceipt,
    summary="Verify OTP and complete the payment",
    tags=["Payments"],
)
def verify_payment(req: PaymentVerifyRequest):
    """
    Verifies the OTP for an active payment session.

    - On success → credits the company balance and returns a receipt.
    - On wrong OTP → returns 400 (up to 3 attempts).
    - After 3 failed attempts → session is cancelled and user is refunded.
    """
    session = _PAYMENT_SESSIONS.get(req.session_id)
    if not session:
        raise HTTPException(
            status_code=404,
            detail="Payment session not found or already completed.",
        )

    session["attempts"] += 1

    if req.otp != session["otp"]:
        attempts_left = MAX_OTP_ATTEMPTS - session["attempts"]
        if attempts_left <= 0:
            # Refund user and kill session
            credit_user(session["user_id"], session["amount"])
            del _PAYMENT_SESSIONS[req.session_id]
            raise HTTPException(
                status_code=400,
                detail="Too many wrong OTP attempts. Payment cancelled and amount refunded.",
            )
        raise HTTPException(
            status_code=400,
            detail=f"Incorrect OTP. {attempts_left} attempt(s) remaining.",
        )

    # OTP correct → credit company
    credit_company(COMPANY_ID, session["amount"])

    receipt = PaymentReceipt(
        session_id=req.session_id,
        product_id=session["product_id"],
        product_name=session["product_name"],
        user_id=session["user_id"],
        company_id=COMPANY_ID,
        amount=session["amount"],
        currency=session["currency"],
        status="SUCCESS",
        timestamp=datetime.datetime.utcnow().isoformat() + "Z",
    )

    # Clean up session
    del _PAYMENT_SESSIONS[req.session_id]

    return receipt


@app.get(
    "/payment/balance/{user_id}",
    response_model=BalanceResponse,
    summary="Get a user's current balance",
    tags=["Payments"],
)
def get_user_balance(user_id: str):
    """Returns the current wallet balance for a given `user_id`."""
    user = get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User '{user_id}' not found.")
    return BalanceResponse(id=user["id"], name=user["name"], balance=user["balance"])


@app.get(
    "/payment/balance/company/{company_id}",
    response_model=BalanceResponse,
    summary="Get a company's current balance",
    tags=["Payments"],
)
def get_company_balance(company_id: str):
    """Returns the current balance for a given `company_id`."""
    company = get_company(company_id)
    if not company:
        raise HTTPException(status_code=404, detail=f"Company '{company_id}' not found.")
    return BalanceResponse(id=company["id"], name=company["name"], balance=company["balance"])


@app.get(
    "/payment/users",
    response_model=List[BalanceResponse],
    summary="List all users and their balances",
    tags=["Payments"],
)
def get_all_users():
    """Returns all registered users and their current balances."""
    return [BalanceResponse(id=u["id"], name=u["name"], balance=u["balance"]) for u in list_users()]


# ---------------------------------------------------------------------------
# Razorpay Endpoints
# ---------------------------------------------------------------------------

class RazorpayOrderRequest(BaseModel):
    product_id: str
    user_id: Optional[str] = None  # optional – pass for audit trail


class RazorpayOrderResponse(BaseModel):
    order_id: str
    amount: int       # in paise
    currency: str
    key: str
    product_id: str
    product_name: str
    checkout_url: str


class RazorpayVerifyRequest(BaseModel):
    razorpay_payment_id: str
    razorpay_order_id: str
    razorpay_signature: str
    user_id: Optional[str] = None
    product_id: Optional[str] = None


class RazorpayVerifyResponse(BaseModel):
    status: str
    razorpay_payment_id: str
    razorpay_order_id: str
    product_id: Optional[str]
    product_name: Optional[str]
    amount_paise: Optional[int]
    timestamp: str


@app.post(
    "/razorpay/create-order",
    response_model=RazorpayOrderResponse,
    summary="Create a Razorpay order for a product",
    tags=["Razorpay"],
)
def razorpay_create_order(req: RazorpayOrderRequest):
    """
    Creates a Razorpay order for the given `product_id`.

    Returns an `order_id`, `amount` (in paise), `currency`, the Razorpay
    public `key`, and a ready-to-use `checkout_url` that the agent can give
    to the user.  Opening the URL in a browser shows the Razorpay payment
    popup and handles verification automatically.
    """
    product = next((p for p in PRODUCTS if p["id"] == req.product_id), None)
    if not product:
        raise HTTPException(status_code=404, detail=f"Product '{req.product_id}' not found.")

    price_inr = product["price"]
    if price_inr <= 0:
        raise HTTPException(
            status_code=400,
            detail="This product is free — no Razorpay order needed.",
        )

    amount_paise = int(round(price_inr * 100))

    order = rzp_client.order.create({
        "amount": amount_paise,
        "currency": "INR",
        "payment_capture": 1,
        "notes": {
            "product_id":   req.product_id,
            "product_name": product["name"],
            "user_id":      req.user_id or "guest",
        },
    })

    checkout_url = (
        f"http://127.0.0.1:8000/razorpay/checkout/{order['id']}"
        f"?amount={amount_paise}&currency=INR"
        f"&product_name={product['name'].replace(' ', '+')}"
        f"&product_id={req.product_id}"
        f"&user_id={req.user_id or 'guest'}"
    )

    return RazorpayOrderResponse(
        order_id=order["id"],
        amount=amount_paise,
        currency="INR",
        key=RZP_KEY_ID,
        product_id=req.product_id,
        product_name=product["name"],
        checkout_url=checkout_url,
    )


@app.post(
    "/razorpay/verify-payment",
    response_model=RazorpayVerifyResponse,
    summary="Verify Razorpay payment signature",
    tags=["Razorpay"],
)
def razorpay_verify_payment(req: RazorpayVerifyRequest):
    """
    Verifies the HMAC-SHA256 signature returned by Razorpay after a successful
    payment.  On success, debits the user's internal wallet, credits
    `agentpay_inc`, and returns a receipt.
    For Canteeno products, also places the Canteeno order automatically.
    """
    expected_sig = hmac.new(
        RZP_KEY_SECRET.encode(),
        f"{req.razorpay_order_id}|{req.razorpay_payment_id}".encode(),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_sig, req.razorpay_signature):
        raise HTTPException(status_code=400, detail="Invalid payment signature. Verification failed.")

    product = next((p for p in PRODUCTS if p["id"] == req.product_id), None) if req.product_id else None

    canteeno_order_status = None
    canteeno_order_id = None

    if product and product["price"] > 0:
        # Mirror the payment in internal wallet ledger (best-effort)
        if req.user_id:
            user = get_user(req.user_id)
            if user and user["balance"] >= product["price"]:
                debit_user(req.user_id, product["price"])
                print(
                    f"[RAZORPAY] Wallet debited ₹{product['price']:.2f} "
                    f"from {req.user_id} for {req.product_id}"
                )
            else:
                print(
                    f"[RAZORPAY] Wallet debit skipped for {req.user_id} "
                    f"(balance insufficient or user not found) — Razorpay already captured."
                )

        # Credit the company ledger
        credit_company(COMPANY_ID, product["price"])

        # ── Canteeno: place the food order automatically (deduped by payment_id) ──
        if req.product_id == "canteeno_plain_maggie":
            pid = req.razorpay_payment_id
            if pid not in _CANTEENO_PLACED_PAYMENTS:
                _CANTEENO_PLACED_PAYMENTS.add(pid)
                canteeno_order_status, canteeno_order_id = _place_canteeno_order()
            else:
                canteeno_order_status = "already_placed"
                print(f"[CANTEENO] Skipping duplicate order for payment {pid}")

    # Record event for agent polling
    _PAYMENT_EVENTS.append({
        "payment_id": req.razorpay_payment_id,
        "order_id":   req.razorpay_order_id,
        "product_id": req.product_id,
        "amount_paise": int(round(product["price"] * 100)) if product else None,
        "canteeno_order_status": canteeno_order_status,
        "canteeno_order_id":     canteeno_order_id,
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
    })

    return RazorpayVerifyResponse(
        status="SUCCESS",
        razorpay_payment_id=req.razorpay_payment_id,
        razorpay_order_id=req.razorpay_order_id,
        product_id=req.product_id,
        product_name=product["name"] if product else None,
        amount_paise=int(round(product["price"] * 100)) if product else None,
        timestamp=datetime.datetime.utcnow().isoformat() + "Z",
    )


# ---------------------------------------------------------------------------
# Canteeno helper
# ---------------------------------------------------------------------------

def _place_canteeno_order() -> tuple[str, Optional[str]]:
    """
    Places a Plain Maggie order on the Canteeno platform.
    Returns (status_string, order_id_or_None).
    """
    payload = {
        "canteen_id": CANTEENO_CANTEEN_ID,
        "items": [{"menu_item": CANTEENO_PLAIN_MAGGIE_ID, "quantity": 1}],
        "payment_method": "offline",
        "has_room_delivery": False,
        "room_number": "",
        "delivery_fee": 0,
    }
    try:
        resp = http_requests.post(
            CANTEENO_API_URL,
            json=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {CANTEENO_JWT_TOKEN}",
            },
            timeout=10,
        )
        if resp.status_code in (200, 201):
            data = resp.json()
            order_id = data.get("_id") or data.get("id") or data.get("orderId")
            print(f"[CANTEENO] Order placed ✅  id={order_id}  response={data}")
            return "order_placed", order_id
        else:
            print(f"[CANTEENO] Order FAILED  status={resp.status_code}  body={resp.text[:300]}")
            return f"failed_{resp.status_code}", None
    except Exception as exc:
        print(f"[CANTEENO] Order error: {exc}")
        return f"error_{exc}", None


# ---------------------------------------------------------------------------
# Razorpay Webhook  (register this URL in Razorpay dashboard)
# ---------------------------------------------------------------------------

class PaymentEventResponse(BaseModel):
    payment_id: Optional[str]
    order_id: Optional[str]
    product_id: Optional[str]
    amount_paise: Optional[int]
    canteeno_order_status: Optional[str]
    canteeno_order_id: Optional[str]
    timestamp: str


@app.post(
    "/razorpay/webhook",
    summary="Razorpay webhook receiver",
    tags=["Razorpay"],
)
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: Optional[str] = Header(None),
):
    """
    Receives Razorpay webhook events (e.g. `payment.captured`).

    Configure this URL in the Razorpay dashboard:
      https://<your-ngrok-or-domain>/razorpay/webhook

    The endpoint verifies the HMAC-SHA256 webhook signature, then:
    - Stores the event in `_PAYMENT_EVENTS` for agent polling.
    - If the product is `canteeno_plain_maggie`, places the Canteeno order.
    """
    raw_body = await request.body()

    # Verify webhook signature (optional but highly recommended)
    if x_razorpay_signature:
        expected = hmac.new(
            RZP_KEY_SECRET.encode(),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, x_razorpay_signature):
            raise HTTPException(status_code=400, detail="Invalid webhook signature.")

    try:
        payload = await request.json()
    except Exception:
        import json as _json
        payload = _json.loads(raw_body)

    event = payload.get("event", "")
    rzp_payload = payload.get("payload", {})

    # ── Extract entity depending on event type ────────────────────────────
    # payment.captured → payload.payment.entity
    # payment_link.paid → payload.payment_link.entity  (+ payload.payment.entity)
    payment_entity = rzp_payload.get("payment", {}).get("entity", {})
    link_entity    = rzp_payload.get("payment_link", {}).get("entity", {})

    payment_id   = payment_entity.get("id")
    order_id     = payment_entity.get("order_id") or link_entity.get("id")
    amount_paise = payment_entity.get("amount") or (link_entity.get("amount"))

    # Notes live on the payment entity (checkout orders) or the link entity (UPI links)
    notes      = payment_entity.get("notes") or link_entity.get("notes") or {}
    product_id = notes.get("product_id")

    canteeno_order_status = None
    canteeno_order_id = None

    print(f"[WEBHOOK] event={event}  payment_id={payment_id}  order_id={order_id}  product_id={product_id}")

    is_canteeno = (product_id == "canteeno_plain_maggie")
    if is_canteeno and event in ("payment.captured", "payment_link.paid"):
        if payment_id and payment_id not in _CANTEENO_PLACED_PAYMENTS:
            _CANTEENO_PLACED_PAYMENTS.add(payment_id)
            canteeno_order_status, canteeno_order_id = _place_canteeno_order()
        else:
            canteeno_order_status = "already_placed"
            print(f"[WEBHOOK] Skipping duplicate Canteeno order for payment {payment_id} (event={event})")

    _PAYMENT_EVENTS.append({
        "payment_id": payment_id,
        "order_id":   order_id,
        "product_id": product_id,
        "amount_paise": amount_paise,
        "canteeno_order_status": canteeno_order_status,
        "canteeno_order_id":     canteeno_order_id,
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
    })

    return {"status": "ok"}



@app.get(
    "/razorpay/payment-events",
    response_model=List[PaymentEventResponse],
    summary="Poll recent payment events (for agent use)",
    tags=["Razorpay"],
)
def get_payment_events(
    limit: int = Query(10, ge=1, le=100, description="Number of most-recent events to return"),
):
    """
    Returns the most recent payment events recorded by this server.

    Agents can poll this endpoint after directing the user to the checkout page
    to detect when a payment has completed and whether the Canteeno order was
    placed successfully.
    """
    return [PaymentEventResponse(**e) for e in _PAYMENT_EVENTS[-limit:]]


# ---------------------------------------------------------------------------
# UPI Payment Link  (uses live Razorpay key — sends SMS/email to customer)
# ---------------------------------------------------------------------------

class CreatePaymentLinkRequest(BaseModel):
    product_id: str
    customer_name: str
    customer_phone: str               # e.g. "+919343282801"
    customer_email: Optional[str] = None
    description: Optional[str] = None
    ngrok_url: Optional[str] = None   # override NGROK_BASE_URL for this request


class CreatePaymentLinkResponse(BaseModel):
    payment_link_id: str
    short_url: str
    amount_inr: float
    product_id: str
    product_name: str
    status: str
    expires_at: int
    message: str


@app.post(
    "/razorpay/create-payment-link",
    response_model=CreatePaymentLinkResponse,
    summary="Create a UPI Payment Link (live) — sends SMS + email to customer",
    tags=["Razorpay"],
)
def create_payment_link(req: CreatePaymentLinkRequest):
    """
    Creates a live Razorpay UPI Payment Link and sends it to the customer
    via SMS and email. The agent should use this flow instead of the browser
    checkout page.

    Flow:
    1. Agent calls this endpoint with product_id + customer details.
    2. Razorpay texts/emails the payment link to the customer.
    3. Customer pays via UPI app.
    4. Razorpay fires a webhook → backend places the Canteeno order.
    5. Agent polls GET /razorpay/payment-events to confirm.
    """
    product = next((p for p in PRODUCTS if p["id"] == req.product_id), None)
    if not product:
        raise HTTPException(status_code=404, detail=f"Product '{req.product_id}' not found.")

    price_inr = product["price"]
    if price_inr <= 0:
        raise HTTPException(status_code=400, detail="This product is free — no payment needed.")

    callback_base = req.ngrok_url or NGROK_BASE_URL
    callback_url  = f"{callback_base}/razorpay/webhook"
    reference_id  = f"ref_{int(time.time())}_{req.product_id[:10]}"

    payload = {
        "upi_link": True,
        "amount": int(round(price_inr * 100)),   # paise
        "currency": "INR",
        "accept_partial": False,
        "description": req.description or product["name"],
        "reference_id": reference_id,
        "expire_by": int(time.time()) + 86400,   # 24 hours
        "customer": {
            "name": req.customer_name,
            "contact": req.customer_phone,
            "email": req.customer_email or "",
        },
        "notify": {"sms": True, "email": bool(req.customer_email)},
        "reminder_enable": True,
        "notes": {
            "product_id":   req.product_id,
            "product_name": product["name"],
        },
        "callback_url": callback_url,
        "callback_method": "get",
    }

    try:
        resp = rzp_live_client.payment_link.create(payload)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Razorpay error: {exc}")

    print(
        f"[PAYMENT_LINK] Created: id={resp['id']}  url={resp['short_url']}  "
        f"amount=₹{price_inr}  customer={req.customer_phone}"
    )

    return CreatePaymentLinkResponse(
        payment_link_id=resp["id"],
        short_url=resp["short_url"],
        amount_inr=price_inr,
        product_id=req.product_id,
        product_name=product["name"],
        status=resp["status"],
        expires_at=resp["expire_by"],
        message=(
            f"✅ Payment link sent via SMS to {req.customer_phone}. "
            f"Customer should pay ₹{price_inr} via UPI and order will be placed automatically."
        ),
    )


@app.get(
    "/razorpay/check-payment-link/{link_id}",
    summary="Check status of a Razorpay Payment Link",
    tags=["Razorpay"],
)
def check_payment_link(link_id: str):
    """
    Fetches the current status of a Razorpay Payment Link.
    status values: created | sent | partially_paid | paid | cancelled | expired
    """
    try:
        resp = rzp_live_client.payment_link.fetch(link_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Razorpay error: {exc}")

    payments = resp.get("payments") or []
    return {
        "payment_link_id": resp["id"],
        "short_url":       resp["short_url"],
        "status":          resp["status"],
        "amount_inr":      resp["amount"] / 100,
        "payments":        [
            {"payment_id": p["payment_id"], "amount_inr": p["amount"] / 100, "status": p["status"]}
            for p in payments
        ],
    }


@app.post(
    "/config/ngrok",
    summary="Update the ngrok public URL for webhook callbacks",
    tags=["Config"],
)
def set_ngrok_url(url: str = Query(..., description="Your current ngrok HTTPS URL, e.g. https://abc.ngrok-free.app")):
    """
    Updates the global NGROK_BASE_URL used as the Razorpay payment-link callback.
    Call this whenever you restart ngrok and get a new URL.
    """
    global NGROK_BASE_URL
    NGROK_BASE_URL = url.rstrip("/")
    return {"ngrok_base_url": NGROK_BASE_URL, "webhook_url": f"{NGROK_BASE_URL}/razorpay/webhook"}



@app.get(
    "/razorpay/checkout/{order_id}",
    response_class=HTMLResponse,
    summary="Serve the Razorpay checkout page",
    tags=["Razorpay"],
)
def razorpay_checkout_page(
    order_id: str,
    amount: int = Query(..., description="Amount in paise"),
    currency: str = Query("INR"),
    product_name: str = Query("Product"),
    product_id: str = Query(""),
    user_id: str = Query("guest"),
):
    """
    Serves a self-contained HTML page that opens the Razorpay checkout popup
    automatically and posts the payment result back to `/razorpay/verify-payment`.
    """
    amount_inr = amount / 100
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AgentPay – Checkout</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Inter', sans-serif;
      background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      color: #fff;
    }}
    .card {{
      background: rgba(255,255,255,0.07);
      backdrop-filter: blur(20px);
      border: 1px solid rgba(255,255,255,0.12);
      border-radius: 24px;
      padding: 48px 40px;
      max-width: 440px;
      width: 90%;
      text-align: center;
      box-shadow: 0 25px 60px rgba(0,0,0,0.4);
    }}
    .logo {{ font-size: 2rem; margin-bottom: 8px; }}
    h1 {{ font-size: 1.4rem; font-weight: 700; margin-bottom: 4px; color: #fff; }}
    .subtitle {{ font-size: 0.875rem; color: rgba(255,255,255,0.55); margin-bottom: 32px; }}
    .product-box {{
      background: rgba(255,255,255,0.05);
      border: 1px solid rgba(255,255,255,0.1);
      border-radius: 14px;
      padding: 20px;
      margin-bottom: 28px;
    }}
    .product-name {{ font-size: 1rem; font-weight: 600; margin-bottom: 6px; }}
    .price {{ font-size: 2rem; font-weight: 700; color: #a78bfa; }}
    .price span {{ font-size: 1rem; color: rgba(255,255,255,0.5); }}
    .pay-btn {{
      width: 100%;
      padding: 15px;
      background: linear-gradient(90deg, #7c3aed, #a855f7);
      color: #fff;
      border: none;
      border-radius: 12px;
      font-size: 1rem;
      font-weight: 600;
      cursor: pointer;
      transition: opacity 0.2s, transform 0.15s;
      letter-spacing: 0.3px;
    }}
    .pay-btn:hover {{ opacity: 0.9; transform: translateY(-1px); }}
    .pay-btn:disabled {{ opacity: 0.55; cursor: not-allowed; transform: none; }}
    #status {{
      margin-top: 20px;
      font-size: 0.9rem;
      min-height: 24px;
      padding: 12px;
      border-radius: 10px;
      display: none;
    }}
    #status.success {{
      display: block;
      background: rgba(74,222,128,0.15);
      border: 1px solid rgba(74,222,128,0.35);
      color: #4ade80;
    }}
    #status.error {{
      display: block;
      background: rgba(248,113,113,0.15);
      border: 1px solid rgba(248,113,113,0.35);
      color: #f87171;
    }}
    .secure-badge {{
      margin-top: 18px;
      font-size: 0.75rem;
      color: rgba(255,255,255,0.35);
    }}
  </style>
</head>
<body>
  <div class="card">
    <div class="logo">💳</div>
    <h1>AgentPay Checkout</h1>
    <p class="subtitle">Powered by Razorpay · Secured by AgentPay</p>

    <div class="product-box">
      <div class="product-name">{product_name}</div>
      <div class="price">₹{amount_inr:.2f} <span>INR</span></div>
    </div>

    <button class="pay-btn" id="pay-btn">Pay ₹{amount_inr:.2f} with Razorpay</button>
    <div id="status"></div>
    <p class="secure-badge">🔒 Payments are secured end-to-end by Razorpay</p>
  </div>

  <script src="https://checkout.razorpay.com/v1/checkout.js"></script>
  <script>
    const btn = document.getElementById('pay-btn');
    const statusEl = document.getElementById('status');

    function showStatus(msg, type) {{
      statusEl.textContent = msg;
      statusEl.className = type;
    }}

    btn.onclick = function() {{
      btn.disabled = true;
      btn.textContent = 'Opening checkout…';

      const options = {{
        key: '{RZP_KEY_ID}',
        amount: {amount},
        currency: '{currency}',
        order_id: '{order_id}',
        name: 'AgentPay',
        description: '{product_name}',
        theme: {{ color: '#7c3aed' }},
        handler: async function(response) {{
          showStatus('⏳ Verifying payment…', 'success');
          try {{
            const res = await fetch('http://127.0.0.1:8000/razorpay/verify-payment', {{
              method: 'POST',
              headers: {{ 'Content-Type': 'application/json' }},
              body: JSON.stringify({{
                razorpay_payment_id: response.razorpay_payment_id,
                razorpay_order_id:   response.razorpay_order_id,
                razorpay_signature:  response.razorpay_signature,
                product_id: '{product_id}',
                user_id:    '{user_id}',
              }})
            }});
            const data = await res.json();
            if (res.ok && data.status === 'SUCCESS') {{
              showStatus('✅ Payment successful! ID: ' + response.razorpay_payment_id, 'success');
              btn.textContent = 'Payment Complete';
            }} else {{
              showStatus('❌ Verification failed: ' + (data.detail || JSON.stringify(data)), 'error');
              btn.disabled = false;
              btn.textContent = 'Retry Payment';
            }}
          }} catch(e) {{
            showStatus('❌ Error: ' + e.message, 'error');
            btn.disabled = false;
            btn.textContent = 'Retry Payment';
          }}
        }},
        modal: {{
          ondismiss: function() {{
            btn.disabled = false;
            btn.textContent = 'Pay ₹{amount_inr:.2f} with Razorpay';
          }}
        }}
      }};

      const rzp = new Razorpay(options);
      rzp.open();
    }};

    // Auto-open on page load after a short delay
    window.addEventListener('DOMContentLoaded', () => setTimeout(() => btn.click(), 800));
  </script>
</body>
</html>"""
    return HTMLResponse(content=html)


# ---------------------------------------------------------------------------
# Service Manifest Endpoint
# ---------------------------------------------------------------------------

class ParamSchema(BaseModel):
    name: str
    location: str          # "query" | "path"
    type: str
    required: bool
    default: Any
    description: str


class RouteManifest(BaseModel):
    path: str
    method: str
    summary: str
    description: str
    tags: List[str]
    input_params: List[ParamSchema]
    output_schema: Dict[str, Any]


# Static manifest — single source of truth for service discovery
_MANIFEST: List[Dict[str, Any]] = [
    {
        "path": "/products",
        "method": "GET",
        "summary": "Get all products",
        "description": (
            "Returns every digital API product in the catalogue. "
            "Supports optional category filtering and sorting by downloads, rating, or price."
        ),
        "tags": ["Products"],
        "input_params": [
            {
                "name": "category",
                "location": "query",
                "type": "string | null",
                "required": False,
                "default": None,
                "description": (
                    "Filter results to a specific category. "
                    "Known values: 'AI API Key', 'Memory API Key', "
                    "'Communication API Key', 'Voice AI API Key'."
                ),
            },
            {
                "name": "sort_by",
                "location": "query",
                "type": "string",
                "required": False,
                "default": "downloads",
                "description": "Field to sort by. Allowed values: downloads | rating | price.",
            },
            {
                "name": "order",
                "location": "query",
                "type": "string",
                "required": False,
                "default": "desc",
                "description": "Sort direction. Allowed values: asc | desc.",
            },
        ],
        "output_schema": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id":        {"type": "string",  "example": "openai_pay_as_you_go"},
                    "name":      {"type": "string",  "example": "OpenAI API — Pay-as-you-go"},
                    "category":  {"type": "string",  "example": "AI API Key"},
                    "provider":  {"type": "string",  "example": "OpenAI"},
                    "plan":      {"type": "string",  "example": "Pay-as-you-go"},
                    "price":     {"type": "number",  "example": 0.01},
                    "currency":  {"type": "string",  "example": "USD"},
                    "quota":     {"type": "string",  "example": "Unlimited (billed per token)"},
                    "rating":    {"type": "number",  "example": 4.8},
                    "downloads": {"type": "integer", "example": 210000},
                },
            },
        },
    },
    {
        "path": "/products/search",
        "method": "GET",
        "summary": "Search top-K products by keyword",
        "description": (
            "Full-text search against product name, description, and tags. "
            "Returns the top-k results ranked by relevance score."
        ),
        "tags": ["Products"],
        "input_params": [
            {
                "name": "q",
                "location": "query",
                "type": "string",
                "required": True,
                "default": None,
                "description": "Search keyword (e.g. 'openai', 'sms', 'voice').",
            },
            {
                "name": "k",
                "location": "query",
                "type": "integer",
                "required": False,
                "default": 3,
                "description": "Maximum number of results to return. Min 1, max 50.",
            },
        ],
        "output_schema": {
            "type": "array",
            "description": "Ordered list of matching products (most relevant first).",
            "items": {"$ref": "#/definitions/ProductSummary"},
        },
    },
    {
        "path": "/products/{product_id}",
        "method": "GET",
        "summary": "Get product details by ID",
        "description": (
            "Fetch the complete details of a single product using its unique ID. "
            "Returns 404 if the product is not found."
        ),
        "tags": ["Products"],
        "input_params": [
            {
                "name": "product_id",
                "location": "path",
                "type": "string",
                "required": True,
                "default": None,
                "description": (
                    "Unique product identifier. "
                    "Examples: 'openai_free', 'claude_scale', 'twilio_payg', "
                    "'elevenlabs_creator', 'supermemory_pro'."
                ),
            },
        ],
        "output_schema": {
            "type": "object",
            "properties": {
                "id":          {"type": "string"},
                "name":        {"type": "string"},
                "category":    {"type": "string"},
                "provider":    {"type": "string"},
                "plan":        {"type": "string"},
                "price":       {"type": "number"},
                "currency":    {"type": "string"},
                "quota":       {"type": "string"},
                "rating":      {"type": "number"},
                "downloads":   {"type": "integer"},
                "description": {"type": "string"},
                "tags":        {"type": "array", "items": {"type": "string"}},
                "created_at":  {"type": "string", "format": "date"},
            },
        },
    },
    # ── Payment routes ──────────────────────────────────────────────────────
    {
        "path": "/payment/initiate",
        "method": "POST",
        "summary": "Initiate a payment for a product",
        "description": (
            "Starts an OTP-based payment session. Debits the user's balance and returns a "
            "session_id plus a 6-digit otp_hint (simulates SMS delivery). "
            "Call POST /payment/verify next to complete the transaction."
        ),
        "tags": ["Payments"],
        "input_params": [
            {
                "name": "product_id",
                "location": "body",
                "type": "string",
                "required": True,
                "default": None,
                "description": "The product ID to purchase (must have price > 0).",
            },
            {
                "name": "user_id",
                "location": "body",
                "type": "string",
                "required": True,
                "default": None,
                "description": "The ID of the user making the purchase. Demo users: user_001, user_002, user_003.",
            },
        ],
        "output_schema": {
            "type": "object",
            "properties": {
                "session_id":   {"type": "string"},
                "product_id":   {"type": "string"},
                "product_name": {"type": "string"},
                "user_id":      {"type": "string"},
                "amount":       {"type": "number"},
                "currency":     {"type": "string"},
                "otp_hint":     {"type": "string", "description": "The OTP (demo only). In production this would be sent via SMS."},
                "message":      {"type": "string"},
            },
        },
    },
    {
        "path": "/payment/verify",
        "method": "POST",
        "summary": "Verify OTP and complete the payment",
        "description": (
            "Validates the OTP for an active payment session. On success credits the company "
            "and returns a receipt. After 3 wrong guesses the session is cancelled and the user is refunded."
        ),
        "tags": ["Payments"],
        "input_params": [
            {
                "name": "session_id",
                "location": "body",
                "type": "string",
                "required": True,
                "default": None,
                "description": "The session_id returned by POST /payment/initiate.",
            },
            {
                "name": "otp",
                "location": "body",
                "type": "string",
                "required": True,
                "default": None,
                "description": "The 6-digit OTP provided by the user.",
            },
        ],
        "output_schema": {
            "type": "object",
            "properties": {
                "session_id":   {"type": "string"},
                "product_id":   {"type": "string"},
                "product_name": {"type": "string"},
                "user_id":      {"type": "string"},
                "company_id":   {"type": "string"},
                "amount":       {"type": "number"},
                "currency":     {"type": "string"},
                "status":       {"type": "string", "example": "SUCCESS"},
                "timestamp":    {"type": "string"},
            },
        },
    },
    {
        "path": "/payment/balance/{user_id}",
        "method": "GET",
        "summary": "Get a user's current balance",
        "description": "Returns the current wallet balance of a user. Demo users: user_001 (Alice ₹500), user_002 (Bob ₹1000), user_003 (Charlie ₹250).",
        "tags": ["Payments"],
        "input_params": [
            {
                "name": "user_id",
                "location": "path",
                "type": "string",
                "required": True,
                "default": None,
                "description": "User ID, e.g. 'user_001'.",
            },
        ],
        "output_schema": {
            "type": "object",
            "properties": {
                "id":       {"type": "string"},
                "name":     {"type": "string"},
                "balance":  {"type": "number"},
                "currency": {"type": "string", "example": "INR"},
            },
        },
    },
    {
        "path": "/payment/balance/company/{company_id}",
        "method": "GET",
        "summary": "Get a company's current balance",
        "description": "Returns the current balance of a company. Demo company: agentpay_inc.",
        "tags": ["Payments"],
        "input_params": [
            {
                "name": "company_id",
                "location": "path",
                "type": "string",
                "required": True,
                "default": None,
                "description": "Company ID, e.g. 'agentpay_inc'.",
            },
        ],
        "output_schema": {
            "type": "object",
            "properties": {
                "id":       {"type": "string"},
                "name":     {"type": "string"},
                "balance":  {"type": "number"},
                "currency": {"type": "string"},
            },
        },
    },
    {
        "path": "/payment/users",
        "method": "GET",
        "summary": "List all users and their balances",
        "description": "Returns every registered user with their current wallet balance.",
        "tags": ["Payments"],
        "input_params": [],
        "output_schema": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id":      {"type": "string"},
                    "name":    {"type": "string"},
                    "balance": {"type": "number"},
                },
            },
        },
    },
    # ── Razorpay routes ─────────────────────────────────────────────────────
    {
        "path": "/razorpay/create-order",
        "method": "POST",
        "summary": "Create a Razorpay order for a product",
        "description": (
            "Creates a real Razorpay payment order for a given product_id. "
            "Returns order_id, amount in paise, currency, Razorpay public key, "
            "and a ready-to-use checkout_url. Give the checkout_url to the user; "
            "opening it in a browser launches the Razorpay payment popup and "
            "handles signature verification automatically."
        ),
        "tags": ["Razorpay"],
        "input_params": [
            {
                "name": "product_id",
                "location": "body",
                "type": "string",
                "required": True,
                "default": None,
                "description": "Product to purchase (must have price > 0). E.g. 'elevenlabs_starter'.",
            },
            {
                "name": "user_id",
                "location": "body",
                "type": "string",
                "required": False,
                "default": None,
                "description": "Optional user ID for audit trail (e.g. 'user_001').",
            },
        ],
        "output_schema": {
            "type": "object",
            "properties": {
                "order_id":     {"type": "string"},
                "amount":       {"type": "integer", "description": "Amount in paise"},
                "currency":     {"type": "string"},
                "key":          {"type": "string", "description": "Razorpay public key"},
                "product_id":   {"type": "string"},
                "product_name": {"type": "string"},
                "checkout_url": {"type": "string", "description": "Open this in a browser to pay"},
            },
        },
    },
    {
        "path": "/razorpay/verify-payment",
        "method": "POST",
        "summary": "Verify Razorpay payment signature",
        "description": (
            "Verifies the HMAC-SHA256 signature returned by Razorpay after a successful "
            "payment. On success, credits agentpay_inc and returns a receipt. "
            "This is called automatically by the checkout page — the agent typically "
            "does NOT need to call this directly."
        ),
        "tags": ["Razorpay"],
        "input_params": [
            {"name": "razorpay_payment_id", "location": "body", "type": "string", "required": True,  "default": None, "description": "Payment ID from Razorpay callback."},
            {"name": "razorpay_order_id",   "location": "body", "type": "string", "required": True,  "default": None, "description": "Order ID from Razorpay callback."},
            {"name": "razorpay_signature",  "location": "body", "type": "string", "required": True,  "default": None, "description": "HMAC-SHA256 signature from Razorpay callback."},
            {"name": "product_id",          "location": "body", "type": "string", "required": False, "default": None, "description": "Product ID to credit company ledger."},
            {"name": "user_id",             "location": "body", "type": "string", "required": False, "default": None, "description": "User ID for audit trail."},
        ],
        "output_schema": {
            "type": "object",
            "properties": {
                "status":              {"type": "string", "example": "SUCCESS"},
                "razorpay_payment_id": {"type": "string"},
                "razorpay_order_id":   {"type": "string"},
                "product_id":          {"type": "string"},
                "product_name":        {"type": "string"},
                "amount_paise":        {"type": "integer"},
                "timestamp":           {"type": "string"},
            },
        },
    },
    {
        "path": "/razorpay/webhook",
        "method": "POST",
        "summary": "Razorpay webhook receiver",
        "description": (
            "Receives Razorpay server-side webhook events (e.g. payment.captured). "
            "Verifies the HMAC signature, records the event in _PAYMENT_EVENTS, "
            "and auto-places the Canteeno order when product_id=canteeno_plain_maggie. "
            "Register this URL in the Razorpay Dashboard > Settings > Webhooks. "
            "Requires ngrok or a public URL in local dev."
        ),
        "tags": ["Razorpay"],
        "input_params": [
            {"name": "x-razorpay-signature", "location": "header", "type": "string", "required": False, "default": None, "description": "HMAC-SHA256 signature from Razorpay."},
        ],
        "output_schema": {"type": "object", "properties": {"status": {"type": "string", "example": "ok"}}},
    },
    {
        "path": "/razorpay/payment-events",
        "method": "GET",
        "summary": "Poll recent payment events (for agent use)",
        "description": (
            "Returns the most recent payment events stored by this server. "
            "Agents should call this after directing the user to the checkout URL "
            "to check if payment succeeded and whether the Canteeno order was placed. "
            "Each event includes payment_id, order_id, product_id, amount_paise, "
            "canteeno_order_status, canteeno_order_id, and timestamp."
        ),
        "tags": ["Razorpay"],
        "input_params": [
            {"name": "limit", "location": "query", "type": "integer", "required": False, "default": 10, "description": "Number of most-recent events to return (max 100)."},
        ],
        "output_schema": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "payment_id":            {"type": "string"},
                    "order_id":              {"type": "string"},
                    "product_id":            {"type": "string"},
                    "amount_paise":          {"type": "integer"},
                    "canteeno_order_status": {"type": "string", "description": "order_placed | failed_<status> | error_<msg>"},
                    "canteeno_order_id":     {"type": "string"},
                    "timestamp":             {"type": "string"},
                },
            },
        },
    },
    {
        "path": "/routes",
        "method": "GET",
        "summary": "Service manifest — all API routes",
        "description": (
            "Returns a machine-readable description of every endpoint exposed by this service: "
            "path, method, input parameters (name, location, type, required, default, description), "
            "and the expected output schema. Use this for service discovery or LLM tool-calling."
        ),
        "tags": ["Meta"],
        "input_params": [],
        "output_schema": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "path":         {"type": "string"},
                    "method":       {"type": "string"},
                    "summary":      {"type": "string"},
                    "description":  {"type": "string"},
                    "tags":         {"type": "array", "items": {"type": "string"}},
                    "input_params": {"type": "array"},
                    "output_schema": {"type": "object"},
                },
            },
        },
    },
]


@app.get(
    "/routes",
    response_model=List[RouteManifest],
    summary="Service manifest — all API routes",
    tags=["Meta"],
)
def get_routes():
    """
    Returns a **machine-readable manifest** of every endpoint this service exposes.

    Each entry includes:
    - `path` — the URL path template
    - `method` — HTTP verb
    - `summary` / `description` — human-readable docs
    - `input_params` — list of query/path params with their **type**, **required** flag, **default**, and **description**
    - `output_schema` — JSON-schema-style description of the response body

    Other services (agents, orchestrators, LLMs) can call this endpoint to discover
    what this API offers without needing out-of-band documentation.
    """
    return _MANIFEST


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
