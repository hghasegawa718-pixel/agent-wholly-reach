# Reddit 六排序 150 页匿名窗口（1.6.161）

在 1.6.160 的 80 页六排序窗口之上，用固定匿名代理对 `1xtzyoo` 再做每排序 150 页预算，实际 808 页、1 个错误页，单轮读到 8650 个唯一节点，提示 9164；仍有 2310 个游标待处理。新 GQL 回执 SHA-256 `3f3ffe925709d16df5a5577f668729c76d310c07114430e39b77c50d9be567f8`。

与既有七份匿名回执按评论 ID 确定性去重后，唯一节点从 9064 增至 **9072**，提示 9165；并集回执 SHA-256 `0159224014fb587cbf86561b971e3d489c7303aea7d64c3af1444b8a643e3d10`。增量只有 8 个节点，说明该匿名窗口已接近饱和；平台提示不是覆盖证明，结果仍 `complete=false`。

命令与 1.6.160 相同，只把 `--pages` 改为 150：

```text
python scripts/research_reddit_gql.py --mode comments --post-id 1xtzyoo \
  --output-dir <目录> --proxy http://host:port \
  --sorts CONFIDENCE,NEW,TOP,QA,CONTROVERSIAL,OLD --pages 150 --max-nodes 30000
python scripts/research_reddit_receipt_union.py --receipts <gql...> <archive...> --output-dir <目录>
```

不登录、不读用户 Cookie/令牌/profile、不绕验证码、不轮换身份或出口。
