# Requirement traceability
| ID | Implementation | Evidence / status |
|---|---|---|
| M1 | commerce.py auth, Profile; main.py REST | Local tests pass, public deployment unverified |
| M2 | immutable catalogue, search, ETA, cart, lifecycle | Local tests pass, public deployment unverified |
| M3 | tools.py FastMCP, main.py /mcp | Real official Python SDK smoke passes locally; external host unverified |
| M4 | agent.py Gemini tool calling, conversation, approval gate | Offline agent 36/40; genuine Gemini unverified; partial |
| M5 | commerce.py central policy, confirmations, data boundary | 15 test methods including matrix; hidden cases unknown |
| M6 | evals/run.py, offline_results | 40 offline cases measured, actual model eval required; partial |
| G1 | SSE tool events, response, UI | Implemented, token-level Gemini streaming missing; browser unverified |
| G2 | profile, prior-order context, preference endpoint | Partial: no dedicated learned preference editing |
| G3 | order-events SSE and UI progress | Implemented, browser unverified |
| B1 | speech recognition/synthesis | Implemented browser dependent, unverified |
| B2 | Gemini language prompt, offline phrase matching | Partial, actual Hinglish eval required |
| B3 | groups endpoints, UI, group policy test | Backend test passed; group UI/browser unverified |
| B4 | preference endpoint with time context | Partial; no weather integration |
| Engineering | README, data, Docker, tests, architecture | Local evidence; live hosting not verified |
