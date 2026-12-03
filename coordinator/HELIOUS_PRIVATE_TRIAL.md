# Helious private trial — Dec 3, 2026
Owner received manually activated seven-day evaluation on Dec 2. No payment
authorized. Pro supports live REST and WS per current developer docs and
vendor email; no ready historical gold OHLC or realtime GC. Official docs:
https://helious.io/developers/ and https://helious.io/help/credits .
The documented /v1/me is free; /v1/rates, /v1/calendar and /v1/feed cost
one credit each on Pro. This bounded probe does NOT request fresh=1,
topups, billing, or orders. At most four GETs, stop on HTTP errors; explicit
free plan reported at top level stops after metadata. Nested or absent plan
is not verified; JSON response shape is not proof of live entitlement.
No WS, source timestamps, gold or DXY admission in this first stage.
No raw data retained or published. No real requests made.
Key must be supplied only as a private environment secret HELIOUS_API_KEY.
A screenshot exposed the prior key; rotate before use. Keep the credential
out of chat, commits, logs, and workflow inputs. Use a separate restricted
environment helious-one-shot. Actual workflow trigger to be created only
after secret setup and confirmation, pinned to reviewed code.
No Render deploy or new subscription. Existing release HOLD unchanged.
