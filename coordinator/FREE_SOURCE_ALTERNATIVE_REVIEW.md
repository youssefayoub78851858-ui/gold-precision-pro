# Free-source alternative review — 2026-12-02

No new subscription, user account, market-data credentials or deployment.
- Capital Demo official REST/WS: https://open-api.capital.com/ .
  Existing vendor permission review still pending. Do not bypass key isolation.
- GDELT https://www.gdeltproject.org/ : official
  https://gdeltproject.org/about.html grants free dataset usage with citation.
  https://gdeltproject.org/data.html documents 15-minute GDELT 2.0 updates.
  https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/ documents DOC ArtList JSON.
  Use as supplemental geopolitical/news discovery, not original release time,
  actual/consensus or comprehensive low-latency trading news. Underlying
  publisher article rights separate. No article bodies stored or fetched.
  One public GET in an isolated CI job; output counts only, WAIT. Web probe
  inaccessible; CI live result not yet known when this record was created.
- TickFeed https://tickfeed.pro/ advertises starter credits, not permanently
  free access. https://tickfeed.pro/developer-guide describes history on BID
  basis, not verified historical separate BBO. Pricing $0.002 per quote would
  be about $380 for continuous ten-second polling over 22 24-hour weekdays
  before subscription discounts. Do not sign up or consume credits yet.
- Pyth https://docs.pyth.network/pro/pyth-core-upgrade describes API key
  migration since Aug 26 2026 and paid ongoing usage after trial.
  https://www.pyth.network/blog/us-treasury-yields-and-prices-live-on-pyth-pro
  documents Treasury feeds on Pro. Not a verified perpetual free solution.
- OANDA https://developer.oanda.com/rest-live-v20/introduction/ documents free
  demo v20, but excludes Global Markets and TMS divisions. Lebanon eligibility
  and gold availability not established; prior attempts not repeated.
- CME https://www.cmegroup.com/market-data/market-data-api.html : true COMEX
  data access/entitlements remain unverified. No free substitute certified.

Keep Barchart offer pending; no new technical email reply seen Dec 2.
No claim that all Ultimate layers are free. Existing archive deployment HOLD
and real paper-validation requirements unchanged.

## Actual probe outcome and additional vendor screening — Dec 2
GDELT CI run [46862954421](https://github.com/youssefayoub78851858-ui/gold-precision-pro/actions/runs/46862954421)
returned HTTP 429 on its single GET; no article records obtained. Do not
retry aggressively or circumvent the rate limit. Official batch datasets
are documented at https://gdeltproject.org/data.html but are not tested
here and remain supplemental 15-minute discovery, not immediate news.

- https://site.financialmodelingprep.com/faqs?code=platform explicitly
  says its treasury rate API provides daily, not realtime rates.
- https://docs.tradingeconomics.com/get_started/ requires an API plan;
  no verified perpetual free live entitlement.
- https://fxmacrodata.com/support and /documentation/reference:
  free USD schedule and 90 days of announcements, 100 requests/day,
  15-minute release delay, forecast values excluded. Candidate for
  supplemental schedule/research only, not live surprise confirmation.
- https://helious.io/developers/ and /pricing advertise Pro at
  $39.99/month with realtime Treasury yields, DXY-labelled quotes,
  news/calendar and WebSocket; free tier does not provide continuous
  live market data. https://helious.io/developers/mcp-server/ describes
  3000 monthly Pro credits and streaming. Exact upstream index/yield
  provenance, entitlement for private Render automated use/retention,
  stream limits and XAUUSD separate historical BBO/COMEX depth not
  confirmed. Some help pages conflict about stream availability; ask
  vendor in writing. Candidate only, not complete Ultimate coverage.
  No purchase, registration, key, sample call or vendor inquiry sent.
- ICE official index source https://developer.ice.com/fixed-income-data-services/catalog/ice-data-indices-currency-indices
  remains the reference for identity, not a confirmed free entitlement.

No new technical email response found. Keep WAIT; no new market
source admitted. Preserve existing backup/deployment hold.
