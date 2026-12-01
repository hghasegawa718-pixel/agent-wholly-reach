# Anonymous interface boundary recheck (1.6.258)

No login, cookie, token, browser profile, challenge solve, identity rotation or paid call. Every request used the fixed anonymous egress http://127.0.0.1:7890 and public page headers. Verbatim response bodies are in assets/live-receipts-1.6.258/anonymous-boundary-1658/. Result SHA-256: 420f410cf15f8ce60727b84793b3535705521365d20182ac263600f43d6a328b.

| Platform / route | Observation | Research consequence |
| --- | --- | --- |
| Instagram public embed DfajF1zvsbl/embed/captioned/ | HTTP 200, 541815 bytes; login-related strings present, no View all and no comment body nodes | The embed confirms the post shell and metadata but does not expose comments; it cannot replace the wrapped GraphQL bounded window |
| Instagram mobile REST comments for media id 4024683550010689253 | HTTP 200, 106 bytes, status=fail even with the public app id header | Anonymous REST comments route is unavailable; retain the existing GraphQL bounded window |
| Facebook public plugins/comments.php | HTTP 400, 1542 bytes; no comment_content and no feedback.php body | The plugin route produces no comments; tier0 and Jina bounded samples remain the anonymous range |
| Dianping shop page H9dNInbVZA9jJ5qH | HTTP 200 but redirected to a verify.meituan.com spiderindefence page; no shopuuidencrypt in body | The original review entry needs signed parameters and a verification shell; anonymous HTML cannot yield reviews |
| Dianping ajax/json/shopDynamic/allReview | HTTP 404, no reviewList | The legacy public endpoint is offline or unreachable; search snippets must not be presented as original review text |
| Reddit api.reddit.com/comments JSON | HTTP 403, 190240 bytes, blocked marker, no kind data | Direct JSON remains refused; Arctic Shift/PullPush archive unions stay as bounded alternatives |
| Reddit old.reddit.com JSON | HTTP 403, 1522 bytes, whoa there/blocked markers, no kind data | Old Reddit JSON is also unavailable; no attempt was made to defeat the network challenge |

Web-search leads for Dianping mtgsig: JS reverse-analysis article at https://blog.csdn.net/weixin_47115747/article/details/131102795 and a Tencent Cloud reverse-analysis article. The CSDN page itself triggered a security verification during this turn, so the search result is retained only as a lead; no mtgsig implementation or challenge bypass is claimed. Reddit direct JSON and the Facebook plugin route are documented by the raw HTTP receipts from this turn.

All results remain complete=false. Public hinted totals are coverage clues only. This turn adds interface-level boundary evidence and does not expand any platform coverage claim.
