# Reddit shreddit keyless comment route boundary (1.6.260)

No login, cookie, token, browser profile, challenge solve, identity rotation or paid call. Fixed anonymous egress: http://127.0.0.1:7890. Result SHA-256: dbb565d827aabf7c2af1d4274554aafbe17e350c3550a22c613af1cb23719383. Raw response bodies are in assets/live-receipts-1.6.260/reddit-shreddit-boundary-1660/.

A public open-source skill documents `/svc/shreddit/comments/r/<sub>/t3_<id>` as a keyless HTML partial that embeds `<shreddit-comment>` nodes. This route was tested on www, old and np hosts with the same public post id, plus the direct `.json` control. All four returned HTTP 403 and zero comment tags. The public Jina reader returned HTTP 200 wrappers that explicitly report `Target URL returned error 403` and contain zero comment nodes.

The route is therefore a real public interface candidate that is unavailable from this anonymous egress and reader; Arctic Shift / PullPush bounded unions remain the only packaged Reddit comment route. Results stay `complete=false` and the archive snapshots are not real-time full trees.
