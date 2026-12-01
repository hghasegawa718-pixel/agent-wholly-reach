# X public GraphQL operation hashes and guest search boundary (1.6.260)

No account, user cookie, saved browser profile, challenge solve, identity rotation or paid call. A site-minted guest token was used in memory only. Fixed anonymous egress: http://127.0.0.1:7890. Result SHA-256: aff46974046da3ac7f40fc7bf8ad870d20b1675bc17b50db677bb8c9ffc7c3bb. Verbatim public bundle and entry hashes are in assets/live-receipts-1.6.260/x-gql-hash-1660/.

The new script `scripts/research_x_gql_hash_discovery.py` followed the logged-out X homepage entry JS (`34d7691e...`) into 600 recursively referenced public bundles and recovered the current operation ids for four web GraphQL operations:

| Operation | Current hash |
| --- | --- |
| SearchByRawQuery | EkTR3ftd0adGvSZ_2VhNqg |
| UserTweets | 10PqHbl2P-QREF1pM0pC2g |
| TweetResultByRestId | hcKzZWb3T5ai1L3EO4x0lw |
| UserByScreenName | yAP0MwKnZSmyAhr_sYbtYg |

A fresh guest token activated successfully and the UserByScreenName control returned data, proving the guest context itself was live. With the current SearchByRawQuery hash and the site's variable shape (rawQuery, product, querySource, count, cursor, withMediaGridTweet), both Top and Latest returned HTTP 404. A discovered hash is a site-published identifier, not search permission. X search remains a login boundary from anonymous egress.

All results remain `complete=false`; this is interface-level evidence, not a claim about hidden server logic.
