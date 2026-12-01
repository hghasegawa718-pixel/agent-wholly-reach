# X search RSS union 1062 (1.6.203)

This round used public web search only to nominate candidate anonymous Nitter instances; every reported observation comes from direct GETs at the fixed egress `http://127.0.0.1:7890`. There is no login, cookie, token, browser profile, CAPTCHA bypass, identity rotation or automatic retry.

## New windows

Sixteen handles not present in the packaged union were probed. `nitter.mie.foundation` returned RSS for all of them, so two adapter batches were saved:

- `nitter-expand-batch-a`: `from:Adobe|from:Cisco|from:Dell|from:VMware|from:Stripe|from:Mastercard|from:Visa|from:Walmart`. Eight GETs returned 175 unique statuses. Result SHA-256 `5c1eb32362094571c556c405f9558c5f5d8470c4d87b9cf9d607683afa551fb3`.
- `nitter-expand-batch-b`: `from:Nike|from:Adidas|from:Reddit|from:Discord|from:Twitch|from:Canva|from:Figma|from:Notion`. Eight GETs returned 173 unique statuses. Result SHA-256 `00e1d90977259d41f35f0680373d86d4f203312413072dc50526e4f0bdf66814`.

Raw RSS XML is saved byte for byte with per-GET URL, status, SHA-256 and parsed status IDs. Only parsed guid/link statuses are counted.

## Deterministic union

Thirteen prior receipts merge offline in fixed order. New-status increments are 58, 20, 20, 40, 58, 20, 170, 146, 27, 106, 49, 175 and 173; the union grows from 714 to 1062 unique statuses. Union SHA-256 `793a10c78fa03196ebd1ca4c095cd4acf8522dfc0a3ca2f3e2867aee1b3e5350`. The union performs no network request.

`complete=false`. This remains a bounded third-party mirror window rather than a full X search index. Protected tweets, the logged-in following feed and statuses absent from this mirror remain unavailable. Quoted IDs inside descriptions are not counted.
