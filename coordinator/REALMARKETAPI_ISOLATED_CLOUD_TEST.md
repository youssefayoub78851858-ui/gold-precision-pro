# Owner-controlled isolated cloud test

Public GitHub repository: never put an API key in a commit, chat, issue,
workflow input or log. Use a dedicated GitHub Actions environment called
realmarketapi-one-shot and an environment secret REALMARKETAPI_KEY.
Restrict environment deployment branches to review/v2-portable-tests-20261109
where possible. Use a newly issued dedicated trial key, and remove the
environment secret and rotate/revoke that key after the test.
Do not store the credential as a repository-wide secret.

The workflow is deliberately not scheduled. It only triggers for a push
changing coordinator/realmarketapi-one-shot-request.txt on the review
branch, after owner confirms secret setup and explicitly requests the
one-request trial. Creation of the workflow itself does not trigger it.
It checks out the reviewed fixed probe commit d1c7141817831f5c2c2cb2bb6d99f05fc3443a97
and refuses rerun attempts. A missing secret causes zero market requests.
A successful request only proves response shape and candle-time proximity
from an isolated Linux runner. Public logs contain fixed diagnostic status
and request count only, no prices, spreads, market timestamps, or key.
No orders, retention or deployment. No quota guarantee beyond one request
per new explicitly authorized trigger; never schedule repeated triggers.

This is not a Render test: no new service or cost, no alteration of the
existing archive or deployment HOLD. A real Render connection would need a
separate approved environment and safe secret handling. Vendor upstream
rights, historical retention, BBO timestamp and candle finality remain
unverified. Do not treat HTTP 200 or this diagnostic as market admission.
