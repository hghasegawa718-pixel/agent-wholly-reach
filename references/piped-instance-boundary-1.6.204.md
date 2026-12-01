# Piped instance boundary (1.6.204)

An one-shot anonymous probe of 11 candidate Piped comment API hosts used the public route `/comments/dQw4w9WgXcQ` at the fixed egress. It records HTTP state, comment-row count, byte length and SHA-256. Challenge bodies are hashed but never stored. No login, cookie, token, browser profile, CAPTCHA solution, identity rotation or retry is used.

`api.piped.private.coffee` and `pipedapi.ducks.party` returned `COMMENTS_OK` with 20 rows each. `p-api.lunar.icu` and `piped-backend.seitan-ayoub.lol` returned HTTP 200 with unclassified bodies and no comment rows. `pipedapi.adminforge.de` returned 404, `pipedapi.leptons.xyz` 502, and the remaining six hosts had transport errors.

Result SHA-256 `34a8a0c955fca706211843ceb96c727b952f61066500a68619f7cf768e492616`. `raw_body_saved=false` for every row. These are interface states at one egress and one moment, not permanence claims.

`complete=false`.
