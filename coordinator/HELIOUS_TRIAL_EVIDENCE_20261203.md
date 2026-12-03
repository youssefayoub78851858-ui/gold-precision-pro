# Trial evidence, 2026-12-03
REST run 47092527690: four HTTP 200 JSON responses; no schema or entitlement proof.
Stream run 47092982388: offline mock context manager error; no provider access.
Fixed run 47093111544: 6 offline tests passed, live hello observed, one 45-second
bounded socket. Nine prices frames; GOLD, DXY, US02Y (candidate alias US2Y),
US10Y each 9 numeric fresh-price observations and 5 distinct fresh timestamp
strings. No valid fresh bid/ask observed for any of the four. One feed message,
zero calendar messages; initial snapshot vs new event not distinguished.
No upstream identity, source latency, price accuracy, independent parity,
historical candles, data rights or sustained uptime proof.
Gold board documentation https://helious.io/developers/gold-xau-usd-macro-data-api/
describes /v1/context and instrument spot/future. One follow-up request tests
documented live meta and gold-row fields; no speculative alternate endpoints.
A missing field is not proof it is unavailable elsewhere. No market values,
raw bodies, credentials or provider timestamps committed or logged.
Paid stream documented zero credits; no measured stream billing evidence.
Existing Render deployment and archive HOLD unchanged, no orders, no signal.
