from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Any, Dict, List, Optional
import uvicorn
import uuid
import random
import datetime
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
# Sample data – replace with a real DB/service in production
# ---------------------------------------------------------------------------

PRODUCTS = [
    # ── OpenAI ──────────────────────────────────────────────────────────────
    {
        "id": "openai_free",
        "name": "OpenAI API — Free Tier",
        "category": "AI API Key",
        "price": 0.00,
        "currency": "USD",
        "description": (
            "Access OpenAI's GPT-4o, GPT-4o-mini, DALL·E 3, and Whisper APIs. "
            "Free tier includes $5 credit for the first 3 months. "
            "Rate limited to 3 RPM and 200 RPD on GPT-4o."
        ),
        "tags": ["openai", "gpt-4o", "llm", "ai", "free", "api-key"],
        "rating": 4.6,
        "downloads": 95000,
        "created_at": "2023-03-01",
        "plan": "Free",
        "quota": "200 requests/day",
        "provider": "OpenAI",
    },
    {
        "id": "openai_pay_as_you_go",
        "name": "OpenAI API — Pay-as-you-go",
        "category": "AI API Key",
        "price": 0.01,
        "currency": "USD",
        "description": (
            "Pay per token with no monthly commitment. "
            "GPT-4o: $2.50/1M input tokens, $10.00/1M output tokens. "
            "GPT-4o-mini: $0.15/1M input tokens, $0.60/1M output tokens. "
            "Includes Embeddings, DALL·E 3, and Whisper access."
        ),
        "tags": ["openai", "gpt-4o", "gpt-4o-mini", "llm", "pay-as-you-go", "api-key"],
        "rating": 4.8,
        "downloads": 210000,
        "created_at": "2023-03-01",
        "plan": "Pay-as-you-go",
        "quota": "Unlimited (billed per token)",
        "provider": "OpenAI",
    },
    {
        "id": "openai_tier2",
        "name": "OpenAI API — Usage Tier 2",
        "category": "AI API Key",
        "price": 50.00,
        "currency": "USD",
        "description": (
            "Unlocked after $50 spend. Higher rate limits: 5,000 RPM on GPT-4o, "
            "30,000 RPM on GPT-4o-mini. Suitable for production workloads. "
            "Access to all OpenAI models including o1, o3-mini, and Realtime API."
        ),
        "tags": ["openai", "gpt-4o", "o1", "o3-mini", "realtime", "production", "api-key"],
        "rating": 4.9,
        "downloads": 87000,
        "created_at": "2024-01-01",
        "plan": "Tier 2",
        "quota": "5,000 RPM (GPT-4o)",
        "provider": "OpenAI",
    },

    # ── Anthropic / Claude ──────────────────────────────────────────────────
    {
        "id": "claude_build",
        "name": "Claude API — Build Plan",
        "category": "AI API Key",
        "price": 0.00,
        "currency": "USD",
        "description": (
            "Get started with Claude 3.5 Haiku and Claude 3.5 Sonnet. "
            "Free tier includes limited monthly usage. "
            "Ideal for prototyping agents, chatbots, and document analysis pipelines."
        ),
        "tags": ["claude", "anthropic", "haiku", "sonnet", "llm", "ai", "free", "api-key"],
        "rating": 4.7,
        "downloads": 78000,
        "created_at": "2023-07-11",
        "plan": "Build (Free)",
        "quota": "Limited (monthly credits)",
        "provider": "Anthropic",
    },
    {
        "id": "claude_scale",
        "name": "Claude API — Scale Plan",
        "category": "AI API Key",
        "price": 0.003,
        "currency": "USD",
        "description": (
            "Full access to Claude 3.5 Sonnet, Claude 3.5 Haiku, and Claude 3 Opus. "
            "Pay per million tokens: Sonnet $3/MTok input, $15/MTok output. "
            "Higher rate limits and priority access to new models."
        ),
        "tags": ["claude", "anthropic", "sonnet", "opus", "haiku", "scale", "api-key"],
        "rating": 4.9,
        "downloads": 54000,
        "created_at": "2024-03-04",
        "plan": "Scale (Pay-as-you-go)",
        "quota": "Unlimited (billed per token)",
        "provider": "Anthropic",
    },

    # ── Supermemory ─────────────────────────────────────────────────────────
    {
        "id": "supermemory_starter",
        "name": "Supermemory API — Starter",
        "category": "Memory API Key",
        "price": 0.00,
        "currency": "USD",
        "description": (
            "Persistent memory layer for AI apps. Add, search, and retrieve memories "
            "across sessions. Starter plan includes 1,000 memories and 10,000 searches/month. "
            "REST API + SDKs for Python and TypeScript."
        ),
        "tags": ["supermemory", "memory", "rag", "ai", "vector", "free", "api-key"],
        "rating": 4.5,
        "downloads": 18000,
        "created_at": "2024-05-01",
        "plan": "Starter (Free)",
        "quota": "1,000 memories / 10,000 searches per month",
        "provider": "Supermemory",
    },
    {
        "id": "supermemory_pro",
        "name": "Supermemory API — Pro",
        "category": "Memory API Key",
        "price": 29.00,
        "currency": "USD",
        "description": (
            "Scale your AI memory layer. 100,000 memories and 1M searches/month. "
            "Supports multi-user spaces, custom metadata, and webhook integrations. "
            "Priority support and 99.9% SLA."
        ),
        "tags": ["supermemory", "memory", "rag", "ai", "vector", "pro", "api-key"],
        "rating": 4.7,
        "downloads": 8200,
        "created_at": "2024-06-15",
        "plan": "Pro",
        "quota": "100,000 memories / 1M searches per month",
        "provider": "Supermemory",
    },

    # ── Twilio ──────────────────────────────────────────────────────────────
    {
        "id": "twilio_free",
        "name": "Twilio API — Trial",
        "category": "Communication API Key",
        "price": 0.00,
        "currency": "USD",
        "description": (
            "Free trial with $15 credit. Send SMS, MMS, and make voice calls. "
            "Trial numbers can only call/text verified numbers. "
            "Access to Programmable SMS, Voice, WhatsApp Business, and Verify APIs."
        ),
        "tags": ["twilio", "sms", "voice", "whatsapp", "communication", "free", "api-key"],
        "rating": 4.6,
        "downloads": 62000,
        "created_at": "2010-01-01",
        "plan": "Trial (Free)",
        "quota": "$15 credit",
        "provider": "Twilio",
    },
    {
        "id": "twilio_payg",
        "name": "Twilio API — Pay-as-you-go",
        "category": "Communication API Key",
        "price": 0.0079,
        "currency": "USD",
        "description": (
            "Full production access. SMS: $0.0079/message (US). "
            "Voice: $0.014/min inbound, $0.022/min outbound. "
            "Phone number: ~$1.15/month. No monthly fee — pay only for what you use. "
            "Includes Programmable SMS, Voice, Verify, Email, and Video."
        ),
        "tags": ["twilio", "sms", "voice", "verify", "email", "video", "pay-as-you-go", "api-key"],
        "rating": 4.8,
        "downloads": 145000,
        "created_at": "2010-01-01",
        "plan": "Pay-as-you-go",
        "quota": "Unlimited (billed per use)",
        "provider": "Twilio",
    },

    # ── ElevenLabs ──────────────────────────────────────────────────────────
    {
        "id": "elevenlabs_free",
        "name": "ElevenLabs API — Free",
        "category": "Voice AI API Key",
        "price": 0.00,
        "currency": "USD",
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
        "price": 5.00,
        "currency": "USD",
        "description": (
            "30,000 characters/month + access to all standard voices and Voice Design. "
            "Create up to 10 custom cloned voices. Commercial usage rights included. "
            "Perfect for indie developers and small-scale apps."
        ),
        "tags": ["elevenlabs", "tts", "voice-clone", "ai", "speech", "starter", "api-key"],
        "rating": 4.8,
        "downloads": 29000,
        "created_at": "2023-01-01",
        "plan": "Starter ($5/mo)",
        "quota": "30,000 characters/month",
        "provider": "ElevenLabs",
    },
    {
        "id": "elevenlabs_creator",
        "name": "ElevenLabs API — Creator",
        "category": "Voice AI API Key",
        "price": 22.00,
        "currency": "USD",
        "description": (
            "100,000 characters/month. Up to 30 custom cloned voices, "
            "Professional Voice Cloning (PVC), and Dubbing Studio access. "
            "Priority API queue and 128 kbps audio quality. Ideal for content creators and SaaS products."
        ),
        "tags": ["elevenlabs", "tts", "voice-clone", "dubbing", "pvc", "creator", "api-key"],
        "rating": 4.9,
        "downloads": 17500,
        "created_at": "2023-06-01",
        "plan": "Creator ($22/mo)",
        "quota": "100,000 characters/month",
        "provider": "ElevenLabs",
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
