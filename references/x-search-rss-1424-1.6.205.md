# X search RSS union 1424 (1.6.205)

All observations come from direct anonymous GETs at the fixed egress `http://127.0.0.1:7890`. There is no login, cookie, token, browser profile, CAPTCHA bypass, identity rotation or automatic retry.

Seventeen handles not previously present in the packaged union returned RSS on `nitter.mie.foundation`. Three adapter batches saved the raw XML and parsed IDs:

- `nitter-expand-batch-a`: LinkedIn, Indeed, Zoom, Atlassian, Dropbox, Docker, Grafana and HashiCorp. 174 unique statuses. Result SHA-256 `50a23e81d03e8169c9f91f862a6de3c3d3b206c498809eea082c8dd4f340189b`.
- `nitter-expand-batch-b`: Snowflake, Datadog, Cloudflare, Vercel, Supabase, MongoDB, Perplexity and Mistral. 169 unique statuses. Result SHA-256 `c72587dcf257199fd45590e9b63be7593cf02fac7514251176eda1bd70730f6a`.
- `nitter-expand-batch-c`: HuggingFace. 20 unique statuses. Result SHA-256 `02231fe1728babf782d8476a79226041c617d9b9f23b6b40cb18037691788de4`.

Glassdoor timed out, Slack returned 429 and Kubernetes returned 404 in the pre-probe; no receipt was created for those handles.

Sixteen receipts merge offline in fixed order. Increments are 58, 20, 20, 40, 58, 20, 170, 146, 27, 106, 49, 175, 173, 174, 169 and 19; the union grows from 1062 to 1424 unique statuses. Union SHA-256 `27431054df96b5fdc1e43453bdb83cd400d460f62a21ef4575787ddf23b77607`.

`complete=false`. This remains a bounded third-party mirror window, not a full X search index. Protected tweets, the logged-in following feed and statuses absent from this mirror remain unavailable.
