# X search RSS union 714 (1.6.202)

This round continues anonymous Nitter search RSS probing at the fixed egress `http://127.0.0.1:7890`. Of the two usable instances, `nitter.mie.foundation` returned RSS for all new handles; `nitter.mizuki.st` returned 404 or 429 for some. Only receipts that actually returned parsed RSS items are packaged. There is no login, cookie, token, browser profile, CAPTCHA bypass, identity rotation or automatic retry.

## Two new windows

- `nitter-expand-orgs2`: `from:Alibaba|from:Huawei|from:Xiaomi|from:Meituan`. Four GETs all returned HTTP 200 with 20/39/22/25 items and 106 unique statuses in the batch. Result SHA-256 `aa7d6590b229def2b2e3049f7d1e6dcafea50131c92e7f2ade8843158a98ed4c`.
- `nitter-expand-brands`: `from:Intel|from:AMD|from:Samsung|from:Sony|from:Oracle|from:Salesforce|from:PayPal|from:Shopify`. Eight GETs all returned HTTP 200 with 21/20/20/21/21/21/21/28 items and 173 unique statuses in the batch. Result SHA-256 `b8e154508142ccdc0dc4bef7692f0427f79e1ca6251ef55aaa4ecb551bc62e43`.

Raw RSS XML is saved byte for byte. Each result records the URL, HTTP status, byte count, SHA-256, item count and parsed status IDs. Challenge or rate-limit bodies are not stored.

## Deterministic union

Eleven prior receipts are merged offline in fixed order. New-status increments are 58, 20, 20, 40, 58, 20, 170, 146, 27, 106 and 49; the union grows from 559 to 714 unique statuses. Union SHA-256 `836b749c797429d857002197bb77b249579ae9f93c773b28f8378c81aa5ab8da`. The union performs no network request.

`complete=false`. This is a bounded, unstable third-party mirror window, not a full X search index. Only parsed guid/link statuses are counted; quoted IDs inside descriptions are not coverage. Protected tweets, the logged-in following feed and any status absent from the mirror remain unavailable.

## Mandatory media reading

The new receipts also contain public URLs in RSS bodies. Under the 1.6.194/1.6.198/1.6.201 rules, every video site must actually download and read video frames, audio, subtitles and metadata; text, image, audio, video and file URLs discovered on other social platforms must also be acquired and extracted. Discovery only considers public URLs already present in saved receipts. Signed or token-bearing URLs are skipped and their values are never persisted. Candidate counts are leads, not acquired coverage; all media results stay `complete=false` and require semantic review.
