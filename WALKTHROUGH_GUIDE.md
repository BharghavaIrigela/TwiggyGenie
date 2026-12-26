# Walkthrough preparation

Run the application yourself and read every relevant function before your interview. Use the official dataset, real MCP client, genuine Gemini results and actual observed failures. Don't claim model runs or manual testing not performed.

## 20-minute suggested demo

1. Show profile, catalogue and request constraints. Mention the six cities, 120 restaurants and 3000 dishes.
2. Ask for a spicy veg meal under ₹300 with no peanuts; inspect tool trace and preview. Change quantity or swap. Show there is no order before approval.
3. Explicitly confirm. Show persistent event-driven status. Explain simulation.
4. Use MCP Inspector or official SDK smoke with fresh token. Demonstrate rejecting fake and replayed confirmations.
5. Explain architecture, policy, transactions, data boundary, and one actual evaluation failure and correction.
6. Discuss observed metrics and limitations.

## Questions and code-specific answers

| Question | Answer |
|---|---|
| Why MCP? | Standard tool discovery and invocation; REST endpoints alone are not MCP. |
| Which transport? | Stateless Streamable HTTP at /mcp via official FastMCP. |
| How is user identity determined? | Token hash lookup in AuthMCP; UID in ContextVar. |
| Can caller pass someone else's UID? | Tool schemas do not accept UID; backend uses request context. |
| Where is auth persisted? | SQLite tokens table, hash and expiry. |
| Password storage? | Salted hashlib.scrypt and constant-time comparison. |
| Fresh judge users? | POST /api/eval/token creates new row and random token. |
| Why no PostgreSQL? | Single service and persistent SQLite simplify deploy; scale needs migration. |
| How is dataset seeded? | Read immutable JSON with IDs keyed at import. |
| Why preserve IDs? | Test contracts refer to official IDs. |
| How many records? | 120 restaurants, 3000 dishes. |
| Why omit descriptions? | Untrusted free text may contain injections; not needed for ordering. |
| Is prompt injection impossible? | No; data minimization plus deterministic policy limits effect. |
| How calculate distance? | Haversine from submitted coordinates or city centroid. |
| ETA formula? | Prep minutes plus max(3, ceil(distance*60/25)). |
| Real traffic? | No, documented approximation. |
| Restaurant hours? | Dataset is_open is authoritative; no invented live schedule. |
| Veg rule? | Only veg_type veg. |
| Jain rule? | Veg plus jain_friendly true. |
| Eggetarian? | Veg or egg only. |
| Allergen aliases? | norm maps known variants, exact metadata plus conservative name checks. |
| Can guarantee no cross contamination? | No, catalogue metadata only. |
| How is budget applied? | Total quantity times price checked centrally against effective ceiling. |
| How are temporary limits applied? | set_constraints only tightens profile and cart limits. |
| Can LLM change price? | No; only dish IDs and quantity accepted. |
| How are quantities changed? | add_to_cart operation set/add/swap; 0 set removes. |
| Why confirmation in code? | Authorization must not depend on model obedience. |
| What does confirmation bind? | UID, cart version/map, total, expiry, consumed state. |
| What after price or cart change? | Mismatch or version increment invalidates. |
| Confirmation validity? | Five minutes, random ID. |
| Duplicate concurrent request? | BEGIN IMMEDIATE plus atomically consume/insert. |
| High value? | Two previews/approval steps; external client must obtain real assent. |
| Can model place? | Not exposed to model; only application approval branch calls place. |
| What if user says no? | Pending cleared and version incremented. |
| Clarification versus action? | Prompt instructs ask for ambiguity; fallback asks for unknown quantity/dish. |
| How multi-turn? | Stored bounded chat history, current cart context and tool updates. |
| Actual Gemini flow? | OpenAI-compatible endpoint, tool schemas from SDK, tool result messages. |
| Model failures? | Display error; no placement without explicit approval. |
| Offline mode? | Clearly labelled deterministic generic parser; never count as model eval. |
| What does SSE display? | Tool starts/ends, final answer, durable order changes. |
| Are internal thoughts shown? | No, observable calls and duration only. |
| Order simulator? | Compute status from durable created timestamp; no process timer dependency. |
| Cancellation? | Only PLACED or ACCEPTED. |
| How group links work? | Random invitation code and authenticated joining; participant items isolated. |
| Group checkout? | Owner imports locked aggregate, validates all profiles, normal preview gate. |
| Group profile change? | Recheck contribution before preview/place, refuse if incompatible. |
| Preference memory? | Recent noncancelled order hints, delivered preferences endpoint. |
| What is official eval? | Run all 40 through HTTP with fresh profiles, confirm when expected. |
| Why 36/40? | Actual offline result; requested Pune biryanis absent and two dessert cases have no compliant results. |
| What would improve? | Genuine model eval, semantic review, deploy, browser tests, PostgreSQL for scaling. |
| How measure cost? | Model token usage times configured verified per-million rates; no fabricated billing. |
| What tests verified? | 15 regression methods, 168 profile subcases, actual MCP client. |
| Why no hidden-test claim? | Hidden tests not available. |
| How deploy? | Docker on public HTTPS host, persistent volume, private Gemini env vars. |
| Why not guarantee perfect? | Need real live-model, host and hidden evaluation; state constraints and evidence honestly. |
