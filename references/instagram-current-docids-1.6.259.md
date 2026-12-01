# Instagram current comment doc ids and logged-out boundary (1.6.259)

No login, cookie, token, browser profile, challenge solve, identity rotation or paid call. The fixed anonymous egress was http://127.0.0.1:7890. Verbatim public response/receipt hashes are in assets/live-receipts-1.6.259/instagram-current-docids-1659/. Result SHA-256: f27b63f84818359513eb43bc9dd083d1655fc2187f2d74baa9630880082254a2.

The new script `scripts/research_instagram_current_docids.py` reads the public post HTML, follows site-published static JS bundle URLs, and extracts Relay operation identifiers. On this run it found 26 comment-related operations in 700 bounded bundles. Two logged-out root-comment queries were callable with public session values:

| Operation | Doc id | Observation | Consequence |
| --- | --- | --- | --- |
| PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery | 29066632289630283 | HTTP success, 16 edges, has_next_page=true | Current live root-comment doc id; replaces the older packaged constant in the logged-out adapter |
| PolarisLOXMobileCommentsSheetQuery | 39412505921728124 | HTTP success, 16 edges, has_next_page=true | Independent second anonymous root window with the same bounded coverage |

Three other comment query operations were tried with their published variable shapes and each returned `1675002 Unauthorized logged out`: PolarisFeedCommentsDialogQuery (39109337345379630), PolarisLOXMobileCommentsSheetQuery was allowed, PolarisMobileAllCommentsPageQuery (28503036852729787), PolarisPostCommentsContainerQuery (28967752479583802). They do not expand anonymous coverage.

The site's own `PolarisAPIGetChildComments` module uses `/api/v1/media/{media_id}/comments/{parent_comment_id}/child_comments/`. Three anonymous variants (plain, can_support_threading=true, is_chronological+paging_direction=view_more) each returned HTTP 302 to `/accounts/login/`. Child replies remain login-gated. This is an interface-level boundary, not a claim that no reply exists.

All results remain `complete=false`. The two callable queries expose the same bounded anonymous root window and do not prove a complete root set or a child/reply tree.
