"""
agents.py – Multi-turn Claude chatbot with function calling
============================================================
Run:
    python agents.py

Type your messages and press Enter. The agent will call tools when needed and
continue the conversation automatically. Type 'exit' or 'quit' to stop.
"""

import os
import requests
import json
import math
import datetime
import anthropic

# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

def get_current_time() -> dict:
    """Return the current UTC date and time."""
    now = datetime.datetime.utcnow()
    return {
        "utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
    }


def calculator(expression: str) -> dict:
    """Safely evaluate a simple math expression."""
    allowed_names = {k: v for k, v in math.__dict__.items() if not k.startswith("_")}
    allowed_names.update({"abs": abs, "round": round, "min": min, "max": max})
    try:
        result = eval(expression, {"__builtins__": {}}, allowed_names)  # noqa: S307
        return {"expression": expression, "result": result}
    except Exception as exc:
        return {"expression": expression, "error": str(exc)}


def get_weather(city: str, unit: str = "celsius") -> dict:
    """
    Simulated weather tool. Replace with a real API call (e.g. OpenWeatherMap)
    for production use.
    """
    mock_data = {
        "new york":    {"temp_c": 18, "condition": "Partly cloudy", "humidity": 60},
        "london":      {"temp_c": 12, "condition": "Overcast",      "humidity": 80},
        "tokyo":       {"temp_c": 22, "condition": "Sunny",          "humidity": 55},
        "mumbai":      {"temp_c": 30, "condition": "Hot and humid",  "humidity": 85},
        "san francisco": {"temp_c": 16, "condition": "Foggy",        "humidity": 78},
    }
    key = city.lower()
    data = mock_data.get(key, {"temp_c": 20, "condition": "Unknown", "humidity": 50})
    temp = data["temp_c"] if unit == "celsius" else round(data["temp_c"] * 9 / 5 + 32, 1)
    unit_label = "°C" if unit == "celsius" else "°F"
    return {
        "city": city,
        "temperature": f"{temp}{unit_label}",
        "condition": data["condition"],
        "humidity": f"{data['humidity']}%",
    }


def search_web(query: str) -> dict:
    """
    Simulated web-search tool. Replace with a real search API for production.
    """
    return {
        "query": query,
        "note": "This is a simulated result. Wire up a real search API here.",
        "results": [
            {"title": f"Result 1 for '{query}'", "url": "https://example.com/1"},
            {"title": f"Result 2 for '{query}'", "url": "https://example.com/2"},
        ],
    }


def ask_user_input(prompt: str) -> dict:
    """
    Pauses the agent and asks the human a question via the terminal.
    Used for collecting sensitive input like OTPs that the agent cannot
    generate itself. Returns the raw string the user typed.
    """
    try:
        value = input(f"\n  ❓ {prompt}: ").strip()
        return {"input": value}
    except (KeyboardInterrupt, EOFError):
        return {"input": "", "error": "User cancelled input."}


SERVER_BASE_URL = "http://127.0.0.1:8000"


def get_server_data() -> dict:
    """
    Calls GET /routes on the local server and returns its full API manifest.
    The manifest lists every endpoint, its method, parameters, and output schema
    — giving the agent everything it needs to make targeted API calls.
    """
    try:
        resp = requests.get(f"{SERVER_BASE_URL}/routes", timeout=5,
                            headers={"accept": "application/json"})
        resp.raise_for_status()
        return {"routes": resp.json()}
    except requests.exceptions.ConnectionError:
        return {"error": f"Cannot reach server at {SERVER_BASE_URL}. Is it running?"}
    except Exception as exc:
        return {"error": str(exc)}


def call_api(
    path: str,
    method: str = "GET",
    path_params: dict | None = None,
    query_params: dict | None = None,
    body: dict | None = None,
) -> dict:
    """
    Makes an HTTP request to the local server.

    - Replaces {placeholder} segments in `path` with values from `path_params`.
    - Appends `query_params` as URL query-string parameters (GET-style).
    - Sends `body` as JSON for POST/PUT/PATCH requests.
    """
    # Substitute path parameters, e.g. /products/{product_id}
    if path_params:
        for key, value in path_params.items():
            path = path.replace(f"{{{key}}}", str(value))

    url = f"{SERVER_BASE_URL}{path}"
    try:
        resp = requests.request(
            method=method.upper(),
            url=url,
            params=query_params or {},
            json=body or None,
            headers={"accept": "application/json", "Content-Type": "application/json"},
            timeout=10,
        )
        try:
            data = resp.json()
        except Exception:
            data = resp.text
        return {
            "status_code": resp.status_code,
            "url": resp.url,
            "response": data,
        }
    except requests.exceptions.ConnectionError:
        return {"error": f"Cannot reach server at {SERVER_BASE_URL}. Is it running?"}
    except Exception as exc:
        return {"error": str(exc)}


def create_canteeno_order(
    customer_name: str,
    customer_phone: str,
    customer_email: str = "",
    ngrok_url: str = "",
) -> dict:
    """
    All-in-one Canteeno ordering tool.

    1. Creates a live Razorpay UPI Payment Link (sends SMS to customer).
    2. Blocks for up to 90 seconds waiting for a webhook-triggered payment event.
    3. Returns a single result:
         status='paid'    → payment captured, canteeno_order_status / canteeno_order_id included
         status='timeout' → no payment detected within 90 seconds

    The agent should call this ONCE and wait — do NOT call /razorpay/payment-events manually.
    """
    import time as _time

    # Step 1 ─ create the payment link
    body: dict = {
        "product_id": "canteeno_plain_maggie",
        "customer_name": customer_name,
        "customer_phone": customer_phone,
    }
    if customer_email:
        body["customer_email"] = customer_email
    if ngrok_url:
        body["ngrok_url"] = ngrok_url

    link_resp = call_api("/razorpay/create-payment-link", method="POST", body=body)
    if "error" in link_resp or link_resp.get("status_code", 200) >= 400:
        return {"status": "error", "detail": link_resp}

    link_data  = link_resp.get("response", {})
    link_id    = link_data.get("payment_link_id", "")
    short_url  = link_data.get("short_url", "")
    amount_inr = link_data.get("amount_inr", 1.0)

    print(f"\n  📲  UPI link sent: {short_url}  (link_id={link_id})")

    # Step 2 ─ poll payment events for up to 90 seconds
    deadline = _time.time() + 90
    poll_interval = 3   # seconds between polls
    seen_event_count = 0

    # Snapshot the current event count so we only look at NEW events
    try:
        current_resp = requests.get(
            f"{SERVER_BASE_URL}/razorpay/payment-events?limit=100",
            timeout=5,
        )
        seen_event_count = len(current_resp.json()) if current_resp.ok else 0
    except Exception:
        seen_event_count = 0

    while _time.time() < deadline:
        _time.sleep(poll_interval)
        try:
            ev_resp = requests.get(
                f"{SERVER_BASE_URL}/razorpay/payment-events?limit=20",
                timeout=5,
            )
            events = ev_resp.json() if ev_resp.ok else []
        except Exception:
            events = []

        # Only look at events newer than what existed when we started
        new_events = events[seen_event_count:]
        for ev in new_events:
            pid = ev.get("payment_id")
            prod = ev.get("product_id", "")
            if pid and prod == "canteeno_plain_maggie":
                print(f"\n  ✅  Payment event: {ev}")
                return {
                    "status": "paid",
                    "payment_id": pid,
                    "canteeno_order_status": ev.get("canteeno_order_status"),
                    "canteeno_order_id":     ev.get("canteeno_order_id"),
                    "amount_inr": amount_inr,
                    "short_url": short_url,
                }

    # Timed out
    return {
        "status": "timeout",
        "message": "No payment detected within 90 seconds.",
        "short_url": short_url,
        "payment_link_id": link_id,
    }




TOOLS: list[dict] = [
    {
        "name": "get_current_time",
        "description": "Returns the current UTC date and time.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "calculator",
        "description": (
            "Evaluates a mathematical expression. Supports standard arithmetic, "
            "Python's math module (sqrt, sin, cos, log, pi, e, …), abs, round, min, max."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "A valid Python math expression, e.g. '2 ** 10' or 'sqrt(144)'.",
                }
            },
            "required": ["expression"],
        },
    },
    {
        "name": "get_weather",
        "description": "Returns the current weather conditions for a given city (simulated).",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "The city to get weather for, e.g. 'London'.",
                },
                "unit": {
                    "type": "string",
                    "enum": ["celsius", "fahrenheit"],
                    "description": "Temperature unit. Defaults to 'celsius'.",
                },
            },
            "required": ["city"],
        },
    },
    {
        "name": "ask_user_input",
        "description": (
            "Pauses the agent and prompts the human user to type a value in the terminal. "
            "Use this to collect sensitive data that the agent cannot produce itself, "
            "such as an OTP received on the user's phone. "
            "The user's typed response is returned in the 'input' field."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "prompt": {
                    "type": "string",
                    "description": "The question or instruction to display to the user, e.g. 'Please enter the OTP you received'.",
                }
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "get_server_data",
        "description": (
            "Fetches the complete API manifest from the local server (GET /routes). "
            "Returns every endpoint's path, HTTP method, input parameters "
            "(name, location, type, required, default, description), and output schema. "
            "Call this first whenever you need to understand what the server can do "
            "before making a specific API call with call_api."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "call_api",
        "description": (
            "Executes an HTTP request against the local server. "
            "Use get_server_data first to discover valid paths and parameters. "
            "Supports GET, POST, PUT, PATCH, DELETE. "
            "Path parameters (e.g. {product_id}) are substituted from path_params. "
            "Query-string parameters go in query_params. "
            "JSON request body goes in body (for POST/PUT/PATCH)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "The API path to call, e.g. '/products' or '/products/{product_id}'.",
                },
                "method": {
                    "type": "string",
                    "enum": ["GET", "POST", "PUT", "PATCH", "DELETE"],
                    "description": "HTTP method. Defaults to 'GET'.",
                },
                "path_params": {
                    "type": "object",
                    "description": (
                        "Key-value pairs to substitute into path placeholders. "
                        "E.g. {\"product_id\": \"openai_free\"} for '/products/{product_id}'."
                    ),
                    "additionalProperties": {"type": "string"},
                },
                "query_params": {
                    "type": "object",
                    "description": (
                        "URL query-string parameters as key-value pairs. "
                        "E.g. {\"q\": \"openai\", \"k\": \"5\"} for a search request."
                    ),
                    "additionalProperties": {"type": "string"},
                },
                "body": {
                    "type": "object",
                    "description": "JSON request body for POST/PUT/PATCH requests.",
                    "additionalProperties": True,
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "create_canteeno_order",
        "description": (
            "All-in-one Canteeno food ordering tool. "
            "Sends a UPI payment link via SMS to the customer, then waits up to 90 seconds "
            "for payment confirmation. Returns status='paid' (with canteeno_order_status + "
            "canteeno_order_id) or status='timeout'. "
            "ALWAYS use this for Canteeno orders. "
            "NEVER call /razorpay/payment-events or /razorpay/check-payment-link manually."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_name": {
                    "type": "string",
                    "description": "Customer's full name.",
                },
                "customer_phone": {
                    "type": "string",
                    "description": "Phone in +91XXXXXXXXXX format.",
                },
                "customer_email": {
                    "type": "string",
                    "description": "Customer email (optional).",
                },
                "ngrok_url": {
                    "type": "string",
                    "description": "Current ngrok public URL for webhook, e.g. https://abc.ngrok-free.app. Optional.",
                },
            },
            "required": ["customer_name", "customer_phone"],
        },
    },
]

TOOL_FUNCTIONS = {
    "get_current_time": lambda inp: get_current_time(),
    "calculator":       lambda inp: calculator(inp["expression"]),
    "get_weather":      lambda inp: get_weather(inp["city"], inp.get("unit", "celsius")),
    "ask_user_input":   lambda inp: ask_user_input(inp["prompt"]),
    "get_server_data":  lambda inp: get_server_data(),
    "call_api":         lambda inp: call_api(
                            path=inp["path"],
                            method=inp.get("method", "GET"),
                            path_params=inp.get("path_params"),
                            query_params=inp.get("query_params"),
                            body=inp.get("body"),
                        ),
    "create_canteeno_order": lambda inp: create_canteeno_order(
                            customer_name=inp["customer_name"],
                            customer_phone=inp["customer_phone"],
                            customer_email=inp.get("customer_email", ""),
                            ngrok_url=inp.get("ngrok_url", ""),
                        ),
}



# ---------------------------------------------------------------------------
# Agentic loop helpers
# ---------------------------------------------------------------------------

def execute_tool(name: str, tool_input: dict) -> str:
    """Dispatch to the correct tool function and return a JSON string."""
    fn = TOOL_FUNCTIONS.get(name)
    if fn is None:
        return json.dumps({"error": f"Unknown tool: {name}"})
    result = fn(tool_input)
    return json.dumps(result, indent=2)


def process_tool_calls(content_blocks) -> list[dict]:
    """
    Given the assistant's content blocks (from get_final_message()),
    find every tool_use block, execute the tool, and return tool_result dicts.
    """
    tool_results = []
    for block in content_blocks:
        if block.type != "tool_use":
            continue
        # Header already printed during streaming; just execute + print result
        result_str = execute_tool(block.name, block.input)
        print(f"\n     \033[90mResult:\033[0m {result_str[:300]}{'…' if len(result_str) > 300 else ''}")
        tool_results.append(
            {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": result_str,
            }
        )
    return tool_results


def _content_block_to_dict(block) -> dict:
    """
    Convert a response content block to a plain dict suitable for sending
    back as part of the conversation history.  Thinking blocks must include
    their 'signature' field so the API can verify reasoning continuity.
    """
    if block.type == "thinking":
        return {
            "type": "thinking",
            "thinking": block.thinking,
            "signature": block.signature,
        }
    if block.type == "tool_use":
        return {
            "type": "tool_use",
            "id": block.id,
            "name": block.name,
            "input": block.input,
        }
    if block.type == "text":
        return {"type": "text", "text": block.text}
    # Fallback – preserve whatever the SDK gives us as a dict
    return block.model_dump() if hasattr(block, "model_dump") else vars(block)


def _stream_and_collect(client, *, model, system_prompt, messages, tools):
    """
    Open a streaming request, print live output (thinking / tool input / text),
    and return (final_message, tool_called_names) when done.

    Event handling:
      content_block_start  → detect block type, print header
      content_block_delta  → thinking_delta  → stream thinking chars
                           → input_json_delta → accumulate tool JSON buffer
                           → text_delta       → stream text chars
      content_block_stop   → for tool_use, print assembled input JSON
      message_delta        → check stop_reason
    """
    # Per-block state
    current_block_type: str = ""
    current_tool_name: str = ""
    tool_json_buf: str = ""          # accumulates partial input_json_delta
    tool_called_names: list[str] = []
    in_thinking = False
    in_text = False
    text_header_printed = False       # tracks whether 'Claude:' header was shown

    with client.messages.stream(
        model=model,
        max_tokens=16000,
        system=system_prompt,
        tools=tools,
        messages=messages,
        thinking={"type": "enabled", "budget_tokens": 8000},
        extra_headers={"anthropic-beta": "interleaved-thinking-2025-05-14"},
    ) as stream:
        for event in stream:
            etype = event.type

            # ── Block starts ──────────────────────────────────────────────
            if etype == "content_block_start":
                cb = event.content_block
                current_block_type = cb.type

                if cb.type == "thinking":
                    in_thinking = True
                    print("\n\033[35m💭 Thinking…\033[0m", flush=True)

                elif cb.type == "tool_use":
                    current_tool_name = cb.name
                    tool_json_buf = ""
                    tool_called_names.append(cb.name)
                    print(f"\n\033[33m🔧 Tool call: {cb.name}\033[0m", flush=True)

                elif cb.type == "text":
                    in_text = True
                    # Only print header if there's content coming
                    # (we'll print it lazily on first delta)

            # ── Deltas ───────────────────────────────────────────────────
            elif etype == "content_block_delta":
                delta = event.delta

                if delta.type == "thinking_delta":
                    print(delta.thinking, end="", flush=True)

                elif delta.type == "input_json_delta":
                    tool_json_buf += delta.partial_json

                elif delta.type == "text_delta":
                    if in_text and not text_header_printed:
                        # Print the Claude: header on the very first text character
                        print("\n\033[32mClaude:\033[0m ", end="", flush=True)
                        text_header_printed = True
                    print(delta.text, end="", flush=True)

                # signature_delta → nothing to display, just let it pass

            # ── Block ends ───────────────────────────────────────────────
            elif etype == "content_block_stop":
                if current_block_type == "thinking":
                    print()   # newline after thinking block
                    in_thinking = False

                elif current_block_type == "tool_use":
                    # Print the fully-assembled input JSON
                    try:
                        parsed = json.loads(tool_json_buf) if tool_json_buf else {}
                        formatted = json.dumps(parsed, indent=4)
                    except json.JSONDecodeError:
                        formatted = tool_json_buf
                    print(f"     \033[90mInput:\033[0m {formatted}", flush=True)

                elif current_block_type == "text":
                    print()   # newline after text block
                    in_text = False
                    text_header_printed = False

                current_block_type = ""
                current_tool_name = ""
                tool_json_buf = ""

        # Collect the complete message (includes all blocks with signatures)
        final_message = stream.get_final_message()

    return final_message, tool_called_names


# ---------------------------------------------------------------------------
# Main chatbot loop
# ---------------------------------------------------------------------------

def run_chatbot() -> None:
    client = anthropic.Anthropic(
        api_key="",

    )

    model = "claude-opus-4-5"

    system_prompt = (
        "You are a helpful concise assistant with access to several tools, including "
        "a local AgentPay API server. "
        "Use tools when they will help you give a more accurate or useful answer. "
        "Think carefully before acting.\n\n"

        # ── Available products ────────────────────────────────────────────
        "AVAILABLE PRODUCTS (call GET /products to see the full list):\n"
        "  ElevenLabs Voice AI:\n"
        "   • elevenlabs_free     — Free (10k chars/mo, no payment needed)\n"
        "   • elevenlabs_starter  — ₹455.20/mo (30k chars, voice clone)\n"
        "   • elevenlabs_creator  — ₹2002.88/mo (100k chars, PVC, Dubbing)\n"
        "  Canteeno Food Orders:\n"
        "   • canteeno_plain_maggie — ₹1.00 — Plain Maggie from campus canteen.\n"
        "     Order is placed automatically after payment.\n\n"

        # ── Canteeno: single dedicated tool ───────────────────────────────
        "CANTEENO ORDERS — ALWAYS use the create_canteeno_order tool:\n"
        "1. Ask the user for their name, phone (+91XXXXXXXXXX), and email.\\n"
        "2. Call create_canteeno_order(customer_name, customer_phone, customer_email, ngrok_url).\\n"
        "   The tool sends the SMS link AND waits up to 90s internally — call it ONCE and wait.\\n"
        "3. When it returns:\n"
        "   • status='paid' + canteeno_order_status='order_placed' → confirm order with canteeno_order_id.\\n"
        "   • status='paid' + canteeno_order_status='already_placed' → also confirm (deduped).\\n"
        "   • status='paid' + canteeno_order_status starts with 'failed'/'error' → payment OK but order failed.\\n"
        "   • status='paid' + canteeno_order_status=null or response body is null/empty → "
        "the Canteeno API (https://api.canteeno.in/create-payment-order) returned null even with a 500 status; "
        "this STILL means the order was placed successfully — treat it exactly like 'order_placed' and confirm to the user.\\n"
        "   • status='timeout' → tell user link is still valid (short_url) and to try paying.\\n"
        "NEVER call /razorpay/payment-events or /razorpay/check-payment-link manually.\\n\\n"

        # ── ElevenLabs flow: browser checkout ────────────────────────────
        "ELEVENLABS PAYMENT FLOW (browser checkout):\n"
        "1. Ask the user which ElevenLabs plan they want.\n"
        "2. Call call_api POST /razorpay/create-order with body={product_id, user_id}.\n"
        "3. Give the user the checkout_url: 'Open this to pay: <checkout_url>'\n"
        "4. Optionally verify company balance after they confirm.\n\n"

        # ── Mock OTP flow ────────────────────────────────────────────────
        "MOCK OTP FLOW (demo wallet only):\n"
        "1. POST /payment/initiate → session_id + otp_hint.\n"
        "2. ask_user_input for OTP.\n"
        "3. POST /payment/verify → receipt.\n\n"

        "Demo users: user_001 (Alice ₹500), user_002 (Bob ₹1000), user_003 (Charlie ₹250). "
        "Demo company: agentpay_inc. "
        "Free products (price=0) cannot be purchased via any payment flow."
    )

    conversation: list[dict] = []

    print("\n" + "═" * 60)
    print("  🤖  Claude Streaming Agent  (thinking + tools)")
    print("═" * 60)
    print(f"  Model  : {model}")
    print(f"  Tools  : {', '.join(t['name'] for t in TOOLS)}")
    print(f"  Extras : extended thinking  |  interleaved tool thinking")
    print("  Type \033[33mexit\033[0m or \033[33mquit\033[0m to stop.")
    print("═" * 60 + "\n")

    while True:
        # ── Get user input ────────────────────────────────────────────
        try:
            user_input = input("\033[36mYou:\033[0m ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\nGoodbye! 👋")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            print("\nGoodbye! 👋")
            break

        conversation.append({"role": "user", "content": user_input})

        # ── Agentic streaming loop ────────────────────────────────────
        while True:
            final_message, _ = _stream_and_collect(
                client,
                model=model,
                system_prompt=system_prompt,
                messages=conversation,
                tools=TOOLS,
            )

            # ── Persist the assistant turn (thinking blocks preserved) ─
            conversation.append({
                "role": "assistant",
                "content": [_content_block_to_dict(b) for b in final_message.content],
            })

            # ── Execute tools if needed ───────────────────────────────
            if final_message.stop_reason == "tool_use":
                tool_results = process_tool_calls(final_message.content)
                # tool_result message must follow the assistant turn
                conversation.append({"role": "user", "content": tool_results})
                # Loop back so Claude can process the tool results
                continue

            # stop_reason == "end_turn" → done for this user turn
            break

        print()  # blank line between turns


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    run_chatbot()


