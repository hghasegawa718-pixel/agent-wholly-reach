# Reddit 六排序匿名深分页与错误回执修复（1.6.160）

`research_reddit_gql.py` 在长跑中遇到单个公开 GQL 游标页报错时，错误回执原先缺少 `cursor_kind`，统计阶段抛 `KeyError` 并丢失整轮结果。1.6.160 给错误回执补上游标种类，并把汇总改为宽容读取；失败页作为 `error` 行保留，不伪造正文，也不自动重试。

固定匿名代理下对 `1xtzyoo` 做六个公开排序（CONFIDENCE/NEW/TOP/QA/CONTROVERSIAL/OLD）各 80 页预算，实际 458 页、2 个错误页，单轮并集读到 8136 个唯一节点，提示 9164。新 GQL 回执 SHA-256 `e65508af460bfa18a370090ceb631be8bad0ef50182cba4cc16f53c9971e0c83`。

把新回执与既有五份匿名回执（四个 GQL 排序窗口和 Arctic Shift 归档）按评论 ID 确定性去重，唯一节点从 9042 增至 **9064**，提示 9165；并集回执 SHA-256 `e42e08628b7371ab4cad2f421a8bd1bbd2d3555dd4efc6d5c1c39a63055feb00`。仍不是完整树：`cursors_pending=2511`，平台提示只作线索，所有结果 `complete=false`。

## 用法

```text
python scripts/research_reddit_gql.py --mode comments --post-id 1xtzyoo \
  --output-dir <目录> --proxy http://host:port \
  --sorts CONFIDENCE,NEW,TOP,QA,CONTROVERSIAL,OLD --pages 80 --max-nodes 30000
python scripts/research_reddit_receipt_union.py --receipts <gql...> <archive...> --output-dir <目录>
```

不登录、不读用户 Cookie/令牌/profile、不绕验证码、不轮换身份或出口。
