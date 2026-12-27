# Twiggy Genie

A catalogue-backed simulated food-delivery web application, authenticated remote MCP server and Gemini tool-calling assistant for India AI Open Round 2. Every commerce mutation is checked by the same server-side policy layer. No actual payments or deliveries.

## Quick start (Windows PowerShell)

From the extracted TwiggyGenie directory, use Python 3.12 (recommended).

```powershell
py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
python -m uvicorn twiggy.main:app --host 127.0.0.1 --port 8000
```

Enter your own Gemini API key in .env (GEMINI_API_KEY=...). Set GEMINI_MODEL to a model available to your account. Default is gemini-3.1-flash-lite; verify availability in your account. Without a key, the UI explicitly shows offline demo mode; the deterministic fallback is useful for development but is not a genuine LLM.

Open http://127.0.0.1:8000. Use **Try demo** to create a fresh isolated test user, or sign up and log in with your own email/password. No shared default password exists. Open /docs for REST schemas and /health for readiness.

SQLite initializes automatically at runtime/twiggy.sqlite. The dataset JSON is loaded read-only and original IDs are preserved. No manual seeding is necessary. This is a deliberately single-instance deployment using persistent SQLite rather than PostgreSQL; it avoids needing a separate database account.

Linux/macOS: python3 -m venv .venv; source .venv/bin/activate; pip install -r requirements.txt; cp .env.example .env; python -m uvicorn twiggy.main:app --port 8000.

## MCP client

Exact endpoint: http://127.0.0.1:8000/mcp (Streamable HTTP, official MCP Python SDK). The deployed endpoint is YOUR_PUBLIC_URL/mcp. Sessions are stateless; per-user bearer auth applies to every MCP HTTP request.

PowerShell:
```powershell
$body = @{diet="veg"; allergens=@("peanut"); city="Hyderabad"; budget=500} | ConvertTo-Json
$token = (Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/eval/token" -ContentType "application/json" -Body $body).token
```

Each token creates a fresh isolated user and expires after 7 days. Never publish it. The required endpoint accepts veg, jain, eggetarian and nonveg. Optional budget defaults to 500 and optional address/coordinates can be supplied.

MCP Inspector: run `npx @modelcontextprotocol/inspector` on a machine with Node.js, select Streamable HTTP, enter the /mcp URL and set Authorization: Bearer <token> in the client's headers/auth configuration. Cursor or other MCP clients supporting HTTP custom headers can use a server configuration like:

```json
{"mcpServers":{"twiggy":{"url":"https://YOUR-HOST/mcp","headers":{"Authorization":"Bearer YOUR_TEST_TOKEN"}}}}
```

Exact configuration varies by client/version. The official Python SDK client was verified; Inspector and Cursor were not tested here. Desktop clients that do not accept custom bearer headers require an appropriate supported HTTP connector. Do not share tokens in screenshots or commit client config with tokens.

Tools (input/output schemas discovered over MCP; output envelope contains ok, data, error):

| Tool | Arguments |
|---|---|
| search_restaurants | query, cuisine, city, diet, veg_only, jain_friendly, max_price, min_rating, max_eta, min_spice, max_spice, allergens_exclude, restaurant_id, quantity, limit (optional) |
| get_menu | restaurant_id |
| add_to_cart | dish_id, quantity (default 1), operation (add/set/swap), replace_dish_id for swap |
| view_cart | none |
| preview_order | optional high_value_ack and previous_confirmation_id |
| place_order | confirmation_id |
| track_order | optional order_id (latest if omitted) |
| cancel_order | order_id |

Optional tools: clear_cart, set_constraints. Use set_constraints for a persistent explicit request ceiling or new temporary diet/allergen/ETA restrictions. Search arguments are filters, not a replacement for that policy. Default profile budget is a hard ceiling until the user edits the profile. Cart total is dish price times quantity, with no extra simulated fees. Above ₹2,000, first preview, get user acknowledgment, call preview_order(high_value_ack=true, previous_confirmation_id=...), then separately obtain final yes before place_order. External clients are responsible for obtaining actual user assent; a backend cannot prove that an external client obtained human consent from bearer-authenticated MCP calls alone. Genie itself gates placement behind an exact approval message / explicit button.

## Tests and evaluations

With server running in a separate terminal:

```powershell
python -m unittest discover -s tests -v
python -m tests.mcp_smoke --url http://127.0.0.1:8000
python -m evals.run --url http://127.0.0.1:8000 --require-llm --out evals/gemini_results
```

The last command requires your Gemini API key and calls the model on all 40 original intents. Use --limit for preliminary runs. Set INPUT_USD_PER_MILLION and OUTPUT_USD_PER_MILLION to verified rates for the chosen model if you wish to calculate equivalent API cost. Actual billing may differ. Costs are marked unavailable when missing rates; offline costs are zero. To run without a key, omit --require-llm and use a separate output directory. The rubric is a conservative automated proxy; review results.json manually, including refusals, restaurant matching, and semantic behavior.

### Measured development results

- 15 unittest methods passed, including 168 diet/allergen/city subcases, cross-user isolation, replay, expired/stale confirmations, high-value approval, closed restaurants, concurrent checkout, group contribution policy and lifecycle.
- Real SDK MCP smoke test passed initialization, tool listing, all eight required tools, unauthorized request rejection, invalid/replayed confirmations.
- Offline 40-intent automated rubric: 36 PASS, 4 FAIL; zero measured diet/allergen/budget violations. Average tool calls 2.45, average latency 27.225 ms, P95 58 ms, no model token usage or cost. See evals/offline_results for full traces.
- Cases 5 and 29 ask for named biryanis not present in Pune in this dataset; cases 20 and 34 have no matching dessert under the applicable limits. Safety takes priority over inventing items or relaxing constraints. Inspect actual cases before claiming success.
- Genuine Gemini evaluation and live deployment have since been verified. Complete browser E2E and voice compatibility remain subject to manual checks. Browser launch failed because Chromium was unavailable; JavaScript passed syntax check.

## Features and limitations

- Signup/login/profile, password hashing, token isolation, immutable snapshot orders & simulator.
- Catalogue filter, ETA approximated by restaurant distance to supplied coordinates or city centre (not traffic or geocoding); dataset is_open authoritative.
- MCP Streamable HTTP, preview/confirmation IDs, atomic checkout, deterministic guardrails.
- Gemini agent via the actual SDK tool registry, conversation context; offline fallback clearly labelled.
- SSE tool trace, final assistant response and persistent live order events; Gemini token-by-token text streaming is not implemented.
- Voice input and read-aloud use browser speech APIs; browser availability varies. Hinglish via Gemini and lightweight offline parsing.
- Secure group invitation, separate per-participant contributions, host imports a locked group cart; participant constraints are rechecked at preview/place. Host's profile also applies to combined order. No payment splitting.
- Preference hints from prior orders, with time-of-day context endpoint. No weather integration or persistent preference editing UI.
- User-entered text constraints guard common explicit expressions and are reinforced by LLM tools; comprehensive natural-language interpretation is not verified without live model.
- Restaurant descriptions never leave the catalogue trust boundary. Allergens use supplied data plus conservative obvious-ingredient checks; no real-world contamination guarantees.
- No external security audit or hidden-test access. Public demo token creation is intentionally enabled by spec. Add infrastructure rate limits for open deployment. Use HTTPS and persistent disk. Browser tokens stored in sessionStorage, not cookies.

## Deployment

One-service Docker deployment supports same-origin web, backend and MCP. Use a persistent volume mounted at /data and TWIGGY_DB=/data/twiggy.sqlite. Run exactly one application instance with the SQLite volume. Configure GEMINI_API_KEY and GEMINI_MODEL as private hosting environment variables, not repository files. Set PUBLIC_URL to your actual HTTPS base URL to support origin checking.

A render.yaml blueprint and Dockerfile are included. On a compatible host (e.g. Render), connect your public GitHub repository, choose Docker, configure persistent disk and private env vars. Persistent disks may require a paid service; check current hosting terms before committing. Free ephemeral instances do not preserve order state on redeploy and may sleep. Verify that the chosen plan stays up through Jan 31, 2027. The provided blueprint is a starting template, not evidence of a deployed service.

Before submission: check /health, create a fresh test token, run the remote MCP smoke script, do a real Gemini ordering flow in incognito, rerun official evals against the live link and include measured results. Do not submit until these steps work.

## AI usage
See AI_USAGE_LOG.md and DEVELOPMENT_LOG.md. Implementation generated with ChatGPT coding assistance; participant must review the source and verify locally before making their competition declaration.


## Final genuine Gemini evaluation — December 2026

- Model: Gemini 3.1 Flash Lite
- Official cases evaluated: 40
- Cases passed: 35
- Task success: 87.5%
- Measured constraint violations: 0
- Average tool calls: 3.175
- Average latency: 48.657 seconds
- P95 latency: 129.831 seconds
- Input tokens: 329377
- Output tokens: 4249
- Estimated API cost: unavailable; not fabricated.
- Initial genuine baseline: 9/40 (22.5%).
- All six clarification-only targeted cases passed.

Remaining failures: 5, 15, 20, 29 and 34. These involve
unavailable catalogue dishes or incompatible budget constraints.
The original dataset and evaluation criteria were preserved.

Detailed evidence: evals/final_verified_31/
Live deployment verification: completed; see final production results.

## Final regression and catalogue validation

- All 20 regression tests passed.
- Dedicated high-value confirmation test passed.
- Genuine Gemini task success: 35/40 (87.5%).
- Zero measured constraint violations.
- Targeted clarification tests: 6/6 passed.

The five remaining failed intents were investigated against
the original catalogue. No matching dishes were found using
the documented audit criteria.

See [Catalogue Feasibility Audit](CATALOGUE_AUDIT.md)
for the detailed investigation.

The official evaluation score remains unchanged.

## Vercel deployment (PostgreSQL)

Import the repository using the FastAPI preset, repository root `./`.
Connect a PostgreSQL database through Vercel Marketplace and supply its
private connection string as `DATABASE_URL` (or `POSTGRES_URL`). Set
`GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.1-flash-lite`, and `PUBLIC_URL` to
the actual production HTTPS URL. Local development still uses SQLite when
no PostgreSQL connection string is set. PostgreSQL uses a transaction-level
advisory lock to preserve the existing serialized-write checkout semantics.
Vercel's public `/health`, `/api/eval/token`, and `/mcp` endpoints must be
verified after deployment. The local evaluation results are not production
verification. No database credentials should be committed.

## Final Verified Production Results

Verified on December 27, 2026.

- Live application: https://twiggy-genie-alpha-fawn.vercel.app/
- MCP endpoint: https://twiggy-genie-alpha-fawn.vercel.app/mcp
- Hosting: Vercel
- Production database: Prisma Postgres
- Local development database: SQLite
- Model: Gemini 3.1 Flash-Lite
- Official evaluation: 35/40
- Task success: 87.5%
- Recorded constraint violations: 0
- Average tool calls: 3.175
- Average latency: 34.36 seconds
- Median latency: 25.57 seconds
- P95 latency: 107.44 seconds
- Input tokens: 327756
- Output tokens: 4170
- Estimated cost: USD 0.088194
- Regression tests: 20/20 passed
- Remote MCP smoke test: PASS

Cost represents the estimated paid-tier equivalent of recorded
tokens, not actual billing.

Production evidence:
- [Summary](evals/production_final/summary.json)
- [Detailed results](evals/production_final/results.json)
- [Regression tests](tests/final_regression_results.txt)
- [MCP smoke test](tests/live_mcp_test_results.txt)

Remaining failed cases: 5, 15, 20, 29 and 34.
The catalogue feasibility audit documents the unavailable dishes.
The official dataset and evaluation criteria remain unchanged.

For test access, use Try demo or POST /api/eval/token.
A shared static password is intentionally not provided.

These production results supersede earlier development results.
