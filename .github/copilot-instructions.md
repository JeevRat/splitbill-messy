# SplitBill repository instructions

- Use `SPEC.md` as the source of truth; preserve existing API URLs, public names, and response shapes.
- Accept rupee amounts as strings with exactly two decimal places, for example `"100.00"`; format transfer amounts the same way.
- Split expenses into whole-rupee shares in participant order and assign each leftover ₹1 to the next earliest listed participant.
- Credit the payer the full amount before subtracting their own share if included. A payer-only expense creates zero transfers.
- For ₹100.00 paid by Asha for Dev, Rhea, and Asha in that order, Dev pays Asha ₹34.00 and Rhea pays Asha ₹33.00.
- `POST /groups` and `POST /groups/{id}/expenses` return HTTP 201 on success.
- Return HTTP 404 for a missing group, and HTTP 400 or 422 for an invalid amount, an unknown person, or a blank name; never return 500 for those cases.
- If expense participants are omitted, split across all group members in their stored order.
- Preserve names exactly as supplied, including apostrophes; use parameterized SQLite statements.
- Keep existing tests intact and report test results when changing app behavior.
