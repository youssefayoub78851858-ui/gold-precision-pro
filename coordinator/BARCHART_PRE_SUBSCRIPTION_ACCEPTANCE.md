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
