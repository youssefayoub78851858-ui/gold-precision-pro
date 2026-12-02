# RealMarketAPI bounded research diagnostic — 2026-12-02

Owner screenshots show two successful free-console GET /price responses for
XAUUSD M1, HTTP 200; candle open times 20:54 and 21:01 UTC on Dec 2.
Both include OHLC, volume and noncrossed BID/ASK; observed spread 0.140.
This is user-observed API access, not independently verified upstream prices.
The screenshots appear to show current-minute bars despite docs describing
completed candles. BBO event timestamp, closed state, price basis, tick/real
volume semantics, broker source and independent parity are unverified.
No actual market prices or private API key committed.

Official docs:
https://realmarketapi.com/en-US/symbols/xauusd
https://realmarketapi.com/en-US/docs/getting-started
https://realmarketapi.com/en-US/terms
https://realmarketapi.com/en-US/faq

Free: 5,000 calls/month, M1/M5/H1 only, no history or WebSocket.
One call/minute over 22 24-hour weekdays needs 31,680 calls; one per
15 minutes needs 2,112, but latest M1 samples cannot reconstruct missing
M1 bars or true M15 OHLC. H1 does not substitute for missing M15 history.
Starter $4.99, 20k calls and 30 days; Plus $14.99, 75k and 3 months with WS.
Neither established separate historical BID/ASK candles or real COMEX depth.
FAQ allows app use; terms retain third-party rights and disclaim accuracy.
Retention/upstream rights remain unverified. Do not auto-promote.

The one-shot module is off by default. No actual cloud request performed.
After separately approved private isolated runtime setup, set
REALMARKETAPI_KEY only in secret environment (never chat/GitHub).
Run python coordinator/realmarketapi_readonly_probe.py --one-request
for one bounded M1 GET, returning sanitized diagnostics only.
No redirects, retries, raw quote storage, automated polling or paper orders.
No monthly quota counter is implemented: do not schedule this script.
The documented query auth requires HTTPS and URL-log suppression.
No existing Render services restarted or deployed. Existing release HOLD
and full Ultimate admission unchanged.
