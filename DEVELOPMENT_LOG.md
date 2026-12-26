# Development log
- Inspected supplied JSON/CSV dataset and all intents: 120 restaurants, 3000 dishes; 20 per city, 9 closed restaurants, original IDs.
- Chose one FastAPI service, official SDK, persistent SQLite and original responsive HTML/CSS/JS rather than separate frontend/DB services, for rapid deployment and lower configuration burden.
- Implemented server policy and single-use confirmations, profile and cart version, order simulator and auth.
- Verified real Python SDK MCP calls over HTTP. Fixed local proxy environment issue for test execution by using a local client without proxy.
- Implemented Gemini API integration and transparent offline fallback, SSE traces, group invitations and contribution checks.
- Offline eval: four failures remain rather than bypassing missing catalogue/budget limitations. Refined behavior for named unavailable restaurants to explicitly ask rather than silently substitute. Kept original dataset unchanged.
- 15 regression methods passed; browser runtime launch failed because installed Chromium wrapper lacked executable. JS parsed successfully. Live Gemini and deployment remain participant tasks.
