# Bounded Helious live streaming audit
The prior authenticated REST connectivity run 47092527690 returned four HTTP
200 JSON responses. This is not market data validation or proof of paid tier.
Vendor docs https://helious.io/developers/ describe the stream hello mode,
prices.quotes, per-quote asof, and GOLD/DXY/US10Y names. US2Y is treated as
a candidate alias only; the official upstream instrument identity and yield
units remain unverified. https://helious.io/usage describes paid stream
as zero credits. This test opens one connection, requires a live hello,
stops on delayed marker, and closes after at most 45 seconds or 1000 frames.
If a key drops to a free tier, one connect or delayed snapshot may cost a
credit. No REST polling, subscription or top-up. Counts only, no prices,
headlines, timestamps or raw responses written to public logs or retained.
Freshness means provider asof within 120 seconds of receiver clock, not
independently measured upstream event latency. No news or economic release
during a short test is not evidence of missing coverage. No bid/ask if fields
absent, no invented quotes or OHLC. Keep WAIT, no real or paper execution,
no change to deployed services. Existing archive/deployment hold remains.
Rotate exposed keys and remove trial secrets after test.
