# Barchart pre-subscription acceptance plan — 2026-12-02

Decision: WAIT / research only. No purchase, credentials, network data call,
deployment, or paper/live order authorized. This is a new vendor-specific
integration plan, not a working Barchart adapter or a test result.

Sales replied Nov 30 asking about distribution, users and start date. Owner
authorized Dec 2 reply: single personal user, no sharing data or outputs,
ready for free evaluation subject to coverage/price/rights. Quote pending.
No vendor commitment or budget disclosure.

## Documented interfaces and limitations
| Requirement | Candidate interface | Evidence still needed |
| --- | --- | --- |
| XAUUSD BBO | OnDemand getQuote; streaming SDK | exact spot instrument, upstream, source BBO timestamp, continuous real-time entitlement |
| Historical M15/H1/H4 | getHistory type=minutes, interval parameter; Market Replay candidate | separate bid and ask history or actual timestamped BBO reconstruction; regular OHLC alone insufficient; timestamp/session semantics |
| DXY | getQuote/getHistory index coverage | official ICE DXY exact symbol and entitlement; no synthetic substitution |
| US02Y and US10Y | getQuote/getHistory candidate | actual cash yield series and intraday timing, not futures price |
| GC and order flow | streaming market data and Market Replay | COMEX exact dated contracts, actual trade size, aggressor side or clearly labeled inference, depth schema and replay, sequence/recovery/roll rules |
| News | getNews | permitted feeds, release vs receipt timestamps, latency and usage rights |
| Calendar | getCmdtyCalendar | documented three updates/day; inadequate alone for immediate release reaction; consensus and actual release timing need other confirmed interface |

getQuote mode R/I/D means real-time/delayed/end-of-day. Reject I/D for
live analysis. Require non-null finite positive ordered bid/ask, explicit
symbol and verified quote event clock. serverTimestamp is message generation
time, tradeTimestamp is last trade time; neither is automatically BBO time.
Do not refresh stale BBO merely because server timestamp advances.
Do not infer historical BBO from last-price OHLC, tick counts or fixed spread.
Streaming and replay may be separate entitlements. No SDK installed yet.

Official references:
- https://www.barchart.com/ondemand/api/getQuote
- https://www.barchart.com/ondemand/api/getHistory
- https://www.barchart.com/ondemand/api/getNews
- https://www.barchart.com/ondemand/api/getCmdtyCalendar
- https://www.barchart.com/developers/marketdata
- https://www.barchart.com/solutions/services/stream

## Trial acceptance sequence (all untested)
1. Written all-in monthly price, exact included instruments/interfaces,
   exchange fees, non-display cloud rights, personal outputs, retention and
   deletion, Lebanon eligibility, rate limits and trial end conditions.
   No automatic paid conversion or purchase without owner approval.
2. Separately approved isolated trial runtime, credentials only in private
   environment, redact query strings/key from logs, no trading endpoints,
   no production change. Existing coordinator and archive deployment hold
   remains until independent recovery gate is met.
3. Bounded read-only sample: verify provider symbol, source clocks, mode,
   BID/ASK and sessions; historical holdout August/September/October 2026
   and sufficient warmup (at least 50 complete H4, or more per strategy).
   Aggregate closed M15/H1/H4 on existing UTC policy, check parity,
   missing slots, duplicates, stale/reversed/crossed quotes; never backfill
   fabricated prices. Verify live continuity across session boundaries.
4. Independently verify official DXY, intraday 2Y/10Y, GC trades/depth
   and news/calendar completeness/freshness. Map normalized records to
   existing source intake and context gates only after vendor schemas and
   entitlements are confirmed. Missing or delayed mandatory layer => WAIT.
5. With separate storage/recovery and source admission approved, use frozen
   strategy and broker cost assumptions (0.01 lot only if affordable).
   Evaluate prospective closed paper trades using existing profitability
   criteria (100 trades, at least 30 dates and six weeks, after costs and
   stress costs). No guarantee of profit, no real execution.
6. Report sample failures, coverage and total cost before any purchase
   decision. Do not promote synthetic tests as market evidence.

Current result: documentation mapped, price/rights/symbols/schemas unknown,
all real tests pending. Preserve WAIT and paperOrdersAllowed=false.

## Offline milestone and next decision — 2026-12-02

Verified CI at c05b2b9b53ccbeb4dbcf22d546bb41bb462fad63:
[Barchart preflight run 46858973603](https://github.com/youssefayoub78851858-ui/gold-precision-pro/actions/runs/46858973603)
passed the seven Barchart test modules (70 test methods) plus the existing
paper_cost_preflight suite. The immediately preceding combined handoff
revision ad9f5e916133391a9fee34c90834258862a41aaf also passed the
[general V2 offline suite](https://github.com/youssefayoub78851858-ui/gold-precision-pro/actions/runs/46858478710);
the full V2 run for c05b2b9 was still in progress at review time.

Completed: fictional quote shape, separate-side historical geometry,
macro identity/timing, GC tape and multilevel depth snapshot arithmetic,
news/calendar chronology, combined fixture-to-actual intake quarantine,
synthetic cost check and process-local failure latch.
The combined gate explicitly skips V3, r2 and paper engines. None of
these tests is a working licensed Barchart API transport, persistent
Barchart monitor, production deployment, true strategy backtest with
Barchart market data, or evidence of profitability.

**Stop adding duplicate synthetic checks solely to increase test counts.**
Next decision requires the actual vendor proposal and preferably a free
evaluation. Inbox search on Dec 2 found no reply after the owner's Dec 2
single-user clarification. No new follow-up sent.

### Acceptance record to complete when proposal arrives

| Item | Required evidence | Current |
| --- | --- | --- |
| Total recurring price | written all-in monthly amount, any taxes/exchange/non-display charges, renewal/minimum term | UNKNOWN |
| Trial | duration, exact entitlements, no automatic paid conversion or obligation, permitted samples | UNKNOWN |
| Gold | exact spot symbol and upstream source; real timestamped BBO history and streaming | UNVERIFIED |
| Macro | official DXY and intraday cash 2Y/10Y (not proxies or daily) | UNVERIFIED |
| COMEX | dated GC, trades and aggressor methodology; true depth and replay; sequence/recovery rules | UNVERIFIED |
| News and calendar | coverage, actual/forecast/revision and release timestamps | UNVERIFIED |
| Usage | written private single-user Render/non-display/storage/derived analytics/paper permissions | UNVERIFIED |
| Transport | actual response schemas, official endpoints, authentication and rate limits | UNVERIFIED |
| Operations | separate approved trial runtime, secure credentials, persistent journal and backup/recovery | NOT ACTIVATED |

When documented schemas and allowed sample access are available, implement
the actual vendor-specific read-only transport and normalization in isolation,
validate sample data with these gates, and check cost and coverage before
requesting any purchase approval. Existing private archive release HOLD is
not lifted; the independent encrypted backup was deferred, not completed.
A separate approved trial environment must not alter the existing production
or data-bearing coordinator. No paper activation until source admission,
real broker costs and independent durable journal are verified. Prospective
paper validation remains separate from provider technical acceptance.
Current result: WAIT; no purchase recommended or authorized.
