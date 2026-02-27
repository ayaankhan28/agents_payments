# AgentPay V0: Autonomous Payment Infrastructure for AI Agents

## The Problem

AI agents can recommend products, answer questions, and automate workflows—but they can't complete transactions. When an agent identifies a purchase opportunity, it still hands off to a human for checkout. This breaks the autonomous experience and limits what agents can accomplish.

## The Solution

**AgentPay** is an agent-native payment infrastructure that enables AI agents to discover, purchase, and pay for digital products autonomously through a secure API layer.

## V0 Architecture

Our initial implementation demonstrates the core autonomous payment loop using a **pre-funded wallet model** with OTP-based transaction verification.

### Technical Stack

- **Backend**: FastAPI with Python
- **Agent Framework**: Claude Opus 4.5 with function calling
- **Database**: SQLite for wallet ledgers
- **Payment Flow**: OTP-based verification (simulating real PSP flows)

### Core Components

**1. Product Catalog API**

Digital products (API keys, subscriptions, services) are exposed through structured endpoints:
- `/products` - Browse all products with filtering and sorting
- `/products/search` - Semantic search by keyword
- `/products/{product_id}` - Full product details

**2. Service Discovery (V0 - Temporary)**

Currently, agents call `GET /routes` to receive a machine-readable manifest of all available endpoints. **This is a temporary implementation for rapid prototyping.** In production, this entire API traversal approach will be replaced by MCP (Model Context Protocol) servers that provide standardized, context-rich interfaces.

**3. Autonomous Payment Flow**

The agent executes a complete purchase without human intervention:

```
1. Agent discovers products via catalog API
2. Initiates payment: POST /payment/initiate
   → Returns session_id + OTP (simulated SMS)
3. Agent prompts user for OTP (human-in-the-loop for security)
4. Verifies payment: POST /payment/verify
   → Completes transaction, credits merchant
5. Agent receives receipt and continues task
```

**4. Wallet System**

Pre-funded user wallets enable instant debits without payment gateway latency:
- Users: `user_001` (Alice ₹500), `user_002` (Bob ₹1000), `user_003` (Charlie ₹250)
- Company: `agentpay_inc` (receives merchant payments)
- Real-time balance tracking with atomic debit/credit operations

### Agent Integration (V0)

The agent currently uses two custom tools to interact with the payment system:

**`get_server_data`** - Fetches complete API manifest (temporary, will be replaced by MCP resources)

**`call_api`** - Executes HTTP requests with path params, query params, and request body (temporary, will be replaced by MCP tools)

Example agent flow:
```python
# 1. Discover available APIs
agent.call_tool("get_server_data")

# 2. Search for products
agent.call_tool("call_api", {
  "path": "/products/search",
  "query_params": {"q": "openai", "k": 3}
})

# 3. Initiate payment
agent.call_tool("call_api", {
  "path": "/payment/initiate",
  "method": "POST",
  "body": {"product_id": "openai_pay_as_you_go", "user_id": "user_001"}
})

# 4. Ask user for OTP
otp = agent.call_tool("ask_user_input", {"prompt": "Enter OTP"})

# 5. Complete payment
agent.call_tool("call_api", {
  "path": "/payment/verify",
  "method": "POST",
  "body": {"session_id": session_id, "otp": otp}
})
```

## What V0 Demonstrates

✅ **Agent autonomy** - End-to-end purchase flow without manual checkout  
✅ **Security** - OTP verification maintains human oversight for sensitive operations  
✅ **Real transactions** - Actual wallet debits/credits with receipt generation  
✅ **Payment flow validation** - Proves the core transaction loop works  
✅ **Extended thinking** - Claude's reasoning process visible during tool execution

**Note**: The current API traversal mechanism (`get_server_data` + `call_api`) is intentionally simple for V0. It validates that agents *can* execute autonomous payments. The production MCP architecture will provide a cleaner, standardized interface.

## Migration Plan: From Custom API to MCP Architecture

### V0 (Current - Temporary Implementation)

**What we built for rapid prototyping:**
- Custom REST API server (`main.py`) with product and payment endpoints
- Generic agent tools: `get_server_data` (fetches `/routes` manifest) and `call_api` (makes HTTP requests)
- Agent manually traverses API by reading endpoint schemas and constructing requests

**Why this is temporary:**
This approach requires the agent to understand HTTP, parse JSON schemas, and construct requests dynamically. It works for demos but doesn't scale—every agent framework would need similar custom tooling.

### Production (MCP-based)

**What we're migrating to:**

Instead of custom API traversal, we'll provide **MCP servers** that expose payment capabilities as standardized tools and resources:

**MCP Server: AgentPay Payment**
- **Tools**: `search_products`, `initiate_payment`, `verify_payment`, `check_balance`
- **Resources**: `product_catalog`, `user_wallet`, `transaction_history`
- **Prompts**: Pre-configured payment workflows (e.g., "purchase_with_approval")

**MCP Server: AgentPay Merchant**
- **Tools**: `register_product`, `update_pricing`, `view_sales`
- **Resources**: `merchant_dashboard`, `settlement_ledger`

**Why MCP?**

1. **Universal Protocol**: MCP is an open standard (introduced by Anthropic, Nov 2024) that works with Claude, GPT, and any MCP-compatible agent—no custom tool development per framework.

2. **Richer Context**: Instead of agents parsing raw API responses, MCP servers provide semantic context. The `product_catalog` resource includes not just data but metadata about product relationships, pricing tiers, and merchant reputation.

3. **Composability**: Multiple MCP servers can work together. An agent could use:
   - `AgentPay Payment` (our server) for transactions
   - `AgentPay Merchant` (our server) for product discovery
   - `Stripe MCP` (third-party) for external payment processing
   - `Compliance MCP` (third-party) for KYC/AML checks

4. **Security & Control**: MCP supports OAuth, scoped permissions, and audit logging natively—no need to build custom auth layers.

5. **Developer Experience**: Merchants integrate once by exposing an MCP server; agents gain instant access without API documentation or SDK wrappers.




**Test Flow**:
```
You: Buy the OpenAI pay-as-you-go API key for user_001

Agent: [Discovers products, finds match, initiates payment]
       Please enter the OTP: ______

You: [Enter OTP from server logs]

Agent: ✅ Payment successful! Receipt:
       - Product: OpenAI API — Pay-as-you-go
       - Amount: $0.01
       - Status: SUCCESS
```

## What's Next

**Immediate (V1)**:
- Replace custom API tools with **AgentPay MCP server**
- Integration with real payment gateways (Razorpay/Stripe test mode)
- OAuth-based agent authentication via MCP

**Near-term (V2)**:
- Merchant MCP SDK for product listing
- Spending policies and approval workflows
- Transaction history as MCP resources

**Long-term (Vision)**:
- MCP marketplace for agent-native commerce
- Cross-platform payment orchestration
- Multi-agent coordination for complex purchases

---

**Built with**: FastAPI, Claude Opus 4.5, SQLite  
**Demo**: Terminal-based autonomous agent with real wallet transactions  
**Status**: V0 - Proof of concept demonstrating core autonomous payment loop
