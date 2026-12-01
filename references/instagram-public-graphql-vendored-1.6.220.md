# 1.6.220 — Instagram anonymous public GraphQL with vendored transport

The logged-out web app exposes a public GraphQL cursor for comments, a post
query and a keyword search query. The route was independently published under
MIT by toolzerhub/instagram-scraper and checked against the current site on
2026-11-22.

`scripts/research_instagram_public_graphql.py` opens a fresh anonymous session,
generates its own non-user values in memory, reads the public homepage once,
and calls the site's own queries. No account, user cookie, token, browser
profile, captcha bypass or identity rotation is used. The `curl_cffi` transport
and its libcurl DLL are vendored under `vendor/`, so the adapter does not depend
on a globally installed Python package. The anonymous homepage values and all
request headers stay in memory and are never written to a receipt.

Live check (`live-receipts-1.6.220/instagram-public-graphql-1122`):

- `--mode comments --target DfajF1zvsbl --limit 120`: 120 unique comments from
  8 cursor pages; result SHA-256
  `48c3e3e66dcff9bdf80141612f40bb24be23cc27284e5ea461d4e14c4a8799aa`.
- `--mode post --target DfajF1zvsbl`: one post with caption, like/comment counts,
  author and redacted media references; result SHA-256
  `6cea1e629f02964f457751c4f1c196e0526590bb4f9cec8b747ff931dcc61b61`.
- A separate exploratory 600-item run returned 597 unique comments before the
  cursor stopped. It is kept as a raw sample with SHA-256
  `c2fed739d30a6b1af23a643f0edb1f5d499920749a529febc82b4c1f7d30a2a4`, not as a full-tree claim.

Every signed media URL is reduced to host, path and SHA-256. Query values are
never persisted. The logged-out comment payload carries no usable
`child_comment_count`, so reply trees are not reconstructed. `complete=false`
applies to all modes; the platform's hinted total remains only a lead.

The same session also fetched a keyword search sample (`street food`, 12
shortcodes), retained in `tools-1122/ig-search-test.json` during investigation.
It is a discovery aid, not a completeness claim.

An open-source Weibo review fetched with the proxy during this round
(`2scraper/weibo-scraper`) confirms that `/ajax/statuses/buildComments` and
`m.weibo.cn/api/container/*` need an account, while its hot/user/post routes
use the same anonymous visitor handshake already bundled in DRL. No new
anonymous route for the Weibo login wall was found. Xiaohongshu's own CLI
documentation likewise limits `notes` and `feed` to anonymous SSR and requires
a cookie for `comments` and `search`. These are recorded as interface-level
boundaries, not as tool failures.
