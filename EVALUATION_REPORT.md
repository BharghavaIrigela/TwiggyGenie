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
Live deployment verification: pending.
