# Local evaluation report
See evals/offline_results/results.json, results.csv, summary.json and report.md. 40 original cases, 36 automated pass / 4 fail, zero measured constraint violations, offline not LLM. Official SDK MCP smoke passed. 15 regression test methods passed (including 168 profile combinations). Test cases 5/29 involve unavailable Pune biryanis; 20/34 have no matching eligible dessert under the requested budget. The evaluator does not mark safe but incomplete ordering as successful solely for satisfying constraints. Case 6's unavailable named restaurant is handled by clarification. Real Gemini evaluation and semantic review are still required. No hidden test claims.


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
