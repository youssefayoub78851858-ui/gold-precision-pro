# cTrader offline preapproval boundary

Application 52141: submitted, not approved. This is an offline decoded-message adapter, not a connected API client or a signal-engine integration. The fixtures are synthetic. No credentials, OAuth exchanges, provider requests, account enumeration, trading messages, deployments or purchases. All outputs retain WAIT and executable=false.

Official references: https://help.ctrader.com/open-api/symbol-data/ and https://help.ctrader.com/open-api/messages/ and https://help.ctrader.com/open-api/model-messages/.

Next gates: written applicable usage/storage rights; application approval; accounts-only OAuth; private demo identity and exact broker symbol discovery; authenticated historical pagination and per-side tick decoding (max one week per request); broker session calendar and price basis verification; fresh quote timestamps and disconnect handling; bounded research-only live audit; explicit independent handoff validation. Historical bars are not assumed to be bid or ask. Missing bars remain unclassified; never fill them. Optional hasMore missing is deliberately blocked until verified. COMEX order flow is separate. No production or trading promotion.
