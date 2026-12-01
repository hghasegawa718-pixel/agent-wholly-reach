# Nitter instance boundary (1.6.203)

A one-shot anonymous probe of 22 candidate Nitter hosts was run with a single public query shape (`from:NASA`) at the fixed egress. It records HTTP status, parsed item count, byte length and SHA-256. Challenge bodies are hashed but never stored. No login, cookie, token, browser profile, CAPTCHA solution, identity rotation or retry is used.

At this observation, `usable_hosts` was empty. Observed states include bot checks on `xnologin.com`, `nitter.xitter.cc` and `nitter.tiekoetter.com`; access denied on `nitter.ip6arpa.uk` and `nitter6.kabii.moe`; rate limits on `nitter.catsarch.com`, `nitter.anoxinon.de` and `nitter.fullex.fr`; 402 on five Teapaw-family domains; transport errors on several hosts; and 404 for the two previously usable hosts on this particular query shape.

Result SHA-256 `8af259eee67fa0bd8bb678c1a6c55f25ccb346e96e411b730563e9659585a9e7`. `raw_body_saved=false` for every row.

This is an interface-level boundary at one egress and one moment, not proof that any host is permanently unavailable. The successful union in 1.6.203 came from `nitter.mie.foundation` adapter batches that were captured before this probe; no successful window is inferred from this boundary file.

`complete=false`.
