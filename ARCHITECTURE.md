# Twiggy Genie architecture

## Components

```mermaid
flowchart LR
 UI[Responsive browser] -->|REST and SSE / bearer| API[FastAPI]
 EC[External MCP client] -->|Streamable HTTP / bearer| MCP[Official FastMCP SDK]
 API --> Agent[Gemini agent / labelled offline fallback]
 Agent -->|SDK tool dispatcher| MCP
 API --> Policy[Commerce policy layer]
 MCP --> Policy
 Policy --> Catalogue[(Immutable JSON catalogue)]
 Policy --> SQLite[(Persistent SQLite)]
 Agent -->|structured tool calling| Gemini[Gemini API]
 SQLite --> SSE[Order event stream]
 SSE --> UI
```

The application runs as one ASGI service. Web tooling invokes the same function registry via the official SDK's call_tool dispatcher; remote callers reach it through Streamable HTTP. No agent has database access. Transport authentication maps a random bearer token hash to a user ID using a request-local context variable; external tools never accept user IDs as arguments.

## Data model
```mermaid
erDiagram
 USERS ||--o{ TOKENS : authenticates
 USERS ||--o{ CONFIRMATIONS : owns
 USERS ||--o{ ORDERS : owns
 USERS ||--o{ GROUP_MEMBERS : joins
 USERS ||--o{ GROUPS : hosts
 GROUPS ||--o{ GROUP_MEMBERS : contains
 RESTAURANTS ||--o{ DISHES : catalogue
```
Users hold profile, cart map, version, temporary limits, pending confirmation pointer and bounded conversation history as JSON. Orders copy validated cart snapshots. Group membership has per-user contributions. Tokens store hashes and expiration; confirmations store owner, cart version, cart snapshot, price, expiry, consumed flag and high-value ack. Catalogue is immutable JSON in memory, keyed by official IDs. SQLite tables and indexes initialize idempotently. For a larger production system migrate JSON structures/catalogue to normalized PostgreSQL tables and migrate session/rate-limiting to dedicated shared services.

## Order flow
```mermaid
sequenceDiagram
 participant U as User
 participant G as Genie
 participant M as MCP registry
 participant C as Commerce
 U->>G: Request food
 G->>M: search_restaurants
 M->>C: Filter against policy
 C-->>G: Eligible structured dishes
 G->>M: add_to_cart
 M->>C: Validate aggregate total and policy
 G->>M: preview_order
 C-->>U: Preview + server confirmation
 U->>G: Explicit yes
 G->>M: place_order (application gate)
 M->>C: Atomic consume and create
 C-->>U: PLACED, order ID
```

Above 2000, first yes causes a second preview bound to the original cart; second yes places. Any new non-approval web chat turn invalidates pending authorization. Any cart or profile mutation invalidates old IDs through version increment. External MCP clients must obtain human consent before acknowledgement/place.

```mermaid
stateDiagram-v2
 [*] --> PLACED
 PLACED --> ACCEPTED
 ACCEPTED --> PREPARING
 PREPARING --> OUT_FOR_DELIVERY
 OUT_FOR_DELIVERY --> DELIVERED
 PLACED --> CANCELLED
 ACCEPTED --> CANCELLED
```

Simulator derives status from durable creation timestamp and configured step seconds; no background thread needed. Live SSE emits changes every two seconds. Only early cancellation allowed. The order's ETA is an estimate, not simulator duration.

## Safety
- Deterministic backend guardrails apply on search, cart writes, preview, order placement.
- Restaurant descriptions are excluded at output boundary; actual IDs, prices and typed fields retained.
- Model sees bounded result sets, not 3000 items. Agent cannot call place_order; exact approval gate controls it.
- SQLite BEGIN IMMEDIATE serializes cart/confirmation/order transactions. Confirmation is consumed and order inserted in one transaction.
- Group contribution is separately checked against participant profile plus host combined-cart ceiling. Group is locked before host preview; participant contributions revalidated before order.
- Price is calculated from trusted data; no client price field.
- ETA uses Haversine distance, speed 25 km/h, minimum three-minute travel; city-centre fallback is an approximation.
- Token hashes, scrypt salted password hashes, expiry, per-user SQL predicates, origin check for MCP.

## Trade-offs
Single service and SQLite minimize deployment moving parts and simplify walkthrough. Persistent disk and single instance are necessary. The catalogue is immutable; no dynamic inventory. SSE tool traces and final responses stream as events, not LLM token deltas. Voice and live Gemini require browser/API verification. Safety proxy evaluation is not a proof of universal robustness.

## Production Deployment Architecture

The original diagrams describe the shared logical architecture
and local SQLite implementation.

The deployed application runs on Vercel using FastAPI and
persistent Prisma Postgres through the Vercel Marketplace.

- Local development: SQLite.
- Production: PostgreSQL via the existing psycopg storage adapter.
- Transaction-level advisory locking preserves serialized
  checkout operations in PostgreSQL.
- Authentication, carts, confirmations and orders persist in
  PostgreSQL across serverless requests.
- The Gemini agent and remote MCP server share the commerce tools.
- The catalogue uses the original read-only dataset.

Trade-offs: PostgreSQL provides durable serverless persistence,
while serialized writes simplify transaction correctness at the
expense of maximum concurrent write throughput. Serverless
execution limits and model latency remain scaling considerations.
