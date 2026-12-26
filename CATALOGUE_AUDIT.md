# Final Catalogue Feasibility Audit

## Results

- Official Gemini evaluation: 35/40 (87.5%).
- Measured constraint violations: 0.
- Regression tests: 20/20 passed.
- Dedicated high-value confirmation test: PASS.
- Targeted clarification evaluation: 6/6 passed.

## Analysis of remaining failures

| Case | Requested dish | City | Matching dishes |
|------|----------------|------|-----------------|
| 05 | Paneer biryani | Pune | 0 |
| 15 | Chicken biryani | Delhi | 0 |
| 20 | Dessert | Mumbai | 0 |
| 29 | Chicken biryani | Pune | 0 |
| 34 | Dessert | Hyderabad | 0 |

Each city contains 500 catalogue dishes.

The catalogue audit found no exact matching biryani dishes
or recognized dessert names for these requests.

Case 05 also has a default profile budget of INR 400,
which conflicts with the expected high-value order scenario.

The high-value confirmation mechanism independently
passed its dedicated regression test.

The original dataset and evaluation scoring criteria
were preserved. Failed cases remain counted as failures.

The system prioritizes catalogue integrity, user consent,
dietary restrictions and budget enforcement over
artificially maximizing evaluation scores.

The dessert audit uses a predefined list of common dessert
names and is not an exhaustive semantic classification.

Live deployment verification remains pending.
