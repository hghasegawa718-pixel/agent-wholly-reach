//#region \0rolldown/runtime.js
var __defProp = Object.defineProperty;
var __exportAll = (all, no_symbols) => {
	let target = {};
	for (var name in all) __defProp(target, name, {
		get: all[name],
		enumerable: true
	});
	if (!no_symbols) __defProp(target, Symbol.toStringTag, { value: "Module" });
	return target;
};
//#endregion
//#region package.json
var version$1 = "0.8.0";
//#endregion
//#region src/capabilities.ts
/** 能力清单（新增公开能力时同步登记）。 */
const WEIBO_CAPABILITIES = [
	{
		id: "users.me",
		service: "users",
		methods: ["myDetails"],
		sdk: "sdk.users.myDetails()",
		description: "当前登录用户详情（也用于会话自检）",
		auth: "cookie",
		accountScoped: true,
		pagination: "none",
		status: "stable",
		cli: "weibo-cli whoami"
	},
	{
		id: "users.profile",
		service: "users",
		methods: [
			"fetchRawInfo",
			"fetchRawDetails",
			"getById"
		],
		sdk: "sdk.users.getById(uid)",
		description: "用户信息 / 详情",
		auth: "guest",
		guestPagination: "none",
		pagination: "none",
		status: "stable",
		cli: "weibo-cli user info <uid>"
	},
	{
		id: "users.timeline",
		service: "tweets",
		methods: ["listByUserId", "streamByUserId"],
		sdk: "sdk.tweets.listByUserId(uid)",
		description: "用户微博列表（归一化）",
		auth: "guest",
		guestPagination: "first_page",
		guestNote: "guest 模式仅返回 m 站第一页，标注 partial: true",
		pagination: "page",
		status: "stable",
		cli: "weibo-cli user timeline <uid>"
	},
	{
		id: "users.mentions",
		service: "users",
		methods: ["listMentions", "streamMentions"],
		sdk: "sdk.users.listMentions()",
		description: "@我的微博",
		auth: "cookie",
		accountScoped: true,
		pagination: "max_id",
		status: "stable",
		cli: "weibo-cli user mentions|mentions-stream"
	},
	{
		id: "users.groups",
		service: "users",
		methods: ["groups", "mblogGroups"],
		sdk: "sdk.users.groups()",
		description: "关注分组 / 微博分组",
		auth: "guest",
		guestPagination: "none",
		guestNote: "feed/allGroups 无需登录；mblog 分组仍需 Cookie",
		pagination: "none",
		status: "stable",
		cli: "weibo-cli user groups|mblog-groups"
	},
	{
		id: "tweets.detail",
		service: "tweets",
		methods: ["getByMblogId"],
		sdk: "sdk.tweets.getByMblogId(mblogId)",
		description: "单条微博详情（归一化）",
		auth: "guest",
		guestPagination: "none",
		pagination: "none",
		status: "stable",
		cli: "weibo-cli tweet detail <mblogId>"
	},
	{
		id: "tweets.context",
		service: "tweets",
		methods: ["context"],
		sdk: "sdk.tweets.context(mblogId)",
		description: "Agent 视角的单条微博上下文（作者 / 时间 / 正文 / 媒体归属与下载 / 转发关系 / 评论抽样 / 未知项）",
		auth: "guest",
		guestPagination: "none",
		pagination: "none",
		status: "stable",
		cli: "weibo-cli tweet context <mblogId>",
		note: "确定性投影，不调用 LLM；--download-media 复用媒体下载链路"
	},
	{
		id: "tweets.enrich",
		service: "tweets",
		methods: ["enrich"],
		sdk: "sdk.tweets.enrich(mblogId)",
		description: "单条微博 raw + 归一化模型（可选长文）",
		auth: "guest",
		guestPagination: "none",
		pagination: "none",
		status: "stable",
		cli: "weibo-cli tweet enrich <mblogId>"
	},
	{
		id: "tweets.comments",
		service: "tweets",
		methods: ["comments", "streamComments"],
		sdk: "sdk.tweets.comments(mblogId)",
		description: "微博评论（含楼中楼内联回复）",
		auth: "guest",
		guestPagination: "full",
		pagination: "max_id",
		status: "stable",
		cli: "weibo-cli tweet comments|comments-stream <mblogId>"
	},
	{
		id: "tweets.replies",
		service: "tweets",
		methods: ["replies", "streamReplies"],
		sdk: "sdk.tweets.replies(mblogId, rootCommentId)",
		description: "一级评论下的二级评论（楼中楼）",
		auth: "guest",
		guestPagination: "full",
		pagination: "max_id",
		status: "stable",
		cli: "weibo-cli tweet replies|replies-stream <mblogId> <rootCommentId>"
	},
	{
		id: "tweets.longText",
		service: "tweets",
		methods: ["longText"],
		sdk: "sdk.tweets.longText(mblogId)",
		description: "长微博全文",
		auth: "guest",
		guestPagination: "none",
		pagination: "none",
		status: "stable"
	},
	{
		id: "tweets.reposts",
		service: "tweets",
		methods: ["getReposts", "streamReposts"],
		sdk: "sdk.tweets.getReposts(mblogId)",
		description: "微博转发列表",
		auth: "guest",
		guestPagination: "full",
		guestNote: "访客可能拿到空页 + empty_tip（「前方拥堵，请登录后使用」）：此时 emptyReason 为 gated，不代表没有转发",
		pagination: "page",
		status: "stable",
		cli: "weibo-cli tweet reposts|reposts-stream <mblogId>"
	},
	{
		id: "tweets.likers",
		service: "tweets",
		methods: ["likers", "streamLikers"],
		sdk: "sdk.tweets.likers(mid)",
		description: "微博点赞者",
		auth: "guest",
		guestPagination: "full",
		pagination: "page",
		status: "degraded",
		cli: "weibo-cli tweet likers|likers-stream <mid>",
		note: "网页端 likeShow 恒返回空数组，改用 m.weibo.cn/api/attitudes/show；入参必须是数字 mid"
	},
	{
		id: "tweets.friendTimeline",
		service: "tweets",
		methods: ["listFriendTimeline", "streamFriendTimeline"],
		sdk: "sdk.tweets.listFriendTimeline()",
		description: "首页「最新微博」关注时间线（max_id 翻旧页；since_id 仅增量）",
		auth: "cookie",
		pagination: "max_id",
		status: "stable",
		cli: "weibo-cli tweet home|home-stream"
	},
	{
		id: "tweets.searchProfile",
		service: "tweets",
		methods: ["searchByDate"],
		sdk: "sdk.tweets.searchByDate(uid)",
		description: "个人主页内按日期搜索",
		auth: "cookie",
		pagination: "page",
		status: "stable",
		cli: "weibo-cli tweet search-profile <uid>"
	},
	{
		id: "followings.following",
		service: "followings",
		methods: ["getFollowings", "streamFollowings"],
		sdk: "sdk.followings.getFollowings(uid)",
		description: "用户关注列表",
		auth: "guest",
		guestPagination: "first_page",
		guestNote: "guest 模式仅 m 站第一页，结果带 partial: true",
		pagination: "page",
		status: "stable",
		cli: "weibo-cli follow list|stream <uid>"
	},
	{
		id: "followings.fans",
		service: "followings",
		methods: ["getFans", "streamFans"],
		sdk: "sdk.followings.getFans(uid)",
		description: "用户粉丝列表",
		auth: "guest",
		guestPagination: "first_page",
		guestNote: "guest 模式仅 m 站第一页，结果带 partial: true",
		pagination: "page",
		status: "stable",
		cli: "weibo-cli follow fans|fans-stream <uid>"
	},
	{
		id: "followings.my",
		service: "followings",
		methods: ["getMyFollowings", "streamMyFollowings"],
		sdk: "sdk.followings.getMyFollowings()",
		description: "当前用户关注列表",
		auth: "cookie",
		accountScoped: true,
		pagination: "page",
		status: "stable",
		cli: "weibo-cli follow my|my-stream"
	},
	{
		id: "favorites.list",
		service: "favorites",
		methods: ["listFavorites", "streamFavorites"],
		sdk: "sdk.favorites.listFavorites(uid)",
		description: "收藏夹（可客户端按标签过滤）",
		auth: "cookie",
		guestNote: "账号级数据；guest 不可用",
		accountScoped: true,
		pagination: "page",
		note: "上游 all_fav 忽略 uid，始终返回登录账号的收藏",
		status: "stable",
		cli: "weibo-cli favorite list|stream <uid>"
	},
	{
		id: "favorites.tags",
		service: "favorites",
		methods: ["getTags"],
		sdk: "sdk.favorites.getTags()",
		description: "收藏标签",
		auth: "cookie",
		guestNote: "账号级数据；guest 不可用",
		accountScoped: true,
		pagination: "none",
		status: "stable",
		cli: "weibo-cli favorite tags"
	},
	{
		id: "likes.list",
		service: "likes",
		methods: ["listByUserId", "streamByUserId"],
		sdk: "sdk.likes.listByUserId(uid)",
		description: "我赞过的微博",
		auth: "guest",
		guestPagination: "first_page",
		guestNote: "guest 模式仅 m 站第一页",
		pagination: "page",
		status: "stable",
		cli: "weibo-cli like list|stream <uid>"
	},
	{
		id: "commentHistory.mine",
		service: "commentHistory",
		methods: ["listMine", "streamMine"],
		sdk: "sdk.commentHistory.listMine()",
		description: "当前登录用户历史评论",
		auth: "cookie",
		guestNote: "账号级数据；guest 不可用",
		accountScoped: true,
		pagination: "max_id",
		note: "上游 myCmt 不接受 uid，始终返回登录账号的评论",
		status: "stable",
		cli: "weibo-cli comment mine|stream"
	},
	{
		id: "media.images",
		service: "media",
		methods: ["listImages", "streamImages"],
		sdk: "sdk.media.listImages(uid)",
		description: "用户图片墙",
		auth: "guest",
		guestPagination: "full",
		pagination: "since_id",
		status: "stable",
		cli: "weibo-cli media images <uid>"
	},
	{
		id: "media.videos",
		service: "media",
		methods: ["listVideos", "streamVideos"],
		sdk: "sdk.media.listVideos(uid)",
		description: "用户视频瀑布",
		auth: "guest",
		guestPagination: "full",
		pagination: "cursor",
		status: "stable",
		cli: "weibo-cli media videos <uid>"
	},
	{
		id: "media.albums",
		service: "media",
		methods: [
			"listAlbums",
			"listAlbumPhotos",
			"streamAlbumPhotos"
		],
		sdk: "sdk.media.listAlbums(uid)",
		description: "用户相册（相册列表 + since_id 分页照片）",
		auth: "guest",
		guestPagination: "full",
		pagination: "since_id",
		status: "stable",
		cli: "weibo-cli media albums|album",
		note: "containerId 来自 getImageWall?has_album=true（pc_profile_album）"
	},
	{
		id: "media.download",
		service: "media",
		methods: ["downloadTweetMedia", "downloadByMblogId"],
		sdk: "sdk.media.downloadByMblogId(mblogId, { dir })",
		description: "单条微博媒体下载",
		auth: "none",
		guestPagination: "none",
		pagination: "none",
		status: "stable",
		cli: "weibo-cli media download <mblogId>"
	},
	{
		id: "topics.list",
		service: "topics",
		methods: [
			"cates",
			"list",
			"stream"
		],
		sdk: "sdk.topics.list()",
		description: "超话分类 / 列表 / 关键词搜索",
		auth: "guest",
		guestPagination: "full",
		pagination: "page",
		status: "stable",
		cli: "weibo-cli topic cates|list|stream"
	},
	{
		id: "notifications.comments",
		service: "notifications",
		methods: ["listComments", "streamComments"],
		sdk: "sdk.notifications.listComments()",
		description: "评论通知",
		auth: "cookie",
		guestNote: "账号级数据；guest 不可用",
		accountScoped: true,
		pagination: "max_id",
		status: "stable",
		cli: "weibo-cli notification comments|comments-stream"
	},
	{
		id: "notifications.likes",
		service: "notifications",
		methods: ["listLikes", "streamLikes"],
		sdk: "sdk.notifications.listLikes()",
		description: "点赞通知",
		auth: "cookie",
		guestNote: "账号级数据；guest 不可用",
		accountScoped: true,
		pagination: "max_id",
		status: "stable",
		cli: "weibo-cli notification likes|likes-stream"
	},
	{
		id: "trends.hot",
		service: "trends",
		methods: ["hotBand"],
		sdk: "sdk.trends.hotBand()",
		description: "热搜 / 话题 / 文娱榜单",
		auth: "guest",
		guestPagination: "none",
		pagination: "none",
		status: "stable",
		cli: "weibo-cli trends"
	},
	{
		id: "search.users",
		service: "search",
		methods: ["searchUsers"],
		sdk: "sdk.search.searchUsers(query)",
		description: "公开关键词搜索用户",
		auth: "cookie",
		pagination: "page",
		status: "unavailable",
		cli: "weibo-cli search users",
		note: "上游接口失效，产品暂缓"
	},
	{
		id: "search.tweets",
		service: "search",
		methods: ["searchTweets"],
		sdk: "sdk.search.searchTweets(query)",
		description: "公开关键词搜索微博",
		auth: "cookie",
		pagination: "page",
		status: "unavailable",
		cli: "weibo-cli search tweets",
		note: "上游接口失效，产品暂缓"
	},
	{
		id: "archive.stream",
		service: "archive",
		methods: ["streamArchive"],
		sdk: "sdk.archive.streamArchive(uid, options)",
		description: "单账号归档流（可断点续传 / 增量 / 媒体）",
		auth: "cookie",
		guestNote: "guest 模式不支持完整归档",
		pagination: "mixed",
		status: "stable",
		cli: "weibo-cli archive <uid>"
	},
	{
		id: "archive.batch",
		service: "archive",
		methods: ["streamUsersArchive"],
		sdk: "sdk.archive.streamUsersArchive(uids, options)",
		description: "多账号批量归档",
		auth: "cookie",
		guestNote: "guest 模式不支持完整归档",
		pagination: "mixed",
		status: "stable",
		cli: "weibo-cli archive --uid-file <path>"
	},
	{
		id: "archive.user",
		service: "userArchive",
		methods: ["stream", "run"],
		sdk: "sdk.userArchive.run(uid, options)",
		description: "按时间范围归档一个用户：切片枚举 + 单条详情/长文/评论/楼中楼/转发补全，可续跑",
		auth: "cookie",
		guestNote: "guest 模式不支持完整归档",
		pagination: "mixed",
		status: "stable",
		cli: "weibo-cli archive user <uid>"
	},
	{
		id: "sdk.session",
		service: "sdk",
		methods: [
			"selfCheck",
			"getSession",
			"checkSession",
			"getGuestTokenStatus",
			"capabilities"
		],
		sdk: "sdk.getSession()",
		description: "会话自检、鉴权模式与能力发现（不额外发请求）",
		auth: "guest",
		guestPagination: "none",
		pagination: "none",
		status: "stable",
		cli: "weibo-cli whoami|capabilities"
	}
];
/** 返回能力清单（可按服务 / 状态过滤）。 */
function listCapabilities(filter = {}) {
	return WEIBO_CAPABILITIES.filter((capability) => {
		if (filter.service !== void 0 && capability.service !== filter.service) return false;
		if (filter.status !== void 0 && capability.status !== filter.status) return false;
		return true;
	});
}
//#endregion
//#region src/models/errors/WeiboSDKError.ts
/**
* 所有结构化错误的抽象基类。
*
* 统一契约（下游据此做重试 / 告警 / 分类）：
* - `code`：稳定的机器可读错误码（如 `API_NOT_OK`），**不随文案变化**
* - `level`：错误归属层（`transport` 网络层 / `protocol` 协议校验层 / `business` 业务语义层 / `storage` 本地存储层）
* - `retryable`：是否值得重试（仅网络类通常为 `true`）
* - `context`：排障用的结构化上下文（endpoint / args / ok / raw 等），不含敏感 Cookie
*/
var WeiboSDKError = class extends Error {
	context;
	/**
	* @param message 面向人的错误文案（可含 endpoint 等诊断信息）
	* @param context 结构化上下文（进 telemetry / 日志，不要放敏感信息）
	*/
	constructor(message, context) {
		super(message);
		this.context = context;
		this.name = this.constructor.name;
		Object.setPrototypeOf(this, new.target.prototype);
	}
};
//#endregion
//#region src/models/errors/BusinessError.ts
/**
* 微博接口返回了明确的失败（如 `ok !== 1`）。
*
* `context` 通常携带 `endpoint` / `args` / `ok` / `message` / `raw`；
* 属于业务语义失败，重试无意义（`retryable: false`）。
*/
var WeiboAPINotOkError = class extends WeiboSDKError {
	code = "API_NOT_OK";
	level = "business";
	retryable = false;
};
/**
* Cookie 失效/未登录导致的会话不可用。
*
* 由端点自定义的 `okPolicy.notOkError` 在识别到登录态缺失时抛出；
* 需要更新 Cookie 才能恢复，因此 `retryable: false`。
*/
var WeiboSessionExpiredError = class extends WeiboSDKError {
	code = "AUTH_SESSION_EXPIRED";
	level = "business";
	retryable = false;
};
//#endregion
//#region src/models/errors/ConfigError.ts
/**
* 调用方配置不合法（如缺少 `cookie`、依赖未注入）。
*
* `context.field` 指向出问题的配置项；属于调用方错误，重试无意义（`retryable: false`）。
*/
var InvalidConfigError = class extends WeiboSDKError {
	code = "CONFIG_INVALID";
	level = "business";
	retryable = false;
};
/**
* 续跑状态（journal）与本次运行配置不一致（uid / 范围 / 切片天数 / 内容选项 / 切片计划）。
*
* 继承 `InvalidConfigError`，`instanceof InvalidConfigError` 仍成立；`code` 单独区分，
* 调用方不必再从 `context.field` 反推是配置写错还是 journal 不匹配。
* `context.mismatch` 指向具体冲突的字段。
*/
var ResumeMismatchError = class extends InvalidConfigError {
	code = "RESUME_MISMATCH";
};
//#endregion
//#region src/models/errors/MediaError.ts
/**
* 媒体 CDN 传输层失败：5xx / 429 / 408 / 超时 / 连接重置 / 空闲超时 / 截断 / 零字节。
*
* `context.reason` 区分具体原因；`context.status` 为上游 HTTP 状态码（若适用）。
*/
var MediaDownloadError = class extends WeiboSDKError {
	code = "MEDIA_DOWNLOAD_FAILED";
	level = "transport";
	retryable = true;
};
/**
* 媒体响应不可接受：HTML/JSON 错误页、类型族不符、超过字节上限、非法重定向、非 2xx 不可重试码。
*/
var MediaInvalidResponseError = class extends WeiboSDKError {
	code = "MEDIA_BAD_RESPONSE";
	level = "protocol";
	retryable = false;
};
/**
* 本地落盘失败：mkdir / write / rename / unlink（ENOSPC、EACCES、EPERM、EBUSY 等）。
*
* 存储错误不可重试，且会停止后续媒体调度，避免继续写坏磁盘。
*/
var MediaStorageError = class extends WeiboSDKError {
	code = "MEDIA_STORAGE_FAILED";
	level = "storage";
	retryable = false;
};
//#endregion
//#region src/models/errors/ProtocolError.ts
/**
* 上游响应不符合预期契约：非 JSON 对象（登录页 / 风控页 / 端点下线）或 Zod schema 校验失败。
*
* `context` 携带 `endpoint` / `args` / `raw`（非 JSON 时截断为前 200 字符）/ `zodIssues`；
* 属于协议层失败，同一请求重试通常仍失败（`retryable: false`）。
*/
var UnexpectedAPIResponseError = class extends WeiboSDKError {
	code = "API_BAD_RESPONSE";
	level = "protocol";
	retryable = false;
};
//#endregion
//#region src/models/errors/TransportError.ts
/**
* 请求超时（axios `ECONNABORTED` / `ETIMEDOUT`）。
*
* `context.code` 保留底层 axios 错误码；传输层错误可重试（`retryable: true`）。
*/
var ConnectionTimeoutError = class extends WeiboSDKError {
	code = "NET_TIMEOUT";
	level = "transport";
	retryable = true;
};
/**
* 网络请求失败（DNS / 连接被拒 / 非 2xx 等）。
*
* `context` 携带 `status` / `data`（若上游有响应体）；可重试（`retryable: true`）。
*/
var NetworkRequestError = class extends WeiboSDKError {
	code = "NET_REQUEST_FAILED";
	level = "transport";
	retryable = true;
};
/**
* 上游明确拒绝了请求（HTTP 4xx，除 429 / 432 与访客 403 登录门控）。
*
* 参数不合法、资源不存在、权限不足都属于这一类：重发同一个请求不会变好，
* 所以 `retryable` 是 `false`。判断下一步看 `context.status`：
* 400 / 422 多为参数问题，401 / 403 多为登录态或权限，404 多为 id 不存在。
*
* `context` 携带 `status` / `data` / `endpoint` / `message`（上游提示文案）。
*/
var UpstreamRejectedError = class extends WeiboSDKError {
	code = "UPSTREAM_REJECTED";
	level = "transport";
	retryable = false;
};
/**
* 上游限流 / 风控：HTTP **432**（微博风控）或 **429**（Too Many Requests）。
*
* 归类为 `transport`：错误由 HTTP 状态码直接判定，与其余传输层错误同处「可重试」组；
* 与业务语义错误（`ok !== 1`）不同，退避后重试通常能恢复。
*
* `context` 携带：
* - `status`：HTTP 状态码（432 / 429）
* - `retryAfterMs`：`Retry-After` 头解析结果（秒或 HTTP date），缺失时不出现
* - `attempt`：这是第几次尝试（1 = 首次请求）
* - `message`：响应体内的上游提示（若可解析）
*
* 命中后 `FetcherService` 会同步暂停全局令牌桶，避免并发请求同时撞墙。
*/
var RateLimitError = class extends WeiboSDKError {
	code = "RATE_LIMITED";
	level = "transport";
	retryable = true;
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/bind.js
/**
* Create a bound version of a function with a specified `this` context
*
* @param {Function} fn - The function to bind
* @param {*} thisArg - The value to be passed as the `this` parameter
* @returns {Function} A new function that will call the original function with the specified `this` context
*/
function bind(fn, thisArg) {
	return function wrap() {
		return fn.apply(thisArg, arguments);
	};
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/utils.js
const { toString } = Object.prototype;
const { getPrototypeOf } = Object;
const { iterator, toStringTag } = Symbol;
const hasOwnProperty = (({ hasOwnProperty }) => (obj, prop) => hasOwnProperty.call(obj, prop))(Object.prototype);
const isUnsafeObjectKey = (prop) => typeof prop === "string" && (prop === "__proto__" || prop === "constructor" || prop === "prototype");
/**
* Determine whether an inherited object must be treated as a shared-prototype
* boundary. Cross-realm Object.prototype objects cannot be distinguished
* reliably from application-created null-prototype objects because their
* properties are mutable, so all inherited terminal prototypes are excluded
* as a fail-closed boundary. A null-prototype source still keeps its own
* properties, as produced by mergeConfig and other safe materialization paths.
*
* @param {*} obj The object to inspect
* @param {*} prototype The object's prototype
* @param {boolean} source Whether obj is the original traversal source
*
* @returns {boolean} True when obj is a safe prototype traversal boundary
*/
const isPrototypeBoundary = (obj, prototype, source) => obj === Object.prototype || !source && prototype === null;
/**
* Determine whether an object can retain its identity through code paths that
* add, replace, and remove config properties without bypassing unsafe-key
* filtering. Immutable objects, unsafe-key-bearing objects, and objects with
* accessor or restricted data properties must be materialized instead.
*
* @param {*} obj The object to inspect
*
* @returns {boolean} True when every own property is safe and fully mutable
*/
const isSafeAndFullyMutable = (obj) => {
	if (!Object.isExtensible(obj)) return false;
	const props = Object.getOwnPropertyNames(obj);
	if (Object.getOwnPropertySymbols) props.push(...Object.getOwnPropertySymbols(obj));
	return props.every((prop) => {
		if (isUnsafeObjectKey(prop)) return false;
		const descriptor = Object.getOwnPropertyDescriptor(obj, prop);
		return !!descriptor && descriptor.configurable && descriptor.writable === true;
	});
};
/**
* Walk the prototype chain (excluding the source realm's Object.prototype)
* looking for an own `prop`. This distinguishes genuine own/inherited members
* — including class accessors and template prototypes — from members injected
* via Object.prototype pollution (e.g. `Object.prototype.username = '...'`),
* which live on Object.prototype itself and are therefore never matched.
*
* @param {*} thing The value whose chain to inspect
* @param {string|symbol} prop The property key to look for
*
* @returns {boolean} True when `prop` is owned below Object.prototype
*/
const hasOwnInPrototypeChain = (thing, prop) => {
	let obj = thing;
	const seen = [];
	while (obj != null) {
		if (seen.indexOf(obj) !== -1) return false;
		seen.push(obj);
		const prototype = getPrototypeOf(obj);
		if (isPrototypeBoundary(obj, prototype, obj === thing)) return false;
		if (hasOwnProperty(obj, prop)) return true;
		obj = prototype;
	}
	return false;
};
/**
* Read `obj[prop]` only when it is safe from Object.prototype pollution. Own
* properties and members inherited from a non-Object.prototype source (a class
* instance or template object) are honored; a value reachable only through a
* polluted Object.prototype is ignored and `undefined` is returned.
*
* @param {*} obj The source object
* @param {string|symbol} prop The property key to read
*
* @returns {*} The resolved value, or undefined when unsafe/absent
*/
const getSafeProp = (obj, prop) => obj != null && hasOwnInPrototypeChain(obj, prop) ? obj[prop] : void 0;
/**
* Flatten an object and its application-defined prototype chain into a
* null-prototype object. Members inherited only from the source realm's
* Object.prototype are deliberately excluded, while class/template members
* below that boundary are preserved.
*
* @param {*} thing The value to flatten
*
* @returns {*} A null-prototype copy, or the original value when it is already
* structurally safe or is not an object
*/
const toSafeFlatObject = (thing) => {
	if (thing == null || typeof thing !== "object" && typeof thing !== "function") return thing;
	const sourcePrototype = getPrototypeOf(thing);
	if (sourcePrototype === null && isSafeAndFullyMutable(thing)) return thing;
	const result = Object.create(null);
	const merged = Object.create(null);
	const seen = [];
	let current = thing;
	while (current != null) {
		if (seen.indexOf(current) !== -1) break;
		seen.push(current);
		const prototype = current === thing ? sourcePrototype : getPrototypeOf(current);
		if (isPrototypeBoundary(current, prototype, current === thing)) break;
		const props = Object.getOwnPropertyNames(current);
		if (Object.getOwnPropertySymbols) props.push(...Object.getOwnPropertySymbols(current));
		for (const prop of props) {
			if (isUnsafeObjectKey(prop)) continue;
			if (!hasOwnProperty(merged, prop)) {
				result[prop] = thing[prop];
				merged[prop] = true;
			}
		}
		current = prototype;
	}
	return result;
};
const kindOf = ((cache) => (thing) => {
	const str = toString.call(thing);
	return cache[str] || (cache[str] = str.slice(8, -1).toLowerCase());
})(Object.create(null));
const kindOfTest = (type) => {
	type = type.toLowerCase();
	return (thing) => kindOf(thing) === type;
};
const typeOfTest = (type) => (thing) => typeof thing === type;
/**
* Determine if a value is a non-null object
*
* @param {Object} val The value to test
*
* @returns {boolean} True if value is an Array, otherwise false
*/
const { isArray } = Array;
/**
* Determine if a value is undefined
*
* @param {*} val The value to test
*
* @returns {boolean} True if the value is undefined, otherwise false
*/
const isUndefined = typeOfTest("undefined");
/**
* Determine if a value is a Buffer
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a Buffer, otherwise false
*/
function isBuffer(val) {
	return val !== null && !isUndefined(val) && val.constructor !== null && !isUndefined(val.constructor) && isFunction$1(val.constructor.isBuffer) && val.constructor.isBuffer(val);
}
/**
* Determine if a value is an ArrayBuffer
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is an ArrayBuffer, otherwise false
*/
const isArrayBuffer = kindOfTest("ArrayBuffer");
/**
* Determine if a value is a view on an ArrayBuffer
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a view on an ArrayBuffer, otherwise false
*/
function isArrayBufferView(val) {
	let result;
	if (typeof ArrayBuffer !== "undefined" && ArrayBuffer.isView) result = ArrayBuffer.isView(val);
	else result = val && val.buffer && isArrayBuffer(val.buffer);
	return result;
}
/**
* Determine if a value is a String
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a String, otherwise false
*/
const isString = typeOfTest("string");
/**
* Determine if a value is a Function
*
* @param {*} val The value to test
* @returns {boolean} True if value is a Function, otherwise false
*/
const isFunction$1 = typeOfTest("function");
/**
* Determine if a value is a Number
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a Number, otherwise false
*/
const isNumber = typeOfTest("number");
/**
* Determine if a value is an Object
*
* @param {*} thing The value to test
*
* @returns {boolean} True if value is an Object, otherwise false
*/
const isObject$1 = (thing) => thing !== null && typeof thing === "object";
/**
* Determine if a value is a Boolean
*
* @param {*} thing The value to test
* @returns {boolean} True if value is a Boolean, otherwise false
*/
const isBoolean = (thing) => thing === true || thing === false;
/**
* Determine if a value is a plain Object
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a plain Object, otherwise false
*/
const isPlainObject$1 = (val) => {
	if (!isObject$1(val)) return false;
	const prototype = getPrototypeOf(val);
	return (prototype === null || prototype === Object.prototype || getPrototypeOf(prototype) === null) && !hasOwnInPrototypeChain(val, toStringTag) && !hasOwnInPrototypeChain(val, iterator);
};
/**
* Determine if a value is an empty object (safely handles Buffers)
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is an empty object, otherwise false
*/
const isEmptyObject = (val) => {
	if (!isObject$1(val) || isBuffer(val)) return false;
	try {
		return Object.keys(val).length === 0 && Object.getPrototypeOf(val) === Object.prototype;
	} catch (e) {
		return false;
	}
};
/**
* Determine if a value is a Date
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a Date, otherwise false
*/
const isDate = kindOfTest("Date");
/**
* Determine if a value is a File
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a File, otherwise false
*/
const isFile = kindOfTest("File");
/**
* Determine if a value is a React Native Blob
* React Native "blob": an object with a `uri` attribute. Optionally, it can
* also have a `name` and `type` attribute to specify filename and content type
*
* @see https://github.com/facebook/react-native/blob/26684cf3adf4094eb6c405d345a75bf8c7c0bf88/Libraries/Network/FormData.js#L68-L71
*
* @param {*} value The value to test
*
* @returns {boolean} True if value is a React Native Blob, otherwise false
*/
const isReactNativeBlob = (value) => {
	return !!(value && typeof value.uri !== "undefined");
};
/**
* Determine if environment is React Native
* ReactNative `FormData` has a non-standard `getParts()` method
*
* @param {*} formData The formData to test
*
* @returns {boolean} True if environment is React Native, otherwise false
*/
const isReactNative = (formData) => formData && typeof formData.getParts !== "undefined";
/**
* Determine if a value is a Blob
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a Blob, otherwise false
*/
const isBlob = kindOfTest("Blob");
/**
* Determine if a value is a FileList
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a FileList, otherwise false
*/
const isFileList = kindOfTest("FileList");
const isSet = kindOfTest("Set");
/**
* Determine if a value is a Stream
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a Stream, otherwise false
*/
const isStream = (val) => isObject$1(val) && isFunction$1(val.pipe);
/**
* Determine if a value is a FormData
*
* @param {*} thing The value to test
*
* @returns {boolean} True if value is an FormData, otherwise false
*/
function getGlobal() {
	if (typeof globalThis !== "undefined") return globalThis;
	if (typeof self !== "undefined") return self;
	if (typeof window !== "undefined") return window;
	if (typeof global !== "undefined") return global;
	return {};
}
const G = getGlobal();
const FormDataCtor = typeof G.FormData !== "undefined" ? G.FormData : void 0;
const isFormData = (thing) => {
	if (!thing) return false;
	if (FormDataCtor && thing instanceof FormDataCtor) return true;
	const proto = getPrototypeOf(thing);
	if (!proto || proto === Object.prototype) return false;
	if (!isFunction$1(thing.append)) return false;
	const kind = kindOf(thing);
	return kind === "formdata" || kind === "object" && isFunction$1(thing.toString) && thing.toString() === "[object FormData]";
};
/**
* Determine if a value is a URLSearchParams object
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a URLSearchParams object, otherwise false
*/
const isURLSearchParams = kindOfTest("URLSearchParams");
const [isReadableStream, isRequest, isResponse, isHeaders] = [
	"ReadableStream",
	"Request",
	"Response",
	"Headers"
].map(kindOfTest);
/**
* Trim excess whitespace off the beginning and end of a string
*
* @param {String} str The String to trim
*
* @returns {String} The String freed of excess whitespace
*/
const trim = (str) => {
	return str.trim ? str.trim() : str.replace(/^[\s\uFEFF\xA0]+|[\s\uFEFF\xA0]+$/g, "");
};
/**
* Iterate over an Array or an Object invoking a function for each item.
*
* If `obj` is an Array callback will be called passing
* the value, index, and complete array for each item.
*
* If 'obj' is an Object callback will be called passing
* the value, key, and complete object for each property.
*
* @param {Object|Array<unknown>} obj The object to iterate
* @param {Function} fn The callback to invoke for each item
*
* @param {Object} [options]
* @param {Boolean} [options.allOwnKeys = false]
* @returns {any}
*/
function forEach(obj, fn, { allOwnKeys = false } = {}) {
	if (obj === null || typeof obj === "undefined") return;
	let i;
	let l;
	if (typeof obj !== "object") obj = [obj];
	if (isArray(obj)) for (i = 0, l = obj.length; i < l; i++) fn.call(null, obj[i], i, obj);
	else {
		if (isBuffer(obj)) return;
		const keys = allOwnKeys ? Object.getOwnPropertyNames(obj) : Object.keys(obj);
		const len = keys.length;
		let key;
		for (i = 0; i < len; i++) {
			key = keys[i];
			fn.call(null, obj[key], key, obj);
		}
	}
}
/**
* Finds a key in an object, case-insensitive, returning the actual key name.
* Returns null if the object is a Buffer or if no match is found.
*
* @param {Object} obj - The object to search.
* @param {string} key - The key to find (case-insensitive).
* @returns {?string} The actual key name if found, otherwise null.
*/
function findKey(obj, key) {
	if (isBuffer(obj)) return null;
	key = key.toLowerCase();
	const keys = Object.keys(obj);
	let i = keys.length;
	let _key;
	while (i-- > 0) {
		_key = keys[i];
		if (key === _key.toLowerCase()) return _key;
	}
	return null;
}
const _global = (() => {
	if (typeof globalThis !== "undefined") return globalThis;
	return typeof self !== "undefined" ? self : typeof window !== "undefined" ? window : global;
})();
const isContextDefined = (context) => !isUndefined(context) && context !== _global;
/**
* Accepts varargs expecting each argument to be an object, then
* immutably merges the properties of each object and returns result.
*
* When multiple objects contain the same key the later object in
* the arguments list will take precedence.
*
* Example:
*
* ```js
* const result = merge({foo: 123}, {foo: 456});
* console.log(result.foo); // outputs 456
* ```
*
* @param {Object} obj1 Object to merge
*
* @returns {Object} Result of all merge properties
*/
function merge$1(...objs) {
	const { caseless, skipUndefined } = isContextDefined(this) && this || {};
	const result = {};
	const assignValue = (val, key) => {
		if (key === "__proto__" || key === "constructor" || key === "prototype") return;
		const targetKey = caseless && typeof key === "string" && findKey(result, key) || key;
		const existing = hasOwnProperty(result, targetKey) ? result[targetKey] : void 0;
		if (isPlainObject$1(existing) && isPlainObject$1(val)) result[targetKey] = merge$1(existing, val);
		else if (isPlainObject$1(val)) result[targetKey] = merge$1({}, val);
		else if (isArray(val)) result[targetKey] = val.slice();
		else if (!skipUndefined || !isUndefined(val)) result[targetKey] = val;
	};
	for (let i = 0, l = objs.length; i < l; i++) {
		const source = objs[i];
		if (!source || isBuffer(source)) continue;
		forEach(source, assignValue);
		if (typeof source !== "object" || isArray(source)) continue;
		const symbols = Object.getOwnPropertySymbols(source);
		for (let j = 0; j < symbols.length; j++) {
			const symbol = symbols[j];
			if (propertyIsEnumerable.call(source, symbol)) assignValue(source[symbol], symbol);
		}
	}
	return result;
}
/**
* Extends object a by mutably adding to it the properties of object b.
*
* @param {Object} a The object to be extended
* @param {Object} b The object to copy properties from
* @param {Object} thisArg The object to bind function to
*
* @param {Object} [options]
* @param {Boolean} [options.allOwnKeys]
* @returns {Object} The resulting value of object a
*/
const extend$1 = (a, b, thisArg, { allOwnKeys } = {}) => {
	forEach(b, (val, key) => {
		if (thisArg && isFunction$1(val)) Object.defineProperty(a, key, {
			__proto__: null,
			value: bind(val, thisArg),
			writable: true,
			enumerable: true,
			configurable: true
		});
		else Object.defineProperty(a, key, {
			__proto__: null,
			value: val,
			writable: true,
			enumerable: true,
			configurable: true
		});
	}, { allOwnKeys });
	return a;
};
/**
* Remove byte order marker. This catches EF BB BF (the UTF-8 BOM)
*
* @param {string} content with BOM
*
* @returns {string} content value without BOM
*/
const stripBOM = (content) => {
	if (content.charCodeAt(0) === 65279) content = content.slice(1);
	return content;
};
/**
* Inherit the prototype methods from one constructor into another
* @param {function} constructor
* @param {function} superConstructor
* @param {object} [props]
* @param {object} [descriptors]
*
* @returns {void}
*/
const inherits = (constructor, superConstructor, props, descriptors) => {
	constructor.prototype = Object.create(superConstructor.prototype, descriptors);
	Object.defineProperty(constructor.prototype, "constructor", {
		__proto__: null,
		value: constructor,
		writable: true,
		enumerable: false,
		configurable: true
	});
	Object.defineProperty(constructor, "super", {
		__proto__: null,
		value: superConstructor.prototype
	});
	props && Object.assign(constructor.prototype, props);
};
/**
* Resolve object with deep prototype chain to a flat object
* @param {Object} sourceObj source object
* @param {Object} [destObj]
* @param {Function|Boolean} [filter]
* @param {Function} [propFilter]
*
* @returns {Object}
*/
const toFlatObject = (sourceObj, destObj, filter, propFilter) => {
	let props;
	let i;
	let prop;
	const merged = {};
	destObj = destObj || {};
	if (sourceObj == null) return destObj;
	do {
		props = Object.getOwnPropertyNames(sourceObj);
		i = props.length;
		while (i-- > 0) {
			prop = props[i];
			if ((!propFilter || propFilter(prop, sourceObj, destObj)) && !merged[prop]) {
				destObj[prop] = sourceObj[prop];
				merged[prop] = true;
			}
		}
		sourceObj = filter !== false && getPrototypeOf(sourceObj);
	} while (sourceObj && (!filter || filter(sourceObj, destObj)) && sourceObj !== Object.prototype);
	return destObj;
};
/**
* Determines whether a string ends with the characters of a specified string
*
* @param {String} str
* @param {String} searchString
* @param {Number} [position= 0]
*
* @returns {boolean}
*/
const endsWith = (str, searchString, position) => {
	str = String(str);
	if (position === void 0 || position > str.length) position = str.length;
	position -= searchString.length;
	const lastIndex = str.indexOf(searchString, position);
	return lastIndex !== -1 && lastIndex === position;
};
/**
* Returns new array from array like object or null if failed
*
* @param {*} [thing]
*
* @returns {?Array}
*/
const toArray = (thing) => {
	if (!thing) return null;
	if (isArray(thing)) return thing;
	let i = thing.length;
	if (!isNumber(i)) return null;
	const arr = new Array(i);
	while (i-- > 0) arr[i] = thing[i];
	return arr;
};
/**
* Checking if the Uint8Array exists and if it does, it returns a function that checks if the
* thing passed in is an instance of Uint8Array
*
* @param {TypedArray}
*
* @returns {Array}
*/
const isTypedArray = ((TypedArray) => {
	return (thing) => {
		return TypedArray && thing instanceof TypedArray;
	};
})(typeof Uint8Array !== "undefined" && getPrototypeOf(Uint8Array));
/**
* For each entry in the object, call the function with the key and value.
*
* @param {Object<any, any>} obj - The object to iterate over.
* @param {Function} fn - The function to call for each entry.
*
* @returns {void}
*/
const forEachEntry = (obj, fn) => {
	const _iterator = (obj && obj[iterator]).call(obj);
	let result;
	while ((result = _iterator.next()) && !result.done) {
		const pair = result.value;
		fn.call(obj, pair[0], pair[1]);
	}
};
/**
* It takes a regular expression and a string, and returns an array of all the matches
*
* @param {string} regExp - The regular expression to match against.
* @param {string} str - The string to search.
*
* @returns {Array<boolean>}
*/
const matchAll = (regExp, str) => {
	let matches;
	const arr = [];
	while ((matches = regExp.exec(str)) !== null) arr.push(matches);
	return arr;
};
const isHTMLForm = kindOfTest("HTMLFormElement");
const toCamelCase = (str) => {
	return str.toLowerCase().replace(/[-_\s]([a-z\d])(\w*)/g, function replacer(m, p1, p2) {
		return p1.toUpperCase() + p2;
	});
};
const { propertyIsEnumerable } = Object.prototype;
/**
* Determine if a value is a RegExp object
*
* @param {*} val The value to test
*
* @returns {boolean} True if value is a RegExp object, otherwise false
*/
const isRegExp = kindOfTest("RegExp");
const reduceDescriptors = (obj, reducer) => {
	const descriptors = Object.getOwnPropertyDescriptors(obj);
	const reducedDescriptors = {};
	forEach(descriptors, (descriptor, name) => {
		let ret;
		if ((ret = reducer(descriptor, name, obj)) !== false) reducedDescriptors[name] = ret || descriptor;
	});
	Object.defineProperties(obj, reducedDescriptors);
};
/**
* Makes all methods read-only
* @param {Object} obj
*/
const freezeMethods = (obj) => {
	reduceDescriptors(obj, (descriptor, name) => {
		if (isFunction$1(obj) && [
			"arguments",
			"caller",
			"callee"
		].includes(name)) return false;
		const value = obj[name];
		if (!isFunction$1(value)) return;
		descriptor.enumerable = false;
		if ("writable" in descriptor) {
			descriptor.writable = false;
			return;
		}
		if (!descriptor.set) descriptor.set = () => {
			throw Error("Can not rewrite read-only method '" + name + "'");
		};
	});
};
/**
* Converts an array or a delimited string into an object set with values as keys and true as values.
* Useful for fast membership checks.
*
* @param {Array|string} arrayOrString - The array or string to convert.
* @param {string} delimiter - The delimiter to use if input is a string.
* @returns {Object} An object with keys from the array or string, values set to true.
*/
const toObjectSet = (arrayOrString, delimiter) => {
	const obj = {};
	const define = (arr) => {
		arr.forEach((value) => {
			obj[value] = true;
		});
	};
	isArray(arrayOrString) ? define(arrayOrString) : define(String(arrayOrString).split(delimiter));
	return obj;
};
const noop$1 = () => {};
const toFiniteNumber = (value, defaultValue) => {
	return value != null && Number.isFinite(value = +value) ? value : defaultValue;
};
/**
* If the thing is a FormData object, return true, otherwise return false.
*
* @param {unknown} thing - The thing to check.
*
* @returns {boolean}
*/
function isSpecCompliantForm(thing) {
	return !!(thing && isFunction$1(thing.append) && thing[toStringTag] === "FormData" && thing[iterator]);
}
/**
* Recursively converts an object to a JSON-compatible object, handling circular references and Buffers.
*
* @param {Object} obj - The object to convert.
* @returns {Object} The JSON-compatible object.
*/
const toJSONObject = (obj) => {
	const visited = /* @__PURE__ */ new WeakSet();
	const visit = (source) => {
		if (isObject$1(source)) {
			if (visited.has(source)) return;
			if (isBuffer(source)) return source;
			if (!("toJSON" in source)) {
				visited.add(source);
				let target;
				if (isSet(source)) {
					target = [];
					for (const value of source) {
						const reducedValue = visit(value);
						!isUndefined(reducedValue) && target.push(reducedValue);
					}
				} else {
					target = isArray(source) ? [] : {};
					forEach(source, (value, key) => {
						const reducedValue = visit(value);
						!isUndefined(reducedValue) && (target[key] = reducedValue);
					});
				}
				visited.delete(source);
				return target;
			}
		}
		return source;
	};
	return visit(obj);
};
/**
* Determines if a value is an async function.
*
* @param {*} thing - The value to test.
* @returns {boolean} True if value is an async function, otherwise false.
*/
const isAsyncFn = kindOfTest("AsyncFunction");
/**
* Determines if a value is thenable (has then and catch methods).
*
* @param {*} thing - The value to test.
* @returns {boolean} True if value is thenable, otherwise false.
*/
const isThenable = (thing) => thing && (isObject$1(thing) || isFunction$1(thing)) && isFunction$1(thing.then) && isFunction$1(thing.catch);
/**
* Provides a cross-platform setImmediate implementation.
* Uses native setImmediate if available, otherwise falls back to postMessage or setTimeout.
*
* @param {boolean} setImmediateSupported - Whether setImmediate is supported.
* @param {boolean} postMessageSupported - Whether postMessage is supported.
* @returns {Function} A function to schedule a callback asynchronously.
*/
const _setImmediate = ((setImmediateSupported, postMessageSupported) => {
	if (setImmediateSupported) return setImmediate;
	return postMessageSupported ? ((token, callbacks) => {
		_global.addEventListener("message", ({ source, data }) => {
			if (source === _global && data === token) callbacks.length && callbacks.shift()();
		}, false);
		return (cb) => {
			callbacks.push(cb);
			_global.postMessage(token, "*");
		};
	})(`axios@${Math.random()}`, []) : (cb) => setTimeout(cb);
})(typeof setImmediate === "function", isFunction$1(_global.postMessage));
/**
* Schedules a microtask or asynchronous callback as soon as possible.
* Uses queueMicrotask if available, otherwise falls back to process.nextTick or _setImmediate.
*
* @type {Function}
*/
const asap = typeof queueMicrotask !== "undefined" ? queueMicrotask.bind(_global) : typeof process !== "undefined" && process.nextTick || _setImmediate;
const isIterable = (thing) => thing != null && isFunction$1(thing[iterator]);
/**
* Determine if a value is iterable via an iterator that is NOT sourced solely
* from a polluted Object.prototype. Use this instead of `isIterable` whenever
* the iterable comes from untrusted input (e.g. user-supplied header sources),
* so `Object.prototype[Symbol.iterator] = ...` cannot turn an ordinary object
* into an attacker-controlled entries iterator.
*
* @param {*} thing The value to test
*
* @returns {boolean} True if value has a non-polluted iterator
*/
const isSafeIterable = (thing) => thing != null && hasOwnInPrototypeChain(thing, iterator) && isIterable(thing);
var utils_default = {
	isArray,
	isArrayBuffer,
	isBuffer,
	isFormData,
	isArrayBufferView,
	isString,
	isNumber,
	isBoolean,
	isObject: isObject$1,
	isPlainObject: isPlainObject$1,
	isEmptyObject,
	isReadableStream,
	isRequest,
	isResponse,
	isHeaders,
	isUndefined,
	isDate,
	isFile,
	isReactNativeBlob,
	isReactNative,
	isBlob,
	isRegExp,
	isFunction: isFunction$1,
	isStream,
	isURLSearchParams,
	isTypedArray,
	isFileList,
	forEach,
	merge: merge$1,
	extend: extend$1,
	trim,
	stripBOM,
	inherits,
	toFlatObject,
	kindOf,
	kindOfTest,
	endsWith,
	toArray,
	forEachEntry,
	matchAll,
	isHTMLForm,
	hasOwnProperty,
	hasOwnProp: hasOwnProperty,
	hasOwnInPrototypeChain,
	getSafeProp,
	toSafeFlatObject,
	reduceDescriptors,
	freezeMethods,
	toObjectSet,
	toCamelCase,
	noop: noop$1,
	toFiniteNumber,
	findKey,
	global: _global,
	isContextDefined,
	isSpecCompliantForm,
	toJSONObject,
	isAsyncFn,
	isThenable,
	setImmediate: _setImmediate,
	asap,
	isIterable,
	isSafeIterable
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/parseHeaders.js
const ignoreDuplicateOf = utils_default.toObjectSet([
	"age",
	"authorization",
	"content-length",
	"content-type",
	"etag",
	"expires",
	"from",
	"host",
	"if-modified-since",
	"if-unmodified-since",
	"last-modified",
	"location",
	"max-forwards",
	"proxy-authorization",
	"referer",
	"retry-after",
	"user-agent"
]);
/**
* Parse headers into an object
*
* ```
* Date: Wed, 27 Aug 2014 08:58:49 GMT
* Content-Type: application/json
* Connection: keep-alive
* Transfer-Encoding: chunked
* ```
*
* @param {String} rawHeaders Headers needing to be parsed
*
* @returns {Object} Headers parsed into an object
*/
var parseHeaders_default = (rawHeaders) => {
	const parsed = {};
	let key;
	let val;
	let i;
	rawHeaders && rawHeaders.split("\n").forEach(function parser(line) {
		i = line.indexOf(":");
		key = line.substring(0, i).trim().toLowerCase();
		val = line.substring(i + 1).trim();
		const hasKey = utils_default.hasOwnProp(parsed, key);
		if (!key || hasKey && utils_default.hasOwnProp(ignoreDuplicateOf, key)) return;
		if (key === "set-cookie") {
			if (hasKey) parsed[key].push(val);
			else parsed[key] = [val];
		} else parsed[key] = hasKey ? parsed[key] + ", " + val : val;
	});
	return parsed;
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/sanitizeHeaderValue.js
function trimSPorHTAB(str) {
	let start = 0;
	let end = str.length;
	while (start < end) {
		const code = str.charCodeAt(start);
		if (code !== 9 && code !== 32) break;
		start += 1;
	}
	while (end > start) {
		const code = str.charCodeAt(end - 1);
		if (code !== 9 && code !== 32) break;
		end -= 1;
	}
	return start === 0 && end === str.length ? str : str.slice(start, end);
}
const INVALID_UNICODE_HEADER_VALUE_CHARS = /* @__PURE__ */ new RegExp("[\\u0000-\\u0008\\u000a-\\u001f\\u007f]+", "g");
const INVALID_BYTE_STRING_HEADER_VALUE_CHARS = /* @__PURE__ */ new RegExp("[^\\u0009\\u0020-\\u007e\\u0080-\\u00ff]+", "g");
function sanitizeValue(value, invalidChars) {
	if (utils_default.isArray(value)) return value.map((item) => sanitizeValue(item, invalidChars));
	return trimSPorHTAB(String(value).replace(invalidChars, ""));
}
const sanitizeHeaderValue = (value) => sanitizeValue(value, INVALID_UNICODE_HEADER_VALUE_CHARS);
const sanitizeByteStringHeaderValue = (value) => sanitizeValue(value, INVALID_BYTE_STRING_HEADER_VALUE_CHARS);
function toByteStringHeaderObject(headers) {
	const byteStringHeaders = Object.create(null);
	utils_default.forEach(headers.toJSON(), (value, header) => {
		byteStringHeaders[header] = sanitizeByteStringHeaderValue(value);
	});
	return byteStringHeaders;
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/core/AxiosHeaders.js
const $internals$1 = Symbol("internals");
function normalizeHeader$1(header) {
	return header && String(header).trim().toLowerCase();
}
function normalizeValue(value) {
	if (value === false || value == null) return value;
	return utils_default.isArray(value) ? value.map(normalizeValue) : sanitizeHeaderValue(String(value));
}
function parseTokens(str) {
	const tokens = Object.create(null);
	const tokensRE = /([^\s,;=]+)\s*(?:=\s*([^,;]+))?/g;
	let match;
	while (match = tokensRE.exec(str)) tokens[match[1]] = match[2];
	return tokens;
}
const parameterNameRE = /^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$/;
function trimOWS(value) {
	let start = 0;
	let end = value.length;
	while (start < end) {
		const code = value.charCodeAt(start);
		if (code !== 9 && code !== 32) break;
		start += 1;
	}
	while (end > start) {
		const code = value.charCodeAt(end - 1);
		if (code !== 9 && code !== 32) break;
		end -= 1;
	}
	return start === 0 && end === value.length ? value : value.slice(start, end);
}
function decodeQuotedString(value) {
	const last = value.length - 1;
	if (last < 1 || value.charCodeAt(0) !== 34 || value.charCodeAt(last) !== 34) return value;
	let decoded = "";
	for (let i = 1; i < last; i++) {
		const code = value.charCodeAt(i);
		if (code === 34) return value;
		if (code === 92) {
			i += 1;
			if (i >= last) return value;
		}
		decoded += value[i];
	}
	return decoded;
}
function parseParameters(value) {
	const parameters = Object.create(null);
	const str = String(value);
	let start = 0;
	let quoted = false;
	let escaped = false;
	function parseParameter(end) {
		const part = trimOWS(str.slice(start, end));
		const equals = part.indexOf("=");
		if (equals < 1) return;
		const name = trimOWS(part.slice(0, equals));
		if (!parameterNameRE.test(name)) return;
		const normalizedName = name.toLowerCase();
		if (normalizedName === "__proto__" || normalizedName === "constructor" || normalizedName === "prototype") return;
		const parameterValue = trimOWS(part.slice(equals + 1));
		parameters[normalizedName] = decodeQuotedString(parameterValue);
	}
	for (let i = 0; i < str.length; i++) {
		const code = str.charCodeAt(i);
		if (quoted) {
			if (escaped) escaped = false;
			else if (code === 92) escaped = true;
			else if (code === 34) quoted = false;
		} else if (code === 34) quoted = true;
		else if (code === 44 || code === 59) {
			parseParameter(i);
			start = i + 1;
		}
	}
	parseParameter(str.length);
	return parameters;
}
const isValidHeaderName = (str) => /^[-_a-zA-Z0-9^`|~,!#$%&'*+.]+$/.test(str.trim());
function matchHeaderValue(context, value, header, filter, isHeaderNameFilter) {
	if (utils_default.isFunction(filter)) return filter.call(this, value, header);
	if (isHeaderNameFilter) value = header;
	if (!utils_default.isString(value)) return;
	if (utils_default.isString(filter)) return value.indexOf(filter) !== -1;
	if (utils_default.isRegExp(filter)) return filter.test(value);
}
function formatHeader(header) {
	return header.trim().toLowerCase().replace(/([a-z\d])(\w*)/g, (w, char, str) => {
		return char.toUpperCase() + str;
	});
}
function buildAccessors(obj, header) {
	const accessorName = utils_default.toCamelCase(" " + header);
	[
		"get",
		"set",
		"has"
	].forEach((methodName) => {
		Object.defineProperty(obj, methodName + accessorName, {
			__proto__: null,
			value: function(arg1, arg2, arg3) {
				return this[methodName].call(this, header, arg1, arg2, arg3);
			},
			configurable: true
		});
	});
}
var AxiosHeaders = class {
	constructor(headers) {
		headers && this.set(headers);
	}
	set(header, valueOrRewrite, rewrite) {
		const self = this;
		function setHeader(_value, _header, _rewrite) {
			const lHeader = normalizeHeader$1(_header);
			if (!lHeader) return;
			const key = utils_default.findKey(self, lHeader);
			if (!key || self[key] === void 0 || _rewrite === true || _rewrite === void 0 && self[key] !== false) self[key || _header] = normalizeValue(_value);
		}
		const setHeaders = (headers, _rewrite) => utils_default.forEach(headers, (_value, _header) => setHeader(_value, _header, _rewrite));
		if (utils_default.isPlainObject(header) || header instanceof this.constructor) setHeaders(header, valueOrRewrite);
		else if (utils_default.isString(header) && (header = header.trim()) && !isValidHeaderName(header)) setHeaders(parseHeaders_default(header), valueOrRewrite);
		else if (utils_default.isObject(header) && utils_default.isSafeIterable(header)) {
			let obj = Object.create(null), dest, key;
			for (const entry of header) {
				if (!utils_default.isArray(entry)) throw new TypeError("Object iterator must return a key-value pair");
				key = entry[0];
				if (utils_default.hasOwnProp(obj, key)) {
					dest = obj[key];
					obj[key] = utils_default.isArray(dest) ? [...dest, entry[1]] : [dest, entry[1]];
				} else obj[key] = entry[1];
			}
			setHeaders(obj, valueOrRewrite);
		} else header != null && setHeader(valueOrRewrite, header, rewrite);
		return this;
	}
	get(header, parser) {
		header = normalizeHeader$1(header);
		if (header) {
			const key = utils_default.findKey(this, header);
			if (key) {
				const value = this[key];
				if (!parser) return value;
				if (parser === true) return parseTokens(value);
				if (utils_default.isFunction(parser)) return parser.call(this, value, key);
				if (utils_default.isRegExp(parser)) return parser.exec(value);
				throw new TypeError("parser must be boolean|regexp|function");
			}
		}
	}
	has(header, matcher) {
		header = normalizeHeader$1(header);
		if (header) {
			const key = utils_default.findKey(this, header);
			return !!(key && this[key] !== void 0 && (!matcher || matchHeaderValue(this, this[key], key, matcher)));
		}
		return false;
	}
	delete(header, matcher) {
		const self = this;
		let deleted = false;
		function deleteHeader(_header) {
			_header = normalizeHeader$1(_header);
			if (_header) {
				const key = utils_default.findKey(self, _header);
				if (key && (!matcher || matchHeaderValue(self, self[key], key, matcher))) {
					delete self[key];
					deleted = true;
				}
			}
		}
		if (utils_default.isArray(header)) header.forEach(deleteHeader);
		else deleteHeader(header);
		return deleted;
	}
	clear(matcher) {
		const keys = Object.keys(this);
		let i = keys.length;
		let deleted = false;
		while (i--) {
			const key = keys[i];
			if (!matcher || matchHeaderValue(this, this[key], key, matcher, true)) {
				delete this[key];
				deleted = true;
			}
		}
		return deleted;
	}
	normalize(format) {
		const self = this;
		const headers = {};
		utils_default.forEach(this, (value, header) => {
			const key = utils_default.findKey(headers, header);
			if (key) {
				self[key] = normalizeValue(value);
				delete self[header];
				return;
			}
			const normalized = format ? formatHeader(header) : String(header).trim();
			if (normalized !== header) delete self[header];
			self[normalized] = normalizeValue(value);
			headers[normalized] = true;
		});
		return this;
	}
	concat(...targets) {
		return this.constructor.concat(this, ...targets);
	}
	toJSON(asStrings) {
		const obj = Object.create(null);
		utils_default.forEach(this, (value, header) => {
			value != null && value !== false && (obj[header] = asStrings && utils_default.isArray(value) ? value.join(", ") : value);
		});
		return obj;
	}
	[Symbol.iterator]() {
		return Object.entries(this.toJSON())[Symbol.iterator]();
	}
	toString() {
		return Object.entries(this.toJSON()).map(([header, value]) => header + ": " + value).join("\n");
	}
	getSetCookie() {
		const value = this.get("set-cookie");
		return utils_default.isArray(value) ? value : value == null || value === false ? [] : [value];
	}
	get [Symbol.toStringTag]() {
		return "AxiosHeaders";
	}
	static from(thing) {
		return thing instanceof this ? thing : new this(thing);
	}
	static parseParameters(value) {
		return parseParameters(value);
	}
	static concat(first, ...targets) {
		const computed = new this(first);
		targets.forEach((target) => computed.set(target));
		return computed;
	}
	static accessor(header) {
		const accessors = (this[$internals$1] = this[$internals$1] = { accessors: {} }).accessors;
		const prototype = this.prototype;
		function defineAccessor(_header) {
			const lHeader = normalizeHeader$1(_header);
			if (!accessors[lHeader]) {
				buildAccessors(prototype, _header);
				accessors[lHeader] = true;
			}
		}
		utils_default.isArray(header) ? header.forEach(defineAccessor) : defineAccessor(header);
		return this;
	}
};
AxiosHeaders.accessor([
	"Content-Type",
	"Content-Length",
	"Accept",
	"Accept-Encoding",
	"User-Agent",
	"Authorization"
]);
utils_default.reduceDescriptors(AxiosHeaders.prototype, ({ value }, key) => {
	let mapped = key[0].toUpperCase() + key.slice(1);
	return {
		get: () => value,
		set(headerValue) {
			this[mapped] = headerValue;
		}
	};
});
utils_default.freezeMethods(AxiosHeaders);
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/core/AxiosError.js
const REDACTED = "[REDACTED ****]";
function hasOwnOrPrototypeToJSON(source) {
	if (utils_default.hasOwnProp(source, "toJSON")) return true;
	let prototype = Object.getPrototypeOf(source);
	while (prototype && prototype !== Object.prototype) {
		if (utils_default.hasOwnProp(prototype, "toJSON")) return true;
		prototype = Object.getPrototypeOf(prototype);
	}
	return false;
}
function redactConfig(config, redactKeys) {
	const lowerKeys = new Set(redactKeys.map((k) => String(k).toLowerCase()));
	const seen = [];
	const visit = (source) => {
		if (source === null || typeof source !== "object") return source;
		if (utils_default.isBuffer(source)) return source;
		if (seen.indexOf(source) !== -1) return void 0;
		if (source instanceof AxiosHeaders) source = source.toJSON();
		seen.push(source);
		let result;
		if (utils_default.isArray(source)) {
			result = [];
			source.forEach((v, i) => {
				const reducedValue = visit(v);
				if (!utils_default.isUndefined(reducedValue)) result[i] = reducedValue;
			});
		} else {
			if (!utils_default.isPlainObject(source) && hasOwnOrPrototypeToJSON(source)) {
				seen.pop();
				return source;
			}
			result = Object.create(null);
			for (const [key, value] of Object.entries(source)) {
				const reducedValue = lowerKeys.has(key.toLowerCase()) ? REDACTED : visit(value);
				if (!utils_default.isUndefined(reducedValue)) result[key] = reducedValue;
			}
		}
		seen.pop();
		return result;
	};
	return visit(config);
}
function stringifySafely$1(value) {
	try {
		return String(value);
	} catch (err) {
		return "";
	}
}
function aggregateErrorMessage(error) {
	return error.errors.map((entry) => {
		try {
			return entry && entry.message ? stringifySafely$1(entry.message) : stringifySafely$1(entry);
		} catch (err) {
			return "";
		}
	}).filter(Boolean).join("; ") || error.name || "AggregateError";
}
var AxiosError = class AxiosError extends Error {
	static from(error, code, config, request, response, customProps) {
		let message = error.message;
		if (!message && utils_default.isArray(error.errors) && error.errors.length) message = aggregateErrorMessage(error);
		const axiosError = new AxiosError(message, code || error.code, config, request, response);
		Object.defineProperty(axiosError, "cause", {
			__proto__: null,
			value: error,
			writable: true,
			enumerable: false,
			configurable: true
		});
		axiosError.name = error.name;
		if (error.status != null && axiosError.status == null) axiosError.status = error.status;
		customProps && Object.assign(axiosError, customProps);
		return axiosError;
	}
	/**
	* Create an Error with the specified message, config, error code, request and response.
	*
	* @param {string} message The error message.
	* @param {string} [code] The error code (for example, 'ECONNABORTED').
	* @param {Object} [config] The config.
	* @param {Object} [request] The request.
	* @param {Object} [response] The response.
	*
	* @returns {Error} The created error.
	*/
	constructor(message, code, config, request, response) {
		super(message);
		Object.defineProperty(this, "message", {
			__proto__: null,
			value: message,
			enumerable: true,
			writable: true,
			configurable: true
		});
		this.name = "AxiosError";
		this.isAxiosError = true;
		code && (this.code = code);
		config && (this.config = config);
		request && (this.request = request);
		if (response) {
			this.response = response;
			this.status = response.status;
		}
	}
	toJSON() {
		const config = this.config;
		const redactKeys = config && utils_default.hasOwnProp(config, "redact") ? config.redact : void 0;
		const serializedConfig = utils_default.isArray(redactKeys) && redactKeys.length > 0 ? redactConfig(config, redactKeys) : utils_default.toJSONObject(config);
		return {
			message: this.message,
			name: this.name,
			description: this.description,
			number: this.number,
			fileName: this.fileName,
			lineNumber: this.lineNumber,
			columnNumber: this.columnNumber,
			stack: this.stack,
			config: serializedConfig,
			code: this.code,
			status: this.status
		};
	}
};
AxiosError.ERR_BAD_OPTION_VALUE = "ERR_BAD_OPTION_VALUE";
AxiosError.ERR_BAD_OPTION = "ERR_BAD_OPTION";
AxiosError.ECONNABORTED = "ECONNABORTED";
AxiosError.ETIMEDOUT = "ETIMEDOUT";
AxiosError.ECONNREFUSED = "ECONNREFUSED";
AxiosError.ERR_NETWORK = "ERR_NETWORK";
AxiosError.ERR_FR_TOO_MANY_REDIRECTS = "ERR_FR_TOO_MANY_REDIRECTS";
AxiosError.ERR_DEPRECATED = "ERR_DEPRECATED";
AxiosError.ERR_BAD_RESPONSE = "ERR_BAD_RESPONSE";
AxiosError.ERR_BAD_REQUEST = "ERR_BAD_REQUEST";
AxiosError.ERR_CANCELED = "ERR_CANCELED";
AxiosError.ERR_NOT_SUPPORT = "ERR_NOT_SUPPORT";
AxiosError.ERR_INVALID_URL = "ERR_INVALID_URL";
AxiosError.ERR_FORM_DATA_DEPTH_EXCEEDED = "ERR_FORM_DATA_DEPTH_EXCEEDED";
/**
* Determines if the given thing is a array or js object.
*
* @param {string} thing - The object or array to be visited.
*
* @returns {boolean}
*/
function isVisitable(thing) {
	return utils_default.isPlainObject(thing) || utils_default.isArray(thing);
}
/**
* It removes the brackets from the end of a string
*
* @param {string} key - The key of the parameter.
*
* @returns {string} the key without the brackets.
*/
function removeBrackets(key) {
	return utils_default.endsWith(key, "[]") ? key.slice(0, -2) : key;
}
/**
* It takes a path, a key, and a boolean, and returns a string
*
* @param {string} path - The path to the current key.
* @param {string} key - The key of the current object being iterated over.
* @param {string} dots - If true, the key will be rendered with dots instead of brackets.
*
* @returns {string} The path to the current key.
*/
function renderKey(path, key, dots) {
	if (!path) return key;
	return path.concat(key).map(function each(token, i) {
		token = removeBrackets(token);
		return !dots && i ? "[" + token + "]" : token;
	}).join(dots ? "." : "");
}
/**
* If the array is an array and none of its elements are visitable, then it's a flat array.
*
* @param {Array<any>} arr - The array to check
*
* @returns {boolean}
*/
function isFlatArray(arr) {
	return utils_default.isArray(arr) && !arr.some(isVisitable);
}
const predicates = utils_default.toFlatObject(utils_default, {}, null, function filter(prop) {
	return /^is[A-Z]/.test(prop);
});
/**
* Convert a data object to FormData
*
* @param {Object} obj
* @param {?Object} [formData]
* @param {?Object} [options]
* @param {Function} [options.visitor]
* @param {Boolean} [options.metaTokens = true]
* @param {Boolean} [options.dots = false]
* @param {?Boolean} [options.indexes = false]
*
* @returns {Object}
**/
/**
* It converts an object into a FormData object
*
* @param {Object<any, any>} obj - The object to convert to form data.
* @param {string} formData - The FormData object to append to.
* @param {Object<string, any>} options
*
* @returns
*/
function toFormData(obj, formData, options) {
	if (!utils_default.isObject(obj)) throw new TypeError("target must be an object");
	formData = formData || new FormData();
	const option = (name, fallback) => {
		const value = utils_default.getSafeProp(options, name);
		return utils_default.isUndefined(value) ? fallback : value;
	};
	const metaTokens = option("metaTokens", true);
	const visitor = option("visitor") || defaultVisitor;
	const dots = option("dots", false);
	const indexes = option("indexes", false);
	const _Blob = option("Blob") || typeof Blob !== "undefined" && Blob;
	const maxDepth = option("maxDepth", 100);
	const useBlob = _Blob && utils_default.isSpecCompliantForm(formData);
	const stack = [];
	if (!utils_default.isFunction(visitor)) throw new TypeError("visitor must be a function");
	function convertValue(value) {
		if (value === null) return "";
		if (utils_default.isDate(value)) return value.toISOString();
		if (utils_default.isBoolean(value)) return value.toString();
		if (!useBlob && utils_default.isBlob(value)) throw new AxiosError("Blob is not supported. Use a Buffer instead.");
		if (utils_default.isArrayBuffer(value) || utils_default.isTypedArray(value)) {
			if (useBlob && typeof _Blob === "function") return new _Blob([value]);
			throw new AxiosError("Blob is not supported. Use a Buffer instead.", AxiosError.ERR_NOT_SUPPORT);
		}
		return value;
	}
	function throwIfMaxDepthExceeded(depth) {
		if (depth > maxDepth) throw new AxiosError("Object is too deeply nested (" + depth + " levels). Max depth: " + maxDepth, AxiosError.ERR_FORM_DATA_DEPTH_EXCEEDED);
	}
	function stringifyWithDepthLimit(value, depth) {
		if (maxDepth === Infinity) return JSON.stringify(value);
		const ancestors = [];
		return JSON.stringify(value, function limitDepth(_key, currentValue) {
			if (!utils_default.isObject(currentValue)) return currentValue;
			while (ancestors.length && ancestors[ancestors.length - 1] !== this) ancestors.pop();
			ancestors.push(currentValue);
			throwIfMaxDepthExceeded(depth + ancestors.length - 1);
			return currentValue;
		});
	}
	/**
	* Default visitor.
	*
	* @param {*} value
	* @param {String|Number} key
	* @param {Array<String|Number>} path
	* @this {FormData}
	*
	* @returns {boolean} return true to visit the each prop of the value recursively
	*/
	function defaultVisitor(value, key, path) {
		let arr = value;
		if (utils_default.isReactNative(formData) && utils_default.isReactNativeBlob(value)) {
			formData.append(renderKey(path, key, dots), convertValue(value));
			return false;
		}
		if (value && !path && typeof value === "object") {
			if (utils_default.endsWith(key, "{}")) {
				key = metaTokens ? key : key.slice(0, -2);
				value = stringifyWithDepthLimit(value, 1);
			} else if (utils_default.isArray(value) && isFlatArray(value) || (utils_default.isFileList(value) || utils_default.endsWith(key, "[]")) && (arr = utils_default.toArray(value))) {
				key = removeBrackets(key);
				arr.forEach(function each(el, index) {
					!(utils_default.isUndefined(el) || el === null) && formData.append(indexes === true ? renderKey([key], index, dots) : indexes === null ? key : key + "[]", convertValue(el));
				});
				return false;
			}
		}
		if (isVisitable(value)) return true;
		formData.append(renderKey(path, key, dots), convertValue(value));
		return false;
	}
	const exposedHelpers = Object.assign(predicates, {
		defaultVisitor,
		convertValue,
		isVisitable
	});
	function build(value, path, depth = 0) {
		if (utils_default.isUndefined(value)) return;
		throwIfMaxDepthExceeded(depth);
		if (stack.indexOf(value) !== -1) throw new Error("Circular reference detected in " + path.join("."));
		stack.push(value);
		utils_default.forEach(value, function each(el, key) {
			if ((!(utils_default.isUndefined(el) || el === null) && visitor.call(formData, el, utils_default.isString(key) ? key.trim() : key, path, exposedHelpers)) === true) build(el, path ? path.concat(key) : [key], depth + 1);
		});
		stack.pop();
	}
	if (!utils_default.isObject(obj)) throw new TypeError("data must be an object");
	build(obj);
	return formData;
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/AxiosURLSearchParams.js
/**
* It encodes a string by replacing all characters that are not in the unreserved set with
* their percent-encoded equivalents
*
* @param {string} str - The string to encode.
*
* @returns {string} The encoded string.
*/
function encode$2(str) {
	const charMap = {
		"!": "%21",
		"'": "%27",
		"(": "%28",
		")": "%29",
		"~": "%7E",
		"%20": "+"
	};
	return encodeURIComponent(str).replace(/[!'()~]|%20/g, function replacer(match) {
		return charMap[match];
	});
}
/**
* It takes a params object and converts it to a FormData object
*
* @param {Object<string, any>} params - The parameters to be converted to a FormData object.
* @param {Object<string, any>} options - The options object passed to the Axios constructor.
*
* @returns {void}
*/
function AxiosURLSearchParams(params, options) {
	this._pairs = [];
	params && toFormData(params, this, options);
}
const prototype = AxiosURLSearchParams.prototype;
prototype.append = function append(name, value) {
	this._pairs.push([name, value]);
};
prototype.toString = function toString(encoder) {
	const _encode = encoder ? (value) => encoder.call(this, value, encode$2) : encode$2;
	return this._pairs.map(function each(pair) {
		return _encode(pair[0]) + "=" + _encode(pair[1]);
	}, "").join("&");
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/buildURL.js
/**
* It replaces URL-encoded forms of `:`, `$`, `,`, and spaces with
* their plain counterparts (`:`, `$`, `,`, `+`).
*
* @param {string} val The value to be encoded.
*
* @returns {string} The encoded value.
*/
function encode$1(val) {
	return encodeURIComponent(val).replace(/%3A/gi, ":").replace(/%24/g, "$").replace(/%2C/gi, ",").replace(/%20/g, "+");
}
/**
* Build a URL by appending params to the end
*
* @param {string} url The base of the url (e.g., http://www.google.com)
* @param {object} [params] The params to be appended
* @param {?(object|Function)} options
*
* @returns {string} The formatted url
*/
function buildURL(url, params, options) {
	if (!params) return url;
	url = url || "";
	const _options = utils_default.isFunction(options) ? { serialize: options } : options;
	const _encode = utils_default.getSafeProp(_options, "encode") || encode$1;
	const serializeFn = utils_default.getSafeProp(_options, "serialize");
	let serializedParams;
	if (serializeFn) serializedParams = serializeFn(params, _options);
	else serializedParams = utils_default.isURLSearchParams(params) ? params.toString() : new AxiosURLSearchParams(params, _options).toString(_encode);
	if (serializedParams) {
		const hashmarkIndex = url.indexOf("#");
		if (hashmarkIndex !== -1) url = url.slice(0, hashmarkIndex);
		url += (url.indexOf("?") === -1 ? "?" : "&") + serializedParams;
	}
	return url;
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/core/InterceptorManager.js
const $internals = Symbol("internals");
function countHandlers(handlers) {
	return handlers ? handlers.length : 0;
}
function trimHandlers(handlers) {
	if (!handlers) return;
	while (handlers.length && handlers[handlers.length - 1] === null) handlers.pop();
}
function syncHandlerEntries(manager, internals) {
	const handlers = manager.handlers;
	const length = countHandlers(handlers);
	if (handlers !== internals.handlersRef) {
		internals.handlersRef = handlers;
		internals.handlerEntries.clear();
	} else if (length !== internals.handlersLength) {
		if (!length) internals.handlerEntries.clear();
		else internals.handlerEntries.forEach(function removeStaleEntry(entry, id) {
			if (handlers[entry.index] !== entry.handler) internals.handlerEntries.delete(id);
		});
	}
	internals.handlersLength = length;
}
var InterceptorManager = class {
	constructor() {
		this.handlers = [];
		this[$internals] = {
			handlersRef: this.handlers,
			handlersLength: this.handlers.length,
			handlerEntries: /* @__PURE__ */ new Map(),
			iterationDepth: 0,
			nextId: 0
		};
	}
	/**
	* Add a new interceptor to the stack
	*
	* @param {Function} fulfilled The function to handle `then` for a `Promise`
	* @param {Function} rejected The function to handle `reject` for a `Promise`
	* @param {Object} options The options for the interceptor, synchronous and runWhen
	*
	* @return {Number} An ID used to remove interceptor later
	*/
	use(fulfilled, rejected, options) {
		const handler = {
			fulfilled,
			rejected,
			synchronous: options ? options.synchronous : false,
			runWhen: options ? options.runWhen : null
		};
		const internals = this[$internals];
		if (this.handlers == null) this.handlers = [];
		syncHandlerEntries(this, internals);
		const id = internals.nextId++;
		this.handlers.push(handler);
		internals.handlerEntries.set(id, {
			handler,
			index: this.handlers.length - 1
		});
		internals.handlersLength = this.handlers.length;
		return id;
	}
	/**
	* Remove an interceptor from the stack
	*
	* @param {Number} id The ID that was returned by `use`
	*
	* @returns {void}
	*/
	eject(id) {
		const internals = this[$internals];
		syncHandlerEntries(this, internals);
		const entry = internals.handlerEntries.get(id);
		if (entry) {
			internals.handlerEntries.delete(id);
			if (this.handlers[entry.index] !== entry.handler) return;
			this.handlers[entry.index] = null;
			if (!internals.iterationDepth) {
				trimHandlers(this.handlers);
				internals.handlersLength = this.handlers.length;
			}
		}
	}
	/**
	* Clear all interceptors from the stack
	*
	* @returns {void}
	*/
	clear() {
		if (this.handlers) {
			this.handlers = [];
			syncHandlerEntries(this, this[$internals]);
		}
	}
	/**
	* Iterate over all the registered interceptors
	*
	* This method is particularly useful for skipping over any
	* interceptors that may have become `null` calling `eject`.
	*
	* @param {Function} fn The function to call for each interceptor
	*
	* @returns {void}
	*/
	forEach(fn) {
		const internals = this[$internals];
		syncHandlerEntries(this, internals);
		internals.iterationDepth++;
		try {
			utils_default.forEach(this.handlers, function forEachHandler(h) {
				if (h !== null) fn(h);
			});
		} finally {
			if (!--internals.iterationDepth) {
				syncHandlerEntries(this, internals);
				trimHandlers(this.handlers);
				internals.handlersLength = countHandlers(this.handlers);
			}
		}
	}
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/defaults/transitional.js
var transitional_default = {
	silentJSONParsing: true,
	forcedJSONParsing: true,
	clarifyTimeoutError: false,
	legacyInterceptorReqResOrdering: true,
	advertiseZstdAcceptEncoding: false,
	validateStatusUndefinedResolves: true
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/platform/browser/index.js
var browser_default = {
	isBrowser: true,
	classes: {
		URLSearchParams: typeof URLSearchParams !== "undefined" ? URLSearchParams : AxiosURLSearchParams,
		FormData: typeof FormData !== "undefined" ? FormData : null,
		Blob: typeof Blob !== "undefined" ? Blob : null
	},
	protocols: [
		"http",
		"https",
		"file",
		"blob",
		"url",
		"data"
	]
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/platform/common/utils.js
var utils_exports = /* @__PURE__ */ __exportAll({
	hasBrowserEnv: () => hasBrowserEnv,
	hasStandardBrowserEnv: () => hasStandardBrowserEnv,
	hasStandardBrowserWebWorkerEnv: () => hasStandardBrowserWebWorkerEnv,
	navigator: () => _navigator,
	origin: () => origin
});
const hasBrowserEnv = typeof window !== "undefined" && typeof document !== "undefined";
const _navigator = typeof navigator === "object" && navigator || void 0;
/**
* Determine if we're running in a standard browser environment
*
* This allows axios to run in a web worker, and react-native.
* Both environments support XMLHttpRequest, but not fully standard globals.
*
* web workers:
*  typeof window -> undefined
*  typeof document -> undefined
*
* react-native:
*  navigator.product -> 'ReactNative'
* nativescript
*  navigator.product -> 'NativeScript' or 'NS'
*
* @returns {boolean}
*/
const hasStandardBrowserEnv = hasBrowserEnv && (!_navigator || [
	"ReactNative",
	"NativeScript",
	"NS"
].indexOf(_navigator.product) < 0);
/**
* Determine if we're running in a standard browser webWorker environment
*
* Although the `isStandardBrowserEnv` method indicates that
* `allows axios to run in a web worker`, the WebWorker will still be
* filtered out due to its judgment standard
* `typeof window !== 'undefined' && typeof document !== 'undefined'`.
* This leads to a problem when axios post `FormData` in webWorker
*/
const hasStandardBrowserWebWorkerEnv = (() => {
	return typeof WorkerGlobalScope !== "undefined" && self instanceof WorkerGlobalScope && typeof self.importScripts === "function";
})();
const origin = hasBrowserEnv && window.location.href || "http://localhost";
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/platform/index.js
var platform_default = {
	...utils_exports,
	...browser_default
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/toURLEncodedForm.js
function toURLEncodedForm(data, options) {
	return toFormData(data, new platform_default.classes.URLSearchParams(), {
		visitor: function(value, key, path, helpers) {
			if (platform_default.isNode && utils_default.isBuffer(value)) {
				this.append(key, value.toString("base64"));
				return false;
			}
			return helpers.defaultVisitor.apply(this, arguments);
		},
		...options
	});
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/formDataToJSON.js
const MAX_DEPTH = 100;
function throwIfDepthExceeded(index) {
	if (index > MAX_DEPTH) throw new AxiosError("FormData field is too deeply nested (" + index + " levels). Max depth: 100", AxiosError.ERR_FORM_DATA_DEPTH_EXCEEDED);
}
/**
* It takes a string like `foo[x][y][z]` and returns an array like `['foo', 'x', 'y', 'z']
*
* @param {string} name - The name of the property to get.
*
* @returns An array of strings.
*/
function parsePropPath(name) {
	const path = [];
	const pattern = /[^.[\]]+|\[([^.[\]]*)]/g;
	let match;
	while ((match = pattern.exec(name)) !== null) {
		throwIfDepthExceeded(path.length);
		path.push(match[0] === "[]" ? "" : match[1] || match[0]);
	}
	return path;
}
/**
* Convert an array to an object.
*
* @param {Array<any>} arr - The array to convert to an object.
*
* @returns An object with the same keys and values as the array.
*/
function arrayToObject(arr) {
	const obj = {};
	const keys = Object.keys(arr);
	let i;
	const len = keys.length;
	let key;
	for (i = 0; i < len; i++) {
		key = keys[i];
		obj[key] = arr[key];
	}
	return obj;
}
/**
* It takes a FormData object and returns a JavaScript object
*
* @param {string} formData The FormData object to convert to JSON.
*
* @returns {Object<string, any> | null} The converted object.
*/
function formDataToJSON(formData) {
	function buildPath(path, value, target, index) {
		throwIfDepthExceeded(index);
		let name = path[index++];
		if (name === "__proto__") return true;
		const isNumericKey = Number.isFinite(+name);
		const isLast = index >= path.length;
		name = !name && utils_default.isArray(target) ? target.length : name;
		if (isLast) {
			if (utils_default.hasOwnProp(target, name)) target[name] = utils_default.isArray(target[name]) ? target[name].concat(value) : [target[name], value];
			else target[name] = value;
			return !isNumericKey;
		}
		if (!utils_default.hasOwnProp(target, name) || !utils_default.isObject(target[name])) target[name] = [];
		if (buildPath(path, value, target[name], index) && utils_default.isArray(target[name])) target[name] = arrayToObject(target[name]);
		return !isNumericKey;
	}
	if (utils_default.isFormData(formData) && utils_default.isFunction(formData.entries)) {
		const obj = {};
		utils_default.forEachEntry(formData, (name, value) => {
			buildPath(parsePropPath(name), value, obj, 0);
		});
		return obj;
	}
	return null;
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/core/methodList.js
const methodList = Object.freeze([
	"get",
	"delete",
	"head",
	"options",
	"post",
	"put",
	"patch",
	"purge",
	"link",
	"unlink",
	"query"
]);
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/defaults/index.js
const own$1 = (obj, key) => obj != null && utils_default.hasOwnProp(obj, key) ? obj[key] : void 0;
/**
* It takes a string, tries to parse it, and if it fails, it returns the stringified version
* of the input
*
* @param {any} rawValue - The value to be stringified.
* @param {Function} parser - A function that parses a string into a JavaScript object.
* @param {Function} encoder - A function that takes a value and returns a string.
*
* @returns {string} A stringified version of the rawValue.
*/
function stringifySafely(rawValue, parser, encoder) {
	if (utils_default.isString(rawValue)) try {
		(parser || JSON.parse)(rawValue);
		return utils_default.trim(rawValue);
	} catch (e) {
		if (e.name !== "SyntaxError") throw e;
	}
	return (encoder || JSON.stringify)(rawValue);
}
const defaults = {
	transitional: transitional_default,
	adapter: [
		"xhr",
		"http",
		"fetch"
	],
	transformRequest: [function transformRequest(data, headers) {
		const contentType = headers.getContentType() || "";
		const hasJSONContentType = contentType.indexOf("application/json") > -1;
		const isObjectPayload = utils_default.isObject(data);
		if (isObjectPayload && utils_default.isHTMLForm(data)) data = new FormData(data);
		if (utils_default.isFormData(data)) return hasJSONContentType ? JSON.stringify(formDataToJSON(data)) : data;
		if (utils_default.isArrayBuffer(data) || utils_default.isBuffer(data) || utils_default.isStream(data) || utils_default.isFile(data) || utils_default.isBlob(data) || utils_default.isReadableStream(data)) return data;
		if (utils_default.isArrayBufferView(data)) return data.buffer;
		if (utils_default.isURLSearchParams(data)) {
			headers.setContentType("application/x-www-form-urlencoded;charset=utf-8", false);
			return data.toString();
		}
		let isFileList;
		if (isObjectPayload) {
			const formSerializer = own$1(this, "formSerializer");
			if (contentType.indexOf("application/x-www-form-urlencoded") > -1) return toURLEncodedForm(data, formSerializer).toString();
			if ((isFileList = utils_default.isFileList(data)) || contentType.indexOf("multipart/form-data") > -1) {
				const env = own$1(this, "env");
				const _FormData = env && env.FormData;
				return toFormData(isFileList ? { "files[]": data } : data, _FormData && new _FormData(), formSerializer);
			}
		}
		if (isObjectPayload || hasJSONContentType) {
			headers.setContentType("application/json", false);
			return stringifySafely(data);
		}
		return data;
	}],
	transformResponse: [function transformResponse(data) {
		const transitional = own$1(this, "transitional") || defaults.transitional;
		const forcedJSONParsing = transitional && transitional.forcedJSONParsing;
		const responseType = own$1(this, "responseType");
		const JSONRequested = responseType === "json";
		if (utils_default.isResponse(data) || utils_default.isReadableStream(data)) return data;
		if (data && utils_default.isString(data) && (forcedJSONParsing && !responseType || JSONRequested)) {
			const strictJSONParsing = !(transitional && transitional.silentJSONParsing) && JSONRequested;
			try {
				return JSON.parse(data, own$1(this, "parseReviver"));
			} catch (e) {
				if (strictJSONParsing) {
					if (e.name === "SyntaxError") throw AxiosError.from(e, AxiosError.ERR_BAD_RESPONSE, this, null, own$1(this, "response"));
					throw e;
				}
			}
		}
		return data;
	}],
	/**
	* A timeout in milliseconds to abort a request. If set to 0 (default) a
	* timeout is not created.
	*/
	timeout: 0,
	xsrfCookieName: "XSRF-TOKEN",
	xsrfHeaderName: "X-XSRF-TOKEN",
	maxContentLength: -1,
	maxBodyLength: -1,
	env: {
		FormData: platform_default.classes.FormData,
		Blob: platform_default.classes.Blob
	},
	validateStatus: function validateStatus(status) {
		return status >= 200 && status < 300;
	},
	headers: { common: {
		Accept: "application/json, text/plain, */*",
		"Content-Type": void 0
	} }
};
utils_default.forEach(methodList, (method) => {
	defaults.headers[method] = {};
});
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/core/transformData.js
/**
* Transform the data for a request or a response
*
* @param {Array|Function} fns A single function or Array of functions
* @param {?Object} response The response object
*
* @returns {*} The resulting transformed data
*/
function transformData(fns, response) {
	const config = this || defaults;
	const context = response || config;
	const headers = AxiosHeaders.from(context.headers);
	let data = context.data;
	utils_default.forEach(fns, function transform(fn) {
		data = fn.call(config, data, headers.normalize(), response ? response.status : void 0);
	});
	headers.normalize();
	return data;
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/cancel/isCancel.js
function isCancel(value) {
	return !!(value && value.__CANCEL__);
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/cancel/CanceledError.js
var CanceledError = class extends AxiosError {
	/**
	* A `CanceledError` is an object that is thrown when an operation is canceled.
	*
	* @param {string=} message The message.
	* @param {Object=} config The config.
	* @param {Object=} request The request.
	*
	* @returns {CanceledError} The created error.
	*/
	constructor(message, config, request) {
		super(message == null ? "canceled" : message, AxiosError.ERR_CANCELED, config, request);
		this.name = "CanceledError";
		this.__CANCEL__ = true;
	}
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/core/settle.js
/**
* Resolve or reject a Promise based on response status.
*
* @param {Function} resolve A function that resolves the promise.
* @param {Function} reject A function that rejects the promise.
* @param {object} response The response.
*
* @returns {object} The response.
*/
function settle(resolve, reject, response) {
	const validateStatus = response.config.validateStatus;
	if (!response.status || !validateStatus || validateStatus(response.status)) resolve(response);
	else reject(new AxiosError("Request failed with status code " + response.status, response.status >= 400 && response.status < 500 ? AxiosError.ERR_BAD_REQUEST : AxiosError.ERR_BAD_RESPONSE, response.config, response.request, response));
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/normalizeURLForProtocolCheck.js
const urlParserControlCharacters = /[\t\n\r]/g;
/**
* Match WHATWG URL preprocessing before checking a URL's protocol.
*
* @param {string} url
*
* @returns {string}
*/
function normalizeURLForProtocolCheck(url) {
	if (typeof url !== "string") return url;
	let start = 0;
	while (start < url.length && url.charCodeAt(start) <= 32) start++;
	return url.slice(start).replace(urlParserControlCharacters, "");
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/parseProtocol.js
function parseProtocol(url) {
	const match = /^([-+\w]{1,25}):(?:\/\/)?/.exec(url);
	return match && match[1] || "";
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/speedometer.js
/**
* Calculate data maxRate
* @param {Number} [samplesCount= 10]
* @param {Number} [min= 1000]
* @returns {Function}
*/
function speedometer(samplesCount, min) {
	samplesCount = samplesCount || 10;
	const bytes = new Array(samplesCount);
	const timestamps = new Array(samplesCount);
	let head = 0;
	let tail = 0;
	let firstSampleTS;
	min = min !== void 0 ? min : 1e3;
	return function push(chunkLength) {
		const now = Date.now();
		const startedAt = timestamps[tail];
		if (!firstSampleTS) firstSampleTS = now;
		bytes[head] = chunkLength;
		timestamps[head] = now;
		let i = tail;
		let bytesCount = 0;
		while (i !== head) {
			bytesCount += bytes[i++];
			i = i % samplesCount;
		}
		head = (head + 1) % samplesCount;
		if (head === tail) tail = (tail + 1) % samplesCount;
		if (now - firstSampleTS < min) return;
		const passed = startedAt && now - startedAt;
		return passed ? Math.round(bytesCount * 1e3 / passed) : void 0;
	};
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/throttle.js
/**
* Throttle decorator
* @param {Function} fn
* @param {Number} freq
* @return {Array<Function>}
*/
function throttle(fn, freq) {
	let timestamp = 0;
	let threshold = 1e3 / freq;
	let lastArgs;
	let timer;
	const invoke = (args, now = Date.now()) => {
		timestamp = now;
		lastArgs = null;
		if (timer) {
			clearTimeout(timer);
			timer = null;
		}
		fn(...args);
	};
	const throttled = (...args) => {
		const now = Date.now();
		const passed = now - timestamp;
		if (passed >= threshold) invoke(args, now);
		else {
			lastArgs = args;
			if (!timer) timer = setTimeout(() => {
				timer = null;
				invoke(lastArgs);
			}, threshold - passed);
		}
	};
	const flush = () => lastArgs && invoke(lastArgs);
	const flushWith = (...args) => invoke(args);
	return [
		throttled,
		flush,
		flushWith
	];
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/progressEventReducer.js
const progressEventReducer = (listener, isDownloadStream, freq = 3) => {
	let bytesNotified = 0;
	const _speedometer = speedometer(50, 250);
	return throttle((e) => {
		if (!e || !utils_default.isNumber(e.loaded)) return;
		const rawLoaded = e.loaded;
		const total = e.lengthComputable ? e.total : void 0;
		const loaded = Math.max(0, total != null ? Math.min(rawLoaded, total) : rawLoaded);
		const progressBytes = Math.max(0, loaded - bytesNotified);
		const rate = _speedometer(progressBytes);
		bytesNotified = Math.max(bytesNotified, loaded);
		listener({
			loaded,
			total,
			progress: total ? loaded / total : void 0,
			bytes: progressBytes,
			rate: rate ? rate : void 0,
			estimated: rate && total ? (total - loaded) / rate : void 0,
			event: e,
			lengthComputable: total != null,
			[isDownloadStream ? "download" : "upload"]: true
		});
	}, freq);
};
const progressEventDecorator = (total, throttled) => {
	const lengthComputable = total != null;
	return [(loaded) => throttled[0]({
		lengthComputable,
		total,
		loaded
	}), throttled[1]];
};
const asyncDecorator = (fn, scheduler = utils_default.asap) => (...args) => scheduler(() => fn(...args));
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/isURLSameOrigin.js
var isURLSameOrigin_default = platform_default.hasStandardBrowserEnv ? ((origin, isMSIE) => (url) => {
	url = new URL(url, platform_default.origin);
	return origin.protocol === url.protocol && origin.host === url.host && (isMSIE || origin.port === url.port);
})(new URL(platform_default.origin), platform_default.navigator && /(msie|trident)/i.test(platform_default.navigator.userAgent)) : () => true;
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/cookies.js
var cookies_default = platform_default.hasStandardBrowserEnv ? {
	write(name, value, expires, path, domain, secure, sameSite) {
		if (typeof document === "undefined") return;
		const cookie = [`${name}=${encodeURIComponent(value)}`];
		if (utils_default.isNumber(expires)) cookie.push(`expires=${new Date(expires).toUTCString()}`);
		if (utils_default.isString(path)) cookie.push(`path=${path}`);
		if (utils_default.isString(domain)) cookie.push(`domain=${domain}`);
		if (secure === true) cookie.push("secure");
		if (utils_default.isString(sameSite)) cookie.push(`SameSite=${sameSite}`);
		document.cookie = cookie.join("; ");
	},
	read(name) {
		if (typeof document === "undefined") return null;
		const cookies = document.cookie.split(";");
		for (let i = 0; i < cookies.length; i++) {
			const cookie = cookies[i].replace(/^\s+/, "");
			const eq = cookie.indexOf("=");
			if (eq !== -1 && cookie.slice(0, eq) === name) try {
				return decodeURIComponent(cookie.slice(eq + 1));
			} catch (e) {
				return cookie.slice(eq + 1);
			}
		}
		return null;
	},
	remove(name) {
		this.write(name, "", Date.now() - 864e5, "/");
	}
} : {
	write() {},
	read() {
		return null;
	},
	remove() {}
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/isAbsoluteURL.js
/**
* Determines whether the specified URL is absolute
*
* @param {string} url The URL to test
*
* @returns {boolean} True if the specified URL is absolute, otherwise false
*/
function isAbsoluteURL(url) {
	if (typeof url !== "string") return false;
	return /^([a-z][a-z\d+\-.]*:)?\/\//i.test(url);
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/combineURLs.js
/**
* Creates a new URL by combining the specified URLs
*
* @param {string} baseURL The base URL
* @param {string} relativeURL The relative URL
*
* @returns {string} The combined URL
*/
function combineURLs(baseURL, relativeURL) {
	if (!relativeURL) return baseURL;
	let end = baseURL.length;
	while (end > 0 && baseURL.charCodeAt(end - 1) === 47) end--;
	return baseURL.slice(0, end) + "/" + relativeURL.replace(/^\/+/, "");
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/core/buildFullPath.js
const malformedHttpProtocol = /^https?:(?!\/\/)/i;
function redactFragment(fragment) {
	if (!fragment) return fragment;
	return fragment.replace(/(^|&)([^=&]*=)?[^&]+/g, (match, separator, parameterName = "") => {
		return `${separator}${parameterName}${REDACTED}`;
	});
}
function redactSensitiveURLParts(url) {
	const redactedURL = url.replace(/^(https?:\/{0,2})[^/?#]*@/i, `$1${REDACTED}@`);
	const fragmentIndex = redactedURL.indexOf("#");
	const redactedURLWithoutFragment = (fragmentIndex === -1 ? redactedURL : redactedURL.slice(0, fragmentIndex)).replace(/([?&][^=&#]*=)[^&#]*/g, `$1${REDACTED}`);
	if (fragmentIndex === -1) return redactedURLWithoutFragment;
	return `${redactedURLWithoutFragment}#${redactFragment(redactedURL.slice(fragmentIndex + 1))}`;
}
function assertValidHttpProtocolURL(url, config) {
	if (typeof url === "string") {
		const normalizedURL = normalizeURLForProtocolCheck(url);
		if (malformedHttpProtocol.test(normalizedURL)) throw new AxiosError(`Invalid URL ${JSON.stringify(redactSensitiveURLParts(normalizedURL))}: missing "//" after protocol`, AxiosError.ERR_INVALID_URL, config);
	}
}
/**
* Creates a new URL by combining the baseURL with the requestedURL,
* only when the requestedURL is not already an absolute URL.
* If the requestURL is absolute, this function returns the requestedURL untouched.
*
* @param {string} baseURL The base URL
* @param {string} requestedURL Absolute or relative URL to combine
*
* @returns {string} The combined full path
*/
function buildFullPath(baseURL, requestedURL, allowAbsoluteUrls, config) {
	assertValidHttpProtocolURL(requestedURL, config);
	let isRelativeUrl = !isAbsoluteURL(requestedURL);
	if (baseURL && (isRelativeUrl || allowAbsoluteUrls === false)) {
		assertValidHttpProtocolURL(baseURL, config);
		return combineURLs(baseURL, requestedURL);
	}
	return requestedURL;
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/core/mergeConfig.js
const headersToObject = (thing) => thing instanceof AxiosHeaders ? { ...thing } : thing;
const ownEnumerableKeys = (thing) => {
	if (Object.getOwnPropertySymbols && Object.getOwnPropertyDescriptor) return Object.keys(thing).concat(Object.getOwnPropertySymbols(thing).filter((symbol) => Object.getOwnPropertyDescriptor(thing, symbol).enumerable));
	return Object.keys(thing);
};
/**
* Config-specific merge-function which creates a new config-object
* by merging two configuration objects together.
*
* @param {Object} config1
* @param {Object} config2
*
* @returns {Object} New object resulting from merging config2 to config1
*/
function mergeConfig(config1, config2) {
	config1 = config1 || {};
	config2 = config2 || {};
	const config = Object.create(null);
	Object.defineProperty(config, "hasOwnProperty", {
		__proto__: null,
		value: Object.prototype.hasOwnProperty,
		enumerable: false,
		writable: true,
		configurable: true
	});
	function getMergedValue(target, source, prop, caseless) {
		if (utils_default.isPlainObject(target) && utils_default.isPlainObject(source)) return utils_default.merge.call({ caseless }, target, source);
		else if (utils_default.isPlainObject(source)) return utils_default.merge({}, source);
		else if (utils_default.isArray(source)) return source.slice();
		return source;
	}
	function mergeDeepProperties(a, b, prop, caseless) {
		if (!utils_default.isUndefined(b)) return getMergedValue(a, b, prop, caseless);
		else if (!utils_default.isUndefined(a)) return getMergedValue(void 0, a, prop, caseless);
	}
	function valueFromConfig2(a, b) {
		if (!utils_default.isUndefined(b)) return getMergedValue(void 0, b);
	}
	function defaultToConfig2(a, b) {
		if (!utils_default.isUndefined(b)) return getMergedValue(void 0, b);
		else if (!utils_default.isUndefined(a)) return getMergedValue(void 0, a);
	}
	function getMergedTransitionalOption(prop) {
		const transitional2 = utils_default.hasOwnProp(config2, "transitional") ? config2.transitional : void 0;
		if (!utils_default.isUndefined(transitional2)) {
			if (utils_default.isPlainObject(transitional2)) {
				if (utils_default.hasOwnProp(transitional2, prop)) return transitional2[prop];
			} else return;
		}
		const transitional1 = utils_default.hasOwnProp(config1, "transitional") ? config1.transitional : void 0;
		if (utils_default.isPlainObject(transitional1) && utils_default.hasOwnProp(transitional1, prop)) return transitional1[prop];
	}
	function mergeDirectKeys(a, b, prop) {
		if (utils_default.hasOwnProp(config2, prop)) return getMergedValue(a, b);
		else if (utils_default.hasOwnProp(config1, prop)) return getMergedValue(void 0, a);
	}
	const mergeMap = {
		url: valueFromConfig2,
		method: valueFromConfig2,
		data: valueFromConfig2,
		baseURL: defaultToConfig2,
		transformRequest: defaultToConfig2,
		transformResponse: defaultToConfig2,
		paramsSerializer: defaultToConfig2,
		timeout: defaultToConfig2,
		timeoutErrorMessage: defaultToConfig2,
		withCredentials: defaultToConfig2,
		withXSRFToken: defaultToConfig2,
		adapter: defaultToConfig2,
		responseType: defaultToConfig2,
		xsrfCookieName: defaultToConfig2,
		xsrfHeaderName: defaultToConfig2,
		onUploadProgress: defaultToConfig2,
		onDownloadProgress: defaultToConfig2,
		decompress: defaultToConfig2,
		maxContentLength: defaultToConfig2,
		maxBodyLength: defaultToConfig2,
		beforeRedirect: defaultToConfig2,
		transport: defaultToConfig2,
		httpAgent: defaultToConfig2,
		httpsAgent: defaultToConfig2,
		cancelToken: defaultToConfig2,
		socketPath: defaultToConfig2,
		allowedSocketPaths: defaultToConfig2,
		responseEncoding: defaultToConfig2,
		validateStatus: mergeDirectKeys,
		headers: (a, b, prop) => mergeDeepProperties(headersToObject(a), headersToObject(b), prop, true)
	};
	utils_default.forEach(ownEnumerableKeys({
		...config1,
		...config2
	}), function computeConfigValue(prop) {
		if (prop === "__proto__" || prop === "constructor" || prop === "prototype") return;
		const merge = utils_default.hasOwnProp(mergeMap, prop) ? mergeMap[prop] : mergeDeepProperties;
		const configValue = merge(utils_default.hasOwnProp(config1, prop) ? config1[prop] : void 0, utils_default.hasOwnProp(config2, prop) ? config2[prop] : void 0, prop);
		utils_default.isUndefined(configValue) && merge !== mergeDirectKeys || (config[prop] = configValue);
	});
	if (utils_default.hasOwnProp(config2, "validateStatus") && utils_default.isUndefined(config2.validateStatus) && getMergedTransitionalOption("validateStatusUndefinedResolves") === false) {
		if (utils_default.hasOwnProp(config1, "validateStatus")) config.validateStatus = getMergedValue(void 0, config1.validateStatus);
		else delete config.validateStatus;
	}
	return config;
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/core/setFormDataHeaders.js
const FORM_DATA_CONTENT_HEADERS = ["content-type", "content-length"];
/**
* Apply the headers generated by a FormData implementation to the request headers,
* honoring the `formDataHeaderPolicy` option: with 'content-only', copy only the
* content-* headers; otherwise merge all of them.
*
* @param {AxiosHeaders} headers - the request headers to mutate
* @param {Object | null | undefined} formHeaders - headers produced by the FormData implementation
* @param {String} [policy] - the resolved `formDataHeaderPolicy` config value
*
* @returns {void}
*/
function setFormDataHeaders(headers, formHeaders, policy) {
	if (policy !== "content-only") {
		headers.set(formHeaders);
		return;
	}
	Object.entries(formHeaders || {}).forEach(([key, val]) => {
		if (FORM_DATA_CONTENT_HEADERS.includes(key.toLowerCase())) headers.set(key, val);
	});
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/resolveConfig.js
/**
* Encode a UTF-8 string to a Latin-1 byte string for use with btoa().
* This is a modern replacement for the deprecated unescape(encodeURIComponent(str)) pattern.
*
* @param {string} str The string to encode
*
* @returns {string} UTF-8 bytes as a Latin-1 string
*/
const encodeUTF8$1 = (str) => encodeURIComponent(str).replace(/%([0-9A-F]{2})/gi, (_, hex) => String.fromCharCode(parseInt(hex, 16)));
function resolveConfig(config) {
	const newConfig = mergeConfig({}, config);
	const own = (key) => utils_default.hasOwnProp(newConfig, key) ? newConfig[key] : void 0;
	const data = own("data");
	let withXSRFToken = own("withXSRFToken");
	const xsrfHeaderName = own("xsrfHeaderName");
	const xsrfCookieName = own("xsrfCookieName");
	let headers = own("headers");
	const auth = own("auth");
	const baseURL = own("baseURL");
	const allowAbsoluteUrls = own("allowAbsoluteUrls");
	const url = own("url");
	newConfig.headers = headers = AxiosHeaders.from(headers);
	newConfig.url = buildURL(buildFullPath(baseURL, url, allowAbsoluteUrls, newConfig), own("params"), own("paramsSerializer"));
	if (auth) {
		const username = utils_default.getSafeProp(auth, "username") || "";
		const password = utils_default.getSafeProp(auth, "password") || "";
		try {
			headers.set("Authorization", "Basic " + btoa(username + ":" + (password ? encodeUTF8$1(password) : "")));
		} catch (e) {
			throw AxiosError.from(e, AxiosError.ERR_BAD_OPTION_VALUE, config);
		}
	}
	if (utils_default.isFormData(data)) {
		const getHeaders = utils_default.getSafeProp(data, "getHeaders");
		if (platform_default.hasStandardBrowserEnv || platform_default.hasStandardBrowserWebWorkerEnv || utils_default.isReactNative(data)) headers.setContentType(void 0);
		else if (utils_default.isFunction(getHeaders)) setFormDataHeaders(headers, getHeaders.call(data), own("formDataHeaderPolicy"));
	}
	if (platform_default.hasStandardBrowserEnv) {
		if (utils_default.isFunction(withXSRFToken)) withXSRFToken = withXSRFToken(newConfig);
		if (withXSRFToken === true || withXSRFToken == null && isURLSameOrigin_default(newConfig.url)) {
			const xsrfValue = xsrfHeaderName && xsrfCookieName && cookies_default.read(xsrfCookieName);
			if (xsrfValue) headers.set(xsrfHeaderName, xsrfValue);
		}
	}
	return newConfig;
}
var xhr_default = typeof XMLHttpRequest !== "undefined" && function(config) {
	return new Promise(function dispatchXhrRequest(resolve, reject) {
		const _config = resolveConfig(config);
		let requestData = _config.data;
		const requestHeaders = AxiosHeaders.from(_config.headers).normalize();
		let { responseType, onUploadProgress, onDownloadProgress } = _config;
		let onCanceled;
		let uploadThrottled, downloadThrottled;
		let flushUpload, flushDownload, flushDownloadWithEvent;
		function done() {
			flushUpload && flushUpload();
			flushDownload && flushDownload();
			_config.cancelToken && _config.cancelToken.unsubscribe(onCanceled);
			_config.signal && _config.signal.removeEventListener("abort", onCanceled);
		}
		let request = new XMLHttpRequest();
		request.open(_config.method.toUpperCase(), _config.url, true);
		request.timeout = _config.timeout;
		function onloadend(event) {
			if (!request) return;
			if (request.status === 0 && (parseProtocol(normalizeURLForProtocolCheck(_config.url)) || parseProtocol(platform_default.origin)) !== "file" && !(request.responseURL && request.responseURL.startsWith("file:"))) {
				reject(new AxiosError("Request aborted", AxiosError.ECONNABORTED, config, request));
				done();
				request = null;
				return;
			}
			try {
				if (event) flushDownloadWithEvent && flushDownloadWithEvent(event);
				else flushDownload && flushDownload();
			} catch (err) {
				setTimeout(() => {
					throw err;
				});
			}
			if (!request) return;
			const responseHeaders = AxiosHeaders.from("getAllResponseHeaders" in request && request.getAllResponseHeaders());
			settle(function _resolve(value) {
				resolve(value);
				done();
			}, function _reject(err) {
				reject(err);
				done();
			}, {
				data: !responseType || responseType === "text" || responseType === "json" ? request.responseText : request.response,
				status: request.status,
				statusText: request.statusText,
				headers: responseHeaders,
				config,
				request
			});
			request = null;
		}
		if ("onloadend" in request) request.onloadend = onloadend;
		else request.onreadystatechange = function handleLoad() {
			if (!request || request.readyState !== 4) return;
			if (request.status === 0 && !(request.responseURL && request.responseURL.startsWith("file:"))) return;
			setTimeout(onloadend);
		};
		request.onabort = function handleAbort() {
			if (!request) return;
			reject(new AxiosError("Request aborted", AxiosError.ECONNABORTED, config, request));
			done();
			request = null;
		};
		request.onerror = function handleError(event) {
			const err = new AxiosError(event && event.message ? event.message : "Network Error", AxiosError.ERR_NETWORK, config, request);
			err.event = event || null;
			reject(err);
			done();
			request = null;
		};
		request.ontimeout = function handleTimeout() {
			let timeoutErrorMessage = _config.timeout ? "timeout of " + _config.timeout + "ms exceeded" : "timeout exceeded";
			const transitional = _config.transitional || transitional_default;
			if (_config.timeoutErrorMessage) timeoutErrorMessage = _config.timeoutErrorMessage;
			reject(new AxiosError(timeoutErrorMessage, transitional.clarifyTimeoutError ? AxiosError.ETIMEDOUT : AxiosError.ECONNABORTED, config, request));
			done();
			request = null;
		};
		requestData === void 0 && requestHeaders.setContentType(null);
		if ("setRequestHeader" in request) utils_default.forEach(toByteStringHeaderObject(requestHeaders), function setRequestHeader(val, key) {
			request.setRequestHeader(key, val);
		});
		if (!utils_default.isUndefined(_config.withCredentials)) request.withCredentials = !!_config.withCredentials;
		if (responseType && responseType !== "json") request.responseType = _config.responseType;
		if (onDownloadProgress) {
			[downloadThrottled, flushDownload, flushDownloadWithEvent] = progressEventReducer(onDownloadProgress, true);
			request.addEventListener("progress", downloadThrottled);
		}
		if (onUploadProgress && request.upload) {
			[uploadThrottled, flushUpload] = progressEventReducer(onUploadProgress);
			request.upload.addEventListener("progress", uploadThrottled);
			request.upload.addEventListener("loadend", flushUpload);
		}
		if (_config.cancelToken || _config.signal) {
			onCanceled = (cancel) => {
				if (!request) return;
				reject(!cancel || cancel.type ? new CanceledError(null, config, request) : cancel);
				request.abort();
				done();
				request = null;
			};
			_config.cancelToken && _config.cancelToken.subscribe(onCanceled);
			if (_config.signal) _config.signal.aborted ? onCanceled() : _config.signal.addEventListener("abort", onCanceled);
		}
		const protocol = parseProtocol(_config.url);
		if (protocol && !platform_default.protocols.includes(protocol)) {
			reject(new AxiosError("Unsupported protocol " + protocol + ":", AxiosError.ERR_BAD_REQUEST, config));
			done();
			return;
		}
		request.send(requestData || null);
	});
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/composeSignals.js
const composeSignals = (signals, timeout) => {
	signals = signals ? signals.filter(Boolean) : [];
	if (!timeout && !signals.length) return;
	const controller = new AbortController();
	let aborted = false;
	const onabort = function(reason) {
		if (!aborted) {
			aborted = true;
			unsubscribe();
			const err = reason instanceof Error ? reason : this.reason;
			controller.abort(err instanceof AxiosError ? err : new CanceledError(err instanceof Error ? err.message : err));
		}
	};
	let timer = timeout && setTimeout(() => {
		timer = null;
		onabort(new AxiosError(`timeout of ${timeout}ms exceeded`, AxiosError.ETIMEDOUT));
	}, timeout);
	const unsubscribe = () => {
		if (!signals) return;
		timer && clearTimeout(timer);
		timer = null;
		signals.forEach((signal) => {
			signal.unsubscribe ? signal.unsubscribe(onabort) : signal.removeEventListener("abort", onabort);
		});
		signals = null;
	};
	signals.forEach((signal) => {
		if (aborted) return;
		if (signal.aborted) {
			onabort.call(signal);
			return;
		}
		signal.addEventListener("abort", onabort, { once: true });
	});
	const { signal } = controller;
	signal.unsubscribe = () => utils_default.asap(unsubscribe);
	return signal;
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/trackStream.js
const streamChunk = function* (chunk, chunkSize) {
	let len = chunk.byteLength;
	if (!chunkSize || len < chunkSize) {
		yield chunk;
		return;
	}
	let pos = 0;
	let end;
	while (pos < len) {
		end = pos + chunkSize;
		yield chunk.slice(pos, end);
		pos = end;
	}
};
const readBytes = async function* (iterable, chunkSize) {
	for await (const chunk of readStream(iterable)) yield* streamChunk(chunk, chunkSize);
};
const readStream = async function* (stream) {
	if (stream[Symbol.asyncIterator]) {
		yield* stream;
		return;
	}
	const reader = stream.getReader();
	try {
		for (;;) {
			const { done, value } = await reader.read();
			if (done) break;
			yield value;
		}
	} finally {
		await reader.cancel();
	}
};
const trackStream = (stream, chunkSize, onProgress, onFinish) => {
	const iterator = readBytes(stream, chunkSize);
	let bytes = 0;
	let done;
	let _onFinish = (e) => {
		if (!done) {
			done = true;
			onFinish && onFinish(e);
		}
	};
	return new ReadableStream({
		async pull(controller) {
			try {
				const { done, value } = await iterator.next();
				if (done) {
					_onFinish();
					controller.close();
					return;
				}
				let len = value.byteLength;
				if (onProgress) onProgress(bytes += len);
				controller.enqueue(new Uint8Array(value));
			} catch (err) {
				_onFinish(err);
				throw err;
			}
		},
		cancel(reason) {
			_onFinish(reason);
			return iterator.return();
		}
	}, { highWaterMark: 2 });
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/estimateDataURLDecodedBytes.js
/**
* Estimate data: URL byte lengths *without* allocating large buffers.
* - Fetch percent-decodes a base64 body before decoding it.
* - Node's Buffer.from(body, 'base64') sizes its backing allocation from the
*   raw body, including ignored characters and content after padding.
* - Non-base64 data is percent-decoded and then encoded as UTF-8.
*/
const isHexDigit = (charCode) => charCode >= 48 && charCode <= 57 || charCode >= 65 && charCode <= 70 || charCode >= 97 && charCode <= 102;
const isPercentEncodedByte = (str, i, len) => i + 2 < len && isHexDigit(str.charCodeAt(i + 1)) && isHexDigit(str.charCodeAt(i + 2));
const hexValue = (charCode) => charCode <= 57 ? charCode - 48 : (charCode & 223) - 55;
const isBase64Char = (charCode) => charCode >= 65 && charCode <= 90 || charCode >= 97 && charCode <= 122 || charCode >= 48 && charCode <= 57 || charCode === 43 || charCode === 47 || charCode === 45 || charCode === 95;
const isBase64Whitespace = (charCode) => charCode === 9 || charCode === 10 || charCode === 12 || charCode === 13 || charCode === 32;
const base64Bytes = (significant) => {
	const groups = Math.floor(significant / 4);
	const remainder = significant % 4;
	return groups * 3 + (remainder === 2 ? 1 : remainder === 3 ? 2 : 0);
};
const estimateBase64BufferAllocation = (body) => {
	const len = body.length;
	let padding = 0;
	if (len > 0 && body.charCodeAt(len - 1) === 61) {
		padding++;
		if (len > 1 && body.charCodeAt(len - 2) === 61) padding++;
	}
	return Math.floor((len - padding) * 3 / 4);
};
const estimatePercentDecodedBase64Bytes = (body) => {
	const len = body.length;
	let significant = 0;
	let padding = 0;
	let invalid = false;
	for (let i = 0; i < len; i++) {
		let code = body.charCodeAt(i);
		if (code === 37 && isPercentEncodedByte(body, i, len)) {
			code = hexValue(body.charCodeAt(i + 1)) * 16 + hexValue(body.charCodeAt(i + 2));
			i += 2;
		}
		if (isBase64Whitespace(code)) continue;
		if (code === 61) {
			padding++;
			continue;
		}
		if (!isBase64Char(code) || padding > 0) {
			invalid = true;
			continue;
		}
		significant++;
	}
	if (invalid || padding > 2 || padding > 0 && (significant + padding) % 4 !== 0 || significant % 4 === 1) return estimateBase64BufferAllocation(body);
	return base64Bytes(significant);
};
const estimateDataURLBytes = (url, estimateBase64) => {
	if (!url || typeof url !== "string") return 0;
	if (!url.startsWith("data:")) return 0;
	const comma = url.indexOf(",");
	if (comma < 0) return 0;
	const meta = url.slice(5, comma);
	const body = url.slice(comma + 1);
	if (/;base64/i.test(meta)) return estimateBase64(body);
	let bytes = 0;
	for (let i = 0, len = body.length; i < len; i++) {
		const c = body.charCodeAt(i);
		if (c === 37 && isPercentEncodedByte(body, i, len)) {
			bytes += 1;
			i += 2;
		} else if (c < 128) bytes += 1;
		else if (c < 2048) bytes += 2;
		else if (c >= 55296 && c <= 56319 && i + 1 < len) {
			const next = body.charCodeAt(i + 1);
			if (next >= 56320 && next <= 57343) {
				bytes += 4;
				i++;
			} else bytes += 3;
		} else bytes += 3;
	}
	return bytes;
};
/**
* Estimate the percent-decoded payload size used by Fetch data: URLs.
*
* @param {string} url
* @returns {number}
*/
function estimateDataURLDecodedBytes(url) {
	const fragmentIndex = typeof url === "string" ? url.indexOf("#") : -1;
	return estimateDataURLBytes(fragmentIndex === -1 ? url : url.slice(0, fragmentIndex), estimatePercentDecodedBase64Bytes);
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/env/data.js
const VERSION$1 = "1.20.0";
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/adapters/fetch.js
const DEFAULT_CHUNK_SIZE = 65536;
const DEFAULT_REQUEST_OPTIONS = {
	cache: "default",
	redirect: "follow",
	referrer: "about:client",
	referrerPolicy: "",
	mode: "cors",
	integrity: "",
	keepalive: false,
	priority: "auto",
	window: null
};
const { isFunction } = utils_default;
/**
* Encode a UTF-8 string to a Latin-1 byte string for use with btoa().
* This is a modern replacement for the deprecated unescape(encodeURIComponent(str)) pattern.
*
* @param {string} str The string to encode
*
* @returns {string} UTF-8 bytes as a Latin-1 string
*/
const encodeUTF8 = (str) => encodeURIComponent(str).replace(/%([0-9A-F]{2})/gi, (_, hex) => String.fromCharCode(parseInt(hex, 16)));
const decodeURIComponentSafe = (value) => {
	if (!utils_default.isString(value)) return value;
	try {
		return decodeURIComponent(value);
	} catch (error) {
		return value;
	}
};
const test = (fn, ...args) => {
	try {
		return !!fn(...args);
	} catch (e) {
		return false;
	}
};
const maybeWithAuthCredentials = (url) => {
	const protocolIndex = url.indexOf("://");
	let urlToCheck = url;
	if (protocolIndex !== -1) urlToCheck = urlToCheck.slice(protocolIndex + 3);
	return urlToCheck.includes("@") || urlToCheck.includes(":");
};
const factory = (env) => {
	const globalObject = utils_default.global !== void 0 && utils_default.global !== null ? utils_default.global : globalThis;
	const { ReadableStream, TextEncoder } = globalObject;
	env = utils_default.merge.call({ skipUndefined: true }, {
		Request: globalObject.Request,
		Response: globalObject.Response
	}, env);
	const { fetch: envFetch, Request, Response } = env;
	const isFetchSupported = envFetch ? isFunction(envFetch) : typeof fetch === "function";
	const isRequestSupported = isFunction(Request);
	const isResponseSupported = isFunction(Response);
	if (!isFetchSupported) return false;
	const isReadableStreamSupported = isFetchSupported && isFunction(ReadableStream);
	const encodeText = isFetchSupported && (typeof TextEncoder === "function" ? ((encoder) => (str) => encoder.encode(str))(new TextEncoder()) : async (str) => new Uint8Array(await new Request(str).arrayBuffer()));
	const supportsRequestStream = isRequestSupported && isReadableStreamSupported && test(() => {
		let duplexAccessed = false;
		const request = new Request(platform_default.origin, {
			body: new ReadableStream(),
			method: "POST",
			get duplex() {
				duplexAccessed = true;
				return "half";
			}
		});
		const hasContentType = request.headers.has("Content-Type");
		if (request.body != null) request.body.cancel();
		return duplexAccessed && !hasContentType;
	});
	const supportsResponseStream = isResponseSupported && isReadableStreamSupported && test(() => utils_default.isReadableStream(new Response("").body));
	const resolvers = { stream: supportsResponseStream && ((res) => res.body) };
	isFetchSupported && (() => {
		[
			"text",
			"arrayBuffer",
			"blob",
			"formData",
			"stream"
		].forEach((type) => {
			!resolvers[type] && (resolvers[type] = (res, config) => {
				let method = res && res[type];
				if (method) return method.call(res);
				throw new AxiosError(`Response type '${type}' is not supported`, AxiosError.ERR_NOT_SUPPORT, config);
			});
		});
	})();
	const getBodyLength = async (body) => {
		if (body == null) return 0;
		if (utils_default.isBlob(body)) return body.size;
		if (utils_default.isSpecCompliantForm(body)) return (await new Request(platform_default.origin, {
			method: "POST",
			body
		}).arrayBuffer()).byteLength;
		if (utils_default.isArrayBufferView(body) || utils_default.isArrayBuffer(body)) return body.byteLength;
		if (utils_default.isURLSearchParams(body)) body = body + "";
		if (utils_default.isString(body)) return (await encodeText(body)).byteLength;
	};
	const resolveBodyLength = async (headers, body) => {
		const length = utils_default.toFiniteNumber(headers.getContentLength());
		return length == null ? getBodyLength(body) : length;
	};
	return async (config) => {
		let { url, method, data, signal, cancelToken, timeout, onDownloadProgress, onUploadProgress, responseType, headers, withCredentials = "same-origin", fetchOptions, maxContentLength, maxBodyLength, maxRedirects } = resolveConfig(config);
		const hasMaxContentLength = utils_default.isNumber(maxContentLength) && maxContentLength > -1;
		const hasMaxBodyLength = utils_default.isNumber(maxBodyLength) && maxBodyLength > -1;
		const own = (key) => utils_default.hasOwnProp(config, key) ? config[key] : void 0;
		let _fetch = envFetch || fetch;
		responseType = responseType ? (responseType + "").toLowerCase() : "text";
		let composedSignal = composeSignals([signal, cancelToken && cancelToken.toAbortSignal()], timeout);
		let request = null;
		const unsubscribe = composedSignal && composedSignal.unsubscribe && (() => {
			composedSignal.unsubscribe();
		});
		let requestContentLength;
		let pendingBodyError = null;
		const maxBodyLengthError = () => new AxiosError("Request body larger than maxBodyLength limit", AxiosError.ERR_BAD_REQUEST, config, request);
		try {
			let auth = void 0;
			const configAuth = own("auth");
			if (configAuth) auth = {
				username: utils_default.getSafeProp(configAuth, "username") || "",
				password: utils_default.getSafeProp(configAuth, "password") || ""
			};
			if (maybeWithAuthCredentials(url)) {
				const parsedURL = new URL(url, platform_default.origin);
				if (!auth && (parsedURL.username || parsedURL.password)) auth = {
					username: decodeURIComponentSafe(parsedURL.username),
					password: decodeURIComponentSafe(parsedURL.password)
				};
				if (parsedURL.username || parsedURL.password) {
					parsedURL.username = "";
					parsedURL.password = "";
					url = parsedURL.href;
				}
			}
			if (auth) {
				headers.delete("authorization");
				headers.set("Authorization", "Basic " + btoa(encodeUTF8((auth.username || "") + ":" + (auth.password || ""))));
			}
			if (hasMaxContentLength && typeof url === "string" && url.startsWith("data:")) {
				if (estimateDataURLDecodedBytes(url) > maxContentLength) throw new AxiosError("maxContentLength size of " + maxContentLength + " exceeded", AxiosError.ERR_BAD_RESPONSE, config, request);
			}
			if (hasMaxBodyLength && method !== "get" && method !== "head") {
				const outboundLength = await getBodyLength(data);
				if (typeof outboundLength === "number" && isFinite(outboundLength)) {
					requestContentLength = outboundLength;
					if (outboundLength > maxBodyLength) throw maxBodyLengthError();
				}
			}
			const mustEnforceStreamBody = hasMaxBodyLength && (utils_default.isReadableStream(data) || utils_default.isStream(data));
			const trackRequestStream = (stream, onProgress, flush) => trackStream(stream, DEFAULT_CHUNK_SIZE, (loadedBytes) => {
				if (hasMaxBodyLength && loadedBytes > maxBodyLength) throw pendingBodyError = maxBodyLengthError();
				onProgress && onProgress(loadedBytes);
			}, flush);
			if (supportsRequestStream && method !== "get" && method !== "head" && (onUploadProgress || mustEnforceStreamBody)) {
				requestContentLength = requestContentLength == null ? await resolveBodyLength(headers, data) : requestContentLength;
				if (requestContentLength !== 0 || mustEnforceStreamBody) {
					let _request = new Request(url, {
						method: "POST",
						body: data,
						duplex: "half"
					});
					let contentTypeHeader;
					if (utils_default.isFormData(data) && (contentTypeHeader = _request.headers.get("content-type"))) headers.setContentType(contentTypeHeader);
					if (_request.body) {
						const [onProgress, flush] = onUploadProgress && progressEventDecorator(requestContentLength, progressEventReducer(asyncDecorator(onUploadProgress))) || [];
						data = trackRequestStream(_request.body, onProgress, flush);
					}
				}
			} else if (mustEnforceStreamBody && !isRequestSupported && isReadableStreamSupported && method !== "get" && method !== "head") data = trackRequestStream(data);
			else if (mustEnforceStreamBody && isRequestSupported && !supportsRequestStream && method !== "get" && method !== "head") throw new AxiosError("Stream request bodies are not supported by the current fetch implementation", AxiosError.ERR_NOT_SUPPORT, config, request);
			if (!utils_default.isString(withCredentials)) withCredentials = withCredentials ? "include" : "omit";
			const isCredentialsSupported = isRequestSupported && "credentials" in Request.prototype;
			if (utils_default.isFormData(data)) {
				const contentType = headers.getContentType();
				if (contentType && /^multipart\/form-data/i.test(contentType) && !/boundary=/i.test(contentType)) headers.delete("content-type");
			}
			headers.set("User-Agent", "axios/1.20.0", false);
			const safeFetchOptions = fetchOptions == null ? fetchOptions : Object.assign(Object.create(null), fetchOptions);
			if (safeFetchOptions) {
				delete safeFetchOptions.body;
				delete safeFetchOptions.headers;
				delete safeFetchOptions.method;
				delete safeFetchOptions.signal;
				delete safeFetchOptions.duplex;
				delete safeFetchOptions.credentials;
			}
			const resolvedOptions = Object.assign(Object.create(null), safeFetchOptions, {
				signal: composedSignal,
				method: method.toUpperCase(),
				headers: toByteStringHeaderObject(headers.normalize()),
				body: data,
				duplex: "half",
				credentials: isCredentialsSupported ? withCredentials : void 0
			});
			if (isRequestSupported) {
				utils_default.forEach(DEFAULT_REQUEST_OPTIONS, (value, key) => {
					if (resolvedOptions[key] === void 0) resolvedOptions[key] = value;
				});
				if (resolvedOptions.signal === void 0) resolvedOptions.signal = null;
				if (resolvedOptions.body === void 0) resolvedOptions.body = null;
			}
			if (maxRedirects === 0) {
				resolvedOptions.redirect = "manual";
				if (safeFetchOptions) safeFetchOptions.redirect = "manual";
			}
			request = isRequestSupported && new Request(url, resolvedOptions);
			let response = await (isRequestSupported ? _fetch(request, safeFetchOptions) : _fetch(url, resolvedOptions));
			const responseHeaders = AxiosHeaders.from(response.headers);
			if (hasMaxContentLength) {
				const declaredLength = utils_default.toFiniteNumber(responseHeaders.getContentLength());
				if (declaredLength != null && declaredLength > maxContentLength) throw new AxiosError("maxContentLength size of " + maxContentLength + " exceeded", AxiosError.ERR_BAD_RESPONSE, config, request);
			}
			const isStreamResponse = supportsResponseStream && (responseType === "stream" || responseType === "response");
			if (supportsResponseStream && response.body && (onDownloadProgress || hasMaxContentLength || isStreamResponse && unsubscribe)) {
				const options = {};
				[
					"status",
					"statusText",
					"headers"
				].forEach((prop) => {
					options[prop] = response[prop];
				});
				const responseContentLength = utils_default.toFiniteNumber(responseHeaders.getContentLength());
				const [onProgress, flush] = onDownloadProgress && progressEventDecorator(responseContentLength, progressEventReducer(asyncDecorator(onDownloadProgress), true)) || [];
				let bytesRead = 0;
				const onChunkProgress = (loadedBytes) => {
					if (hasMaxContentLength) {
						bytesRead = loadedBytes;
						if (bytesRead > maxContentLength) throw new AxiosError("maxContentLength size of " + maxContentLength + " exceeded", AxiosError.ERR_BAD_RESPONSE, config, request);
					}
					onProgress && onProgress(loadedBytes);
				};
				response = new Response(trackStream(response.body, DEFAULT_CHUNK_SIZE, onChunkProgress, () => {
					flush && flush();
					unsubscribe && unsubscribe();
				}), options);
			}
			responseType = responseType || "text";
			let responseData = await resolvers[utils_default.findKey(resolvers, responseType) || "text"](response, config);
			if (hasMaxContentLength && !supportsResponseStream && !isStreamResponse) {
				let materializedSize;
				if (responseData != null) {
					if (typeof responseData.byteLength === "number") materializedSize = responseData.byteLength;
					else if (typeof responseData.size === "number") materializedSize = responseData.size;
					else if (typeof responseData === "string") materializedSize = typeof TextEncoder === "function" ? new TextEncoder().encode(responseData).byteLength : responseData.length;
				}
				if (typeof materializedSize === "number" && materializedSize > maxContentLength) throw new AxiosError("maxContentLength size of " + maxContentLength + " exceeded", AxiosError.ERR_BAD_RESPONSE, config, request);
			}
			!isStreamResponse && unsubscribe && unsubscribe();
			return await new Promise((resolve, reject) => {
				settle(resolve, reject, {
					data: responseData,
					headers: AxiosHeaders.from(response.headers),
					status: response.status,
					statusText: response.statusText,
					config,
					request
				});
			});
		} catch (err) {
			unsubscribe && unsubscribe();
			if (composedSignal && composedSignal.aborted && composedSignal.reason instanceof AxiosError) {
				const canceledError = composedSignal.reason;
				canceledError.config = config;
				request && (canceledError.request = request);
				if (err !== canceledError) Object.defineProperty(canceledError, "cause", {
					__proto__: null,
					value: err,
					writable: true,
					enumerable: false,
					configurable: true
				});
				throw canceledError;
			}
			if (pendingBodyError) {
				request && !pendingBodyError.request && (pendingBodyError.request = request);
				throw pendingBodyError;
			}
			if (err instanceof AxiosError) {
				request && !err.request && (err.request = request);
				throw err;
			}
			if (err && err.name === "TypeError" && /Load failed|fetch/i.test(err.message)) {
				const networkError = new AxiosError("Network Error", AxiosError.ERR_NETWORK, config, request, err && err.response);
				Object.defineProperty(networkError, "cause", {
					__proto__: null,
					value: err.cause || err,
					writable: true,
					enumerable: false,
					configurable: true
				});
				throw networkError;
			}
			throw AxiosError.from(err, err && err.code, config, request, err && err.response);
		}
	};
};
const seedCache = /* @__PURE__ */ new Map();
const getFetch = (config) => {
	let env = config && config.env || {};
	const { fetch, Request, Response } = env;
	const seeds = [
		Request,
		Response,
		fetch
	];
	let i = seeds.length, seed, target, map = seedCache;
	while (i--) {
		seed = seeds[i];
		target = map.get(seed);
		target === void 0 && map.set(seed, target = i ? /* @__PURE__ */ new Map() : factory(env));
		map = target;
	}
	return target;
};
getFetch();
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/adapters/adapters.js
/**
* Known adapters mapping.
* Provides environment-specific adapters for Axios:
* - `http` for Node.js
* - `xhr` for browsers
* - `fetch` for fetch API-based requests
*
* @type {Object<string, Function|Object>}
*/
const knownAdapters = {
	http: null,
	xhr: xhr_default,
	fetch: { get: getFetch }
};
utils_default.forEach(knownAdapters, (fn, value) => {
	if (fn) {
		try {
			Object.defineProperty(fn, "name", {
				__proto__: null,
				value
			});
		} catch (e) {}
		Object.defineProperty(fn, "adapterName", {
			__proto__: null,
			value
		});
	}
});
/**
* Render a rejection reason string for unknown or unsupported adapters
*
* @param {string} reason
* @returns {string}
*/
const renderReason = (reason) => `- ${reason}`;
/**
* Check if the adapter is resolved (function, null, or false)
*
* @param {Function|null|false} adapter
* @returns {boolean}
*/
const isResolvedHandle = (adapter) => utils_default.isFunction(adapter) || adapter === null || adapter === false;
/**
* Get the first suitable adapter from the provided list.
* Tries each adapter in order until a supported one is found.
* Throws an AxiosError if no adapter is suitable.
*
* @param {Array<string|Function>|string|Function} adapters - Adapter(s) by name or function.
* @param {Object} config - Axios request configuration
* @throws {AxiosError} If no suitable adapter is available
* @returns {Function} The resolved adapter function
*/
function getAdapter(adapters, config) {
	adapters = utils_default.isArray(adapters) ? adapters : [adapters];
	const { length } = adapters;
	let nameOrAdapter;
	let adapter;
	const rejectedReasons = {};
	for (let i = 0; i < length; i++) {
		nameOrAdapter = adapters[i];
		let id;
		adapter = nameOrAdapter;
		if (!isResolvedHandle(nameOrAdapter)) {
			adapter = knownAdapters[(id = String(nameOrAdapter)).toLowerCase()];
			if (adapter === void 0) throw new AxiosError(`Unknown adapter '${id}'`);
		}
		if (adapter && (utils_default.isFunction(adapter) || (adapter = adapter.get(config)))) break;
		rejectedReasons[id || "#" + i] = adapter;
	}
	if (!adapter) {
		const reasons = Object.entries(rejectedReasons).map(([id, state]) => `adapter ${id} ` + (state === false ? "is not supported by the environment" : "is not available in the build"));
		throw new AxiosError(`There is no suitable adapter to dispatch the request ` + (length ? reasons.length > 1 ? "since :\n" + reasons.map(renderReason).join("\n") : " " + renderReason(reasons[0]) : "as no adapter specified"), AxiosError.ERR_NOT_SUPPORT);
	}
	return adapter;
}
/**
* Exports Axios adapters and utility to resolve an adapter
*/
var adapters_default = {
	/**
	* Resolve an adapter from a list of adapter names or functions.
	* @type {Function}
	*/
	getAdapter,
	/**
	* Exposes all known adapters
	* @type {Object<string, Function|Object>}
	*/
	adapters: knownAdapters
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/core/dispatchRequest.js
/**
* Throws a `CanceledError` if cancellation has been requested.
*
* @param {Object} config The config that is to be used for the request
*
* @returns {void}
*/
function throwIfCancellationRequested(config) {
	if (config.cancelToken) config.cancelToken.throwIfRequested();
	if (config.signal && config.signal.aborted) throw new CanceledError(null, config);
}
/**
* Dispatch a request to the server using the configured adapter.
*
* @param {object} config The config that is to be used for the request
*
* @returns {Promise} The Promise to be fulfilled
*/
function dispatchRequest(_config) {
	const config = utils_default.toSafeFlatObject(_config);
	throwIfCancellationRequested(config);
	config.headers = AxiosHeaders.from(utils_default.getSafeProp(config, "headers"));
	config.data = transformData.call(config, config.transformRequest);
	if ([
		"post",
		"put",
		"patch"
	].indexOf(config.method) !== -1) config.headers.setContentType("application/x-www-form-urlencoded", false);
	return adapters_default.getAdapter(config.adapter || defaults.adapter, config)(config).then(function onAdapterResolution(response) {
		throwIfCancellationRequested(config);
		config.response = response;
		try {
			response.data = transformData.call(config, config.transformResponse, response);
		} finally {
			delete config.response;
		}
		response.headers = AxiosHeaders.from(response.headers);
		return response;
	}, function onAdapterRejection(reason) {
		if (!isCancel(reason)) {
			throwIfCancellationRequested(config);
			if (reason && reason.response) {
				config.response = reason.response;
				try {
					reason.response.data = transformData.call(config, config.transformResponse, reason.response);
				} finally {
					delete config.response;
				}
				reason.response.headers = AxiosHeaders.from(reason.response.headers);
			}
		}
		return Promise.reject(reason);
	});
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/validator.js
const validators$1 = {};
[
	"object",
	"boolean",
	"number",
	"function",
	"string",
	"symbol"
].forEach((type, i) => {
	validators$1[type] = function validator(thing) {
		return typeof thing === type || "a" + (i < 1 ? "n " : " ") + type;
	};
});
const deprecatedWarnings = {};
/**
* Transitional option validator
*
* @param {function|boolean?} validator - set to false if the transitional option has been removed
* @param {string?} version - deprecated version / removed since version
* @param {string?} message - some message with additional info
*
* @returns {function}
*/
validators$1.transitional = function transitional(validator, version, message) {
	function formatMessage(opt, desc) {
		return "[Axios v1.20.0] Transitional option '" + opt + "'" + desc + (message ? ". " + message : "");
	}
	return (value, opt, opts) => {
		if (validator === false) throw new AxiosError(formatMessage(opt, " has been removed" + (version ? " in " + version : "")), AxiosError.ERR_DEPRECATED);
		if (version && !deprecatedWarnings[opt]) {
			deprecatedWarnings[opt] = true;
			console.warn(formatMessage(opt, " has been deprecated since v" + version + " and will be removed in the near future"));
		}
		return validator ? validator(value, opt, opts) : true;
	};
};
validators$1.spelling = function spelling(correctSpelling) {
	return (value, opt) => {
		console.warn(`${opt} is likely a misspelling of ${correctSpelling}`);
		return true;
	};
};
/**
* Assert object's properties type
*
* @param {object} options
* @param {object} schema
* @param {boolean?} allowUnknown
*
* @returns {object}
*/
function assertOptions(options, schema, allowUnknown) {
	if (typeof options !== "object" || options === null) throw new AxiosError("options must be an object", AxiosError.ERR_BAD_OPTION_VALUE);
	const keys = Object.keys(options);
	let i = keys.length;
	while (i-- > 0) {
		const opt = keys[i];
		const validator = Object.prototype.hasOwnProperty.call(schema, opt) ? schema[opt] : void 0;
		if (validator) {
			const value = options[opt];
			const result = value === void 0 || validator(value, opt, options);
			if (result !== true) throw new AxiosError("option " + opt + " must be " + result, AxiosError.ERR_BAD_OPTION_VALUE);
			continue;
		}
		if (allowUnknown !== true) throw new AxiosError("Unknown option " + opt, AxiosError.ERR_BAD_OPTION);
	}
}
var validator_default = {
	assertOptions,
	validators: validators$1
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/core/Axios.js
const validators = validator_default.validators;
/**
* Create a new instance of Axios
*
* @param {Object} instanceConfig The default config for the instance
*
* @return {Axios} A new instance of Axios
*/
var Axios = class {
	constructor(instanceConfig) {
		this.defaults = instanceConfig || {};
		this.interceptors = {
			request: new InterceptorManager(),
			response: new InterceptorManager()
		};
	}
	/**
	* Dispatch a request
	*
	* @param {String|Object} configOrUrl The config specific for this request (merged with this.defaults)
	* @param {?Object} config
	*
	* @returns {Promise} The Promise to be fulfilled
	*/
	async request(configOrUrl, config) {
		try {
			return await this._request(configOrUrl, config);
		} catch (err) {
			if (err instanceof Error) try {
				let dummy = {};
				Error.captureStackTrace ? Error.captureStackTrace(dummy) : dummy = /* @__PURE__ */ new Error();
				const dummyStack = dummy.stack;
				let stack = "";
				if (typeof dummyStack === "string") {
					const firstNewlineIndex = dummyStack.indexOf("\n");
					stack = firstNewlineIndex === -1 ? "" : dummyStack.slice(firstNewlineIndex + 1);
				}
				if (!err.stack) err.stack = stack;
				else if (stack) {
					const firstNewlineIndex = stack.indexOf("\n");
					const secondNewlineIndex = firstNewlineIndex === -1 ? -1 : stack.indexOf("\n", firstNewlineIndex + 1);
					const stackWithoutTwoTopLines = secondNewlineIndex === -1 ? "" : stack.slice(secondNewlineIndex + 1);
					if (!String(err.stack).endsWith(stackWithoutTwoTopLines)) err.stack += "\n" + stack;
				}
			} catch (e) {}
			throw err;
		}
	}
	_request(configOrUrl, config) {
		if (typeof configOrUrl === "string") {
			config = config || {};
			config.url = configOrUrl;
		} else config = configOrUrl || {};
		config = mergeConfig(this.defaults, config);
		const { transitional, paramsSerializer, headers } = config;
		if (transitional !== void 0) validator_default.assertOptions(transitional, {
			silentJSONParsing: validators.transitional(validators.boolean),
			forcedJSONParsing: validators.transitional(validators.boolean),
			clarifyTimeoutError: validators.transitional(validators.boolean),
			legacyInterceptorReqResOrdering: validators.transitional(validators.boolean),
			advertiseZstdAcceptEncoding: validators.transitional(validators.boolean),
			validateStatusUndefinedResolves: validators.transitional(validators.boolean)
		}, false);
		if (paramsSerializer != null) {
			if (utils_default.isFunction(paramsSerializer)) config.paramsSerializer = { serialize: paramsSerializer };
			else validator_default.assertOptions(paramsSerializer, {
				encode: validators.function,
				serialize: validators.function
			}, true);
		}
		if (config.allowAbsoluteUrls !== void 0) {} else if (this.defaults.allowAbsoluteUrls !== void 0) config.allowAbsoluteUrls = this.defaults.allowAbsoluteUrls;
		else config.allowAbsoluteUrls = true;
		validator_default.assertOptions(config, {
			baseUrl: validators.spelling("baseURL"),
			withXsrfToken: validators.spelling("withXSRFToken")
		}, true);
		config.method = (utils_default.getSafeProp(config, "method") || utils_default.getSafeProp(this.defaults, "method") || "get").toLowerCase();
		let contextHeaders = headers && utils_default.merge(headers.common, headers[config.method]);
		headers && utils_default.forEach(methodList.concat("common"), (method) => {
			delete headers[method];
		});
		config.headers = AxiosHeaders.concat(contextHeaders, headers);
		const requestInterceptorChain = [];
		let synchronousRequestInterceptors = true;
		this.interceptors.request.forEach(function unshiftRequestInterceptors(interceptor) {
			if (typeof interceptor.runWhen === "function" && interceptor.runWhen(config) === false) return;
			synchronousRequestInterceptors = synchronousRequestInterceptors && interceptor.synchronous;
			const transitional = config.transitional || transitional_default;
			if (transitional && transitional.legacyInterceptorReqResOrdering) requestInterceptorChain.unshift(interceptor.fulfilled, interceptor.rejected);
			else requestInterceptorChain.push(interceptor.fulfilled, interceptor.rejected);
		});
		const responseInterceptorChain = [];
		this.interceptors.response.forEach(function pushResponseInterceptors(interceptor) {
			responseInterceptorChain.push(interceptor.fulfilled, interceptor.rejected);
		});
		let promise;
		let i = 0;
		let len;
		if (!synchronousRequestInterceptors) {
			const chain = [dispatchRequest.bind(this), void 0];
			chain.unshift(...requestInterceptorChain);
			chain.push(...responseInterceptorChain);
			len = chain.length;
			promise = Promise.resolve(config);
			while (i < len) promise = promise.then(chain[i++], chain[i++]);
			return promise;
		}
		len = requestInterceptorChain.length;
		let newConfig = config;
		while (i < len) {
			const onFulfilled = requestInterceptorChain[i++];
			const onRejected = requestInterceptorChain[i++];
			try {
				newConfig = onFulfilled ? onFulfilled(newConfig) : newConfig;
			} catch (error) {
				if (!onRejected) {
					promise = Promise.reject(error);
					break;
				}
				try {
					const rejectedResult = onRejected.call(this, error);
					if (utils_default.isThenable(rejectedResult)) promise = Promise.resolve(rejectedResult).then(() => dispatchRequest.call(this, newConfig));
				} catch (rejectedError) {
					promise = Promise.reject(rejectedError);
				}
				break;
			}
		}
		if (!promise) try {
			promise = dispatchRequest.call(this, newConfig);
		} catch (error) {
			promise = Promise.reject(error);
		}
		i = 0;
		len = responseInterceptorChain.length;
		while (i < len) promise = promise.then(responseInterceptorChain[i++], responseInterceptorChain[i++]);
		return promise;
	}
	getUri(config) {
		config = mergeConfig(this.defaults, config);
		return buildURL(buildFullPath(config.baseURL, config.url, config.allowAbsoluteUrls, config), config.params, config.paramsSerializer);
	}
};
utils_default.forEach([
	"delete",
	"get",
	"head",
	"options"
], function forEachMethodNoData(method) {
	Axios.prototype[method] = function(url, config) {
		return this.request(mergeConfig(config || {}, {
			method,
			url,
			data: config && utils_default.hasOwnProp(config, "data") ? config.data : void 0
		}));
	};
});
utils_default.forEach([
	"post",
	"put",
	"patch",
	"query"
], function forEachMethodWithData(method) {
	function generateHTTPMethod(isForm) {
		return function httpMethod(url, data, config) {
			return this.request(mergeConfig(config || {}, {
				method,
				headers: isForm ? { "Content-Type": "multipart/form-data" } : {},
				url,
				data
			}));
		};
	}
	Axios.prototype[method] = generateHTTPMethod();
	if (method !== "query") Axios.prototype[method + "Form"] = generateHTTPMethod(true);
});
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/cancel/CancelToken.js
/**
* A `CancelToken` is an object that can be used to request cancellation of an operation.
*
* @param {Function} executor The executor function.
*
* @returns {CancelToken}
*/
var CancelToken = class CancelToken {
	constructor(executor) {
		if (typeof executor !== "function") throw new TypeError("executor must be a function.");
		let resolvePromise;
		this.promise = new Promise(function promiseExecutor(resolve) {
			resolvePromise = resolve;
		});
		const token = this;
		this.promise.then((cancel) => {
			if (!token._listeners) return;
			let i = token._listeners.length;
			while (i-- > 0) token._listeners[i](cancel);
			token._listeners = null;
		});
		this.promise.then = (onfulfilled) => {
			let _resolve;
			const promise = new Promise((resolve) => {
				token.subscribe(resolve);
				_resolve = resolve;
			}).then(onfulfilled);
			promise.cancel = function reject() {
				token.unsubscribe(_resolve);
			};
			return promise;
		};
		executor(function cancel(message, config, request) {
			if (token.reason) return;
			token.reason = new CanceledError(message, config, request);
			resolvePromise(token.reason);
		});
	}
	/**
	* Throws a `CanceledError` if cancellation has been requested.
	*/
	throwIfRequested() {
		if (this.reason) throw this.reason;
	}
	/**
	* Subscribe to the cancel signal
	*/
	subscribe(listener) {
		if (this.reason) {
			listener(this.reason);
			return;
		}
		if (this._listeners) this._listeners.push(listener);
		else this._listeners = [listener];
	}
	/**
	* Unsubscribe from the cancel signal
	*/
	unsubscribe(listener) {
		if (!this._listeners) return;
		const index = this._listeners.indexOf(listener);
		if (index !== -1) this._listeners.splice(index, 1);
	}
	toAbortSignal() {
		const controller = new AbortController();
		const abort = (err) => {
			controller.abort(err);
		};
		this.subscribe(abort);
		controller.signal.unsubscribe = () => this.unsubscribe(abort);
		return controller.signal;
	}
	/**
	* Returns an object that contains a new `CancelToken` and a function that, when called,
	* cancels the `CancelToken`.
	*/
	static source() {
		let cancel;
		return {
			token: new CancelToken(function executor(c) {
				cancel = c;
			}),
			cancel
		};
	}
};
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/spread.js
/**
* Syntactic sugar for invoking a function and expanding an array for arguments.
*
* Common use case would be to use `Function.prototype.apply`.
*
*  ```js
*  function f(x, y, z) {}
*  const args = [1, 2, 3];
*  f.apply(null, args);
*  ```
*
* With `spread` this example can be re-written.
*
*  ```js
*  spread(function(x, y, z) {})([1, 2, 3]);
*  ```
*
* @param {Function} callback
*
* @returns {Function}
*/
function spread(callback) {
	return function wrap(arr) {
		return callback.apply(null, arr);
	};
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/isAxiosError.js
/**
* Determines whether the payload is an error thrown by Axios
*
* @param {*} payload The value to test
*
* @returns {boolean} True if the payload is an error thrown by Axios, otherwise false
*/
function isAxiosError(payload) {
	return utils_default.isObject(payload) && payload.isAxiosError === true;
}
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/helpers/HttpStatusCode.js
const HttpStatusCode = {
	Continue: 100,
	SwitchingProtocols: 101,
	Processing: 102,
	EarlyHints: 103,
	Ok: 200,
	Created: 201,
	Accepted: 202,
	NonAuthoritativeInformation: 203,
	NoContent: 204,
	ResetContent: 205,
	PartialContent: 206,
	MultiStatus: 207,
	AlreadyReported: 208,
	ImUsed: 226,
	MultipleChoices: 300,
	MovedPermanently: 301,
	Found: 302,
	SeeOther: 303,
	NotModified: 304,
	UseProxy: 305,
	Unused: 306,
	TemporaryRedirect: 307,
	PermanentRedirect: 308,
	BadRequest: 400,
	Unauthorized: 401,
	PaymentRequired: 402,
	Forbidden: 403,
	NotFound: 404,
	MethodNotAllowed: 405,
	NotAcceptable: 406,
	ProxyAuthenticationRequired: 407,
	RequestTimeout: 408,
	Conflict: 409,
	Gone: 410,
	LengthRequired: 411,
	PreconditionFailed: 412,
	/**
	* @deprecated Use `ContentTooLarge` instead.
	*/
	PayloadTooLarge: 413,
	ContentTooLarge: 413,
	UriTooLong: 414,
	UnsupportedMediaType: 415,
	RangeNotSatisfiable: 416,
	ExpectationFailed: 417,
	ImATeapot: 418,
	MisdirectedRequest: 421,
	/**
	* @deprecated Use `UnprocessableContent` instead.
	*/
	UnprocessableEntity: 422,
	UnprocessableContent: 422,
	Locked: 423,
	FailedDependency: 424,
	TooEarly: 425,
	UpgradeRequired: 426,
	PreconditionRequired: 428,
	TooManyRequests: 429,
	RequestHeaderFieldsTooLarge: 431,
	UnavailableForLegalReasons: 451,
	InternalServerError: 500,
	NotImplemented: 501,
	BadGateway: 502,
	ServiceUnavailable: 503,
	GatewayTimeout: 504,
	HttpVersionNotSupported: 505,
	VariantAlsoNegotiates: 506,
	InsufficientStorage: 507,
	LoopDetected: 508,
	NotExtended: 510,
	NetworkAuthenticationRequired: 511,
	WebServerReturnsAnUnknownError: 520,
	WebServerIsDown: 521,
	ConnectionTimedOut: 522,
	OriginIsUnreachable: 523,
	TimeoutOccurred: 524,
	SslHandshakeFailed: 525,
	InvalidSslCertificate: 526
};
Object.entries(HttpStatusCode).forEach(([key, value]) => {
	if (HttpStatusCode[value] === void 0) HttpStatusCode[value] = key;
});
//#endregion
//#region node_modules/.pnpm/axios@1.20.0_debug@4.4.3/node_modules/axios/lib/axios.js
/**
* Create an instance of Axios
*
* @param {Object} defaultConfig The default config for the instance
*
* @returns {Axios} A new instance of Axios
*/
function createInstance(defaultConfig) {
	const context = new Axios(defaultConfig);
	const instance = bind(Axios.prototype.request, context);
	utils_default.extend(instance, Axios.prototype, context, { allOwnKeys: true });
	utils_default.extend(instance, context, null, { allOwnKeys: true });
	instance.create = function create(instanceConfig) {
		return createInstance(mergeConfig(defaultConfig, instanceConfig));
	};
	return instance;
}
const axios = createInstance(defaults);
axios.Axios = Axios;
axios.CanceledError = CanceledError;
axios.CancelToken = CancelToken;
axios.isCancel = isCancel;
axios.VERSION = VERSION$1;
axios.toFormData = toFormData;
axios.AxiosError = AxiosError;
axios.Cancel = axios.CanceledError;
axios.all = function all(promises) {
	return Promise.all(promises);
};
axios.spread = spread;
axios.isAxiosError = isAxiosError;
axios.mergeConfig = mergeConfig;
axios.AxiosHeaders = AxiosHeaders;
axios.formToJSON = (thing) => formDataToJSON(utils_default.isHTMLForm(thing) ? new FormData(thing) : thing);
axios.getAdapter = adapters_default.getAdapter;
axios.HttpStatusCode = HttpStatusCode;
axios.default = axios;
//#endregion
//#region src/services/internal/transport/types.ts
/**
* 传输层失败（network / timeout）。
*
* HTTP 状态码（432 / 429 / 403 / 3xx / 登录页）由 `FetcherService` 分类，
* transport 只负责把「没有响应」的失败包装成本类型。
*/
var TransportFailure = class extends Error {
	kind;
	constructor(kind, message, options) {
		super(message, options);
		this.name = "TransportFailure";
		this.kind = kind;
	}
};
/** 读取全局 fetch；不存在的运行时返回 `undefined`。 */
function getGlobalFetch() {
	const impl = globalThis.fetch;
	return typeof impl === "function" ? impl : void 0;
}
//#endregion
//#region src/services/internal/transport/AxiosTransport.ts
/** 把代理 URL 解析成 axios 的 proxy 配置；非法 URL 抛 `CONFIG_INVALID`。 */
function parseProxyUrl(value) {
	let parsed;
	try {
		parsed = new URL(value);
	} catch {
		throw new InvalidConfigError(`Invalid proxy URL: ${value}`, {
			field: "proxy",
			value
		});
	}
	if (parsed.protocol !== "http:" && parsed.protocol !== "https:") throw new InvalidConfigError(`Proxy URL must use http(s): ${value}`, {
		field: "proxy",
		value
	});
	return {
		protocol: parsed.protocol.replace(":", ""),
		host: parsed.hostname,
		port: parsed.port === "" ? parsed.protocol === "https:" ? 443 : 80 : Number.parseInt(parsed.port),
		...parsed.username === "" && parsed.password === "" ? {} : { auth: {
			username: decodeURIComponent(parsed.username),
			password: decodeURIComponent(parsed.password)
		} }
	};
}
/** 把 axios 的 `AxiosHeaders` / 普通对象统一成小写键的响应头。 */
function normalizeHeaders$1(headers) {
	if (!headers || typeof headers !== "object") return {};
	const source = typeof headers.toJSON === "function" ? headers.toJSON() : headers;
	if (!source || typeof source !== "object") return {};
	const result = {};
	for (const [key, value] of Object.entries(source)) {
		const lower = key.toLowerCase();
		if (Array.isArray(value)) result[lower] = value.map((item) => String(item));
		else if (value === void 0 || value === null) result[lower] = void 0;
		else result[lower] = String(value);
	}
	return result;
}
function isTimeoutError(error) {
	return error.code === "ECONNABORTED" || error.code === "ETIMEDOUT" || error.code === "ESOCKETTIMEDOUT";
}
/**
* axios 传输实现（默认）。
*
* 契约要点：
* - 所有 HTTP 状态码都作为正常响应返回（`validateStatus: () => true`）。
* - `redirect: 'manual'` 使用 `maxRedirects: 0`，3xx 原样返回。
* - 只有网络 / 超时失败抛 `TransportFailure`。
*/
function axiosTransport(options = {}) {
	const client = options.client ?? axios.create({ timeout: options.timeoutMs });
	return { async send(request) {
		const config = {
			method: request.method,
			url: request.url,
			headers: { ...request.headers },
			params: request.query,
			data: request.method === "POST" ? request.body : void 0,
			timeout: request.timeoutMs,
			signal: request.signal,
			validateStatus: () => true,
			...request.redirect === "manual" ? { maxRedirects: 0 } : {},
			...request.proxy === void 0 ? {} : { proxy: request.proxy === false ? false : parseProxyUrl(request.proxy) }
		};
		try {
			const response = await client.request(config);
			return {
				status: response.status ?? 200,
				headers: normalizeHeaders$1(response.headers),
				data: response.data
			};
		} catch (error) {
			if (axios.isAxiosError(error)) {
				if (error.response) return {
					status: error.response.status,
					headers: normalizeHeaders$1(error.response.headers),
					data: error.response.data
				};
				throw new TransportFailure(isTimeoutError(error) ? "timeout" : "network", error.message, { cause: error });
			}
			throw new TransportFailure("network", error instanceof Error ? error.message : String(error), { cause: error });
		}
	} };
}
//#endregion
//#region src/services/internal/transport/FetchTransport.ts
function appendQuery(url, query) {
	if (!query) return;
	for (const [key, value] of Object.entries(query)) {
		if (value === void 0 || value === null) continue;
		if (Array.isArray(value)) {
			for (const item of value) if (item !== void 0 && item !== null) url.searchParams.append(key, String(item));
			continue;
		}
		url.searchParams.append(key, typeof value === "object" ? JSON.stringify(value) : String(value));
	}
}
function buildBody(body, headers) {
	if (!body) return void 0;
	const contentType = headers["content-type"] ?? "";
	if (contentType.includes("application/x-www-form-urlencoded")) {
		const params = new URLSearchParams();
		for (const [key, value] of Object.entries(body)) if (value !== void 0 && value !== null) params.append(key, String(value));
		return params.toString();
	}
	headers["content-type"] = contentType === "" ? "application/json" : contentType;
	return JSON.stringify(body);
}
function normalizeHeaders(response) {
	const result = {};
	if (typeof response.headers.forEach === "function") response.headers.forEach((value, key) => {
		const lower = key.toLowerCase();
		result[lower] = result[lower] === void 0 ? value : [...Array.isArray(result[lower]) ? result[lower] : [result[lower]], value];
	});
	const setCookies = response.headers.getSetCookie?.();
	if (setCookies && setCookies.length > 0) result["set-cookie"] = setCookies;
	else if (result["set-cookie"] === void 0) {
		const value = response.headers.get("set-cookie");
		if (value !== null) result["set-cookie"] = value;
	}
	return result;
}
function parseBody(text) {
	if (text === "") return "";
	try {
		return JSON.parse(text);
	} catch {
		return text;
	}
}
/**
* 原生 fetch 传输实现（Worker / Edge / Deno / Bun / 浏览器 / 测试替身）。
*
* 与 `AxiosTransport` 的契约一致：所有 HTTP 状态码正常返回，只有网络 / 超时抛 `TransportFailure`。
* `proxy` 由宿主 fetch 实现决定，本实现忽略（Node 的 fetch 代理需通过 dispatcher 注入）。
*/
function fetchTransport(options = {}) {
	return { async send(request) {
		const fetchImpl = options.fetch ?? getGlobalFetch();
		if (!fetchImpl) throw new TransportFailure("network", "fetch is not available in this runtime; inject one via fetchTransport({ fetch }).");
		const url = new URL(request.url);
		appendQuery(url, request.query);
		const headers = {};
		for (const [key, value] of Object.entries(request.headers)) headers[key.toLowerCase()] = value;
		const body = request.method === "POST" ? buildBody(request.body, headers) : void 0;
		const controller = new AbortController();
		let timedOut = false;
		const timer = setTimeout(() => {
			timedOut = true;
			controller.abort();
		}, request.timeoutMs);
		const abortFromCaller = () => controller.abort();
		request.signal?.addEventListener("abort", abortFromCaller, { once: true });
		try {
			const response = await fetchImpl(url.toString(), {
				method: request.method,
				headers,
				body,
				redirect: request.redirect,
				signal: controller.signal
			});
			return {
				status: response.status,
				headers: normalizeHeaders(response),
				data: parseBody(await response.text()),
				url: response.url ?? url.toString()
			};
		} catch (error) {
			const isAbort = error instanceof Error && (error.name === "AbortError" || error.name === "TimeoutError");
			const message = error instanceof Error ? error.message : String(error);
			throw new TransportFailure(timedOut || isAbort ? "timeout" : "network", message, { cause: error });
		} finally {
			clearTimeout(timer);
			request.signal?.removeEventListener("abort", abortFromCaller);
		}
	} };
}
//#endregion
//#region src/types/archive/IArchiveFile.ts
/**
* 归档文件格式标识（与包版本解耦，见 `schemas/weibo-user-archive/v3.json`）。
*/
const ARCHIVE_SCHEMA_ID = "weibo-user-archive/v3";
/**
* 归档 JSON Schema 的 canonical URL（文档站托管，随包同时发布离线副本）。
*
* 该地址同时用于归档文件的 `$schema` 字段与 schema 文档的 `$id`，
* 当前版本内保持稳定；破坏性变更时新增 `v4.json`。
*/
const ARCHIVE_SCHEMA_URL = "https://weibo-sdk.chilfish.top/schemas/weibo-user-archive/v3.json";
//#endregion
//#region src/services/public/userArchive/issues.ts
const FATAL_CODES = /* @__PURE__ */ new Set([
	"AUTH_SESSION_EXPIRED",
	"CONFIG_INVALID",
	"RESUME_MISMATCH",
	"RATE_LIMITED"
]);
function toUserArchiveIssue(stage, error, extra) {
	if (error instanceof WeiboSDKError) return {
		stage,
		code: error.code,
		level: error.level,
		retryable: error.retryable,
		message: error.message,
		...extra,
		...error.context === void 0 ? {} : { context: error.context }
	};
	return {
		stage,
		code: "UNKNOWN",
		message: error instanceof Error ? error.message : String(error),
		...extra
	};
}
function dedupeUserArchiveIssues(issues) {
	const seen = /* @__PURE__ */ new Set();
	return issues.filter((issue) => {
		const key = [
			issue.stage,
			issue.mblogId,
			issue.commentId,
			issue.code,
			issue.message
		].join("|");
		if (seen.has(key)) return false;
		seen.add(key);
		return true;
	});
}
/** Cookie / 配置 / 持续限流错误继续跑其他切片没有意义，直接停止派发。 */
function isFatalUserArchiveError(error) {
	return error instanceof WeiboSDKError && FATAL_CODES.has(error.code);
}
//#endregion
//#region src/services/public/userArchive/time.ts
/** 解析上游 `created_at`（如 `Mon Oct 19 13:56:50 +0800 2026`）为 unix 秒。 */
function parseArchiveCreatedAt(value) {
	const ms = Date.parse(value);
	return Number.isFinite(ms) ? Math.floor(ms / 1e3) : void 0;
}
function withinUserArchiveRange(tweet, since, until) {
	const seconds = parseArchiveCreatedAt(tweet.createdAt);
	if (seconds === void 0) return true;
	return seconds >= since && seconds <= until;
}
//#endregion
//#region src/services/public/userArchive/assemble.ts
/** 旧 journal 可能带 raw；归档 JSON 不再包含 raw，合并时统一剥掉。 */
function stripUserArchiveRaw(record) {
	if (!("raw" in record)) return record;
	const copy = { ...record };
	delete copy.raw;
	return copy;
}
/** 同一个 mblogId 出现多次时，优先保留 issues 更少的一条；相同则保留更晚写入的。 */
function dedupeUserArchiveRecords(records) {
	const byId = /* @__PURE__ */ new Map();
	for (const entry of records) {
		const current = byId.get(entry.mblogId);
		if (!current || entry.issues.length <= current.issues.length) byId.set(entry.mblogId, entry);
	}
	return [...byId.values()];
}
/** 各切片 info.total 之和；没有可用总数时返回 undefined。 */
function estimateUserArchiveTotal(meta) {
	const totals = Object.values(meta.totals ?? {});
	if (totals.length === 0) return void 0;
	let total = 0;
	for (const value of totals) total += value;
	return total > 0 ? total : void 0;
}
/** 把各切片记录合并成最终归档：去重、排序、统计。 */
function assembleUserArchive(input) {
	const best = dedupeUserArchiveRecords(input.records);
	const tweets = best.map((entry) => stripUserArchiveRaw(entry.record));
	const errors = dedupeUserArchiveIssues([
		...input.issues,
		...input.aborted ? [{
			stage: "timeline",
			code: "ABORTED",
			message: "Archive aborted by signal."
		}] : [],
		...input.fatalError === void 0 ? [] : [toUserArchiveIssue("timeline", input.fatalError)],
		...best.flatMap((entry) => entry.issues)
	]);
	const complete = !input.aborted && input.fatalError === void 0 && errors.length === 0;
	tweets.sort((a, b) => (parseArchiveCreatedAt(b.tweet.createdAt) ?? 0) - (parseArchiveCreatedAt(a.tweet.createdAt) ?? 0));
	const { config } = input.meta;
	const estimatedTotal = estimateUserArchiveTotal(input.meta);
	const coverage = estimatedTotal === void 0 ? void 0 : Math.min(1, tweets.length / estimatedTotal);
	const summary = {
		uid: config.uid,
		tweets: tweets.length,
		comments: tweets.reduce((sum, tweet) => sum + tweet.comments.length, 0),
		replies: tweets.reduce((sum, tweet) => sum + tweet.comments.reduce((inner, comment) => inner + (comment.replies?.length ?? 0), 0), 0),
		errors: errors.length,
		complete,
		...estimatedTotal === void 0 ? {} : { estimatedTotal },
		...coverage === void 0 ? {} : { coverage }
	};
	return {
		file: {
			$schema: ARCHIVE_SCHEMA_URL,
			schema: ARCHIVE_SCHEMA_ID,
			generatedAt: (/* @__PURE__ */ new Date()).toISOString(),
			complete,
			query: {
				uid: config.uid,
				range: {
					since: {
						...config.range.since,
						iso: (/* @__PURE__ */ new Date(config.range.since.unix * 1e3)).toISOString()
					},
					until: {
						...config.range.until,
						iso: (/* @__PURE__ */ new Date(config.range.until.unix * 1e3)).toISOString()
					}
				},
				includeComments: config.options.includeComments,
				includeReplies: config.options.includeReplies,
				includeReposts: config.options.includeReposts,
				commentOrder: config.options.commentOrder
			},
			user: input.meta.user,
			stats: {
				tweets: summary.tweets,
				comments: summary.comments,
				replies: summary.replies,
				errors: summary.errors
			},
			tweets,
			errors
		},
		summary,
		complete,
		errors
	};
}
const MIN_PAGE_LIMIT = 100;
const MAX_PAGE_LIMIT = 500;
/** 把调用方给的页大小钳制到 100–500，缺省 200。 */
function clampUserArchiveRecordPageLimit(limit) {
	if (limit === void 0 || !Number.isFinite(limit)) return 200;
	return Math.min(MAX_PAGE_LIMIT, Math.max(MIN_PAGE_LIMIT, Math.trunc(limit)));
}
/** 分页顺序：`createdAt` 倒序，同一时间再按 `mblogId` 倒序。 */
function compareUserArchiveRecordOrder(a, b) {
	const left = parseArchiveCreatedAt(a.createdAt) ?? 0;
	const right = parseArchiveCreatedAt(b.createdAt) ?? 0;
	if (left !== right) return right - left;
	if (a.mblogId === b.mblogId) return 0;
	return a.mblogId < b.mblogId ? 1 : -1;
}
function userArchiveRecordCursor(entry) {
	return {
		createdAt: entry.record.tweet.createdAt,
		mblogId: entry.mblogId
	};
}
/**
* 逐页遍历 store 里的记录，内存只跟一页有关。
*
* - `store` 实现了 `loadRecordsPage`：按游标翻页；
* - 没实现：回退到 `loadRecords()` 整表读取（旧行为，仅作兼容）。
*
* 页面为空、`hasMore` 为 `false` 或游标没有前进时停止，实现有问题也不会死循环。
*/
async function* iterateUserArchiveRecords(store, options = {}) {
	const limit = clampUserArchiveRecordPageLimit(options.limit);
	if (store.loadRecordsPage) {
		let cursor;
		for (;;) {
			const page = await store.loadRecordsPage({
				...cursor === void 0 ? {} : { cursor },
				limit
			});
			for (const entry of page.records) yield entry;
			const last = page.records.at(-1);
			if (!page.hasMore || last === void 0) return;
			const next = userArchiveRecordCursor(last);
			if (cursor !== void 0 && compareUserArchiveRecordOrder(next, cursor) === 0) return;
			cursor = next;
		}
	}
	const records = await store.loadRecords();
	for (let index = 0; index < records.length; index += 1) yield records[index];
}
/** 归档记录里楼的条数（一级评论下的 `replies` 之和）。 */
function countUserArchiveReplies(record) {
	return record.comments.reduce((sum, comment) => sum + (comment.replies?.length ?? 0), 0);
}
function createUserArchiveRecordIndex() {
	const best = /* @__PURE__ */ new Map();
	const completed = /* @__PURE__ */ new Set();
	const retryTargets = /* @__PURE__ */ new Map();
	return {
		completed,
		retryTargets,
		add(entry) {
			const current = best.get(entry.mblogId);
			if (current !== void 0 && entry.issues.length > current.issues.length) return;
			best.set(entry.mblogId, {
				issues: entry.issues,
				comments: entry.record.comments.length,
				replies: countUserArchiveReplies(entry.record)
			});
			if (entry.issues.length === 0) {
				completed.add(entry.mblogId);
				retryTargets.delete(entry.mblogId);
				return;
			}
			completed.delete(entry.mblogId);
			retryTargets.set(entry.mblogId, entry);
		},
		stats() {
			let comments = 0;
			let replies = 0;
			for (const entry of best.values()) {
				comments += entry.comments;
				replies += entry.replies;
			}
			return {
				tweets: best.size,
				comments,
				replies
			};
		},
		issues() {
			const issues = [];
			for (const entry of best.values()) issues.push(...entry.issues);
			return issues;
		}
	};
}
/** 按页读完整库并聚合；不保留正文。 */
async function loadUserArchiveRecordIndex(store, options = {}) {
	const index = createUserArchiveRecordIndex();
	for await (const entry of iterateUserArchiveRecords(store, options)) index.add(entry);
	return index;
}
//#endregion
//#region src/services/public/userArchive/memoryStore.ts
/** 有序视图里第一条「晚于游标」的位置；数组按 `compareUserArchiveRecordOrder` 升序。 */
function findAfter(records, cursor) {
	if (cursor === void 0) return 0;
	let low = 0;
	let high = records.length;
	while (low < high) {
		const mid = low + high >>> 1;
		if (compareUserArchiveRecordOrder(userArchiveRecordCursor(records[mid]), cursor) <= 0) low = mid + 1;
		else high = mid;
	}
	return low;
}
/** 内存实现：一次运行 / 测试用；不跨进程持久化。 */
function createMemoryUserArchiveStore() {
	let meta;
	const slices = /* @__PURE__ */ new Map();
	const records = [];
	const issues = [];
	let orderedRecords;
	const ordered = () => {
		if (orderedRecords !== void 0) return orderedRecords;
		orderedRecords = dedupeUserArchiveRecords(records).slice().sort((a, b) => compareUserArchiveRecordOrder(userArchiveRecordCursor(a), userArchiveRecordCursor(b)));
		return orderedRecords;
	};
	const loadRecordsPage = async (request = {}) => {
		const requested = request.limit;
		const limit = requested === void 0 || !Number.isFinite(requested) ? 200 : Math.max(1, Math.trunc(requested));
		const pool = request.slice === void 0 ? ordered() : ordered().filter((entry) => entry.slice === request.slice);
		const start = findAfter(pool, request.cursor);
		return {
			records: pool.slice(start, start + limit),
			hasMore: start + limit < pool.length
		};
	};
	return {
		async loadMeta() {
			return meta;
		},
		async saveMeta(next) {
			meta = next;
		},
		async loadSlices() {
			return [...slices.values()];
		},
		async loadRecords(slice) {
			return slice === void 0 ? [...records] : records.filter((entry) => entry.slice === slice);
		},
		loadRecordsPage,
		async appendRecord(entry) {
			records.push(entry);
			orderedRecords = void 0;
		},
		async saveCheckpoint(slice, checkpoint) {
			const current = slices.get(slice.key);
			slices.set(slice.key, {
				slice,
				done: current?.done ?? false,
				checkpoint
			});
		},
		async markSliceDone(slice) {
			const current = slices.get(slice.key);
			slices.set(slice.key, {
				slice,
				done: true,
				...current?.checkpoint === void 0 ? {} : { checkpoint: current.checkpoint }
			});
		},
		async appendIssue(issue) {
			issues.push(issue);
		},
		async loadIssues() {
			return [...issues];
		},
		async clear() {
			meta = void 0;
			slices.clear();
			records.length = 0;
			orderedRecords = void 0;
			issues.length = 0;
		}
	};
}
//#endregion
//#region src/models/data/migrateTweet.ts
function isRecord$11(value) {
	return value !== null && typeof value === "object" && !Array.isArray(value);
}
/** v2 顶层计数 → v3 `stats` 字段。 */
const COUNTER_FIELDS = {
	readCount: "reads",
	playCount: "plays",
	editCount: "edits"
};
/** v2 顶层标记 → v3 `flags` 字段。 */
const FLAG_FIELDS = {
	isTop: "pinned",
	isOriginal: "original"
};
function migrateNode(value) {
	if (Array.isArray(value)) return value.map(migrateNode);
	if (!isRecord$11(value)) return value;
	const out = {};
	const counters = {};
	const flags = {};
	for (const [key, entry] of Object.entries(value)) {
		const counter = COUNTER_FIELDS[key];
		if (counter) {
			if (typeof entry === "number") counters[counter] = entry;
			continue;
		}
		const flag = FLAG_FIELDS[key];
		if (flag) {
			if (typeof entry === "boolean") flags[flag] = entry;
			continue;
		}
		out[key] = migrateNode(entry);
	}
	if (Object.keys(counters).length > 0) out.stats = {
		...isRecord$11(out.stats) ? out.stats : {},
		...counters
	};
	if (Object.keys(flags).length > 0) out.flags = {
		...isRecord$11(out.flags) ? out.flags : {},
		...flags
	};
	return out;
}
/**
* 把 v2 `ITweet` 存档记录迁移到 v3（纯函数）。
*
* v2 → v3 只做结构与命名收敛，不补新数据：
* - `readCount` / `playCount` / `editCount` → `stats.reads` / `stats.plays` / `stats.edits`；
* - `isTop` / `isOriginal` → `flags.pinned` / `flags.original`；
* - 其余字段原样保留，`retweetedStatus` / `comments` / `replies` / `replyTo` 递归生效。
*/
function migrateTweetV2toV3(record) {
	return migrateNode(record);
}
//#endregion
//#region src/services/public/userArchive/merge.ts
/** 上一版归档格式；读取时把记录迁移到当前契约。 */
const ARCHIVE_SCHEMA_ID_V2 = "weibo-user-archive/v2";
function invalid$1(message, field, value) {
	return new InvalidConfigError(message, {
		field,
		...value === void 0 ? {} : { value }
	});
}
function isRecord$10(value) {
	return value !== null && typeof value === "object" && !Array.isArray(value);
}
function generatedAtOf(file) {
	const parsed = Date.parse(file.generatedAt ?? "");
	return Number.isFinite(parsed) ? parsed : 0;
}
function uidOf(file) {
	const uid = file.query?.uid ?? file.user?.id;
	return uid === void 0 || uid === null ? "" : String(uid);
}
/** 归档记录的稳定主键；旧文件可能只在 tweet 上带 id。 */
function recordId(record) {
	const id = record.mblogId || record.tweet?.mblogId || record.tweet?.id;
	return id === void 0 ? "" : String(id);
}
function mediaCount(record) {
	return record.tweet?.media?.length ?? 0;
}
function textLength(record) {
	return record.tweet?.text?.length ?? 0;
}
/** 越小越优先：issue 更少 → 媒体更多 → 正文更长 → 归档更新。 */
function compareCandidates(a, b) {
	if (a.issues !== b.issues) return a.issues - b.issues;
	const media = mediaCount(b.record) - mediaCount(a.record);
	if (media !== 0) return media;
	const text = textLength(b.record) - textLength(a.record);
	if (text !== 0) return text;
	const generated = generatedAtOf(b.input) - generatedAtOf(a.input);
	return generated !== 0 ? generated : a.order - b.order;
}
/** 按 id 并集：保序、重复项递归合并楼中楼。没有 id 的项原样追加。 */
function mergeComments(groups) {
	const order = [];
	const byId = /* @__PURE__ */ new Map();
	const idless = [];
	for (const group of groups) for (const comment of group) {
		if (!comment.id) {
			idless.push(comment);
			continue;
		}
		const current = byId.get(comment.id);
		if (!current) {
			byId.set(comment.id, comment);
			order.push(comment.id);
			continue;
		}
		byId.set(comment.id, mergeComment(current, comment));
	}
	return [...order.map((id) => byId.get(id)), ...idless];
}
function mergeReplies(a, b) {
	if (!a?.length && !b?.length) return void 0;
	return mergeComments([a ?? [], b ?? []]);
}
function mergeComment(a, b) {
	const replies = mergeReplies(a.replies, b.replies);
	const totalReplies = Math.max(a.totalReplies ?? 0, b.totalReplies ?? 0);
	return {
		...a,
		...replies === void 0 ? {} : { replies },
		...totalReplies > 0 ? { totalReplies } : {}
	};
}
function compareReposts(a, b) {
	const media = (b.media?.length ?? 0) - (a.media?.length ?? 0);
	return media !== 0 ? media : (b.text?.length ?? 0) - (a.text?.length ?? 0);
}
function mergeReposts(groups) {
	const order = [];
	const byId = /* @__PURE__ */ new Map();
	const idless = [];
	for (const group of groups) for (const repost of group) {
		const id = repost.mblogId || repost.id;
		if (!id) {
			idless.push(repost);
			continue;
		}
		const current = byId.get(id);
		if (!current) {
			byId.set(id, repost);
			order.push(id);
			continue;
		}
		if (compareReposts(repost, current) < 0) byId.set(id, repost);
	}
	return [...order.map((id) => byId.get(id)), ...idless];
}
function mergeRecord(candidates) {
	const base = [...candidates].sort(compareCandidates)[0];
	const ordered = [base, ...candidates.filter((candidate) => candidate !== base)];
	const id = recordId(base.record);
	const comments = mergeComments(ordered.map((candidate) => candidate.record.comments ?? []));
	const reposts = ordered.map((candidate) => candidate.record.reposts).filter((value) => value !== void 0);
	return {
		...base.record,
		mblogId: id,
		source: base.record.source ?? "timeline",
		tweet: base.record.tweet,
		comments,
		...reposts.length === 0 ? {} : { reposts: mergeReposts(reposts) }
	};
}
/** 同一 mblogId 在别的归档里已经完整拿到时，旧 issue 视为已解决。 */
function isResolvedIssue(issue, files) {
	if (!issue.mblogId) return false;
	return files.some((file) => {
		if (!(file.tweets ?? []).some((entry) => recordId(entry) === issue.mblogId)) return false;
		if ((issue.stage === "comments" || issue.stage === "replies") && file.query?.includeComments === false) return false;
		if (issue.stage === "reposts" && file.query?.includeReposts === false) return false;
		return !(file.errors ?? []).some((other) => other.mblogId === issue.mblogId && other.stage === issue.stage && other.commentId === issue.commentId);
	});
}
function mergeRange(files) {
	const ranges = files.map((file) => file.query?.range).filter((range) => isRecord$10(range) && isRecord$10(range.since) && isRecord$10(range.until));
	const first = ranges[0];
	if (!first) throw invalid$1("Cannot merge archives without query.range.", "range");
	let since = first.since;
	let until = first.until;
	for (const range of ranges) {
		if (range.since.unix < since.unix) since = range.since;
		if (range.until.unix > until.unix) until = range.until;
	}
	return {
		since: { ...since },
		until: { ...until }
	};
}
function assertArchiveFile(value, index) {
	const label = `Input #${index + 1}`;
	if (!isRecord$10(value) || !Array.isArray(value.tweets)) throw invalid$1(`${label} is not a weibo-sdk user archive: missing tweets array.`, "tweets", index);
	if (value.schema !== "weibo-user-archive/v3" && value.schema !== ARCHIVE_SCHEMA_ID_V2) throw invalid$1(`${label} is not a ${ARCHIVE_SCHEMA_ID} archive (schema: ${JSON.stringify(value.schema)}).`, "schema", value.schema);
	for (const [itemIndex, entry] of value.tweets.entries()) {
		if (!isRecord$10(entry) || !isRecord$10(entry.tweet)) throw invalid$1(`${label} tweet #${itemIndex + 1} is malformed.`, "tweets", itemIndex);
		if (!Array.isArray(entry.comments)) throw invalid$1(`${label} tweet #${itemIndex + 1} is missing comments array.`, "comments", itemIndex);
	}
}
function migrateTweet(record) {
	return migrateTweetV2toV3(record);
}
/** 把 v2 归档记录迁移到当前契约；v3 文件原样返回。 */
function upgradeArchiveFile(file) {
	if (file.schema !== ARCHIVE_SCHEMA_ID_V2) return file;
	return {
		...file,
		$schema: ARCHIVE_SCHEMA_URL,
		schema: ARCHIVE_SCHEMA_ID,
		tweets: file.tweets.map((record) => ({
			...record,
			tweet: migrateTweet(record.tweet),
			...record.reposts === void 0 ? {} : { reposts: record.reposts.map(migrateTweet) }
		}))
	};
}
/**
* 合并多份 `weibo-user-archive/v3` 归档（纯函数，不读写文件）。
*
* - 按 `mblogId` 合并：微博本体取信息更全的一份，评论 / 楼中楼 / 转发按 id 并集；
* - 只允许同一 uid；`query.range` 取覆盖包络，内容开关取交集；
* - 结果与输入顺序无关（`generatedAt` 相同时取先出现的），并且幂等；
* - `weibo-user-archive/v2` 输入按 `migrateTweetV2toV3` 迁移后参与合并，输出恒为 v3。
*/
function mergeArchiveFiles(files, options = {}) {
	if (files.length === 0) throw invalid$1("At least one archive is required.", "archives");
	files.forEach(assertArchiveFile);
	const archives = files.map(upgradeArchiveFile);
	const uids = new Set(archives.map(uidOf).filter((uid) => uid !== ""));
	if (uids.size > 1) throw invalid$1(`Cannot merge archives from different accounts: ${[...uids].join(", ")}.`, "uid", [...uids]);
	const uid = [...uids][0];
	if (!uid) throw invalid$1("Cannot merge archives without a uid.", "uid");
	const latest = archives.reduce((current, file) => generatedAtOf(file) >= generatedAtOf(current) ? file : current);
	const user = latest.user ?? archives.find((file) => file.user)?.user;
	if (!user) throw invalid$1("Cannot merge archives without user information.", "user");
	const groups = /* @__PURE__ */ new Map();
	let inputTweets = 0;
	archives.forEach((file, order) => {
		const issueCounts = /* @__PURE__ */ new Map();
		for (const issue of file.errors ?? []) if (issue.mblogId) issueCounts.set(issue.mblogId, (issueCounts.get(issue.mblogId) ?? 0) + 1);
		for (const record of file.tweets) {
			const id = recordId(record);
			if (!id) throw invalid$1(`Input #${order + 1} contains a record without mblogId.`, "mblogId");
			inputTweets += 1;
			const candidate = {
				record,
				input: file,
				order,
				issues: issueCounts.get(id) ?? 0
			};
			const group = groups.get(id);
			if (group) group.push(candidate);
			else groups.set(id, [candidate]);
		}
	});
	const tweets = [...groups.entries()].map(([id, candidates]) => ({
		id,
		record: mergeRecord(candidates)
	})).sort((a, b) => {
		const timeA = parseArchiveCreatedAt(a.record.tweet?.createdAt ?? "") ?? 0;
		return (parseArchiveCreatedAt(b.record.tweet?.createdAt ?? "") ?? 0) - timeA || a.id.localeCompare(b.id);
	}).map((item) => item.record);
	const errors = dedupeUserArchiveIssues(archives.flatMap((file) => file.errors ?? [])).filter((issue) => !isResolvedIssue(issue, archives));
	const complete = errors.length === 0;
	return {
		file: {
			$schema: ARCHIVE_SCHEMA_URL,
			schema: ARCHIVE_SCHEMA_ID,
			generatedAt: (options.now ?? /* @__PURE__ */ new Date()).toISOString(),
			complete,
			query: {
				uid,
				range: mergeRange(archives),
				includeComments: archives.every((item) => item.query?.includeComments !== false),
				includeReplies: archives.every((item) => item.query?.includeReplies !== false),
				includeReposts: archives.every((item) => item.query?.includeReposts !== false),
				commentOrder: latest.query?.commentOrder === "hot" ? "hot" : "time"
			},
			user,
			stats: {
				tweets: tweets.length,
				comments: tweets.reduce((sum, tweet) => sum + tweet.comments.length, 0),
				replies: tweets.reduce((sum, tweet) => sum + tweet.comments.reduce((inner, comment) => inner + (comment.replies?.length ?? 0), 0), 0),
				errors: errors.length
			},
			tweets,
			errors
		},
		inputs: files.length,
		inputTweets,
		tweets: tweets.length,
		deduped: inputTweets - tweets.length
	};
}
//#endregion
//#region src/types/archive/IUserArchive.ts
/** 用户归档任务 journal 的格式标识；与 `scripts/archive-user` 的切片 journal 兼容。 */
const USER_ARCHIVE_JOURNAL_SCHEMA = "weibo-user-archive-journal/v2";
//#endregion
//#region src/types/domain/ITweet.ts
/**
* ITweet 存档契约版本（v3，2026-10-27）。
*
* `ITweet` 是 SDK 对单条微博的存档与展示结构，归档流与 `ArchiveFile` 都以它为准。
* 版本规则（与包版本解耦，见 website/reference/tweet-contract.md）：
* - **当前版本内**：字段只增不改——仅允许新增 optional 字段（读取方忽略未知键，非破坏）；
* - **下一版本**：rename / remove / 类型或语义变更必须升契约版本，随包 major 发布，并提供迁移函数。
*
* v3 相对 v2 的破坏性变更：
* - 计数收敛进 `stats`：`readCount` → `stats.reads`、`playCount` → `stats.plays`、`editCount` → `stats.edits`；
* - 标记位收敛进 `flags`：`isTop` → `flags.pinned`、`isOriginal` → `flags.original`；
* - 新增 `flags` / `editedAt` / `tags` / `superTopic` / `contentNotices` / `stats.favorites`，
*   媒体新增 `focusPoint`，页面卡片新增 `summary`。
*/
const TWEET_CONTRACT_VERSION = 3;
/**
* 隐私可见性
*/
let TweetVisible = /* @__PURE__ */ function(TweetVisible) {
	/** 公开可见 */
	TweetVisible[TweetVisible["PUBLIC"] = 0] = "PUBLIC";
	/** 仅自己可见 */
	TweetVisible[TweetVisible["PRIVATE"] = 1] = "PRIVATE";
	/** 仅互关好友可见 */
	TweetVisible[TweetVisible["FRIENDS"] = 2] = "FRIENDS";
	/** 仅粉丝可见 */
	TweetVisible[TweetVisible["FOLLOWERS"] = 3] = "FOLLOWERS";
	/** 仅群组可见 */
	TweetVisible[TweetVisible["GROUP"] = 4] = "GROUP";
	return TweetVisible;
}({});
/**
* 媒体类型（对应上游 `mix_media_info` / 图片 `type` 的归一化结果）。
*/
let MediaType = /* @__PURE__ */ function(MediaType) {
	/** 静态图片 */
	MediaType["PIC"] = "pic";
	/** 视频 */
	MediaType["VIDEO"] = "video";
	/** 实况照片 */
	MediaType["LIVEPHOTO"] = "livephoto";
	/** 动图 */
	MediaType["GIF"] = "gif";
	/** 无法识别的类型（保留条目，避免丢数据） */
	MediaType["UNKNOWN"] = "unknown";
	return MediaType;
}({});
//#endregion
//#region src/types/domain/IUser.ts
/**
* 用户性别枚举
*/
let Gender = /* @__PURE__ */ function(Gender) {
	/** 男（上游 `m`） */
	Gender["Male"] = "m";
	/** 女（上游 `f`） */
	Gender["Female"] = "f";
	/** 未知 / 未填写（上游 `n`） */
	Gender["Unknown"] = "n";
	return Gender;
}({});
/**
* 微博认证类型（对应上游 `verified_type`）。
*
* 映射以真实响应为准：`-1` 普通用户、`0` 个人认证（黄 V），其余多为蓝 V；
* `200` / `220` 为达人类，`400` 为已故认证用户。
*/
let VerificationType = /* @__PURE__ */ function(VerificationType) {
	/** 未认证 / 普通用户 */
	VerificationType[VerificationType["Unverified"] = -1] = "Unverified";
	/** 个人认证（黄 V） */
	VerificationType[VerificationType["Personal"] = 0] = "Personal";
	/** 政府机构 */
	VerificationType[VerificationType["Government"] = 1] = "Government";
	/** 企业 */
	VerificationType[VerificationType["Enterprise"] = 2] = "Enterprise";
	/** 媒体 */
	VerificationType[VerificationType["Media"] = 3] = "Media";
	/** 校园 */
	VerificationType[VerificationType["School"] = 4] = "School";
	/** 网站 */
	VerificationType[VerificationType["Website"] = 5] = "Website";
	/** 应用 */
	VerificationType[VerificationType["App"] = 6] = "App";
	/** 团体 / 机构 */
	VerificationType[VerificationType["Organization"] = 7] = "Organization";
	/** 待审企业 */
	VerificationType[VerificationType["PendingEnterprise"] = 8] = "PendingEnterprise";
	/** 微博达人 */
	VerificationType[VerificationType["Influencer"] = 200] = "Influencer";
	/** 中高级达人 */
	VerificationType[VerificationType["SeniorInfluencer"] = 220] = "SeniorInfluencer";
	/** 已故认证用户 */
	VerificationType[VerificationType["Deceased"] = 400] = "Deceased";
	return VerificationType;
}({});
/** 无法扁平化的值（循环引用、嵌套 BigInt 等）的占位字符串。 */
const UNSERIALIZABLE = "[unserializable]";
function truncate$1(value, maxValueLength) {
	return value.length > maxValueLength ? `${value.slice(0, maxValueLength)}…` : value;
}
/**
* 把任意值收敛为 Wide Event 允许的 primitive。
*
* - `undefined` → 丢弃字段（返回 `undefined`）
* - `null` / `string` / `boolean` → 原样
* - `number` → 有限值原样；`NaN` / `Infinity` 归为 `null`（JSON 无法表达）
* - `bigint` → 十进制字符串
* - `function` / `symbol` → 丢弃字段
* - 对象 / 数组 / `Date` → JSON 字符串（截断）；循环引用等 → `[unserializable]`
*/
function toPrimitive(value, maxValueLength) {
	if (value === void 0) return void 0;
	if (value === null) return null;
	if (value instanceof Date) return truncate$1(Number.isNaN(value.getTime()) ? "Invalid Date" : value.toISOString(), maxValueLength);
	switch (typeof value) {
		case "string": return truncate$1(value, maxValueLength);
		case "number": return Number.isFinite(value) ? value : null;
		case "boolean": return value;
		case "bigint": return truncate$1(value.toString(), maxValueLength);
		case "function":
		case "symbol": return;
	}
	try {
		const json = JSON.stringify(value);
		if (json === void 0) return void 0;
		return truncate$1(json, maxValueLength);
	} catch {
		return UNSERIALIZABLE;
	}
}
/**
* 事件 → 扁平 primitive 记录（保留字段插入顺序，丢弃无法表达的值）。
*
* @param event 待扁平化的事件（Wide Event 或任意带 `event_name` 的对象）
* @param options `maxValueLength` 单字段截断上限；`now` 补时间戳的时钟
* @returns 只含 primitive 的键值记录；`timestamp` 缺失/非法时用 `now()` 补齐
*/
function toJsonlRecord(event, options = {}) {
	const { maxValueLength = 256, now = Date.now } = options;
	const record = {};
	for (const [key, value] of Object.entries(event ?? {})) {
		const primitive = toPrimitive(value, maxValueLength);
		if (primitive !== void 0) record[key] = primitive;
	}
	if (typeof record.timestamp !== "number") record.timestamp = now();
	return record;
}
/**
* 单个事件 → 单行 JSON（**不含**行尾换行）。
*
* 想要 NDJSON / JSONL 完整一行的场景请用 `createJsonlTelemetry`（它负责补 `\n` 并吞错）。
*
* @param event 待序列化的事件
* @param options 序列化选项
* @returns 一行 JSON 字符串（无换行）；理论上不会抛错（不可序列化值已降级为占位串）
*/
function serializeTelemetryEvent(event, options = {}) {
	return JSON.stringify(toJsonlRecord(event, options));
}
/**
* 构造 JSONL exporter，可直接作为 `config.telemetry` 传给 `WeiboSDK`。
*
* ```ts
* const telemetry = createJsonlTelemetry({ write: line => process.stdout.write(line) })
* const sdk = new WeiboSDK({ cookie, telemetry })
* ```
*
* 任何异常（含 `write` 抛错）都被吞掉并计入 `dropped`，不会中断归档。
*
* @param options `write`（必填，接收含 `\n` 的完整行）；`filter` 只导出部分事件；序列化选项
* @returns 带 `emit` / `written` / `dropped` 的 exporter
* @throws `TypeError` `options.write` 不是函数时（构造期即失败，属于编程错误）
*/
function createJsonlTelemetry(options) {
	const { write, filter, maxValueLength, now } = options;
	if (typeof write !== "function") throw new TypeError("createJsonlTelemetry: options.write must be a function");
	let written = 0;
	let dropped = 0;
	return {
		get written() {
			return written;
		},
		get dropped() {
			return dropped;
		},
		async emit(event) {
			if (event === null || typeof event !== "object") {
				dropped += 1;
				return;
			}
			try {
				if (filter && !filter(event)) {
					dropped += 1;
					return;
				}
			} catch {
				dropped += 1;
				return;
			}
			let line;
			try {
				line = `${serializeTelemetryEvent(event, {
					maxValueLength,
					now
				})}\n`;
			} catch {
				dropped += 1;
				return;
			}
			try {
				await write(line, event);
				written += 1;
			} catch {
				dropped += 1;
			}
		}
	};
}
/**
* 判断事件是否为 `archive_progress`（可直接作为 `filter`）。
*
* @param event 任意事件（允许 `null` / `undefined`）
* @returns 收窄后的 `ArchiveProgressEvent` 类型守卫结果
*/
function isArchiveProgress(event) {
	return !!event && event.event_name === "archive_progress";
}
function toCount(value) {
	if (typeof value !== "number" || !Number.isFinite(value)) return void 0;
	return Math.max(0, Math.floor(value));
}
function round1(value) {
	return Math.round(value * 10) / 10;
}
function formatPercent(percent) {
	return Number.isInteger(percent) ? String(percent) : percent.toFixed(1);
}
/**
* `archive_progress` → 百分比 / 剩余量 / 一行摘要（长任务 UI 与 CLI 共用）。
*
* - `percent`：`processed / total * 100`，clamp 到 0-100，保留一位小数；`total` 未知时缺省
* - `remaining`：优先用事件自带的 `remaining`，否则用 `total - processed`（不小于 0）
* - `text`：例如 `timeline 25/200 (12.5%) · 175 remaining`；
*   `total` 未知时为 `timeline 25 processed (total unknown)`
*
* @param event `archive_progress` 事件（非有限数字的计数按 0 / 缺省处理）
* @returns 摘要（`phase` / `processed` / `total?` / `remaining?` / `percent?` / `text`）；纯函数，不抛错
*/
function formatArchiveProgress(event) {
	const phase = typeof event.phase === "string" && event.phase.length > 0 ? event.phase : "unknown";
	const processed = toCount(event.processed) ?? 0;
	const total = toCount(event.total);
	const remaining = toCount(event.remaining) ?? (total === void 0 ? void 0 : Math.max(0, total - processed));
	const percent = total === void 0 ? void 0 : total === 0 ? 0 : round1(Math.min(100, Math.max(0, processed / total * 100)));
	const text = total === void 0 || percent === void 0 ? `${phase} ${processed} processed (total unknown)` : `${phase} ${processed}/${total} (${formatPercent(percent)}%) · ${remaining ?? 0} remaining`;
	return {
		phase,
		processed,
		...total === void 0 ? {} : { total },
		...remaining === void 0 ? {} : { remaining },
		...percent === void 0 ? {} : { percent },
		text
	};
}
//#endregion
//#region src/utils/logger.ts
const LEVEL_RANK = {
	debug: 0,
	info: 1,
	warn: 2,
	error: 3
};
const ERROR_EVENTS = /* @__PURE__ */ new Set([
	"request_error",
	"guest_token_error",
	"media_download_item_error",
	"archive_item_error",
	"self_check_error"
]);
const WARN_EVENTS = /* @__PURE__ */ new Set(["request_retry", "rate_limit_wait"]);
const DEBUG_EVENTS = /* @__PURE__ */ new Set([
	"request_start",
	"guest_token_issue",
	"media_download_start",
	"archive_progress",
	"sdk_init",
	"self_check_start"
]);
/**
* 敏感字段名（大小写、`-` / `_` 归一化后精确匹配）。
*
* `credential_id` 是 Cookie 指纹，不在此列表；它不是明文。
*/
const SENSITIVE_KEYS = /* @__PURE__ */ new Set([
	"cookie",
	"setcookie",
	"authorization",
	"xsrftoken",
	"xxsrftoken",
	"sub",
	"subp",
	"token",
	"accesstoken",
	"refreshtoken",
	"password",
	"secret"
]);
function ignoreRejection$1(result) {
	if (result && typeof result.then === "function") result.catch(() => {});
}
function isPrimitive(value) {
	return value === null || typeof value === "string" || typeof value === "number" || typeof value === "boolean";
}
/** 按事件名映射日志级别；未登记的事件按 `info`。 */
function levelForEvent(eventName) {
	if (ERROR_EVENTS.has(eventName)) return "error";
	if (WARN_EVENTS.has(eventName)) return "warn";
	if (DEBUG_EVENTS.has(eventName)) return "debug";
	return "info";
}
/** `level` 是否达到最低级别；`min` 未设置时全部放行。 */
function isLogLevelEnabled(level, min) {
	if (!min) return true;
	return LEVEL_RANK[level] >= LEVEL_RANK[min];
}
function normalizeKey(key) {
	return key.toLowerCase().replace(/[_-]/g, "");
}
/** 把敏感字段替换为 `[redacted]`，返回新对象。 */
function redactLogRecord(record) {
	const output = { ...record };
	for (const key of Object.keys(output)) if (SENSITIVE_KEYS.has(normalizeKey(key))) output[key] = "[redacted]";
	return output;
}
/**
* Wide Event / 生命周期事件 → 日志记录。
*
* 只搬运 primitive 字段；`self_check_error` 的 `error` 展开为 `error_name` / `error_message`。
*/
function toLogRecord(event) {
	const base = {
		level: levelForEvent(event.event_name),
		event_name: event.event_name,
		timestamp: event.timestamp,
		trace_id: event.trace_id
	};
	if (event.event_name === "self_check_error") {
		const error = event.error;
		if (error instanceof Error) {
			base.error_name = error.name;
			base.error_message = error.message;
		} else base.error_message = String(error);
		return base;
	}
	for (const [key, value] of Object.entries(event)) {
		if (key === "event_name" || key === "timestamp" || key === "trace_id") continue;
		if (isPrimitive(value)) base[key] = value;
	}
	return base;
}
function normalizeRecord(record, options) {
	const output = { ...record };
	if (typeof output.timestamp !== "number" || !Number.isFinite(output.timestamp)) output.timestamp = options.now();
	for (const key of Object.keys(output)) if (output[key] === void 0) delete output[key];
	return options.redact ? redactLogRecord(output) : output;
}
function serializeLogRecord(record, maxValueLength) {
	return serializeTelemetryEvent(record, { maxValueLength });
}
function formatValue(value) {
	if (typeof value === "string" && /[\s"=]/.test(value)) return JSON.stringify(value);
	return String(value);
}
function formatPrettyLog(record) {
	const head = `${new Date(record.timestamp ?? Date.now()).toISOString()} ${record.level.toUpperCase().padEnd(5)} ${record.event_name}`;
	const fields = Object.entries(record).filter(([key]) => key !== "level" && key !== "timestamp" && key !== "event_name").map(([key, value]) => `${key}=${formatValue(value)}`);
	return fields.length === 0 ? head : `${head} ${fields.join(" ")}`;
}
function resolveProcessStream(name) {
	const stream = globalThis.process?.[name];
	if (stream) return stream;
	return { write: name === "stderr" ? (chunk) => console.error(chunk.replace(/\n$/, "")) : (chunk) => console.log(chunk.replace(/\n$/, "")) };
}
/**
* 结构化 console logger。
*
* 默认写 **stderr**、单行 JSON、`info` 级别，并替换敏感字段。
* CLI 不要把日志写到 stdout：stdout 是数据 / NDJSON 协议。
*
* @example
* ```ts
* const sdk = new WeiboSDK({ cookie, logger: createConsoleLogger({ level: 'debug' }) })
* ```
*/
function createConsoleLogger(options = {}) {
	const level = options.level ?? "info";
	const format = options.format ?? "json";
	const redact = options.redact ?? true;
	const now = options.now ?? Date.now;
	const stream = options.stream === void 0 || typeof options.stream === "string" ? resolveProcessStream(options.stream ?? "stderr") : options.stream;
	return {
		level,
		log(record) {
			if (!isLogLevelEnabled(record.level, level)) return;
			try {
				const normalized = normalizeRecord(record, {
					now,
					redact
				});
				const line = format === "json" ? serializeLogRecord(normalized) : formatPrettyLog(normalized);
				stream.write(`${line}\n`);
			} catch {}
		}
	};
}
/**
* JSONL logger：一行一条记录，可直接落文件 / 转发日志平台。
*
* `write` 抛错或 reject 只计入 `dropped`，不会影响业务。
*/
function createJsonlLogger(options) {
	if (typeof options.write !== "function") throw new TypeError("createJsonlLogger: options.write must be a function");
	const level = options.level ?? "info";
	const redact = options.redact ?? true;
	const now = options.now ?? Date.now;
	let written = 0;
	let dropped = 0;
	return {
		level,
		get written() {
			return written;
		},
		get dropped() {
			return dropped;
		},
		async log(record) {
			if (!isLogLevelEnabled(record.level, level)) return;
			try {
				const normalized = normalizeRecord(record, {
					now,
					redact
				});
				if (options.filter && !options.filter(normalized)) {
					dropped += 1;
					return;
				}
				const line = `${serializeLogRecord(normalized, options.maxValueLength)}\n`;
				await options.write(line, normalized);
				written += 1;
			} catch {
				dropped += 1;
			}
		}
	};
}
/**
* 多路 logger：每个子 sink 独立过滤 / 吞错。
*
* 不设置 `level`，由子 sink 各自决定；这样 console 可以只收 `warn`，
* 文件 sink 同时收 `debug`。
*/
function createMultiLogger(loggers) {
	const sinks = [...loggers];
	return { log(record) {
		for (const sink of sinks) try {
			ignoreRejection$1(sink.log(record));
		} catch {}
	} };
}
/**
* 组合两个 telemetry sink：任一缺失时直接返回另一个，避免额外分配。
*
* 两个都失败也不会抛出，保持「观测失败不影响业务」。
*/
function combineTelemetry(primary, secondary) {
	if (!primary) return secondary;
	if (!secondary) return primary;
	return { async emit(event) {
		try {
			await primary.emit(event);
		} catch {}
		try {
			await secondary.emit(event);
		} catch {}
	} };
}
/**
* 把 logger 包装成 bridge。
*
* - `telemetry` 可直接与 `config.telemetry` 组合；
* - `lifecycle` 由门面在 `emitLifecycle` 中调用；
* - 过滤、吞错都在这里完成，logger 实现方不需要重复处理。
*/
function createLoggerBridge(logger) {
	if (!logger) return void 0;
	const minLevel = logger.level;
	const emit = (record) => {
		if (!isLogLevelEnabled(record.level, minLevel)) return;
		try {
			ignoreRejection$1(logger.log(record));
		} catch {}
	};
	return {
		telemetry: { emit(event) {
			emit(toLogRecord(event));
		} },
		event(event) {
			emit(toLogRecord(event));
		},
		lifecycle(event) {
			emit(toLogRecord(event));
		}
	};
}
/**
* 把 logger 接入插件管线；与 `config.logger` 共用同一套事件映射。
*
* 注意：同时配置 `config.logger` 与 `createLoggerPlugin()` 会重复输出，二选一。
*/
function createLoggerPlugin(logger, options = {}) {
	const bridge = createLoggerBridge(logger);
	return {
		name: options.name ?? "logger",
		apiVersion: 1,
		observe(event) {
			bridge?.event(event);
		}
	};
}
//#endregion
//#region src/utils/cookieInput.ts
/** 只保留微博相关域名的 Cookie，避免把浏览器里其它站点的 Cookie 发给微博。 */
const WEIBO_COOKIE_DOMAINS = [
	"weibo.com",
	"weibo.cn",
	"sina.com.cn"
];
const HTTP_ONLY_PREFIX = "#HttpOnly_";
/**
* 同步获取 Node `fs` 模块（不产生静态 `node:fs` import）。
*
* 浏览器 / 用户脚本 / 受限沙箱里 `process` 可能不存在或没有 `getBuiltinModule`，
* 此时返回 `undefined`，调用方退化为「只接受 header 串」。
*/
function getNodeFs() {
	const proc = globalThis.process;
	if (typeof proc?.getBuiltinModule !== "function") return void 0;
	try {
		return proc.getBuiltinModule("node:fs");
	} catch {
		return;
	}
}
function readCookieFile(fs, filePath) {
	try {
		if (!fs.existsSync(filePath)) return { status: "missing" };
		if (!fs.statSync(filePath).isFile()) return { status: "missing" };
		return {
			status: "ok",
			content: fs.readFileSync(filePath, "utf8")
		};
	} catch (error) {
		return {
			status: "error",
			error
		};
	}
}
/**
* 是否已经是 Cookie header 串（无需读文件）。
*
* 覆盖：`SUB=a; SUBP=b`、`Cookie: SUB=a`、单条 `SUB=a`。
* 通过限制 name 部分不含路径分隔符，避免把 `C:\\tmp\\cookies=1.txt` 当成 header。
*/
function isInlineHeader(value) {
	if (value.includes(";")) return true;
	if (/^Cookie:\s*/i.test(value)) return true;
	return /^[^=\s;/\\]+=/.test(value);
}
/**
* 是否像一个文件路径（不存在时给出明确错误，而不是当成 Cookie 原样发送）。
*/
function looksLikePath(value) {
	return /^[a-z]:[\\/]/i.test(value) || value.startsWith("/") || value.startsWith("\\") || value.startsWith("./") || value.startsWith("../") || value.startsWith("~") || /[\\/]/.test(value) || /\.(?:txt|cookies?|json|tsv)$/i.test(value);
}
function normalizeHeader(value) {
	return value.replace(/^Cookie:\s*/i, "").trim().replace(/;\s*$/, "");
}
/**
* 解析 Netscape Cookie 文件内容（7 列 TSV）。
*
* 规则：
* - `#HttpOnly_` 前缀是域名的修饰，不是注释；其余 `#` 开头行忽略
* - 每行至少 7 列：domain / includeSubdomains / path / secure / expires / name / value
* - `includeSubdomains` 必须是 TRUE/FALSE、`path` 必须以 `/` 开头，否则视为无效行
* - value 可能包含 `=`，因此按 `\t` 切分后把剩余列拼回 value
*/
function parseNetscapeCookies(content) {
	const cookies = [];
	for (const rawLine of content.split(/\r?\n/)) {
		let line = rawLine;
		if (line.startsWith(HTTP_ONLY_PREFIX)) line = line.slice(10);
		else if (line.startsWith("#")) continue;
		const fields = line.split("	");
		if (fields.length < 7) continue;
		const [domain, includeSubdomains, cookiePath, secure, expires, name, ...valueParts] = fields;
		if (!/^(?:true|false)$/i.test(includeSubdomains.trim())) continue;
		if (!cookiePath.trim().startsWith("/")) continue;
		if (!name.trim()) continue;
		cookies.push({
			domain: domain.trim(),
			includeSubdomains: includeSubdomains.trim().toLowerCase() === "true",
			path: cookiePath.trim(),
			secure: secure.trim().toLowerCase() === "true",
			expires: Number.parseInt(expires.trim(), 10) || 0,
			name: name.trim(),
			value: valueParts.join("	")
		});
	}
	return cookies;
}
/**
* 解析「内容本身就是 Cookie header 串」的文件。
*
* 支持 `Cookie:` 前缀、多行（每行一段 header）与 `#` 注释；无 `=` 的行会被忽略。
* 返回 `k=v; k2=v2`；没有有效条目时返回空串。
*/
function parseCookieHeaderContent(content) {
	const pairs = [];
	for (const rawLine of content.replace(/^\uFEFF/, "").split(/\r?\n/)) {
		const line = rawLine.trim().replace(/^Cookie:\s*/i, "").replace(/;\s*$/, "");
		if (!line || line.startsWith("#")) continue;
		if (!line.includes("=")) continue;
		pairs.push(line);
	}
	return pairs.join("; ");
}
function isWeiboDomain(domain) {
	const normalized = domain.toLowerCase().replace(/^\./, "");
	return WEIBO_COOKIE_DOMAINS.some((base) => normalized === base || normalized.endsWith(`.${base}`));
}
function isExpired(cookie, now) {
	return cookie.expires > 0 && cookie.expires * 1e3 < now;
}
function toCookieHeader(cookies) {
	const values = /* @__PURE__ */ new Map();
	for (const cookie of cookies) values.set(cookie.name, cookie.value);
	return [...values].map(([name, value]) => `${name}=${value}`).join("; ");
}
function parseCookieFileContent(content, sourcePath, now) {
	const netscapeCookies = parseNetscapeCookies(content);
	if (netscapeCookies.length > 0) {
		const weiboCookies = netscapeCookies.filter((cookie) => isWeiboDomain(cookie.domain));
		if (weiboCookies.length === 0) {
			const domains = [...new Set(netscapeCookies.map((cookie) => cookie.domain))].slice(0, 10);
			throw new InvalidConfigError(`Cookie file contains no cookies for weibo.com: ${sourcePath}${domains.length > 0 ? ` (domains: ${domains.join(", ")})` : ""}`, {
				field: "cookie",
				path: sourcePath,
				domains
			});
		}
		const activeCookies = weiboCookies.filter((cookie) => !isExpired(cookie, now));
		if (activeCookies.length === 0) throw new InvalidConfigError(`All weibo cookies in the file are expired: ${sourcePath}`, {
			field: "cookie",
			path: sourcePath
		});
		return toCookieHeader(activeCookies);
	}
	const header = parseCookieHeaderContent(content);
	if (!header) throw new InvalidConfigError(`Cookie file contains no valid cookie entries: ${sourcePath}`, {
		field: "cookie",
		path: sourcePath
	});
	return header;
}
/**
* 把 `cookie` 配置解析为可直接放进 `Cookie:` 请求头的字符串。
*
* - header 串 → 原样返回（仅去掉 `Cookie:` 前缀与结尾分号）
* - 文件路径 → 读取并按 Netscape / header 串两种格式解析，仅保留微博域名 Cookie
* - 浏览器等无 `node:fs` 的环境 → 原样返回（文件路径在浏览器不可用）
*
* @throws `InvalidConfigError`（`CONFIG_INVALID`）路径不存在 / 读取失败 / 文件中没有可用 Cookie
*/
function resolveCookieInput(value, options = {}) {
	const raw = value.trim();
	if (!raw) return raw;
	if (isInlineHeader(raw)) return normalizeHeader(raw);
	if (!looksLikePath(raw)) return raw;
	const fs = getNodeFs();
	if (!fs) return raw;
	const result = readCookieFile(fs, raw);
	if (result.status === "missing") throw new InvalidConfigError(`Cookie looks like a file path but the file does not exist: ${raw}`, {
		field: "cookie",
		path: raw
	});
	if (result.status === "error") throw new InvalidConfigError(`Could not read cookie file: ${raw}`, {
		field: "cookie",
		path: raw,
		cause: String(result.error)
	});
	return parseCookieFileContent(result.content, raw, options.now ?? Date.now());
}
//#endregion
//#region src/services/internal/AuthService.ts
/** 非加密指纹：只用于观测标识，不能反推出 Cookie。 */
function fingerprint(input) {
	let hash = 2166136261;
	for (let i = 0; i < input.length; i++) {
		hash ^= input.charCodeAt(i);
		hash = Math.imul(hash, 16777619);
	}
	return (hash >>> 0).toString(16).padStart(8, "0");
}
var AuthService = class {
	cookie;
	xsrfToken;
	constructor(config) {
		this.cookie = resolveCookieInput(config.cookie ?? "");
		this.xsrfToken = config.xsrfToken || this.extractXsrfToken(this.cookie);
	}
	extractXsrfToken(cookie) {
		const match = cookie.match(/XSRF-TOKEN=([^;]+)/);
		return match ? match[1] : "";
	}
	/** 非敏感凭证标识（telemetry / 错误 context；不含 Cookie 明文）。 */
	getCredentialId() {
		return `cookie-${fingerprint(this.cookie)}`;
	}
	getAuthHeaders() {
		const headers = { Cookie: this.cookie };
		if (this.xsrfToken) headers["X-XSRF-TOKEN"] = this.xsrfToken;
		return headers;
	}
	validate() {
		return !!this.cookie && this.cookie.includes("SUB=");
	}
};
//#endregion
//#region src/services/internal/GuestTokenService.ts
const MOBILE_USER_AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1";
const DESKTOP_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36";
const MOBILE_REFERER = "https://m.weibo.cn/";
const WEIBOCN_FROM = "WEIBOCN_FROM=1110003030";
const GEN_VISITOR_URL = "https://visitor.passport.weibo.cn/visitor/genvisitor";
const INCARNATE_URL = "https://visitor.passport.weibo.cn/visitor/visitor";
const DESKTOP_GEN_VISITOR_URL = "https://passport.weibo.com/visitor/genvisitor2";
/**
* 从 JSONP 响应体里提取 JSON 对象。
*
* 微博访客接口返回 `window.cb && cb({...})`；body 在限流/风控时可能没有 JSON。
*/
function parseJsonp(body) {
	const start = body.indexOf("{");
	const end = body.lastIndexOf("}");
	if (start < 0 || end < start) return void 0;
	try {
		return JSON.parse(body.slice(start, end + 1));
	} catch {
		return;
	}
}
/** 从 `Set-Cookie` 数组（或合并后的字符串）里读取指定 Cookie。 */
function readSetCookie(cookies, name) {
	const joined = cookies.filter(Boolean).join(";");
	if (!joined) return void 0;
	return joined.match(new RegExp(`(?:^|[;,]\\s*)${name}=([^;]+)`))?.[1]?.trim() || void 0;
}
function readJsonpData(body) {
	if (!body || typeof body !== "object" || Array.isArray(body)) return void 0;
	const data = body.data;
	return data && typeof data === "object" && !Array.isArray(data) ? data : void 0;
}
function readTid(body) {
	const tid = readJsonpData(body)?.tid;
	return typeof tid === "string" && tid !== "" ? tid : void 0;
}
function readSub(body, cookieName) {
	const value = readJsonpData(body)?.[cookieName];
	return typeof value === "string" && value !== "" ? value : void 0;
}
function buildGuestCookie(sub, subp) {
	return [
		`SUB=${sub}`,
		subp === void 0 ? void 0 : `SUBP=${subp}`,
		WEIBOCN_FROM
	].filter((part) => part !== void 0).join("; ");
}
function hasSub(cookie) {
	return /(?:^|;\s*)SUB=/i.test(cookie);
}
function defaultGuestFetch() {
	const fetchImpl = getGlobalFetch();
	if (!fetchImpl) throw new WeiboSessionExpiredError("Guest mode requires a runtime with global fetch; inject one via config.fetch.", {
		auth_mode: "guest",
		reason: "fetch_unavailable"
	});
	return fetchImpl;
}
function responseError(status, url, body) {
	return new WeiboSessionExpiredError(`Guest token request failed (HTTP ${status}).`, {
		auth_mode: "guest",
		reason: "guest_token_issue",
		status,
		url,
		body: body.slice(0, 200),
		hint: "访客 token 接口可能限流或不可用",
		next: "稍后重试，或通过 config.guest.token 复用外部已发放的访客 Cookie"
	});
}
/**
* 移动端访客 token 服务。
*
* 设计约束（见 `docs/planning/research-guest-mode-2026-10-20.md` §2）：
* - 只维护移动端 `genvisitor → incarnate` token；它同时覆盖 `weibo.com` 与 `m.weibo.cn`。
* - 实例级缓存 + single-flight：并发请求共享同一次发放。
* - 刷新失败保留旧 token，避免把原本可用的请求全部打挂。
* - 不写磁盘；telemetry 不记录 token 明文。
*/
var GuestTokenService = class {
	fetch;
	clock;
	issuer;
	presetToken;
	telemetry;
	token;
	tokenPromise;
	refreshPromise;
	constructor(deps = {}) {
		const presetToken = deps.presetToken?.trim() || void 0;
		if (presetToken !== void 0 && !hasSub(presetToken)) throw new InvalidConfigError("Guest token must contain a SUB cookie (e.g. \"SUB=...; SUBP=...\").", { field: "guest.token" });
		this.fetch = deps.fetch ?? defaultGuestFetch();
		this.clock = deps.clock ?? { now: () => Date.now() };
		this.issuer = deps.issuer ?? "mobile";
		this.presetToken = presetToken;
		this.telemetry = deps.telemetry;
		if (this.presetToken !== void 0) this.token = {
			cookie: this.presetToken,
			issuedAt: this.clock.now(),
			scope: "all",
			source: "preset"
		};
	}
	/** 返回缓存的 token；没有则触发放接口（single-flight）。 */
	async getToken() {
		if (this.token) return this.token;
		if (this.tokenPromise) return this.tokenPromise;
		this.tokenPromise = this.issueWithFallback(false).then((token) => {
			this.token = token;
			return token;
		}).finally(() => {
			this.tokenPromise = void 0;
		});
		return this.tokenPromise;
	}
	/**
	* 强制刷新 token。
	*
	* 并发调用共享同一个 Promise；刷新失败时保留旧 token 并返回 `false`。
	*/
	async refresh() {
		if (this.refreshPromise) return this.refreshPromise;
		const previous = this.token;
		this.refreshPromise = (async () => {
			try {
				this.token = await this.issueWithFallback(true);
				return true;
			} catch {
				this.token = previous;
				return false;
			}
		})().finally(() => {
			this.refreshPromise = void 0;
		});
		return this.refreshPromise;
	}
	/** 当前 token 状态（不含 token 明文）；未发放时返回 `undefined`。 */
	getStatus() {
		if (!this.token) return void 0;
		return {
			issuedAt: this.token.issuedAt,
			scope: this.token.scope,
			source: this.token.source
		};
	}
	async issueWithFallback(refreshed) {
		const startAt = this.clock.now();
		try {
			let token;
			if (this.issuer === "mobile") token = await this.issueMobile();
			else if (this.issuer === "desktop") token = await this.issueDesktop();
			else try {
				token = await this.issueMobile();
			} catch (mobileError) {
				try {
					token = await this.issueDesktop();
				} catch {
					throw mobileError;
				}
			}
			this.emit({
				event_name: "guest_token_issue",
				timestamp: this.clock.now(),
				trace_id: this.traceId(),
				source: token.source,
				scope: token.scope,
				duration_ms: this.clock.now() - startAt,
				refreshed
			});
			return token;
		} catch (error) {
			this.emit({
				event_name: "guest_token_error",
				timestamp: this.clock.now(),
				trace_id: this.traceId(),
				issuer: this.issuer,
				duration_ms: this.clock.now() - startAt,
				refreshed,
				error_name: error instanceof Error ? error.name : typeof error,
				error_message: error instanceof Error ? error.message : String(error),
				...error instanceof RateLimitError ? { status: error.context?.status } : {}
			});
			throw error;
		}
	}
	async issueMobile() {
		const gen = await this.fetch(GEN_VISITOR_URL, {
			method: "POST",
			headers: {
				"content-type": "application/x-www-form-urlencoded",
				"user-agent": MOBILE_USER_AGENT,
				"referer": MOBILE_REFERER
			},
			body: "cb=gen_callback&fp=%7B%22os%22%3A%221%22%7D"
		});
		const genBodyText = await gen.text();
		this.assertResponse(gen.status, GEN_VISITOR_URL, genBodyText);
		const tid = readTid(parseJsonp(genBodyText));
		if (!tid) throw new WeiboSessionExpiredError("Guest token issuance failed: no tid returned.", {
			auth_mode: "guest",
			reason: "guest_token_issue",
			step: "genvisitor",
			body: genBodyText.slice(0, 200)
		});
		const incarnateUrl = `${INCARNATE_URL}?a=incarnate&t=${encodeURIComponent(tid)}&w=2&c=095&gc=&cb=cross_domain&from=sinawap&_rand=${Math.random()}`;
		const inc = await this.fetch(incarnateUrl, { headers: {
			"user-agent": MOBILE_USER_AGENT,
			"referer": MOBILE_REFERER
		} });
		const incBodyText = await inc.text();
		this.assertResponse(inc.status, INCARNATE_URL, incBodyText);
		const incBody = parseJsonp(incBodyText);
		const setCookies = inc.headers.getSetCookie?.() ?? [inc.headers.get("set-cookie") ?? ""];
		const sub = readSetCookie(setCookies, "SUB") ?? readSub(incBody, "sub");
		const subp = readSetCookie(setCookies, "SUBP") ?? readSub(incBody, "subp");
		if (!sub) throw new WeiboSessionExpiredError("Guest token issuance failed: no SUB cookie returned.", {
			auth_mode: "guest",
			reason: "guest_token_issue",
			step: "incarnate",
			body: incBodyText.slice(0, 200)
		});
		return {
			cookie: buildGuestCookie(sub, subp),
			issuedAt: this.clock.now(),
			scope: "all",
			source: "mobile"
		};
	}
	async issueDesktop() {
		const response = await this.fetch(DESKTOP_GEN_VISITOR_URL, {
			method: "POST",
			headers: {
				"content-type": "multipart/form-data",
				"user-agent": DESKTOP_USER_AGENT,
				"referer": "https://weibo.com/",
				"origin": "https://weibo.com"
			},
			body: "cb=visitor_gray_callback"
		});
		const text = await response.text();
		this.assertResponse(response.status, DESKTOP_GEN_VISITOR_URL, text);
		const body = parseJsonp(text);
		const setCookies = response.headers.getSetCookie?.() ?? [response.headers.get("set-cookie") ?? ""];
		const sub = readSetCookie(setCookies, "SUB") ?? readSub(body, "sub");
		const subp = readSetCookie(setCookies, "SUBP") ?? readSub(body, "subp");
		if (!sub) throw new WeiboSessionExpiredError("Guest token issuance failed: no SUB cookie returned.", {
			auth_mode: "guest",
			reason: "guest_token_issue",
			step: "genvisitor2",
			body: text.slice(0, 200)
		});
		return {
			cookie: buildGuestCookie(sub, subp),
			issuedAt: this.clock.now(),
			scope: "pc",
			source: "desktop"
		};
	}
	assertResponse(status, url, body) {
		if (status === 432 || status === 429) throw new RateLimitError(`Guest token endpoint rate limited (HTTP ${status}).`, {
			status,
			url,
			body: body.slice(0, 200)
		});
		if (status < 200 || status >= 300) throw responseError(status, url, body);
	}
	emit(event) {
		if (!this.telemetry) return;
		try {
			Promise.resolve(this.telemetry.emit(event)).catch(() => {});
		} catch {}
	}
	traceId() {
		return `guest-${this.clock.now()}-${Math.random().toString(36).slice(2, 8)}`;
	}
};
//#endregion
//#region src/services/internal/CredentialResolver.ts
/**
* 解析有效鉴权模式（不发起网络请求）。
*
* `auto` 只根据构造时是否提供 Cookie 决定，**不包含**「Cookie 失败后降级 guest」。
*
* @throws `InvalidConfigError`（`CONFIG_INVALID`）`auth: 'cookie'` 但没有 Cookie
*/
function resolveAuthMode(config) {
	if (config.auth === "guest") return "guest";
	const hasCookie = typeof config.cookie === "string" && config.cookie.trim() !== "";
	if (config.auth === "cookie") {
		if (!hasCookie) throw new InvalidConfigError("auth: \"cookie\" requires a non-empty cookie. Provide config.cookie or use auth: \"guest\".", {
			field: "cookie",
			auth: "cookie"
		});
		return "cookie";
	}
	return hasCookie ? "cookie" : "guest";
}
var CookieCredential = class {
	authService;
	mode = "cookie";
	id;
	constructor(authService) {
		this.authService = authService;
		this.id = authService.getCredentialId();
	}
	async getHeaders() {
		return this.authService.getAuthHeaders();
	}
};
var GuestCredential = class {
	tokens;
	mode = "guest";
	id = "guest-primary";
	constructor(tokens) {
		this.tokens = tokens;
	}
	async getHeaders() {
		return { Cookie: (await this.tokens.getToken()).cookie };
	}
	async refresh() {
		return this.tokens.refresh();
	}
};
const NONE_CREDENTIAL = {
	id: "none",
	mode: "none",
	getHeaders: async () => ({})
};
/** 默认解析器：所有非 `none` 端点使用同一份主凭证。 */
var SingleCredentialResolver = class {
	credential;
	constructor(credential) {
		this.credential = credential;
	}
	resolve(context) {
		return context.auth === "none" ? NONE_CREDENTIAL : this.credential;
	}
};
/**
* 创建鉴权运行时。
*
* - Cookie 模式：包装 `AuthService`，行为与旧版一致。
* - Guest 模式：实例级 `GuestTokenService`，同一 SDK 内所有请求共享缓存与 single-flight。
*/
function createAuthContext(config, deps = {}) {
	const mode = resolveAuthMode(config);
	if (mode === "cookie") {
		const resolver = new SingleCredentialResolver(new CookieCredential(new AuthService(config)));
		return {
			mode,
			resolver,
			getCredential: (auth, context) => resolver.resolve({
				endpoint: context?.endpoint ?? "",
				attempt: context?.attempt ?? 1,
				traceId: context?.traceId ?? "",
				auth
			})
		};
	}
	const guestTokens = new GuestTokenService({
		issuer: config.guest?.issuer,
		presetToken: config.guest?.token,
		fetch: config.fetch,
		telemetry: deps.telemetry ?? config.telemetry
	});
	const resolver = new SingleCredentialResolver(new GuestCredential(guestTokens));
	return {
		mode,
		guestTokens,
		resolver,
		getCredential: (auth, context) => resolver.resolve({
			endpoint: context?.endpoint ?? "",
			attempt: context?.attempt ?? 1,
			traceId: context?.traceId ?? "",
			auth
		})
	};
}
/** 判断 telemetry / 错误上下文里的字符串是否为合法失败原因。 */
function isAuthFailureReason(value) {
	return value === "redirect_to_login" || value === "visitor_entry" || value === "ok_minus_100" || value === "forbidden" || value === "empty_object" || value === "html";
}
/** 把鉴权状态扁平化成 telemetry 字段。 */
function authTelemetryFields(mode, guestRefreshCount, credentialId) {
	return {
		auth_mode: mode,
		...guestRefreshCount === void 0 ? {} : { guest_refresh_count: guestRefreshCount },
		...credentialId === void 0 ? {} : { credential_id: credentialId }
	};
}
//#endregion
//#region src/services/internal/plugins/pipeline.ts
const ENFORCE_RANK = {
	pre: 0,
	normal: 1,
	post: 2
};
function noop() {}
function ignoreRejection(result) {
	if (result && typeof result.then === "function") result.catch(noop);
}
function assertPlugin(plugin, index) {
	if (!plugin || typeof plugin !== "object") throw new InvalidConfigError(`plugins[${index}] must be an object.`, {
		field: "plugins",
		index
	});
	if (typeof plugin.name !== "string" || plugin.name.trim() === "") throw new InvalidConfigError(`plugins[${index}] must have a non-empty name.`, {
		field: "plugins",
		index
	});
	if (plugin.apiVersion !== 1) throw new InvalidConfigError(`Plugin "${plugin.name}" has unsupported apiVersion ${String(plugin.apiVersion)}; expected 1.`, {
		field: "plugins",
		plugin: plugin.name,
		apiVersion: plugin.apiVersion
	});
}
function sortPlugins(plugins) {
	return [...plugins].sort((a, b) => {
		return ENFORCE_RANK[a.enforce ?? "normal"] - ENFORCE_RANK[b.enforce ?? "normal"];
	});
}
function validatePlugins(plugins) {
	const names = /* @__PURE__ */ new Set();
	plugins.forEach((plugin, index) => {
		assertPlugin(plugin, index);
		if (names.has(plugin.name)) throw new InvalidConfigError(`Duplicate plugin name: "${plugin.name}".`, {
			field: "plugins",
			plugin: plugin.name
		});
		names.add(plugin.name);
	});
	return sortPlugins(plugins);
}
const EMPTY_PIPELINE = {
	plugins: [],
	hasHooks: false,
	wrapTransport: (base) => base,
	async beforeRequest() {},
	async afterResponse() {},
	async beforeRetry(context) {
		return {
			retry: true,
			delayMs: context.delayMs
		};
	},
	async onError(context) {
		return context.error;
	},
	observe() {}
};
/**
* 编译插件管线。
*
* 空数组 / `undefined` 直接返回共享的 identity 管线，避免热路径额外分配。
*
* @throws `InvalidConfigError`（`CONFIG_INVALID`）重名、缺少 name 或 `apiVersion !== 1`
*/
function createPluginPipeline(plugins) {
	if (!plugins || plugins.length === 0) return EMPTY_PIPELINE;
	const ordered = validatePlugins(plugins);
	const beforeRequestHooks = ordered.map((plugin) => plugin.hooks?.beforeRequest).filter((hook) => hook !== void 0);
	const afterResponseHooks = ordered.map((plugin) => plugin.hooks?.afterResponse).filter((hook) => hook !== void 0);
	const beforeRetryHooks = ordered.map((plugin) => plugin.hooks?.beforeRetry).filter((hook) => hook !== void 0);
	const onErrorHooks = ordered.map((plugin) => plugin.hooks?.onError).filter((hook) => hook !== void 0);
	const transportMiddlewares = ordered.map((plugin) => plugin.transport).filter((middleware) => middleware !== void 0);
	const observers = ordered.map((plugin) => plugin.observe).filter((observer) => observer !== void 0);
	return {
		plugins: ordered,
		hasHooks: beforeRequestHooks.length > 0 || afterResponseHooks.length > 0 || beforeRetryHooks.length > 0 || onErrorHooks.length > 0 || transportMiddlewares.length > 0,
		wrapTransport(base) {
			if (transportMiddlewares.length === 0) return base;
			return transportMiddlewares.reduceRight((next, middleware) => middleware(next), base);
		},
		async beforeRequest(context) {
			for (const hook of beforeRequestHooks) await hook(context);
		},
		async afterResponse(context) {
			for (const hook of afterResponseHooks) await hook(context);
		},
		async beforeRetry(context) {
			let retry = true;
			let delayMs = context.delayMs;
			for (const hook of beforeRetryHooks) {
				const result = await hook({
					...context,
					retry,
					delayMs
				});
				if (!result || typeof result !== "object") continue;
				if (result.retry !== void 0) retry = result.retry;
				if (typeof result.delayMs === "number" && Number.isFinite(result.delayMs)) delayMs = Math.max(0, result.delayMs);
			}
			return {
				retry,
				delayMs
			};
		},
		async onError(context) {
			let error = context.error;
			for (const hook of onErrorHooks) {
				const result = await hook({
					...context,
					error
				});
				if (result instanceof Error) error = result;
			}
			return error;
		},
		observe(event) {
			for (const observer of observers) try {
				ignoreRejection(observer(event));
			} catch {}
		}
	};
}
//#endregion
//#region src/services/internal/RateLimitService.ts
const defaultClock = {
	now: () => Date.now(),
	sleep: (ms) => new Promise((resolve) => setTimeout(resolve, ms))
};
let rateLimitTraceSeq = 0;
function createRateLimitTraceId(now) {
	rateLimitTraceSeq += 1;
	return `${now}-rl-${rateLimitTraceSeq}`;
}
var RateLimitService = class {
	maxTokens;
	refillRate;
	clock;
	telemetry;
	tokens;
	lastRefill;
	/** 全局暂停截止时间（毫秒时间戳）；0 表示未暂停 */
	pausedUntil = 0;
	constructor(maxTokens = 10, refillRate = 1e3, clock = defaultClock, telemetry) {
		this.maxTokens = maxTokens;
		this.refillRate = refillRate;
		this.clock = clock;
		this.telemetry = telemetry;
		if (!Number.isInteger(maxTokens) || maxTokens < 1) throw new InvalidConfigError("Rate limit burst must be an integer >= 1.", {
			field: "burst",
			value: maxTokens
		});
		if (typeof refillRate !== "number" || !Number.isFinite(refillRate) || refillRate < 0) throw new InvalidConfigError("Rate limit delay must be a finite number >= 0 (0 = unlimited).", {
			field: "delay",
			value: refillRate
		});
		this.tokens = maxTokens;
		this.lastRefill = this.clock.now();
	}
	/**
	* 全局暂停取令牌（P1 可靠性：432 风控后避免并发请求同时撞墙）。
	*
	* 多次暂停取「最晚截止时间」（只延长、不缩短），`ms <= 0` / 非有限值忽略。
	* 已经开始的 `acquire()` 会在下一次循环检查到暂停并等待。
	*/
	pause(ms, _meta) {
		if (typeof ms !== "number" || !Number.isFinite(ms) || ms <= 0) return;
		const until = this.clock.now() + ms;
		this.pausedUntil = Math.max(this.pausedUntil, until);
	}
	/** 距离暂停结束的毫秒数（未暂停返回 0）。 */
	getPausedRemainingMs() {
		const remaining = this.pausedUntil - this.clock.now();
		return remaining > 0 ? remaining : 0;
	}
	/** 当前是否处于全局暂停中。 */
	isPaused() {
		return this.getPausedRemainingMs() > 0;
	}
	/**
	* 获取令牌，如果没有令牌则等待
	*/
	async acquire(meta) {
		while (true) {
			this.refill();
			const pausedFor = this.pausedUntil - this.clock.now();
			if (pausedFor > 0) {
				await this.emitWait(meta, pausedFor, "rate_limited");
				await this.clock.sleep(pausedFor);
				continue;
			}
			if (this.pausedUntil !== 0) this.pausedUntil = 0;
			if (this.tokens >= 1) {
				this.tokens -= 1;
				return;
			}
			await this.emitWait(meta, this.refillRate, "token_refill");
			await this.clock.sleep(this.refillRate);
		}
	}
	async emitWait(meta, waitMs, reason) {
		const now = this.clock.now();
		const traceId = meta?.trace_id ?? createRateLimitTraceId(now);
		try {
			await this.telemetry?.emit({
				event_name: "rate_limit_wait",
				timestamp: now,
				trace_id: traceId,
				wait_ms: waitMs,
				refill_rate_ms: this.refillRate,
				max_tokens: this.maxTokens,
				tokens: this.tokens,
				reason
			});
		} catch {}
	}
	refill() {
		const now = this.clock.now();
		if (this.refillRate === 0) {
			this.tokens = this.maxTokens;
			this.lastRefill = now;
			return;
		}
		const elapsed = now - this.lastRefill;
		const newTokens = Math.floor(elapsed / this.refillRate);
		if (newTokens > 0) {
			this.tokens = Math.min(this.maxTokens, this.tokens + newTokens);
			this.lastRefill = now;
		}
	}
};
//#endregion
//#region src/services/archive/checkpoint.ts
/**
* 归档阶段的规范顺序。
*
* 具体启用哪些阶段由选项决定；checkpoint 停在未启用阶段时自动跳到下一个启用阶段。
*/
const CANONICAL_PHASES = [
	"timeline",
	"likes",
	"comments",
	"favorites",
	"images",
	"videos",
	"done"
];
/** 从上游 checkpoint 恢复运行状态（只复制已知字段，旧字段不回流）。 */
function createRunState(input) {
	const state = {
		phase: input?.phase ?? "timeline",
		page: input?.page,
		lastTimelineMblogId: input?.lastTimelineMblogId,
		favoritesPage: input?.favoritesPage,
		likesPage: input?.likesPage,
		imagesCursor: input?.imagesCursor,
		videosCursor: input?.videosCursor,
		commentHistoryCursor: input?.commentHistoryCursor,
		sliceEnd: input?.sliceEnd,
		slicePage: input?.slicePage,
		sliceWindow: input?.sliceWindow,
		incrementalReached: false
	};
	if (input?.visitedMblogIds !== void 0 && state.phase === "timeline" && state.page !== void 0) state.page = Math.max(1, state.page - 1);
	return state;
}
/** 本次运行启用的阶段（固定顺序）。 */
function resolveEnabledPhases(options) {
	return [
		"timeline",
		...options.includeLikes ? ["likes"] : [],
		...options.includeCommentHistory ? ["comments"] : [],
		...options.includeFavorites ? ["favorites"] : [],
		...options.includeImages ? ["images"] : [],
		...options.includeVideos ? ["videos"] : [],
		"done"
	];
}
/** 构造初始 checkpoint（与运行状态同形，但只携带当前阶段的游标）。 */
function createCheckpoint(uid, state) {
	const cp = {
		uid,
		phase: state.phase,
		page: state.page,
		lastTimelineMblogId: state.lastTimelineMblogId,
		favoritesPage: state.favoritesPage
	};
	if (state.phase === "likes" && state.likesPage !== void 0) cp.likesPage = state.likesPage;
	if (state.phase === "images" && state.imagesCursor !== void 0) cp.imagesCursor = state.imagesCursor;
	if (state.phase === "videos" && state.videosCursor !== void 0) cp.videosCursor = state.videosCursor;
	if (state.phase === "comments" && state.commentHistoryCursor !== void 0) cp.commentHistoryCursor = state.commentHistoryCursor;
	if (state.sliceEnd !== void 0) cp.sliceEnd = state.sliceEnd;
	if (state.slicePage !== void 0) cp.slicePage = state.slicePage;
	if (state.sliceWindow !== void 0) cp.sliceWindow = state.sliceWindow;
	return cp;
}
/**
* 把 checkpoint 收敛到当前阶段（清掉其它阶段的游标，保持恒定大小）。
*
* 会回写 `state` 里该阶段的默认值（likes / favorites 页从 1 开始）。
*/
function applyPhaseCheckpoint(cp, state) {
	cp.phase = state.phase;
	if (state.phase !== "timeline") {
		cp.page = void 0;
		cp.lastTimelineMblogId = void 0;
		delete cp.sliceEnd;
		delete cp.slicePage;
		delete cp.sliceWindow;
	} else {
		cp.page = state.page;
		cp.lastTimelineMblogId = state.lastTimelineMblogId;
	}
	cp.favoritesPage = void 0;
	delete cp.likesPage;
	delete cp.commentHistoryCursor;
	delete cp.imagesCursor;
	delete cp.videosCursor;
	if (state.phase === "likes") {
		cp.likesPage = state.likesPage ?? 1;
		state.likesPage = cp.likesPage;
	}
	if (state.phase === "comments" && state.commentHistoryCursor !== void 0) cp.commentHistoryCursor = state.commentHistoryCursor;
	if (state.phase === "favorites") {
		cp.favoritesPage = state.favoritesPage ?? 1;
		state.favoritesPage = cp.favoritesPage;
	}
	if (state.phase === "images" && state.imagesCursor !== void 0) cp.imagesCursor = state.imagesCursor;
	if (state.phase === "videos" && state.videosCursor !== void 0) cp.videosCursor = state.videosCursor;
}
/** 推进到下一个启用阶段（原地修改 `state.phase`）。 */
function advancePhase(state, enabledPhases) {
	const currentIndex = CANONICAL_PHASES.indexOf(state.phase);
	state.phase = (currentIndex >= 0 ? CANONICAL_PHASES.slice(currentIndex + 1) : CANONICAL_PHASES).find((candidate) => enabledPhases.includes(candidate)) ?? "done";
}
/** checkpoint 停在未启用阶段时（例如上次启用了 likes、本次关闭）跳到下一个启用阶段。 */
function reconcileInitialPhase(state, enabledPhases) {
	if (state.phase === "done" || enabledPhases.includes(state.phase)) return;
	const currentIndex = CANONICAL_PHASES.indexOf(state.phase);
	state.phase = CANONICAL_PHASES.slice(currentIndex + 1).find((candidate) => enabledPhases.includes(candidate)) ?? "done";
}
//#endregion
//#region src/models/data/TweetAttachments.ts
/**
* 微博附件归一化（纯函数）。
*
* 同一对象在 PC 与 m 站的位置不同：
* - PC：`page_info`（article / hudongvote / live）；
* - m 站：`url_objects[].object.object`；
* - 抽奖：`url_struct[]` 的链接卡。
*
* 本模块只读 raw、不发请求；`pageInfo` / `linkCards` 仍由 `Tweet.ts` 保留。
*/
function isRecord$9(value) {
	return value !== null && typeof value === "object" && !Array.isArray(value);
}
function asString(value) {
	if (typeof value === "string") return value.trim() === "" ? void 0 : value;
	if (typeof value === "number" && Number.isFinite(value)) return String(value);
}
function asNumber(value) {
	if (value === "" || value === null || value === void 0) return void 0;
	const num = typeof value === "number" ? value : Number(value);
	return Number.isFinite(num) ? num : void 0;
}
function asBool01(value) {
	const num = asNumber(value);
	return num === void 0 ? void 0 : num === 1;
}
function stripObjectPrefix(id) {
	return id?.replace(/^1022:/, "") ?? "";
}
/** 上游图片字段可能是字符串，也可能是 `{ url, width, height }`（m 站 `page_pic`）。 */
function picUrl(value) {
	return (typeof value === "string" ? asString(value) : isRecord$9(value) ? asString(value.url) : void 0)?.replace(/^http:\/\//i, "https://");
}
function queryParam(url, key) {
	if (!url) return void 0;
	try {
		return new URL(url).searchParams.get(key) ?? void 0;
	} catch {
		return;
	}
}
function parseJson(value) {
	if (!value) return void 0;
	try {
		return JSON.parse(value);
	} catch {
		return;
	}
}
/**
* 统一的 `page_info` 语义类型。
*
* PC：`object_type` 是 `"video"` / `"article"` / `"live"` / `"hudongvote"`；
* m：`object_type` 可能是数字 `11`，语义在 `type: "video"` / `"live"`。
*/
function pageObjectType(page) {
	const raw = page.object_type;
	if (typeof raw === "string" && raw !== "") return raw;
	return asString(page.type) ?? asString(raw) ?? "";
}
/** 把 `2026-10-22 10:03:10`（+0800）解析为 unix 秒；失败返回 undefined。 */
function parseCnDate(value) {
	if (!value) return void 0;
	const ms = Date.parse(`${value.replace(" ", "T")}+08:00`);
	return Number.isFinite(ms) ? Math.floor(ms / 1e3) : void 0;
}
function dedupeAttachments(items) {
	const seen = /* @__PURE__ */ new Set();
	return items.filter((item) => {
		const key = `${item.kind}:${item.id}`;
		if (seen.has(key)) return false;
		seen.add(key);
		return true;
	});
}
/**
* 从任意微博 raw 中提取结构化附件。
*
* 未知 `object_type` 会被忽略；返回空数组表示没有识别到附件。
*/
function extractAttachments(raw) {
	const record = isRecord$9(raw) ? raw : void 0;
	if (!record) return [];
	const out = [];
	const page = isRecord$9(record.page_info) ? record.page_info : void 0;
	if (page) out.push(...fromPageInfo(page, asBool01(record.is_paid)));
	if (Array.isArray(record.url_objects)) for (const item of record.url_objects) out.push(...fromUrlObject(item));
	if (Array.isArray(record.url_struct)) for (const item of record.url_struct) {
		const lottery = fromUrlStructLottery(item);
		if (lottery) out.push(lottery);
	}
	return dedupeAttachments(out);
}
function fromPageInfo(page, isPaid) {
	switch (pageObjectType(page)) {
		case "article": {
			const article = normalizeArticleFromPage(page, isPaid);
			return article ? [article] : [];
		}
		case "hudongvote": {
			const vote = normalizeVoteFromPage(page);
			return vote ? [vote] : [];
		}
		case "live": {
			const live = normalizeLiveFromPage(page);
			return live ? [live] : [];
		}
		default: return [];
	}
}
function fromUrlObject(item) {
	const outer = isRecord$9(item) ? item : void 0;
	const wrapper = outer && isRecord$9(outer.object) ? outer.object : void 0;
	const obj = wrapper && isRecord$9(wrapper.object) ? wrapper.object : void 0;
	if (!obj) return [];
	switch (asString(obj.object_type)) {
		case "article": {
			const article = normalizeArticleFromObject(obj);
			return article ? [article] : [];
		}
		case "hudongvote": {
			const vote = normalizeVoteFromObject(obj, outer);
			return vote ? [vote] : [];
		}
		case "live": {
			const live = normalizeLiveFromObject(obj);
			return live ? [live] : [];
		}
		default: return [];
	}
}
function normalizeArticleFromPage(page, isPaid) {
	const pageId = asString(page.page_id);
	const id = stripObjectPrefix(asString(page.object_id)) || pageId;
	if (!id) return void 0;
	const webUrl = queryParam(asString(page.page_url), "url") ?? `https://weibo.com/ttarticle/p/show?id=${encodeURIComponent(pageId ?? id)}`;
	const transition = Array.isArray(page.transition_pics) ? page.transition_pics : [];
	const firstTransition = isRecord$9(transition[0]) ? isRecord$9(transition[0].pic_big) ? transition[0].pic_big : void 0 : void 0;
	const user = isRecord$9(page.user) ? page.user : void 0;
	return {
		kind: "article",
		id,
		objectType: "article",
		source: "page_info",
		title: asString(page.content1) ?? asString(page.page_title) ?? "",
		summary: asString(page.page_desc) || asString(page.content2),
		author: asString(page.content3) ?? asString(user?.screen_name),
		coverUrl: picUrl(page.page_pic) ?? picUrl(firstTransition),
		url: webUrl,
		isPaid
	};
}
function normalizeArticleFromObject(obj) {
	const id = stripObjectPrefix(asString(obj.id));
	if (!id) return void 0;
	const author = isRecord$9(obj.author) ? obj.author : void 0;
	return {
		kind: "article",
		id,
		objectType: "article",
		source: "url_objects",
		title: asString(obj.display_name) ?? "",
		summary: asString(obj.article_summary) ?? asString(obj.summary),
		author: asString(author?.display_name),
		coverUrl: picUrl(obj.image),
		url: asString(obj.url) ?? asString(obj.target_url) ?? `https://weibo.com/ttarticle/p/show?id=${encodeURIComponent(id)}`,
		isPaid: obj.ispay === true ? true : void 0
	};
}
function normalizeVoteFromPage(page) {
	const cardInfo = isRecord$9(page.card_info) ? page.card_info : void 0;
	const vote = cardInfo && isRecord$9(cardInfo.vote_object) ? cardInfo.vote_object : void 0;
	return vote ? buildVote(vote, void 0, page, "page_info") : void 0;
}
function normalizeVoteFromObject(obj, dynamicHolder) {
	const vote = isRecord$9(obj.vote_object) ? obj.vote_object : void 0;
	return vote ? buildVote(vote, asString(dynamicHolder?.vote_dynamic), obj, "url_objects") : void 0;
}
function buildVote(vote, dynamicRaw, sourceRecord, source) {
	const parsedDynamic = parseJson(dynamicRaw);
	const dynamic = isRecord$9(parsedDynamic) ? parsedDynamic : void 0;
	const id = stripObjectPrefix(asString(vote.object_id) ?? asString(dynamic?.object_id) ?? asString(sourceRecord.page_id) ?? asString(vote.id));
	if (!id) return void 0;
	const dynamicById = /* @__PURE__ */ new Map();
	if (dynamic && Array.isArray(dynamic.vote_list)) for (const item of dynamic.vote_list) {
		if (!isRecord$9(item)) continue;
		const optionId = asString(item.id);
		if (optionId) dynamicById.set(optionId, item);
	}
	const options = [];
	if (Array.isArray(vote.vote_list)) for (const item of vote.vote_list) {
		if (!isRecord$9(item)) continue;
		const optionId = asString(item.id);
		if (!optionId) continue;
		const current = dynamicById.get(optionId);
		options.push({
			id: optionId,
			text: asString(item.content) ?? "",
			votes: asNumber(current?.part_num) ?? asNumber(item.part_num),
			ratio: asNumber(current?.part_ratio) ?? asNumber(item.part_ratio),
			selected: asBool01(current?.selected ?? item.selected),
			imageUrl: picUrl(item.pic)
		});
	}
	return {
		kind: "vote",
		id,
		objectType: "hudongvote",
		source,
		title: asString(vote.content) ?? "",
		url: asString(vote.target_url) ?? asString(sourceRecord.page_url) ?? asString(sourceRecord.url) ?? "",
		coverUrl: picUrl(sourceRecord.page_pic),
		multiSelect: asBool01(vote.is_multi_select) ?? false,
		minChoices: asNumber(vote.minimum),
		maxChoices: asNumber(vote.maximum),
		expiresAt: asNumber(vote.expire_date),
		totalVotes: asNumber(dynamic?.part_info) ?? asNumber(vote.part_info),
		state: asNumber(vote.state),
		options
	};
}
function normalizeLiveFromPage(page) {
	const media = isRecord$9(page.media_info) ? page.media_info : void 0;
	const liveId = asString(media?.live_id) ?? stripObjectPrefix(asString(page.object_id));
	if (!liveId) return void 0;
	const subscribe = media && isRecord$9(media.subscribe) ? media.subscribe : void 0;
	return {
		kind: "live",
		id: stripObjectPrefix(liveId),
		objectType: "live",
		source: "page_info",
		title: asString(page.page_title) ?? asString(page.content1) ?? "",
		url: `https://weibo.com/l/wblive/p/show/${liveId}`,
		coverUrl: picUrl(page.page_pic) ?? picUrl(subscribe?.cover),
		liveId,
		status: asNumber(media?.real_status) ?? asNumber(page.status),
		startedAt: asNumber(media?.live_start_time),
		viewerCount: asNumber(media?.real_chatroom_users),
		replayCount: asNumber(media?.live_replay_counts),
		streamUrl: asString(media?.live_ld) ?? asString(media?.stream_url),
		replayUrl: asString(media?.replay_ld) ?? asString(media?.replay_hd),
		watchLimit: asNumber(page.watch_limit) ?? asNumber(media?.watch_limit)
	};
}
function normalizeLiveFromObject(obj) {
	const liveId = asString(obj.id);
	if (!liveId) return void 0;
	const urls = isRecord$9(obj.urls) ? obj.urls : void 0;
	const stream = isRecord$9(obj.stream) ? obj.stream : void 0;
	const author = isRecord$9(obj.author) ? obj.author : void 0;
	return {
		kind: "live",
		id: stripObjectPrefix(liveId),
		objectType: "live",
		source: "url_objects",
		title: asString(obj.display_name) ?? "",
		url: asString(obj.url) ?? `https://weibo.com/l/wblive/p/show/${liveId}`,
		coverUrl: picUrl(obj.image),
		liveId,
		status: asNumber(obj.real_status) ?? asNumber(obj.status),
		startedAt: parseCnDate(asString(obj.stime)),
		durationSeconds: asNumber(obj.duration),
		streamUrl: asString(urls?.live_ld) ?? asString(urls?.live_hd) ?? asString(stream?.url),
		replayUrl: asString(urls?.replay_ld) ?? asString(urls?.replay_hd),
		watchLimit: asNumber(obj.watch_limit),
		authorName: asString(author?.display_name)
	};
}
function fromUrlStructLottery(item) {
	if (!isRecord$9(item)) return void 0;
	const url = asString(item.h5_target_url) ?? asString(item.long_url) ?? asString(item.ori_url);
	if (!url || !/^https?:\/\/lottery\.media\.weibo\.com\//i.test(url)) return void 0;
	const mid = queryParam(url, "mid") ?? "";
	const id = asString(item.page_id) ?? mid;
	if (!id) return void 0;
	return {
		kind: "lottery",
		id,
		objectType: "lottery",
		source: "url_struct",
		title: asString(item.url_title) ?? "抽奖详情",
		url,
		mid,
		detailUrl: url
	};
}
//#endregion
//#region src/models/data/Tweet.ts
/**
* E2 契约卫生：把 `unknown` 收窄为 `RawTweet` 的运行时 guard。
*
* 判定标准：非空非数组对象且 `mblogid` 为 string（与 `MyMBlogItemSchema` 必填字段一致）。
* schema 校验层已保证该字段存在；此 guard 供 `filterTweets` 等处做类型诚实收窄与纵深防御。
*/
function isRawTweet(value) {
	if (value === null || typeof value !== "object" || Array.isArray(value)) return false;
	return typeof value.mblogid === "string";
}
function isRecord$8(value) {
	return !!value && typeof value === "object";
}
/** 微博/评论共用的简版用户归一化。 */
function normalizeUser(raw) {
	const user = isRecord$8(raw) ? raw : {};
	return {
		id: String(user.idstr || user.id || ""),
		name: String(user.screen_name || ""),
		avatar: String(user.avatar_hd || user.avatar_large || user.profile_image_url || ""),
		verified: !!user.verified,
		verifiedType: getNumber(user.verified_type) ?? 0
	};
}
/**
* 把任意 raw 用户对象归一化为简版 `TweetUser`。
*
* 供点赞者 / 点赞通知等「只有用户片段」的场景复用；微博与评论内部仍走私有 `normalizeUser`。
*/
function normalizeTweetUser(raw) {
	return normalizeUser(raw);
}
function getNumber(value) {
	const num = typeof value === "number" ? value : Number(value);
	return Number.isFinite(num) ? num : void 0;
}
/** 取第一个非空字符串（`number` 转字符串）；空串 / 非法值返回 undefined。 */
function getString$1(value) {
	if (typeof value === "string") return value.trim().length > 0 ? value : void 0;
	if (typeof value === "number" && Number.isFinite(value)) return String(value);
}
/** 图片字段可能是字符串或 `{ url }` 对象（m 站 `page_pic`）；`http` 统一升级为 `https`。 */
function getPicUrl(value) {
	return (typeof value === "string" ? getString$1(value) : isRecord$8(value) ? getString$1(value.url) : void 0)?.replace(/^http:\/\//i, "https://");
}
function isTweetVisible(value) {
	return value === 0 || value === 1 || value === 2 || value === 3 || value === 4;
}
function extractPageInfo(rawRecord) {
	const page = rawRecord.page_info;
	if (!page) return void 0;
	if (!isRecord$8(page)) return void 0;
	const card = {
		pageId: getString$1(page.page_id) ?? "",
		pageTitle: getString$1(page.page_title) ?? getString$1(page.content1) ?? "",
		pageUrl: getString$1(page.page_url) ?? "",
		pagePic: getPicUrl(page.page_pic) ?? "",
		type: getNumber(page.type) ?? 0,
		objectType: pageObjectType(page)
	};
	const objectId = getString$1(page.object_id);
	if (objectId) card.objectId = objectId;
	const subtitle = getString$1(page.content2);
	if (subtitle) card.subtitle = subtitle;
	const summary = getString$1(page.content1) ?? getString$1(page.page_desc);
	if (summary && summary !== card.pageTitle) card.summary = summary;
	return card;
}
function getCoordinates(raw) {
	const geo = raw.geo;
	if (!isRecord$8(geo)) return void 0;
	const coordinates = geo.coordinates;
	if (!Array.isArray(coordinates) || coordinates.length < 2) return void 0;
	const first = getNumber(coordinates[0]);
	const second = getNumber(coordinates[1]);
	if (first === void 0 || second === void 0) return void 0;
	if (Math.abs(first) <= 90 && Math.abs(second) > 90) return [second, first];
	return [first, second];
}
function getGeoAddress(raw) {
	const tags = raw.tag_struct;
	if (Array.isArray(tags)) {
		const place = tags.find((t) => {
			if (!isRecord$8(t)) return false;
			return t.otype === "place";
		});
		const name = isRecord$8(place) ? place.tag_name : void 0;
		if (typeof name === "string" && name.length > 0) return name;
	}
	const geo = raw.geo;
	if (!isRecord$8(geo)) return void 0;
	const detail = geo.detail;
	if (!isRecord$8(detail)) return void 0;
	const title = detail.title;
	return typeof title === "string" ? title : void 0;
}
function extractGeo(raw) {
	const coords = getCoordinates(raw);
	if (!coords) return void 0;
	const [longitude, latitude] = coords;
	const address = getGeoAddress(raw) || "";
	if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return void 0;
	return {
		latitude,
		longitude,
		address
	};
}
function extractMediaFromMixMediaInfo(rawRecord) {
	const mix = rawRecord.mix_media_info;
	if (!isRecord$8(mix) || !Array.isArray(mix.items)) return [];
	const out = [];
	for (const item of mix.items) {
		if (!isRecord$8(item)) continue;
		const data = isRecord$8(item.data) ? item.data : void 0;
		const type = typeof item.type === "string" ? item.type : void 0;
		const id = String(item.id || data && (typeof data.pic_id === "string" ? data.pic_id : data.object_id) || "");
		if (!id) continue;
		if (type === "pic") {
			const best = data && isRecord$8(data.largest) ? data.largest : data && isRecord$8(data.original) ? data.original : data && isRecord$8(data.mw2000) ? data.mw2000 : data && isRecord$8(data.large) ? data.large : data && isRecord$8(data.bmiddle) ? data.bmiddle : data && isRecord$8(data.thumbnail) ? data.thumbnail : void 0;
			const url = best && typeof best.url === "string" ? best.url : void 0;
			if (!url) continue;
			out.push({
				id,
				type: "pic",
				imageUrl: url,
				width: getNumber(best?.width) ?? 0,
				height: getNumber(best?.height) ?? 0
			});
			continue;
		}
		if (type === "video") {
			const mediaInfo = data && isRecord$8(data.media_info) ? data.media_info : void 0;
			const bigPic = mediaInfo && isRecord$8(mediaInfo.big_pic_info) && isRecord$8(mediaInfo.big_pic_info.pic_big) ? mediaInfo.big_pic_info.pic_big : void 0;
			const cover = data && isRecord$8(data.largecover) ? data.largecover : data && isRecord$8(data.largest) ? data.largest : bigPic;
			const coverUrl = cover && typeof cover.url === "string" ? cover.url : void 0;
			const videoUrl = mediaInfo && typeof mediaInfo.mp4_hd_url === "string" && mediaInfo.mp4_hd_url ? mediaInfo.mp4_hd_url : mediaInfo && typeof mediaInfo.mp4_sd_url === "string" && mediaInfo.mp4_sd_url ? mediaInfo.mp4_sd_url : mediaInfo && typeof mediaInfo.stream_url_hd === "string" && mediaInfo.stream_url_hd ? mediaInfo.stream_url_hd : mediaInfo && typeof mediaInfo.stream_url === "string" ? mediaInfo.stream_url : void 0;
			if (!coverUrl || !videoUrl) continue;
			out.push({
				id,
				type: "video",
				imageUrl: coverUrl,
				videoUrl,
				duration: mediaInfo ? getNumber(mediaInfo.duration) : void 0,
				width: getNumber(cover?.width) ?? 0,
				height: getNumber(cover?.height) ?? 0
			});
		}
	}
	return out;
}
/** 从 `pic_infos[<pid>]` 选最大尺寸（`largest` → `original` → `mw2000` → `large` → …）。 */
function pickPicSize(info) {
	for (const key of [
		"largest",
		"original",
		"mw2000",
		"large",
		"woriginal",
		"bmiddle",
		"thumbnail"
	]) {
		const size = info[key];
		if (isRecord$8(size)) return size;
	}
}
/** 单张图片（`pic_infos` 内层）→ `TweetMedia`；缺 URL 时返回 `undefined`。 */
function mediaFromPicInfo(picId, info) {
	const best = pickPicSize(info);
	const url = best ? getString$1(best.url) : void 0;
	if (!url) return void 0;
	const type = getString$1(info.type);
	const videoUrl = getString$1(info.video);
	return {
		id: getString$1(info.pic_id) ?? picId,
		type: videoUrl ? "livephoto" : type === "gif" ? "gif" : "pic",
		imageUrl: url.replace(/^http:\/\//i, "https://"),
		videoUrl,
		width: getNumber(best?.width) ?? 0,
		height: getNumber(best?.height) ?? 0
	};
}
function extractMediaFromPicInfos(raw) {
	const picInfos = raw.pic_infos;
	const picIds = raw.pic_ids;
	if (!picInfos || !picIds || !Array.isArray(picIds)) return [];
	const out = [];
	for (const picId of picIds) {
		if (!isRecord$8(picInfos)) return [];
		const info = picInfos[picId];
		if (!isRecord$8(info)) continue;
		const media = mediaFromPicInfo(picId, info);
		if (media) out.push(media);
	}
	return out;
}
function extractMediaFromPageInfo(rawRecord) {
	const page = rawRecord.page_info;
	if (!isRecord$8(page)) return [];
	const mediaInfo = isRecord$8(page.media_info) ? page.media_info : void 0;
	if (!mediaInfo) return [];
	const objectType = pageObjectType(page);
	const mediaType = getString$1(mediaInfo.media_type);
	if (objectType !== "video" && mediaType !== "video") return [];
	const urls = isRecord$8(page.urls) ? page.urls : void 0;
	const bigPic = isRecord$8(mediaInfo.big_pic_info) && isRecord$8(mediaInfo.big_pic_info.pic_big) ? mediaInfo.big_pic_info.pic_big : void 0;
	const coverUrl = getPicUrl(page.page_pic) ?? getPicUrl(bigPic);
	const videoUrl = [
		mediaInfo.mp4_hd_url,
		mediaInfo.stream_url_hd,
		mediaInfo.stream_url,
		mediaInfo.mp4_sd_url,
		urls?.mp4_720p_mp4,
		urls?.mp4_hd_mp4,
		urls?.mp4_ld_mp4
	].find((value) => typeof value === "string" && value.length > 0);
	if (!coverUrl || !videoUrl) return [];
	const id = getString$1(mediaInfo.media_id) ?? getString$1(page.page_id) ?? getString$1(page.object_id);
	if (!id) return [];
	const pagePic = isRecord$8(page.page_pic) ? page.page_pic : void 0;
	return [{
		id,
		type: "video",
		imageUrl: coverUrl,
		videoUrl,
		duration: getNumber(mediaInfo.duration),
		width: getNumber(pagePic?.width) ?? getNumber(bigPic?.width) ?? 0,
		height: getNumber(pagePic?.height) ?? getNumber(bigPic?.height) ?? 0
	}];
}
function extractMedia(raw, rawRecord) {
	const fromMix = extractMediaFromMixMediaInfo(rawRecord);
	if (fromMix.length > 0) return attachFocusPoints(fromMix, rawRecord);
	const fromPage = extractMediaFromPageInfo(rawRecord);
	if (fromPage.length > 0) return attachFocusPoints(fromPage, rawRecord);
	return attachFocusPoints(extractMediaFromPicInfos(raw), rawRecord);
}
/** 图片裁剪焦点：`pic_focus_point[]` 按 `pic_id` 建索引。 */
function extractFocusPoints(rawRecord) {
	const list = rawRecord.pic_focus_point;
	if (!Array.isArray(list)) return void 0;
	const out = /* @__PURE__ */ new Map();
	for (const entry of list) {
		if (!isRecord$8(entry) || !isRecord$8(entry.focus_point)) continue;
		const id = getString$1(entry.pic_id);
		const point = entry.focus_point;
		const left = getNumber(point.left);
		const top = getNumber(point.top);
		const width = getNumber(point.width);
		const height = getNumber(point.height);
		if (!id || left === void 0 || top === void 0 || width === void 0 || height === void 0) continue;
		out.set(id, {
			left,
			top,
			width,
			height
		});
	}
	return out.size > 0 ? out : void 0;
}
function attachFocusPoints(media, rawRecord) {
	const points = extractFocusPoints(rawRecord);
	if (!points) return media;
	return media.map((item) => {
		const focusPoint = points.get(item.id);
		return focusPoint ? {
			...item,
			focusPoint
		} : item;
	});
}
/** 话题：`topic_struct[].topic_title`（缺省退回 `title`），去重保序。 */
function extractTopics(rawRecord) {
	const list = rawRecord.topic_struct;
	if (!Array.isArray(list)) return void 0;
	const out = [];
	for (const item of list) {
		if (!isRecord$8(item)) continue;
		const title = getString$1(item.topic_title) ?? getString$1(item.title);
		if (title && !out.includes(title)) out.push(title);
	}
	return out.length > 0 ? out : void 0;
}
/** 链接 / 超话卡片：`url_struct[]` → `TweetLinkCard[]`（标题与 URL 都缺失时跳过）。 */
function extractLinkCards(rawRecord) {
	const list = rawRecord.url_struct;
	if (!Array.isArray(list)) return void 0;
	const out = [];
	const seen = /* @__PURE__ */ new Set();
	for (const item of list) {
		if (!isRecord$8(item)) continue;
		const title = getString$1(item.url_title);
		const url = getString$1(item.h5_target_url) ?? getString$1(item.long_url) ?? getString$1(item.ori_url);
		if (!title && !url) continue;
		const card = {
			title: title ?? "",
			url: url ?? ""
		};
		const shortUrl = getString$1(item.short_url);
		if (shortUrl) card.shortUrl = shortUrl;
		const pageId = getString$1(item.page_id);
		if (pageId) card.pageId = pageId;
		const objectType = getString$1(item.object_type);
		if (objectType) card.objectType = objectType;
		const typePic = getString$1(item.url_type_pic);
		if (typePic) card.typePic = typePic;
		const longUrl = getString$1(item.long_url);
		if (longUrl) card.longUrl = longUrl;
		const oriUrl = getString$1(item.ori_url);
		if (oriUrl) card.oriUrl = oriUrl;
		const urlType = getNumber(item.url_type);
		if (urlType !== void 0) card.urlType = urlType;
		const key = shortUrlKey(card.shortUrl) ?? card.url;
		if (key) {
			if (seen.has(key)) continue;
			seen.add(key);
		}
		out.push(card);
	}
	return out.length > 0 ? out : void 0;
}
/** 正文里的图片短链（`http://t.cn/XXXX`）。 */
const SHORT_URL_RE = /https?:\/\/t\.cn\/[A-Za-z0-9]+/g;
/** 短链归一化键：只比较 `t.cn/<code>`，兼容 http/https。 */
function shortUrlKey(value) {
	if (!value) return void 0;
	const match = value.match(/t\.cn\/([A-Za-z0-9]+)/);
	return match ? match[1] : value;
}
/**
* 把拍平的转发链正文（`//@name:正文 //@name:正文`）切成层级。
*
* 第 0 段是当前微博正文；后续每段以 `//@` 开头，作者名到第一个 `:` 为止。
* 段内的 `t.cn` 短链单独收集，用于和 `url_struct[].short_url` 配对。
*/
function parseRepostText(rawText) {
	const chunks = rawText.split("//@");
	const levels = [];
	for (let index = 0; index < chunks.length; index += 1) {
		let body = chunks[index] ?? "";
		let authorName;
		if (index > 0) {
			const separator = body.indexOf(":");
			if (separator >= 0) {
				authorName = decodeHtmlText(body.slice(0, separator)).replace(/^@/, "") || void 0;
				body = body.slice(separator + 1);
			}
		}
		const shortUrls = body.match(SHORT_URL_RE) ?? [];
		levels.push({
			...authorName ? { authorName } : {},
			text: body.replace(SHORT_URL_RE, "").replace(/\u200B/g, "").trim(),
			shortUrls
		});
	}
	return levels;
}
/**
* 转发链分层 + 层内配图（2026-10-20）。
*
* 只对转发微博产出；正文没有 `//@` 且没有 reppic 配图的单层转发不返回（避免噪音）。
* 图片按 `pic_id` 去重（上游会重复下发）；无法在正文中定位的图片追加到末尾补充层。
*/
function extractRepostChain(rawRecord) {
	if (!isRecord$8(rawRecord.retweeted_status) && (rawRecord.repost_type === void 0 || rawRecord.repost_type === null)) return void 0;
	const levels = parseRepostText(getString$1(rawRecord.text_raw) ?? getString$1(rawRecord.raw_text) ?? decodeHtmlText(getString$1(rawRecord.text) ?? ""));
	const user = normalizeUser(rawRecord.user);
	const entries = levels.map((level, index) => {
		const entry = {
			index,
			text: level.text,
			media: []
		};
		if (index === 0 ? user.name.length > 0 : level.authorName !== void 0) entry.authorName = index === 0 ? user.name : level.authorName;
		return entry;
	});
	const urlStruct = rawRecord.url_struct;
	const seenPics = /* @__PURE__ */ new Set();
	const unmatched = [];
	if (Array.isArray(urlStruct)) for (const item of urlStruct) {
		if (!isRecord$8(item)) continue;
		const picInfos = isRecord$8(item.pic_infos) ? item.pic_infos : void 0;
		const picIds = Array.isArray(item.pic_ids) ? item.pic_ids : picInfos ? Object.keys(picInfos) : [];
		const key = shortUrlKey(getString$1(item.short_url));
		const levelIndex = key ? levels.findIndex((level) => level.shortUrls.some((url) => shortUrlKey(url) === key)) : -1;
		for (const picId of picIds) {
			if (typeof picId !== "string" || picId.length === 0 || seenPics.has(picId)) continue;
			const info = picInfos?.[picId];
			if (!isRecord$8(info)) continue;
			const media = mediaFromPicInfo(picId, info);
			if (!media) continue;
			seenPics.add(picId);
			if (levelIndex >= 0) entries[levelIndex]?.media.push(media);
			else unmatched.push(media);
		}
	}
	if (unmatched.length > 0) {
		if (entries.length === 1) entries[0]?.media.push(...unmatched);
		else entries.push({
			index: entries.length,
			text: "",
			media: unmatched
		});
	}
	if (entries.length <= 1 && !entries.some((entry) => entry.media.length > 0)) return void 0;
	return entries;
}
/** 顶栏标题：`title.text`（少数端点直接下发字符串）。 */
function extractTitle(rawRecord) {
	const title = rawRecord.title;
	if (isRecord$8(title)) return getString$1(title.text);
	return getString$1(title);
}
/** 视频永久播放页：优先 `page_info.media_info.h5_url`，其次 `mix_media_info.items[].data.media_info.h5_url`。 */
function extractPermanentVideoUrl(rawRecord) {
	const page = isRecord$8(rawRecord.page_info) ? rawRecord.page_info : void 0;
	const pageMedia = page && isRecord$8(page.media_info) ? page.media_info : void 0;
	const fromPage = pageMedia ? getString$1(pageMedia.h5_url) : void 0;
	if (fromPage) return fromPage;
	const mix = isRecord$8(rawRecord.mix_media_info) ? rawRecord.mix_media_info : void 0;
	if (mix && Array.isArray(mix.items)) for (const item of mix.items) {
		if (!isRecord$8(item) || !isRecord$8(item.data)) continue;
		const media = isRecord$8(item.data.media_info) ? item.data.media_info : void 0;
		const h5 = media ? getString$1(media.h5_url) : void 0;
		if (h5) return h5;
	}
}
function decodeHtmlText(value) {
	return value.replace(/<br\s*\/?>/gi, "\n").replace(/<[^>]*>/g, "").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, "\"").replace(/&#39;/g, "'").trim();
}
/**
* 从 `text` HTML 的 `<a>` 锚点解析 @ 用户。
*
* 真实样本（`feed_home.json`）：
* `<a href=/n/Touko_Fujimiya usercard="name=@Touko_Fujimiya">@Touko_Fujimiya</a>`
* 上游没有结构化 `at_users` 字段；这里只保留指向用户主页的锚点（`/n/` 或 `/u/`）。
*/
function extractAtUsers(rawRecord) {
	const html = getString$1(rawRecord.text);
	if (!html) return void 0;
	const out = [];
	const seen = /* @__PURE__ */ new Set();
	const anchorRe = /<a\b([^>]*)>([\s\S]*?)<\/a>/gi;
	for (let match = anchorRe.exec(html); match !== null; match = anchorRe.exec(html)) {
		const attrs = match[1] ?? "";
		const inner = match[2] ?? "";
		const hrefMatch = attrs.match(/\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/i);
		if (!hrefMatch) continue;
		const href = (hrefMatch[1] ?? hrefMatch[2] ?? hrefMatch[3] ?? "").trim();
		const pathMatch = href.match(/(?:^|\/\/[^/]+)\/(?:n|u)\/([^/?#"'\s]+)/i) ?? href.match(/^\/(?:n|u)\/([^/?#"'\s]+)/i);
		if (!pathMatch) continue;
		let username = pathMatch[1];
		try {
			username = decodeURIComponent(username);
		} catch {}
		const name = decodeHtmlText(inner).replace(/^@/, "");
		const key = username || name;
		if (!key || seen.has(key)) continue;
		seen.add(key);
		const item = { name: name || username };
		if (username) item.username = username;
		if (href.startsWith("//")) item.url = `https:${href}`;
		else if (/^https?:/i.test(href)) item.url = href;
		else item.url = `https://weibo.com${href.startsWith("/") ? href : `/${href}`}`;
		out.push(item);
	}
	return out.length > 0 ? out : void 0;
}
/** 视频播放数：只认 `online_users` 明确为「N次观看」的历史播放量，直播在线人数不映射。 */
function extractPlayCount(rawRecord) {
	const fromMedia = (media) => {
		const label = getString$1(media.online_users);
		if (!label || !label.includes("次观看")) return void 0;
		return getNumber(media.online_users_number);
	};
	const page = isRecord$8(rawRecord.page_info) ? rawRecord.page_info : void 0;
	const pageMedia = page && isRecord$8(page.media_info) ? page.media_info : void 0;
	const fromPage = pageMedia ? fromMedia(pageMedia) : void 0;
	if (fromPage !== void 0) return fromPage;
	const mix = isRecord$8(rawRecord.mix_media_info) ? rawRecord.mix_media_info : void 0;
	if (mix && Array.isArray(mix.items)) for (const item of mix.items) {
		if (!isRecord$8(item) || !isRecord$8(item.data)) continue;
		const media = isRecord$8(item.data.media_info) ? item.data.media_info : void 0;
		const count = media ? fromMedia(media) : void 0;
		if (count !== void 0) return count;
	}
}
/** 置顶标记：`isTop === 1/true` 或 `top === 1/true`；非置顶返回 undefined。 */
function extractIsTop(rawRecord) {
	const value = rawRecord.isTop ?? rawRecord.top;
	return value === 1 || value === true ? true : void 0;
}
function isTruthyFlag(value) {
	return value === true || value === 1;
}
/** 布尔标记位：原创恒可判定，其余按上游是否下发决定是否出现。 */
function extractFlags(rawRecord, original) {
	const flags = { original };
	if (extractIsTop(rawRecord) === true) flags.pinned = true;
	const mark = getString$1(rawRecord.mark);
	const markedAsAd = mark !== void 0 && /reallog_mark_ad|WeiboAD/i.test(mark);
	if (isTruthyFlag(rawRecord.isAd) || isTruthyFlag(rawRecord.ad_marked) || markedAsAd) flags.ad = true;
	if (isTruthyFlag(rawRecord.is_paid)) flags.paid = true;
	const editConfig = isRecord$8(rawRecord.edit_config) ? rawRecord.edit_config : void 0;
	if (editConfig && isTruthyFlag(editConfig.edited)) flags.edited = true;
	if (isTruthyFlag(rawRecord.can_edit)) flags.editable = true;
	return flags;
}
/** 标签：`tag_struct[]`，按 `oid`（缺省用文案）去重保序。 */
function extractTags(rawRecord) {
	const list = rawRecord.tag_struct;
	if (!Array.isArray(list)) return void 0;
	const out = [];
	const seen = /* @__PURE__ */ new Set();
	for (const entry of list) {
		if (!isRecord$8(entry)) continue;
		const name = getString$1(entry.tag_name);
		if (!name) continue;
		const oid = getString$1(entry.oid);
		const key = oid ?? name;
		if (seen.has(key)) continue;
		seen.add(key);
		const tag = {
			name,
			hidden: isTruthyFlag(entry.tag_hidden)
		};
		const type = getNumber(entry.tag_type);
		if (type !== void 0) tag.type = type;
		if (oid) tag.oid = oid;
		const url = getString$1(entry.tag_scheme);
		if (url) tag.url = url;
		const iconUrl = getPicUrl(entry.url_type_pic);
		if (iconUrl) tag.iconUrl = iconUrl;
		out.push(tag);
	}
	return out.length > 0 ? out : void 0;
}
/** 来源超话：`title_source`（PC / m 站同构）。 */
function extractSuperTopic(rawRecord) {
	const source = rawRecord.title_source;
	if (!isRecord$8(source)) return void 0;
	const name = getString$1(source.name);
	if (!name) return void 0;
	const topic = { name };
	const url = getString$1(source.url);
	if (url) topic.url = url;
	const imageUrl = getPicUrl(source.image);
	if (imageUrl) topic.imageUrl = imageUrl;
	return topic;
}
/** 内容声明：`ai_tag_info` 以图片 id 为键，同一文案只保留一条。 */
function extractContentNotices(rawRecord) {
	const info = rawRecord.ai_tag_info;
	if (!isRecord$8(info)) return void 0;
	const out = [];
	const seen = /* @__PURE__ */ new Set();
	for (const entry of Object.values(info)) {
		if (!isRecord$8(entry)) continue;
		const text = getString$1(entry.text);
		if (!text || seen.has(text)) continue;
		seen.add(text);
		out.push(text);
	}
	return out.length > 0 ? out : void 0;
}
/** 单条音频归一化（`page_info` / `mix_media_info.items[].data` 同构）。 */
function normalizeAudio(page, media) {
	const objectType = getString$1(page.object_type);
	const mediaType = getString$1(media.media_type);
	const pageType = getString$1(page.type);
	if (!(objectType === "podcast_audio" || mediaType === "audio" || pageType === "44")) return void 0;
	const id = getString$1(media.media_id) ?? getString$1(page.page_id) ?? getString$1(page.object_id);
	const url = getString$1(media.stream_url) ?? getString$1(media.h5_url);
	if (!id && !url) return void 0;
	const audio = {
		id: id ?? "",
		title: getString$1(page.page_title) ?? getString$1(media.name) ?? "",
		url: url ?? ""
	};
	const duration = getNumber(media.duration);
	if (duration !== void 0) audio.duration = duration;
	const pageUrl = getString$1(media.h5_url);
	if (pageUrl) audio.pageUrl = pageUrl;
	const author = isRecord$8(media.author_info) ? media.author_info : void 0;
	const authorName = author ? getString$1(author.screen_name) : void 0;
	if (authorName) audio.authorName = authorName;
	const authorId = author ? getString$1(author.idstr) ?? getString$1(author.id) : void 0;
	if (authorId) audio.authorId = authorId;
	return audio;
}
/** 音频 / 播客：优先 `page_info`，其次 `mix_media_info.items[].data`。 */
function extractAudio(rawRecord) {
	const out = [];
	const seen = /* @__PURE__ */ new Set();
	const page = isRecord$8(rawRecord.page_info) ? rawRecord.page_info : void 0;
	const pageMedia = page && isRecord$8(page.media_info) ? page.media_info : void 0;
	if (page && pageMedia) {
		const audio = normalizeAudio(page, pageMedia);
		if (audio && !seen.has(audio.id || audio.url)) {
			seen.add(audio.id || audio.url);
			out.push(audio);
		}
	}
	const mix = isRecord$8(rawRecord.mix_media_info) ? rawRecord.mix_media_info : void 0;
	if (mix && Array.isArray(mix.items)) for (const item of mix.items) {
		if (!isRecord$8(item) || !isRecord$8(item.data)) continue;
		const media = isRecord$8(item.data.media_info) ? item.data.media_info : void 0;
		if (!media) continue;
		const audio = normalizeAudio(item.data, media);
		if (!audio || seen.has(audio.id || audio.url)) continue;
		seen.add(audio.id || audio.url);
		out.push(audio);
	}
	return out.length > 0 ? out : void 0;
}
/** 微博网页永久链接：`https://weibo.com/<uid>/<mblogid>`。 */
function buildSourceUrl(user, mblogId) {
	if (!user.id || !mblogId) return void 0;
	return `https://weibo.com/${user.id}/${mblogId}`;
}
/**
* 将原始微博数据归一化为标准化 ITweet 对象。
*
* 纯函数，不依赖类实例。
*/
function normalizeTweet(raw) {
	const rawRecord = raw;
	const visibleType = Number(raw.visible?.type ?? 0);
	const user = normalizeUser(raw.user);
	const retweeted = rawRecord.retweeted_status;
	const retweetedStatus = retweeted ? normalizeTweet(retweeted) : void 0;
	const attachments = extractAttachments(rawRecord);
	const stats = {
		likes: Number(raw.attitudes_count ?? 0),
		comments: Number(raw.comments_count ?? 0),
		reposts: Number(raw.reposts_count ?? 0)
	};
	const favorites = getNumber(rawRecord.favorites_count);
	if (favorites !== void 0) stats.favorites = favorites;
	const reads = getNumber(rawRecord.reads_count);
	if (reads !== void 0) stats.reads = reads;
	const plays = extractPlayCount(rawRecord);
	if (plays !== void 0) stats.plays = plays;
	const edits = getNumber(rawRecord.edit_count);
	if (edits !== void 0) stats.edits = edits;
	return {
		id: String(raw.idstr || raw.id),
		mblogId: raw.mblogid,
		createdAt: raw.created_at ?? "",
		text: getString$1(raw.text_raw) ?? getString$1(rawRecord.raw_text) ?? decodeHtmlText(raw.text || ""),
		regionName: raw.region_name || void 0,
		source: String(raw.source || ""),
		user,
		stats,
		visible: isTweetVisible(visibleType) ? visibleType : 0,
		flags: extractFlags(rawRecord, retweetedStatus === void 0),
		media: extractMedia(raw, rawRecord),
		pageInfo: extractPageInfo(rawRecord),
		...attachments.length > 0 ? { attachments } : {},
		geo: extractGeo(raw),
		retweetedStatus,
		repostChain: extractRepostChain(rawRecord),
		topics: extractTopics(rawRecord),
		linkCards: extractLinkCards(rawRecord),
		title: extractTitle(rawRecord),
		permanentVideoUrl: extractPermanentVideoUrl(rawRecord),
		sourceUrl: buildSourceUrl(user, raw.mblogid),
		atUsers: extractAtUsers(rawRecord),
		audio: extractAudio(rawRecord),
		editedAt: getString$1(rawRecord.edit_at),
		tags: extractTags(rawRecord),
		superTopic: extractSuperTopic(rawRecord),
		contentNotices: extractContentNotices(rawRecord)
	};
}
/**
* 把「id 形态」（string / number）的 raw 字段归一化为非空字符串 id。
*
* 上游同一 id 会以 `rootidstr`（string）与 `rootid`（number）双份下发；`0` / `''` / 缺失
* 一律视为「未下发」（`rootid: 0` 是「没有根评论」的哨兵值，不是有效 id）。
*/
function toIdString(value) {
	if (typeof value === "string") return value.length > 0 ? value : void 0;
	if (typeof value === "number" && Number.isFinite(value) && value !== 0) return String(value);
}
/** 解析「非负整数」型 raw 字段（`floor_number` / `total_number`）；非法值视为未下发。 */
function parseNonNegativeInt(value) {
	if (typeof value === "number") return Number.isInteger(value) && value >= 0 ? value : void 0;
	if (typeof value === "string" && value.trim() !== "") {
		const parsed = Number(value);
		return Number.isInteger(parsed) && parsed >= 0 ? parsed : void 0;
	}
}
/** 取内嵌 `status` 的 `mblogid`（被评论微博的字母 id）；缺失 / 非字符串时返回 undefined。 */
function getParentMblogId(rawRecord) {
	const status = rawRecord.status;
	if (!isRecord$8(status)) return void 0;
	const mblogid = status.mblogid;
	return typeof mblogid === "string" && mblogid.length > 0 ? mblogid : void 0;
}
/** 评论配图的尺寸优先级：原图优先，`thumbnail` 兜底。 */
const COMMENT_PIC_SIZE_KEYS = [
	"largest",
	"original",
	"woriginal",
	"mw2000",
	"large",
	"bmiddle",
	"thumbnail"
];
/**
* 图片评论配图：上游把图片放在 `url_struct[].pic_infos` 的「查看图片」卡片里。
*
* 多图评论可能下发多个 `url_struct` 项并重复同一 `pic_infos`，按 `pic_id` 去重；
* 无图片卡片时返回 undefined（调用方据此省略 optional 字段）。
*/
function extractCommentPics(record) {
	const urlStruct = record.url_struct;
	if (!Array.isArray(urlStruct)) return void 0;
	const pics = /* @__PURE__ */ new Map();
	for (const item of urlStruct) {
		if (!isRecord$8(item) || !isRecord$8(item.pic_infos)) continue;
		for (const [fallbackId, rawInfo] of Object.entries(item.pic_infos)) {
			if (!isRecord$8(rawInfo)) continue;
			let best;
			for (const key of COMMENT_PIC_SIZE_KEYS) {
				const candidate = rawInfo[key];
				if (isRecord$8(candidate) && typeof candidate.url === "string" && candidate.url.length > 0) {
					best = candidate;
					break;
				}
			}
			if (!best) continue;
			const id = getString$1(rawInfo.pic_id) ?? fallbackId;
			if (!id || pics.has(id)) continue;
			pics.set(id, {
				id,
				imageUrl: best.url,
				width: getNumber(best.width) ?? 0,
				height: getNumber(best.height) ?? 0
			});
		}
	}
	return pics.size > 0 ? [...pics.values()] : void 0;
}
/**
* 评论归一化递归核（纯函数）。
*
* `includeReplies` 区分「楼中楼列表」`comments` 是否展开：
* - 顶层评论（`normalizeComment`）展开；
* - `reply_comment`（被回复评论）不展开——`reply_comment` 与 `comments` 是两个不同字段，
*   被回复评论里若残留 `comments` 不应被误读成「谁回复了它」。
*/
function normalizeCommentNode(raw, includeReplies) {
	const record = isRecord$8(raw) ? raw : {};
	const comment = {
		id: String(record.idstr || record.id || ""),
		createdAt: String(record.created_at || ""),
		text: String(record.text_raw ?? record.text ?? ""),
		source: String(record.source || ""),
		likes: getNumber(record.like_counts ?? record.like_count) ?? 0,
		user: normalizeUser(record.user)
	};
	const pics = extractCommentPics(record);
	if (pics) comment.pics = pics;
	const rootId = toIdString(record.rootidstr) ?? toIdString(record.rootid);
	if (rootId !== void 0) comment.rootId = rootId;
	const floorNumber = parseNonNegativeInt(record.floor_number);
	if (floorNumber !== void 0) comment.floorNumber = floorNumber;
	const totalReplies = parseNonNegativeInt(record.total_number);
	if (totalReplies !== void 0) comment.totalReplies = totalReplies;
	if (typeof record.liked === "boolean") comment.liked = record.liked;
	const parentMblogId = getParentMblogId(record);
	if (parentMblogId !== void 0) comment.parentMblogId = parentMblogId;
	const replyToRaw = record.reply_comment;
	if (isRecord$8(replyToRaw)) comment.replyTo = normalizeCommentNode(replyToRaw, false);
	if (includeReplies && Array.isArray(record.comments)) {
		const replies = record.comments.map((reply) => normalizeCommentNode(reply, true));
		if (replies.length > 0) comment.replies = replies;
	}
	return comment;
}
/**
* 将 `buildComments` / `myCmt` 的原始评论归一化为 `ITweetComment`（P1-6 / D2）。
*
* - `replies` 取上游 `comments` 数组并递归归一化（普通时间线归一化不会调用本函数）；
* - D2 追加：`rootId`（`rootidstr`/`rootid`）、`replyTo`（`reply_comment`，递归）、
*   `floorNumber`（`floor_number`）、`totalReplies`（`total_number`，缺省即省略）、
*   `liked`（`liked`，缺省即省略）、`parentMblogId`（内嵌 `status.mblogid`）。
* - 图片评论：`pics` 取 `url_struct[].pic_infos`（最大尺寸 URL），按 `pic_id` 去重。
* - `status` / `reply_comment` 缺失时不抛错，只是对应 optional 字段不出现。
*
* 保持向后兼容：`id` / `createdAt` / `text` / `source` / `likes` / `user` 语义不变。
*/
function normalizeComment(raw) {
	return normalizeCommentNode(raw, true);
}
/**
* 归一化点赞者（`/api/attitudes/show` 的 `data.data[]`）：简版用户 + 点赞时间/来源。
*
* 纯函数；缺失用户字段时按 `normalizeUser` 的默认值处理（空串 / false）。
*/
function normalizeLiker(raw) {
	const record = isRecord$8(raw) ? raw : {};
	const liker = { ...normalizeUser(record.user) };
	if (typeof record.created_at === "string" && record.created_at.length > 0) liker.likedAt = record.created_at;
	if (typeof record.source === "string" && record.source.length > 0) liker.source = record.source;
	return liker;
}
/**
* 归一化长微博全文（`ajax/statuses/longtext`）。
*
* 纯函数；`text` 优先 `longTextContent_raw`，缺失时退回 `longTextContent`。
*/
function normalizeLongText(raw) {
	const longText = { text: raw.data.longTextContent_raw ?? raw.data.longTextContent ?? "" };
	if (typeof raw.data.isMarkdown === "boolean") longText.isMarkdown = raw.data.isMarkdown;
	return longText;
}
var Tweet = class {
	createdAt;
	id;
	mblogId;
	media;
	source;
	stats;
	text;
	user;
	visible;
	regionName;
	pageInfo;
	attachments;
	retweetedStatus;
	geo;
	comments;
	constructor(raw) {
		Object.assign(this, normalizeTweet(raw));
	}
};
/** 微博上线日（unix 秒）；日期切片默认下界。 */
const WEIBO_EPOCH_SECONDS = Math.floor(Date.UTC(2009, 7, 14) / 1e3);
const MAX_SLICE_WINDOW = 15768e4;
/** 页内并发窗口：非有限值回退默认，其余夹到 `[1, 8]`。 */
function resolveConcurrency(value) {
	if (value === void 0 || !Number.isFinite(value)) return 3;
	return Math.min(8, Math.max(1, Math.floor(value)));
}
function sleep(ms) {
	return new Promise((resolve) => setTimeout(resolve, ms));
}
function isRetryableError(error) {
	return error instanceof WeiboSDKError ? error.retryable : false;
}
function toErrorTelemetryFields(error) {
	if (error instanceof WeiboSDKError) return {
		error_name: error.name,
		error_message: error.message,
		error_code: error.code,
		error_level: error.level,
		error_retryable: error.retryable
	};
	if (error instanceof Error) return {
		error_name: error.name,
		error_message: error.message
	};
	return { error_name: typeof error };
}
/** 单页内按 mblogid 去重（保持上游顺序）。 */
function uniqueByMblogId$1(list) {
	const seen = /* @__PURE__ */ new Set();
	const out = [];
	for (const item of list) {
		if (seen.has(item.mblogid)) continue;
		seen.add(item.mblogid);
		out.push(item);
	}
	return out;
}
/**
* 整页重复保护：所有 id 都出现在上一页 → 上游忽略了 page/游标，视为到底。
* 避免上游重复返回同一页时无限翻页。
*/
function isRepeatedPage(ids, previousPageIds) {
	return ids.length > 0 && ids.every((id) => previousPageIds.has(id));
}
/** 解析上游 `created_at`（如 `Mon Oct 19 13:56:50 +0800 2026`）为 unix 秒。 */
function parseCreatedAt(value) {
	if (typeof value !== "string" || value === "") return void 0;
	const ms = Date.parse(value);
	return Number.isFinite(ms) ? Math.floor(ms / 1e3) : void 0;
}
/** `searchProfile.data.total` 实测为 number | string；统一解析为数字。 */
function parseTotal$4(value) {
	if (typeof value === "number") return Number.isFinite(value) ? value : void 0;
	if (typeof value === "string" && value.trim() !== "") {
		const parsed = Number(value);
		return Number.isFinite(parsed) ? parsed : void 0;
	}
}
/** 游标解析：`next_cursor` 实测为 number | string；非法值按 `0`（到底）处理。 */
function parseCursor$3(value) {
	if (typeof value === "number") return Number.isFinite(value) ? value : 0;
	if (typeof value === "string" && value.trim() !== "") {
		const parsed = Number(value);
		return Number.isFinite(parsed) ? parsed : 0;
	}
	return 0;
}
/** 游标字符串归一化：空 / `0` / `-1` 视为缺省（第一页）。 */
function normalizeCursorString(value) {
	if (value === void 0 || value === null) return void 0;
	const text = String(value).trim();
	if (text === "" || text === "0" || text === "-1") return void 0;
	return text;
}
/** 置顶微博判定（上游字段不稳定；只认明确的布尔 / 数字标记）。 */
function isPinnedRaw(raw) {
	return raw.isTop === true || raw.isTop === 1 || raw.top === true || raw.top === 1;
}
/** 原创微博判定：没有 `retweeted_status`。 */
function isOriginalRaw(raw) {
	return raw.retweeted_status === void 0 || raw.retweeted_status === null;
}
//#endregion
//#region src/services/archive/phases/comments.ts
/** comments 阶段：当前登录用户历史评论（max_id 游标，评论本体挂到 `item.comment`）。 */
async function* streamCommentHistory(runtime) {
	const commentHistoryDep = runtime.commentHistory;
	if (!commentHistoryDep) return;
	const { cp, uid, options, maxPages, state } = runtime;
	let cursor = state.commentHistoryCursor;
	let pages = 0;
	const seen = /* @__PURE__ */ new Set();
	while (pages < maxPages) {
		const requestOptions = cursor !== void 0 ? { maxId: cursor } : {};
		const raw = await runtime.runWithPolicy(() => commentHistoryDep(requestOptions), {
			stage: "commentHistory",
			source: "comment",
			page: pages + 1
		}, runtime.commentHistoryErrorPolicy);
		if (!raw) break;
		const rawComments = raw.data.comments || [];
		if (rawComments.length === 0) break;
		const nextCursor = parseCursor$3(raw.data.next_cursor);
		let fresh = 0;
		for (const rawComment of rawComments) {
			const status = rawComment.status;
			if (!status || typeof status.mblogid !== "string") continue;
			const commentId = String(rawComment.idstr || rawComment.id || "");
			if (commentId) {
				if (seen.has(commentId)) continue;
				seen.add(commentId);
			}
			await options.onRaw?.(rawComment, {
				uid,
				source: "comment",
				mblogId: status.mblogid,
				page: pages + 1
			});
			cp.phase = "comments";
			cp.page = void 0;
			cp.lastTimelineMblogId = void 0;
			cp.favoritesPage = void 0;
			delete cp.likesPage;
			if (cursor !== void 0) cp.commentHistoryCursor = cursor;
			else delete cp.commentHistoryCursor;
			delete cp.sliceEnd;
			delete cp.slicePage;
			delete cp.sliceWindow;
			const tweet = new Tweet(status);
			const item = runtime.buildItem(status, "comment", cp, tweet);
			item.comment = normalizeComment(rawComment);
			runtime.progress.processed += 1;
			fresh += 1;
			yield item;
		}
		pages += 1;
		if (fresh === 0) break;
		const total = parseTotal$4(raw.data.total_number);
		await runtime.reportProgress({
			source: "comments",
			total,
			remaining: total !== void 0 ? Math.max(0, total - runtime.progress.processed) : void 0,
			page: pages
		});
		if (nextCursor === 0) break;
		if (cursor !== void 0 && nextCursor === cursor) break;
		cursor = nextCursor;
		state.commentHistoryCursor = cursor;
	}
}
//#endregion
//#region src/services/archive/phases/favorites.ts
/** favorites 阶段：page 翻页。 */
async function* streamFavorites(runtime) {
	const { cp, uid, options, maxPages, state } = runtime;
	let currentPage = state.favoritesPage ?? 1;
	let pages = 0;
	let previousPageIds = /* @__PURE__ */ new Set();
	while (pages < maxPages) {
		const favs = await runtime.runWithPolicy(() => runtime.deps.favorites.fetchRawFavorites(uid, currentPage), {
			stage: "favorites",
			source: "favorite",
			page: currentPage
		}, "abort");
		if (!favs) break;
		const rawFavorites = favs.data.status || [];
		const list = uniqueByMblogId$1(rawFavorites);
		const ids = list.map((item) => item.mblogid);
		if (ids.length === 0) break;
		if (isRepeatedPage(ids, previousPageIds)) break;
		for (const item of list) {
			await options.onRaw?.(item, {
				uid,
				source: "favorite",
				mblogId: item.mblogid,
				page: currentPage
			});
			cp.phase = "favorites";
			cp.page = void 0;
			cp.lastTimelineMblogId = void 0;
			cp.favoritesPage = currentPage;
			delete cp.likesPage;
			delete cp.commentHistoryCursor;
			const tweet = await runtime.prepareTweet(item, "favorite", currentPage);
			runtime.progress.processed += 1;
			yield runtime.buildItem(item, "favorite", cp, tweet);
		}
		previousPageIds = new Set(ids);
		const total = favs.data.total_number ?? 0;
		const perPage = rawFavorites.length;
		await runtime.reportProgress({
			source: "favorites",
			total,
			remaining: Math.max(0, total - currentPage * perPage),
			page: currentPage
		});
		if (currentPage * perPage >= total || perPage === 0) break;
		currentPage += 1;
		state.favoritesPage = currentPage;
		pages += 1;
	}
}
//#endregion
//#region src/services/archive/phases/likes.ts
/** likes 阶段：page 翻页（上游无 total）。 */
async function* streamLikes(runtime) {
	const likesDep = runtime.likes;
	if (!likesDep) return;
	const { cp, uid, options, maxPages, state } = runtime;
	let currentPage = state.likesPage ?? 1;
	let pages = 0;
	let previousPageIds = /* @__PURE__ */ new Set();
	while (pages < maxPages) {
		const raw = await runtime.runWithPolicy(() => likesDep(uid, currentPage), {
			stage: "likes",
			source: "like",
			page: currentPage
		}, runtime.likesErrorPolicy);
		if (!raw) break;
		const list = uniqueByMblogId$1(raw.data.list || []);
		const ids = list.map((item) => item.mblogid);
		if (ids.length === 0) break;
		if (isRepeatedPage(ids, previousPageIds)) break;
		for (const item of list) {
			await options.onRaw?.(item, {
				uid,
				source: "like",
				mblogId: item.mblogid,
				page: currentPage
			});
			cp.phase = "likes";
			cp.page = void 0;
			cp.lastTimelineMblogId = void 0;
			cp.favoritesPage = void 0;
			cp.likesPage = currentPage;
			delete cp.commentHistoryCursor;
			delete cp.sliceEnd;
			delete cp.slicePage;
			delete cp.sliceWindow;
			const tweet = await runtime.prepareTweet(item, "like", currentPage);
			runtime.progress.processed += 1;
			yield runtime.buildItem(item, "like", cp, tweet);
		}
		previousPageIds = new Set(ids);
		await runtime.reportProgress({
			source: "likes",
			page: currentPage
		});
		state.likesPage = currentPage + 1;
		currentPage += 1;
		pages += 1;
	}
}
//#endregion
//#region src/models/data/Media.ts
function isRecord$7(value) {
	return !!value && typeof value === "object" && !Array.isArray(value);
}
/** 取第一个非空字符串（`number` 会被转成字符串），用于 fallback 链。 */
function firstString$1(...values) {
	for (const value of values) {
		if (typeof value === "string" && value.length > 0) return value;
		if (typeof value === "number" && Number.isFinite(value)) return String(value);
	}
}
/** 取有限数字（接受数字字符串）；非法值返回 undefined。 */
function toNumber(value) {
	const parsed = typeof value === "number" ? value : typeof value === "string" && value.trim() !== "" ? Number(value) : NaN;
	return Number.isFinite(parsed) ? parsed : void 0;
}
/** 上游 `type` → `MediaType`；未知值保留为 `UNKNOWN`，避免丢条目。 */
function mapMediaType(type) {
	switch (type) {
		case "pic": return "pic";
		case "gif": return "gif";
		case "livephoto": return "livephoto";
		case "video": return "video";
		default: return "unknown";
	}
}
/**
* 图片墙的图片地址构造规则：`https://wx3.sinaimg.cn/large/<pid>.<ext>`。
*
* 真实样本（`image_wall_p1.json`）只给 `pid`，页面用该拼接规则展示；
* GIF 用 `.gif`，其余（pic / livephoto 的静态帧）用 `.jpg`。
*/
function buildImageUrl(pid, type) {
	if (!pid) return "";
	return `https://wx3.sinaimg.cn/large/${pid}.${type === "gif" ? "gif" : "jpg"}`;
}
/**
* 归一化相册条目（`GET /ajax/profile/getImageWall?has_album=true` 的 `data.album_list[]`）。
*
* 纯函数；`containerid` 缺失的条目由调用方过滤。
*/
function normalizeAlbum(raw) {
	const record = isRecord$7(raw) ? raw : {};
	const album = {
		containerId: firstString$1(record.containerid) ?? "",
		title: firstString$1(record.pic_title) ?? ""
	};
	const coverUrl = firstString$1(record.pic);
	if (coverUrl !== void 0) album.coverUrl = coverUrl;
	return album;
}
/**
* 归一化图片墙条目（`GET /ajax/profile/getImageWall` 的 `data.list[]`）。
*
* 纯函数；`pid` 缺失时仍产出条目（`id` / `url` 为空串），由调用方决定是否过滤。
*/
function normalizeImageWallItem(raw) {
	const record = isRecord$7(raw) ? raw : {};
	const pid = firstString$1(record.pid) ?? "";
	const rawType = firstString$1(record.type);
	const type = mapMediaType(rawType);
	const imageUrl = buildImageUrl(pid, rawType);
	const videoUrl = firstString$1(record.video);
	const year = firstString$1(record.timeline_year);
	const month = firstString$1(record.timeline_month);
	const createdAt = year && month ? `${year}-${month.padStart(2, "0")}` : void 0;
	const asset = {
		id: pid,
		type,
		url: type === "video" && videoUrl ? videoUrl : imageUrl
	};
	const sourceTweetId = firstString$1(record.mid);
	if (sourceTweetId !== void 0) asset.sourceTweetId = sourceTweetId;
	if (imageUrl.length > 0) asset.coverUrl = imageUrl;
	if (videoUrl !== void 0) asset.videoUrl = videoUrl;
	if (createdAt !== void 0) asset.createdAt = createdAt;
	const objectId = firstString$1(record.object_id);
	if (objectId !== void 0) asset.objectId = objectId;
	return asset;
}
/**
* 从视频瀑布的微博条目（`GET /ajax/profile/getWaterFallContent` 的 `data.list[]`）
* 提取视频资产。
*
* 上游视频信息在 `page_info.media_info`：直链优先 `mp4_hd_url` → `stream_url_hd` →
* `stream_url` → `mp4_sd_url`；封面优先 `page_pic` → `big_pic_info.pic_big.url`。
* 非视频条目返回 `undefined`。
*/
function normalizeWaterfallVideo(raw) {
	const record = isRecord$7(raw) ? raw : {};
	const page = isRecord$7(record.page_info) ? record.page_info : void 0;
	const media = page && isRecord$7(page.media_info) ? page.media_info : void 0;
	if (!page || !media) return void 0;
	if (firstString$1(media.media_type, page.object_type) !== "video") return void 0;
	const bigPic = isRecord$7(media.big_pic_info) && isRecord$7(media.big_pic_info.pic_big) ? media.big_pic_info.pic_big : void 0;
	const videoUrl = firstString$1(media.mp4_hd_url, media.stream_url_hd, media.stream_url, media.mp4_sd_url);
	const coverUrl = firstString$1(page.page_pic, bigPic?.url);
	const id = firstString$1(record.mblogid, record.idstr, media.media_id, page.page_id, page.object_id, record.id);
	if (id === void 0) return void 0;
	const asset = {
		id,
		type: "video",
		url: videoUrl ?? coverUrl ?? ""
	};
	if (coverUrl !== void 0) asset.coverUrl = coverUrl;
	if (videoUrl !== void 0) asset.videoUrl = videoUrl;
	const duration = toNumber(media.duration);
	if (duration !== void 0) asset.duration = duration;
	const width = toNumber(bigPic?.width);
	if (width !== void 0) asset.width = width;
	const height = toNumber(bigPic?.height);
	if (height !== void 0) asset.height = height;
	const createdAt = firstString$1(record.created_at);
	if (createdAt !== void 0) asset.createdAt = createdAt;
	const sourceTweetId = firstString$1(record.idstr, record.id);
	if (sourceTweetId !== void 0) asset.sourceTweetId = sourceTweetId;
	const sourceMblogId = firstString$1(record.mblogid);
	if (sourceMblogId !== void 0) asset.sourceMblogId = sourceMblogId;
	const permanentPageUrl = firstString$1(media.h5_url);
	if (permanentPageUrl !== void 0) asset.permanentPageUrl = permanentPageUrl;
	return asset;
}
//#endregion
//#region src/services/archive/phases/media.ts
/** images 阶段：图片墙（since_id 游标）。 */
async function* streamImages(runtime) {
	const imagePageDep = runtime.images;
	if (!imagePageDep) return;
	const { cp, uid, options, maxPages, state } = runtime;
	let cursor = state.imagesCursor;
	let pages = 0;
	const seen = /* @__PURE__ */ new Set();
	while (pages < maxPages) {
		const raw = await runtime.runWithPolicy(() => imagePageDep(uid, cursor === void 0 ? {} : { sinceId: cursor }), {
			stage: "images",
			source: "image",
			page: pages + 1
		}, runtime.imagesErrorPolicy);
		if (!raw) break;
		const rawList = raw.data.list || [];
		if (rawList.length === 0) break;
		const nextCursor = normalizeCursorString(raw.data.since_id);
		for (const rawItem of rawList) {
			const asset = normalizeImageWallItem(rawItem);
			if (!asset.id || seen.has(asset.id)) continue;
			seen.add(asset.id);
			const mblogId = asset.sourceMblogId ?? asset.sourceTweetId ?? asset.id;
			await options.onRaw?.(rawItem, {
				uid,
				source: "image",
				mblogId,
				page: pages + 1
			});
			cp.phase = "images";
			cp.page = void 0;
			cp.lastTimelineMblogId = void 0;
			cp.favoritesPage = void 0;
			delete cp.likesPage;
			delete cp.commentHistoryCursor;
			delete cp.sliceEnd;
			delete cp.slicePage;
			delete cp.sliceWindow;
			delete cp.videosCursor;
			if (cursor !== void 0) cp.imagesCursor = cursor;
			else delete cp.imagesCursor;
			runtime.progress.processed += 1;
			yield runtime.buildMediaItem(rawItem, "image", cp, asset, mblogId);
		}
		pages += 1;
		await runtime.reportProgress({
			source: "images",
			page: pages
		});
		if (nextCursor === void 0 || nextCursor === cursor) break;
		cursor = nextCursor;
		state.imagesCursor = nextCursor;
	}
}
/** videos 阶段：视频瀑布（cursor 游标；条目本身是微博）。 */
async function* streamVideos(runtime) {
	const videoPageDep = runtime.videos;
	if (!videoPageDep) return;
	const { cp, uid, options, maxPages, state } = runtime;
	let cursor = state.videosCursor;
	let pages = 0;
	const seen = /* @__PURE__ */ new Set();
	while (pages < maxPages) {
		const raw = await runtime.runWithPolicy(() => videoPageDep(uid, cursor === void 0 ? {} : { cursor }), {
			stage: "videos",
			source: "video",
			page: pages + 1
		}, runtime.videosErrorPolicy);
		if (!raw) break;
		const rawList = raw.data.list || [];
		if (rawList.length === 0) break;
		const nextCursor = normalizeCursorString(raw.data.next_cursor);
		for (const rawItem of rawList) {
			const asset = normalizeWaterfallVideo(rawItem);
			if (!asset || seen.has(asset.id)) continue;
			seen.add(asset.id);
			const mblogId = rawItem.mblogid;
			await options.onRaw?.(rawItem, {
				uid,
				source: "video",
				mblogId,
				page: pages + 1
			});
			cp.phase = "videos";
			cp.page = void 0;
			cp.lastTimelineMblogId = void 0;
			cp.favoritesPage = void 0;
			delete cp.likesPage;
			delete cp.commentHistoryCursor;
			delete cp.sliceEnd;
			delete cp.slicePage;
			delete cp.sliceWindow;
			delete cp.imagesCursor;
			if (cursor !== void 0) cp.videosCursor = cursor;
			else delete cp.videosCursor;
			const tweet = new Tweet(rawItem);
			const item = runtime.buildItem(rawItem, "video", cp, tweet);
			item.asset = asset;
			runtime.progress.processed += 1;
			yield item;
		}
		pages += 1;
		await runtime.reportProgress({
			source: "videos",
			page: pages
		});
		if (nextCursor === void 0 || nextCursor === cursor) break;
		cursor = nextCursor;
		state.videosCursor = nextCursor;
	}
}
//#endregion
//#region src/services/archive/reposts.ts
/**
* 内联某条微博的转发页（P1-2），转发本身不改变 timeline 游标语义。
*
* 第一页可由调用方预取（与父微博的评论链并行）；页内各条转发的评论
* 也按 `concurrency` 窗口预取，产出顺序不变。
*/
async function* streamReposts(runtime, parent, prefetchedFirstPage) {
	const { uid, cp, maxPages, concurrency, options, progress } = runtime;
	let repostPage = 1;
	let repostPages = 0;
	let previousRepostIds = /* @__PURE__ */ new Set();
	while (repostPages < maxPages) {
		const reposts = repostPage === 1 && prefetchedFirstPage !== void 0 ? await prefetchedFirstPage : await runtime.fetchRepostPage(parent.mblogid, repostPage);
		if (!reposts) break;
		const rawReposts = reposts.data || [];
		const repostList = uniqueByMblogId$1(rawReposts);
		const repostIds = repostList.map((repost) => repost.mblogid);
		if (repostIds.length === 0) break;
		if (isRepeatedPage(repostIds, previousRepostIds)) break;
		for (let offset = 0; offset < repostList.length; offset += concurrency) {
			const chunk = repostList.slice(offset, offset + concurrency);
			const commentsList = chunk.map((repost) => {
				const comments = runtime.fetchItemComments(repost, "repost", repostPage, parent.mblogid);
				comments.catch(() => {});
				return comments;
			});
			try {
				for (let index = 0; index < chunk.length; index++) {
					const repost = chunk[index];
					await options.onRaw?.(repost, {
						uid,
						source: "repost",
						mblogId: repost.mblogid,
						page: repostPage,
						parentMblogId: parent.mblogid
					});
					const tweet = new Tweet(repost);
					const comments = await commentsList[index];
					if (comments.length > 0) tweet.comments = comments;
					progress.processed += 1;
					yield runtime.buildItem(repost, "repost", cp, tweet);
				}
			} finally {
				await Promise.allSettled(commentsList);
			}
		}
		previousRepostIds = new Set(repostIds);
		const total = reposts.total_number ?? 0;
		const perPage = rawReposts.length;
		if (repostPage * perPage >= total || perPage === 0) break;
		repostPage += 1;
		repostPages += 1;
	}
}
//#endregion
//#region src/services/archive/phases/timeline.ts
/**
* timeline 阶段：mymblog（page 游标）→ searchProfile 日期切片。
*
* 两者只差游标字段，统一走 `processTimelinePage`，避免两份逻辑手工同步。
*/
async function* streamTimeline(runtime) {
	const { state, cp, options, uid } = runtime;
	const input = options.checkpoint;
	const searchByDate = runtime.searchByDate;
	const { maxPages, count, concurrency, since, maxSliceItems } = runtime;
	const startedFromBeginning = input?.page === void 0 && input?.lastTimelineMblogId === void 0 && input?.sliceEnd === void 0;
	await runtime.reportProgress({ source: runtime.timelineSource === "search" ? "search" : "mymblog" });
	let oldestTimelineTs;
	let mymblogTotal;
	let mymblogSeen = 0;
	/**
	* 处理一页 timeline 项：滑窗预取 → 逐项产出 → 评论挂载 → 转发流 → 断点推进。
	*/
	async function* processTimelinePage(items, actions, limit, page, pageState, writeCursor) {
		const prepared = /* @__PURE__ */ new Map();
		/** 滑窗预取：当前项开始等待时，后 N-1 项的独立子请求已经在路上。 */
		const prefetch = (index) => {
			const end = Math.min(limit, index + concurrency);
			for (let offset = index; offset < end; offset++) {
				if (actions[offset] !== "emit" || prepared.has(offset)) continue;
				prepared.set(offset, runtime.startTimelineItem(items[offset], page));
			}
		};
		try {
			for (let index = 0; index < items.length; index++) {
				if (index >= limit) {
					state.incrementalReached = true;
					break;
				}
				const item = items[index];
				if (actions[index] === "skip") {
					writeCursor(item.mblogid);
					pageState.lastId = item.mblogid;
					continue;
				}
				await options.onRaw?.(item, {
					uid,
					source: "timeline",
					mblogId: item.mblogid,
					page
				});
				prefetch(index);
				writeCursor(runtime.includeReposts ? pageState.lastId : item.mblogid);
				const task = prepared.get(index);
				const tweet = new Tweet(item);
				const comments = await task.comments;
				if (comments.length > 0) tweet.comments = comments;
				runtime.progress.processed += 1;
				yield runtime.buildItem(item, "timeline", cp, tweet);
				if (runtime.includeReposts) yield* streamReposts(runtime, item, task.firstRepostPage);
				pageState.lastId = item.mblogid;
				state.lastTimelineMblogId = pageState.lastId;
				writeCursor(pageState.lastId);
			}
		} finally {
			await runtime.settlePrepared(prepared);
		}
	}
	if (runtime.timelineSource === "mymblog" && input?.sliceEnd === void 0) {
		let currentPage = state.page ?? 1;
		let pages = 0;
		let previousPageIds = /* @__PURE__ */ new Set();
		while (pages < maxPages) {
			const raw = await runtime.runWithPolicy(() => runtime.deps.tweets.fetchRawUserTimelinePage(uid, currentPage, count), {
				stage: "timeline",
				source: "timeline",
				page: currentPage
			}, "abort");
			if (!raw) break;
			const list = uniqueByMblogId$1(raw.data.list || []);
			const ids = list.map((item) => item.mblogid);
			if (ids.length === 0) break;
			if (isRepeatedPage(ids, previousPageIds)) break;
			const total = parseTotal$4(raw.data.total);
			if (total !== void 0 && total > 0) mymblogTotal = Math.max(mymblogTotal ?? 0, total);
			mymblogSeen += list.length;
			for (const item of list) {
				const ts = parseCreatedAt(item.created_at);
				if (ts !== void 0 && (oldestTimelineTs === void 0 || ts < oldestTimelineTs)) oldestTimelineTs = ts;
			}
			const resumeAt = state.lastTimelineMblogId ? ids.indexOf(state.lastTimelineMblogId) : -1;
			const pending = resumeAt >= 0 ? list.slice(resumeAt + 1) : list;
			const actions = pending.map((item) => runtime.incrementalAction(item));
			const stopAt = actions.indexOf("stop");
			const limit = stopAt >= 0 ? stopAt : pending.length;
			const pageState = { lastId: state.lastTimelineMblogId };
			yield* processTimelinePage(pending, actions, limit, currentPage, pageState, (lastCompletedId) => {
				cp.phase = "timeline";
				cp.page = currentPage;
				cp.favoritesPage = void 0;
				delete cp.sliceEnd;
				delete cp.slicePage;
				delete cp.sliceWindow;
				cp.lastTimelineMblogId = lastCompletedId;
			});
			state.lastTimelineMblogId = pageState.lastId;
			if (state.incrementalReached) break;
			previousPageIds = new Set(ids);
			await runtime.reportProgress({
				source: "mymblog",
				total: mymblogTotal,
				remaining: mymblogTotal !== void 0 ? Math.max(0, mymblogTotal - mymblogSeen) : void 0,
				page: currentPage
			});
			currentPage += 1;
			pages += 1;
		}
		state.page = currentPage;
	}
	if (searchByDate && !state.incrementalReached) {
		const canSlice = runtime.timelineSource === "search" || runtime.includeDateSlices && oldestTimelineTs !== void 0;
		const mymblogLooksComplete = startedFromBeginning && mymblogTotal !== void 0 && mymblogSeen >= mymblogTotal;
		const resumeSliceEnd = input?.sliceEnd;
		let sliceEnd = resumeSliceEnd;
		if (sliceEnd === void 0 && runtime.timelineSource === "search") sliceEnd = options.until ?? Math.floor(Date.now() / 1e3);
		else if (sliceEnd === void 0 && canSlice && oldestTimelineTs !== void 0 && !mymblogLooksComplete) sliceEnd = oldestTimelineTs - 1;
		let sliceWindow = input?.sliceWindow ?? options.sliceWindow ?? 2592e3;
		let slicePage = input?.slicePage;
		let sliceLastId = resumeSliceEnd !== void 0 ? state.lastTimelineMblogId : void 0;
		let pages = 0;
		while (sliceEnd !== void 0 && sliceEnd >= since && pages < maxPages) {
			const sliceStart = Math.max(since, sliceEnd - sliceWindow + 1);
			const fetchSlicePage = (page) => runtime.runWithPolicy(() => searchByDate(uid, {
				page,
				...options.searchQuery === void 0 ? {} : { q: options.searchQuery },
				starttime: sliceStart,
				endtime: sliceEnd
			}), {
				stage: "timeline",
				source: "timeline",
				page
			}, "abort");
			const first = await fetchSlicePage(1);
			if (!first) break;
			const firstList = uniqueByMblogId$1(first.data.list || []);
			let total = parseTotal$4(first.data.total);
			if (firstList.length === 0 && (total === void 0 || total <= 0)) {
				sliceEnd = sliceStart - 1;
				sliceWindow = Math.min(MAX_SLICE_WINDOW, sliceWindow * 2);
				continue;
			}
			if (total !== void 0 && total > maxSliceItems && sliceWindow > 60) {
				sliceWindow = Math.max(60, Math.floor(sliceWindow / 2));
				continue;
			}
			let currentPage = slicePage ?? 1;
			let previousPageIds = /* @__PURE__ */ new Set();
			let previousFirstTs;
			let collected = 0;
			const resumePage = currentPage;
			let currentLastId = sliceLastId;
			let reprimes = 0;
			while (pages < maxPages) {
				const response = currentPage === 1 ? first : await fetchSlicePage(currentPage);
				if (!response) break;
				const list = uniqueByMblogId$1(response.data.list || []);
				const ids = list.map((item) => item.mblogid);
				const firstTs = parseCreatedAt(list[0]?.created_at);
				if (currentPage > 1) {
					const pageTotal = parseTotal$4(response.data.total);
					const totalMoved = total !== void 0 && pageTotal !== void 0 && pageTotal !== total;
					const wentOlderThanWindow = list.some((item) => {
						const itemTs = parseCreatedAt(item.created_at);
						return itemTs !== void 0 && itemTs < sliceStart;
					});
					const emptyWithRemaining = ids.length === 0 && total !== void 0 && collected < total;
					const clobbered = wentOlderThanWindow || totalMoved && ids.length > 0;
					if (clobbered || emptyWithRemaining) {
						if (reprimes < 2) {
							reprimes += 1;
							const primed = await fetchSlicePage(1);
							if (!primed) break;
							const primedTotal = parseTotal$4(primed.data.total);
							if (primedTotal !== void 0) total = primedTotal;
							continue;
						}
						if (clobbered) throw new UnexpectedAPIResponseError("searchProfile pagination returned another date window; the session was clobbered by a concurrent query.", {
							endpoint: "ajax/statuses/searchProfile",
							uid,
							page: currentPage,
							sliceStart,
							sliceEnd,
							expectedTotal: total,
							actualTotal: pageTotal,
							mblogIds: ids.slice(0, 3)
						});
						break;
					}
				}
				if (ids.length === 0) break;
				if (currentPage > 1 && isRepeatedPage(ids, previousPageIds)) break;
				if (currentPage > 1 && previousFirstTs !== void 0 && firstTs !== void 0 && firstTs > previousFirstTs) break;
				if (currentPage > 1) reprimes = 0;
				const resumeAt = currentLastId && currentPage === resumePage ? ids.indexOf(currentLastId) : -1;
				const pending = resumeAt >= 0 ? list.slice(resumeAt + 1) : list;
				const actions = pending.map((item) => runtime.incrementalAction(item));
				const stopAt = actions.indexOf("stop");
				const limit = stopAt >= 0 ? stopAt : pending.length;
				const pageState = { lastId: currentLastId };
				yield* processTimelinePage(pending, actions, limit, currentPage, pageState, (lastCompletedId) => {
					cp.phase = "timeline";
					cp.page = void 0;
					cp.favoritesPage = void 0;
					cp.sliceEnd = sliceEnd;
					cp.slicePage = currentPage;
					cp.sliceWindow = sliceWindow;
					cp.lastTimelineMblogId = lastCompletedId;
				});
				currentLastId = pageState.lastId;
				if (state.incrementalReached) break;
				collected += list.length;
				previousPageIds = new Set(ids);
				previousFirstTs = firstTs ?? previousFirstTs;
				await runtime.reportProgress({
					source: "search",
					total,
					remaining: total !== void 0 ? Math.max(0, total - collected) : void 0,
					page: currentPage
				});
				if (total !== void 0 && total > 0 && collected >= total) break;
				currentPage += 1;
				pages += 1;
			}
			if (state.incrementalReached) break;
			pages += 1;
			sliceEnd = sliceStart - 1;
			slicePage = 1;
			sliceLastId = void 0;
			if (total !== void 0 && total < maxSliceItems / 8) sliceWindow = Math.min(MAX_SLICE_WINDOW, sliceWindow * 2);
			cp.sliceEnd = sliceEnd;
			cp.slicePage = slicePage;
			cp.sliceWindow = sliceWindow;
			cp.lastTimelineMblogId = void 0;
			cp.page = void 0;
			state.sliceEnd = sliceEnd;
			state.slicePage = slicePage;
			state.sliceWindow = sliceWindow;
			state.lastTimelineMblogId = void 0;
		}
		if (sliceEnd !== void 0) state.sliceEnd = sliceEnd;
		state.slicePage = slicePage;
		state.sliceWindow = sliceWindow;
		state.lastTimelineMblogId = void 0;
		state.page = void 0;
	}
}
//#endregion
//#region src/utils/structure.ts
/**
* 结构快照工具（ADR-011）：把可变值替换为类型占位符，只保留响应结构。
*
* 用于 E2E 快照（tests/e2e/*）与 ArchiveService 的上游漂移检测（A7）。
* 规则：对象保留全部 key；数组只保留第一个元素（避免列表长度/内容导致噪声）；
* 原始值按类型归一化为 `<STR>` / `<NUM>` / `<BOOL>` / `null`。
* 这样字段新增/删除、字段类型变化会改变快照，单纯的值变化不会。
*
* 纯函数，不依赖类实例。
*/
function stripVolatileKeys(obj) {
	if (obj === null || obj === void 0) return null;
	if (Array.isArray(obj)) return obj.length > 0 ? [stripVolatileKeys(obj[0])] : [];
	if (typeof obj === "object") {
		const record = obj;
		const out = {};
		for (const [k, v] of Object.entries(record)) out[k] = stripVolatileKeys(v);
		return out;
	}
	if (typeof obj === "string") return "<STR>";
	if (typeof obj === "number") return "<NUM>";
	if (typeof obj === "boolean") return "<BOOL>";
	return obj;
}
//#endregion
//#region src/utils/timeInput.ts
const DATE_ONLY_PATTERN = /^(\d{4})-(\d{1,2})-(\d{1,2})$/;
const COMPACT_DATE_PATTERN = /^(\d{4})(\d{2})(\d{2})$/;
const UNIX_SECONDS_PATTERN = /^\d+$/;
function invalidTimeInput(value, field, reason) {
	return new InvalidConfigError(`Invalid ${field}: ${JSON.stringify(value)}. ${reason}`, {
		field,
		value
	});
}
function toUnixSeconds$1(value, raw, field) {
	if (!Number.isFinite(value) || value < 0) throw invalidTimeInput(raw, field, "Expected unix seconds >= 0 or a date string (YYYY-MM-DD / YYYYMMDD).");
	return Math.floor(value);
}
/** 解析日期字符串；不是日期格式返回 `undefined`，是日期格式但日期不存在返回 `null` */
function parseDateParts(value) {
	const match = DATE_ONLY_PATTERN.exec(value) ?? COMPACT_DATE_PATTERN.exec(value);
	if (!match) return void 0;
	const year = Number(match[1]);
	const month = Number(match[2]);
	const day = Number(match[3]);
	const date = new Date(year, month - 1, day);
	if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) return null;
	return {
		year,
		month,
		day
	};
}
/**
* 把 unix 秒或日期字符串统一换算为 unix 秒。
*
* @param value 数字 / 纯数字字符串（unix 秒），或 `YYYY-MM-DD` / `YYYYMMDD`
* @param options `boundary`（日期取当天起始/结束）与 `field`（错误上下文）
* @throws `InvalidConfigError`（`CONFIG_INVALID`）空串、非法日期、负数 / 非有限数、无法识别的格式
*/
function resolveTimeInput(value, options = {}) {
	const { boundary = "start", field = "time" } = options;
	if (typeof value === "number") return toUnixSeconds$1(value, value, field);
	const raw = value.trim();
	if (!raw) throw invalidTimeInput(value, field, "Expected unix seconds or a date string (YYYY-MM-DD / YYYYMMDD).");
	const parts = parseDateParts(raw);
	if (parts === null) throw invalidTimeInput(value, field, "Date is not a valid calendar date.");
	if (parts) {
		const date = boundary === "end" ? new Date(parts.year, parts.month - 1, parts.day, 23, 59, 59, 999) : new Date(parts.year, parts.month - 1, parts.day, 0, 0, 0, 0);
		return Math.floor(date.getTime() / 1e3);
	}
	if (UNIX_SECONDS_PATTERN.test(raw)) return toUnixSeconds$1(Number(raw), value, field);
	throw invalidTimeInput(value, field, "Expected unix seconds (e.g. 1735689600) or a date string (YYYY-MM-DD / YYYYMMDD).");
}
//#endregion
//#region src/services/archive/runtime.ts
/**
* 归档运行期上下文。
*
* 每个阶段（timeline / likes / …）只依赖这一个对象：它持有依赖、选项、checkpoint
* 与共享的进度/错误策略，阶段函数本身不再触碰 ArchiveService 的私有状态。
*/
var ArchiveRuntime = class {
	uid;
	deps;
	options;
	state;
	cp;
	progress = { processed: 0 };
	traceId;
	maxPages;
	count;
	concurrency;
	maxRetries;
	retryDelayMs;
	includeReposts;
	includeFavorites;
	includeLikes;
	includeCommentHistory;
	includeImages;
	includeVideos;
	includeComments;
	originalOnly;
	timelineSource;
	includeDateSlices;
	since;
	maxSliceItems;
	searchByDate;
	commentsDep;
	likesDep;
	commentHistoryDep;
	imagePageDep;
	videoPageDep;
	incrementalSince;
	stopAtMblogId;
	skipPinned;
	repostErrorPolicy;
	commentsErrorPolicy;
	likesErrorPolicy;
	commentHistoryErrorPolicy;
	imagesErrorPolicy;
	videosErrorPolicy;
	constructor(uid, deps, options, state) {
		this.uid = uid;
		this.deps = deps;
		this.options = options;
		this.state = state;
		this.originalOnly = options.originalOnly ?? false;
		this.includeReposts = (options.includeReposts ?? true) && !this.originalOnly;
		this.includeFavorites = options.includeFavorites ?? true;
		this.includeLikes = options.includeLikes ?? false;
		this.includeCommentHistory = options.includeCommentHistory ?? false;
		this.includeImages = options.includeImages ?? false;
		this.includeVideos = options.includeVideos ?? false;
		this.includeComments = options.includeComments ?? false;
		this.maxPages = options.maxPagesPerPhase ?? Number.POSITIVE_INFINITY;
		this.count = options.count ?? 20;
		this.concurrency = resolveConcurrency(options.concurrency);
		this.timelineSource = options.timelineSource ?? "mymblog";
		this.includeDateSlices = options.includeDateSlices ?? true;
		this.since = options.since ?? WEIBO_EPOCH_SECONDS;
		this.maxSliceItems = options.maxSliceItems ?? 800;
		this.maxRetries = options.maxRetries ?? 1;
		this.retryDelayMs = options.retryDelayMs ?? 0;
		this.repostErrorPolicy = options.repostErrorPolicy ?? "skip";
		this.commentsErrorPolicy = options.commentsErrorPolicy ?? "skip";
		this.likesErrorPolicy = options.likesErrorPolicy ?? "abort";
		this.commentHistoryErrorPolicy = options.commentHistoryErrorPolicy ?? "abort";
		this.imagesErrorPolicy = options.imagesErrorPolicy ?? "abort";
		this.videosErrorPolicy = options.videosErrorPolicy ?? "abort";
		this.stopAtMblogId = options.incremental?.stopAtMblogId;
		this.skipPinned = options.incremental?.skipPinned ?? false;
		this.incrementalSince = options.incremental?.since === void 0 ? void 0 : resolveTimeInput(options.incremental.since, {
			boundary: "start",
			field: "incremental.since"
		});
		this.traceId = `${Date.now()}-archive-${uid}`;
		this.searchByDate = deps.tweets.fetchRawSearchByDate?.bind(deps.tweets);
		this.commentsDep = deps.tweets.fetchRawComments?.bind(deps.tweets);
		this.likesDep = deps.likes?.fetchRawPage.bind(deps.likes);
		this.commentHistoryDep = deps.commentHistory?.fetchRawPage.bind(deps.commentHistory);
		this.imagePageDep = deps.media?.fetchRawImagePage.bind(deps.media);
		this.videoPageDep = deps.media?.fetchRawVideoPage.bind(deps.media);
		this.assertDependencies();
		this.cp = createCheckpoint(uid, state);
		applyPhaseCheckpoint(this.cp, state);
	}
	/** 依赖与选项不匹配时在首次迭代抛出（顺序与历史行为一致）。 */
	assertDependencies() {
		if (this.timelineSource === "search" && !this.searchByDate) throw new InvalidConfigError("ArchiveService timelineSource=\"search\" requires deps.tweets.fetchRawSearchByDate.", { field: "tweets.fetchRawSearchByDate" });
		if (this.includeComments && !this.commentsDep) throw new InvalidConfigError("ArchiveService includeComments=true requires deps.tweets.fetchRawComments.", { field: "tweets.fetchRawComments" });
		if (this.includeLikes && !this.likesDep) throw new InvalidConfigError("ArchiveService includeLikes=true requires deps.likes.fetchRawPage.", { field: "likes.fetchRawPage" });
		if (this.includeCommentHistory && !this.commentHistoryDep) throw new InvalidConfigError("ArchiveService includeCommentHistory=true requires deps.commentHistory.fetchRawPage.", { field: "commentHistory.fetchRawPage" });
		if (this.includeImages && !this.imagePageDep) throw new InvalidConfigError("ArchiveService includeImages=true requires deps.media.fetchRawImagePage.", { field: "media.fetchRawImagePage" });
		if (this.includeVideos && !this.videoPageDep) throw new InvalidConfigError("ArchiveService includeVideos=true requires deps.media.fetchRawVideoPage.", { field: "media.fetchRawVideoPage" });
	}
	get likes() {
		return this.likesDep;
	}
	get commentHistory() {
		return this.commentHistoryDep;
	}
	get images() {
		return this.imagePageDep;
	}
	get videos() {
		return this.videoPageDep;
	}
	async reportProgress(extra) {
		const progress = {
			uid: this.uid,
			phase: this.cp.phase,
			processed: this.progress.processed,
			...extra
		};
		try {
			await this.options.onProgress?.(progress);
		} catch {}
		try {
			await this.deps.telemetry?.emit({
				event_name: "archive_progress",
				timestamp: Date.now(),
				trace_id: this.traceId,
				uid: this.uid,
				phase: this.cp.phase,
				processed: progress.processed,
				total: extra.total,
				remaining: extra.remaining,
				source: extra.source,
				page: extra.page
			});
		} catch {}
	}
	async emitItemError(error, context, action) {
		try {
			await this.deps.telemetry?.emit({
				event_name: "archive_item_error",
				timestamp: Date.now(),
				trace_id: this.traceId,
				uid: this.uid,
				phase: context.phase,
				stage: context.stage,
				source: context.source,
				mblogId: context.mblogId,
				parentMblogId: context.parentMblogId,
				page: context.page,
				action,
				...toErrorTelemetryFields(error)
			});
		} catch {}
	}
	async runWithPolicy(fn, context, fallback) {
		let attempt = 0;
		while (true) try {
			return await fn();
		} catch (error) {
			const fullContext = {
				uid: this.uid,
				phase: this.cp.phase,
				...context
			};
			let requested;
			try {
				requested = await this.options.onItemError?.(error, fullContext) ?? void 0;
			} catch {}
			const action = requested ?? fallback;
			const willRetry = action === "retry" && isRetryableError(error) && attempt < this.maxRetries;
			await this.emitItemError(error, fullContext, willRetry ? "retry" : action);
			if (willRetry) {
				attempt += 1;
				if (this.retryDelayMs > 0) await sleep(this.retryDelayMs);
				continue;
			}
			if (action === "abort" || action === "retry" && fallback === "abort") throw error;
			return;
		}
	}
	/** 拉取一条微博的全部评论页（评论只挂到 timeline / repost 项）。 */
	async fetchComments(mblogId, context) {
		const commentsDep = this.commentsDep;
		if (!commentsDep) return [];
		const out = [];
		const seen = /* @__PURE__ */ new Set();
		let maxId;
		let pages = 0;
		let collected = 0;
		let total;
		const maxCommentPages = this.options.maxCommentPagesPerTweet ?? Number.POSITIVE_INFINITY;
		while (pages < maxCommentPages) {
			const response = await this.runWithPolicy(() => commentsDep(mblogId, {
				count: this.options.commentCount ?? 20,
				maxId,
				uid: this.uid
			}), {
				...context,
				stage: "comments",
				mblogId
			}, this.commentsErrorPolicy);
			if (!response) break;
			const list = response.data || [];
			if (list.length === 0) break;
			for (const rawComment of list) {
				const id = String(rawComment.idstr ?? rawComment.id ?? "");
				if (id) {
					if (seen.has(id)) continue;
					seen.add(id);
				}
				out.push(normalizeComment(rawComment));
			}
			collected += list.length;
			total = response.total_number ?? total;
			const next = typeof response.max_id === "number" ? response.max_id : void 0;
			if (!next || next === maxId) break;
			if (total !== void 0 && collected >= total) break;
			maxId = next;
			pages += 1;
		}
		return out;
	}
	/**
	* 只预取单条微博的评论网络请求；归一化（`new Tweet`）仍由调用方在
	* `onRaw` 之后执行，保证 raw 回调先于归一化的契约。
	*/
	async fetchItemComments(raw, source, page, parentMblogId) {
		if (!this.includeComments || source !== "timeline" && source !== "repost") return [];
		return await this.fetchComments(raw.mblogid, {
			source,
			page,
			parentMblogId
		});
	}
	/** 归一化 + 挂评论（likes / favorites 阶段使用）。 */
	async prepareTweet(raw, source, page, parentMblogId) {
		const tweet = new Tweet(raw);
		const comments = await this.fetchItemComments(raw, source, page, parentMblogId);
		if (comments.length > 0) tweet.comments = comments;
		return tweet;
	}
	fetchRepostPage(parentMblogId, repostPage) {
		return this.runWithPolicy(() => this.deps.tweets.fetchRawReposts(parentMblogId, { page: repostPage }), {
			stage: "reposts",
			source: "repost",
			parentMblogId,
			page: repostPage
		}, this.repostErrorPolicy);
	}
	/**
	* 启动单条 timeline 项的独立子请求：评论链与转发首页互不依赖，一起发。
	*
	* 预取窗口内的任务可能因早停 / 消费端中断而永远不被 await，先挂空 catch
	* 避免 unhandled rejection；调用方在 `finally` 用 `Promise.allSettled` 收敛。
	*/
	startTimelineItem(item, itemPage) {
		const comments = this.fetchItemComments(item, "timeline", itemPage);
		const firstRepostPage = this.includeReposts ? this.fetchRepostPage(item.mblogid, 1) : void 0;
		comments.catch(() => {});
		firstRepostPage?.catch(() => {});
		return {
			comments,
			firstRepostPage
		};
	}
	/** 预取窗口任务收敛，避免提前退出时留下浮动 Promise。 */
	async settlePrepared(prepared) {
		const pending = [];
		for (const task of prepared.values()) {
			pending.push(task.comments);
			if (task.firstRepostPage) pending.push(task.firstRepostPage);
		}
		await Promise.allSettled(pending);
	}
	/** 增量 / 原创过滤：timeline 阶段逐条判断「产出 / 跳过 / 停止」。 */
	incrementalAction(raw) {
		if (this.stopAtMblogId !== void 0 && raw.mblogid === this.stopAtMblogId) return "stop";
		const pinned = isPinnedRaw(raw);
		if (this.incrementalSince !== void 0 && !pinned) {
			const ts = parseCreatedAt(raw.created_at);
			if (ts !== void 0 && ts < this.incrementalSince) return "stop";
		}
		if (pinned && this.skipPinned) return "skip";
		if (this.originalOnly && !isOriginalRaw(raw)) return "skip";
		return "emit";
	}
	/** 构造磁盘条目；checkpoint 使用浅拷贝，避免后续 item 修改已 yield 的快照。 */
	buildItem(raw, source, cp, tweet = new Tweet(raw)) {
		return {
			schemaVersion: 3,
			source,
			mblogId: raw.mblogid,
			tweet,
			schemaDigest: stripVolatileKeys(raw),
			checkpoint: { ...cp }
		};
	}
	/** 构造媒体条目（图片墙没有完整微博，`tweet` 缺省）。 */
	buildMediaItem(raw, source, cp, asset, mblogId) {
		return {
			schemaVersion: 3,
			source,
			...mblogId === void 0 ? {} : { mblogId },
			asset,
			schemaDigest: stripVolatileKeys(raw),
			checkpoint: { ...cp }
		};
	}
	/** 当前阶段：仅供阶段函数读取（写入必须走 `commit`）。 */
	get phase() {
		return this.state.phase;
	}
	/** 把运行状态同步进对外的 checkpoint。 */
	commit() {
		applyPhaseCheckpoint(this.cp, this.state);
	}
};
//#endregion
//#region src/services/public/ArchiveService.ts
/**
* 单账号归档流（A5）：把 timeline（内联转发）+ favorites 串成一条可恢复的 AsyncIterator。
*
* P1-5：mymblog 的 page 游标有上限。翻到底后，如果 `data.total` 表明仍有剩余
* （或 total 不可用），从当前最旧一条微博继续用 `searchProfile` 做日期切片，
* 每片内部再按 page 翻页；单片 `total` 过大时对半缩小窗口，直到安全分页。
*
* 用法（≤20 行镜像单账号）：
* ```ts
* for await (const item of sdk.archive.streamArchive(uid)) {
*   await persist(item.tweet)        // 落盘
*   lastCheckpoint = item.checkpoint // 保存进度，中断后可续传
* }
* ```
*/
var ArchiveService = class {
	deps;
	sessionUidPromise;
	/**
	* @param deps 注入的子服务（`tweets` / `favorites` / `telemetry`）；ArchiveService 只编排、不直接发请求，
	* 因此可用轻量 mock 做离线测试
	*/
	constructor(deps) {
		this.deps = deps;
	}
	/**
	* 单账号归档流：逐条产出 `ArchiveItem`（timeline → 内联转发 → 可选评论 → favorites → done）。
	*
	* 语义要点：
	* - 每个 item 自带 `checkpoint`（浅拷贝快照），中断后把最后一个传给 `options.checkpoint` 即可续跑；
	*   恢复时可能重跑当前页/当前项（重复但不会漏，下游需按 `mblogId` 去重）。
	* - `options.onRaw` 在归一化**之前**逐原始项触发，供下游自行落盘 raw（`ArchiveItem` 不携带 raw）。
	* - `options.onRaw` / `onProgress` / `onItemError` 抛错不会中断归档；`onProgress` 同时发
	*   `archive_progress` Wide Event，单条失败发 `archive_item_error`。
	* - 失败策略：`abort` 抛出、`skip` 跳过继续、`retry` 仅对 `retryable` 结构化错误重试
	*   （最多 `maxRetries` 次，间隔 `retryDelayMs`）；未指定时沿用阶段默认（reposts/comments 为 `skip`，
	*   timeline/favorites 为 `abort`）。
	*
	* 阶段实现见 `services/archive/phases/*`；运行期状态与 checkpoint 收敛见
	* `services/archive/runtime.ts` / `services/archive/checkpoint.ts`。
	*
	* @param uid 归档用户 UID
	* @param options 归档选项，见 `ArchiveStreamOptions`
	* @throws `InvalidConfigError` 选项与注入依赖不匹配（`timelineSource: 'search'` 缺 `fetchRawSearchByDate`、
	* `includeComments: true` 缺 `fetchRawComments`），在首次迭代时抛出
	* @throws 原始错误（当错误策略为 `abort`，或 `retry` 已达上限且阶段默认为 `abort`）
	*/
	async *streamArchive(uid, options = {}) {
		if (this.deps.authMode === "guest") throw new InvalidConfigError("Guest mode cannot run a full archive: anonymous m.weibo.cn lists are first-page only. Provide a signed-in cookie for archive, or use detail / comments / media reads individually.", {
			field: "archive",
			authMode: "guest",
			uid,
			hint: "访客模式只支持公开数据采样，不承诺完整时间线",
			next: "配置登录 Cookie 后重试；或改用 sdk.tweets / sdk.media 等单点能力"
		});
		const state = createRunState(options.checkpoint);
		const runtime = new ArchiveRuntime(uid, this.deps, options, state);
		await this.assertAccountLevelSources([uid], {
			includeFavorites: runtime.includeFavorites,
			includeCommentHistory: runtime.includeCommentHistory
		});
		const enabledPhases = resolveEnabledPhases({
			includeLikes: runtime.includeLikes,
			includeCommentHistory: runtime.includeCommentHistory,
			includeFavorites: runtime.includeFavorites,
			includeImages: runtime.includeImages,
			includeVideos: runtime.includeVideos
		});
		reconcileInitialPhase(state, enabledPhases);
		runtime.commit();
		if (state.phase === "timeline") yield* streamTimeline(runtime);
		if (state.phase === "timeline") {
			advancePhase(state, enabledPhases);
			runtime.commit();
		}
		if (state.phase === "likes") yield* streamLikes(runtime);
		if (state.phase === "likes") {
			advancePhase(state, enabledPhases);
			runtime.commit();
		}
		if (state.phase === "comments") yield* streamCommentHistory(runtime);
		if (state.phase === "comments") {
			advancePhase(state, enabledPhases);
			runtime.commit();
		}
		if (state.phase === "favorites") yield* streamFavorites(runtime);
		if (state.phase === "favorites") {
			advancePhase(state, enabledPhases);
			runtime.commit();
		}
		if (state.phase === "images") yield* streamImages(runtime);
		if (state.phase === "images") {
			advancePhase(state, enabledPhases);
			runtime.commit();
		}
		if (state.phase === "videos") yield* streamVideos(runtime);
		if (state.phase === "videos") {
			advancePhase(state, enabledPhases);
			runtime.commit();
		}
		if (runtime.cp.phase === "done") await runtime.reportProgress({ source: "done" });
	}
	/**
	* 多账号批量归档：按 uid 顺序串行执行 `streamArchive`，逐个产出 `{ uid, item }`。
	*
	* 每个用户独立 checkpoint（通过 `getCheckpoint(uid)` 读取）；单用户失败默认终止整批，
	* 可用 `onUserError` 返回 `'skip'` 跳过该用户、或对可重试错误返回 `'retry'`。
	*
	* @example
	* for await (const { uid, item } of sdk.archive.streamUsersArchive(['111', '222'], {
	*   includeLikes: true,
	*   getCheckpoint: uid => loadCheckpoint(uid),
	* })) {
	*   await persist(uid, item)
	* }
	*/
	async *streamUsersArchive(uids, options = {}) {
		const { getCheckpoint, getIncremental, onUserStart, onUserDone, onUserError, ...streamOptions } = options;
		const maxRetries = streamOptions.maxRetries ?? 1;
		const targets = uids.filter((value) => typeof value === "string" && value.trim() !== "");
		if (this.deps.authMode === "guest") throw new InvalidConfigError("Guest mode cannot run a full archive: anonymous m.weibo.cn lists are first-page only.", {
			field: "archive",
			authMode: "guest",
			uids: targets
		});
		await this.assertAccountLevelSources(targets, {
			includeFavorites: streamOptions.includeFavorites ?? true,
			includeCommentHistory: streamOptions.includeCommentHistory ?? false
		});
		for (const uid of targets) {
			let attempt = 0;
			while (true) try {
				await onUserStart?.(uid);
				let count = 0;
				for await (const item of this.streamArchive(uid, {
					...streamOptions,
					...getIncremental?.(uid) === void 0 ? {} : { incremental: getIncremental(uid) },
					checkpoint: getCheckpoint?.(uid)
				})) {
					count += 1;
					yield {
						uid,
						item
					};
				}
				await onUserDone?.(uid, count);
				break;
			} catch (error) {
				const action = await onUserError?.(uid, error) ?? "abort";
				const retryable = error instanceof WeiboSDKError ? error.retryable : false;
				if (action === "retry" && retryable && attempt < maxRetries) {
					attempt += 1;
					continue;
				}
				if (action === "skip") break;
				throw error;
			}
		}
	}
	/**
	* 账号级数据源守卫。
	*
	* `includeFavorites`（`/ajax/favorites/all_fav` 忽略 uid）与 `includeCommentHistory`
	* （`/ajax/message/myCmt` 没有 uid）只能读取登录账号自身。跨账号归档时静默拼接会把
	* 登录账号的数据写进目标账号的归档，因此在首次迭代前直接报错。
	*
	* `sessionUid` 未注入或无法解析时不做校验（自定义 deps / 未知会话）。
	*/
	async assertAccountLevelSources(uids, flags) {
		if (!flags.includeFavorites && !flags.includeCommentHistory) return;
		if (uids.length === 0) return;
		const sessionUid = await this.resolveSessionUid();
		if (sessionUid === void 0) return;
		const foreignUid = uids.find((uid) => uid !== sessionUid);
		if (foreignUid === void 0) return;
		throw new InvalidConfigError(`Archive account-level sources (includeFavorites / includeCommentHistory) read the signed-in account only (uid ${sessionUid}); refusing to archive uid ${foreignUid}. Disable these options or archive the signed-in account.`, {
			uid: foreignUid,
			sessionUid,
			includeFavorites: flags.includeFavorites,
			includeCommentHistory: flags.includeCommentHistory
		});
	}
	/** 登录 uid 只解析一次（批量归档时避免每个 uid 都请求 `profile/detail`）。 */
	async resolveSessionUid() {
		if (!this.deps.sessionUid) return void 0;
		this.sessionUidPromise ??= this.deps.sessionUid();
		return await this.sessionUidPromise;
	}
};
//#endregion
//#region src/utils/streamRange.ts
/** 翻页上限归一化：缺省 / 非有限数 = 不限；其余取非负整数。 */
function normalizeMaxItems(maxItems) {
	if (maxItems === void 0 || !Number.isFinite(maxItems)) return Number.POSITIVE_INFINITY;
	return Math.max(0, Math.floor(maxItems));
}
/** 条目时间归一化为 unix 秒；无法解析时返回 `undefined`（按「不参与时间过滤」处理）。 */
function toUnixSeconds(value) {
	if (value === void 0) return void 0;
	if (value instanceof Date) {
		const time = value.getTime();
		return Number.isFinite(time) ? Math.floor(time / 1e3) : void 0;
	}
	if (typeof value === "number") return Number.isFinite(value) ? Math.floor(value) : void 0;
	const parsed = Date.parse(value);
	return Number.isFinite(parsed) ? Math.floor(parsed / 1e3) : void 0;
}
/**
* 创建流范围控制器。
*
* @param options `maxItems` / `since` / `until`
* @param getTime 条目时间读取器；提供 `since` / `until` 时必传
* @throws `InvalidConfigError`（`CONFIG_INVALID`）日期非法，或给了日期边界却没有 `getTime`
*/
function createStreamRange(options, getTime) {
	const maxItems = normalizeMaxItems(options.maxItems);
	if ((options.since !== void 0 || options.until !== void 0) && getTime === void 0) throw new InvalidConfigError("since/until require a timestamped stream.", { field: options.since !== void 0 ? "since" : "until" });
	const since = options.since === void 0 ? void 0 : resolveTimeInput(options.since, {
		boundary: "start",
		field: "since"
	});
	const until = options.until === void 0 ? void 0 : resolveTimeInput(options.until, {
		boundary: "end",
		field: "until"
	});
	let count = 0;
	let exhausted = false;
	return {
		get count() {
			return count;
		},
		get full() {
			return count >= maxItems;
		},
		get stopped() {
			return count >= maxItems || exhausted;
		},
		decide(item) {
			if (count >= maxItems) return "stop";
			const time = getTime?.(item);
			const seconds = toUnixSeconds(time);
			if (seconds !== void 0) {
				if (since !== void 0 && seconds < since) {
					exhausted = true;
					return "stop";
				}
				if (until !== void 0 && seconds > until) return "skip";
			}
			count += 1;
			return "take";
		}
	};
}
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/util.js
function getEnumValues(entries) {
	const numericValues = Object.values(entries).filter((v) => typeof v === "number");
	return Object.entries(entries).filter(([k, _]) => numericValues.indexOf(+k) === -1).map(([_, v]) => v);
}
function joinValues(array, separator = "|") {
	return array.map((val) => stringifyPrimitive(val)).join(separator);
}
function jsonStringifyReplacer(_, value) {
	if (typeof value === "bigint") return value.toString();
	return value;
}
function cached(getter) {
	return { get value() {
		{
			const value = getter();
			Object.defineProperty(this, "value", { value });
			return value;
		}
	} };
}
function nullish(input) {
	return input === null || input === void 0;
}
function cleanRegex(source) {
	const start = source.startsWith("^") ? 1 : 0;
	const end = source.endsWith("$") ? source.length - 1 : source.length;
	return source.slice(start, end);
}
function floatSafeRemainder(val, step) {
	const ratio = val / step;
	const roundedRatio = Math.round(ratio);
	const tolerance = 4 * Number.EPSILON * Math.max(Math.abs(ratio), 1);
	if (Math.abs(ratio - roundedRatio) < tolerance) return 0;
	return ratio - roundedRatio;
}
const EVALUATING = /* @__PURE__*/ Symbol("evaluating");
function defineLazy(object, key, getter) {
	let value = void 0;
	Object.defineProperty(object, key, {
		get() {
			if (value === EVALUATING) return;
			if (value === void 0) {
				value = EVALUATING;
				value = getter();
			}
			return value;
		},
		set(v) {
			Object.defineProperty(object, key, { value: v });
		},
		configurable: true
	});
}
function assignProp(target, prop, value) {
	Object.defineProperty(target, prop, {
		value,
		writable: true,
		enumerable: true,
		configurable: true
	});
}
function mergeDefs(...defs) {
	const mergedDescriptors = {};
	for (const def of defs) {
		const descriptors = Object.getOwnPropertyDescriptors(def);
		Object.assign(mergedDescriptors, descriptors);
	}
	return Object.defineProperties({}, mergedDescriptors);
}
function esc(str) {
	return JSON.stringify(str);
}
function slugify(input) {
	return input.toLowerCase().trim().replace(/[^\w\s-]/g, "").replace(/[\s_-]+/g, "-").replace(/^-+|-+$/g, "");
}
const captureStackTrace = "captureStackTrace" in Error ? Error.captureStackTrace : (..._args) => {};
function isObject(data) {
	return typeof data === "object" && data !== null && !Array.isArray(data);
}
const allowsEval = /* @__PURE__*/ cached(() => {
	if (globalConfig.jitless) return false;
	if (typeof navigator !== "undefined" && navigator?.userAgent?.includes("Cloudflare")) return false;
	try {
		new Function("");
		return true;
	} catch (_) {
		return false;
	}
});
function isPlainObject(o) {
	if (isObject(o) === false) return false;
	const ctor = o.constructor;
	if (ctor === void 0) return true;
	if (typeof ctor !== "function") return true;
	const prot = ctor.prototype;
	if (isObject(prot) === false) return false;
	if (Object.prototype.hasOwnProperty.call(prot, "isPrototypeOf") === false) return false;
	return true;
}
function shallowClone(o) {
	if (isPlainObject(o)) return { ...o };
	if (Array.isArray(o)) return [...o];
	if (o instanceof Map) return new Map(o);
	if (o instanceof Set) return new Set(o);
	return o;
}
const propertyKeyTypes = /* @__PURE__*/ new Set([
	"string",
	"number",
	"symbol"
]);
function escapeRegex(str) {
	return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
function clone(inst, def, params) {
	const cl = new inst._zod.constr(def ?? inst._zod.def);
	if (!def || params?.parent) cl._zod.parent = inst;
	return cl;
}
function normalizeParams(_params) {
	const params = _params;
	if (!params) return {};
	if (typeof params === "string") return { error: () => params };
	if (params?.message !== void 0) {
		if (params?.error !== void 0) throw new Error("Cannot specify both `message` and `error` params");
		params.error = params.message;
	}
	delete params.message;
	if (typeof params.error === "string") return {
		...params,
		error: () => params.error
	};
	return params;
}
function stringifyPrimitive(value) {
	if (typeof value === "bigint") return value.toString() + "n";
	if (typeof value === "string") return `"${value}"`;
	return `${value}`;
}
function optionalKeys(shape) {
	return Object.keys(shape).filter((k) => {
		return shape[k]._zod.optin !== void 0 && shape[k]._zod.optout === "optional";
	});
}
const NUMBER_FORMAT_RANGES = /*@__PURE__*/ (() => ({
	safeint: [Number.MIN_SAFE_INTEGER, Number.MAX_SAFE_INTEGER],
	int32: [-2147483648, 2147483647],
	uint32: [0, 4294967295],
	float32: [-34028234663852886e22, 34028234663852886e22],
	float64: [-Number.MAX_VALUE, Number.MAX_VALUE]
}))();
function pick(schema, mask) {
	const currDef = schema._zod.def;
	const checks = currDef.checks;
	if (checks && checks.length > 0) throw new Error(".pick() cannot be used on object schemas containing refinements");
	return clone(schema, mergeDefs(schema._zod.def, {
		get shape() {
			const newShape = {};
			for (const key of Reflect.ownKeys(mask)) {
				if (!Object.prototype.hasOwnProperty.call(currDef.shape, key)) throw new Error(`Unrecognized key: "${String(key)}"`);
				if (!mask[key]) continue;
				assignProp(newShape, key, currDef.shape[key]);
			}
			assignProp(this, "shape", newShape);
			return newShape;
		},
		checks: []
	}));
}
function omit(schema, mask) {
	const currDef = schema._zod.def;
	const checks = currDef.checks;
	if (checks && checks.length > 0) throw new Error(".omit() cannot be used on object schemas containing refinements");
	return clone(schema, mergeDefs(schema._zod.def, {
		get shape() {
			const newShape = { ...schema._zod.def.shape };
			for (const key of Reflect.ownKeys(mask)) {
				if (!Object.prototype.hasOwnProperty.call(currDef.shape, key)) throw new Error(`Unrecognized key: "${String(key)}"`);
				if (!mask[key]) continue;
				delete newShape[key];
			}
			assignProp(this, "shape", newShape);
			return newShape;
		},
		checks: []
	}));
}
function extend(schema, shape) {
	if (!isPlainObject(shape)) throw new Error("Invalid input to extend: expected a plain object");
	const checks = schema._zod.def.checks;
	if (checks && checks.length > 0) {
		const existingShape = schema._zod.def.shape;
		for (const key of Reflect.ownKeys(shape)) if (Object.getOwnPropertyDescriptor(existingShape, key) !== void 0) throw new Error("Cannot overwrite keys on object schemas containing refinements. Use `.safeExtend()` instead.");
	}
	return clone(schema, mergeDefs(schema._zod.def, { get shape() {
		const _shape = {
			...schema._zod.def.shape,
			...shape
		};
		assignProp(this, "shape", _shape);
		return _shape;
	} }));
}
function safeExtend(schema, shape) {
	if (!isPlainObject(shape)) throw new Error("Invalid input to safeExtend: expected a plain object");
	return clone(schema, mergeDefs(schema._zod.def, { get shape() {
		const _shape = {
			...schema._zod.def.shape,
			...shape
		};
		assignProp(this, "shape", _shape);
		return _shape;
	} }));
}
function merge(a, b) {
	if (!b?._zod?.def) throw new Error("Invalid input to merge: expected an object schema. To merge a plain shape, use `.extend()`.");
	if (a._zod.def.checks?.length) throw new Error(".merge() cannot be used on object schemas containing refinements. Use .safeExtend() instead.");
	return clone(a, mergeDefs(a._zod.def, {
		get shape() {
			const _shape = {
				...a._zod.def.shape,
				...b._zod.def.shape
			};
			assignProp(this, "shape", _shape);
			return _shape;
		},
		get catchall() {
			return b._zod.def.catchall;
		},
		checks: b._zod.def.checks ?? []
	}));
}
function partial(Class, schema, mask, name = "partial") {
	const checks = schema._zod.def.checks;
	if (checks && checks.length > 0) throw new Error(`.${name}() cannot be used on object schemas containing refinements`);
	return clone(schema, mergeDefs(schema._zod.def, {
		get shape() {
			const oldShape = schema._zod.def.shape;
			const shape = { ...oldShape };
			if (mask) for (const key of Reflect.ownKeys(mask)) {
				if (!Object.prototype.hasOwnProperty.call(oldShape, key)) throw new Error(`Unrecognized key: "${String(key)}"`);
				if (!mask[key]) continue;
				shape[key] = Class ? new Class({
					type: "optional",
					innerType: oldShape[key]
				}) : oldShape[key];
			}
			else for (const key of Reflect.ownKeys(oldShape)) shape[key] = Class ? new Class({
				type: "optional",
				innerType: oldShape[key]
			}) : oldShape[key];
			assignProp(this, "shape", shape);
			return shape;
		},
		checks: []
	}));
}
function required(Class, schema, mask) {
	return clone(schema, mergeDefs(schema._zod.def, { get shape() {
		const oldShape = schema._zod.def.shape;
		const shape = { ...oldShape };
		if (mask) for (const key of Reflect.ownKeys(mask)) {
			if (!Object.prototype.hasOwnProperty.call(shape, key)) throw new Error(`Unrecognized key: "${String(key)}"`);
			if (!mask[key]) continue;
			shape[key] = new Class({
				type: "nonoptional",
				innerType: oldShape[key]
			});
		}
		else for (const key of Reflect.ownKeys(oldShape)) shape[key] = new Class({
			type: "nonoptional",
			innerType: oldShape[key]
		});
		assignProp(this, "shape", shape);
		return shape;
	} }));
}
function aborted(x, startIndex = 0) {
	if (x.aborted === true) return true;
	for (let i = startIndex; i < x.issues.length; i++) if (x.issues[i]?.continue !== true) return true;
	return false;
}
function explicitlyAborted(x, startIndex = 0) {
	if (x.aborted === true) return true;
	for (let i = startIndex; i < x.issues.length; i++) if (x.issues[i]?.continue === false) return true;
	return false;
}
function prefixIssues(path, issues) {
	return issues.map((iss) => {
		var _a;
		(_a = iss).path ?? (_a.path = []);
		iss.path.unshift(path);
		return iss;
	});
}
function unwrapMessage(message) {
	return typeof message === "string" ? message : message?.message;
}
function attachSchema(issues, start, inst) {
	var _a;
	for (let i = start; i < issues.length; i++) (_a = issues[i]).schema ?? (_a.schema = inst);
}
function finalizeIssue(iss, ctx, config) {
	var _a;
	const traits = iss.inst?._zod?.traits;
	if (traits?.has("$ZodType")) {
		if (traits.has("$ZodCheck")) (_a = iss).schema ?? (_a.schema = iss.inst);
		else iss.schema = iss.inst;
	}
	const schemaError = iss.schema !== iss.inst ? iss.schema?._zod.def?.error : void 0;
	const message = iss.message ? iss.message : unwrapMessage(iss.inst?._zod.def?.error?.(iss)) ?? unwrapMessage(schemaError?.(iss)) ?? unwrapMessage(ctx?.error?.(iss)) ?? unwrapMessage(config.customError?.(iss)) ?? unwrapMessage(config.localeError?.(iss)) ?? "Invalid input";
	const { inst: _inst, schema: _schema, continue: _continue, input: _input, ...rest } = iss;
	rest.path ?? (rest.path = []);
	rest.message = message;
	if (ctx?.reportInput) rest.input = _input;
	return rest;
}
const highSurrogate = /[\uD800-\uDBFF]/;
function codePointLength(str) {
	const units = str.length;
	if (!highSurrogate.test(str)) return units;
	let count = units;
	for (let i = 0; i < units - 1; i++) if ((str.charCodeAt(i) & 64512) === 55296 && (str.charCodeAt(i + 1) & 64512) === 56320) {
		count--;
		i++;
	}
	return count;
}
function getLengthableOrigin(input) {
	if (Array.isArray(input)) return "array";
	if (typeof input === "string") return "string";
	return "unknown";
}
function parsedType(data) {
	const t = typeof data;
	switch (t) {
		case "number": return Number.isNaN(data) ? "nan" : "number";
		case "object": {
			if (data === null) return "null";
			if (Array.isArray(data)) return "array";
			const obj = data;
			if (obj && Object.getPrototypeOf(obj) !== Object.prototype && "constructor" in obj && obj.constructor) return obj.constructor.name;
		}
	}
	return t;
}
function issue(...args) {
	const [iss, input, inst] = args;
	if (typeof iss === "string") return {
		message: iss,
		code: "custom",
		input,
		inst
	};
	return { ...iss };
}
/**
* Installs a trait's members on its prototype. Each value builds that member for the instance on first read; the built value shadows the accessor as an own property, so a detached `const { parse } = schema` keeps working.
*
* Call this from a `proto` initializer, which runs once per prototype — never per instance.
*/
function members(proto, table) {
	for (const key in table) {
		const desc = Object.getOwnPropertyDescriptor(table, key);
		if (desc.get) Object.defineProperty(proto, key, {
			...desc,
			enumerable: false
		});
		else defineBound(proto, key, desc.value);
	}
}
/** Shadows a prototype member with an own value, so a getter that builds from the instance runs once. */
function own(inst, key, value, enumerable = true) {
	Object.defineProperty(inst, key, {
		configurable: true,
		writable: true,
		enumerable,
		value
	});
	return value;
}
/** Like {@link own}, for a member that was never an own data property and has to stay out of `Object.keys`. */
function hide(inst, key, value) {
	return own(inst, key, value, false);
}
function defineBound(proto, key, fn) {
	Object.defineProperty(proto, key, {
		configurable: true,
		get() {
			return this == null ? fn : own(this, key, fn.bind(this));
		},
		set(value) {
			own(this, key, value);
		}
	});
}
/** Returns the prototype to install on, or `undefined` if this group is already installed on it. */
function claim(inst, sentinel) {
	const proto = Object.getPrototypeOf(inst);
	return sentinel in proto ? void 0 : proto;
}
let installing;
let broke = false;
const breaker = {
	configurable: true,
	get() {
		broke = true;
	}
};
/**
* Installs a lazily-derived internal on the `_zod` prototype of `inst`'s
* constructor, computed from the internals object itself and cached there on
* first read. One accessor per constructor rather than one per instance.
*/
function defineLazyInternal(inst, key, compute) {
	const proto = Object.getPrototypeOf(inst._zod);
	if (key in proto && installing !== inst._zod) {
		installing = void 0;
		return;
	}
	installing = inst._zod;
	Object.defineProperty(proto, key, {
		configurable: true,
		get() {
			Object.defineProperty(this, key, breaker);
			const outer = broke;
			broke = false;
			try {
				const value = compute(this);
				if (broke) delete this[key];
				else Object.defineProperty(this, key, {
					configurable: true,
					writable: true,
					value
				});
				broke = broke || outer;
				return value;
			} catch (err) {
				delete this[key];
				broke = broke || outer;
				throw err;
			}
		},
		set(value) {
			Object.defineProperty(this, key, {
				configurable: true,
				writable: true,
				value
			});
		}
	});
}
/**
* Installs `key` on `inst`'s prototype, computed by `make` on first read and cached there as an own
* data property. One accessor per constructor rather than one per instance, because an own accessor
* puts every instance after the first into v8 dictionary mode. The key doubles as the sentinel.
*/
function installLazyProp(inst, key, make, enumerable) {
	const proto = claim(inst, key);
	if (!proto) return;
	Object.defineProperty(proto, key, {
		configurable: true,
		get() {
			const desc = {
				configurable: true,
				writable: true,
				enumerable,
				value: void 0
			};
			Object.defineProperty(this, key, desc);
			desc.value = make(this);
			Object.defineProperty(this, key, desc);
			return desc.value;
		},
		set(value) {
			Object.defineProperty(this, key, {
				configurable: true,
				writable: true,
				enumerable,
				value
			});
		}
	});
}
/** Marks the thunk `_catch` synthesises for a constant catch value. `Function.length` cannot tell that thunk from a user callback — rest and defaulted parameters both report arity 0 — and a user callback reads `ctx.error`, whose issues only finalize correctly against the caller's per-parse error map. Provenance can say what arity cannot. A plain string key rather than `Symbol.for`, whose call at module scope no bundler can prove pure — the same shape that anchored `urlCanParse` into every build. */
const CONSTANT_CATCH = "~constantCatch";
/** Wraps a constant catch value in a thunk tagged with {@link CONSTANT_CATCH}. */
function constantCatch(value) {
	const fn = () => value;
	fn[CONSTANT_CATCH] = true;
	return fn;
}
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/core.js
var _a$1;
const _zodDesc$1 = {
	value: void 0,
	enumerable: false
};
let _E = "captureStackTrace" in Error ? Error : null;
function newError(Definition) {
	const E = _E;
	if (E) {
		const saved = E.stackTraceLimit;
		if (typeof saved === "number") {
			try {
				E.stackTraceLimit = 0;
			} catch {
				_E = null;
				return new Definition();
			}
			try {
				return new Definition();
			} finally {
				E.stackTraceLimit = saved;
			}
		}
	}
	return new Definition();
}
function $constructor(name, initializer, proto, params) {
	const zodProto = {};
	function Internals(def) {
		this.def = def;
		this.constr = _;
		this.traits = /* @__PURE__ */ new Set();
	}
	Internals.prototype = zodProto;
	const protoMembers = proto;
	const initialized = protoMembers && /* @__PURE__ */ new WeakSet();
	function init(inst, def) {
		if (!inst._zod) {
			_zodDesc$1.value = new Internals(def);
			try {
				Object.defineProperty(inst, "_zod", _zodDesc$1);
			} finally {
				_zodDesc$1.value = void 0;
			}
		}
		if (inst._zod.traits.has(name)) return;
		inst._zod.traits.add(name);
		initializer(inst, def);
		if (initialized) {
			const own = Object.getPrototypeOf(inst);
			const ctorProto = inst._zod.constr.prototype;
			let up = own;
			while (up && up !== ctorProto) up = Object.getPrototypeOf(up);
			const target = up ?? own;
			if (!initialized.has(target)) {
				initialized.add(target);
				members(target, protoMembers);
			}
		}
		const proto = _.prototype;
		for (const k in proto) {
			if (!Object.prototype.hasOwnProperty.call(proto, k)) continue;
			if (!(k in inst)) inst[k] = proto[k].bind(inst);
		}
	}
	const Parent = params?.Parent ?? Object;
	class Definition extends Parent {}
	Object.defineProperty(Definition, "name", { value: name });
	function _(def) {
		const inst = params?.Parent ? newError(Definition) : this;
		init(inst, def);
		const deferred = inst._zod.deferred;
		if (deferred) {
			for (const fn of deferred) fn();
			inst._zod.deferred = void 0;
		}
		const pp = globalThis.__zod_globalConfig?.postProcessor;
		if (pp) pp(inst);
		return inst;
	}
	Object.defineProperty(_, "init", { value: init });
	Object.defineProperty(_, Symbol.hasInstance, { value: (inst) => {
		if (params?.Parent && inst instanceof params.Parent) return true;
		return inst?._zod?.traits?.has(name);
	} });
	Object.defineProperty(_, "name", { value: name });
	return _;
}
var $ZodAsyncError = class extends Error {
	constructor() {
		super(`Encountered Promise during synchronous parse. Use .parseAsync() instead.`);
	}
};
var $ZodEncodeError = class extends Error {
	constructor(name) {
		super(`Encountered unidirectional transform during encode: ${name}`);
		this.name = "ZodEncodeError";
	}
};
(_a$1 = globalThis).__zod_globalConfig ?? (_a$1.__zod_globalConfig = {});
const globalConfig = globalThis.__zod_globalConfig;
function config(newConfig) {
	if (newConfig) Object.assign(globalConfig, newConfig);
	return globalConfig;
}
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/errors.js
function _getMessage() {
	const internals = this._zod;
	internals.message ?? (internals.message = JSON.stringify(internals.def, jsonStringifyReplacer, 2));
	return internals.message;
}
function _setMessage(value) {
	this._zod.message = value;
}
const _messageDesc = {
	get: _getMessage,
	set: _setMessage,
	enumerable: true,
	configurable: true
};
const _zodDesc = {
	value: void 0,
	enumerable: false
};
const _issuesDesc = {
	value: void 0,
	enumerable: false
};
const _installedToString = /* @__PURE__ */ new WeakSet([Object.prototype, Error.prototype]);
const initializer$1 = (inst, def) => {
	inst.name = "$ZodError";
	_zodDesc.value = inst._zod;
	Object.defineProperty(inst, "_zod", _zodDesc);
	_issuesDesc.value = def;
	Object.defineProperty(inst, "issues", _issuesDesc);
	_zodDesc.value = void 0;
	_issuesDesc.value = void 0;
	Object.defineProperty(inst, "message", _messageDesc);
	const proto = Object.getPrototypeOf(inst);
	if (!_installedToString.has(proto)) {
		_installedToString.add(proto);
		Object.defineProperty(proto, "toString", {
			configurable: true,
			enumerable: false,
			get() {
				const value = () => this.message;
				Object.defineProperty(this, "toString", {
					value,
					configurable: true,
					writable: true
				});
				return value;
			},
			set(value) {
				Object.defineProperty(this, "toString", {
					value,
					configurable: true,
					writable: true
				});
			}
		});
	}
};
const $ZodError = $constructor("$ZodError", initializer$1);
const $ZodRealError = $constructor("$ZodError", initializer$1, void 0, { Parent: Error });
/** Get-or-create `obj[key]` as an own data property. A path segment naming an inherited member
* ("toString", "constructor") would otherwise read through to the prototype, and assigning
* "__proto__" would hit the setter instead of creating a key. */
function node(obj, key, make) {
	if (!Object.prototype.hasOwnProperty.call(obj, key)) {
		if (key === "__proto__") Object.defineProperty(obj, key, {
			value: make(),
			writable: true,
			enumerable: true,
			configurable: true
		});
		else obj[key] = make();
	}
	return obj[key];
}
function flattenError(error, mapper = (issue) => issue.message) {
	const fieldErrors = {};
	const formErrors = [];
	for (const sub of error.issues) if (sub.path.length > 0) node(fieldErrors, sub.path[0], () => []).push(mapper(sub));
	else formErrors.push(mapper(sub));
	return {
		formErrors,
		fieldErrors
	};
}
function formatError(error, mapper = (issue) => issue.message) {
	const fieldErrors = { _errors: [] };
	const processError = (error, path = []) => {
		for (const issue of error.issues) if (issue.code === "invalid_union" && issue.errors.length) issue.errors.map((issues) => processError({ issues }, [...path, ...issue.path]));
		else if (issue.code === "invalid_key") processError({ issues: issue.issues }, [...path, ...issue.path]);
		else if (issue.code === "invalid_element") processError({ issues: issue.issues }, [...path, ...issue.path]);
		else {
			const fullpath = [...path, ...issue.path];
			if (fullpath.length === 0) fieldErrors._errors.push(mapper(issue));
			else {
				let curr = fieldErrors;
				let i = 0;
				while (i < fullpath.length) {
					const el = fullpath[i];
					const terminal = i === fullpath.length - 1;
					if (el === "_errors") {
						if (terminal) curr._errors.push(mapper(issue));
						i++;
						continue;
					}
					if (!Object.prototype.hasOwnProperty.call(curr, el)) Object.defineProperty(curr, el, {
						value: { _errors: [] },
						enumerable: true,
						writable: true,
						configurable: true
					});
					const node = curr[el];
					if (terminal) node._errors.push(mapper(issue));
					curr = node;
					i++;
				}
			}
		}
	};
	processError(error);
	return fieldErrors;
}
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/parse.js
function finalizeParams(callee, params) {
	return {
		callee: params?.callee ?? callee,
		Err: params?.Err
	};
}
const _parse = (_Err) => {
	const fn = (schema, value, _ctx, _params) => {
		const ctx = _ctx ? {
			..._ctx,
			async: false
		} : { async: false };
		const result = schema._zod.run({
			value,
			issues: []
		}, ctx);
		if (result instanceof Promise) throw new $ZodAsyncError();
		if (result.issues.length) {
			const e = new ((_params?.Err) ?? _Err)(result.issues.map((iss) => finalizeIssue(iss, ctx, config())));
			captureStackTrace(e, _params?.callee ?? fn);
			throw e;
		}
		return result.value;
	};
	return fn;
};
const _parseAsync = (_Err) => {
	const fn = async (schema, value, _ctx, params) => {
		const ctx = _ctx ? {
			..._ctx,
			async: true
		} : { async: true };
		let result = schema._zod.run({
			value,
			issues: []
		}, ctx);
		if (result instanceof Promise) result = await result;
		if (result.issues.length) {
			const e = new ((params?.Err) ?? _Err)(result.issues.map((iss) => finalizeIssue(iss, ctx, config())));
			captureStackTrace(e, params?.callee ?? fn);
			throw e;
		}
		return result.value;
	};
	return fn;
};
const _safeParse = (_Err) => (schema, value, _ctx) => {
	const ctx = _ctx ? {
		..._ctx,
		async: false
	} : { async: false };
	const result = schema._zod.run({
		value,
		issues: []
	}, ctx);
	if (result instanceof Promise) throw new $ZodAsyncError();
	return result.issues.length ? {
		success: false,
		error: new (_Err ?? $ZodError)(result.issues.map((iss) => finalizeIssue(iss, ctx, config())))
	} : {
		success: true,
		data: result.value
	};
};
const safeParse$1 = /* @__PURE__*/ _safeParse($ZodRealError);
const _safeParseAsync = (_Err) => async (schema, value, _ctx) => {
	const ctx = _ctx ? {
		..._ctx,
		async: true
	} : { async: true };
	let result = schema._zod.run({
		value,
		issues: []
	}, ctx);
	if (result instanceof Promise) result = await result;
	return result.issues.length ? {
		success: false,
		error: new _Err(result.issues.map((iss) => finalizeIssue(iss, ctx, config())))
	} : {
		success: true,
		data: result.value
	};
};
const safeParseAsync$1 = /* @__PURE__*/ _safeParseAsync($ZodRealError);
const _encode = (_Err) => {
	const parse = _parse(_Err);
	const fn = (schema, value, _ctx, _params) => {
		const ctx = _ctx ? {
			..._ctx,
			direction: "backward"
		} : { direction: "backward" };
		return parse(schema, value, ctx, finalizeParams(fn, _params));
	};
	return fn;
};
const _decode = (_Err) => {
	const parse = _parse(_Err);
	const fn = (schema, value, _ctx, _params) => {
		return parse(schema, value, _ctx, finalizeParams(fn, _params));
	};
	return fn;
};
const _encodeAsync = (_Err) => {
	const parseAsync = _parseAsync(_Err);
	const fn = async (schema, value, _ctx, _params) => {
		const ctx = _ctx ? {
			..._ctx,
			direction: "backward"
		} : { direction: "backward" };
		return await parseAsync(schema, value, ctx, finalizeParams(fn, _params));
	};
	return fn;
};
const _decodeAsync = (_Err) => {
	const parseAsync = _parseAsync(_Err);
	const fn = async (schema, value, _ctx, _params) => {
		return await parseAsync(schema, value, _ctx, finalizeParams(fn, _params));
	};
	return fn;
};
const _safeEncode = (_Err) => (schema, value, _ctx) => {
	const ctx = _ctx ? {
		..._ctx,
		direction: "backward"
	} : { direction: "backward" };
	return _safeParse(_Err)(schema, value, ctx);
};
const _safeDecode = (_Err) => (schema, value, _ctx) => {
	return _safeParse(_Err)(schema, value, _ctx);
};
const _safeEncodeAsync = (_Err) => async (schema, value, _ctx) => {
	const ctx = _ctx ? {
		..._ctx,
		direction: "backward"
	} : { direction: "backward" };
	return _safeParseAsync(_Err)(schema, value, ctx);
};
const _safeDecodeAsync = (_Err) => async (schema, value, _ctx) => {
	return _safeParseAsync(_Err)(schema, value, _ctx);
};
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/regexes.js
/**
* @deprecated CUID v1 is deprecated by its authors due to information leakage
* (timestamps embedded in the id). Use {@link cuid2} instead.
* See https://github.com/paralleldrive/cuid.
*/
const cuid = /^[cC][0-9a-z]{6,}$/;
const cuid2 = /^[0-9a-z]+$/;
const ulid = /^[0-7][0-9A-HJKMNP-TV-Za-hjkmnp-tv-z]{25}$/;
const xid = /^[0-9a-vA-V]{20}$/;
const ksuid = /^[A-Za-z0-9]{27}$/;
const nanoid = /^[a-zA-Z0-9_-]{21}$/;
function nanoidOfLength(length) {
	return new RegExp(`^[a-zA-Z0-9_-]{${length}}$`);
}
/** ISO 8601-1 duration regex. Does not support the 8601-2 extensions like negative durations or fractional/negative components. */
const duration = /^P(?:(\d+W)|(?!.*W)(?=\d|T\d)(\d+Y)?(\d+M)?(\d+D)?(T(?=\d)(\d+H)?(\d+M)?(\d+([.,]\d+)?S)?)?)$/;
/** A regex for any UUID-like identifier: 8-4-4-4-12 hex pattern */
const guid = /^([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})$/;
/** Returns a regex for validating an RFC 9562/4122 UUID.
*
* @param version Optionally specify a version 1-8. If no version is specified, all versions are supported. */
const uuid = (version) => {
	if (!version) return /^([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}|00000000-0000-0000-0000-000000000000|ffffffff-ffff-ffff-ffff-ffffffffffff)$/;
	return new RegExp(`^([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-${version}[0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12})$`);
};
/** Practical email validation */
const email = /^(?!\.)(?!.*\.\.)([A-Za-z0-9_'+\-\.]*)[A-Za-z0-9_+-]@([A-Za-z0-9][A-Za-z0-9\-]*\.)+[A-Za-z]{2,}$/;
const _emoji$1 = `^[\\p{Extended_Pictographic}\\p{Emoji_Component}]+$`;
function emoji() {
	return new RegExp(_emoji$1, "u");
}
const ipv4 = /^(?:(?:25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9][0-9]|[0-9])\.){3}(?:25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9][0-9]|[0-9])$/;
const ipv6 = /^(([0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}|([0-9a-fA-F]{1,4}:){1,7}:|([0-9a-fA-F]{1,4}:){1,6}:[0-9a-fA-F]{1,4}|([0-9a-fA-F]{1,4}:){1,5}(:[0-9a-fA-F]{1,4}){1,2}|([0-9a-fA-F]{1,4}:){1,4}(:[0-9a-fA-F]{1,4}){1,3}|([0-9a-fA-F]{1,4}:){1,3}(:[0-9a-fA-F]{1,4}){1,4}|([0-9a-fA-F]{1,4}:){1,2}(:[0-9a-fA-F]{1,4}){1,5}|[0-9a-fA-F]{1,4}:((:[0-9a-fA-F]{1,4}){1,6})|:((:[0-9a-fA-F]{1,4}){1,7}|:))$/;
const cidrv4 = /^((25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9][0-9]|[0-9])\.){3}(25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9][0-9]|[0-9])\/([0-9]|[1-2][0-9]|3[0-2])$/;
const cidrv6 = /^(([0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}|([0-9a-fA-F]{1,4}:){1,7}:|([0-9a-fA-F]{1,4}:){1,6}:[0-9a-fA-F]{1,4}|([0-9a-fA-F]{1,4}:){1,5}(:[0-9a-fA-F]{1,4}){1,2}|([0-9a-fA-F]{1,4}:){1,4}(:[0-9a-fA-F]{1,4}){1,3}|([0-9a-fA-F]{1,4}:){1,3}(:[0-9a-fA-F]{1,4}){1,4}|([0-9a-fA-F]{1,4}:){1,2}(:[0-9a-fA-F]{1,4}){1,5}|[0-9a-fA-F]{1,4}:((:[0-9a-fA-F]{1,4}){1,6})|:((:[0-9a-fA-F]{1,4}){1,7}|:))\/(12[0-8]|1[01][0-9]|[1-9]?[0-9])$/;
const base64 = /^$|^(?:[0-9a-zA-Z+/]{4})*(?:(?:[0-9a-zA-Z+/]{2}==)|(?:[0-9a-zA-Z+/]{3}=))?$/;
const base64url = /^[A-Za-z0-9_-]*$/;
const httpProtocol = /^https?$/;
const e164 = /^\+[1-9]\d{6,14}$/;
const dateSource = `(?:(?:\\d\\d[2468][048]|\\d\\d[13579][26]|\\d\\d0[48]|[02468][048]00|[13579][26]00)-02-29|\\d{4}-(?:(?:0[13578]|1[02])-(?:0[1-9]|[12]\\d|3[01])|(?:0[469]|11)-(?:0[1-9]|[12]\\d|30)|(?:02)-(?:0[1-9]|1\\d|2[0-8])))`;
/** Anchors a pattern source. The interpolation lives here rather than at the call site because
* esbuild will not drop a `@__PURE__` call whose own argument interpolates a variable, but it
* will drop `anchor(dateSource)`. Keeping it inline pinned `date` into every bundle. */
function anchor(source) {
	return new RegExp(`^${source}$`);
}
const date = /*@__PURE__*/ anchor(dateSource);
function timeSource(args) {
	const hhmm = `(?:[01]\\d|2[0-3]):[0-5]\\d`;
	return typeof args.precision === "number" ? args.precision === -1 ? `${hhmm}` : args.precision === 0 ? `${hhmm}:[0-5]\\d` : `${hhmm}:[0-5]\\d\\.\\d{${args.precision}}` : args.seconds ? `${hhmm}:[0-5]\\d(?:\\.\\d+)?` : `${hhmm}(?::[0-5]\\d(?:\\.\\d+)?)?`;
}
function time(args) {
	return new RegExp(`^${timeSource(args)}$`);
}
function datetime(args) {
	const opts = ["Z"];
	if (args.offset) opts.push(`([+-](?:[01]\\d|2[0-3]):[0-5]\\d)`);
	const qualified = `${timeSource({
		precision: args.precision,
		seconds: true
	})}(?:${opts.join("|")})`;
	const timeRegex = args.local ? `${qualified}|${timeSource({ precision: args.precision })}` : qualified;
	return new RegExp(`^${dateSource}T(?:${timeRegex})$`);
}
const string$1 = (params) => {
	const regex = params ? `[\\s\\S]{${params?.minimum ?? 0},${params?.maximum ?? ""}}` : `[\\s\\S]*`;
	return new RegExp(`^${regex}$`);
};
const integer = /^-?\d+$/;
const number$1 = /^-?\d+(?:\.\d+)?$/;
const boolean$1 = /^(?:true|false)$/i;
const _null$2 = /^null$/i;
const lowercase = /^[^A-Z]*$/;
const uppercase = /^[^a-z]*$/;
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/checks.js
const $ZodCheck = /*@__PURE__*/ $constructor("$ZodCheck", (inst, def) => {
	var _a;
	inst._zod ?? (inst._zod = {});
	inst._zod.def = def;
	(_a = inst._zod).onattach ?? (_a.onattach = []);
});
/** Default `when` for length-based checks: run only on non-nullish values with a `length`. */
const _whenHasLength = (payload) => {
	const val = payload.value;
	return !nullish(val) && val.length !== void 0;
};
const numericOriginMap = {
	number: "number",
	bigint: "bigint",
	object: "date"
};
const $ZodCheckLessThan = /*@__PURE__*/ $constructor("$ZodCheckLessThan", (inst, def) => {
	$ZodCheck.init(inst, def);
	const origin = numericOriginMap[typeof def.value];
	inst._zod.onattach.push((inst) => {
		const bag = inst._zod.bag;
		const curr = (def.inclusive ? bag.maximum : bag.exclusiveMaximum) ?? Number.POSITIVE_INFINITY;
		if (def.value < curr) {
			if (def.inclusive) bag.maximum = def.value;
			else bag.exclusiveMaximum = def.value;
		}
	});
	inst._zod.check = (payload) => {
		if (def.inclusive ? payload.value <= def.value : payload.value < def.value) return;
		payload.issues.push({
			origin: numericOriginMap[typeof payload.value] ?? origin,
			code: "too_big",
			maximum: typeof def.value === "object" ? def.value.getTime() : def.value,
			input: payload.value,
			inclusive: def.inclusive,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCheckGreaterThan = /*@__PURE__*/ $constructor("$ZodCheckGreaterThan", (inst, def) => {
	$ZodCheck.init(inst, def);
	const origin = numericOriginMap[typeof def.value];
	inst._zod.onattach.push((inst) => {
		const bag = inst._zod.bag;
		const curr = (def.inclusive ? bag.minimum : bag.exclusiveMinimum) ?? Number.NEGATIVE_INFINITY;
		if (def.value > curr) {
			if (def.inclusive) bag.minimum = def.value;
			else bag.exclusiveMinimum = def.value;
		}
	});
	inst._zod.check = (payload) => {
		if (def.inclusive ? payload.value >= def.value : payload.value > def.value) return;
		payload.issues.push({
			origin: numericOriginMap[typeof payload.value] ?? origin,
			code: "too_small",
			minimum: typeof def.value === "object" ? def.value.getTime() : def.value,
			input: payload.value,
			inclusive: def.inclusive,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCheckMultipleOf = /*@__PURE__*/ $constructor("$ZodCheckMultipleOf", (inst, def) => {
	$ZodCheck.init(inst, def);
	inst._zod.onattach.push((inst) => {
		var _a;
		(_a = inst._zod.bag).multipleOf ?? (_a.multipleOf = def.value);
	});
	inst._zod.check = (payload) => {
		if (typeof payload.value !== typeof def.value) throw new Error("Cannot mix number and bigint in multiple_of check.");
		if (typeof payload.value === "bigint" ? def.value !== BigInt(0) && payload.value % def.value === BigInt(0) : floatSafeRemainder(payload.value, def.value) === 0) return;
		payload.issues.push({
			origin: typeof payload.value,
			code: "not_multiple_of",
			divisor: def.value,
			input: payload.value,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCheckNumberFormat = /*@__PURE__*/ $constructor("$ZodCheckNumberFormat", (inst, def) => {
	$ZodCheck.init(inst, def);
	def.format = def.format || "float64";
	const isInt = def.format?.includes("int");
	const origin = isInt ? "int" : "number";
	const [minimum, maximum] = NUMBER_FORMAT_RANGES[def.format];
	inst._zod.onattach.push((inst) => {
		const bag = inst._zod.bag;
		bag.format = def.format;
		bag.minimum = minimum;
		bag.maximum = maximum;
		if (isInt) bag.pattern = integer;
	});
	inst._zod.check = (payload) => {
		const input = payload.value;
		if (isInt) {
			if (!Number.isInteger(input)) {
				payload.issues.push({
					expected: origin,
					format: def.format,
					code: "invalid_type",
					continue: false,
					input,
					inst
				});
				return;
			}
			if (!Number.isSafeInteger(input)) {
				if (input > 0) payload.issues.push({
					input,
					code: "too_big",
					maximum: Number.MAX_SAFE_INTEGER,
					note: "Integers must be within the safe integer range.",
					inst,
					origin,
					inclusive: true,
					continue: !def.abort
				});
				else payload.issues.push({
					input,
					code: "too_small",
					minimum: Number.MIN_SAFE_INTEGER,
					note: "Integers must be within the safe integer range.",
					inst,
					origin,
					inclusive: true,
					continue: !def.abort
				});
				return;
			}
		}
		if (input < minimum) payload.issues.push({
			origin: "number",
			input,
			code: "too_small",
			minimum,
			inclusive: true,
			inst,
			continue: !def.abort
		});
		if (input > maximum) payload.issues.push({
			origin: "number",
			input,
			code: "too_big",
			maximum,
			inclusive: true,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCheckMaxLength = /*@__PURE__*/ $constructor("$ZodCheckMaxLength", (inst, def) => {
	var _a;
	$ZodCheck.init(inst, def);
	(_a = inst._zod.def).when ?? (_a.when = _whenHasLength);
	inst._zod.onattach.push((inst) => {
		const curr = inst._zod.bag.maximum ?? Number.POSITIVE_INFINITY;
		if (def.maximum < curr) inst._zod.bag.maximum = def.maximum;
	});
	inst._zod.check = (payload) => {
		const input = payload.value;
		const units = input.length;
		if ((typeof input === "string" && units > def.maximum ? codePointLength(input) : units) <= def.maximum) return;
		const origin = getLengthableOrigin(input);
		payload.issues.push({
			origin,
			code: "too_big",
			maximum: def.maximum,
			inclusive: true,
			input,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCheckMinLength = /*@__PURE__*/ $constructor("$ZodCheckMinLength", (inst, def) => {
	var _a;
	$ZodCheck.init(inst, def);
	(_a = inst._zod.def).when ?? (_a.when = _whenHasLength);
	inst._zod.onattach.push((inst) => {
		const curr = inst._zod.bag.minimum ?? Number.NEGATIVE_INFINITY;
		if (def.minimum > curr) inst._zod.bag.minimum = def.minimum;
	});
	inst._zod.check = (payload) => {
		const input = payload.value;
		const units = input.length;
		if ((typeof input === "string" && units >= def.minimum && units < def.minimum * 2 ? codePointLength(input) : units) >= def.minimum) return;
		const origin = getLengthableOrigin(input);
		payload.issues.push({
			origin,
			code: "too_small",
			minimum: def.minimum,
			inclusive: true,
			input,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCheckLengthEquals = /*@__PURE__*/ $constructor("$ZodCheckLengthEquals", (inst, def) => {
	var _a;
	$ZodCheck.init(inst, def);
	(_a = inst._zod.def).when ?? (_a.when = _whenHasLength);
	inst._zod.onattach.push((inst) => {
		const bag = inst._zod.bag;
		bag.minimum = def.length;
		bag.maximum = def.length;
		bag.length = def.length;
	});
	inst._zod.check = (payload) => {
		const input = payload.value;
		const units = input.length;
		const length = typeof input === "string" && units >= def.length && units <= def.length * 2 ? codePointLength(input) : units;
		if (length === def.length) return;
		const origin = getLengthableOrigin(input);
		const tooBig = length > def.length;
		payload.issues.push({
			origin,
			...tooBig ? {
				code: "too_big",
				maximum: def.length
			} : {
				code: "too_small",
				minimum: def.length
			},
			inclusive: true,
			exact: true,
			input: payload.value,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCheckStringFormat = /*@__PURE__*/ $constructor("$ZodCheckStringFormat", (inst, def) => {
	var _a, _b;
	$ZodCheck.init(inst, def);
	inst._zod.onattach.push((inst) => {
		const bag = inst._zod.bag;
		bag.format = def.format;
		if (def.pattern) {
			bag.patterns ?? (bag.patterns = /* @__PURE__ */ new Set());
			bag.patterns.add(def.pattern);
		}
	});
	if (def.pattern) (_a = inst._zod).check ?? (_a.check = (payload) => {
		def.pattern.lastIndex = 0;
		if (def.pattern.test(payload.value)) return;
		payload.issues.push({
			origin: "string",
			code: "invalid_format",
			format: def.format,
			input: payload.value,
			...def.pattern ? { pattern: def.pattern.toString() } : {},
			inst,
			continue: !def.abort
		});
	});
	else (_b = inst._zod).check ?? (_b.check = () => {});
});
const $ZodCheckRegex = /*@__PURE__*/ $constructor("$ZodCheckRegex", (inst, def) => {
	$ZodCheckStringFormat.init(inst, def);
	inst._zod.check = (payload) => {
		def.pattern.lastIndex = 0;
		if (def.pattern.test(payload.value)) return;
		payload.issues.push({
			origin: "string",
			code: "invalid_format",
			format: "regex",
			input: payload.value,
			pattern: def.pattern.toString(),
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCheckLowerCase = /*@__PURE__*/ $constructor("$ZodCheckLowerCase", (inst, def) => {
	def.pattern ?? (def.pattern = lowercase);
	$ZodCheckStringFormat.init(inst, def);
});
const $ZodCheckUpperCase = /*@__PURE__*/ $constructor("$ZodCheckUpperCase", (inst, def) => {
	def.pattern ?? (def.pattern = uppercase);
	$ZodCheckStringFormat.init(inst, def);
});
const $ZodCheckIncludes = /*@__PURE__*/ $constructor("$ZodCheckIncludes", (inst, def) => {
	$ZodCheck.init(inst, def);
	const escapedRegex = escapeRegex(def.includes);
	const pattern = new RegExp(typeof def.position === "number" ? `^.{${def.position},}${escapedRegex}` : escapedRegex);
	def.pattern = pattern;
	inst._zod.onattach.push((inst) => {
		const bag = inst._zod.bag;
		bag.patterns ?? (bag.patterns = /* @__PURE__ */ new Set());
		bag.patterns.add(pattern);
	});
	inst._zod.check = (payload) => {
		if (payload.value.includes(def.includes, def.position)) return;
		payload.issues.push({
			origin: "string",
			code: "invalid_format",
			format: "includes",
			includes: def.includes,
			input: payload.value,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCheckStartsWith = /*@__PURE__*/ $constructor("$ZodCheckStartsWith", (inst, def) => {
	$ZodCheck.init(inst, def);
	const pattern = new RegExp(`^${escapeRegex(def.prefix)}.*`);
	def.pattern ?? (def.pattern = pattern);
	inst._zod.onattach.push((inst) => {
		const bag = inst._zod.bag;
		bag.patterns ?? (bag.patterns = /* @__PURE__ */ new Set());
		bag.patterns.add(pattern);
	});
	inst._zod.check = (payload) => {
		if (payload.value.startsWith(def.prefix)) return;
		payload.issues.push({
			origin: "string",
			code: "invalid_format",
			format: "starts_with",
			prefix: def.prefix,
			input: payload.value,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCheckEndsWith = /*@__PURE__*/ $constructor("$ZodCheckEndsWith", (inst, def) => {
	$ZodCheck.init(inst, def);
	const pattern = new RegExp(`.*${escapeRegex(def.suffix)}$`);
	def.pattern ?? (def.pattern = pattern);
	inst._zod.onattach.push((inst) => {
		const bag = inst._zod.bag;
		bag.patterns ?? (bag.patterns = /* @__PURE__ */ new Set());
		bag.patterns.add(pattern);
	});
	inst._zod.check = (payload) => {
		if (payload.value.endsWith(def.suffix)) return;
		payload.issues.push({
			origin: "string",
			code: "invalid_format",
			format: "ends_with",
			suffix: def.suffix,
			input: payload.value,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCheckOverwrite = /*@__PURE__*/ $constructor("$ZodCheckOverwrite", (inst, def) => {
	$ZodCheck.init(inst, def);
	inst._zod.check = (payload) => {
		payload.value = def.tx(payload.value);
	};
});
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/doc.js
var Doc = class {
	constructor(args = [], closed = {}) {
		this.content = [];
		this.indent = 0;
		this.args = args;
		this.closed = closed;
	}
	indented(fn) {
		this.indent += 1;
		fn(this);
		this.indent -= 1;
	}
	write(arg) {
		if (typeof arg === "function") {
			arg(this, { execution: "sync" });
			arg(this, { execution: "async" });
			return;
		}
		const lines = arg.split("\n").filter((x) => x);
		const minIndent = Math.min(...lines.map((x) => x.length - x.trimStart().length));
		const dedented = lines.map((x) => x.slice(minIndent)).map((x) => " ".repeat(this.indent * 2) + x);
		for (const line of dedented) this.content.push(line);
	}
	compile() {
		const F = Function;
		const content = this?.content ?? [``];
		return new F(...Object.keys(this.closed), `return function (${this.args.join(", ")}) {\n${content.join("\n")}\n};`)(...Object.values(this.closed));
	}
};
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/versions.js
const version = {
	major: 4,
	minor: 5,
	patch: 4
};
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/schemas.js
const $ZodType = /*@__PURE__*/ $constructor("$ZodType", (inst, def) => {
	var _a;
	inst ?? (inst = {});
	inst._zod.def = def;
	inst._zod.bag = inst._zod.bag || {};
	inst._zod.version = version;
	const defChecks = inst._zod.def.checks;
	const checks = inst._zod.traits.has("$ZodCheck") ? [inst, ...defChecks ?? []] : defChecks?.length ? [...defChecks] : [];
	for (const ch of checks) for (const fn of ch._zod.onattach) fn(inst);
	if (checks.length === 0) {
		(_a = inst._zod).deferred ?? (_a.deferred = []);
		inst._zod.deferred?.push(() => {
			inst._zod.run = inst._zod.parse;
		});
	} else {
		const runChecks = (payload, checks, ctx) => {
			if (payload.memo) return payload;
			let isAborted = aborted(payload);
			let asyncResult;
			for (const ch of checks) {
				if (ch._zod.def.when) {
					if (explicitlyAborted(payload)) continue;
					if (!ch._zod.def.when(payload)) continue;
				} else if (isAborted) continue;
				const currLen = payload.issues.length;
				const _ = ch._zod.check(payload);
				if (_ instanceof Promise && ctx?.async === false) throw new $ZodAsyncError();
				if (asyncResult || _ instanceof Promise) asyncResult = (asyncResult ?? Promise.resolve()).then(async () => {
					await _;
					if (payload.issues.length === currLen) return;
					attachSchema(payload.issues, currLen, inst);
					if (!isAborted) isAborted = aborted(payload, currLen);
				});
				else {
					if (payload.issues.length === currLen) continue;
					attachSchema(payload.issues, currLen, inst);
					if (!isAborted) isAborted = aborted(payload, currLen);
				}
			}
			if (asyncResult) return asyncResult.then(() => {
				return payload;
			});
			return payload;
		};
		const handleCanaryResult = (canary, payload, ctx) => {
			if (aborted(canary)) {
				canary.aborted = true;
				return canary;
			}
			const checkResult = runChecks(payload, checks, ctx);
			if (checkResult instanceof Promise) {
				if (ctx.async === false) throw new $ZodAsyncError();
				return checkResult.then((checkResult) => inst._zod.parse(checkResult, ctx));
			}
			return inst._zod.parse(checkResult, ctx);
		};
		inst._zod.run = (payload, ctx) => {
			if (ctx.skipChecks) return inst._zod.parse(payload, ctx);
			if (ctx.direction === "backward") {
				const canary = inst._zod.parse({
					value: payload.value,
					issues: []
				}, {
					...ctx,
					skipChecks: true
				});
				if (canary instanceof Promise) return canary.then((canary) => {
					return handleCanaryResult(canary, payload, ctx);
				});
				return handleCanaryResult(canary, payload, ctx);
			}
			const result = inst._zod.parse(payload, ctx);
			if (result instanceof Promise) {
				if (ctx.async === false) throw new $ZodAsyncError();
				return result.then((result) => runChecks(result, checks, ctx));
			}
			return runChecks(result, checks, ctx);
		};
	}
}, {
	get "~standard"() {
		return hide(this, "~standard", standardProps(this));
	},
	set "~standard"(value) {
		own(this, "~standard", value);
	}
});
/** The Standard Schema surface for `inst`. Shared so wrappers can extend it without forcing it. */
const toStandardResult = (r) => r.success ? { value: r.data } : { issues: r.error?.issues };
function standardProps(inst) {
	return {
		validate: (value) => {
			try {
				return toStandardResult(safeParse$1(inst, value));
			} catch (_) {
				return safeParseAsync$1(inst, value).then(toStandardResult);
			}
		},
		vendor: "zod",
		version: 1
	};
}
const $ZodString = /*@__PURE__*/ $constructor("$ZodString", (inst, def) => {
	$ZodType.init(inst, def);
	inst._zod.pattern = [...inst?._zod.bag?.patterns ?? []].pop() ?? string$1(inst._zod.bag);
	inst._zod.parse = (payload, _) => {
		if (def.coerce) try {
			payload.value = String(payload.value);
		} catch (_) {}
		if (typeof payload.value === "string") return payload;
		payload.issues.push({
			expected: "string",
			code: "invalid_type",
			input: payload.value,
			inst
		});
		return payload;
	};
});
const $ZodStringFormat = /*@__PURE__*/ $constructor("$ZodStringFormat", (inst, def) => {
	$ZodCheckStringFormat.init(inst, def);
	$ZodString.init(inst, def);
});
const $ZodGUID = /*@__PURE__*/ $constructor("$ZodGUID", (inst, def) => {
	def.pattern ?? (def.pattern = guid);
	$ZodStringFormat.init(inst, def);
});
const $ZodUUID = /*@__PURE__*/ $constructor("$ZodUUID", (inst, def) => {
	if (def.version) {
		const v = {
			v1: 1,
			v2: 2,
			v3: 3,
			v4: 4,
			v5: 5,
			v6: 6,
			v7: 7,
			v8: 8
		}[def.version];
		if (v === void 0) throw new Error(`Invalid UUID version: "${def.version}"`);
		def.pattern ?? (def.pattern = uuid(v));
	} else def.pattern ?? (def.pattern = uuid());
	$ZodStringFormat.init(inst, def);
});
const $ZodEmail = /*@__PURE__*/ $constructor("$ZodEmail", (inst, def) => {
	def.pattern ?? (def.pattern = email);
	$ZodStringFormat.init(inst, def);
});
/** Parses a URL for `$ZodURL`, applying the one guard the URL constructor cannot express. Returns the parsed URL, or a code naming the stage that rejected it — the runtime needs that distinction to pick an issue note, and compiled code only needs to know it is not a URL. */
function parseURLObject(trimmed, def) {
	if (!def.normalize && def.protocol?.source === httpProtocol.source && !/^https?:\/\//i.test(trimmed)) return 1;
	try {
		return new URL(trimmed);
	} catch {
		return 2;
	}
}
const asciiTabOrNewline = /[\t\n\r]/g;
/** The URL parser deletes every ASCII tab, LF and CR from its input before it parses, so `new URL("https://exa\nmple.com")` reports on `example.com`. Applying the same deletion to the returned value closes the half of that divergence which can move the host; the parser's other rewrite, stripping C0 controls at the edges, cannot. */
function stripTabAndNewline(value) {
	return value.replace(asciiTabOrNewline, "");
}
function urlHostnameOk(url, hostname) {
	hostname.lastIndex = 0;
	return hostname.test(url.hostname);
}
function urlProtocolOk(url, protocol) {
	protocol.lastIndex = 0;
	return protocol.test(url.protocol.endsWith(":") ? url.protocol.slice(0, -1) : url.protocol);
}
const $ZodURL = /*@__PURE__*/ $constructor("$ZodURL", (inst, def) => {
	$ZodStringFormat.init(inst, def);
	inst._zod.check = (payload) => {
		try {
			const trimmed = payload.value.trim();
			const url = parseURLObject(trimmed, def);
			if (url === 1) {
				payload.issues.push({
					code: "invalid_format",
					format: "url",
					note: "Invalid URL format",
					input: payload.value,
					inst,
					continue: !def.abort
				});
				return;
			}
			if (url === 2) {
				payload.issues.push({
					code: "invalid_format",
					format: "url",
					input: payload.value,
					inst,
					continue: !def.abort
				});
				return;
			}
			if (def.hostname && !urlHostnameOk(url, def.hostname)) payload.issues.push({
				code: "invalid_format",
				format: "url",
				note: "Invalid hostname",
				pattern: def.hostname.source,
				input: payload.value,
				inst,
				continue: !def.abort
			});
			if (def.protocol && !urlProtocolOk(url, def.protocol)) payload.issues.push({
				code: "invalid_format",
				format: "url",
				note: "Invalid protocol",
				pattern: def.protocol.source,
				input: payload.value,
				inst,
				continue: !def.abort
			});
			payload.value = def.normalize ? url.href : stripTabAndNewline(trimmed);
			return;
		} catch (_) {
			payload.issues.push({
				code: "invalid_format",
				format: "url",
				input: payload.value,
				inst,
				continue: !def.abort
			});
		}
	};
});
const $ZodEmoji = /*@__PURE__*/ $constructor("$ZodEmoji", (inst, def) => {
	def.pattern ?? (def.pattern = emoji());
	$ZodStringFormat.init(inst, def);
});
const $ZodNanoID = /*@__PURE__*/ $constructor("$ZodNanoID", (inst, def) => {
	if (def.length !== void 0 && (!Number.isInteger(def.length) || def.length < 1)) throw new Error(`Invalid nanoid length: ${def.length}`);
	def.pattern ?? (def.pattern = def.length === void 0 ? nanoid : nanoidOfLength(def.length));
	$ZodStringFormat.init(inst, def);
});
/**
* @deprecated CUID v1 is deprecated by its authors due to information leakage
* (timestamps embedded in the id). Use {@link $ZodCUID2} instead.
* See https://github.com/paralleldrive/cuid.
*/
const $ZodCUID = /*@__PURE__*/ $constructor("$ZodCUID", (inst, def) => {
	def.pattern ?? (def.pattern = cuid);
	$ZodStringFormat.init(inst, def);
});
const $ZodCUID2 = /*@__PURE__*/ $constructor("$ZodCUID2", (inst, def) => {
	def.pattern ?? (def.pattern = cuid2);
	$ZodStringFormat.init(inst, def);
});
const $ZodULID = /*@__PURE__*/ $constructor("$ZodULID", (inst, def) => {
	def.pattern ?? (def.pattern = ulid);
	$ZodStringFormat.init(inst, def);
});
const $ZodXID = /*@__PURE__*/ $constructor("$ZodXID", (inst, def) => {
	def.pattern ?? (def.pattern = xid);
	$ZodStringFormat.init(inst, def);
});
const $ZodKSUID = /*@__PURE__*/ $constructor("$ZodKSUID", (inst, def) => {
	def.pattern ?? (def.pattern = ksuid);
	$ZodStringFormat.init(inst, def);
});
const $ZodISODateTime = /*@__PURE__*/ $constructor("$ZodISODateTime", (inst, def) => {
	def.pattern ?? (def.pattern = datetime(def));
	$ZodStringFormat.init(inst, def);
	if (def.local || def.precision === -1) {
		inst._zod.bag.laxFormat = true;
		inst._zod.onattach.push((s) => {
			s._zod.bag.laxFormat = true;
		});
	}
});
const $ZodISODate = /*@__PURE__*/ $constructor("$ZodISODate", (inst, def) => {
	def.pattern ?? (def.pattern = date);
	$ZodStringFormat.init(inst, def);
});
const $ZodISOTime = /*@__PURE__*/ $constructor("$ZodISOTime", (inst, def) => {
	def.pattern ?? (def.pattern = time(def));
	$ZodStringFormat.init(inst, def);
});
const $ZodISODuration = /*@__PURE__*/ $constructor("$ZodISODuration", (inst, def) => {
	def.pattern ?? (def.pattern = duration);
	$ZodStringFormat.init(inst, def);
});
const $ZodIPv4 = /*@__PURE__*/ $constructor("$ZodIPv4", (inst, def) => {
	def.pattern ?? (def.pattern = ipv4);
	$ZodStringFormat.init(inst, def);
	inst._zod.bag.format = `ipv4`;
});
/** An IPv6 address is written with hex digits, colons and dots, and nothing else. The guard is what makes the check below an IPv6 check: `new URL("http://[...]")` parses an authority, not an address, so `@` and `\` re-delimit it and `"::@1\\"` validates against the host `0.0.0.1`. The URL parser also deletes ASCII tab, LF and CR rather than failing, which is how `"::1\n"` validated as `::1`. */
const ipv6Alphabet = /^[0-9a-fA-F:.]+$/;
function isValidIPv6(value) {
	if (!ipv6Alphabet.test(value)) return false;
	try {
		new URL(`http://[${value}]`);
		return true;
	} catch {
		return false;
	}
}
const $ZodIPv6 = /*@__PURE__*/ $constructor("$ZodIPv6", (inst, def) => {
	def.pattern ?? (def.pattern = ipv6);
	$ZodStringFormat.init(inst, def);
	inst._zod.bag.format = `ipv6`;
	inst._zod.check = (payload) => {
		if (!isValidIPv6(payload.value)) payload.issues.push({
			code: "invalid_format",
			format: "ipv6",
			input: payload.value,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodCIDRv4 = /*@__PURE__*/ $constructor("$ZodCIDRv4", (inst, def) => {
	def.pattern ?? (def.pattern = cidrv4);
	$ZodStringFormat.init(inst, def);
});
function isValidCIDRv6(value) {
	const parts = value.split("/");
	if (parts.length !== 2) return false;
	const [address, prefix] = parts;
	if (!prefix) return false;
	const prefixNum = Number(prefix);
	if (`${prefixNum}` !== prefix) return false;
	if (prefixNum < 0 || prefixNum > 128) return false;
	return isValidIPv6(address);
}
const $ZodCIDRv6 = /*@__PURE__*/ $constructor("$ZodCIDRv6", (inst, def) => {
	def.pattern ?? (def.pattern = cidrv6);
	$ZodStringFormat.init(inst, def);
	inst._zod.check = (payload) => {
		if (!isValidCIDRv6(payload.value)) payload.issues.push({
			code: "invalid_format",
			format: "cidrv6",
			input: payload.value,
			inst,
			continue: !def.abort
		});
	};
});
function isValidBase64(data) {
	if (data === "") return true;
	if (/\s/.test(data)) return false;
	if (data.length % 4 !== 0) return false;
	try {
		atob(data);
		return true;
	} catch {
		return false;
	}
}
const $ZodBase64 = /*@__PURE__*/ $constructor("$ZodBase64", (inst, def) => {
	def.pattern ?? (def.pattern = base64);
	$ZodStringFormat.init(inst, def);
	inst._zod.bag.contentEncoding = "base64";
	inst._zod.check = (payload) => {
		if (isValidBase64(payload.value)) return;
		payload.issues.push({
			code: "invalid_format",
			format: "base64",
			input: payload.value,
			inst,
			continue: !def.abort
		});
	};
});
function isValidBase64URL(data) {
	if (!base64url.test(data)) return false;
	const base64 = data.replace(/[-_]/g, (c) => c === "-" ? "+" : "/");
	return isValidBase64(base64.padEnd(Math.ceil(base64.length / 4) * 4, "="));
}
const $ZodBase64URL = /*@__PURE__*/ $constructor("$ZodBase64URL", (inst, def) => {
	def.pattern ?? (def.pattern = base64url);
	$ZodStringFormat.init(inst, def);
	inst._zod.bag.contentEncoding = "base64url";
	inst._zod.check = (payload) => {
		if (isValidBase64URL(payload.value)) return;
		payload.issues.push({
			code: "invalid_format",
			format: "base64url",
			input: payload.value,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodE164 = /*@__PURE__*/ $constructor("$ZodE164", (inst, def) => {
	def.pattern ?? (def.pattern = e164);
	$ZodStringFormat.init(inst, def);
});
function isValidJWT(token, algorithm = null) {
	try {
		const tokensParts = token.split(".");
		if (tokensParts.length !== 3) return false;
		const [header] = tokensParts;
		if (!header) return false;
		const parsedHeader = JSON.parse(atob(header));
		if ("typ" in parsedHeader && parsedHeader?.typ !== "JWT") return false;
		if (!parsedHeader.alg) return false;
		if (algorithm && (!("alg" in parsedHeader) || parsedHeader.alg !== algorithm)) return false;
		return true;
	} catch {
		return false;
	}
}
const $ZodJWT = /*@__PURE__*/ $constructor("$ZodJWT", (inst, def) => {
	$ZodStringFormat.init(inst, def);
	inst._zod.check = (payload) => {
		if (isValidJWT(payload.value, def.alg)) return;
		payload.issues.push({
			code: "invalid_format",
			format: "jwt",
			input: payload.value,
			inst,
			continue: !def.abort
		});
	};
});
const $ZodNumber = /*@__PURE__*/ $constructor("$ZodNumber", (inst, def) => {
	$ZodType.init(inst, def);
	inst._zod.pattern = inst._zod.bag.pattern ?? number$1;
	inst._zod.parse = (payload, _ctx) => {
		if (def.coerce) try {
			payload.value = Number(payload.value);
		} catch (_) {}
		const input = payload.value;
		if (typeof input === "number" && !Number.isNaN(input) && Number.isFinite(input)) return payload;
		const received = typeof input === "number" ? Number.isNaN(input) ? "NaN" : !Number.isFinite(input) ? String(input) : void 0 : void 0;
		payload.issues.push({
			expected: "number",
			code: "invalid_type",
			input,
			inst,
			...received ? { received } : {}
		});
		return payload;
	};
});
const $ZodNumberFormat = /*@__PURE__*/ $constructor("$ZodNumberFormat", (inst, def) => {
	$ZodCheckNumberFormat.init(inst, def);
	$ZodNumber.init(inst, def);
});
const $ZodBoolean = /*@__PURE__*/ $constructor("$ZodBoolean", (inst, def) => {
	$ZodType.init(inst, def);
	inst._zod.pattern = boolean$1;
	inst._zod.parse = (payload, _ctx) => {
		if (def.coerce) try {
			payload.value = Boolean(payload.value);
		} catch (_) {}
		const input = payload.value;
		if (typeof input === "boolean") return payload;
		payload.issues.push({
			expected: "boolean",
			code: "invalid_type",
			input,
			inst
		});
		return payload;
	};
});
const $ZodNull = /*@__PURE__*/ $constructor("$ZodNull", (inst, def) => {
	$ZodType.init(inst, def);
	inst._zod.pattern = _null$2;
	inst._zod.values = /* @__PURE__ */ new Set([null]);
	inst._zod.parse = (payload, _ctx) => {
		const input = payload.value;
		if (input === null) return payload;
		payload.issues.push({
			expected: "null",
			code: "invalid_type",
			input,
			inst
		});
		return payload;
	};
});
const $ZodUnknown = /*@__PURE__*/ $constructor("$ZodUnknown", (inst, def) => {
	$ZodType.init(inst, def);
	inst._zod.parse = (payload) => payload;
});
const $ZodNever = /*@__PURE__*/ $constructor("$ZodNever", (inst, def) => {
	$ZodType.init(inst, def);
	inst._zod.parse = (payload, _ctx) => {
		payload.issues.push({
			expected: "never",
			code: "invalid_type",
			input: payload.value,
			inst
		});
		return payload;
	};
});
function handleArrayResult(result, final, index) {
	if (result.issues.length) final.issues.push(...prefixIssues(index, result.issues));
	final.value[index] = result.value;
}
const $ZodArray = /*@__PURE__*/ $constructor("$ZodArray", (inst, def) => {
	$ZodType.init(inst, def);
	const memo = globalConfig.memoizer;
	memo?.attach(inst);
	inst._zod.parse = (payload, ctx) => {
		const input = payload.value;
		if (!Array.isArray(input)) {
			payload.issues.push({
				expected: "array",
				code: "invalid_type",
				input,
				inst
			});
			return payload;
		}
		payload.value = memo ? memo.alloc(inst, payload, Array(input.length), ctx) : Array(input.length);
		const proms = [];
		for (let i = 0; i < input.length; i++) {
			const item = input[i];
			const result = def.element._zod.run({
				value: item,
				issues: []
			}, ctx);
			if (result instanceof Promise) proms.push(result.then((result) => handleArrayResult(result, payload, i)));
			else handleArrayResult(result, payload, i);
		}
		if (proms.length) return Promise.all(proms).then(() => payload);
		return payload;
	};
});
function handlePropertyResult(result, final, key, input, optin, optout) {
	const isPresent = key in input;
	const isOptionalOut = optout === "optional";
	if (!isPresent && isOptionalOut && optin === "optional") return;
	if (result.issues.length) {
		if (optin !== void 0 && isOptionalOut && !isPresent) return;
		final.issues.push(...prefixIssues(key, result.issues));
	}
	if (!isPresent && optin === void 0) {
		if (!result.issues.length) final.issues.push({
			code: "invalid_type",
			expected: "nonoptional",
			input: void 0,
			path: [key]
		});
		return;
	}
	if (result.value === void 0) {
		if (isPresent) final.value[key] = void 0;
	} else final.value[key] = result.value;
}
const NO_SYMBOL_KEYS = [];
function normalizeDef(def) {
	const keys = Object.keys(def.shape);
	const ownSymbols = Object.getOwnPropertySymbols(def.shape);
	const symbolKeys = ownSymbols.length ? ownSymbols : NO_SYMBOL_KEYS;
	const allKeys = symbolKeys.length ? [...keys, ...symbolKeys] : keys;
	for (const k of allKeys) if (!def.shape?.[k]?._zod?.traits?.has("$ZodType")) throw new Error(`Invalid element at key "${String(k)}": expected a Zod schema`);
	const okeys = optionalKeys(def.shape);
	return {
		...def,
		allKeys,
		symbolKeys,
		keySet: new Set(keys),
		numKeys: keys.length,
		optionalKeys: new Set(okeys)
	};
}
function handleCatchall(proms, input, payload, ctx, def, inst) {
	const unrecognized = [];
	const keySet = def.keySet;
	const _catchall = def.catchall._zod;
	const t = _catchall.def.type;
	const optin = _catchall.optin;
	const optout = _catchall.optout;
	for (const key in input) {
		if (keySet.has(key)) continue;
		if (key === "__proto__") {
			if (t === "never") unrecognized.push(key);
			continue;
		}
		if (t === "never") {
			unrecognized.push(key);
			continue;
		}
		const r = _catchall.run({
			value: input[key],
			issues: []
		}, ctx);
		if (r instanceof Promise) proms.push(r.then((r) => handlePropertyResult(r, payload, key, input, optin, optout)));
		else handlePropertyResult(r, payload, key, input, optin, optout);
	}
	if (unrecognized.length) payload.issues.push({
		code: "unrecognized_keys",
		keys: unrecognized,
		input,
		inst,
		continue: true
	});
	if (!proms.length) return payload;
	return Promise.all(proms).then(() => {
		return payload;
	});
}
const propShapes = /* @__PURE__ */ new WeakMap();
const $ZodObject = /*@__PURE__*/ $constructor("$ZodObject", (inst, def) => {
	$ZodType.init(inst, def);
	if (!Object.getOwnPropertyDescriptor(def, "shape")?.get) {
		const sh = def.shape;
		propShapes.set(def, sh);
		Object.defineProperty(def, "shape", { get: () => {
			const newSh = { ...sh };
			Object.defineProperty(def, "shape", { value: newSh });
			propShapes.set(def, newSh);
			return newSh;
		} });
	}
	const _normalized = cached(() => normalizeDef(def));
	defineLazyInternal(inst, "propValues", (zod) => {
		const shape = zod.def.shape;
		const propValues = {};
		for (const key in shape) {
			const field = shape[key]._zod;
			if (field.values) {
				if (!Object.prototype.hasOwnProperty.call(propValues, key)) assignProp(propValues, key, /* @__PURE__ */ new Set());
				for (const v of field.values) propValues[key].add(v);
				if (field.optin !== void 0) propValues[key].add(void 0);
			}
		}
		return propValues;
	});
	const isObject$2 = isObject;
	const catchall = def.catchall;
	let value;
	const memo = globalConfig.memoizer;
	memo?.attach(inst);
	inst._zod.parse = (payload, ctx) => {
		value ?? (value = _normalized.value);
		const input = payload.value;
		if (!isObject$2(input)) {
			payload.issues.push({
				expected: "object",
				code: "invalid_type",
				input,
				inst
			});
			return payload;
		}
		payload.value = memo ? memo.alloc(inst, payload, {}, ctx) : {};
		const proms = [];
		const shape = value.shape;
		for (const key of value.allKeys) {
			if (key === "__proto__") continue;
			const el = shape[key];
			const optin = el._zod.optin;
			const optout = el._zod.optout;
			const r = el._zod.run({
				value: input[key],
				issues: []
			}, ctx);
			if (r instanceof Promise) proms.push(r.then((r) => handlePropertyResult(r, payload, key, input, optin, optout)));
			else handlePropertyResult(r, payload, key, input, optin, optout);
		}
		if (!catchall) return proms.length ? Promise.all(proms).then(() => payload) : payload;
		return handleCatchall(proms, input, payload, ctx, _normalized.value, inst);
	};
});
const $ZodObjectJIT = /*@__PURE__*/ $constructor("$ZodObjectJIT", (inst, def) => {
	$ZodObject.init(inst, def);
	const superParse = inst._zod.parse;
	const _normalized = cached(() => normalizeDef(def));
	const memo = globalConfig.memoizer;
	const generateFastpass = (shape) => {
		const normalized = _normalized.value;
		const syms = normalized.symbolKeys;
		const doc = new Doc(["payload", "ctx"], {
			shape,
			inst,
			memo,
			syms
		});
		const parseStr = (k) => `shape[${k}]._zod.run({ value: input[${k}], issues: [] }, ctx)`;
		const prefixStr = (id, k) => `
          for (let i = 0; i < ${id}.issues.length; i++) {
            const iss = ${id}.issues[i];
            iss.path = iss.path ? [${k}, ...iss.path] : [${k}];
            payload.issues.push(iss);
          }`;
		doc.write(`const input = payload.value;`);
		const ids = Object.create(null);
		let counter = 0;
		for (const key of normalized.allKeys) ids[key] = `key_${counter++}`;
		doc.write(memo ? `const newResult = memo.alloc(inst, payload, {}, ctx);` : `const newResult = {};`);
		for (const key of normalized.allKeys) {
			if (key === "__proto__") continue;
			const id = ids[key];
			const k = typeof key === "symbol" ? `syms[${syms.indexOf(key)}]` : esc(key);
			const isPresent = `${k} in input`;
			const schema = shape[key];
			const optin = schema?._zod?.optin;
			const isOptionalIn = optin !== void 0;
			const isOptionalOut = schema?._zod?.optout === "optional";
			doc.write(`const ${id} = ${parseStr(k)};`);
			if (isOptionalIn && isOptionalOut) {
				const assign = optin === "optional" ? `${id}_present` : `${id}.value !== undefined || ${id}_present`;
				doc.write(`
        const ${id}_present = ${isPresent};
        if (!${id}.issues.length || ${id}_present) {
          if (${id}.issues.length) {${prefixStr(id, k)}
          }

          if (${assign}) {
            newResult[${k}] = ${id}.value;
          }
        }

      `);
			} else if (!isOptionalIn) doc.write(`
        const ${id}_present = ${isPresent};
        if (${id}.issues.length) {${prefixStr(id, k)}
        }
        if (!${id}_present && !${id}.issues.length) {
          payload.issues.push({
            code: "invalid_type",
            expected: "nonoptional",
            input: undefined,
            path: [${k}]
          });
        }

        if (${id}_present) {
          newResult[${k}] = ${id}.value;
        }

      `);
			else doc.write(`
        if (${id}.issues.length) {${prefixStr(id, k)}
        }
        
        if (${id}.value === undefined) {
          if (${isPresent}) {
            newResult[${k}] = undefined;
          }
        } else {
          newResult[${k}] = ${id}.value;
        }

      `);
		}
		doc.write(`payload.value = newResult;`);
		doc.write(`return payload;`);
		return doc.compile();
	};
	let fastpass;
	const isObject$3 = isObject;
	const jit = !globalConfig.jitless;
	const fastEnabled = jit && allowsEval.value;
	const catchall = def.catchall;
	let value;
	inst._zod.parse = (payload, ctx) => {
		value ?? (value = _normalized.value);
		const input = payload.value;
		if (!isObject$3(input)) {
			payload.issues.push({
				expected: "object",
				code: "invalid_type",
				input,
				inst
			});
			return payload;
		}
		if (jit && fastEnabled && ctx?.async === false && ctx.jitless !== true) {
			if (!fastpass) fastpass = generateFastpass(def.shape);
			payload = fastpass(payload, ctx);
			if (!catchall) return payload;
			return handleCatchall([], input, payload, ctx, value, inst);
		}
		return superParse(payload, ctx);
	};
});
function handleUnionResults(results, final, inst, ctx) {
	for (const result of results) if (result.issues.length === 0) {
		final.value = result.value;
		return final;
	}
	const nonaborted = results.filter((r) => !aborted(r));
	if (nonaborted.length === 1) {
		final.value = nonaborted[0].value;
		return nonaborted[0];
	}
	final.issues.push({
		code: "invalid_union",
		input: final.value,
		inst,
		errors: results.map((result) => result.issues.map((iss) => finalizeIssue(iss, ctx, config())))
	});
	return final;
}
const $ZodUnion = /*@__PURE__*/ $constructor("$ZodUnion", (inst, def) => {
	$ZodType.init(inst, def);
	defineLazyInternal(inst, "optin", (zod) => zod.def.options.some((o) => o._zod.optin === "defaulted") ? "defaulted" : zod.def.options.some((o) => o._zod.optin !== void 0) ? "optional" : void 0);
	defineLazyInternal(inst, "optout", (zod) => zod.def.options.some((o) => o._zod.optout === "optional") ? "optional" : void 0);
	defineLazyInternal(inst, "values", (zod) => {
		if (zod.def.options.every((o) => o._zod.values)) return new Set(zod.def.options.flatMap((option) => Array.from(option._zod.values)));
	});
	defineLazyInternal(inst, "pattern", (zod) => {
		if (zod.def.options.every((o) => o._zod.pattern)) {
			const patterns = zod.def.options.map((o) => o._zod.pattern);
			return new RegExp(`^(${patterns.map((p) => cleanRegex(p.source)).join("|")})$`);
		}
	});
	const first = def.options.length === 1 ? def.options[0]._zod.run : null;
	inst._zod.parse = (payload, ctx) => {
		if (first) return first(payload, ctx);
		let async = false;
		const results = [];
		for (const option of def.options) {
			const result = option._zod.run({
				value: payload.value,
				issues: []
			}, ctx);
			if (result instanceof Promise) {
				results.push(result);
				async = true;
			} else {
				if (result.issues.length === 0) return result;
				results.push(result);
			}
		}
		if (!async) return handleUnionResults(results, payload, inst, ctx);
		return Promise.all(results).then((results) => {
			return handleUnionResults(results, payload, inst, ctx);
		});
	};
});
const $ZodIntersection = /*@__PURE__*/ $constructor("$ZodIntersection", (inst, def) => {
	$ZodType.init(inst, def);
	inst._zod.parse = (payload, ctx) => {
		const input = payload.value;
		const left = def.left._zod.run({
			value: input,
			issues: []
		}, ctx);
		const right = def.right._zod.run({
			value: input,
			issues: []
		}, ctx);
		if (left instanceof Promise || right instanceof Promise) return Promise.all([left, right]).then(([left, right]) => {
			return handleIntersectionResults(payload, left, right);
		});
		return handleIntersectionResults(payload, left, right);
	};
});
function mergeValues(a, b) {
	if (a === b) return {
		valid: true,
		data: a
	};
	if (a instanceof Date && b instanceof Date && +a === +b) return {
		valid: true,
		data: a
	};
	if (isPlainObject(a) && isPlainObject(b)) {
		const bKeys = Object.keys(b);
		const sharedKeys = Object.keys(a).filter((key) => bKeys.indexOf(key) !== -1);
		const newObj = {
			...a,
			...b
		};
		if (Object.prototype.hasOwnProperty.call(newObj, "__proto__")) delete newObj.__proto__;
		for (const key of sharedKeys) {
			if (key === "__proto__") continue;
			const sharedValue = mergeValues(a[key], b[key]);
			if (!sharedValue.valid) return {
				valid: false,
				mergeErrorPath: [key, ...sharedValue.mergeErrorPath]
			};
			newObj[key] = sharedValue.data;
		}
		return {
			valid: true,
			data: newObj
		};
	}
	if (Array.isArray(a) && Array.isArray(b)) {
		if (a.length !== b.length) return {
			valid: false,
			mergeErrorPath: []
		};
		const newArray = [];
		for (let index = 0; index < a.length; index++) {
			const itemA = a[index];
			const itemB = b[index];
			const sharedValue = mergeValues(itemA, itemB);
			if (!sharedValue.valid) return {
				valid: false,
				mergeErrorPath: [index, ...sharedValue.mergeErrorPath]
			};
			newArray.push(sharedValue.data);
		}
		return {
			valid: true,
			data: newArray
		};
	}
	return {
		valid: false,
		mergeErrorPath: []
	};
}
function handleIntersectionResults(result, left, right) {
	const unrecKeys = /* @__PURE__ */ new Map();
	let unrecIssue;
	const keyIssues = /* @__PURE__ */ new Map();
	const collect = (iss, side) => {
		let keys;
		if (iss.code === "unrecognized_keys" && !iss.path?.length) {
			unrecIssue ?? (unrecIssue = iss);
			keys = iss.keys;
		} else if (iss.code === "invalid_key" && iss.origin === "record" && iss.path?.length === 1) {
			const k = String(iss.path[0]);
			if (!keyIssues.has(k)) keyIssues.set(k, iss);
			keys = [k];
		} else return false;
		for (const k of keys) {
			if (!unrecKeys.has(k)) unrecKeys.set(k, {});
			unrecKeys.get(k)[side] = true;
		}
		return true;
	};
	for (const iss of left.issues) if (!collect(iss, "l")) result.issues.push(iss);
	for (const iss of right.issues) if (!collect(iss, "r")) result.issues.push(iss);
	const bothKeys = [...unrecKeys].filter(([, f]) => f.l && f.r).map(([k]) => k);
	if (bothKeys.length) {
		const aggregated = unrecIssue ? bothKeys.filter((k) => unrecIssue.keys.includes(k)) : [];
		if (aggregated.length) result.issues.push({
			...unrecIssue,
			keys: aggregated
		});
		for (const k of bothKeys) if (!aggregated.includes(k) && keyIssues.has(k)) result.issues.push(keyIssues.get(k));
	}
	const merged = mergeValues(left.value, right.value);
	if (!merged.valid) {
		if (aborted(result)) return result;
		throw new Error(`Unmergable intersection. Error path: ${JSON.stringify(merged.mergeErrorPath)}`);
	}
	result.value = merged.data;
	return result;
}
const $ZodRecord = /*@__PURE__*/ $constructor("$ZodRecord", (inst, def) => {
	$ZodType.init(inst, def);
	const memo = globalConfig.memoizer;
	memo?.attach(inst);
	inst._zod.parse = (payload, ctx) => {
		const input = payload.value;
		if (!isPlainObject(input)) {
			payload.issues.push({
				expected: "record",
				code: "invalid_type",
				input,
				inst
			});
			return payload;
		}
		const proms = [];
		const values = def.keyType._zod.values;
		if (values && !def.partial) {
			payload.value = memo ? memo.alloc(inst, payload, {}, ctx) : {};
			const recordKeys = /* @__PURE__ */ new Set();
			for (const key of values) if (typeof key === "string" || typeof key === "number" || typeof key === "symbol") {
				recordKeys.add(typeof key === "number" ? key.toString() : key);
				if (key === "__proto__") continue;
				const keyResult = def.keyType._zod.run({
					value: key,
					issues: []
				}, ctx);
				if (keyResult instanceof Promise) throw new Error("Async schemas not supported in object keys currently");
				if (keyResult.issues.length) {
					payload.issues.push({
						code: "invalid_key",
						origin: "record",
						issues: keyResult.issues.map((iss) => finalizeIssue(iss, ctx, config())),
						input: key,
						path: [key],
						inst
					});
					continue;
				}
				const outKey = keyResult.value;
				if (outKey === "__proto__") continue;
				const result = def.valueType._zod.run({
					value: input[key],
					issues: []
				}, ctx);
				if (result instanceof Promise) proms.push(result.then((result) => {
					if (result.issues.length) payload.issues.push(...prefixIssues(key, result.issues));
					payload.value[outKey] = result.value;
				}));
				else {
					if (result.issues.length) payload.issues.push(...prefixIssues(key, result.issues));
					payload.value[outKey] = result.value;
				}
			}
			let unrecognized;
			for (const key in input) if (!recordKeys.has(key)) {
				if (def.mode === "loose") {
					if (key === "__proto__") continue;
					payload.value[key] = input[key];
				} else {
					unrecognized = unrecognized ?? [];
					unrecognized.push(key);
				}
			}
			if (unrecognized && unrecognized.length > 0) payload.issues.push({
				code: "unrecognized_keys",
				input,
				inst,
				keys: unrecognized,
				continue: true
			});
		} else {
			payload.value = memo ? memo.alloc(inst, payload, {}, ctx) : {};
			let unrecognized;
			for (const key of Reflect.ownKeys(input)) {
				if (key === "__proto__") continue;
				if (!Object.prototype.propertyIsEnumerable.call(input, key)) continue;
				let keyResult = def.keyType._zod.run({
					value: key,
					issues: []
				}, ctx);
				if (keyResult instanceof Promise) throw new Error("Async schemas not supported in object keys currently");
				if (typeof key === "string" && number$1.test(key) && keyResult.issues.length) {
					const retryResult = def.keyType._zod.run({
						value: Number(key),
						issues: []
					}, ctx);
					if (retryResult instanceof Promise) throw new Error("Async schemas not supported in object keys currently");
					if (retryResult.issues.length === 0) keyResult = retryResult;
				}
				if (keyResult.issues.length) {
					if (def.mode === "loose") payload.value[key] = input[key];
					else if (values) {
						unrecognized = unrecognized ?? [];
						unrecognized.push(key);
					} else payload.issues.push({
						code: "invalid_key",
						origin: "record",
						issues: keyResult.issues.map((iss) => finalizeIssue(iss, ctx, config())),
						input: key,
						path: [key],
						inst
					});
					continue;
				}
				const outKey = keyResult.value;
				if (outKey === "__proto__") continue;
				const result = def.valueType._zod.run({
					value: input[key],
					issues: []
				}, ctx);
				if (result instanceof Promise) proms.push(result.then((result) => {
					if (result.issues.length) payload.issues.push(...prefixIssues(key, result.issues));
					payload.value[outKey] = result.value;
				}));
				else {
					if (result.issues.length) payload.issues.push(...prefixIssues(key, result.issues));
					payload.value[outKey] = result.value;
				}
			}
			if (unrecognized && unrecognized.length > 0) payload.issues.push({
				code: "unrecognized_keys",
				input,
				inst,
				keys: unrecognized,
				continue: true
			});
		}
		if (proms.length) return Promise.all(proms).then(() => payload);
		return payload;
	};
});
const $ZodEnum = /*@__PURE__*/ $constructor("$ZodEnum", (inst, def) => {
	$ZodType.init(inst, def);
	const values = getEnumValues(def.entries);
	const valuesSet = new Set(values);
	inst._zod.values = valuesSet;
	const patternValues = values.filter((k) => propertyKeyTypes.has(typeof k));
	inst._zod.pattern = new RegExp(patternValues.length ? `^(${patternValues.map((o) => escapeRegex(o.toString())).join("|")})$` : "^[^\\s\\S]$");
	inst._zod.parse = (payload, _ctx) => {
		const input = payload.value;
		if (valuesSet.has(input)) return payload;
		payload.issues.push({
			code: "invalid_value",
			values,
			input,
			inst
		});
		return payload;
	};
});
const $ZodTransform = /*@__PURE__*/ $constructor("$ZodTransform", (inst, def) => {
	$ZodType.init(inst, def);
	inst._zod.optin = "optional";
	globalConfig.memoizer?.guard(inst);
	inst._zod.parse = (payload, ctx) => {
		if (ctx.direction === "backward") throw new $ZodEncodeError(inst.constructor.name);
		const _out = def.transform(payload.value, payload);
		if (ctx.async) return (_out instanceof Promise ? _out : Promise.resolve(_out)).then((output) => {
			payload.value = output;
			return payload;
		});
		if (_out instanceof Promise) throw new $ZodAsyncError();
		payload.value = _out;
		return payload;
	};
});
function handleOptionalResult(payload, result) {
	payload.value = result.issues.length ? void 0 : result.value;
	return payload;
}
const $ZodOptional = /*@__PURE__*/ $constructor("$ZodOptional", (inst, def) => {
	$ZodType.init(inst, def);
	defineLazyInternal(inst, "optin", (zod) => zod.def.innerType._zod.optin === "defaulted" ? "defaulted" : "optional");
	inst._zod.optout = "optional";
	defineLazyInternal(inst, "values", (zod) => {
		const values = zod.def.innerType._zod.values;
		return values ? /* @__PURE__ */ new Set([...values, void 0]) : void 0;
	});
	defineLazyInternal(inst, "pattern", (zod) => {
		const pattern = zod.def.innerType._zod.pattern;
		return pattern ? new RegExp(`^(${cleanRegex(pattern.source)})?$`) : void 0;
	});
	inst._zod.parse = (payload, ctx) => {
		if (payload.value === void 0) {
			if (def.innerType._zod.optin !== "defaulted") return payload;
			const result = def.innerType._zod.run({
				value: payload.value,
				issues: []
			}, ctx);
			if (result instanceof Promise) return result.then((result) => handleOptionalResult(payload, result));
			return handleOptionalResult(payload, result);
		}
		return def.innerType._zod.run(payload, ctx);
	};
});
const $ZodExactOptional = /*@__PURE__*/ $constructor("$ZodExactOptional", (inst, def) => {
	$ZodOptional.init(inst, def);
	defineLazyInternal(inst, "values", (zod) => zod.def.innerType._zod.values);
	defineLazyInternal(inst, "pattern", (zod) => zod.def.innerType._zod.pattern);
	inst._zod.parse = (payload, ctx) => {
		return def.innerType._zod.run(payload, ctx);
	};
});
const $ZodNullable = /*@__PURE__*/ $constructor("$ZodNullable", (inst, def) => {
	$ZodType.init(inst, def);
	defineLazyInternal(inst, "optin", (zod) => zod.def.innerType._zod.optin);
	defineLazyInternal(inst, "optout", (zod) => zod.def.innerType._zod.optout);
	defineLazyInternal(inst, "pattern", (zod) => {
		const pattern = zod.def.innerType._zod.pattern;
		return pattern ? new RegExp(`^(${cleanRegex(pattern.source)}|null)$`) : void 0;
	});
	defineLazyInternal(inst, "values", (zod) => {
		return zod.def.innerType._zod.values ? /* @__PURE__ */ new Set([...zod.def.innerType._zod.values, null]) : void 0;
	});
	inst._zod.parse = (payload, ctx) => {
		if (payload.value === null) return payload;
		return def.innerType._zod.run(payload, ctx);
	};
});
const $ZodDefault = /*@__PURE__*/ $constructor("$ZodDefault", (inst, def) => {
	$ZodType.init(inst, def);
	inst._zod.optin = "defaulted";
	defineLazyInternal(inst, "values", (zod) => zod.def.innerType._zod.values);
	inst._zod.parse = (payload, ctx) => {
		if (ctx.direction === "backward") return def.innerType._zod.run(payload, ctx);
		if (payload.value === void 0) {
			payload.value = def.defaultValue;
			/**
			* $ZodDefault returns the default value immediately in forward direction.
			* It doesn't pass the default value into the validator ("prefault"). There's no reason to pass the default value through validation. The validity of the default is enforced by TypeScript statically. Otherwise, it's the responsibility of the user to ensure the default is valid. In the case of pipes with divergent in/out types, you can specify the default on the `in` schema of your ZodPipe to set a "prefault" for the pipe.   */
			return payload;
		}
		const result = def.innerType._zod.run(payload, ctx);
		if (result instanceof Promise) return result.then((result) => handleDefaultResult(result, def));
		return handleDefaultResult(result, def);
	};
});
function handleDefaultResult(payload, def) {
	if (payload.value === void 0) payload.value = def.defaultValue;
	return payload;
}
const $ZodPrefault = /*@__PURE__*/ $constructor("$ZodPrefault", (inst, def) => {
	$ZodType.init(inst, def);
	inst._zod.optin = "defaulted";
	defineLazyInternal(inst, "values", (zod) => zod.def.innerType._zod.values);
	inst._zod.parse = (payload, ctx) => {
		if (ctx.direction === "backward") return def.innerType._zod.run(payload, ctx);
		if (payload.value === void 0) payload.value = def.defaultValue;
		return def.innerType._zod.run(payload, ctx);
	};
});
const $ZodNonOptional = /*@__PURE__*/ $constructor("$ZodNonOptional", (inst, def) => {
	$ZodType.init(inst, def);
	defineLazyInternal(inst, "values", (zod) => {
		const v = zod.def.innerType._zod.values;
		return v ? new Set([...v].filter((x) => x !== void 0)) : void 0;
	});
	inst._zod.parse = (payload, ctx) => {
		const result = def.innerType._zod.run(payload, ctx);
		if (result instanceof Promise) return result.then((result) => handleNonOptionalResult(result, inst));
		return handleNonOptionalResult(result, inst);
	};
});
function handleNonOptionalResult(payload, inst) {
	if (!payload.issues.length && payload.value === void 0) payload.issues.push({
		code: "invalid_type",
		expected: "nonoptional",
		input: payload.value,
		inst
	});
	return payload;
}
function handleCatchResult(payload, result, def, ctx) {
	if (!result.issues.length) {
		payload.value = result.value;
		if (result.memo) payload.memo = true;
		return payload;
	}
	payload.value = def.catchValue({
		...result,
		value: payload.value,
		error: { issues: result.issues.map((iss) => finalizeIssue(iss, ctx, config())) },
		input: payload.value
	});
	return payload;
}
const $ZodCatch = /*@__PURE__*/ $constructor("$ZodCatch", (inst, def) => {
	$ZodType.init(inst, def);
	defineLazyInternal(inst, "optin", (zod) => zod.def.innerType._zod.optin === "defaulted" ? "defaulted" : "optional");
	defineLazyInternal(inst, "optout", (zod) => zod.def.innerType._zod.optout);
	defineLazyInternal(inst, "values", (zod) => zod.def.innerType._zod.values);
	inst._zod.parse = (payload, ctx) => {
		if (ctx.direction === "backward") return def.innerType._zod.run(payload, ctx);
		const result = def.innerType._zod.run({
			value: payload.value,
			issues: []
		}, ctx);
		if (result instanceof Promise) return result.then((result) => handleCatchResult(payload, result, def, ctx));
		return handleCatchResult(payload, result, def, ctx);
	};
});
const $ZodPipe = /*@__PURE__*/ $constructor("$ZodPipe", (inst, def) => {
	$ZodType.init(inst, def);
	defineLazyInternal(inst, "values", (zod) => zod.def.in._zod.values);
	defineLazyInternal(inst, "optin", (zod) => zod.def.in._zod.optin);
	defineLazyInternal(inst, "optout", (zod) => zod.def.out._zod.optout);
	defineLazyInternal(inst, "propValues", (zod) => zod.def.in._zod.propValues);
	inst._zod.parse = (payload, ctx) => {
		if (ctx.direction === "backward") {
			const right = def.out._zod.run(payload, ctx);
			if (right instanceof Promise) return right.then((right) => handlePipeResult(right, def.in, ctx));
			return handlePipeResult(right, def.in, ctx);
		}
		const left = def.in._zod.run(payload, ctx);
		if (left instanceof Promise) return left.then((left) => handlePipeResult(left, def.out, ctx));
		return handlePipeResult(left, def.out, ctx);
	};
});
function handlePipeResult(left, next, ctx) {
	if (left.issues.some((iss) => iss.code !== "unrecognized_keys")) {
		left.aborted = true;
		return left;
	}
	return next._zod.run({
		value: left.value,
		issues: left.issues
	}, ctx);
}
const $ZodReadonly = /*@__PURE__*/ $constructor("$ZodReadonly", (inst, def) => {
	$ZodType.init(inst, def);
	defineLazyInternal(inst, "propValues", (zod) => zod.def.innerType._zod.propValues);
	defineLazyInternal(inst, "values", (zod) => zod.def.innerType._zod.values);
	defineLazyInternal(inst, "optin", (zod) => zod.def.innerType?._zod?.optin);
	defineLazyInternal(inst, "optout", (zod) => zod.def.innerType?._zod?.optout);
	inst._zod.parse = (payload, ctx) => {
		if (ctx.direction === "backward") return def.innerType._zod.run(payload, ctx);
		const result = def.innerType._zod.run(payload, ctx);
		if (result instanceof Promise) return result.then(handleReadonlyResult);
		return handleReadonlyResult(result);
	};
});
function handleReadonlyResult(payload) {
	if (!payload.memo) payload.value = Object.freeze(payload.value);
	return payload;
}
const $ZodLazy = /*@__PURE__*/ $constructor("$ZodLazy", (inst, def) => {
	$ZodType.init(inst, def);
	defineLazy(inst._zod, "innerType", () => {
		const d = def;
		if (!d._cachedInner) d._cachedInner = def.getter();
		return d._cachedInner;
	});
	defineLazyInternal(inst, "pattern", (zod) => zod.innerType?._zod?.pattern);
	defineLazyInternal(inst, "propValues", (zod) => zod.innerType?._zod?.propValues);
	defineLazyInternal(inst, "optin", (zod) => zod.innerType?._zod?.optin ?? void 0);
	defineLazyInternal(inst, "optout", (zod) => zod.innerType?._zod?.optout ?? void 0);
	inst._zod.parse = (payload, ctx) => {
		return inst._zod.innerType._zod.run(payload, ctx);
	};
});
const $ZodCustom = /*@__PURE__*/ $constructor("$ZodCustom", (inst, def) => {
	$ZodCheck.init(inst, def);
	$ZodType.init(inst, def);
	inst._zod.parse = (payload, _) => {
		return payload;
	};
	inst._zod.check = (payload) => {
		const input = payload.value;
		const r = def.fn(input);
		if (r instanceof Promise) return r.then((r) => handleRefineResult(r, payload, input, inst));
		handleRefineResult(r, payload, input, inst);
	};
});
function handleRefineResult(result, payload, input, inst) {
	if (!result) {
		const _iss = {
			code: "custom",
			input,
			inst,
			path: [...inst._zod.def.path ?? []],
			continue: !inst._zod.def.abort
		};
		if (inst._zod.def.params) _iss.params = inst._zod.def.params;
		payload.issues.push(issue(_iss));
	}
}
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/memoizer.js
var $ZodCyclicError = class extends Error {
	constructor() {
		super(`Cannot parse a reference cycle that closes through a transform`);
		this.name = "ZodCyclicError";
	}
};
/** Keyed off the context object every schema in one parse call already shares. */
const STATE = "~memo";
const NO_ISSUES = [];
function cloneIssues(issues) {
	return issues.map((iss) => iss.path ? {
		...iss,
		path: iss.path.slice()
	} : { ...iss });
}
const recursive = /*@__PURE__*/ new WeakMap();
/** Whether this schema's subtree contains a cycle, so one parse can re-enter it. */
function isRecursive(inst, stack) {
	const cached = recursive.get(inst);
	if (cached !== void 0) return cached;
	if (stack.has(inst)) return true;
	stack.add(inst);
	let result = false;
	const check = (child) => {
		if (!result && child?._zod && isRecursive(child, stack)) result = true;
	};
	const def = inst._zod.def;
	switch (def.type) {
		case "object":
			for (const key of Reflect.ownKeys(def.shape)) check(def.shape[key]);
			check(def.catchall);
			break;
		case "array":
			check(def.element);
			break;
		case "tuple":
			for (const el of def.items) check(el);
			check(def.rest);
			break;
		case "record":
		case "map":
			check(def.keyType);
			check(def.valueType);
			break;
		case "set":
			check(def.valueType);
			break;
		case "union":
			for (const el of def.options) check(el);
			break;
		case "intersection":
			check(def.left);
			check(def.right);
			break;
		case "optional":
		case "nullable":
		case "default":
		case "prefault":
		case "catch":
		case "readonly":
		case "nonoptional":
		case "promise":
		case "success":
			check(def.innerType);
			break;
		case "pipe":
			check(def.in);
			check(def.out);
			break;
		case "function":
			check(def.input);
			check(def.output);
			break;
		case "lazy":
			check(inst._zod.innerType);
			break;
		case "template_literal":
		case "string":
		case "number":
		case "int":
		case "boolean":
		case "bigint":
		case "symbol":
		case "undefined":
		case "null":
		case "void":
		case "never":
		case "any":
		case "unknown":
		case "date":
		case "nan":
		case "enum":
		case "literal":
		case "file":
		case "transform":
		case "custom": break;
		default: for (const key in def) {
			const desc = Object.getOwnPropertyDescriptor(def, key);
			if (!desc || desc.get) continue;
			const value = desc.value;
			if (!value || typeof value !== "object") continue;
			if (value._zod) check(value);
			else if (Array.isArray(value)) for (const el of value) check(el);
		}
	}
	stack.delete(inst);
	recursive.set(inst, result);
	return result;
}
function bucketFor(state, inst) {
	let bucket = state.buckets.get(inst);
	if (!bucket) {
		bucket = /* @__PURE__ */ new Map();
		state.buckets.set(inst, bucket);
	}
	return bucket;
}
let handoff;
const open = [];
const memo = {
	alloc(_inst, payload, empty) {
		const bucket = handoff;
		if (!bucket) return empty;
		handoff = void 0;
		const entry = {
			value: empty,
			issues: null
		};
		bucket.set(payload.value, entry);
		open.push(entry);
		return empty;
	},
	guard(inst) {
		var _a;
		(_a = inst._zod).deferred ?? (_a.deferred = []);
		inst._zod.deferred.push(() => {
			const base = inst._zod.parse;
			const wrapped = (payload, ctx) => {
				if (ctx.direction !== "backward" && isBackEdge(ctx, payload.value)) throw new $ZodCyclicError();
				return base(payload, ctx);
			};
			inst._zod.parse = wrapped;
			if (inst._zod.run === base) inst._zod.run = wrapped;
		});
	},
	attach(inst) {
		var _a;
		let isRecursiveInst;
		let lastCtx;
		let lastBucket;
		(_a = inst._zod).deferred ?? (_a.deferred = []);
		inst._zod.deferred.push(() => {
			const base = inst._zod.parse;
			const wrapped = (payload, ctx) => {
				if (isRecursiveInst === void 0) {
					isRecursiveInst = isRecursive(inst, /* @__PURE__ */ new Set());
					if (!isRecursiveInst) {
						inst._zod.parse = base;
						if (inst._zod.run === wrapped) inst._zod.run = base;
						return base(payload, ctx);
					}
				}
				const input = payload.value;
				if (input === null || typeof input !== "object") return base(payload, ctx);
				let state = ctx[STATE];
				if (!state) {
					state = {
						buckets: /* @__PURE__ */ new Map(),
						backEdges: void 0
					};
					ctx[STATE] = state;
				}
				let bucket;
				if (lastCtx === ctx) bucket = lastBucket;
				else {
					bucket = bucketFor(state, inst);
					lastCtx = ctx;
					lastBucket = bucket;
				}
				const hit = bucket.get(input);
				if (hit) {
					payload.value = hit.value;
					if (hit.issues) {
						if (hit.issues.length) payload.issues.push(...cloneIssues(hit.issues));
					} else {
						payload.memo = true;
						state.backEdges ?? (state.backEdges = /* @__PURE__ */ new Set());
						state.backEdges.add(hit.value);
					}
					return payload;
				}
				handoff = bucket;
				const depth = open.length;
				const result = base(payload, ctx);
				handoff = void 0;
				const entry = open.length > depth ? open.pop() : void 0;
				if (result instanceof Promise) return result.then((r) => {
					if (entry) entry.issues = r.issues.length ? cloneIssues(r.issues) : NO_ISSUES;
					return r;
				});
				if (entry) entry.issues = result.issues.length ? cloneIssues(result.issues) : NO_ISSUES;
				return result;
			};
			inst._zod.parse = wrapped;
			if (inst._zod.run === base) inst._zod.run = wrapped;
		});
	}
};
/** The memoizer that gives containers cycle support. `zod` installs it by default; `zod/mini` opts in with `config({ memoizer: memoizer() })`. */
function memoizer() {
	return memo;
}
/** Whether this value is a node a back-edge resolved to before it finished. */
function isBackEdge(ctx, value) {
	const backEdges = ctx[STATE]?.backEdges;
	return backEdges !== void 0 && value !== null && typeof value === "object" && backEdges.has(value);
}
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/locales/en.js
const error = () => {
	const Sizable = {
		string: {
			unit: "characters",
			verb: "to have"
		},
		file: {
			unit: "bytes",
			verb: "to have"
		},
		array: {
			unit: "items",
			verb: "to have"
		},
		set: {
			unit: "items",
			verb: "to have"
		},
		map: {
			unit: "entries",
			verb: "to have"
		}
	};
	function getSizing(origin) {
		return Sizable[origin] ?? null;
	}
	const FormatDictionary = {
		regex: "input",
		email: "email address",
		url: "URL",
		emoji: "emoji",
		uuid: "UUID",
		uuidv4: "UUIDv4",
		uuidv6: "UUIDv6",
		nanoid: "nanoid",
		guid: "GUID",
		cuid: "cuid",
		cuid2: "cuid2",
		ulid: "ULID",
		xid: "XID",
		ksuid: "KSUID",
		datetime: "ISO datetime",
		date: "ISO date",
		time: "ISO time",
		duration: "ISO duration",
		ipv4: "IPv4 address",
		ipv6: "IPv6 address",
		mac: "MAC address",
		cidrv4: "IPv4 range",
		cidrv6: "IPv6 range",
		base64: "base64-encoded string",
		base64url: "base64url-encoded string",
		json_string: "JSON string",
		e164: "E.164 number",
		credit_card: "credit card number",
		jwt: "JWT",
		template_literal: "input"
	};
	const TypeDictionary = { nan: "NaN" };
	function getTypeName(type, input) {
		if (type === "number" && typeof input === "number" && !Number.isFinite(input)) return String(input);
		return TypeDictionary[type] ?? type;
	}
	return (issue) => {
		switch (issue.code) {
			case "invalid_type": return `Invalid input: expected ${getTypeName(issue.expected)}, received ${getTypeName(parsedType(issue.input), issue.input)}`;
			case "invalid_value":
				if (issue.values.length === 1) return `Invalid input: expected ${stringifyPrimitive(issue.values[0])}`;
				return `Invalid option: expected one of ${joinValues(issue.values, "|")}`;
			case "too_big": {
				const adj = issue.exact ? "exactly " : issue.inclusive ? "<=" : "<";
				const sizing = getSizing(issue.origin);
				if (sizing) return `Too big: expected ${issue.origin ?? "value"} to have ${adj}${issue.maximum.toString()} ${sizing.unit ?? "elements"}`;
				return `Too big: expected ${issue.origin ?? "value"} to be ${adj}${issue.maximum.toString()}`;
			}
			case "too_small": {
				const adj = issue.exact ? "exactly " : issue.inclusive ? ">=" : ">";
				const sizing = getSizing(issue.origin);
				if (sizing) return `Too small: expected ${issue.origin} to have ${adj}${issue.minimum.toString()} ${sizing.unit}`;
				return `Too small: expected ${issue.origin} to be ${adj}${issue.minimum.toString()}`;
			}
			case "invalid_format": {
				const _issue = issue;
				if (_issue.format === "starts_with") return `Invalid string: must start with "${_issue.prefix}"`;
				if (_issue.format === "ends_with") return `Invalid string: must end with "${_issue.suffix}"`;
				if (_issue.format === "includes") return `Invalid string: must include "${_issue.includes}"`;
				if (_issue.format === "regex") return `Invalid string: must match pattern ${_issue.pattern}`;
				return `Invalid ${FormatDictionary[_issue.format] ?? issue.format}`;
			}
			case "not_multiple_of": return `Invalid number: must be a multiple of ${issue.divisor}`;
			case "unrecognized_keys": return `Unrecognized key${issue.keys.length > 1 ? "s" : ""}: ${joinValues(issue.keys, ", ")}`;
			case "invalid_key": return `Invalid key in ${issue.origin}`;
			case "invalid_union":
				if (issue.options && Array.isArray(issue.options) && issue.options.length > 0) return `Invalid discriminator value. Expected ${issue.options.map((o) => `'${o}'`).join(" | ")}`;
				if (issue.inclusive === false) return "Invalid input: more than one option matched";
				return "Invalid input";
			case "invalid_element": return `Invalid value in ${issue.origin}`;
			default: return `Invalid input`;
		}
	};
};
function en_default() {
	return { localeError: error() };
}
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/registries.js
var _a;
var $ZodRegistry = class {
	constructor() {
		this._map = /* @__PURE__ */ new WeakMap();
		this._idmap = /* @__PURE__ */ new Map();
	}
	add(schema, ..._meta) {
		const meta = _meta[0];
		this._map.set(schema, meta);
		if (meta && typeof meta === "object" && "id" in meta) this._idmap.set(meta.id, schema);
		return this;
	}
	clear() {
		this._map = /* @__PURE__ */ new WeakMap();
		this._idmap = /* @__PURE__ */ new Map();
		return this;
	}
	remove(schema) {
		const meta = this._map.get(schema);
		if (meta && typeof meta === "object" && "id" in meta) this._idmap.delete(meta.id);
		this._map.delete(schema);
		return this;
	}
	get(schema) {
		const p = schema._zod.parent;
		if (p) {
			const pm = { ...this.get(p) ?? {} };
			delete pm.id;
			const f = {
				...pm,
				...this._map.get(schema)
			};
			return Object.keys(f).length ? f : void 0;
		}
		return this._map.get(schema);
	}
	has(schema) {
		return this._map.has(schema);
	}
};
function registry() {
	return new $ZodRegistry();
}
(_a = globalThis).__zod_globalRegistry ?? (_a.__zod_globalRegistry = registry());
const globalRegistry = globalThis.__zod_globalRegistry;
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/api.js
// @__NO_SIDE_EFFECTS__
function _string(Class, params) {
	return new Class({
		type: "string",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _email(Class, params) {
	return new Class({
		type: "string",
		format: "email",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _guid(Class, params) {
	return new Class({
		type: "string",
		format: "guid",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _uuid(Class, params) {
	return new Class({
		type: "string",
		format: "uuid",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _uuidv4(Class, params) {
	return new Class({
		type: "string",
		format: "uuid",
		check: "string_format",
		abort: false,
		version: "v4",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _uuidv6(Class, params) {
	return new Class({
		type: "string",
		format: "uuid",
		check: "string_format",
		abort: false,
		version: "v6",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _uuidv7(Class, params) {
	return new Class({
		type: "string",
		format: "uuid",
		check: "string_format",
		abort: false,
		version: "v7",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _url(Class, params) {
	return new Class({
		type: "string",
		format: "url",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _emoji(Class, params) {
	return new Class({
		type: "string",
		format: "emoji",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _nanoid(Class, params) {
	return new Class({
		type: "string",
		format: "nanoid",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
/**
* @deprecated CUID v1 is deprecated by its authors due to information leakage
* (timestamps embedded in the id). Use {@link _cuid2} instead.
* See https://github.com/paralleldrive/cuid.
*/
// @__NO_SIDE_EFFECTS__
function _cuid(Class, params) {
	return new Class({
		type: "string",
		format: "cuid",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _cuid2(Class, params) {
	return new Class({
		type: "string",
		format: "cuid2",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _ulid(Class, params) {
	return new Class({
		type: "string",
		format: "ulid",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _xid(Class, params) {
	return new Class({
		type: "string",
		format: "xid",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _ksuid(Class, params) {
	return new Class({
		type: "string",
		format: "ksuid",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _ipv4(Class, params) {
	return new Class({
		type: "string",
		format: "ipv4",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _ipv6(Class, params) {
	return new Class({
		type: "string",
		format: "ipv6",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _cidrv4(Class, params) {
	return new Class({
		type: "string",
		format: "cidrv4",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _cidrv6(Class, params) {
	return new Class({
		type: "string",
		format: "cidrv6",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _base64(Class, params) {
	return new Class({
		type: "string",
		format: "base64",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _base64url(Class, params) {
	return new Class({
		type: "string",
		format: "base64url",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _e164(Class, params) {
	return new Class({
		type: "string",
		format: "e164",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _jwt(Class, params) {
	return new Class({
		type: "string",
		format: "jwt",
		check: "string_format",
		abort: false,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _isoDateTime(Class, params) {
	return new Class({
		type: "string",
		format: "datetime",
		check: "string_format",
		offset: false,
		local: false,
		precision: null,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _isoDate(Class, params) {
	return new Class({
		type: "string",
		format: "date",
		check: "string_format",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _isoTime(Class, params) {
	return new Class({
		type: "string",
		format: "time",
		check: "string_format",
		precision: null,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _isoDuration(Class, params) {
	return new Class({
		type: "string",
		format: "duration",
		check: "string_format",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _number(Class, params) {
	return new Class({
		type: "number",
		checks: [],
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _int(Class, params) {
	return new Class({
		type: "number",
		check: "number_format",
		abort: false,
		format: "safeint",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _boolean(Class, params) {
	return new Class({
		type: "boolean",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _null$1(Class, params) {
	return new Class({
		type: "null",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _unknown(Class) {
	return new Class({ type: "unknown" });
}
// @__NO_SIDE_EFFECTS__
function _never(Class, params) {
	return new Class({
		type: "never",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _lt(value, params) {
	return new $ZodCheckLessThan({
		check: "less_than",
		...normalizeParams(params),
		value,
		inclusive: false
	});
}
// @__NO_SIDE_EFFECTS__
function _lte(value, params) {
	return new $ZodCheckLessThan({
		check: "less_than",
		...normalizeParams(params),
		value,
		inclusive: true
	});
}
// @__NO_SIDE_EFFECTS__
function _gt(value, params) {
	return new $ZodCheckGreaterThan({
		check: "greater_than",
		...normalizeParams(params),
		value,
		inclusive: false
	});
}
// @__NO_SIDE_EFFECTS__
function _gte(value, params) {
	return new $ZodCheckGreaterThan({
		check: "greater_than",
		...normalizeParams(params),
		value,
		inclusive: true
	});
}
// @__NO_SIDE_EFFECTS__
function _multipleOf(value, params) {
	return new $ZodCheckMultipleOf({
		check: "multiple_of",
		...normalizeParams(params),
		value
	});
}
// @__NO_SIDE_EFFECTS__
function _maxLength(maximum, params) {
	return new $ZodCheckMaxLength({
		check: "max_length",
		...normalizeParams(params),
		maximum
	});
}
// @__NO_SIDE_EFFECTS__
function _minLength(minimum, params) {
	return new $ZodCheckMinLength({
		check: "min_length",
		...normalizeParams(params),
		minimum
	});
}
// @__NO_SIDE_EFFECTS__
function _length(length, params) {
	return new $ZodCheckLengthEquals({
		check: "length_equals",
		...normalizeParams(params),
		length
	});
}
// @__NO_SIDE_EFFECTS__
function _regex(pattern, params) {
	return new $ZodCheckRegex({
		check: "string_format",
		format: "regex",
		...normalizeParams(params),
		pattern
	});
}
// @__NO_SIDE_EFFECTS__
function _lowercase(params) {
	return new $ZodCheckLowerCase({
		check: "string_format",
		format: "lowercase",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _uppercase(params) {
	return new $ZodCheckUpperCase({
		check: "string_format",
		format: "uppercase",
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _includes(includes, params) {
	return new $ZodCheckIncludes({
		check: "string_format",
		format: "includes",
		...normalizeParams(params),
		includes
	});
}
// @__NO_SIDE_EFFECTS__
function _startsWith(prefix, params) {
	return new $ZodCheckStartsWith({
		check: "string_format",
		format: "starts_with",
		...normalizeParams(params),
		prefix
	});
}
// @__NO_SIDE_EFFECTS__
function _endsWith(suffix, params) {
	return new $ZodCheckEndsWith({
		check: "string_format",
		format: "ends_with",
		...normalizeParams(params),
		suffix
	});
}
// @__NO_SIDE_EFFECTS__
function _overwrite(tx) {
	return new $ZodCheckOverwrite({
		check: "overwrite",
		tx
	});
}
// @__NO_SIDE_EFFECTS__
function _normalize(form) {
	return /* @__PURE__ */ _overwrite((input) => input.normalize(form));
}
// @__NO_SIDE_EFFECTS__
function _trim() {
	return /* @__PURE__ */ _overwrite((input) => input.trim());
}
// @__NO_SIDE_EFFECTS__
function _toLowerCase() {
	return /* @__PURE__ */ _overwrite((input) => input.toLowerCase());
}
// @__NO_SIDE_EFFECTS__
function _toUpperCase() {
	return /* @__PURE__ */ _overwrite((input) => input.toUpperCase());
}
// @__NO_SIDE_EFFECTS__
function _slugify() {
	return /* @__PURE__ */ _overwrite((input) => slugify(input));
}
// @__NO_SIDE_EFFECTS__
function _array(Class, element, params) {
	return new Class({
		type: "array",
		element,
		...normalizeParams(params)
	});
}
// @__NO_SIDE_EFFECTS__
function _refine(Class, fn, _params) {
	return new Class({
		type: "custom",
		check: "custom",
		fn,
		...normalizeParams(_params)
	});
}
// @__NO_SIDE_EFFECTS__
function _superRefine(fn, params) {
	const ch = /* @__PURE__ */ _check((payload) => {
		payload.addIssue = (issue$2) => {
			if (typeof issue$2 === "string") payload.issues.push(issue(issue$2, payload.value, ch._zod.def));
			else {
				const _issue = issue$2;
				if (_issue.fatal) _issue.continue = false;
				_issue.code ?? (_issue.code = "custom");
				if (!("input" in _issue)) _issue.input = payload.value;
				_issue.inst ?? (_issue.inst = ch);
				_issue.continue ?? (_issue.continue = !ch._zod.def.abort);
				payload.issues.push(issue(_issue));
			}
		};
		return fn(payload.value, payload);
	}, params);
	return ch;
}
// @__NO_SIDE_EFFECTS__
function _check(fn, params) {
	const ch = new $ZodCheck({
		check: "custom",
		...normalizeParams(params)
	});
	ch._zod.check = fn;
	return ch;
}
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/to-json-schema.js
function assignProps(target, ...sources) {
	for (const source of sources) for (const key of Reflect.ownKeys(source)) if (Object.prototype.propertyIsEnumerable.call(source, key)) assignProp(target, key, source[key]);
	return target;
}
function initializeContext(params) {
	let target = params?.target ?? "draft-2020-12";
	if (target === "draft-4") target = "draft-04";
	if (target === "draft-7") target = "draft-07";
	return {
		processors: params.processors ?? {},
		metadataRegistry: params?.metadata ?? globalRegistry,
		target,
		unrepresentable: params?.unrepresentable ?? "throw",
		override: params?.override ?? (() => {}),
		io: params?.io ?? "output",
		counter: 0,
		seen: /* @__PURE__ */ new Map(),
		sharedDefsExtractedFor: void 0,
		sharedEmitDoneFor: void 0,
		cycles: params?.cycles ?? "ref",
		reused: params?.reused ?? "inline",
		intersections: [],
		deferred: [],
		external: params?.external ?? void 0
	};
}
/**
* Applies the `unrepresentable` setting at a site that has no JSON Schema equivalent. Throws
* `message` unless the setting (or the handler's return value) says otherwise. Returns `true` if a
* custom JSON Schema was written into `json`, in which case the caller must not write its own.
*/
function handleUnrepresentable(schema, ctx, json, params, message) {
	const result = typeof ctx.unrepresentable === "function" ? ctx.unrepresentable({
		zodSchema: schema,
		path: params.path,
		message
	}) : ctx.unrepresentable;
	if (result === "any") return false;
	if (result === void 0 || result === "throw") throw new Error(message);
	Object.assign(json, result);
	return true;
}
function process$1(schema, ctx, _params = {
	path: [],
	schemaPath: []
}) {
	var _a;
	const def = schema._zod.def;
	const seen = ctx.seen.get(schema);
	if (seen) {
		seen.count++;
		if (_params.schemaPath.includes(schema)) seen.cycle = _params.path;
		return seen.schema;
	}
	const result = {
		schema: {},
		count: 1,
		cycle: void 0,
		path: _params.path
	};
	ctx.seen.set(schema, result);
	ctx.sharedDefsExtractedFor = void 0;
	ctx.sharedEmitDoneFor = void 0;
	const overrideSchema = schema._zod.toJSONSchema?.();
	if (overrideSchema) result.schema = overrideSchema;
	else {
		const params = {
			..._params,
			schemaPath: [..._params.schemaPath, schema],
			path: _params.path
		};
		if (schema._zod.processJSONSchema) schema._zod.processJSONSchema(ctx, result.schema, params);
		else {
			const _json = result.schema;
			const processor = ctx.processors[def.type];
			if (!processor) throw new Error(`[toJSONSchema]: Non-representable type encountered: ${def.type}`);
			processor(schema, ctx, _json, params);
		}
		const parent = schema._zod.parent;
		if (parent) {
			if (!result.ref) result.ref = parent;
			process$1(parent, ctx, params);
			ctx.seen.get(parent).isParent = true;
		}
	}
	const meta = ctx.metadataRegistry.get(schema);
	if (meta) assignProps(result.schema, meta);
	if (ctx.io === "input" && isTransforming(schema)) {
		delete result.schema.examples;
		delete result.schema.default;
	}
	if (ctx.io === "input" && "_prefault" in result.schema) (_a = result.schema).default ?? (_a.default = result.schema._prefault);
	delete result.schema._prefault;
	return ctx.seen.get(schema).schema;
}
function encodeJSONPointerSegment(segment) {
	return segment.replace(/~/g, "~0").replace(/\//g, "~1");
}
function extractDefs(ctx, schema) {
	const root = ctx.seen.get(schema);
	if (!root) throw new Error("Unprocessed schema. This is a bug in Zod.");
	if (ctx.external && ctx.sharedDefsExtractedFor === ctx.external) return;
	const idToSchema = /* @__PURE__ */ new Map();
	for (const entry of ctx.seen.entries()) {
		const id = ctx.metadataRegistry.get(entry[0])?.id;
		if (id) {
			const existing = idToSchema.get(id);
			if (existing && existing !== entry[0]) throw new Error(`Duplicate schema id "${id}" detected during JSON Schema conversion. Two different schemas cannot share the same id when converted together.`);
			idToSchema.set(id, entry[0]);
		}
	}
	const makeURI = (entry) => {
		const defsSegment = ctx.target === "draft-2020-12" ? "$defs" : "definitions";
		if (ctx.external) {
			const externalId = ctx.external.registry.get(entry[0])?.id;
			const uriGenerator = ctx.external.uri ?? ((id) => id);
			if (externalId) return { ref: uriGenerator(externalId) };
			const id = entry[1].defId ?? entry[1].schema.id ?? `schema${ctx.counter++}`;
			entry[1].defId = id;
			return {
				defId: id,
				ref: `${uriGenerator("__shared")}#/${defsSegment}/${encodeJSONPointerSegment(id)}`
			};
		}
		const uriPrefix = `#`;
		const defUriPrefix = `${uriPrefix}/${defsSegment}/`;
		if (entry[1] === root && !entry[1].schema.id) return { ref: uriPrefix };
		const defId = entry[1].schema.id ?? `__schema${ctx.counter++}`;
		return {
			defId,
			ref: defUriPrefix + encodeJSONPointerSegment(defId)
		};
	};
	const extractToDef = (entry) => {
		if (entry[1].schema.$ref) return;
		const seen = entry[1];
		const { ref, defId } = makeURI(entry);
		seen.def = { ...seen.schema };
		if (defId) seen.defId = defId;
		const schema = seen.schema;
		for (const key in schema) delete schema[key];
		schema.$ref = ref;
	};
	if (ctx.cycles === "throw") for (const entry of ctx.seen.entries()) {
		const seen = entry[1];
		if (seen.cycle) throw new Error(`Cycle detected: #/${seen.cycle?.join("/")}/<root>

Set the \`cycles\` parameter to \`"ref"\` to resolve cyclical schemas with defs.`);
	}
	for (const entry of ctx.seen.entries()) {
		const seen = entry[1];
		if (schema === entry[0]) {
			extractToDef(entry);
			continue;
		}
		if (ctx.external) {
			const ext = ctx.external.registry.get(entry[0])?.id;
			if (schema !== entry[0] && ext) {
				extractToDef(entry);
				continue;
			}
		}
		if (ctx.metadataRegistry.get(entry[0])?.id) {
			extractToDef(entry);
			continue;
		}
		if (seen.cycle) {
			extractToDef(entry);
			continue;
		}
		if (seen.count > 1) {
			if (ctx.reused === "ref") {
				extractToDef(entry);
				continue;
			}
		}
	}
	if (ctx.external) ctx.sharedDefsExtractedFor = ctx.external;
}
/** Rewrites `anyOf: [{type: "a"}, {type: "b"}]` to `type: ["a", "b"]`, which every JSON Schema draft treats as equivalent and most consumers render far better for the nullable case. Only branches that are a bare type assertion qualify — anything carrying a constraint, `$ref`, `const` or metadata is left alone. Runs after `flattenRef`, so a branch an override decorated or `$defs` extraction turned into a `$ref` is no longer bare and correctly stays in `anyOf`. `oneOf` is excluded: `integer` and `number` overlap, so "exactly one" and "at least one" are not the same there. OpenAPI 3.0 is excluded: its `type` must be a single string. */
function compactTypeUnion(schema) {
	const options = schema.anyOf;
	if (!Array.isArray(options) || options.length === 0 || schema.type !== void 0) return;
	const types = [];
	for (const option of options) {
		if (!option || typeof option !== "object") return;
		compactTypeUnion(option);
		const keys = Object.keys(option);
		if (keys.length !== 1 || keys[0] !== "type") return;
		const type = option.type;
		for (const member of Array.isArray(type) ? type : [type]) {
			if (typeof member !== "string") return;
			if (!types.includes(member)) types.push(member);
		}
	}
	delete schema.anyOf;
	schema.type = types.length === 1 ? types[0] : types;
}
/** Keywords `foldIntersection` knows how to combine. Anything else — `$ref`, `patternProperties`,
* an annotation like `description` — makes a member unfoldable, so a constraint this does not
* understand leaves the `allOf` alone instead of being silently dropped or misattributed. */
const FOLDABLE_KEYS = /* @__PURE__ */ new Set([
	"type",
	"properties",
	"required",
	"additionalProperties"
]);
const UNION_KEYS = ["oneOf", "anyOf"];
/** A member's constraint on a key it does not declare itself. A `catchall` states one; `false`, an absent `additionalProperties`, and the empty schema a loose object emits state nothing. */
function undeclaredConstraint(member) {
	const extra = member.additionalProperties;
	if (extra === void 0 || extra === false || typeof extra !== "object" || extra === null) return null;
	return Object.keys(extra).length ? extra : null;
}
/** Combines object members into the single object they describe together, or returns `null` if any of them carries a keyword outside {@link FOLDABLE_KEYS}. */
function foldObjects(members) {
	const objects = [];
	for (const member of members) {
		if (typeof member !== "object" || member.type !== "object") return null;
		for (const key in member) if (!FOLDABLE_KEYS.has(key)) return null;
		objects.push(member);
	}
	const properties = {};
	const required = /* @__PURE__ */ new Set();
	for (const object of objects) {
		for (const key in object.properties) {
			if (Object.prototype.hasOwnProperty.call(properties, key)) continue;
			const parts = [];
			for (const other of objects) {
				const part = other.properties?.[key] ?? undeclaredConstraint(other);
				if (part === null || part === void 0) continue;
				if (!parts.some((seen) => JSON.stringify(seen) === JSON.stringify(part))) parts.push(part);
			}
			assignProp(properties, key, parts.length === 1 ? parts[0] : foldObjects(parts) ?? { allOf: parts });
		}
		for (const key of object.required ?? []) required.add(key);
	}
	const folded = {
		type: "object",
		properties
	};
	if (required.size) folded.required = [...required];
	if (objects.every((object) => object.additionalProperties === false)) folded.additionalProperties = false;
	else {
		const constraints = [];
		for (const object of objects) {
			const constraint = undeclaredConstraint(object);
			if (constraint && !constraints.some((seen) => JSON.stringify(seen) === JSON.stringify(constraint))) constraints.push(constraint);
		}
		if (constraints.length === 1) folded.additionalProperties = constraints[0];
		else if (constraints.length > 1) folded.additionalProperties = { allOf: constraints };
	}
	return folded;
}
/** `additionalProperties` in an `allOf` member sees only that member's own `properties`, so two
* closed object members reject each other's keys and the schema validates nothing. Zod's parser
* pools the key sets instead — `handleIntersectionResults` reports a key as unrecognized only when
* *every* side rejects it — so the emitted schema has to pool them too, and folding the members
* into one object is the encoding that says so on every target.
*
* This runs from `finalize`, after `extractDefs`, which is what keeps it clear of the `$ref`
* machinery: a member extracted into `$defs` is already a `$ref` by now and declines to fold, so it
* keeps its reference and its own closedness rather than being inlined as a stale copy. */
function foldIntersection(json) {
	const allOf = json.allOf;
	if (!Array.isArray(allOf) || allOf.length < 2) return;
	for (const key of FOLDABLE_KEYS) if (key in json) return;
	const unions = allOf.filter((m) => UNION_KEYS.some((k) => Array.isArray(m[k])));
	let folded = null;
	if (!unions.length) folded = foldObjects(allOf);
	else {
		const union = unions[0];
		const keyword = UNION_KEYS.find((k) => Array.isArray(union[k]));
		if (Object.keys(union).length !== 1) return;
		const rest = allOf.filter((m) => m !== union);
		const branches = union[keyword].map((branch) => foldObjects([...rest, branch]));
		if (branches.some((b) => !b)) return;
		folded = { [keyword]: branches };
	}
	if (!folded) return;
	delete json.allOf;
	assignProps(json, folded);
}
function finalize(ctx, schema) {
	const root = ctx.seen.get(schema);
	if (!root) throw new Error("Unprocessed schema. This is a bug in Zod.");
	const flattenRef = (zodSchema) => {
		const seen = ctx.seen.get(zodSchema);
		if (seen.ref === null) return;
		const schema = seen.def ?? seen.schema;
		const _cached = { ...schema };
		const ref = seen.ref;
		seen.ref = null;
		if (ref) {
			flattenRef(ref);
			const refSeen = ctx.seen.get(ref);
			const refSchema = refSeen.schema;
			if (refSchema.$ref && (ctx.target === "draft-07" || ctx.target === "draft-04" || ctx.target === "openapi-3.0")) {
				schema.allOf = schema.allOf ?? [];
				schema.allOf.push(refSchema);
			} else assignProps(schema, refSchema);
			assignProps(schema, _cached);
			if (zodSchema._zod.parent === ref) for (const key in schema) {
				if (key === "$ref" || key === "allOf") continue;
				if (!(key in _cached)) delete schema[key];
			}
			if (refSchema.$ref && refSeen.def) for (const key in schema) {
				if (key === "$ref" || key === "allOf") continue;
				if (key in refSeen.def && JSON.stringify(schema[key]) === JSON.stringify(refSeen.def[key])) delete schema[key];
			}
		}
		const parent = zodSchema._zod.parent;
		if (parent && parent !== ref) {
			flattenRef(parent);
			const parentSeen = ctx.seen.get(parent);
			if (parentSeen?.schema.$ref) {
				schema.$ref = parentSeen.schema.$ref;
				if (parentSeen.def) for (const key in schema) {
					if (key === "$ref" || key === "allOf") continue;
					if (key in parentSeen.def && JSON.stringify(schema[key]) === JSON.stringify(parentSeen.def[key])) delete schema[key];
				}
			}
		}
		ctx.override({
			zodSchema,
			jsonSchema: schema,
			path: seen.path ?? []
		});
	};
	if (!ctx.external || ctx.sharedEmitDoneFor !== ctx.external) {
		for (const entry of [...ctx.seen.entries()].reverse()) flattenRef(entry[0]);
		if (ctx.target !== "openapi-3.0") for (const entry of ctx.seen.entries()) compactTypeUnion(entry[1].def ?? entry[1].schema);
		for (const rewrite of ctx.deferred) rewrite();
		if (ctx.intersections.length) {
			const carriers = /* @__PURE__ */ new Map();
			for (const seen of ctx.seen.values()) for (const json of [seen.schema, seen.def]) {
				const allOf = json?.allOf;
				if (!Array.isArray(allOf)) continue;
				const existing = carriers.get(allOf);
				if (existing) existing.push(json);
				else carriers.set(allOf, [json]);
			}
			for (const allOf of ctx.intersections) for (const json of carriers.get(allOf) ?? []) foldIntersection(json);
		}
	}
	const result = {};
	if (ctx.target === "draft-2020-12") result.$schema = "https://json-schema.org/draft/2020-12/schema";
	else if (ctx.target === "draft-07") result.$schema = "http://json-schema.org/draft-07/schema#";
	else if (ctx.target === "draft-04") result.$schema = "http://json-schema.org/draft-04/schema#";
	else if (ctx.target === "openapi-3.0") {}
	if (ctx.external?.uri) {
		const id = ctx.external.registry.get(schema)?.id;
		if (!id) throw new Error("Schema is missing an `id` property");
		result.$id = ctx.external.uri(id);
	}
	assignProps(result, root.defId ? root.schema : root.def ?? root.schema);
	const rootMetaId = ctx.metadataRegistry.get(schema)?.id;
	if (rootMetaId !== void 0 && result.id === rootMetaId) delete result.id;
	const defs = ctx.external?.defs ?? {};
	if (!ctx.external || ctx.sharedEmitDoneFor !== ctx.external) for (const entry of ctx.seen.entries()) {
		const seen = entry[1];
		if (seen.def && seen.defId) {
			if (seen.def.id === seen.defId) delete seen.def.id;
			assignProp(defs, seen.defId, seen.def);
		}
	}
	if (ctx.external) ctx.sharedEmitDoneFor = ctx.external;
	if (ctx.external) {} else if (Object.keys(defs).length > 0) {
		if (ctx.target === "draft-2020-12") result.$defs = defs;
		else result.definitions = defs;
	}
	try {
		const finalized = JSON.parse(JSON.stringify(result));
		Object.defineProperty(finalized, "~standard", {
			value: {
				...schema["~standard"],
				jsonSchema: {
					input: createStandardJSONSchemaMethod(schema, "input", ctx.processors),
					output: createStandardJSONSchemaMethod(schema, "output", ctx.processors)
				}
			},
			enumerable: false,
			writable: false
		});
		return finalized;
	} catch (_err) {
		throw new Error("Error converting schema to JSON.");
	}
}
function isTransforming(_schema, _ctx) {
	const ctx = _ctx ?? { seen: /* @__PURE__ */ new Set() };
	if (ctx.seen.has(_schema)) return false;
	ctx.seen.add(_schema);
	const def = _schema._zod.def;
	if (def.type === "transform") return true;
	if (def.type === "array") return isTransforming(def.element, ctx);
	if (def.type === "set") return isTransforming(def.valueType, ctx);
	if (def.type === "lazy") return isTransforming(def.getter(), ctx);
	if (def.type === "promise" || def.type === "optional" || def.type === "nonoptional" || def.type === "nullable" || def.type === "readonly" || def.type === "default" || def.type === "prefault" || def.type === "catch") return isTransforming(def.innerType, ctx);
	if (def.type === "intersection") return isTransforming(def.left, ctx) || isTransforming(def.right, ctx);
	if (def.type === "record" || def.type === "map") return isTransforming(def.keyType, ctx) || isTransforming(def.valueType, ctx);
	if (def.type === "pipe") {
		if (_schema._zod.traits.has("$ZodCodec")) return true;
		return isTransforming(def.in, ctx) || isTransforming(def.out, ctx);
	}
	if (def.type === "object") {
		for (const key in def.shape) if (isTransforming(def.shape[key], ctx)) return true;
		return false;
	}
	if (def.type === "union") {
		for (const option of def.options) if (isTransforming(option, ctx)) return true;
		return false;
	}
	if (def.type === "tuple") {
		for (const item of def.items) if (isTransforming(item, ctx)) return true;
		if (def.rest && isTransforming(def.rest, ctx)) return true;
		return false;
	}
	return false;
}
/**
* Creates a toJSONSchema method for a schema instance.
* This encapsulates the logic of initializing context, processing, extracting defs, and finalizing.
*/
const createToJSONSchemaMethod = (schema, processors = {}) => (params) => {
	const ctx = initializeContext({
		...params,
		processors
	});
	process$1(schema, ctx);
	extractDefs(ctx, schema);
	return finalize(ctx, schema);
};
const createStandardJSONSchemaMethod = (schema, io, processors = {}) => (params) => {
	const { libraryOptions, target } = params ?? {};
	const ctx = initializeContext({
		...libraryOptions ?? {},
		target,
		io,
		processors
	});
	process$1(schema, ctx);
	extractDefs(ctx, schema);
	return finalize(ctx, schema);
};
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/core/json-schema-processors.js
const formatMap = {
	guid: "uuid",
	url: "uri",
	datetime: "date-time",
	json_string: "json-string",
	regex: ""
};
const stringProcessor = (schema, ctx, _json, _params) => {
	const json = _json;
	json.type = "string";
	const { minimum, maximum, format, patterns, contentEncoding, laxFormat } = schema._zod.bag;
	if (typeof minimum === "number") json.minLength = minimum;
	if (typeof maximum === "number") json.maxLength = maximum;
	if (format) {
		json.format = formatMap[format] ?? format;
		if (json.format === "") delete json.format;
		if (format === "time" || laxFormat) delete json.format;
	}
	if (contentEncoding) json.contentEncoding = contentEncoding;
	if (patterns && patterns.size > 0) {
		const patternList = [...patterns];
		if (patternList.length === 1) json.pattern = patternList[0].source;
		else if (patternList.length > 1) json.allOf = [...patternList.map((regex) => ({
			...ctx.target === "draft-07" || ctx.target === "draft-04" || ctx.target === "openapi-3.0" ? { type: "string" } : {},
			pattern: regex.source
		}))];
	}
};
const numberProcessor = (schema, ctx, _json, params) => {
	const json = _json;
	const { minimum, maximum, format, multipleOf, exclusiveMaximum, exclusiveMinimum } = schema._zod.bag;
	if (typeof format === "string" && format.includes("int")) json.type = "integer";
	else json.type = "number";
	const exMin = typeof exclusiveMinimum === "number" && exclusiveMinimum >= (minimum ?? Number.NEGATIVE_INFINITY);
	const exMax = typeof exclusiveMaximum === "number" && exclusiveMaximum <= (maximum ?? Number.POSITIVE_INFINITY);
	const legacy = ctx.target === "draft-04" || ctx.target === "openapi-3.0";
	if (exMin) {
		if (legacy) {
			json.minimum = exclusiveMinimum;
			json.exclusiveMinimum = true;
		} else json.exclusiveMinimum = exclusiveMinimum;
	} else if (typeof minimum === "number") json.minimum = minimum;
	if (exMax) {
		if (legacy) {
			json.maximum = exclusiveMaximum;
			json.exclusiveMaximum = true;
		} else json.exclusiveMaximum = exclusiveMaximum;
	} else if (typeof maximum === "number") json.maximum = maximum;
	if (typeof multipleOf === "number") {
		if (Number.isFinite(multipleOf) && multipleOf !== 0) json.multipleOf = Math.abs(multipleOf);
		else handleUnrepresentable(schema, ctx, json, params, `A multipleOf divisor of ${multipleOf} cannot be represented in JSON Schema`);
	}
};
const booleanProcessor = (_schema, _ctx, json, _params) => {
	json.type = "boolean";
};
const nullProcessor = (_schema, ctx, json, _params) => {
	if (ctx.target === "openapi-3.0") {
		json.type = "string";
		json.nullable = true;
		json.enum = [null];
	} else json.type = "null";
};
const neverProcessor = (_schema, _ctx, json, _params) => {
	json.not = {};
};
const enumProcessor = (schema, _ctx, json, _params) => {
	const def = schema._zod.def;
	const values = getEnumValues(def.entries);
	if (values.length === 0) {
		json.not = {};
		return;
	}
	if (values.every((v) => typeof v === "number")) json.type = "number";
	if (values.every((v) => typeof v === "string")) json.type = "string";
	json.enum = values;
};
const customProcessor = (schema, ctx, json, params) => {
	handleUnrepresentable(schema, ctx, json, params, "Custom types cannot be represented in JSON Schema");
};
const transformProcessor = (schema, ctx, json, params) => {
	handleUnrepresentable(schema, ctx, json, params, "Transforms cannot be represented in JSON Schema");
};
const arrayProcessor = (schema, ctx, _json, params) => {
	const json = _json;
	const def = schema._zod.def;
	const { minimum, maximum } = schema._zod.bag;
	if (typeof minimum === "number") json.minItems = minimum;
	if (typeof maximum === "number") json.maxItems = maximum;
	json.type = "array";
	json.items = process$1(def.element, ctx, {
		...params,
		path: [...params.path, "items"]
	});
};
function inputOptin(schema) {
	const def = schema._zod.def;
	if (def.type === "pipe" && def.in._zod.traits.has("$ZodTransform")) return inputOptin(def.out);
	if (def.type === "catch") return inputOptin(def.innerType);
	return schema._zod.optin;
}
const objectProcessor = (schema, ctx, _json, params) => {
	const json = _json;
	const def = schema._zod.def;
	const shape = def.shape;
	if (Object.getOwnPropertySymbols(shape).length && handleUnrepresentable(schema, ctx, json, params, "Symbol keys cannot be represented in JSON Schema")) return;
	json.type = "object";
	json.properties = {};
	for (const key in shape) assignProp(json.properties, key, process$1(shape[key], ctx, {
		...params,
		path: [
			...params.path,
			"properties",
			key
		]
	}));
	const allKeys = new Set(Object.keys(shape));
	const requiredKeys = new Set([...allKeys].filter((key) => {
		const field = def.shape[key];
		if (ctx.io === "input") return inputOptin(field) === void 0;
		else return field._zod.optout === void 0;
	}));
	if (requiredKeys.size > 0) json.required = Array.from(requiredKeys);
	if (def.catchall?._zod.def.type === "never") json.additionalProperties = false;
	else if (!def.catchall) {
		if (ctx.io === "output") json.additionalProperties = false;
	} else if (def.catchall) json.additionalProperties = process$1(def.catchall, ctx, {
		...params,
		path: [...params.path, "additionalProperties"]
	});
};
const unionProcessor = (schema, ctx, json, params) => {
	const def = schema._zod.def;
	const isExclusive = def.inclusive === false;
	const options = def.options.map((x, i) => process$1(x, ctx, {
		...params,
		path: [
			...params.path,
			isExclusive ? "oneOf" : "anyOf",
			i
		]
	}));
	if (isExclusive) json.oneOf = options;
	else json.anyOf = options;
};
const intersectionProcessor = (schema, ctx, json, params) => {
	const def = schema._zod.def;
	const a = process$1(def.left, ctx, {
		...params,
		path: [
			...params.path,
			"allOf",
			0
		]
	});
	const b = process$1(def.right, ctx, {
		...params,
		path: [
			...params.path,
			"allOf",
			1
		]
	});
	const isSimpleIntersection = (val) => "allOf" in val && Object.keys(val).length === 1;
	const allOf = [...isSimpleIntersection(a) ? a.allOf : [a], ...isSimpleIntersection(b) ? b.allOf : [b]];
	json.allOf = allOf;
	ctx.intersections.push(allOf);
};
/** JSON object keys are always strings, so a numeric record key schema is re-expressed over the
* numeric-string form the record parser matches. Deferred to `finalize`, after the flatten: a key
* behind a wrapper only carries its own `type` before then, and a union key only has its branches.
*
* A numeric bound cannot apply to a property name, so `minimum` and its siblings are dropped rather
* than carried over: keeping them beside `type: "string"` reproduces the match-nothing schema this
* exists to fix. A key that carries one therefore emits wider than the record parses — `z.record(z.number().min(5), V)`
* accepts `"3"` — which is the deliberate trade, since throwing on it would reject an ordinary schema
* outright. */
function stringifyKeyNames(bySchema, json, visited) {
	if (json.$ref) {
		if (visited.has(json)) return json;
		visited.add(json);
		const def = bySchema.get(json)?.def;
		if (!def) return json;
		const inlined = stringifyKeyNames(bySchema, def, visited);
		return inlined === def ? json : inlined;
	}
	for (const keyword of ["anyOf", "oneOf"]) {
		const branches = json[keyword];
		if (!Array.isArray(branches)) continue;
		const mapped = branches.map((branch) => stringifyKeyNames(bySchema, branch, visited));
		if (mapped.some((branch, i) => branch !== branches[i])) json = {
			...json,
			[keyword]: mapped
		};
	}
	const types = Array.isArray(json.type) ? json.type : [json.type];
	const numericType = !types.includes("string") && types.some((t) => t === "number" || t === "integer");
	const values = json.enum ?? (json.const !== void 0 ? [json.const] : void 0);
	if (!numericType && !values?.some((v) => typeof v === "number")) return json;
	const { minimum, maximum, exclusiveMinimum, exclusiveMaximum, multipleOf, format, id, ...rest } = json;
	if (rest.enum) rest.enum = rest.enum.map((v) => typeof v === "number" ? String(v) : v);
	else if (typeof rest.const === "number") rest.const = String(rest.const);
	if (!numericType) return rest;
	rest.type = "string";
	if (!values) rest.pattern = (types.includes("number") ? number$1 : integer).source;
	return rest;
}
/** Every record of one conversion, so the carriers are found in a single pass rather than once per record. */
const pendingRecords = /* @__PURE__ */ new WeakMap();
function rewriteKeyNames(ctx) {
	const bySchema = /* @__PURE__ */ new Map();
	for (const entry of ctx.seen.values()) if (entry.def && !bySchema.has(entry.schema)) bySchema.set(entry.schema, entry);
	const rewrites = /* @__PURE__ */ new Map();
	for (const record of pendingRecords.get(ctx) ?? []) {
		const seen = ctx.seen.get(record);
		const names = (seen?.def ?? seen?.schema)?.propertyNames;
		if (!names || names === true || rewrites.has(names)) continue;
		const rewritten = stringifyKeyNames(bySchema, names, /* @__PURE__ */ new Set());
		if (rewritten !== names) rewrites.set(names, rewritten);
	}
	if (!rewrites.size) return;
	for (const entry of ctx.seen.values()) for (const carrier of [entry.schema, entry.def]) {
		const rewritten = carrier && rewrites.get(carrier.propertyNames);
		if (rewritten) carrier.propertyNames = rewritten;
	}
}
const recordProcessor = (schema, ctx, _json, params) => {
	const json = _json;
	const def = schema._zod.def;
	json.type = "object";
	const keyType = def.keyType;
	const patterns = keyType._zod.bag?.patterns;
	if (def.mode === "loose" && patterns && patterns.size > 0) {
		const valueSchema = process$1(def.valueType, ctx, {
			...params,
			path: [
				...params.path,
				"patternProperties",
				"*"
			]
		});
		json.patternProperties = {};
		for (const pattern of patterns) assignProp(json.patternProperties, pattern.source, valueSchema);
	} else {
		if (ctx.target === "draft-07" || ctx.target === "draft-2020-12") {
			json.propertyNames = process$1(def.keyType, ctx, {
				...params,
				path: [...params.path, "propertyNames"]
			});
			let pending = pendingRecords.get(ctx);
			if (!pending) {
				pending = [];
				pendingRecords.set(ctx, pending);
				ctx.deferred.push(() => rewriteKeyNames(ctx));
			}
			pending.push(schema);
		}
		json.additionalProperties = process$1(def.valueType, ctx, {
			...params,
			path: [...params.path, "additionalProperties"]
		});
	}
	const keyValues = keyType._zod.values;
	const omittableOnInput = ctx.io === "input" && inputOptin(def.valueType) !== void 0;
	if (keyValues && !def.partial && !omittableOnInput) {
		const validKeyValues = [...keyValues].filter((v) => typeof v === "string" || typeof v === "number");
		if (validKeyValues.length > 0) json.required = validKeyValues.map(String);
	}
};
const nullableProcessor = (schema, ctx, json, params) => {
	const def = schema._zod.def;
	const inner = process$1(def.innerType, ctx, params);
	const seen = ctx.seen.get(schema);
	if (ctx.target === "openapi-3.0") {
		seen.ref = def.innerType;
		json.nullable = true;
	} else json.anyOf = [inner, { type: "null" }];
};
const nonoptionalProcessor = (schema, ctx, _json, params) => {
	const def = schema._zod.def;
	process$1(def.innerType, ctx, params);
	const seen = ctx.seen.get(schema);
	seen.ref = def.innerType;
};
/** Round-trips a default value through JSON so the emitted schema is guaranteed to be valid JSON.
* A BigInt has no reliable encoding, so it goes through `unrepresentable` like any other
* unrepresentable value. Returns a sentinel when the caller must not write a default of its own. */
const UNREPRESENTABLE_DEFAULT = Symbol();
function serializeDefaultValue(value, schema, ctx, json, params) {
	let unrepresentable = false;
	const serialized = JSON.stringify(value, (_, val) => {
		if (typeof val !== "bigint") return val;
		unrepresentable = true;
		return null;
	});
	if (!unrepresentable) return JSON.parse(serialized);
	handleUnrepresentable(schema, ctx, json, params, "BigInt defaults cannot be represented in JSON Schema");
	return UNREPRESENTABLE_DEFAULT;
}
const defaultProcessor = (schema, ctx, json, params) => {
	const def = schema._zod.def;
	process$1(def.innerType, ctx, params);
	const seen = ctx.seen.get(schema);
	seen.ref = def.innerType;
	const value = serializeDefaultValue(def.defaultValue, schema, ctx, json, params);
	if (value !== UNREPRESENTABLE_DEFAULT) json.default = value;
};
const prefaultProcessor = (schema, ctx, json, params) => {
	const def = schema._zod.def;
	process$1(def.innerType, ctx, params);
	const seen = ctx.seen.get(schema);
	seen.ref = def.innerType;
	if (ctx.io !== "input") return;
	const value = serializeDefaultValue(def.defaultValue, schema, ctx, json, params);
	if (value !== UNREPRESENTABLE_DEFAULT) json._prefault = value;
};
const catchProcessor = (schema, ctx, json, params) => {
	const def = schema._zod.def;
	process$1(def.innerType, ctx, params);
	const seen = ctx.seen.get(schema);
	seen.ref = def.innerType;
	let catchValue;
	try {
		catchValue = def.catchValue(void 0);
	} catch {
		handleUnrepresentable(schema, ctx, json, params, "Dynamic catch values are not supported in JSON Schema");
		return;
	}
	json.default = catchValue;
};
const pipeProcessor = (schema, ctx, _json, params) => {
	const def = schema._zod.def;
	const inIsTransform = def.in._zod.traits.has("$ZodTransform");
	const innerType = ctx.io === "input" ? inIsTransform ? def.out : def.in : def.out;
	process$1(innerType, ctx, params);
	const seen = ctx.seen.get(schema);
	seen.ref = innerType;
};
const readonlyProcessor = (schema, ctx, json, params) => {
	const def = schema._zod.def;
	process$1(def.innerType, ctx, params);
	const seen = ctx.seen.get(schema);
	seen.ref = def.innerType;
	json.readOnly = true;
};
const optionalProcessor = (schema, ctx, _json, params) => {
	const def = schema._zod.def;
	process$1(def.innerType, ctx, params);
	const seen = ctx.seen.get(schema);
	seen.ref = def.innerType;
};
const lazyProcessor = (schema, ctx, _json, params) => {
	const innerType = schema._zod.innerType;
	process$1(innerType, ctx, params);
	const seen = ctx.seen.get(schema);
	seen.ref = innerType;
};
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/classic/errors.js
const _installedErrorProtos = /* @__PURE__ */ new WeakSet([Object.prototype, Error.prototype]);
function _lazyMethod(proto, key, make) {
	Object.defineProperty(proto, key, {
		configurable: true,
		enumerable: false,
		get() {
			const value = make(this);
			Object.defineProperty(this, key, {
				value,
				configurable: true,
				writable: true
			});
			return value;
		},
		set(value) {
			Object.defineProperty(this, key, {
				value,
				configurable: true,
				writable: true
			});
		}
	});
}
const initializer = (inst, issues) => {
	$ZodError.init(inst, issues);
	inst.name = "ZodError";
	const proto = Object.getPrototypeOf(inst);
	if (_installedErrorProtos.has(proto)) return;
	_installedErrorProtos.add(proto);
	_lazyMethod(proto, "format", (self) => (mapper) => formatError(self, mapper));
	_lazyMethod(proto, "flatten", (self) => (mapper) => flattenError(self, mapper));
	_lazyMethod(proto, "addIssue", (self) => (issue) => {
		self.issues.push(issue);
		self.message = JSON.stringify(self.issues, jsonStringifyReplacer, 2);
	});
	_lazyMethod(proto, "addIssues", (self) => (issues) => {
		self.issues.push(...issues);
		self.message = JSON.stringify(self.issues, jsonStringifyReplacer, 2);
	});
	Object.defineProperty(proto, "isEmpty", {
		configurable: true,
		enumerable: false,
		get() {
			return this.issues.length === 0;
		}
	});
};
const ZodRealError = /*@__PURE__*/ $constructor("ZodError", initializer, void 0, { Parent: Error });
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/classic/parse.js
const parse = /* @__PURE__ */ _parse(ZodRealError);
const parseAsync = /* @__PURE__ */ _parseAsync(ZodRealError);
const safeParse = /* @__PURE__ */ _safeParse(ZodRealError);
const safeParseAsync = /* @__PURE__ */ _safeParseAsync(ZodRealError);
const encode = /* @__PURE__ */ _encode(ZodRealError);
const decode = /* @__PURE__ */ _decode(ZodRealError);
const encodeAsync = /* @__PURE__ */ _encodeAsync(ZodRealError);
const decodeAsync = /* @__PURE__ */ _decodeAsync(ZodRealError);
const safeEncode = /* @__PURE__ */ _safeEncode(ZodRealError);
const safeDecode = /* @__PURE__ */ _safeDecode(ZodRealError);
const safeEncodeAsync = /* @__PURE__ */ _safeEncodeAsync(ZodRealError);
const safeDecodeAsync = /* @__PURE__ */ _safeDecodeAsync(ZodRealError);
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/classic/schemas.js
function _ensureDefaultLocale() {
	if (!globalConfig.localeError) config(en_default());
}
function _ensureDefaultMemoizer() {
	if (!globalConfig.memoizer) config({ memoizer: memoizer() });
}
const ZodType = /*@__PURE__*/ $constructor("ZodType", (inst, def) => {
	_ensureDefaultLocale();
	$ZodType.init(inst, def);
	inst.def = def;
	inst.type = def.type;
	return inst;
}, {
	check(...chks) {
		const def = this.def;
		return this.clone(mergeDefs(def, { checks: [...def.checks ?? [], ...chks.map((ch) => typeof ch === "function" ? { _zod: {
			check: ch,
			def: { check: "custom" },
			onattach: []
		} } : ch)] }), { parent: true });
	},
	with(...chks) {
		return this.check(...chks);
	},
	clone(def, params) {
		return clone(this, def, params);
	},
	brand() {
		return this;
	},
	register(reg, meta) {
		reg.add(this, meta);
		return this;
	},
	refine(check, params) {
		return this.check(refine(check, params));
	},
	superRefine(refinement, params) {
		return this.check(superRefine(refinement, params));
	},
	overwrite(fn) {
		return this.check(/* @__PURE__ */ _overwrite(fn));
	},
	optional() {
		return optional(this);
	},
	exactOptional() {
		return exactOptional(this);
	},
	nullable() {
		return nullable(this);
	},
	nullish() {
		return optional(nullable(this));
	},
	nonoptional(params) {
		return nonoptional(this, params);
	},
	array() {
		return array(this);
	},
	or(arg) {
		return union([this, arg]);
	},
	and(arg) {
		return intersection(this, arg);
	},
	transform(tx) {
		return pipe(this, transform(tx));
	},
	default(d) {
		return _default(this, d);
	},
	prefault(d) {
		return prefault(this, d);
	},
	catch(params) {
		return _catch(this, params);
	},
	pipe(target) {
		return pipe(this, target);
	},
	readonly() {
		return readonly(this);
	},
	describe(description) {
		const cl = this.clone();
		globalRegistry.add(cl, { description });
		return cl;
	},
	meta(...args) {
		if (args.length === 0) return globalRegistry.get(this);
		const cl = this.clone();
		globalRegistry.add(cl, args[0]);
		return cl;
	},
	isOptional() {
		return this.safeParse(void 0).success;
	},
	isNullable() {
		return this.safeParse(null).success;
	},
	apply(fn, ...args) {
		return args.length === 0 ? fn(this) : fn(this, ...args);
	},
	get "~standard"() {
		return hide(this, "~standard", {
			...standardProps(this),
			jsonSchema: {
				input: createStandardJSONSchemaMethod(this, "input"),
				output: createStandardJSONSchemaMethod(this, "output")
			}
		});
	},
	set "~standard"(value) {
		own(this, "~standard", value);
	},
	parse: function _parse(data, params) {
		return parse(this, data, params, { callee: _parse });
	},
	parseAsync: async function _parseAsync(data, params) {
		return await parseAsync(this, data, params, { callee: _parseAsync });
	},
	safeParse(data, params) {
		return safeParse(this, data, params);
	},
	async safeParseAsync(data, params) {
		return safeParseAsync(this, data, params);
	},
	get spa() {
		return this?.safeParseAsync;
	},
	set spa(value) {
		own(this, "spa", value);
	},
	encode: function _encode(data, params) {
		return encode(this, data, params, { callee: _encode });
	},
	decode: function _decode(data, params) {
		return decode(this, data, params, { callee: _decode });
	},
	encodeAsync: async function _encodeAsync(data, params) {
		return await encodeAsync(this, data, params, { callee: _encodeAsync });
	},
	decodeAsync: async function _decodeAsync(data, params) {
		return await decodeAsync(this, data, params, { callee: _decodeAsync });
	},
	safeEncode(data, params) {
		return safeEncode(this, data, params);
	},
	safeDecode(data, params) {
		return safeDecode(this, data, params);
	},
	async safeEncodeAsync(data, params) {
		return safeEncodeAsync(this, data, params);
	},
	async safeDecodeAsync(data, params) {
		return safeDecodeAsync(this, data, params);
	},
	toJSONSchema(params) {
		return createToJSONSchemaMethod(this, {})(params);
	},
	get description() {
		return globalRegistry.get(this)?.description;
	},
	get _def() {
		return this._zod.def;
	}
});
/** @internal */
const _ZodString = /*@__PURE__*/ $constructor("_ZodString", (inst, def) => {
	$ZodString.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => stringProcessor(inst, ctx, json, params);
	const bag = inst._zod.bag;
	inst.format = bag.format ?? null;
	inst.minLength = bag.minimum ?? null;
	inst.maxLength = bag.maximum ?? null;
}, {
	regex(...args) {
		return this.check(/* @__PURE__ */ _regex(...args));
	},
	includes(...args) {
		return this.check(/* @__PURE__ */ _includes(...args));
	},
	startsWith(...args) {
		return this.check(/* @__PURE__ */ _startsWith(...args));
	},
	endsWith(...args) {
		return this.check(/* @__PURE__ */ _endsWith(...args));
	},
	min(...args) {
		return this.check(/* @__PURE__ */ _minLength(...args));
	},
	max(...args) {
		return this.check(/* @__PURE__ */ _maxLength(...args));
	},
	length(...args) {
		return this.check(/* @__PURE__ */ _length(...args));
	},
	nonempty(...args) {
		return this.check(/* @__PURE__ */ _minLength(1, ...args));
	},
	lowercase(params) {
		return this.check(/* @__PURE__ */ _lowercase(params));
	},
	uppercase(params) {
		return this.check(/* @__PURE__ */ _uppercase(params));
	},
	trim() {
		return this.check(/* @__PURE__ */ _trim());
	},
	normalize(...args) {
		return this.check(/* @__PURE__ */ _normalize(...args));
	},
	toLowerCase() {
		return this.check(/* @__PURE__ */ _toLowerCase());
	},
	toUpperCase() {
		return this.check(/* @__PURE__ */ _toUpperCase());
	},
	slugify() {
		return this.check(/* @__PURE__ */ _slugify());
	}
});
const ZodString = /*@__PURE__*/ $constructor("ZodString", (inst, def) => {
	$ZodString.init(inst, def);
	_ZodString.init(inst, def);
}, {
	email(params) {
		return this.check(/* @__PURE__ */ _email(ZodEmail, params));
	},
	url(params) {
		return this.check(/* @__PURE__ */ _url(ZodURL, params));
	},
	jwt(params) {
		return this.check(/* @__PURE__ */ _jwt(ZodJWT, params));
	},
	emoji(params) {
		return this.check(/* @__PURE__ */ _emoji(ZodEmoji, params));
	},
	guid(params) {
		return this.check(/* @__PURE__ */ _guid(ZodGUID, params));
	},
	uuid(params) {
		return this.check(/* @__PURE__ */ _uuid(ZodUUID, params));
	},
	uuidv4(params) {
		return this.check(/* @__PURE__ */ _uuidv4(ZodUUID, params));
	},
	uuidv6(params) {
		return this.check(/* @__PURE__ */ _uuidv6(ZodUUID, params));
	},
	uuidv7(params) {
		return this.check(/* @__PURE__ */ _uuidv7(ZodUUID, params));
	},
	nanoid(params) {
		return this.check(/* @__PURE__ */ _nanoid(ZodNanoID, params));
	},
	cuid(params) {
		return this.check(/* @__PURE__ */ _cuid(ZodCUID, params));
	},
	cuid2(params) {
		return this.check(/* @__PURE__ */ _cuid2(ZodCUID2, params));
	},
	ulid(params) {
		return this.check(/* @__PURE__ */ _ulid(ZodULID, params));
	},
	base64(params) {
		return this.check(/* @__PURE__ */ _base64(ZodBase64, params));
	},
	base64url(params) {
		return this.check(/* @__PURE__ */ _base64url(ZodBase64URL, params));
	},
	xid(params) {
		return this.check(/* @__PURE__ */ _xid(ZodXID, params));
	},
	ksuid(params) {
		return this.check(/* @__PURE__ */ _ksuid(ZodKSUID, params));
	},
	ipv4(params) {
		return this.check(/* @__PURE__ */ _ipv4(ZodIPv4, params));
	},
	ipv6(params) {
		return this.check(/* @__PURE__ */ _ipv6(ZodIPv6, params));
	},
	cidrv4(params) {
		return this.check(/* @__PURE__ */ _cidrv4(ZodCIDRv4, params));
	},
	cidrv6(params) {
		return this.check(/* @__PURE__ */ _cidrv6(ZodCIDRv6, params));
	},
	e164(params) {
		return this.check(/* @__PURE__ */ _e164(ZodE164, params));
	},
	datetime(params) {
		return this.check(/* @__PURE__ */ _isoDateTime(ZodISODateTime, params));
	},
	date(params) {
		return this.check(/* @__PURE__ */ _isoDate(ZodISODate, params));
	},
	time(params) {
		return this.check(/* @__PURE__ */ _isoTime(ZodISOTime, params));
	},
	duration(params) {
		return this.check(/* @__PURE__ */ _isoDuration(ZodISODuration, params));
	}
});
function string(params) {
	return /* @__PURE__ */ _string(ZodString, params);
}
const ZodStringFormat = /*@__PURE__*/ $constructor("ZodStringFormat", (inst, def) => {
	$ZodStringFormat.init(inst, def);
	_ZodString.init(inst, def);
});
const ZodISODateTime = /*@__PURE__*/ $constructor("ZodISODateTime", (inst, def) => {
	$ZodISODateTime.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodISODate = /*@__PURE__*/ $constructor("ZodISODate", (inst, def) => {
	$ZodISODate.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodISOTime = /*@__PURE__*/ $constructor("ZodISOTime", (inst, def) => {
	$ZodISOTime.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodISODuration = /*@__PURE__*/ $constructor("ZodISODuration", (inst, def) => {
	$ZodISODuration.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodEmail = /*@__PURE__*/ $constructor("ZodEmail", (inst, def) => {
	$ZodEmail.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodGUID = /*@__PURE__*/ $constructor("ZodGUID", (inst, def) => {
	$ZodGUID.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodUUID = /*@__PURE__*/ $constructor("ZodUUID", (inst, def) => {
	$ZodUUID.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodURL = /*@__PURE__*/ $constructor("ZodURL", (inst, def) => {
	$ZodURL.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodEmoji = /*@__PURE__*/ $constructor("ZodEmoji", (inst, def) => {
	$ZodEmoji.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodNanoID = /*@__PURE__*/ $constructor("ZodNanoID", (inst, def) => {
	$ZodNanoID.init(inst, def);
	ZodStringFormat.init(inst, def);
});
/**
* @deprecated CUID v1 is deprecated by its authors due to information leakage
* (timestamps embedded in the id). Use {@link ZodCUID2} instead.
* See https://github.com/paralleldrive/cuid.
*/
const ZodCUID = /*@__PURE__*/ $constructor("ZodCUID", (inst, def) => {
	$ZodCUID.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodCUID2 = /*@__PURE__*/ $constructor("ZodCUID2", (inst, def) => {
	$ZodCUID2.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodULID = /*@__PURE__*/ $constructor("ZodULID", (inst, def) => {
	$ZodULID.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodXID = /*@__PURE__*/ $constructor("ZodXID", (inst, def) => {
	$ZodXID.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodKSUID = /*@__PURE__*/ $constructor("ZodKSUID", (inst, def) => {
	$ZodKSUID.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodIPv4 = /*@__PURE__*/ $constructor("ZodIPv4", (inst, def) => {
	$ZodIPv4.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodIPv6 = /*@__PURE__*/ $constructor("ZodIPv6", (inst, def) => {
	$ZodIPv6.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodCIDRv4 = /*@__PURE__*/ $constructor("ZodCIDRv4", (inst, def) => {
	$ZodCIDRv4.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodCIDRv6 = /*@__PURE__*/ $constructor("ZodCIDRv6", (inst, def) => {
	$ZodCIDRv6.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodBase64 = /*@__PURE__*/ $constructor("ZodBase64", (inst, def) => {
	$ZodBase64.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodBase64URL = /*@__PURE__*/ $constructor("ZodBase64URL", (inst, def) => {
	$ZodBase64URL.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodE164 = /*@__PURE__*/ $constructor("ZodE164", (inst, def) => {
	$ZodE164.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodJWT = /*@__PURE__*/ $constructor("ZodJWT", (inst, def) => {
	$ZodJWT.init(inst, def);
	ZodStringFormat.init(inst, def);
});
const ZodNumber = /*@__PURE__*/ $constructor("ZodNumber", (inst, def) => {
	$ZodNumber.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => numberProcessor(inst, ctx, json, params);
	const bag = inst._zod.bag;
	inst.minValue = Math.max(bag.minimum ?? Number.NEGATIVE_INFINITY, bag.exclusiveMinimum ?? Number.NEGATIVE_INFINITY) ?? null;
	inst.maxValue = Math.min(bag.maximum ?? Number.POSITIVE_INFINITY, bag.exclusiveMaximum ?? Number.POSITIVE_INFINITY) ?? null;
	inst.isInt = (bag.format ?? "").includes("int") || Number.isSafeInteger(bag.multipleOf ?? .5);
	inst.isFinite = true;
	inst.format = bag.format ?? null;
}, {
	gt(value, params) {
		return this.check(/* @__PURE__ */ _gt(value, params));
	},
	gte(value, params) {
		return this.check(/* @__PURE__ */ _gte(value, params));
	},
	min(value, params) {
		return this.check(/* @__PURE__ */ _gte(value, params));
	},
	lt(value, params) {
		return this.check(/* @__PURE__ */ _lt(value, params));
	},
	lte(value, params) {
		return this.check(/* @__PURE__ */ _lte(value, params));
	},
	max(value, params) {
		return this.check(/* @__PURE__ */ _lte(value, params));
	},
	int(params) {
		return this.check(int(params));
	},
	safe(params) {
		return this.check(int(params));
	},
	positive(params) {
		return this.check(/* @__PURE__ */ _gt(0, params));
	},
	nonnegative(params) {
		return this.check(/* @__PURE__ */ _gte(0, params));
	},
	negative(params) {
		return this.check(/* @__PURE__ */ _lt(0, params));
	},
	nonpositive(params) {
		return this.check(/* @__PURE__ */ _lte(0, params));
	},
	multipleOf(value, params) {
		return this.check(/* @__PURE__ */ _multipleOf(value, params));
	},
	step(value, params) {
		return this.check(/* @__PURE__ */ _multipleOf(value, params));
	},
	finite() {
		return this;
	}
});
function number(params) {
	return /* @__PURE__ */ _number(ZodNumber, params);
}
const ZodNumberFormat = /*@__PURE__*/ $constructor("ZodNumberFormat", (inst, def) => {
	$ZodNumberFormat.init(inst, def);
	ZodNumber.init(inst, def);
});
function int(params) {
	return /* @__PURE__ */ _int(ZodNumberFormat, params);
}
const ZodBoolean = /*@__PURE__*/ $constructor("ZodBoolean", (inst, def) => {
	$ZodBoolean.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => booleanProcessor(inst, ctx, json, params);
});
function boolean(params) {
	return /* @__PURE__ */ _boolean(ZodBoolean, params);
}
const ZodNull = /*@__PURE__*/ $constructor("ZodNull", (inst, def) => {
	$ZodNull.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => nullProcessor(inst, ctx, json, params);
});
function _null(params) {
	return /* @__PURE__ */ _null$1(ZodNull, params);
}
const ZodUnknown = /*@__PURE__*/ $constructor("ZodUnknown", (inst, def) => {
	$ZodUnknown.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => void 0;
});
function unknown() {
	return /* @__PURE__ */ _unknown(ZodUnknown);
}
const ZodNever = /*@__PURE__*/ $constructor("ZodNever", (inst, def) => {
	$ZodNever.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => neverProcessor(inst, ctx, json, params);
});
function never(params) {
	return /* @__PURE__ */ _never(ZodNever, params);
}
const ZodArray = /*@__PURE__*/ $constructor("ZodArray", (inst, def) => {
	_ensureDefaultMemoizer();
	$ZodArray.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => arrayProcessor(inst, ctx, json, params);
	inst.element = def.element;
}, {
	min(n, params) {
		return this.check(/* @__PURE__ */ _minLength(n, params));
	},
	nonempty(params) {
		return this.check(/* @__PURE__ */ _minLength(1, params));
	},
	max(n, params) {
		return this.check(/* @__PURE__ */ _maxLength(n, params));
	},
	length(n, params) {
		return this.check(/* @__PURE__ */ _length(n, params));
	},
	unwrap() {
		return this.element;
	}
});
function array(element, params) {
	return /* @__PURE__ */ _array(ZodArray, element, params);
}
const ZodObject = /*@__PURE__*/ $constructor("ZodObject", (inst, def) => {
	_ensureDefaultMemoizer();
	$ZodObjectJIT.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => objectProcessor(inst, ctx, json, params);
	installLazyProp(inst, "shape", (self) => self._zod.def.shape, false);
}, {
	keyof() {
		return _enum(Object.keys(this._zod.def.shape));
	},
	catchall(catchall) {
		return this.clone({
			...this._zod.def,
			catchall
		});
	},
	passthrough() {
		return this.clone({
			...this._zod.def,
			catchall: unknown()
		});
	},
	loose() {
		return this.clone({
			...this._zod.def,
			catchall: unknown()
		});
	},
	strict() {
		return this.clone({
			...this._zod.def,
			catchall: never()
		});
	},
	strip() {
		return this.clone({
			...this._zod.def,
			catchall: void 0
		});
	},
	extend(incoming) {
		return extend(this, incoming);
	},
	safeExtend(incoming) {
		return safeExtend(this, incoming);
	},
	merge(other) {
		return merge(this, other);
	},
	pick(mask) {
		return pick(this, mask);
	},
	omit(mask) {
		return omit(this, mask);
	},
	partial(...args) {
		return partial(ZodOptional, this, args[0]);
	},
	exactPartial(...args) {
		return partial(ZodExactOptional, this, args[0], "exactPartial");
	},
	required(...args) {
		return required(ZodNonOptional, this, args[0]);
	}
});
function object(shape, params) {
	const def = {
		type: "object",
		shape: shape ?? {},
		...normalizeParams(params)
	};
	return new ZodObject(def);
}
const ZodUnion = /*@__PURE__*/ $constructor("ZodUnion", (inst, def) => {
	$ZodUnion.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => unionProcessor(inst, ctx, json, params);
	inst.options = def.options;
});
function union(options, params) {
	return new ZodUnion({
		type: "union",
		options,
		...normalizeParams(params)
	});
}
const ZodIntersection = /*@__PURE__*/ $constructor("ZodIntersection", (inst, def) => {
	$ZodIntersection.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => intersectionProcessor(inst, ctx, json, params);
});
function intersection(left, right) {
	return new ZodIntersection({
		type: "intersection",
		left,
		right
	});
}
const ZodRecord = /*@__PURE__*/ $constructor("ZodRecord", (inst, def) => {
	_ensureDefaultMemoizer();
	$ZodRecord.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => recordProcessor(inst, ctx, json, params);
	inst.keyType = def.keyType;
	inst.valueType = def.valueType;
});
function record(keyType, valueType, params) {
	if (!valueType || !valueType._zod) return new ZodRecord({
		type: "record",
		keyType: string(),
		valueType: keyType,
		...normalizeParams(valueType)
	});
	return new ZodRecord({
		type: "record",
		keyType,
		valueType,
		...normalizeParams(params)
	});
}
const ZodEnum = /*@__PURE__*/ $constructor("ZodEnum", (inst, def) => {
	$ZodEnum.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => enumProcessor(inst, ctx, json, params);
	inst.enum = def.entries;
	inst.options = Object.values(def.entries);
	const keys = new Set(Object.keys(def.entries));
	inst.extract = (values, params) => {
		const newEntries = {};
		for (const value of values) if (keys.has(value)) newEntries[value] = def.entries[value];
		else throw new Error(`Key ${value} not found in enum`);
		return new ZodEnum({
			...def,
			checks: [],
			...normalizeParams(params),
			entries: newEntries
		});
	};
	inst.exclude = (values, params) => {
		const newEntries = { ...def.entries };
		for (const value of values) if (keys.has(value)) delete newEntries[value];
		else throw new Error(`Key ${value} not found in enum`);
		return new ZodEnum({
			...def,
			checks: [],
			...normalizeParams(params),
			entries: newEntries
		});
	};
});
function _enum(values, params) {
	const entries = Array.isArray(values) ? Object.fromEntries(values.map((v) => [v, v])) : values;
	return new ZodEnum({
		type: "enum",
		entries,
		...normalizeParams(params)
	});
}
const ZodTransform = /*@__PURE__*/ $constructor("ZodTransform", (inst, def) => {
	_ensureDefaultMemoizer();
	$ZodTransform.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => transformProcessor(inst, ctx, json, params);
	inst._zod.parse = (payload, _ctx) => {
		if (_ctx.direction === "backward") throw new $ZodEncodeError(inst.constructor.name);
		payload.addIssue = (issue$1) => {
			if (typeof issue$1 === "string") payload.issues.push(issue(issue$1, payload.value, def));
			else {
				const _issue = issue$1;
				if (_issue.fatal) _issue.continue = false;
				_issue.code ?? (_issue.code = "custom");
				if (!("input" in _issue)) _issue.input = payload.value;
				_issue.inst ?? (_issue.inst = inst);
				payload.issues.push(issue(_issue));
			}
		};
		const output = def.transform(payload.value, payload);
		if (output instanceof Promise) return output.then((output) => {
			payload.value = output;
			return payload;
		});
		payload.value = output;
		return payload;
	};
});
function transform(fn) {
	return new ZodTransform({
		type: "transform",
		transform: fn
	});
}
const ZodOptional = /*@__PURE__*/ $constructor("ZodOptional", (inst, def) => {
	$ZodOptional.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => optionalProcessor(inst, ctx, json, params);
	inst.unwrap = () => inst._zod.def.innerType;
});
function optional(innerType) {
	return new ZodOptional({
		type: "optional",
		innerType
	});
}
const ZodExactOptional = /*@__PURE__*/ $constructor("ZodExactOptional", (inst, def) => {
	$ZodExactOptional.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => optionalProcessor(inst, ctx, json, params);
	inst.unwrap = () => inst._zod.def.innerType;
});
function exactOptional(innerType) {
	return new ZodExactOptional({
		type: "optional",
		innerType
	});
}
const ZodNullable = /*@__PURE__*/ $constructor("ZodNullable", (inst, def) => {
	$ZodNullable.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => nullableProcessor(inst, ctx, json, params);
	inst.unwrap = () => inst._zod.def.innerType;
});
function nullable(innerType) {
	return new ZodNullable({
		type: "nullable",
		innerType
	});
}
const ZodDefault = /*@__PURE__*/ $constructor("ZodDefault", (inst, def) => {
	$ZodDefault.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => defaultProcessor(inst, ctx, json, params);
	inst.unwrap = () => inst._zod.def.innerType;
	inst.removeDefault = inst.unwrap;
});
function _default(innerType, defaultValue) {
	return new ZodDefault({
		type: "default",
		innerType,
		get defaultValue() {
			return typeof defaultValue === "function" ? defaultValue() : shallowClone(defaultValue);
		}
	});
}
const ZodPrefault = /*@__PURE__*/ $constructor("ZodPrefault", (inst, def) => {
	$ZodPrefault.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => prefaultProcessor(inst, ctx, json, params);
	inst.unwrap = () => inst._zod.def.innerType;
});
function prefault(innerType, defaultValue) {
	return new ZodPrefault({
		type: "prefault",
		innerType,
		get defaultValue() {
			return typeof defaultValue === "function" ? defaultValue() : shallowClone(defaultValue);
		}
	});
}
const ZodNonOptional = /*@__PURE__*/ $constructor("ZodNonOptional", (inst, def) => {
	$ZodNonOptional.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => nonoptionalProcessor(inst, ctx, json, params);
	inst.unwrap = () => inst._zod.def.innerType;
});
function nonoptional(innerType, params) {
	return new ZodNonOptional({
		type: "nonoptional",
		innerType,
		...normalizeParams(params)
	});
}
const ZodCatch = /*@__PURE__*/ $constructor("ZodCatch", (inst, def) => {
	$ZodCatch.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => catchProcessor(inst, ctx, json, params);
	inst.unwrap = () => inst._zod.def.innerType;
	inst.removeCatch = inst.unwrap;
});
function _catch(innerType, catchValue) {
	return new ZodCatch({
		type: "catch",
		innerType,
		catchValue: typeof catchValue === "function" ? catchValue : constantCatch(catchValue)
	});
}
const ZodPipe = /*@__PURE__*/ $constructor("ZodPipe", (inst, def) => {
	$ZodPipe.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => pipeProcessor(inst, ctx, json, params);
	inst.in = def.in;
	inst.out = def.out;
});
function pipe(in_, out) {
	return new ZodPipe({
		type: "pipe",
		in: in_,
		out
	});
}
const ZodReadonly = /*@__PURE__*/ $constructor("ZodReadonly", (inst, def) => {
	$ZodReadonly.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => readonlyProcessor(inst, ctx, json, params);
	inst.unwrap = () => inst._zod.def.innerType;
});
function readonly(innerType) {
	return new ZodReadonly({
		type: "readonly",
		innerType
	});
}
const ZodLazy = /*@__PURE__*/ $constructor("ZodLazy", (inst, def) => {
	$ZodLazy.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => lazyProcessor(inst, ctx, json, params);
	inst.unwrap = () => inst._zod.def.getter();
});
function lazy(getter) {
	return new ZodLazy({
		type: "lazy",
		getter
	});
}
const ZodCustom = /*@__PURE__*/ $constructor("ZodCustom", (inst, def) => {
	$ZodCustom.init(inst, def);
	ZodType.init(inst, def);
	inst._zod.processJSONSchema = (ctx, json, params) => customProcessor(inst, ctx, json, params);
});
function refine(fn, _params = {}) {
	return /* @__PURE__ */ _refine(ZodCustom, fn, _params);
}
function superRefine(fn, params) {
	return /* @__PURE__ */ _superRefine(fn, params);
}
//#endregion
//#region node_modules/.pnpm/zod@4.5.4/node_modules/zod/v4/classic/compat.js
/** @deprecated Use the raw string literal codes instead, e.g. "invalid_type". */
const ZodIssueCode = {
	invalid_type: "invalid_type",
	too_big: "too_big",
	too_small: "too_small",
	invalid_format: "invalid_format",
	not_multiple_of: "not_multiple_of",
	unrecognized_keys: "unrecognized_keys",
	invalid_union: "invalid_union",
	invalid_key: "invalid_key",
	invalid_element: "invalid_element",
	invalid_value: "invalid_value",
	custom: "custom"
};
/** @deprecated Do not use. Stub definition, only included for zod-to-json-schema compatibility. */
var ZodFirstPartyTypeKind;
ZodFirstPartyTypeKind || (ZodFirstPartyTypeKind = {});
//#endregion
//#region src/services/internal/EndpointSpec.ts
/**
* helper：让 endpoint 定义更容易做类型推导（args 从 argsSchema 推导）
*/
function defineEndpoint(spec) {
	return spec;
}
//#endregion
//#region src/services/endpoints/tweet.ts
const IdSchema$6 = union([string(), number()]);
const PicSizeSchema = object({
	type: union([string(), _null()]).optional(),
	url: string().optional(),
	cut_type: number().optional(),
	width: union([number(), string()]).optional(),
	height: union([number(), string()]).optional(),
	croped: boolean().optional()
}).loose();
const PicInfoSchema = object({
	thumbnail: PicSizeSchema.optional(),
	bmiddle: PicSizeSchema.optional(),
	large: PicSizeSchema.optional(),
	woriginal: PicSizeSchema.optional(),
	original: PicSizeSchema.optional(),
	largest: PicSizeSchema.optional(),
	mw2000: PicSizeSchema.optional(),
	largecover: PicSizeSchema.optional(),
	focus_point: object({
		left: number().optional(),
		top: number().optional(),
		width: number().optional(),
		height: number().optional()
	}).optional(),
	object_id: string().optional(),
	pic_id: string().optional(),
	video: string().optional(),
	photo_tag: number().optional(),
	type: string().optional(),
	pic_status: number().optional()
}).loose();
const AnnotationsSchema = array(unknown()).optional();
const MyMblogArgsSchema = object({
	uid: string(),
	since_id: union([string(), number()]).optional(),
	count: number().optional(),
	page: number().optional(),
	feature: number().optional()
}).strict();
const StatusShowArgsSchema = object({
	id: string(),
	isGetLongText: boolean()
}).strict();
const MyMBlogItemSchema = object({
	id: IdSchema$6.optional(),
	idstr: string().optional(),
	mblogid: string(),
	mid: string().optional(),
	created_at: string().optional(),
	text: string().optional(),
	text_raw: string().optional(),
	region_name: string().optional(),
	source: string().optional(),
	isAd: boolean().optional(),
	isLongText: boolean().optional(),
	visible: object({
		type: number(),
		list_id: number().optional()
	}).loose().optional(),
	user: object({
		id: IdSchema$6.optional(),
		idstr: string().optional(),
		screen_name: string().optional(),
		avatar_hd: string().optional(),
		avatar_large: string().optional(),
		profile_image_url: string().optional(),
		verified: boolean().optional(),
		verified_type: number().optional()
	}).loose().nullable().optional(),
	attitudes_count: number().optional(),
	comments_count: number().optional(),
	reposts_count: number().optional(),
	pic_ids: array(string()).optional(),
	pic_infos: record(string(), PicInfoSchema).optional(),
	annotations: AnnotationsSchema,
	mix_media_info: record(string(), unknown()).optional(),
	page_info: record(string(), unknown()).optional(),
	geo: union([record(string(), unknown()), string()]).nullable().optional(),
	tag_struct: array(unknown()).optional()
}).loose().extend({ retweeted_status: lazy(() => MyMBlogItemSchema).nullable().optional() });
const MyMblogResponseSchema = object({
	ok: number(),
	data: object({
		since_id: union([string(), number()]).optional(),
		list: array(MyMBlogItemSchema),
		status_visible: number().optional(),
		bottom_tips_visible: boolean().optional(),
		bottom_tips_text: string().optional(),
		topicList: array(unknown()).optional(),
		total: number().optional()
	})
});
const StatusShowResponseSchema = object({
	ok: number().optional(),
	id: IdSchema$6.optional(),
	idstr: string().optional(),
	mblogid: string(),
	mid: string().optional(),
	created_at: string().optional(),
	text: string().optional(),
	text_raw: string().optional(),
	region_name: string().optional(),
	source: string().optional(),
	visible: object({
		type: number(),
		list_id: number().optional()
	}).loose().optional(),
	user: object({
		id: IdSchema$6.optional(),
		idstr: string().optional(),
		screen_name: string().optional(),
		avatar_hd: string().optional(),
		avatar_large: string().optional(),
		profile_image_url: string().optional(),
		verified: boolean().optional(),
		verified_type: number().optional()
	}).loose().nullable().optional(),
	attitudes_count: number().optional(),
	comments_count: number().optional(),
	reposts_count: number().optional(),
	pic_ids: array(string()).optional(),
	pic_infos: record(string(), PicInfoSchema).optional(),
	annotations: AnnotationsSchema,
	mix_media_info: record(string(), unknown()).optional(),
	page_info: record(string(), unknown()).optional(),
	geo: union([record(string(), unknown()), string()]).nullable().optional(),
	tag_struct: array(unknown()).optional()
}).loose().extend({ retweeted_status: lazy(() => StatusShowResponseSchema).nullable().optional() }).superRefine((val, ctx) => {
	if (val.id === void 0 && !val.idstr) ctx.addIssue({
		code: ZodIssueCode.custom,
		message: "tweet.id or tweet.idstr is required",
		path: ["id"]
	});
	if (val.user && val.user.id === void 0 && !val.user.idstr) ctx.addIssue({
		code: ZodIssueCode.custom,
		message: "tweet.user.id or tweet.user.idstr is required",
		path: ["user", "id"]
	});
});
const myMblogSpec = defineEndpoint({
	resourceType: "TWEET_MYMBLOG",
	endpoint: "ajax/statuses/mymblog",
	argsSchema: MyMblogArgsSchema,
	buildResource: ({ uid }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/statuses/mymblog",
		headers: { referer: `https://weibo.com/u/${uid}` }
	}),
	auth: "cookie",
	okPolicy: { mode: "none" },
	schema: MyMblogResponseSchema
});
const BuildCommentsArgsSchema = object({
	id: string(),
	is_reload: number().optional(),
	is_show_bulletin: number().optional(),
	is_mix: number().optional(),
	count: number().optional(),
	uid: string().optional(),
	fetch_level: number().optional(),
	is_reply: number().optional(),
	rootid: union([string(), number()]).optional(),
	flow: number().optional(),
	max_id: number().optional()
}).strict();
const CommentUrlStructSchema = object({
	url_title: string().optional(),
	short_url: string().optional(),
	long_url: string().optional(),
	ori_url: string().optional(),
	h5_target_url: string().optional(),
	pic_ids: array(string()).optional(),
	pic_infos: record(string(), PicInfoSchema).optional()
}).loose();
const CommentItemSchema = object({
	id: IdSchema$6.optional(),
	idstr: string().optional(),
	mid: string().optional(),
	created_at: string().optional(),
	text: string().optional(),
	text_raw: string().optional(),
	source: string().optional(),
	like_counts: number().optional(),
	liked: boolean().optional(),
	floor_number: number().optional(),
	total_number: number().optional(),
	max_id: number().optional(),
	rootid: number().optional(),
	rootidstr: string().optional(),
	pic_num: number().optional(),
	mix_media_ids: array(string()).optional(),
	url_struct: array(CommentUrlStructSchema).optional(),
	user: object({
		id: IdSchema$6.optional(),
		idstr: string().optional(),
		screen_name: string().optional(),
		profile_image_url: string().optional(),
		avatar_hd: string().optional(),
		avatar_large: string().optional(),
		verified: boolean().optional(),
		verified_type: number().optional()
	}).loose().nullable().optional()
}).loose().extend({ comments: lazy(() => CommentItemSchema).array().optional() });
const buildCommentsSpec = defineEndpoint({
	resourceType: "TWEET_COMMENTS",
	endpoint: "ajax/statuses/buildComments",
	argsSchema: BuildCommentsArgsSchema,
	buildResource: ({ id }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/statuses/buildComments",
		headers: { referer: `https://weibo.com/detail/${id}` }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		filter_group: array(object({
			param: string(),
			scheme: string().optional(),
			title: string(),
			isDefault: number().optional()
		}).loose()).optional(),
		data: array(CommentItemSchema),
		total_number: number().optional(),
		max_id: number().optional(),
		trendsText: string().optional(),
		tip_msg: string().optional()
	}).loose()
});
const friendstimelineSpec = defineEndpoint({
	resourceType: "TWEET_FRIENDTIMELINE",
	endpoint: "ajax/feed/friendstimeline",
	argsSchema: object({
		list_id: union([string(), number()]).optional(),
		fid: union([string(), number()]).optional(),
		refresh: number().optional(),
		since_id: union([string(), number()]).optional(),
		max_id: union([string(), number()]).optional(),
		count: number().optional()
	}).strict(),
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/feed/friendstimeline",
		headers: { referer: "https://weibo.com/" }
	}),
	auth: "cookie",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		statuses: array(MyMBlogItemSchema),
		total_number: number().optional(),
		since_id: union([string(), number()]).optional(),
		max_id: union([string(), number()]).optional(),
		since_id_str: string().optional(),
		max_id_str: string().optional()
	}).loose()
});
const statusShowSpec = defineEndpoint({
	resourceType: "TWEET_SHOW",
	endpoint: "ajax/statuses/show",
	argsSchema: StatusShowArgsSchema,
	buildResource: ({ id }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/statuses/show",
		headers: { referer: `https://weibo.com/detail/${id}` }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: StatusShowResponseSchema
});
const repostTimelineSpec = defineEndpoint({
	resourceType: "TWEET_REPOST_TIMELINE",
	endpoint: "ajax/statuses/repostTimeline",
	argsSchema: object({
		id: string(),
		page: number().optional(),
		count: number().optional(),
		next_cursor: number().optional()
	}).strict(),
	buildResource: ({ id }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/statuses/repostTimeline",
		headers: { referer: `https://weibo.com/detail/${id}` }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		data: array(MyMBlogItemSchema),
		total_number: number().optional(),
		max_page: number().optional(),
		next_cursor: number().optional(),
		empty_tip: string().optional()
	}).loose()
});
const longtextSpec = defineEndpoint({
	resourceType: "TWEET_LONGTEXT",
	endpoint: "ajax/statuses/longtext",
	argsSchema: object({ id: string() }).strict(),
	buildResource: ({ id }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/statuses/longtext",
		headers: { referer: `https://weibo.com/detail/${id}` }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		data: object({
			longTextContent: string().optional(),
			topic_struct: array(unknown()).optional(),
			url_struct: array(unknown()).optional(),
			isMarkdown: boolean().optional(),
			longTextContent_raw: string().optional()
		}).loose()
	}).loose()
});
const searchProfileSpec = defineEndpoint({
	resourceType: "TWEET_SEARCHPROFILE",
	endpoint: "ajax/statuses/searchProfile",
	argsSchema: object({
		uid: string(),
		page: number().optional(),
		q: string().optional(),
		starttime: union([number(), string()]).optional(),
		endtime: union([number(), string()]).optional(),
		hasori: number().optional(),
		hasret: number().optional(),
		hastext: number().optional(),
		haspic: number().optional(),
		hasvideo: number().optional(),
		hasmusic: number().optional()
	}).strict(),
	buildResource: ({ uid }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/statuses/searchProfile",
		headers: { referer: `https://weibo.com/u/${uid}` }
	}),
	auth: "cookie",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		data: object({
			list: array(MyMBlogItemSchema),
			total: union([number(), string()]),
			absstr: string().optional()
		})
	})
});
//#endregion
//#region src/services/endpoints/commentHistory.ts
const IdSchema$5 = union([string(), number()]);
const CursorSchema$2 = union([number(), string()]);
const HistoryUserSchema = object({
	id: IdSchema$5.optional(),
	idstr: string().optional(),
	screen_name: string().optional(),
	avatar_hd: string().optional(),
	avatar_large: string().optional(),
	profile_image_url: string().optional(),
	verified: boolean().optional(),
	verified_type: number().optional()
}).loose().nullable().optional();
const CommentedStatusSchema = object({
	id: IdSchema$5.optional(),
	idstr: string().optional(),
	mid: string().optional(),
	mblogid: string(),
	created_at: string().optional(),
	text: string().optional(),
	text_raw: string().optional(),
	source: string().optional(),
	region_name: string().optional(),
	visible: object({
		type: number(),
		list_id: number().optional()
	}).loose().optional(),
	user: HistoryUserSchema,
	attitudes_count: number().optional(),
	comments_count: number().optional(),
	reposts_count: number().optional(),
	pic_ids: array(string()).optional(),
	pic_infos: record(string(), PicInfoSchema).optional(),
	annotations: array(unknown()).optional(),
	page_info: record(string(), unknown()).optional()
}).loose().extend({ retweeted_status: lazy(() => CommentedStatusSchema).nullable().optional() });
const ReplyCommentSchema = object({
	id: IdSchema$5.optional(),
	idstr: string().optional(),
	mid: string().optional(),
	rootid: IdSchema$5.optional(),
	rootidstr: string().optional(),
	floor_number: number().optional(),
	created_at: string().optional(),
	text: string().optional(),
	text_raw: string().optional(),
	source: string().optional(),
	like_counts: number().optional(),
	liked: boolean().optional(),
	user: HistoryUserSchema
}).loose().extend({ reply_comment: lazy(() => ReplyCommentSchema).nullable().optional() });
const MyCommentItemSchema = object({
	id: IdSchema$5.optional(),
	idstr: string().optional(),
	mid: string().optional(),
	rootid: IdSchema$5.optional(),
	rootidstr: string().optional(),
	floor_number: number().optional(),
	created_at: string().optional(),
	text: string().optional(),
	text_raw: string().optional(),
	source: string().optional(),
	like_counts: number().optional(),
	liked: boolean().optional(),
	user: HistoryUserSchema,
	status: CommentedStatusSchema,
	reply_comment: ReplyCommentSchema.nullable().optional(),
	page_info: record(string(), unknown()).optional()
}).loose();
const myCommentsSpec = defineEndpoint({
	resourceType: "COMMENTS_MINE",
	endpoint: "ajax/message/myCmt",
	argsSchema: object({
		max_id: number().optional(),
		page: number().optional()
	}).strict(),
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/message/myCmt",
		headers: { referer: "https://weibo.com/" }
	}),
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		data: object({
			comments: array(MyCommentItemSchema),
			hasvisible: boolean().optional(),
			previous_cursor: CursorSchema$2.optional(),
			next_cursor: CursorSchema$2,
			previous_cursor_str: string().optional(),
			next_cursor_str: string().optional(),
			total_number: number().optional(),
			interval: number().optional(),
			extend_card: number().optional(),
			messType: string().optional()
		}).loose()
	}).loose()
});
//#endregion
//#region src/utils/response.ts
function isRecord$6(value) {
	return !!value && typeof value === "object";
}
function getOk(value) {
	if (!isRecord$6(value)) return void 0;
	const ok = value.ok;
	return typeof ok === "number" ? ok : void 0;
}
function getMessage(value) {
	if (!isRecord$6(value)) return void 0;
	const candidates = [
		value.msg,
		value.message,
		value.error,
		value.error_msg
	];
	for (const c of candidates) if (typeof c === "string" && c.length > 0) return c;
}
//#endregion
//#region src/services/internal/RetryPolicy.ts
/** 默认重试策略：2 次重试、500ms 起步、单次上限 8s、覆盖全部可重试类别。 */
const DEFAULT_RETRY_POLICY = {
	retries: 2,
	baseDelayMs: 500,
	maxDelayMs: 8e3,
	retryOn: [
		"rate_limit",
		"server_error",
		"timeout",
		"network_error"
	]
};
const ALL_RETRY_KINDS = [
	"rate_limit",
	"server_error",
	"timeout",
	"network_error"
];
function toFiniteMs(value, fallback) {
	if (typeof value !== "number" || !Number.isFinite(value) || value < 0) return fallback;
	return value;
}
function isRetryKind(value) {
	return typeof value === "string" && ALL_RETRY_KINDS.includes(value);
}
/**
* 把用户配置归一化为完整策略。
*
* 所有字段可选且向后兼容：不传 `retry` 时使用 `DEFAULT_RETRY_POLICY`。
*/
function resolveRetryPolicy(config) {
	const rawRetries = config?.retries;
	const retries = typeof rawRetries === "number" && !Number.isNaN(rawRetries) ? Math.min(10, Math.max(0, Math.floor(rawRetries))) : DEFAULT_RETRY_POLICY.retries;
	const baseDelayMs = toFiniteMs(config?.baseDelayMs, DEFAULT_RETRY_POLICY.baseDelayMs);
	return {
		retries,
		baseDelayMs,
		maxDelayMs: Math.max(baseDelayMs, toFiniteMs(config?.maxDelayMs, DEFAULT_RETRY_POLICY.maxDelayMs)),
		retryOn: Array.isArray(config?.retryOn) ? config.retryOn.filter(isRetryKind) : DEFAULT_RETRY_POLICY.retryOn.slice()
	};
}
/**
* 把结构化错误归类为可重试类别；不可重试（或非结构化错误）返回 `undefined`。
*
* 分类只依赖错误类型与 HTTP 状态码，不做文案匹配：
* - `RateLimitError`（432 / 429）→ `rate_limit`
* - `ConnectionTimeoutError` → `timeout`
* - `NetworkRequestError` 且 `status >= 500` → `server_error`
* - `NetworkRequestError` 且无 `status`（DNS / 连接重置）→ `network_error`
* - 其余（4xx、`API_NOT_OK`、`API_BAD_RESPONSE`、`CONFIG_INVALID`…）→ `undefined`
*/
function classifyRetryableError(error) {
	if (error instanceof RateLimitError) return "rate_limit";
	if (error instanceof ConnectionTimeoutError) return "timeout";
	if (error instanceof NetworkRequestError) {
		const status = error.context?.status;
		if (typeof status !== "number") return "network_error";
		return status >= 500 ? "server_error" : void 0;
	}
}
/**
* 解析 `Retry-After` 响应头（支持秒数或 HTTP date），返回毫秒数。
*
* 无法解析 / 已过期时返回 `undefined`，交由指数退避决定延迟。
*
* @param value 响应头原始值（axios 可能给出 `string` / `string[]` / number）
* @param nowMs 当前时间（毫秒时间戳），用于 HTTP date 求差；测试可注入 fake clock
*/
function parseRetryAfter(value, nowMs) {
	const raw = Array.isArray(value) ? value[0] : value;
	if (typeof raw === "number") return Number.isFinite(raw) && raw >= 0 ? Math.round(raw * 1e3) : void 0;
	if (typeof raw !== "string") return void 0;
	const trimmed = raw.trim();
	if (trimmed === "") return void 0;
	if (/^\d+(?:\.\d+)?$/.test(trimmed)) {
		const seconds = Number.parseFloat(trimmed);
		return Number.isFinite(seconds) && seconds >= 0 ? Math.round(seconds * 1e3) : void 0;
	}
	const parsed = Date.parse(trimmed);
	if (!Number.isFinite(parsed)) return void 0;
	const delta = parsed - nowMs;
	return delta >= 0 ? Math.round(delta) : void 0;
}
/**
* 计算第 `attempt` 次失败后的重试延迟（指数退避 + jitter）。
*
* - 指数退避：`baseDelayMs * 2^(attempt-1)`，由 `maxDelayMs` 截断
* - jitter：在上一步结果上乘 `0.5 + random * 0.5`（保留 50% 下界，避免退化成同步重击）
* - `Retry-After`：存在时优先采用（不做 jitter），同样由 `maxDelayMs` 截断
*
* `options` 字段：
* - `attempt`：已失败的尝试序号（1 = 首次请求失败）
* - `retryAfterMs`：服务端要求的等待毫秒数（来自 `Retry-After`）
* - `random`：0~1 随机源，默认 `Math.random`；测试注入固定值以获得确定延迟
*/
function computeBackoffDelay(options) {
	const { attempt, policy, retryAfterMs } = options;
	const random = options.random ?? Math.random;
	if (typeof retryAfterMs === "number" && retryAfterMs >= 0) return Math.min(policy.maxDelayMs, Math.round(retryAfterMs));
	const safeAttempt = Number.isFinite(attempt) && attempt > 0 ? Math.floor(attempt) : 1;
	const exponential = policy.baseDelayMs * 2 ** (safeAttempt - 1);
	const capped = Math.min(policy.maxDelayMs, exponential);
	const jitterFactor = .5 + random01(random) * .5;
	return Math.max(0, Math.round(capped * jitterFactor));
}
function random01(random) {
	const value = random();
	if (!Number.isFinite(value)) return .5;
	return Math.min(1, Math.max(0, value));
}
/**
* 从结构化错误里读取 `Retry-After` 解析结果（毫秒）。
*
* `FetcherService.mapError` 会把解析结果写入 `context.retryAfterMs`；
* 缺失时返回 `undefined`。
*/
function readRetryAfterMs(error) {
	if (!(error instanceof WeiboSDKError)) return void 0;
	const value = error.context?.retryAfterMs;
	return typeof value === "number" && Number.isFinite(value) && value >= 0 ? value : void 0;
}
//#endregion
//#region src/services/internal/FetcherService.ts
let traceSeq = 0;
function createTraceId() {
	traceSeq += 1;
	return `${Date.now()}-${traceSeq}`;
}
function getArgsKeys(args) {
	if (!args) return void 0;
	const keys = Object.keys(args);
	if (keys.length === 0) return void 0;
	keys.sort();
	return keys.join(",");
}
/** 微博风控状态码（HTTP 432）。 */
const RATE_LIMIT_STATUS = 432;
/**
* 从响应头里取一个头值（大小写不敏感）。
*/
function getHeaderValue(headers, name) {
	if (!headers) return void 0;
	const lower = name.toLowerCase();
	for (const key of Object.keys(headers)) if (key.toLowerCase() === lower) return headers[key];
}
/** 取结构化错误 context 中的 HTTP 状态码（进 telemetry）。 */
function getErrorStatus(error) {
	if (!(error instanceof WeiboSDKError)) return void 0;
	const status = error.context?.status;
	return typeof status === "number" ? status : void 0;
}
/** 从结构化错误里读取鉴权失败原因（用于 guest token 刷新决策）。 */
function getAuthFailureReason(error) {
	if (!(error instanceof WeiboSDKError)) return void 0;
	const reason = error.context?.authFailureReason;
	if (isAuthFailureReason(reason)) return reason;
	if (error instanceof UnexpectedAPIResponseError) {
		const hint = error.context?.hint;
		if (typeof hint === "string" && /HTML/i.test(hint)) return "html";
	}
}
/** 空 JSON 对象（`{}`）常被上游用作静默登录门控。 */
function isEmptyRecord(value) {
	return isRecord$6(value) && Object.keys(value).length === 0;
}
/** 登录门控文案判定。 */
function looksLikeLoginMessage(message) {
	return /未登录|请登录|登录已过期|登录失效|login|passport|signin/i.test(message ?? "");
}
/**
* 判断当前是否运行在浏览器/浏览器类环境（SPA、userscript、Electron renderer）。
*
* 不直接写 `typeof window` 是因为本仓库 tsconfig 的 `lib` 不含 DOM，
* 这里通过 `globalThis` 做结构化判断，既能通过类型检查，也能覆盖 worker 场景。
*/
function isBrowserRuntime() {
	const scope = globalThis;
	return typeof scope.window !== "undefined" && typeof scope.window?.document !== "undefined";
}
function toTelemetryErrorFields(error) {
	if (error instanceof WeiboSDKError) return {
		error_name: error.name,
		error_message: error.message,
		error_code: error.code,
		error_level: error.level,
		error_retryable: error.retryable
	};
	if (error instanceof Error) return {
		error_name: error.name,
		error_message: error.message
	};
	return { error_name: typeof error };
}
var FetcherService = class {
	config;
	transport;
	auth;
	pipeline;
	rateLimitService;
	hooks;
	telemetry;
	preflight;
	/** 重试退避 / `Retry-After` HTTP date 解析用的时钟（可注入 FakeClock，保证离线测试确定性） */
	clock;
	constructor(config, deps) {
		this.config = config;
		this.telemetry = deps?.telemetry ?? config.telemetry;
		this.pipeline = deps?.pipeline ?? createPluginPipeline(config.plugins);
		const baseTransport = deps?.transport ?? config.transport ?? axiosTransport({ timeoutMs: config.timeout });
		this.transport = this.pipeline.wrapTransport(baseTransport);
		this.auth = deps?.auth ?? createAuthContext(config, { telemetry: this.telemetry });
		const burst = config.burst ?? 3;
		const delay = config.delay ?? 1e3;
		if (!Number.isInteger(burst) || burst < 1) throw new InvalidConfigError("config.burst must be an integer >= 1.", {
			field: "burst",
			value: config.burst
		});
		if (typeof delay !== "number" || !Number.isFinite(delay) || delay < 0) throw new InvalidConfigError("config.delay must be a finite number of milliseconds >= 0 (0 = unlimited).", {
			field: "delay",
			value: config.delay
		});
		this.rateLimitService = deps?.rateLimitService ?? new RateLimitService(burst, delay, void 0, this.telemetry);
		this.hooks = deps?.hooks ?? config.hooks;
		this.preflight = deps?.preflight;
		this.clock = deps?.clock ?? defaultClock;
	}
	newTraceId() {
		return createTraceId();
	}
	/** 当前实例的有效鉴权模式。 */
	get authMode() {
		return this.auth.mode;
	}
	/** guest 模式下的 token 状态（供门面 / CLI 诊断）。 */
	getGuestTokenStatus() {
		return this.auth.guestTokens?.getStatus();
	}
	/** 按端点声明的鉴权要求选择凭证；guest 模式下拒绝 cookie-only 端点。 */
	resolveCredential(endpointAuth, attempt, traceId, endpoint) {
		if (this.auth.mode === "guest" && endpointAuth === "cookie") throw new WeiboSessionExpiredError("This endpoint requires a signed-in Cookie and is unavailable in guest mode.", {
			auth_mode: "guest",
			requiredAuth: "cookie",
			hint: "该能力只能读取登录账号自身的数据，访客模式不可用",
			next: "配置登录 Cookie（config.cookie 或 .env 的 WEIBO_COOKIE）后重试；guest 模式不会静默降级"
		});
		return this.auth.getCredential(endpointAuth, {
			endpoint: endpoint ?? "",
			attempt,
			traceId
		});
	}
	async fetch(resource, args, options) {
		const traceId = options?.traceId ?? createTraceId();
		const startAt = Date.now();
		const credential = options?.credential ?? await this.resolveCredential(options?.auth ?? "cookie", 1, traceId, options?.endpoint);
		const authFields = authTelemetryFields(this.auth.mode, options?.guestRefreshCount, credential.id);
		if (!options?.skipPreflight) try {
			await this.preflight?.();
		} catch (rawError) {
			const error = await this.emitError(rawError, {
				phase: "preflight",
				attempt: 1,
				request: resource,
				args,
				trace_id: traceId,
				timestamp: Date.now()
			});
			await this.emitRequestError({
				traceId,
				phase: "preflight",
				method: resource.method,
				url: resource.url,
				endpoint: options?.endpoint,
				resourceType: options?.resourceType,
				durationMs: Date.now() - startAt,
				authFields,
				error
			});
			throw error;
		}
		await this.emitTelemetry({
			event_name: "request_start",
			timestamp: Date.now(),
			trace_id: traceId,
			method: resource.method,
			url: resource.url,
			endpoint: options?.endpoint,
			resource_type: options?.resourceType,
			args_keys: getArgsKeys(args),
			...authFields
		});
		const policy = resolveRetryPolicy(this.config.retry);
		const maxAttempts = policy.retries + 1;
		const lastContext = {};
		for (let attempt = 1;; attempt++) try {
			return await this.sendAttempt(resource, args, traceId, attempt, options?.endpoint, options?.resourceType, credential, lastContext);
		} catch (rawError) {
			const error = this.mapError(rawError, attempt);
			const kind = classifyRetryableError(error);
			const delayMs = computeBackoffDelay({
				attempt,
				policy,
				retryAfterMs: readRetryAfterMs(error)
			});
			if (kind === "rate_limit") this.pauseRateLimit(delayMs, traceId);
			if (kind !== void 0 && policy.retryOn.includes(kind) && attempt < maxAttempts) {
				const decision = await this.pipeline.beforeRetry({
					...lastContext.current ?? this.createPluginRequestInfo(resource, args, traceId, attempt, options?.endpoint, options?.resourceType, credential),
					maxAttempts,
					reason: kind,
					delayMs,
					retry: true,
					error
				});
				if (decision.retry) {
					await this.emitTelemetry({
						event_name: "request_retry",
						timestamp: Date.now(),
						trace_id: traceId,
						method: resource.method,
						url: resource.url,
						endpoint: options?.endpoint,
						resource_type: options?.resourceType,
						attempt,
						max_attempts: maxAttempts,
						delay_ms: decision.delayMs,
						reason: kind,
						status: getErrorStatus(error),
						...authFields,
						...toTelemetryErrorFields(error)
					});
					await this.clock.sleep(decision.delayMs);
					continue;
				}
			}
			const finalError = await this.emitError(error, {
				phase: "request",
				attempt,
				request: resource,
				args,
				trace_id: traceId,
				timestamp: Date.now()
			});
			await this.emitRequestError({
				traceId,
				phase: "request",
				method: resource.method,
				url: resource.url,
				endpoint: options?.endpoint,
				resourceType: options?.resourceType,
				durationMs: Date.now() - startAt,
				attempt,
				authFields,
				error: finalError
			});
			throw finalError;
		}
	}
	/**
	* 单次尝试：取令牌 → 注入请求头 → 插件 `beforeRequest` → transport → HTTP 状态分类。
	*
	* 每次重试都会重新 `acquire()`，因此 432 后的全局暂停对重试同样生效。
	*/
	async sendAttempt(resource, args, traceId, attempt, endpoint, resourceType, credential, lastContext) {
		const startAt = Date.now();
		await this.rateLimitService.acquire({ trace_id: traceId });
		const authHeaders = await credential.getHeaders();
		const headers = {};
		const merged = {
			"referer": "https://weibo.com/",
			"host": new URL(resource.url).host,
			"user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36",
			...resource.headers,
			...authHeaders
		};
		for (const [key, value] of Object.entries(merged)) headers[key.toLowerCase()] = value;
		const requestContext = {
			method: resource.method,
			url: resource.url,
			headers,
			query: resource.method === "GET" ? args : void 0,
			body: resource.method === "POST" ? args : void 0,
			endpoint,
			resourceType,
			attempt,
			traceId,
			authMode: this.auth.mode,
			credentialId: credential.id
		};
		lastContext.current = requestContext;
		await this.pipeline.beforeRequest(requestContext);
		const proxy = await this.resolveProxy(resource, traceId, attempt, endpoint);
		const transportRequest = {
			method: requestContext.method,
			url: requestContext.url,
			headers: requestContext.headers,
			query: requestContext.query,
			body: requestContext.body,
			timeoutMs: this.config.timeout || 3e4,
			redirect: this.auth.mode === "guest" ? "manual" : "follow",
			...proxy === void 0 ? {} : { proxy },
			meta: {
				endpoint,
				resourceType,
				attempt,
				traceId,
				authMode: this.auth.mode,
				credentialId: credential.id
			}
		};
		const response = await this.transport.send(transportRequest);
		await this.pipeline.afterResponse({
			...requestContext,
			status: response.status,
			responseHeaders: response.headers,
			data: response.data,
			durationMs: Date.now() - startAt
		});
		if (this.auth.mode === "guest" && response.status >= 300 && response.status < 400) {
			const location = String(getHeaderValue(response.headers, "location") ?? "");
			if (location.includes("visitor.passport.weibo.cn")) throw new WeiboSessionExpiredError("Guest token is missing or invalid (visitor entry redirect).", {
				auth_mode: "guest",
				authFailureReason: "visitor_entry",
				status: response.status,
				location,
				endpoint,
				credential_id: credential.id
			});
			if (location.includes("passport.weibo.com") || looksLikeLoginMessage(location)) throw new WeiboSessionExpiredError("Guest identity was rejected (redirected to login).", {
				auth_mode: "guest",
				authFailureReason: "redirect_to_login",
				status: response.status,
				location,
				endpoint,
				credential_id: credential.id
			});
			throw new UnexpectedAPIResponseError(`Unexpected redirect (HTTP ${response.status}) from ${endpoint ?? resource.url}.`, {
				auth_mode: "guest",
				status: response.status,
				location,
				endpoint,
				credential_id: credential.id
			});
		}
		if (response.status >= 400) throw this.mapHttpFailure(response, attempt, endpoint, credential);
		return response.data;
	}
	/** 把 HTTP 状态码映射为结构化错误（432 / 429 / guest 403 / 其它 4xx-5xx）。 */
	mapHttpFailure(response, attempt, endpoint, credential) {
		const status = response.status;
		const retryAfterMs = parseRetryAfter(getHeaderValue(response.headers, "retry-after"), this.clock.now());
		const message = getMessage(response.data) ?? (typeof response.data === "string" ? response.data : void 0);
		if (status === RATE_LIMIT_STATUS || status === 429) return new RateLimitError(`Weibo API rate limited the request (HTTP ${status}).`, {
			status,
			attempt,
			...retryAfterMs === void 0 ? {} : { retryAfterMs },
			...message === void 0 ? {} : { message },
			...credential.id === "" ? {} : { credential_id: credential.id }
		});
		if (status === 403 && this.auth.mode === "guest") return new WeiboSessionExpiredError("Guest identity was rejected by the endpoint (HTTP 403).", {
			status,
			auth_mode: "guest",
			authFailureReason: "forbidden",
			message,
			attempt,
			credential_id: credential.id,
			hint: "该端点可能已要求登录",
			next: "SDK 会自动刷新一次访客 token；持续失败时改用登录 Cookie"
		});
		if (status >= 400 && status < 500) return new UpstreamRejectedError(`Weibo API rejected the request (HTTP ${status}).`, {
			status,
			...message === void 0 ? {} : { message },
			data: response.data,
			endpoint,
			...retryAfterMs === void 0 ? {} : { retryAfterMs },
			credential_id: credential.id,
			hint: "上游拒绝了这次请求，重试同一个请求不会变好",
			next: "按 context.status 排查：400 / 422 检查参数，401 / 403 检查登录态与权限，404 检查 id"
		});
		return new NetworkRequestError(`Request failed with status code ${status}.`, {
			status,
			data: response.data,
			endpoint,
			...retryAfterMs === void 0 ? {} : { retryAfterMs },
			...attempt > 1 ? { attempt } : {},
			credential_id: credential.id
		});
	}
	/**
	* 解析本次请求的代理配置。
	*
	* - 浏览器运行时忽略代理（由宿主决定）；
	* - `config.proxy` 支持静态 URL / 动态 Provider / `false`；
	* - 未配置时返回 `false`（显式直连，避免 Node 环境变量代理造成意外行为）。
	*/
	async resolveProxy(resource, traceId, attempt, endpoint) {
		if (isBrowserRuntime()) return void 0;
		const input = this.config.proxy;
		if (input === void 0 || input === false) return false;
		let value;
		if (typeof input === "string") value = input;
		else value = await input.getProxy({
			url: resource.url,
			method: resource.method,
			endpoint,
			attempt,
			traceId
		});
		if (value === void 0 || value === null || value === "") return false;
		if (typeof value === "string") return value;
		throw new InvalidConfigError("Proxy provider must return a URL string or false.", {
			field: "proxy",
			value
		});
	}
	/**
	* 暂停全局令牌桶（432 / 429 风控协作）。
	*
	* 注入的 `RateLimitService` 可能不支持暂停（如测试替身），异常不得影响业务。
	*/
	pauseRateLimit(ms, traceId) {
		try {
			this.rateLimitService.pause(ms, {
				trace_id: traceId,
				reason: "rate_limit"
			});
		} catch {}
	}
	async request(spec, args, options) {
		const endpointAuth = spec.auth ?? "cookie";
		const credential = await this.resolveCredential(endpointAuth, 1, this.newTraceId(), spec.endpoint);
		const refresh = credential.refresh?.bind(credential);
		let guestRefreshCount = 0;
		let refreshed = false;
		while (true) try {
			return await this.requestOnce(spec, args, options, credential, endpointAuth, guestRefreshCount);
		} catch (error) {
			const reason = getAuthFailureReason(error);
			if (!(!refreshed && reason !== void 0 && this.auth.mode === "guest" && endpointAuth !== "none" && refresh !== void 0 && (this.config.guest?.autoRefresh ?? true))) throw error;
			refreshed = true;
			guestRefreshCount += 1;
			let refreshedOk = false;
			try {
				refreshedOk = await refresh(reason);
			} catch {
				refreshedOk = false;
			}
			if (!refreshedOk) throw error;
		}
	}
	async requestOnce(spec, args, options, credential, endpointAuth, guestRefreshCount) {
		const traceId = this.newTraceId();
		const startAt = Date.now();
		const request = spec.buildResource(args);
		const argsRecord = args ?? void 0;
		const authFields = authTelemetryFields(this.auth.mode, guestRefreshCount, credential.id);
		const raw = await this.fetch(request, argsRecord, {
			...options,
			traceId,
			endpoint: spec.endpoint,
			resourceType: spec.resourceType,
			auth: endpointAuth,
			credential,
			guestRefreshCount
		});
		await this.emitRaw(raw, {
			endpoint: spec.endpoint,
			resourceType: spec.resourceType,
			request,
			args: argsRecord,
			trace_id: traceId,
			timestamp: Date.now()
		});
		if (this.auth.mode === "guest" && endpointAuth === "guest" && isEmptyRecord(raw)) {
			let error = new WeiboSessionExpiredError("Guest request returned an empty JSON object (silent login gate).", {
				endpoint: spec.endpoint,
				args: argsRecord,
				auth_mode: "guest",
				authFailureReason: "empty_object",
				credential_id: credential.id,
				hint: "访客身份被上游静默拒绝",
				next: "稍后重试；若持续失败，检查该端点是否已要求登录"
			});
			error = await this.emitError(error, {
				phase: "response",
				endpoint: spec.endpoint,
				request,
				args: argsRecord,
				trace_id: traceId,
				timestamp: Date.now()
			});
			await this.emitRequestError({
				traceId,
				phase: "response",
				method: request.method,
				url: request.url,
				endpoint: spec.endpoint,
				resourceType: spec.resourceType,
				durationMs: Date.now() - startAt,
				authFields,
				error
			});
			throw error;
		}
		const ok = getOk(raw);
		if (spec.okPolicy?.mode === "require_ok_1" && isRecord$6(raw)) {
			const okNumber = ok ?? 0;
			const message = getMessage(raw);
			const isEmptyResult = okNumber !== 1 && (spec.okPolicy.isEmptyResult?.({
				endpoint: spec.endpoint,
				args: argsRecord,
				ok: okNumber,
				message,
				raw
			}) ?? false);
			if (okNumber !== 1 && !isEmptyResult) {
				const looksLikeAuthFailure = okNumber === -100 || looksLikeLoginMessage(message);
				const notOkContext = {
					endpoint: spec.endpoint,
					ok: okNumber,
					message,
					args: argsRecord,
					auth_mode: this.auth.mode,
					credential_id: credential.id,
					...okNumber === -100 ? { authFailureReason: "ok_minus_100" } : {}
				};
				let error = spec.okPolicy.notOkError?.({
					endpoint: spec.endpoint,
					args: argsRecord,
					ok: okNumber,
					message,
					raw
				});
				if (!error) error = looksLikeAuthFailure ? new WeiboSessionExpiredError("Weibo session is missing or expired (ok != 1).", {
					...notOkContext,
					hint: this.auth.mode === "guest" ? "访客 token 可能已失效" : "Cookie 可能已过期或未登录",
					next: this.auth.mode === "guest" ? "SDK 会自动刷新一次访客 token；持续失败时稍后重试或显式提供 config.guest.token" : "在浏览器打开 weibo.com 确认已登录，重新导出 Cookie 后更新 .env 的 WEIBO_COOKIE（或传 --cookie）"
				}) : new WeiboAPINotOkError(`Weibo API returned ok != 1 (${spec.endpoint}).`, {
					...notOkContext,
					raw
				});
				error = await this.emitError(error, {
					phase: "response",
					endpoint: spec.endpoint,
					request,
					args: argsRecord,
					ok: okNumber,
					message,
					trace_id: traceId,
					timestamp: Date.now()
				});
				await this.emitRequestError({
					traceId,
					phase: "response",
					method: request.method,
					url: request.url,
					endpoint: spec.endpoint,
					resourceType: spec.resourceType,
					durationMs: Date.now() - startAt,
					ok: okNumber,
					message,
					authFields,
					error
				});
				throw error;
			}
		}
		const parsed = spec.schema.safeParse(raw);
		if (!parsed.success) {
			const isNonJson = !isRecord$6(raw);
			const rawText = typeof raw === "string" ? raw : "";
			const looksLikeLoginPage = isNonJson && /<html/i.test(rawText) && /登录|login|passport/i.test(rawText);
			let error = new UnexpectedAPIResponseError(isNonJson ? `Weibo API response is not a JSON object (${spec.endpoint}). Likely login/challenge page or endpoint removed; raw was ${typeof raw}.` : `Weibo API response failed schema validation (${spec.endpoint}).`, {
				endpoint: spec.endpoint,
				args: argsRecord,
				raw: isNonJson && typeof raw === "string" ? raw.slice(0, 200) : raw,
				zodIssues: isNonJson ? [] : parsed.error.issues,
				auth_mode: this.auth.mode,
				credential_id: credential.id,
				...isNonJson && looksLikeLoginPage ? { authFailureReason: "html" } : {},
				...isNonJson ? {
					hint: looksLikeLoginPage ? "响应是 HTML 登录 / 风控页，而不是 JSON" : "响应不是 JSON，端点可能已下线或需要登录态",
					next: this.auth.mode === "guest" ? "SDK 会自动刷新一次访客 token；持续失败时稍后重试或改用登录 Cookie" : looksLikeLoginPage ? "在浏览器打开 weibo.com 确认已登录，重新导出 Cookie 后重试" : "检查该端点是否仍存在；如为登录态问题，请更新 Cookie"
				} : {}
			});
			error = await this.emitError(error, {
				phase: "parse",
				endpoint: spec.endpoint,
				request,
				args: argsRecord,
				trace_id: traceId,
				timestamp: Date.now()
			});
			await this.emitRequestError({
				traceId,
				phase: "parse",
				method: request.method,
				url: request.url,
				endpoint: spec.endpoint,
				resourceType: spec.resourceType,
				durationMs: Date.now() - startAt,
				authFields,
				error
			});
			throw error;
		}
		const data = parsed.data;
		await this.emitTelemetry({
			event_name: "request_success",
			timestamp: Date.now(),
			trace_id: traceId,
			method: request.method,
			url: request.url,
			endpoint: spec.endpoint,
			resource_type: spec.resourceType,
			duration_ms: Date.now() - startAt,
			ok: ok ?? void 0,
			...authFields
		});
		return data;
	}
	async emitRaw(raw, meta) {
		await this.hooks?.onRaw?.(raw, meta);
	}
	/**
	* 终态错误：先交给插件 `onError`（可替换），再触发 legacy `hooks.onError`。
	*
	* @returns 最终错误（插件可能替换）
	*/
	async emitError(error, meta) {
		const replaced = await this.pipeline.onError({
			method: meta.request?.method ?? "GET",
			url: meta.request?.url ?? "",
			headers: meta.request?.headers ?? {},
			endpoint: meta.endpoint,
			attempt: meta.attempt ?? 1,
			traceId: meta.trace_id,
			authMode: this.auth.mode,
			phase: meta.phase,
			error,
			authFailureReason: getAuthFailureReason(error)
		});
		await this.hooks?.onError?.(replaced, meta);
		return replaced;
	}
	/**
	* 统一发出 `request_error`。
	*
	* 所有失败分支共享同一组字段（trace / method / url / endpoint / auth / error），
	* 避免逐处手写导致字段漂移；分支差异只通过参数表达。
	*/
	async emitRequestError(params) {
		await this.emitTelemetry({
			event_name: "request_error",
			timestamp: Date.now(),
			trace_id: params.traceId,
			phase: params.phase,
			method: params.method,
			url: params.url,
			endpoint: params.endpoint,
			resource_type: params.resourceType,
			duration_ms: params.durationMs,
			attempt: params.attempt,
			ok: params.ok,
			message: params.message,
			...params.authFields,
			...toTelemetryErrorFields(params.error)
		});
	}
	async emitTelemetry(event) {
		this.pipeline.observe(event);
		try {
			await this.telemetry?.emit(event);
		} catch {}
	}
	createPluginRequestInfo(resource, args, traceId, attempt, endpoint, resourceType, credential) {
		return {
			method: resource.method,
			url: resource.url,
			headers: { ...resource.headers ?? {} },
			query: resource.method === "GET" ? args : void 0,
			body: resource.method === "POST" ? args : void 0,
			endpoint,
			resourceType,
			attempt,
			traceId,
			authMode: this.auth.mode,
			credentialId: credential.id
		};
	}
	mapError(error, attempt = 1) {
		if (error instanceof TransportFailure) {
			const cause = error.cause;
			const code = typeof cause?.code === "string" ? { code: cause.code } : {};
			if (error.kind === "timeout") return new ConnectionTimeoutError(error.message, {
				...code,
				...attempt > 1 ? { attempt } : {}
			});
			return new NetworkRequestError(error.message, {
				...code,
				...attempt > 1 ? { attempt } : {}
			});
		}
		return error;
	}
};
//#endregion
//#region src/services/public/CommentHistoryService.ts
/** `max_id` 归一化：接受正有限数或数字字符串，其余按「未指定」处理。 */
function normalizeMaxId$2(maxId) {
	if (maxId === void 0 || maxId === null) return void 0;
	const parsed = typeof maxId === "number" ? maxId : typeof maxId === "string" && maxId.trim() !== "" ? Number(maxId) : NaN;
	return Number.isFinite(parsed) && parsed > 0 ? parsed : void 0;
}
/** 页码归一化：只接受 >= 1 的有限数；其余按「未指定」处理。 */
function normalizePage$5(page) {
	if (page === void 0 || !Number.isFinite(page)) return void 0;
	const normalized = Math.floor(page);
	return normalized >= 1 ? normalized : void 0;
}
/** 游标解析：上游 `next_cursor` 声明为 number | string；非法值按 `0`（到底）处理。 */
function parseCursor$2(value) {
	const parsed = typeof value === "number" ? value : typeof value === "string" && value.trim() !== "" ? Number(value) : NaN;
	return Number.isFinite(parsed) ? parsed : 0;
}
/** `total_number` 实测可能缺失或为异常值；只接受有限的非负数。 */
function parseTotal$3(value) {
	const parsed = typeof value === "number" ? value : typeof value === "string" && value.trim() !== "" ? Number(value) : void 0;
	return parsed !== void 0 && Number.isFinite(parsed) && parsed >= 0 ? parsed : void 0;
}
/** 评论的 raw id（`idstr` 优先，退回 `id`）；缺失时为空串。 */
function rawCommentId(item) {
	if (!item || typeof item !== "object") return "";
	const record = item;
	return String(record.idstr || record.id || "");
}
/**
* 我的评论历史领域服务（D2）。
*
* 对应 `GET https://weibo.com/ajax/message/myCmt`：**只读当前登录用户自己发表的历史评论**
* （隐私边界=「我评论过别人什么」，不涉及任何他人评论列表的下发；由 Cookie 决定身份，
* 端点不接受 uid 参数，因此本服务也不提供 `uid` 入参）。
*
* 分页语义（实测 2026-10-20）：
* - 首屏不带参数即可（等价 `page=1`）；翻页用 `max_id=<上一页 data.next_cursor>`；
* - `page=<n>`（1 基）同样生效，与 `max_id` 等价；`cursor=` 参数**被上游忽略**，本服务不发；
* - 停止条件：`data.next_cursor === 0`（此时 `comments: []`）。
*
* 每条评论内嵌完整的 `status`（被评论微博）与 `user`，因此单页体积偏大（~460K）；
* 归一化后只暴露契约字段（见 {@link ITweetComment}）。
*/
var CommentHistoryService = class extends FetcherService {
	/**
	* @param config SDK 配置（Cookie / 限流 / hooks / telemetry）
	* @param deps 可选依赖覆盖（axios 实例、Auth/RateLimit 服务、hooks），主要用于测试注入
	*/
	constructor(config, deps) {
		super(config, deps);
	}
	/**
	* 获取并归一化一页「我的评论」（游标分页）。
	*
	* 参数优先级：`maxId` > `page` > 都不传（首屏）。单页内按评论 id 去重（保持上游顺序）；
	* `hasMore = cursor !== 0 && comments.length > 0`。
	*
	* @param options 分页选项
	* @param options.maxId 游标（上游 `max_id`，即上一页的 `cursor`；数字字符串自动转 number）
	* @param options.page 页码（1 基，与 `maxId` 等价；未给 `maxId` 时生效）
	* @returns 本页归一化评论 + 下一页游标 + 上游 `total_number`
	*
	* @throws `WeiboAPINotOkError` 上游 `ok !== 1`（如 Cookie 失效）
	* @throws `UnexpectedAPIResponseError` 响应不满足 `myCommentsSpec.schema`（含 HTML 登录页）
	* @throws `RateLimitError` / `NetworkRequestError` / `ConnectionTimeoutError` 传输层错误
	*
	* @example
	* const page1 = await sdk.commentHistory.listMine()
	* const page2 = await sdk.commentHistory.listMine({ maxId: page1.cursor })
	*/
	async listMine(options = {}) {
		const traceId = this.newTraceId();
		const startAt = Date.now();
		const page = await this.fetchPage(options);
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: traceId,
			model: "Tweet",
			count: page.comments.length,
			duration_ms: Date.now() - startAt
		});
		const result = {
			cursor: page.cursor,
			hasMore: page.cursor !== 0 && page.comments.length > 0,
			comments: page.comments
		};
		if (page.total !== void 0) result.total = page.total;
		return result;
	}
	/**
	* 流式获取「我的评论」历史（游标自动翻页 + 跨页去重）。
	*
	* 首轮用调用方给的 `maxId` / `page`（都不给则取首屏），之后每轮把上一页的
	* `cursor` 作为 `maxId` 继续。停止条件（任一命中即结束）：
	* 1. `next_cursor === 0`（上游到底，`comments` 为空）；
	* 2. 空页（`comments.length === 0`）；
	* 3. 游标不前进（新的 `next_cursor` 与本次请求用的游标相同）；
	* 4. 整页重复（本页全部评论都已在之前页出现过，通常是上游忽略了游标）；
	* 5. 达到 `maxPages`。
	*
	* @param options 翻页选项
	* @param options.maxId 起始游标（缺省 = 首屏）
	* @param options.page 起始页码（1 基；未给 `maxId` 时生效）
	* @param options.maxPages 最多翻页数（默认不限）
	* @param options.onProgress 每页进度回调；回调抛错不会中断流
	*
	* @throws 与 `listMine` 相同的异常（第 N 页失败即整体抛错，已 yield 的条目不回滚）
	*
	* @example
	* for await (const comment of sdk.commentHistory.streamMine({ maxPages: 3 })) {
	*   console.log(comment.parentMblogId, comment.text)
	* }
	*/
	async *streamMine(options = {}) {
		const maxPages = options.maxPages ?? Number.POSITIVE_INFINITY;
		const range = createStreamRange(options, (comment) => comment.createdAt);
		const traceId = this.newTraceId();
		const startAt = Date.now();
		const seen = /* @__PURE__ */ new Set();
		let cursor = normalizeMaxId$2(options.maxId);
		let pageNo = normalizePage$5(options.page) ?? 1;
		let pagesFetched = 0;
		let processed = 0;
		let total;
		while (pagesFetched < maxPages) {
			const requestOptions = cursor !== void 0 ? { maxId: cursor } : options.page !== void 0 ? { page: pageNo } : {};
			const page = await this.fetchPage(requestOptions);
			pagesFetched += 1;
			if (page.rawCount === 0) break;
			const fresh = [];
			for (const comment of page.comments) {
				if (comment.id) {
					if (seen.has(comment.id)) continue;
					seen.add(comment.id);
				}
				fresh.push(comment);
			}
			if (fresh.length === 0) break;
			for (const comment of fresh) {
				const decision = range.decide(comment);
				if (decision === "stop") break;
				if (decision === "skip") continue;
				processed += 1;
				yield comment;
			}
			if (page.total !== void 0) total = page.total;
			const progress = {
				cursor: page.cursor,
				page: pageNo,
				processed,
				pageSize: page.comments.length
			};
			if (total !== void 0) progress.total = total;
			try {
				await options.onProgress?.(progress);
			} catch {}
			if (range.stopped) break;
			if (page.cursor === 0) break;
			if (cursor !== void 0 && page.cursor === cursor) break;
			cursor = page.cursor;
			pageNo += 1;
		}
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: traceId,
			model: "Tweet",
			count: processed,
			duration_ms: Date.now() - startAt
		});
	}
	/**
	* 拉取一页原始响应（schema 已校验），供归档编排生成 `schemaDigest` 使用。
	*
	* @internal
	*/
	async fetchRawPage(options = {}) {
		return this.request(myCommentsSpec, this.buildArgs(options));
	}
	/** 组装上游参数：`max_id` 优先，其次 `page`，都不给则首屏（不带参数）。 */
	buildArgs(options) {
		const maxId = normalizeMaxId$2(options.maxId);
		if (maxId !== void 0) return { max_id: maxId };
		const page = normalizePage$5(options.page);
		return page !== void 0 ? { page } : {};
	}
	/** 拉取一页并做单页去重 / 游标与总数解析；不做跨页去重（由 `streamMine` 负责）。 */
	async fetchPage(options) {
		const raw = await this.request(myCommentsSpec, this.buildArgs(options));
		const seen = /* @__PURE__ */ new Set();
		const comments = [];
		for (const item of raw.data.comments) {
			const id = rawCommentId(item);
			if (id) {
				if (seen.has(id)) continue;
				seen.add(id);
			}
			comments.push(normalizeComment(item));
		}
		return {
			comments,
			cursor: parseCursor$2(raw.data.next_cursor),
			total: parseTotal$3(raw.data.total_number),
			rawCount: raw.data.comments.length
		};
	}
};
//#endregion
//#region src/models/data/Favorite.ts
function isRecord$5(value) {
	return typeof value === "object" && value !== null && !Array.isArray(value);
}
/**
* 收藏项自带的标签字段（`favorites/all_fav` 的 `tags`）。
*
* 现有真实 fixture 的标签均为空数组，上游标签元素结构尚未抓包；这里不猜 schema，
* 只在过滤时兼容常见字段名。出现真实样本后应收窄为明确的 Zod schema。
*/
const TAG_ID_KEYS = [
	"id",
	"idstr",
	"tag_id",
	"tagid"
];
const TAG_NAME_KEYS = [
	"name",
	"tag_name",
	"title",
	"tag"
];
const TAG_KEYS = [...TAG_ID_KEYS, ...TAG_NAME_KEYS];
/**
* 判断收藏项是否带有指定标签（按 id 或名称精确匹配）。
*
* 匹配范围：`tags` 数组中的字符串/数字元素，以及对象元素的 `id` / `idstr` /
* `tag_id` / `tagid` / `name` / `tag_name` / `title` / `tag` 字段。
* 标签元素结构未抓包，因此对无法识别的元素一律返回 `false`。
*
* @param raw `favorites/all_fav` 的单个收藏项（未知结构）
* @param tag 标签 id 或名称
* @returns 命中返回 `true`
*/
function matchesFavoriteTag(raw, tag) {
	if (!isRecord$5(raw)) return false;
	const tags = raw.tags;
	if (!Array.isArray(tags)) return false;
	const wanted = String(tag);
	return tags.some((entry) => {
		if (typeof entry === "string" || typeof entry === "number") return String(entry) === wanted;
		if (!isRecord$5(entry)) return false;
		return TAG_KEYS.some((key) => {
			const value = entry[key];
			return (typeof value === "string" || typeof value === "number") && String(value) === wanted;
		});
	});
}
/**
* 归一化收藏标签（`favorites/tags` 的 `tags[]`）。
*
* 上游标签元素结构尚未抓包，按常见键做 best-effort 映射：
* 字符串 / 数字元素同时作为 id 与名称；对象元素读取已知键。
* 两者都取不到时返回 `undefined`，由服务层跳过。
*/
function normalizeFavoriteTag(raw) {
	if (typeof raw === "string" || typeof raw === "number") {
		const value = String(raw);
		return value === "" ? void 0 : {
			id: value,
			name: value
		};
	}
	if (!isRecord$5(raw)) return void 0;
	const valueOf = (keys) => {
		for (const key of keys) {
			const value = raw[key];
			if (typeof value === "string" && value !== "") return value;
			if (typeof value === "number" && Number.isFinite(value)) return String(value);
		}
	};
	const id = valueOf(TAG_ID_KEYS);
	const name = valueOf(TAG_NAME_KEYS);
	if (id === void 0 && name === void 0) return void 0;
	const tag = {};
	if (id !== void 0) tag.id = id;
	if (name !== void 0) tag.name = name;
	return tag;
}
//#endregion
//#region src/services/endpoints/favorite.ts
const FavoritesArgsSchema = object({
	uid: string(),
	page: number().optional(),
	with_total: boolean().optional()
}).strict();
const FavoriteItemSchema = object({
	id: union([string(), number()]).optional(),
	idstr: string().optional(),
	mblogid: string(),
	mid: string().optional(),
	created_at: string().optional(),
	text: string().optional(),
	text_raw: string().optional(),
	source: string().optional(),
	visible: object({
		type: number(),
		list_id: number().optional()
	}).loose().optional(),
	user: object({
		id: union([string(), number()]).optional(),
		idstr: string().optional(),
		screen_name: string().optional(),
		avatar_hd: string().optional(),
		avatar_large: string().optional(),
		profile_image_url: string().optional(),
		verified: boolean().optional(),
		verified_type: number().optional()
	}).loose().nullable().optional(),
	attitudes_count: number().optional(),
	comments_count: number().optional(),
	reposts_count: number().optional(),
	pic_ids: array(string()).optional(),
	pic_infos: record(string(), PicInfoSchema).optional(),
	tags: array(unknown()).optional(),
	annotations: array(unknown()).optional(),
	page_info: record(string(), unknown()).optional()
}).loose().extend({ retweeted_status: lazy(() => FavoriteItemSchema).nullable().optional() });
const favoritesSpec = defineEndpoint({
	resourceType: "FAVORITES_ALLFAV",
	endpoint: "ajax/favorites/all_fav",
	argsSchema: FavoritesArgsSchema,
	buildResource: ({ uid }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/favorites/all_fav",
		headers: { referer: `https://weibo.com/u/${uid}` }
	}),
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		count: number().optional(),
		total_page: number().optional(),
		data: object({
			status: array(FavoriteItemSchema),
			total_number: number().optional()
		}).loose()
	}).loose()
});
const favoritesTagsSpec = defineEndpoint({
	resourceType: "FAVORITES_TAGS",
	endpoint: "ajax/favorites/tags",
	argsSchema: object({}).strict(),
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/favorites/tags",
		headers: { referer: "https://weibo.com/fav" }
	}),
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		tags: array(unknown()),
		total_number: number().optional(),
		unclassified_num: number().optional(),
		fav_total_num: number().optional()
	}).loose()
});
//#endregion
//#region src/services/public/FavoriteService.ts
/** 页码归一化：只接受 >= 1 的有限数；其余按「未指定」处理（上游 page 从 1 开始，0 会 400）。 */
function normalizePage$4(page) {
	if (page === void 0 || !Number.isFinite(page)) return void 0;
	const normalized = Math.floor(page);
	return normalized >= 1 ? normalized : void 0;
}
/** `total_number` 实测可能缺失或为异常值；只接受有限的非负数。 */
function parseTotal$2(value) {
	const parsed = typeof value === "number" ? value : typeof value === "string" && value.trim() !== "" ? Number(value) : void 0;
	return parsed !== void 0 && Number.isFinite(parsed) && parsed >= 0 ? parsed : void 0;
}
/** 单页内按 `mblogid` 去重（保持上游顺序）。 */
function uniqueByMblogId(items) {
	const seen = /* @__PURE__ */ new Set();
	const out = [];
	for (const item of items) {
		if (seen.has(item.mblogid)) continue;
		seen.add(item.mblogid);
		out.push(item);
	}
	return out;
}
/**
* 收藏领域服务。
*
* 提供收藏夹内容（page 分页）与收藏标签读取；`listFavorites` / `streamFavorites`
* 在 raw 响应之上做归一化、去重与客户端标签过滤，`ArchiveService` 的 favorites
* 阶段仍使用 raw 的 `getFavorites`。
*/
var FavoriteService = class extends FetcherService {
	/**
	* @param config SDK 配置（Cookie / 限流 / hooks / telemetry）
	* @param deps 可选依赖覆盖（axios 实例、Auth/RateLimit 服务、hooks），主要用于测试注入
	*/
	constructor(config, deps) {
		super(config, deps);
	}
	/**
	* 获取收藏夹 GET /ajax/favorites/all_fav
	*
	* 内部固定 `with_total=true`：否则 `data` 返回裸数组而非 `{ status: [...] }` 对象，schema 校验会失败。
	*
	* @param uid 收藏所属用户 UID
	* @param page 页码（从 1 开始；缺省 = 第一页；`< 1` / 非有限数按第一页处理）
	* @returns 校验后的收藏响应，`data.status` 为收藏微博数组、`data.total_number` 为总数
	*/
	async fetchRawFavorites(uid, page) {
		const args = {
			uid,
			with_total: true
		};
		const normalizedPage = normalizePage$4(page);
		if (normalizedPage !== void 0) args.page = normalizedPage;
		return await this.request(favoritesSpec, args);
	}
	/**
	* 获取并归一化一页收藏（page 游标）。
	*
	* 单页内按 `mblogid` 去重；`tag` 为客户端过滤（基于收藏项自带的 `tags` 字段）。
	* `hasMore` 依据 `total_page` / `total_number` 估算，跨页去重由 `streamFavorites` 负责。
	*
	* @param uid 收藏所属用户 UID
	* @param options 分页 / 过滤选项
	* @param options.page 页码（从 1 开始，缺省 1）
	* @param options.tag 只保留带指定标签的收藏（标签 id 或名称）
	* @returns 归一化后的本页收藏 + 下一页页码
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async listFavorites(uid, options = {}) {
		const page = normalizePage$4(options.page) ?? 1;
		const rawPage = await this.fetchFavoritePage(uid, page);
		const tweets = rawPage.items.filter((item) => options.tag === void 0 || matchesFavoriteTag(item, options.tag)).map((item) => new Tweet(item));
		return {
			page: page + 1,
			hasMore: rawPage.hasMore,
			total: rawPage.total,
			totalPages: rawPage.totalPages,
			tweets
		};
	}
	/**
	* 流式获取收藏夹（自动翻页 + 跨页去重 + 可选标签过滤）。
	*
	* 逐条产出归一化后的 `Tweet`；停止条件为：空页、整页重复（上游忽略 page）、
	* 达到 `total_page` / `total_number`、达到 `maxPages`。`tag` 过滤在去重之后应用，被过滤掉的
	* 条目仍参与重复页判定，避免上游重复返回同一页时死循环。
	*
	* @param uid 收藏所属用户 UID
	* @param options 翻页 / 过滤选项
	* @param options.page 起始页码（从 1 开始，缺省 1）
	* @param options.tag 只产出带指定标签的收藏（标签 id 或名称）
	* @param options.maxPages 最多翻页数（默认不限）
	* @param options.onProgress 每页进度回调；异常不会中断流
	*
	* @example
	* for await (const tweet of sdk.favorites.streamFavorites('1111681197')) {
	*   console.log(tweet.mblogId, tweet.text)
	* }
	*/
	async *streamFavorites(uid, options = {}) {
		const maxPages = options.maxPages ?? Number.POSITIVE_INFINITY;
		const range = createStreamRange(options);
		const tag = options.tag;
		let page = normalizePage$4(options.page) ?? 1;
		let pages = 0;
		let processed = 0;
		const seen = /* @__PURE__ */ new Set();
		while (pages < maxPages) {
			const rawPage = await this.fetchFavoritePage(uid, page);
			if (rawPage.items.length === 0) break;
			const fresh = rawPage.items.filter((item) => !seen.has(item.mblogid));
			if (fresh.length === 0) break;
			for (const item of fresh) seen.add(item.mblogid);
			const matched = tag === void 0 ? fresh : fresh.filter((item) => matchesFavoriteTag(item, tag));
			for (const item of matched) {
				const tweet = new Tweet(item);
				const decision = range.decide(tweet);
				if (decision === "stop") break;
				if (decision === "skip") continue;
				processed += 1;
				yield tweet;
			}
			try {
				await options.onProgress?.({
					uid,
					page,
					processed,
					total: rawPage.total,
					totalPages: rawPage.totalPages,
					pageSize: rawPage.items.length,
					matched: matched.length
				});
			} catch {}
			if (range.stopped) break;
			if (!rawPage.hasMore) break;
			page += 1;
			pages += 1;
		}
	}
	/**
	* 获取收藏夹标签原始响应（低层数据源，公开使用请走 `getTags`）
	*/
	async fetchRawTags() {
		return await this.request(favoritesTagsSpec, {});
	}
	/**
	* 获取收藏夹标签（归一化）。
	*
	* 上游标签元素结构尚无真实样本；按常见键做 best-effort 映射。
	*/
	async getTags() {
		const raw = await this.fetchRawTags();
		const tags = [];
		for (const item of raw.tags) {
			const tag = normalizeFavoriteTag(item);
			if (tag) tags.push(tag);
		}
		const result = { tags };
		if (raw.total_number !== void 0) result.total = raw.total_number;
		return result;
	}
	/**
	* 拉取并做单页去重 / 分页字段解析；`hasMore` 只描述上游分页，不感知 tag 过滤。
	*
	* 优先用顶层 `total_page`（线上实测存在，且比 `total_number` 可靠）；
	* 部分 fixture 缺该字段时退回 `total_number` 估算。
	*/
	async fetchFavoritePage(uid, page) {
		const raw = await this.fetchRawFavorites(uid, page);
		const items = uniqueByMblogId(raw.data.status || []);
		const total = parseTotal$2(raw.data.total_number);
		const totalPages = parseTotal$2(raw.total_page);
		return {
			items,
			total,
			totalPages,
			hasMore: items.length > 0 && (totalPages !== void 0 && totalPages > 0 ? page < totalPages : total === void 0 || total <= 0 || page * items.length < total)
		};
	}
};
//#endregion
//#region src/utils/sessionUid.ts
/**
* 从 `/ajax/profile/detail` 的 `verified_url` 解析当前登录账号 uid。
*
* 上游响应没有独立的「我的 uid」字段；`verified_url` 形如
* `https://verified.weibo.com/verify?fr=myverified?uid=7679065628`。
* 无法解析时返回 `undefined`，调用方应视为「未知」而不是失败。
*/
function parseSessionUid(details) {
	return details.verified_url?.match(/[?&]uid=(\d+)/)?.[1];
}
//#endregion
//#region src/models/data/User.ts
function isRecord$4(value) {
	return !!value && typeof value === "object" && !Array.isArray(value);
}
function firstText$1(...values) {
	for (const value of values) {
		if (typeof value === "string" && value.trim() !== "") return value;
		if (typeof value === "number" && Number.isFinite(value)) return String(value);
	}
}
/**
* 解析计数：接受 number、数字字符串与 m 站缩写（`27089` / `2.7万` / `1.2亿`）。
*
* 无法解析时返回 `undefined`，由调用方决定是否补 0。
*/
function parseCompactCount(value) {
	if (typeof value === "number") return Number.isFinite(value) ? value : void 0;
	if (typeof value !== "string") return void 0;
	const match = /^(\d+(?:\.\d+)?)\s*(万|亿)?$/.exec(value.trim());
	if (!match) return void 0;
	const base = Number(match[1]);
	if (!Number.isFinite(base)) return void 0;
	if (match[2] === "万") return Math.round(base * 1e4);
	if (match[2] === "亿") return Math.round(base * 1e8);
	return base;
}
function toGender(value) {
	if (value === "m") return "m";
	if (value === "f") return "f";
	return "n";
}
function normalizeProfileUrl(profileUrl, id) {
	if (profileUrl) {
		if (/^https?:\/\//.test(profileUrl)) return profileUrl;
		return `https://weibo.com${profileUrl.startsWith("/") ? "" : "/"}${profileUrl}`;
	}
	return id ? `https://weibo.com/u/${id}` : "";
}
/**
* 归一化用户简版（`friendships.users[]` / `followContent` / m 站容器 / 搜索卡片）。
*
* 纯函数；id 缺失时返回空串，由服务层过滤。计数缺失按 0 处理，与 `IUser.stats` 一致。
*/
function normalizeUserBrief(raw) {
	const record = isRecord$4(raw) ? raw : {};
	const id = firstText$1(record.idstr, record.id) ?? "";
	const user = {
		id,
		name: firstText$1(record.screen_name, record.name) ?? "",
		avatar: firstText$1(record.avatar_hd, record.avatar_large, record.profile_image_url) ?? "",
		url: normalizeProfileUrl(firstText$1(record.profile_url), id),
		gender: toGender(record.gender),
		stats: {
			followers: parseCompactCount(record.followers_count) ?? 0,
			friends: parseCompactCount(record.friends_count ?? record.follow_count) ?? 0,
			statuses: parseCompactCount(record.statuses_count) ?? 0
		},
		verified: record.verified === true,
		verifiedType: typeof record.verified_type === "number" ? record.verified_type : -1
	};
	const description = firstText$1(record.description);
	if (description) user.description = description;
	const location = firstText$1(record.location);
	if (location) user.location = location;
	const verifiedReason = firstText$1(record.verified_reason);
	if (verifiedReason) user.verifiedReason = verifiedReason;
	if (typeof record.following === "boolean") user.following = record.following;
	if (typeof record.follow_me === "boolean") user.followedBy = record.follow_me;
	return user;
}
/**
* 归一化当前登录账号资料（`ajax/profile/detail` 不带 uid 的响应）。
*
* 纯函数；只映射该端点实际下发的字段，缺失即缺省。
*/
function normalizeSelfProfile(details) {
	const profile = {
		gender: toGender(details.gender),
		links: (details.links ?? []).map((link) => ({
			title: link.title ?? "",
			url: link.url ?? ""
		}))
	};
	const uid = parseSessionUid(details);
	if (uid) profile.uid = uid;
	if (details.created_at) profile.createdAt = details.created_at;
	const description = details.desc_text || details.description;
	if (description) profile.description = description;
	const ipLocation = details.ip_location?.replace("IP属地：", "");
	if (ipLocation) profile.ipLocation = ipLocation;
	if (details.birthday) profile.birthday = details.birthday;
	if (details.education?.school) profile.school = details.education.school;
	if (details.sunshine_credit?.level) profile.creditLevel = details.sunshine_credit.level;
	if (typeof details.followers?.total_number === "number") profile.followers = details.followers.total_number;
	const labelDesc = normalizeLabelDesc(details.label_desc);
	if (labelDesc) profile.labelDesc = labelDesc;
	const realName = details.real_name?.name?.replace("姓名：", "");
	if (realName) profile.realName = realName;
	const company = details.company || details.career?.company;
	if (company) profile.company = company;
	const hometown = details.hometown?.trim().replace(/^家乡：/, "");
	if (hometown) profile.hometown = hometown;
	return profile;
}
function normalizeLabelDesc(labels) {
	if (!Array.isArray(labels) || labels.length === 0) return void 0;
	const out = [];
	for (const label of labels) {
		if (!label || typeof label.name !== "string" || label.name.length === 0) continue;
		const item = { name: label.name };
		if (typeof label.scheme_url === "string" && label.scheme_url.length > 0) item.schemeUrl = label.scheme_url;
		if (label.normal_mode) item.normalMode = {
			wordColor: label.normal_mode.word_color ?? "",
			backgroundColor: label.normal_mode.background_color ?? ""
		};
		if (label.dark_mode) item.darkMode = {
			wordColor: label.dark_mode.word_color ?? "",
			backgroundColor: label.dark_mode.background_color ?? ""
		};
		out.push(item);
	}
	return out.length > 0 ? out : void 0;
}
/**
* 用户领域模型（`IUser` 的具体实现）。
*
* 由两份 raw 响应（`userInfo` + `userDetails`）归一化而来，纯数据载体、不发请求：
* 缺失字段按 fallback 链取值，无法确定的字段（如 `birthday` / `realName` / `school`）
* 保持 `undefined`，而不是伪造默认值。
*/
var User = class {
	/** 头像 URL，fallback 链：`avatar_hd` → `avatar_large` → `profile_image_url` */
	avatar;
	/** 生日（raw `birthday`，如 `1990-01-01`）；未公开时为 `undefined` */
	birthday;
	/** 公司（raw `company`，否则取 `career.company`） */
	company;
	/** 主页封面图（raw `cover_image_phone`） */
	cover;
	/** 注册时间（raw `created_at` 原样字符串） */
	createdAt;
	/** 阳光信用等级（raw `sunshine_credit.level`，缺省为 `'0'`） */
	creditLevel;
	/** 个人简介，fallback 到详情页 `desc_text` */
	description;
	/** 外部链接（raw `links`，仅保留 `title` / `url`） */
	externalLinks;
	/** 性别，fallback 到详情页 `gender`，仍缺省则 `Unknown`（`'n'`） */
	gender;
	/** 数字 UID 字符串（优先 `idstr`） */
	id;
	/** 所在地（优先详情页 `ip_location`，去掉 `IP属地：` 前缀） */
	location;
	/** 昵称（raw `screen_name`） */
	name;
	/** 实名（raw `real_name.name`，去掉 `姓名：` 前缀） */
	realName;
	/** 学校（raw `education.school`） */
	school;
	/** 微博会员等级（raw `svip`） */
	svip;
	/** 微博会员等级（raw `mbrank`） */
	mbrank;
	/** 家乡（详情页 raw `hometown`） */
	hometown;
	/** 用户标签（详情页 raw `label_desc[]`） */
	labelDesc;
	/** 计数器（粉丝 / 关注 / 微博数），非数字按 0 处理 */
	stats;
	/** 主页地址；`https://weibo.com` + raw `profile_url` */
	url;
	/** 认证信息：是否认证、认证类型（缺省 -1）、认证说明 */
	verification;
	/**
	* @param userInfo 用户简版 raw 响应（`ajax/profile/info` 的 `data.user`）
	* @param userDetails 用户详情 raw 响应（`ajax/profile/detail` 的 `data`）
	*/
	constructor(userInfo, userDetails) {
		this.id = String(userInfo.idstr || userInfo.id);
		this.name = userInfo.screen_name || "";
		this.avatar = userInfo.avatar_hd || userInfo.avatar_large || userInfo.profile_image_url || "";
		this.cover = userInfo.cover_image_phone ?? "";
		this.url = `https://weibo.com${userInfo.profile_url || ""}`;
		this.description = userInfo.description || userDetails.desc_text || "";
		this.location = userDetails.ip_location?.replace("IP属地：", "") || userInfo.location || "";
		this.gender = userInfo.gender || userDetails.gender || "n";
		this.createdAt = userDetails.created_at ?? "";
		this.birthday = userDetails.birthday || void 0;
		this.realName = userDetails.real_name?.name?.replace("姓名：", "");
		this.verification = {
			isVerified: userInfo.verified ?? false,
			type: userInfo.verified_type ?? -1,
			reason: userInfo.verified_reason
		};
		this.stats = {
			followers: Number(userInfo.followers_count ?? 0),
			friends: Number(userInfo.friends_count ?? 0),
			statuses: Number(userInfo.statuses_count ?? 0)
		};
		this.company = userDetails.company || userDetails.career?.company;
		this.creditLevel = userDetails.sunshine_credit?.level || "0";
		this.externalLinks = userDetails.links?.map((l) => ({
			title: l.title ?? "",
			url: l.url ?? ""
		}));
		this.school = userDetails.education?.school;
		if (typeof userInfo.svip === "number") this.svip = userInfo.svip;
		if (typeof userInfo.mbrank === "number") this.mbrank = userInfo.mbrank;
		if (typeof userDetails.hometown === "string" && userDetails.hometown.trim().length > 0) this.hometown = userDetails.hometown.trim().replace(/^家乡：/, "");
		this.labelDesc = normalizeLabelDesc(userDetails.label_desc);
	}
};
//#endregion
//#region src/utils/pagination.ts
/**
* 通用分页器（page / cursor / max_id / since_id 共用语义）。
*
* 各端点的游标形态不同，但停止条件一致：
* - 空页；
* - 整页重复（上游忽略游标）；
* - 游标缺失 / `undefined`（到底）或游标不前进；
* - 达到 `total`；
* - `maxPages`。
*
* 分页器只负责「翻页 + 去重 + 停止」，不关心条目类型；调用方通过 `getKey`
* 提供去重键（建议使用稳定 id），并用 `onProgress` 消费每页进度。
*/
/** 翻页上限归一化：缺省 / 非有限数 = 不限；其余取非负整数。 */
function normalizeMaxPages$4(maxPages) {
	if (maxPages === void 0 || !Number.isFinite(maxPages)) return Number.POSITIVE_INFINITY;
	return Math.max(0, Math.floor(maxPages));
}
/** 游标是否为空（`undefined` / `null` / 空串）。`0` 由调用方决定是否作为终止值。 */
function isEmptyCursor(cursor) {
	return cursor === void 0 || cursor === null || cursor === "";
}
/**
* 逐页产出条目。
*
* @param fetchPage 拉取一页；`cursor` 首屏为 `options.initialCursor`，之后为上一页的 `next`
* @param options 去重 / 进度 / 上限
*
* @example
* for await (const user of paginate(page => api.list(page), {
*   initialCursor: 1,
*   getKey: user => user.id,
*   maxPages: 3,
* })) {
*   console.log(user.id)
* }
*/
async function* paginate(fetchPage, options = {}) {
	const maxPages = normalizeMaxPages$4(options.maxPages);
	const range = createStreamRange(options, options.getTime);
	const seen = /* @__PURE__ */ new Set();
	let cursor = options.initialCursor;
	let page = 1;
	let pages = 0;
	let processed = 0;
	while (pages < maxPages) {
		const result = await fetchPage(cursor, page);
		pages += 1;
		const items = result.items;
		if (items.length === 0) break;
		const fresh = [];
		for (const item of items) {
			if (!options.getKey) {
				fresh.push(item);
				continue;
			}
			const key = options.getKey(item);
			if (key === void 0 || key === "") {
				fresh.push(item);
				continue;
			}
			if (seen.has(key)) continue;
			seen.add(key);
			fresh.push(item);
		}
		if (fresh.length === 0) break;
		for (const item of fresh) {
			const decision = range.decide(item);
			if (decision === "stop") break;
			if (decision === "skip") continue;
			processed += 1;
			yield item;
		}
		try {
			await options.onProgress?.({
				cursor,
				page: pages,
				processed,
				pageSize: items.length,
				total: result.total
			});
		} catch {}
		if (range.stopped) break;
		if (result.hasMore === false) break;
		if (result.total !== void 0 && result.total >= 0 && processed >= result.total) break;
		const next = result.next;
		if (isEmptyCursor(next)) break;
		if (next === cursor) break;
		cursor = next;
		page += 1;
	}
}
const FollowingUserSchema = object({
	id: union([string(), number()]).optional(),
	idstr: string().optional(),
	screen_name: string().optional(),
	name: string().optional(),
	location: string().optional(),
	description: string().optional(),
	profile_image_url: string().optional(),
	avatar_hd: string().optional(),
	avatar_large: string().optional(),
	follow_me: boolean().optional(),
	following: boolean().optional(),
	followers_count: number().optional(),
	friends_count: number().optional(),
	statuses_count: number().optional(),
	verified: boolean().optional(),
	verified_type: number().optional(),
	verified_reason: string().optional(),
	gender: string().optional()
}).loose();
const friendshipsSpec = defineEndpoint({
	resourceType: "FRIENDSHIPS_FRIENDS",
	endpoint: "ajax/friendships/friends",
	argsSchema: object({
		uid: string(),
		page: number().optional(),
		relate: _enum(["fans", "following"]).optional()
	}).strict(),
	buildResource: ({ uid }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/friendships/friends",
		headers: { referer: `https://weibo.com/u/${uid}` }
	}),
	auth: "cookie",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		users: array(FollowingUserSchema),
		next_cursor: number().optional(),
		previous_cursor: number().optional(),
		total_number: number().optional(),
		ok: number()
	}).loose()
});
const FollowContentArgsSchema = object({ page: number().optional() }).strict();
const FollowContentDataSchema = object({
	follows: object({
		users: array(FollowingUserSchema),
		next_cursor: number().optional(),
		previous_cursor: number().optional(),
		total_number: number().optional()
	}).loose(),
	specialAttention: object({
		name: string().optional(),
		users: array(FollowingUserSchema).optional(),
		list_id: union([string(), number()]).optional()
	}).loose().nullable().optional(),
	total_number: number().optional()
}).loose();
const followContentSpec = defineEndpoint({
	resourceType: "PROFILE_FOLLOWCONTENT",
	endpoint: "ajax/profile/followContent",
	argsSchema: FollowContentArgsSchema,
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/profile/followContent",
		headers: { referer: "https://weibo.com/" }
	}),
	auth: "cookie",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		data: FollowContentDataSchema
	}).loose()
});
//#endregion
//#region src/utils/tweetId.ts
const TOKEN_PATTERN = /^[0-9a-z]+$/i;
const NUMERIC_PATTERN = /^\d+$/;
const WEIBO_HOSTS = /* @__PURE__ */ new Set([
	"weibo.com",
	"www.weibo.com",
	"s.weibo.com",
	"weibo.cn",
	"www.weibo.cn",
	"m.weibo.cn"
]);
/** 匹配完整 URL（含协议），或分享文案里不带协议的 `weibo.com/...`。 */
const URL_PATTERN = /https?:\/\/[^\s"'<>]+|(?:[a-z0-9-]+\.)*weibo\.(?:com|cn)\/[^\s"'<>]+/i;
function invalid(input, reason) {
	throw new InvalidConfigError(`无法识别微博 id：${reason}。支持 mblogId（如 QqsYymYOS）、数字 mid（如 5356120103455672）或微博状态 URL（如 https://m.weibo.cn/status/5356120103455672）。`, {
		field: "tweetId",
		input: input.length > 200 ? `${input.slice(0, 200)}…` : input
	});
}
function token(value, input) {
	if (!TOKEN_PATTERN.test(value)) invalid(input, "URL 中的 id 只能包含字母和数字");
	return value;
}
function fromUrl(candidate, input) {
	let text = candidate.trim();
	if (text.startsWith("//")) text = `https:${text}`;
	else if (!/^[a-z][a-z\d+.-]*:\/\//i.test(text)) text = `https://${text}`;
	let url;
	try {
		url = new URL(text);
	} catch {
		return;
	}
	if (!WEIBO_HOSTS.has(url.hostname.toLowerCase())) return void 0;
	const segments = url.pathname.split("/").filter(Boolean);
	const [first, second] = segments;
	if ((first === "status" || first === "detail") && second) return token(second, input);
	if (first && NUMERIC_PATTERN.test(first) && second) return token(second, input);
	const last = segments[segments.length - 1];
	const queryId = url.searchParams.get("id");
	if (queryId && last && segments.includes("statuses") && (last === "show" || last === "extend" || last === "longtext")) return token(queryId, input);
}
function classify(id) {
	return NUMERIC_PATTERN.test(id) ? "mid" : "mblogid";
}
/**
* 解析用户可能传入的微博 id。
*
* 支持：
* - 裸 mblogId：`QqsYymYOS`
* - 裸数字 mid：`5356120103455672`
* - 状态 URL：`https://m.weibo.cn/status/<mid>`、`https://m.weibo.cn/detail/<mid>`、
*   `https://weibo.com/<uid>/<mblogid>`、`https://weibo.com/detail/<mblogid>`、
*   `https://weibo.com/status/<mblogid>`（可带 query / fragment / 尾斜杠）
* - 分享文案中夹带的上述 URL（取第一个）
*
* @param input 用户输入
* @returns `{ id, kind, source }`
* @throws `InvalidConfigError`（`CONFIG_INVALID`）输入为空、URL 无法提取 id、或不是微博域名
*/
function parseTweetIdInput(input) {
	const raw = typeof input === "string" ? input.trim() : "";
	if (raw === "") invalid(typeof input === "string" ? input : String(input), "输入为空");
	const matched = raw.match(URL_PATTERN);
	if (matched) {
		const id = fromUrl(matched[0], raw);
		if (!id) invalid(raw, "无法从微博状态 URL 中提取 id（不支持用户主页、文章页或 t.cn 短链接）");
		return {
			id,
			kind: classify(id),
			source: "url"
		};
	}
	if (!TOKEN_PATTERN.test(raw)) invalid(raw, "既不是微博状态 URL，也不是只含字母/数字的 id");
	return {
		id: raw,
		kind: classify(raw),
		source: "bare"
	};
}
/**
* `parseTweetIdInput` 的便捷版本：只返回提取出的 id。
*
* @throws `InvalidConfigError`（`CONFIG_INVALID`）输入无法识别时
*/
function normalizeTweetIdInput(input) {
	return parseTweetIdInput(input).id;
}
/** 微博 mblogid 使用的 base62 字母表（数字 → 小写 → 大写，与网页端一致）。 */
const MBLOGID_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ";
/** mid 每段 7 位十进制（末段在右）。 */
const MID_CHUNK_LENGTH = 7;
/** 每段 7 位十进制对应 4 位 base62（62^4 = 14776336 > 9999999）。 */
const MBLOGID_CHUNK_LENGTH = 4;
/** 纯正整数（不接受前导 0 / 正负号 / 小数 / 空白）。 */
const POSITIVE_DIGITS_PATTERN = /^[1-9]\d*$/;
function toBase62(value) {
	if (value <= 0) return "0";
	let rest = value;
	let encoded = "";
	while (rest > 0) {
		encoded = MBLOGID_ALPHABET[rest % 62] + encoded;
		rest = Math.floor(rest / 62);
	}
	return encoded;
}
function digitsToMblogId(digits) {
	if (!POSITIVE_DIGITS_PATTERN.test(digits)) return "";
	const chunks = [];
	for (let end = digits.length; end > 0; end -= MID_CHUNK_LENGTH) chunks.unshift(digits.slice(Math.max(0, end - MID_CHUNK_LENGTH), end));
	return chunks.map((chunk, index) => {
		const encoded = toBase62(Number(chunk));
		return index === 0 ? encoded : encoded.padStart(MBLOGID_CHUNK_LENGTH, "0");
	}).join("");
}
/**
* 数字 mid → 字母 mblogid（网页端 9 位形式）。
*
* 算法：把十进制 mid 自右向左按 7 位切段，每段转成 base62
* （字母表 `0-9a-zA-Z`），除最高段外每段补齐 4 位后拼接。
*
* 用途：`m.weibo.cn` 容器（`api/container/getIndex`）返回的微博对象只有数字 `mid` / `id`，
* 没有 `mblogid`，需要本地换算后交给网页端模型 / 归一化层。
*
* 已验证：`5039815108333719 → OgHLUyXYP`。
*
* @param mid 数字 mid（字符串或安全整数）；带前导 0、负数、小数、非数字都视为无效
* @returns mblogid；输入无效时返回 `''`
*/
function midToMblogId(mid) {
	if (typeof mid === "number") return Number.isSafeInteger(mid) ? digitsToMblogId(String(mid)) : "";
	if (typeof mid !== "string") return "";
	return digitsToMblogId(mid.trim());
}
//#endregion
//#region src/services/endpoints/mobile.ts
const MobileCardPicSchema = object({
	pic_small: string().optional(),
	pic_middle: string().optional(),
	pic_big: string().optional(),
	pic_mw2000: string().optional(),
	mblog: record(string(), unknown()).optional()
}).loose();
const MobileCardSchema = lazy(() => object({
	card_type: number().optional(),
	itemid: union([string(), number()]).optional(),
	title: string().optional(),
	desc: string().optional(),
	mblog: record(string(), unknown()).optional(),
	user: record(string(), unknown()).optional(),
	card_group: array(MobileCardSchema).optional(),
	pics: array(MobileCardPicSchema).optional()
}).loose());
const MobileCardListInfoSchema = object({
	total: number().optional(),
	page: union([
		number(),
		string(),
		_null()
	]).optional(),
	since_id: union([string(), number()]).optional(),
	containerid: string().optional(),
	v_p: union([string(), number()]).optional()
}).loose();
const MobileContainerResponseSchema = object({
	ok: number(),
	msg: string().optional(),
	data: object({
		cardlistInfo: MobileCardListInfoSchema.optional(),
		cards: array(MobileCardSchema)
	}).loose()
}).loose();
/**
* m 站容器的「真实空结果」文案（2026-10-20 访客实测）。
*
* 内容为空时上游返回 `{ ok: 0, msg: '这里还没有内容', data: { cards: [] } }`，
* 这不是鉴权失败，应按空页处理。只认已知文案，避免把登录门控误判成空结果。
*/
const MOBILE_EMPTY_MESSAGES = /* @__PURE__ */ new Set([
	"暂无数据",
	"这里还没有内容",
	"还没有人赞过"
]);
/** 判断 `ok !== 1` 的 m 站容器响应是否为真实空结果（空 `cards` + 已知空文案）。 */
function isEmptyMobileContainer(raw) {
	if (raw === null || typeof raw !== "object" || Array.isArray(raw)) return false;
	const record = raw;
	if (record.ok !== 0 || typeof record.msg !== "string" || !MOBILE_EMPTY_MESSAGES.has(record.msg)) return false;
	const data = record.data;
	if (data === null || typeof data !== "object" || Array.isArray(data)) return false;
	const cards = data.cards;
	return Array.isArray(cards) && cards.length === 0;
}
const mobileContainerSpec = defineEndpoint({
	resourceType: "MOBILE_CONTAINER",
	endpoint: "api/container/getIndex",
	argsSchema: object({
		/** 容器 id，如 `1076032365795232`、`231051_-_followers_-_2365795232` */
		containerid: string(),
		/** 页码（1 基）；匿名只有第一页可用，缺省即第一页 */
		page: number().optional()
	}).strict(),
	buildResource: ({ containerid, page }) => ({
		method: "GET",
		url: `https://m.weibo.cn/api/container/getIndex?containerid=${encodeURIComponent(containerid)}${page === void 0 ? "" : `&page=${page}`}`,
		headers: {
			"referer": "https://m.weibo.cn/",
			"user-agent": MOBILE_USER_AGENT
		}
	}),
	auth: "guest",
	okPolicy: {
		mode: "require_ok_1",
		isEmptyResult: ({ raw }) => isEmptyMobileContainer(raw)
	},
	schema: MobileContainerResponseSchema
});
/** 深度优先展开 `cards`，把 `card_group` 里的子卡片一起摊平。 */
function flattenCards(cards) {
	const flattened = [];
	const visit = (list) => {
		for (const card of list) {
			flattened.push(card);
			if (Array.isArray(card.card_group)) visit(card.card_group);
		}
	};
	visit(cards);
	return flattened;
}
/** 读取字符串 / 数字形态的 id；空白串与非法数字视为缺失。 */
function readId(value) {
	if (typeof value === "string") {
		const trimmed = value.trim();
		return trimmed === "" ? void 0 : trimmed;
	}
	if (typeof value === "number" && Number.isFinite(value)) return String(value);
}
/**
* 提取容器里的微博对象。
*
* m 站微博没有 `mblogid`，这里按 `mblog.mblogid ?? midToMblogId(mblog.mid ?? mblog.id)`
* 补齐；补齐不出合法 id 的条目（广告位 / 占位卡片 / id 漂移）直接跳过。
*/
function extractMobileMblogs(raw) {
	const mblogs = [];
	for (const card of flattenCards(raw.data.cards)) {
		const mblog = card.mblog;
		if (!mblog) continue;
		const existing = readId(mblog.mblogid);
		const id = existing ?? readId(mblog.mid) ?? readId(mblog.id);
		if (id === void 0) continue;
		const mblogid = existing ?? midToMblogId(id);
		if (mblogid === "") continue;
		mblogs.push(existing === void 0 ? {
			...mblog,
			mblogid
		} : mblog);
	}
	return mblogs;
}
/**
* 提取容器里的用户对象（关注 / 粉丝列表的 `card_group[].user`）。
*
* 按 `idstr` / `id` 去重；缺 id 的条目无法判重，原样保留。
*/
function extractMobileUsers(raw) {
	const users = [];
	const seen = /* @__PURE__ */ new Set();
	for (const card of flattenCards(raw.data.cards)) {
		const user = card.user;
		if (!user) continue;
		const key = readId(user.idstr) ?? readId(user.id);
		if (key !== void 0) {
			if (seen.has(key)) continue;
			seen.add(key);
		}
		users.push(user);
	}
	return users;
}
//#endregion
//#region src/services/public/FollowingsService.ts
function normalizeUsers(raw) {
	const users = [];
	for (const item of raw) {
		const user = normalizeUserBrief(item);
		if (user.id !== "") users.push(user);
	}
	return users;
}
function assertFirstPage(page, source) {
	if (page !== void 0 && page > 1) throw new InvalidConfigError(`Guest mode can only read the first page of ${source}; anonymous page 2 is login-gated.`, {
		field: "page",
		page,
		source,
		guestPagination: "first_page"
	});
}
/** 解析 m 站的数字 / 缩写计数（`27089`、`"2.7万"`、`"1.2亿"`）；无法解析时返回 undefined。 */
function parseMobileCount(value) {
	if (typeof value === "number") return Number.isFinite(value) ? value : void 0;
	if (typeof value !== "string") return void 0;
	const match = /^(\d+(?:\.\d+)?)\s*(万|亿)?$/.exec(value.trim());
	if (!match) return void 0;
	const base = Number(match[1]);
	if (!Number.isFinite(base)) return void 0;
	if (match[2] === "万") return Math.round(base * 1e4);
	if (match[2] === "亿") return Math.round(base * 1e8);
	return base;
}
/** 补齐 `id` / `idstr`：m 站通常只有数字 `id`，Cookie 路径两者都有。 */
function normalizeMobileId(user) {
	const rawIdstr = typeof user.idstr === "string" && user.idstr.trim() !== "" ? user.idstr.trim() : void 0;
	if (typeof user.id === "number" && Number.isFinite(user.id)) return {
		id: user.id,
		idstr: rawIdstr ?? String(user.id)
	};
	if (rawIdstr !== void 0) return {
		id: /^\d+$/.test(rawIdstr) ? Number(rawIdstr) : rawIdstr,
		idstr: rawIdstr
	};
	return {};
}
/** 把 m 站用户对象归一化成 Cookie 路径 `friendships.users[]` 的字段形状。 */
function normalizeMobileUser(user) {
	const ids = normalizeMobileId(user);
	const name = typeof user.name === "string" && user.name !== "" ? user.name : user.screen_name;
	const followers = parseMobileCount(user.followers_count);
	const friends = parseMobileCount(user.friends_count ?? user.follow_count);
	const statuses = parseMobileCount(user.statuses_count);
	const { user_token: _userToken, ...rest } = user;
	const parsed = FollowingUserSchema.safeParse({
		...rest,
		...ids,
		...typeof name === "string" ? { name } : {},
		...followers === void 0 ? {} : { followers_count: followers },
		...friends === void 0 ? {} : { friends_count: friends },
		...statuses === void 0 ? {} : { statuses_count: statuses }
	});
	if (!parsed.success) throw new UnexpectedAPIResponseError("m.weibo.cn user card failed schema validation.", {
		endpoint: "m.weibo.cn/container",
		userId: ids.idstr ?? ids.id,
		zodIssues: parsed.error.issues
	});
	return parsed.data;
}
/** 把 m 站 container 第一页的 `card.user` 适配成 `friendships` 响应形状。 */
function mobileUsersToFriendships(raw) {
	const users = extractMobileUsers(raw).map(normalizeMobileUser);
	const total = raw.data.cardlistInfo?.total;
	return {
		ok: 1,
		users,
		...total === void 0 ? {} : { total_number: total },
		next_cursor: 0
	};
}
function pageFromFriendships(raw) {
	const users = normalizeUsers(raw.users ?? []);
	const cursor = raw.next_cursor;
	return {
		users,
		...cursor === void 0 ? {} : { cursor },
		hasMore: users.length > 0 && cursor !== 0,
		...raw.total_number === void 0 ? {} : { total: raw.total_number }
	};
}
function pageFromFollowContent(raw) {
	const follows = raw.data.follows;
	const users = normalizeUsers(follows.users ?? []);
	const specialAttention = normalizeUsers(raw.data.specialAttention?.users ?? []);
	const cursor = follows.next_cursor;
	const total = raw.data.total_number ?? follows.total_number;
	const page = {
		users,
		...specialAttention.length > 0 ? { specialAttention } : {},
		...cursor === void 0 ? {} : { cursor },
		hasMore: users.length > 0 && cursor !== 0
	};
	if (total !== void 0) page.total = total;
	return page;
}
/**
* 关注关系领域服务。
*
* 覆盖三条路径：指定用户的关注列表、指定用户的粉丝列表、当前登录用户自己的关注列表
* （后者走上游 `followContent`，分页语义与 friendships 略有差异）。
*
* 公开方法返回 `UserBrief`；`fetchRaw*` 保留上游响应。
*/
var FollowingsService = class extends FetcherService {
	/**
	* @param config SDK 配置（Cookie / 限流 / hooks / telemetry）
	* @param deps 可选依赖覆盖（axios 实例、Auth/RateLimit 服务、hooks），主要用于测试注入
	*/
	constructor(config, deps) {
		super(config, deps);
	}
	/**
	* 拉取用户关注列表原始响应（低层数据源，公开使用请走 `getFollowings`）
	*
	* @param uid 目标用户 UID
	* @param page 页码（从 1 开始；缺省 = 第一页）
	*/
	async fetchRawFollowings(uid, page) {
		if (this.authMode === "guest") {
			assertFirstPage(page, "followings");
			return mobileUsersToFriendships(await this.request(mobileContainerSpec, { containerid: `231051_-_followers_-_${uid}` }));
		}
		const args = { uid };
		if (page !== void 0) args.page = page;
		return await this.request(friendshipsSpec, args);
	}
	/**
	* 拉取用户粉丝列表原始响应（低层数据源，公开使用请走 `getFans`）
	*
	* @param uid 目标用户 UID
	* @param page 页码（从 1 开始；缺省 = 第一页）
	*/
	async fetchRawFans(uid, page) {
		if (this.authMode === "guest") {
			assertFirstPage(page, "fans");
			return mobileUsersToFriendships(await this.request(mobileContainerSpec, { containerid: `231051_-_follows_-_${uid}` }));
		}
		const args = {
			uid,
			relate: "fans"
		};
		if (page !== void 0) args.page = page;
		return await this.request(friendshipsSpec, args);
	}
	/**
	* 拉取自己关注列表原始响应（低层数据源，公开使用请走 `getMyFollowings`）
	*
	* @param page 页码（从 1 开始；缺省 = 第一页）
	*/
	async fetchRawMyFollowings(page) {
		const args = {};
		if (page !== void 0) args.page = page;
		return await this.request(followContentSpec, args);
	}
	/**
	* 获取用户关注列表（cursor 分页）
	*
	* @param uid 目标用户 UID
	* @param page 页码（从 1 开始；缺省 = 第一页）
	* @returns 归一化用户 + 下一页游标
	*/
	async getFollowings(uid, page) {
		return this.markGuestPartial(pageFromFriendships(await this.fetchRawFollowings(uid, page)));
	}
	/**
	* 获取用户粉丝列表（relate=fans，cursor 分页）
	*
	* @param uid 目标用户 UID
	* @param page 页码（从 1 开始；缺省 = 第一页）
	* @returns 归一化用户 + 下一页游标
	*/
	async getFans(uid, page) {
		return this.markGuestPartial(pageFromFriendships(await this.fetchRawFans(uid, page)));
	}
	/** 访客身份只读 m 站第一页：结果打上 `partial`，避免 `hasMore: false` 被误读成「拉完了」。 */
	markGuestPartial(page) {
		return this.authMode === "guest" ? {
			...page,
			partial: true
		} : page;
	}
	/**
	* 获取自己关注列表（cursor 分页）
	*
	* 说明：不需要 uid，使用当前 Cookie 的登录用户；上游单独下发「特别关注」分组。
	*
	* @param page 页码（从 1 开始；缺省 = 第一页）
	* @returns 归一化用户 + 特别关注 + 下一页游标
	*/
	async getMyFollowings(page) {
		return pageFromFollowContent(await this.fetchRawMyFollowings(page));
	}
	/**
	* 流式遍历用户关注列表（page 游标 + 跨页按用户 id 去重）。
	*
	* 停止条件（任一命中）：空页、整页重复、达到 `total`、`maxPages`。
	*
	* @example
	* for await (const user of sdk.followings.streamFollowings('1111681197', { maxPages: 2 })) {
	*   console.log(user.id, user.name)
	* }
	*/
	async *streamFollowings(uid, options = {}) {
		if (this.authMode === "guest") {
			const page = await this.getFollowings(uid, options.page);
			yield* this.streamPageUsers("following", uid, page, options);
			return;
		}
		yield* this.streamUsers("following", uid, (cursor) => this.getFollowings(uid, cursor), options);
	}
	/**
	* 流式遍历用户粉丝列表（page 游标 + 跨页按用户 id 去重）。
	*
	* @example
	* for await (const fan of sdk.followings.streamFans('1111681197', { maxPages: 2 })) {
	*   console.log(fan.id, fan.name)
	* }
	*/
	async *streamFans(uid, options = {}) {
		if (this.authMode === "guest") {
			const page = await this.getFans(uid, options.page);
			yield* this.streamPageUsers("fans", uid, page, options);
			return;
		}
		yield* this.streamUsers("fans", uid, (cursor) => this.getFans(uid, cursor), options);
	}
	/**
	* 流式遍历当前登录用户的关注列表（`followContent`，page 游标）。
	*
	* @example
	* for await (const user of sdk.followings.streamMyFollowings({ maxPages: 2 })) {
	*   console.log(user.id, user.name)
	* }
	*/
	async *streamMyFollowings(options = {}) {
		yield* this.streamUsers("my", void 0, (cursor) => this.getMyFollowings(cursor), options);
	}
	/** guest 模式：只产出一页用户（上游匿名只有第一页）。 */
	async *streamPageUsers(source, uid, page, options) {
		const limit = options.maxItems;
		let processed = 0;
		for (const user of page.users) {
			if (limit !== void 0 && processed >= limit) break;
			processed += 1;
			yield user;
		}
		try {
			await options.onProgress?.({
				uid,
				source,
				page: 1,
				processed,
				pageSize: page.users.length,
				total: page.total
			});
		} catch {}
	}
	async *streamUsers(source, uid, fetch, options) {
		const initialCursor = options.page !== void 0 ? Math.max(1, Math.floor(options.page)) : 1;
		const maxPages = normalizeMaxPages$4(options.maxPages);
		for await (const user of paginate(async (cursor) => {
			const page = cursor ?? 1;
			const result = await fetch(page);
			return {
				items: result.users,
				next: page + 1,
				hasMore: result.hasMore,
				total: result.total
			};
		}, {
			initialCursor,
			maxPages,
			maxItems: options.maxItems,
			getKey: (user) => user.id === "" ? void 0 : user.id,
			onProgress: (progress) => options.onProgress?.({
				uid,
				source,
				page: progress.page,
				processed: progress.processed,
				pageSize: progress.pageSize,
				total: progress.total
			})
		})) yield user;
	}
};
//#endregion
//#region src/services/endpoints/like.ts
const IdSchema$3 = union([string(), number()]);
const LikeUserSchema = object({
	id: IdSchema$3.optional(),
	idstr: string().optional(),
	screen_name: string().optional(),
	avatar_hd: string().optional(),
	avatar_large: string().optional(),
	profile_image_url: string().optional(),
	verified: boolean().optional(),
	verified_type: number().optional()
}).loose().nullable().optional();
const LikeItemSchema = object({
	id: IdSchema$3.optional(),
	idstr: string().optional(),
	mid: string().optional(),
	mblogid: string(),
	created_at: string().optional(),
	text: string().optional(),
	text_raw: string().optional(),
	source: string().optional(),
	region_name: string().optional(),
	visible: object({
		type: number(),
		list_id: number().optional()
	}).loose().optional(),
	user: LikeUserSchema,
	attitudes_count: number().optional(),
	comments_count: number().optional(),
	reposts_count: number().optional(),
	pic_ids: array(string()).optional(),
	pic_infos: record(string(), PicInfoSchema).optional(),
	annotations: array(unknown()).optional(),
	page_info: record(string(), unknown()).optional()
}).loose().extend({ retweeted_status: lazy(() => LikeItemSchema).nullable().optional() });
const likeListSpec = defineEndpoint({
	resourceType: "LIKES_LIST",
	endpoint: "ajax/statuses/likelist",
	argsSchema: object({
		uid: string(),
		page: number().optional(),
		with_total: boolean().optional()
	}).strict(),
	buildResource: ({ uid }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/statuses/likelist",
		headers: { referer: `https://weibo.com/u/${uid}` }
	}),
	auth: "cookie",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		data: object({ list: array(LikeItemSchema) }).loose()
	}).loose()
});
//#endregion
//#region src/services/public/LikeService.ts
/**
* 页码归一化：只接受 `>= 1` 的有限数；其余（`0` / 负数 / `NaN` / `Infinity`）按第一页处理。
*
* 上游 `page=0` 与 `page=1` 等价，但为避免把非法值透传给上游（也避免 `page=0` 的歧义），
* 统一归一到 1，保证请求参数恒为合法正整数。
*/
function normalizePage$3(page) {
	if (page === void 0 || !Number.isFinite(page)) return 1;
	const normalized = Math.floor(page);
	return normalized >= 1 ? normalized : 1;
}
/** 翻页上限归一化：缺省 / 非有限数 = 不限；其余取非负整数。 */
function normalizeMaxPages$3(maxPages) {
	if (maxPages === void 0 || !Number.isFinite(maxPages)) return Number.POSITIVE_INFINITY;
	return Math.max(0, Math.floor(maxPages));
}
/**
* 单页内按 `mblogid` 去重（保持上游顺序），同时用 `isRawTweet` 做类型诚实收窄。
*
* `likeListSpec.schema` 已保证 `mblogid` 为 string，这里的 guard 只用于把 `unknown`
* 收窄成 `RawTweet`（避免 `as any`），并作为纵深防御跳过异常条目。
*/
function uniqueRawTweets(items) {
	const seen = /* @__PURE__ */ new Set();
	const out = [];
	for (const item of items) {
		if (!isRawTweet(item) || seen.has(item.mblogid)) continue;
		seen.add(item.mblogid);
		out.push(item);
	}
	return out;
}
/**
* 「我赞过的微博」领域服务。
*
* 端点 `GET https://weibo.com/ajax/statuses/likelist?uid=<uid>&page=<n>`（page 型分页）：
* 真实响应只有 `{ ok: 1, data: { list: 微博[] } }`，**无 total / hasMore / cursor**，
* 每页约 18 条；`page=0` 与 `page=1` 等价，越界页返回 200 + `list: []`。
*
* 因此 `listByUserId` / `streamByUserId` 的分页完全依赖「本页是否为空」，
* 并用跨页 `mblogid` 去重兜底上游忽略 `page` 的场景（会返回整页重复）。
*/
var LikeService = class extends FetcherService {
	/**
	* @param config SDK 配置（Cookie / 限流 / hooks / telemetry）
	* @param deps 可选依赖覆盖（axios 实例、Auth/RateLimit 服务、hooks），主要用于测试注入
	*/
	constructor(config, deps) {
		super(config, deps);
	}
	/**
	* 获取并归一化一页「我赞过的微博」（page 游标）。
	*
	* 上游没有 total / hasMore：`hasMore` 只能按「本页去重后是否有条目」判断，
	* 跨页去重与停止判定由 `streamByUserId` 负责。
	*
	* @param uid 点赞所属用户 UID（通常是登录用户）
	* @param options 分页选项
	* @param options.page 页码（从 1 开始，缺省 1；`< 1` / 非有限数按第一页处理，不会发 `page=0`）
	* @returns 归一化后的本页微博 + **下一页**页码；本页无条目时 `hasMore` 为 `false`
	* @throws `WeiboAPINotOkError`（`ok !== 1`）/ `UnexpectedAPIResponseError`（schema 校验失败）/ 传输层错误
	*/
	async listByUserId(uid, options = {}) {
		const page = normalizePage$3(options.page);
		if (this.authMode === "guest") {
			if (page > 1) throw new InvalidConfigError("Guest mode can only read the first page of likes; anonymous page 2 is login-gated.", {
				field: "page",
				page,
				uid,
				guestPagination: "first_page"
			});
			const startedAt = Date.now();
			const tweets = extractMobileMblogs(await this.request(mobileContainerSpec, { containerid: `230869${uid}` })).filter(isRawTweet).map((item) => new Tweet(item));
			await this.emitTelemetry({
				event_name: "normalize_done",
				timestamp: Date.now(),
				trace_id: this.newTraceId(),
				model: "Tweet",
				count: tweets.length,
				duration_ms: Date.now() - startedAt
			});
			return {
				page: 1,
				hasMore: false,
				partial: true,
				tweets
			};
		}
		const items = uniqueRawTweets((await this.request(likeListSpec, {
			uid,
			page
		})).data.list ?? []);
		const startAt = Date.now();
		const tweets = items.map((item) => new Tweet(item));
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: this.newTraceId(),
			model: "Tweet",
			count: tweets.length,
			duration_ms: Date.now() - startAt
		});
		return {
			page: page + 1,
			hasMore: items.length > 0,
			tweets
		};
	}
	/**
	* 流式获取「我赞过的微博」（自动翻页 + 跨页去重）。
	*
	* 停止条件（任一命中即停）：
	* 1. 空页（`data.list` 为空——越界页也是这种形态）；
	* 2. 整页重复（上游忽略 `page`，返回的 `mblogid` 全部已见过）；
	* 3. 达到 `maxPages`。
	*
	* `onProgress` 每页触发一次（`processed` 为跨页去重后的累计产出数），回调抛错会被吞掉，
	* 不影响流；单页请求失败（`WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误）
	* 会直接抛出，已产出的条目由调用方自行保存。
	*
	* @param uid 点赞所属用户 UID
	* @param options 翻页选项
	* @param options.page 起始页码（从 1 开始，缺省 1；`< 1` / 非有限数按第一页处理）
	* @param options.maxPages 最多翻页数（**默认不限**；非有限数按不限处理，`<= 0` 视为不翻页）
	* @param options.onProgress 每页进度回调；异常不会中断流
	*
	* @example
	* for await (const tweet of sdk.likes.streamByUserId('7679065628', { maxPages: 3 })) {
	*   console.log(tweet.mblogId, tweet.text)
	* }
	*/
	async *streamByUserId(uid, options = {}) {
		const maxPages = normalizeMaxPages$3(options.maxPages);
		const range = createStreamRange(options);
		let page = normalizePage$3(options.page);
		let pages = 0;
		let processed = 0;
		const seen = /* @__PURE__ */ new Set();
		if (this.authMode === "guest") {
			const first = await this.listByUserId(uid, { page });
			for (const tweet of first.tweets) {
				const decision = range.decide(tweet);
				if (decision === "stop") break;
				if (decision === "skip") continue;
				processed += 1;
				yield tweet;
			}
			try {
				await options.onProgress?.({
					uid,
					page: 1,
					processed,
					pageSize: first.tweets.length
				});
			} catch {}
			return;
		}
		while (pages < maxPages) {
			const items = await this.fetchLikePage(uid, page);
			if (items.length === 0) break;
			const fresh = items.filter((item) => !seen.has(item.mblogid));
			if (fresh.length === 0) break;
			for (const item of fresh) seen.add(item.mblogid);
			const startAt = Date.now();
			for (const item of fresh) {
				const tweet = new Tweet(item);
				const decision = range.decide(tweet);
				if (decision === "stop") break;
				if (decision === "skip") continue;
				processed += 1;
				yield tweet;
			}
			await this.emitTelemetry({
				event_name: "normalize_done",
				timestamp: Date.now(),
				trace_id: this.newTraceId(),
				model: "Tweet",
				count: fresh.length,
				duration_ms: Date.now() - startAt
			});
			try {
				await options.onProgress?.({
					uid,
					page,
					processed,
					pageSize: items.length
				});
			} catch {}
			if (range.stopped) break;
			page += 1;
			pages += 1;
		}
	}
	/**
	* 拉取一页原始响应（schema 已校验），供归档编排生成 `schemaDigest` 使用。
	*
	* @internal
	*/
	async fetchRawPage(uid, page = 1) {
		return this.request(likeListSpec, {
			uid,
			page: normalizePage$3(page)
		});
	}
	/**
	* 拉取一页并做单页去重（`mblogid`）。
	*
	* 注意：`yield` 不能出现在 `try/catch`（含 try/finally）里做 `await` 之后，
	* 因此去重与请求抽到这里，`streamByUserId` 只负责产出与停止判定。
	*/
	async fetchLikePage(uid, page) {
		return uniqueRawTweets((await this.fetchRawPage(uid, page)).data.list ?? []);
	}
};
//#endregion
//#region src/services/endpoints/media.ts
/**
* 用户图片墙（D4）：`GET /ajax/profile/getImageWall?uid=<uid>&sinceid=<cursor>`
*
* 真实响应（`tests/fixtures/raw/image_wall_p1.json`）：
* - `data.list` 是**媒体资产**，不是微博：`{ pid, mid, is_paid, timeline_year, timeline_month, object_id, type, video? }`
* - `type` 实测为 `pic` / `livephoto`（视频、GIF 需后续样本确认）
* - `data.since_id` 是复合游标字符串（如 `"505..._474...|1034:..._20240716_-1"`）；
*   首屏传 `sinceid=0`，下一页传上一页的 `since_id`。`sinceid=-1` 等同第一页。
* - 越界/到底的形态尚未抓到空页样本，服务端按「空列表 / 游标不前进」停止。
*/
const ImageWallArgsSchema = object({
	uid: string(),
	sinceid: union([string(), number()]).optional(),
	has_album: boolean().optional()
}).strict();
const ImageWallItemSchema = object({
	pid: string().optional(),
	mid: union([string(), number()]).optional(),
	is_paid: boolean().optional(),
	timeline_month: union([string(), number()]).optional(),
	timeline_year: union([string(), number()]).optional(),
	object_id: union([string(), _null()]).optional(),
	type: string().optional(),
	video: string().optional()
}).loose();
const AlbumListItemSchema = object({
	containerid: string(),
	pic: string().optional(),
	pic_title: string().optional()
}).loose();
const imageWallSpec = defineEndpoint({
	resourceType: "PROFILE_IMAGE_WALL",
	endpoint: "ajax/profile/getImageWall",
	argsSchema: ImageWallArgsSchema,
	buildResource: ({ uid }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/profile/getImageWall",
		headers: { referer: `https://weibo.com/u/${uid}` }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		data: object({
			since_id: union([string(), number()]).optional(),
			list: array(ImageWallItemSchema),
			album_list: array(AlbumListItemSchema).optional(),
			album_since_id: union([string(), number()]).optional()
		}).loose(),
		bottom_tips_visible: boolean().optional(),
		bottom_tips_text: string().optional()
	}).loose()
});
const waterfallSpec = defineEndpoint({
	resourceType: "PROFILE_WATERFALL",
	endpoint: "ajax/profile/getWaterFallContent",
	argsSchema: object({
		uid: string(),
		cursor: union([string(), number()]).optional()
	}).strict(),
	buildResource: ({ uid }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/profile/getWaterFallContent",
		headers: { referer: `https://weibo.com/u/${uid}` }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		data: object({
			list: array(MyMBlogItemSchema),
			next_cursor: union([string(), number()]).optional()
		}).loose()
	}).loose()
});
const albumDetailSpec = defineEndpoint({
	resourceType: "PROFILE_ALBUM_DETAIL",
	endpoint: "ajax/profile/getAlbumDetail",
	argsSchema: object({
		containerid: string(),
		since_id: union([string(), number()]).optional()
	}).strict(),
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/profile/getAlbumDetail",
		headers: { referer: "https://weibo.com/" }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		data: object({
			list: array(ImageWallItemSchema),
			since_id: union([string(), number()]).optional(),
			type: string().optional()
		}).loose()
	}).loose()
});
//#endregion
//#region src/services/internal/media/MediaNaming.ts
/** `Content-Type` → 扩展名（仅覆盖微博媒体实际会出现的类型）。 */
const MEDIA_CONTENT_TYPE_EXT = {
	"image/jpeg": "jpg",
	"image/jpg": "jpg",
	"image/png": "png",
	"image/webp": "webp",
	"image/gif": "gif",
	"image/heic": "heic",
	"image/heif": "heif",
	"image/avif": "avif",
	"video/mp4": "mp4",
	"video/quicktime": "mov",
	"video/webm": "webm",
	"video/x-m4v": "m4v"
};
/** URL 兜底扩展名白名单；不在白名单内的扩展名不会被采用。 */
const MEDIA_EXT_WHITELIST = /* @__PURE__ */ new Set([
	"jpg",
	"jpeg",
	"png",
	"webp",
	"gif",
	"heic",
	"heif",
	"avif",
	"mp4",
	"mov",
	"webm",
	"m4v"
]);
/** 已知的非媒体响应类型；出现即视为错误页。 */
const REJECTED_CONTENT_TYPES = /* @__PURE__ */ new Set([
	"text/html",
	"text/plain",
	"application/json",
	"application/xml",
	"text/xml"
]);
const DEFAULT_EXT_BY_MEDIA_TYPE = {
	["pic"]: "jpg",
	["gif"]: "gif",
	["video"]: "mp4",
	["livephoto"]: "jpg",
	["unknown"]: "bin"
};
const WINDOWS_RESERVED = /^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)/i;
/**
* 清理文件名片段：替换 Windows 非法字符与控制字符，去掉尾随 `.` / 空格，
* 规避保留名，并截断到 60 字符。
*/
function sanitizePathSegment(value, fallback) {
	const cleaned = String(value).replace(/[<>:"/\\|?*\u0000-\u001F]/g, "_").replace(/[. ]+$/g, "").trim();
	if (!cleaned) return fallback;
	const truncated = cleaned.slice(0, 60);
	return WINDOWS_RESERVED.test(truncated) ? `_${truncated}` : truncated;
}
/** 读取 `Content-Type` 的媒体族；缺失或未知返回 `other`。 */
function contentTypeFamily(contentType) {
	const normalized = normalizeContentType$1(contentType);
	if (!normalized) return "other";
	if (normalized.startsWith("image/")) return "image";
	if (normalized.startsWith("video/")) return "video";
	return "other";
}
/**
* 解析落盘扩展名：`Content-Type` → URL 后缀 → 媒体类型默认值。
*
* @throws `MediaInvalidResponseError` 响应类型不可接受，或媒体族与 variant 不符
*/
function resolveExtension(input) {
	const contentType = normalizeContentType$1(input.contentType);
	if (contentType && REJECTED_CONTENT_TYPES.has(contentType)) throw new MediaInvalidResponseError(`Media response is not a media file: ${contentType}`, {
		reason: "invalid-content-type",
		contentType,
		url: input.url
	});
	if (contentType) {
		const family = contentTypeFamily(contentType);
		if (family !== "other") {
			if (input.variant === "video" && family !== "video") throw new MediaInvalidResponseError("Expected a video response but received an image.", {
				reason: "type-mismatch",
				contentType,
				variant: input.variant,
				url: input.url
			});
			if (input.variant === "image" && family !== "image") throw new MediaInvalidResponseError("Expected an image response but received a video.", {
				reason: "type-mismatch",
				contentType,
				variant: input.variant,
				url: input.url
			});
		}
		const mapped = MEDIA_CONTENT_TYPE_EXT[contentType];
		if (mapped) return mapped;
	}
	const fromUrl = extensionFromUrl(input.url);
	if (fromUrl) return fromUrl;
	return input.variant === "video" ? "mp4" : DEFAULT_EXT_BY_MEDIA_TYPE[input.type] ?? "bin";
}
/** 构造扁平文件名：`<mblogId>-<index>-<mediaId>[-motion].<ext>`。 */
function buildMediaFileName(input) {
	const index = Number.isFinite(input.index) && input.index > 0 ? Math.floor(input.index) : 1;
	return `${`${sanitizePathSegment(input.mblogId, "tweet")}-${String(index).padStart(2, "0")}-${sanitizePathSegment(input.mediaId, "media")}`}${input.type === "livephoto" && input.variant === "video" ? "-motion" : ""}.${input.ext}`;
}
/** 主机是否命中后缀白名单（`example.com` 同时匹配 `a.example.com`）。 */
function isAllowedHost(host, suffixes) {
	const normalizedHost = host.trim().toLowerCase().replace(/\.$/, "");
	if (!normalizedHost) return false;
	return suffixes.some((suffix) => {
		const normalizedSuffix = suffix.trim().toLowerCase().replace(/^\./, "").replace(/\.$/, "");
		return normalizedSuffix !== "" && (normalizedHost === normalizedSuffix || normalizedHost.endsWith(`.${normalizedSuffix}`));
	});
}
function normalizeContentType$1(contentType) {
	return contentType?.split(";")[0]?.trim().toLowerCase() || void 0;
}
function extensionFromUrl(url) {
	try {
		const lastSegment = new URL(url).pathname.split("/").pop() ?? "";
		const ext = lastSegment.includes(".") ? lastSegment.split(".").pop()?.toLowerCase() : void 0;
		return ext && MEDIA_EXT_WHITELIST.has(ext) ? ext : void 0;
	} catch {
		return;
	}
}
//#endregion
//#region src/services/internal/media/MediaRetry.ts
/** 媒体下载默认重试参数（与 SDK 请求重试的默认值一致）。 */
function buildMediaRetryPolicy(retries) {
	return resolveRetryPolicy({ retries });
}
/** 判断错误是否属于「媒体 URL 已过期」，应触发重新拉取微博。 */
function isExpiredError(error) {
	if (!(error instanceof MediaDownloadError)) return false;
	if (error.context?.reason === "expired") return true;
	const status = error.context?.status;
	return status === 403 || status === 404 || status === 410;
}
/** 判断错误是否属于本地存储失败（不可重试，且应停止后续调度）。 */
function isStorageError(error) {
	return error instanceof MediaStorageError;
}
/** 判断是否为取消错误。 */
function isAbortError(error, signal) {
	if (signal?.aborted) return true;
	return error instanceof Error && error.name === "AbortError";
}
/** 把媒体错误映射为退避类别；不可重试返回 `undefined`。 */
function classifyMediaError(error) {
	if (error instanceof MediaInvalidResponseError || error instanceof MediaStorageError) return void 0;
	if (error instanceof MediaDownloadError) {
		const status = error.context?.status;
		const reason = error.context?.reason;
		if (reason === "expired") return void 0;
		if (reason === "rate-limit" || status === 429) return "rate_limit";
		if (reason === "timeout" || reason === "idle-timeout" || status === 408) return "timeout";
		if (typeof status === "number" && status >= 500) return "server_error";
		return "network_error";
	}
	if (error instanceof WeiboSDKError) return void 0;
	return "network_error";
}
/** 计算媒体重试的退避延迟（复用 SDK 的指数退避 + jitter）。 */
function computeMediaBackoff(options) {
	return computeBackoffDelay({
		attempt: options.attempt,
		policy: options.policy,
		retryAfterMs: readRetryAfterMs(options.error),
		random: options.random
	});
}
/**
* FIFO 计数信号量：取槽 → 执行 → 归还（异常也归还）。
*
* 只用于媒体 CDN 下载，与 API 令牌桶（`RateLimitService`）互相独立。
*/
var MediaSemaphore = class {
	activeCount = 0;
	queue = [];
	limit;
	constructor(limit) {
		this.limit = Number.isFinite(limit) ? Math.min(8, Math.max(1, Math.floor(limit))) : 3;
	}
	get active() {
		return this.activeCount;
	}
	get pending() {
		return this.queue.length;
	}
	async run(task) {
		await this.acquire();
		try {
			return await task();
		} finally {
			this.release();
		}
	}
	acquire() {
		if (this.activeCount < this.limit) {
			this.activeCount += 1;
			return Promise.resolve();
		}
		return new Promise((resolve) => {
			this.queue.push(resolve);
		});
	}
	release() {
		const next = this.queue.shift();
		if (next) {
			next();
			return;
		}
		this.activeCount = Math.max(0, this.activeCount - 1);
	}
};
//#endregion
//#region src/services/internal/media/MediaStreamWriter.ts
const defaultTimers = {
	set: (fn, ms) => setTimeout(fn, ms),
	clear: (handle) => {
		clearTimeout(handle);
	}
};
function createAbortError$2(signal) {
	const reason = signal?.reason;
	if (reason instanceof Error) return reason;
	const error = /* @__PURE__ */ new Error("The operation was aborted.");
	error.name = "AbortError";
	return error;
}
function errorCode$1(error) {
	if (!error || typeof error !== "object") return void 0;
	const code = error.code;
	return typeof code === "string" ? code : void 0;
}
function toStorageError$1(error, path, syscall) {
	if (error instanceof MediaStorageError) return error;
	return new MediaStorageError(`Media storage ${syscall} failed: ${error instanceof Error ? error.message : String(error)}`, {
		path,
		syscall,
		code: errorCode$1(error)
	});
}
function waitForDrain(stream) {
	return new Promise((resolve, reject) => {
		let cleanup = () => {};
		const onDrain = () => {
			cleanup();
			resolve();
		};
		const onError = (...args) => {
			cleanup();
			reject(toStorageError$1(args[0], "", "write"));
		};
		const onClose = () => {
			cleanup();
			reject(new MediaStorageError("Media write stream closed before draining.", { syscall: "write" }));
		};
		cleanup = () => {
			stream.off?.("drain", onDrain);
			stream.off?.("error", onError);
			stream.off?.("close", onClose);
		};
		stream.once("drain", onDrain);
		stream.once("error", onError);
		stream.once("close", onClose);
	});
}
function endStream(stream) {
	return new Promise((resolve, reject) => {
		stream.end((error) => {
			if (error) reject(toStorageError$1(error, "", "write"));
			else resolve();
		});
	});
}
/**
* 把字节流写入目标流：手动背压、字节上限、空闲超时、Content-Length 校验。
*
* 网络流错误原样抛出（`MediaDownloadError`）；本地写入错误统一映射为 `MediaStorageError`。
*/
async function writeBodyToStream(body, out, options) {
	const timers = options.timers ?? defaultTimers;
	let bytes = 0;
	let idleHandle;
	let idleError;
	const clearIdle = () => {
		if (idleHandle !== void 0) {
			timers.clear(idleHandle);
			idleHandle = void 0;
		}
	};
	const resetIdle = () => {
		clearIdle();
		idleHandle = timers.set(() => {
			idleError = new MediaDownloadError("Media download idle timeout.", { reason: "idle-timeout" });
			body.destroy?.(idleError);
		}, options.idleTimeoutMs);
	};
	try {
		resetIdle();
		for await (const chunk of body) {
			if (options.signal?.aborted) throw createAbortError$2(options.signal);
			if (idleError) throw idleError;
			bytes += chunk.byteLength;
			if (bytes > options.maxBytes) throw new MediaInvalidResponseError(`Media file exceeds maxBytes (${options.maxBytes}).`, {
				reason: "too-large",
				bytes,
				maxBytes: options.maxBytes
			});
			let writable = false;
			try {
				writable = out.write(chunk);
			} catch (error) {
				throw toStorageError$1(error, "", "write");
			}
			if (!writable) await waitForDrain(out);
			resetIdle();
		}
		if (idleError) throw idleError;
		if (options.signal?.aborted) throw createAbortError$2(options.signal);
		await endStream(out);
		if (bytes === 0) throw new MediaDownloadError("Media response is empty.", { reason: "empty" });
		if (options.expectedBytes !== void 0 && bytes !== options.expectedBytes) throw new MediaDownloadError("Media response is truncated.", {
			reason: "truncated",
			bytes,
			contentLength: options.expectedBytes
		});
		return { bytes };
	} finally {
		clearIdle();
	}
}
/** 同目录临时文件路径；保证 rename 不跨卷。 */
function tempPathFor(finalPath, random = Math.random) {
	const value = random();
	return `${finalPath}.${Math.floor((Number.isFinite(value) ? Math.min(1, Math.max(0, value)) : .5) * 36 ** 8).toString(36).padStart(8, "0")}.tmp`;
}
/**
* 完整落盘事务：`mkdir` → 写临时文件 → 校验 → `rename`。
*
* 任何失败/取消都会在 `finally` 删除临时文件。
*/
async function persistStream(body, options) {
	const { store, finalPath, overwrite } = options;
	await store.ensureDir(store.dirname(finalPath));
	const tempPath = tempPathFor(finalPath, options.random);
	let out;
	try {
		out = store.createWriteStream(tempPath);
		const result = await writeBodyToStream(body, out, options);
		if (overwrite) await store.unlink(finalPath);
		await store.rename(tempPath, finalPath);
		return result;
	} catch (error) {
		out?.destroy();
		if (error instanceof WeiboSDKError || error instanceof Error && error.name === "AbortError") throw error;
		throw toStorageError$1(error, finalPath, "write");
	} finally {
		await store.unlink(tempPath).catch(() => {});
	}
}
//#endregion
//#region src/services/internal/media/MediaDownloader.ts
function createAbortError$1(signal) {
	const reason = signal?.reason;
	if (reason instanceof Error) return reason;
	const error = /* @__PURE__ */ new Error("The operation was aborted.");
	error.name = "AbortError";
	return error;
}
function combineSignals(...signals) {
	const active = signals.filter((signal) => signal !== void 0);
	if (active.length === 0) return void 0;
	if (active.length === 1) return active[0];
	const anySignal = AbortSignal.any;
	if (typeof anySignal === "function") return anySignal(active);
	const controller = new AbortController();
	const abort = () => {
		const aborted = active.find((signal) => signal.aborted);
		controller.abort(aborted?.reason);
	};
	for (const signal of active) {
		if (signal.aborted) {
			abort();
			break;
		}
		signal.addEventListener("abort", abort, { once: true });
	}
	return controller.signal;
}
/**
* 合并一条微博可下载的全部媒体：本层 `media` + 转发链各层配图 + 被转发原微博媒体。
*
* 转发链配图（reppic）不在 `media` 里，只在 `repostChain[].media`；按 `id + type` 去重，
* 保证同一张图不会因上游重复下发而重复下载。
*/
function effectiveMedia(tweet) {
	const media = [];
	const seen = /* @__PURE__ */ new Set();
	const push = (list) => {
		for (const item of list ?? []) {
			const key = `${item.id}:${item.type}`;
			if (seen.has(key)) continue;
			seen.add(key);
			media.push(item);
		}
	};
	push(tweet.media);
	const repostMedia = tweet.repostChain?.flatMap((entry) => entry.media);
	push(repostMedia);
	push(tweet.retweetedStatus?.media);
	if (repostMedia && repostMedia.length > 0) return {
		media,
		source: "repost"
	};
	if (tweet.media.length > 0) return {
		media,
		source: "tweet"
	};
	if (tweet.retweetedStatus?.media.length) return {
		media,
		source: "retweeted"
	};
	return {
		media,
		source: "tweet"
	};
}
function variantsFor(media) {
	if (media.type === "livephoto") return [{
		variant: "image",
		url: media.imageUrl
	}, {
		variant: "video",
		url: media.videoUrl ?? ""
	}];
	if (media.type === "video") return [{
		variant: "video",
		url: media.videoUrl ?? ""
	}];
	return [{
		variant: "image",
		url: media.imageUrl
	}];
}
function baseItem(input) {
	return {
		mediaId: input.media.id,
		index: input.index,
		type: input.media.type,
		variant: input.variant,
		url: input.url,
		path: input.path ?? "",
		attempts: input.attempts ?? 0
	};
}
function skippedItem(base, reason, options = {}) {
	return {
		...base,
		status: "skipped",
		reason,
		...options
	};
}
function failedItem(input) {
	const error = input.error;
	const weiboError = error instanceof WeiboSDKError ? error : void 0;
	const status = weiboError?.context?.status;
	return {
		...input.base,
		status: "failed",
		attempts: input.attempts,
		error,
		code: weiboError?.code ?? "MEDIA_DOWNLOAD_FAILED",
		message: error instanceof Error ? error.message : String(error),
		retryable: weiboError?.retryable ?? false,
		httpStatus: typeof status === "number" ? status : void 0
	};
}
function httpStatusOf(error) {
	if (!(error instanceof WeiboSDKError)) return void 0;
	const status = error.context?.status;
	return typeof status === "number" ? status : void 0;
}
async function safeOnItemError(callback, error, context) {
	try {
		await callback?.(error, context);
	} catch {}
}
async function planMedia(tweet, options, store) {
	const effective = effectiveMedia(tweet);
	const skipped = [];
	const tasks = [];
	const dryRunItems = [];
	const seenMedia = /* @__PURE__ */ new Map();
	const seenUrls = /* @__PURE__ */ new Map();
	const seenPaths = /* @__PURE__ */ new Map();
	let order = 0;
	for (let mediaIndex = 0; mediaIndex < effective.media.length; mediaIndex += 1) {
		const media = effective.media[mediaIndex];
		const index = mediaIndex + 1;
		const variants = variantsFor(media);
		if (!options.include.has(media.type)) {
			for (const variant of variants) skipped.push({
				order: order++,
				item: skippedItem(baseItem({
					media,
					index,
					variant: variant.variant,
					url: variant.url
				}), "filtered-out")
			});
			continue;
		}
		for (const variant of variants) {
			const base = baseItem({
				media,
				index,
				variant: variant.variant,
				url: variant.url
			});
			if (!variant.url) {
				skipped.push({
					order: order++,
					item: skippedItem(base, "no-url")
				});
				continue;
			}
			const mediaKey = `${media.id}:${variant.variant}`;
			const duplicateMediaId = seenMedia.get(mediaKey);
			if (duplicateMediaId !== void 0) {
				skipped.push({
					order: order++,
					item: skippedItem(base, "duplicate-id", { duplicateOf: duplicateMediaId })
				});
				continue;
			}
			seenMedia.set(mediaKey, media.id);
			const urlKey = variant.url.trim();
			const duplicateUrlId = seenUrls.get(urlKey);
			if (duplicateUrlId !== void 0) {
				skipped.push({
					order: order++,
					item: skippedItem(base, "duplicate-url", { duplicateOf: duplicateUrlId })
				});
				continue;
			}
			seenUrls.set(urlKey, media.id);
			const ext = resolveExtension({
				url: variant.url,
				type: media.type,
				variant: variant.variant
			});
			const path = store.resolve(options.dir, buildMediaFileName({
				mblogId: tweet.mblogId,
				index,
				mediaId: media.id,
				type: media.type,
				variant: variant.variant,
				ext
			}));
			const pathKey = store.caseInsensitive ? path.toLowerCase() : path;
			const duplicatePathId = seenPaths.get(pathKey);
			if (duplicatePathId !== void 0) {
				skipped.push({
					order: order++,
					item: skippedItem({
						...base,
						path
					}, "duplicate-url", { duplicateOf: duplicatePathId })
				});
				continue;
			}
			seenPaths.set(pathKey, media.id);
			base.path = path;
			if (!options.dryRun && !options.overwrite) {
				const stat = await store.stat(path);
				if (stat && stat.size > 0) {
					skipped.push({
						order: order++,
						item: skippedItem(base, "exists", { bytes: stat.size })
					});
					continue;
				}
			}
			const currentOrder = order++;
			if (options.dryRun) dryRunItems.push({
				order: currentOrder,
				item: {
					...base,
					status: "planned"
				}
			});
			else tasks.push({
				order: currentOrder,
				mblogId: tweet.mblogId,
				item: base,
				media,
				variant: variant.variant,
				source: effective.source
			});
		}
	}
	return {
		skipped,
		tasks,
		dryRunItems
	};
}
function findRefreshedUrl(tweet, task) {
	const repostMedia = tweet.repostChain?.flatMap((entry) => entry.media);
	const lists = [];
	const preferred = task.source === "retweeted" ? tweet.retweetedStatus?.media : task.source === "repost" ? repostMedia : tweet.media;
	if (preferred) lists.push(preferred);
	if (tweet.media) lists.push(tweet.media);
	if (repostMedia) lists.push(repostMedia);
	if (tweet.retweetedStatus?.media) lists.push(tweet.retweetedStatus.media);
	for (const list of lists) {
		const media = list.find((item) => item.id === task.item.mediaId);
		if (!media) continue;
		const url = task.variant === "video" ? media.videoUrl : media.imageUrl;
		if (url) return url;
	}
}
/**
* 单条微博的媒体下载编排器：规划 → 并发下载 → 重试 / 过期刷新 → 聚合。
*/
var MediaDownloader = class {
	deps;
	refreshPromise;
	constructor(deps) {
		this.deps = deps;
	}
	async run(tweet, options) {
		if (options.signal?.aborted) throw createAbortError$1(options.signal);
		const clock = this.deps.clock ?? defaultClock;
		const now = this.deps.now ?? (() => clock.now());
		const startedAt = now();
		const plan = await planMedia(tweet, options, this.deps.store);
		const total = plan.skipped.length + plan.tasks.length + plan.dryRunItems.length;
		const counters = {
			downloaded: 0,
			skipped: 0,
			failed: 0,
			bytes: 0,
			completed: 0
		};
		const ordered = [];
		const emit = async (order, item) => {
			ordered.push({
				order,
				item
			});
			if (item.status === "downloaded") {
				counters.downloaded += 1;
				counters.bytes += item.bytes;
			} else if (item.status === "skipped") counters.skipped += 1;
			else if (item.status === "failed") counters.failed += 1;
			counters.completed += 1;
			try {
				await options.onProgress?.({
					mblogId: tweet.mblogId,
					completed: counters.completed,
					total,
					downloaded: counters.downloaded,
					skipped: counters.skipped,
					failed: counters.failed,
					bytes: counters.bytes,
					current: item
				});
			} catch {}
		};
		for (const entry of plan.skipped) await emit(entry.order, entry.item);
		if (!options.dryRun) {
			const internalController = new AbortController();
			const signal = combineSignals(options.signal, internalController.signal);
			const semaphore = new MediaSemaphore(options.concurrency);
			let halted = false;
			let fatalError;
			const halt = (error) => {
				halted = true;
				if (error !== void 0) fatalError = error;
				internalController.abort(error);
			};
			const tasks = plan.tasks.map(async (task) => {
				await semaphore.run(async () => {
					if (halted || signal?.aborted) {
						await emit(task.order, skippedItem(task.item, "aborted"));
						return;
					}
					const item = await this.downloadOne(task, options, signal, halt, clock);
					await emit(task.order, item);
				});
			});
			await Promise.allSettled(tasks);
			if (fatalError !== void 0) throw fatalError;
			if (options.signal?.aborted) throw createAbortError$1(options.signal);
		} else for (const entry of plan.dryRunItems) await emit(entry.order, entry.item);
		const items = ordered.sort((left, right) => left.order - right.order).map((entry) => entry.item);
		return {
			items,
			failures: items.filter((item) => item.status === "failed"),
			totals: {
				total,
				downloaded: counters.downloaded,
				skipped: counters.skipped,
				failed: counters.failed,
				planned: Math.max(0, total - counters.downloaded - counters.skipped - counters.failed),
				bytes: counters.bytes
			},
			durationMs: Math.max(0, now() - startedAt)
		};
	}
	async downloadOne(task, options, signal, halt, clock) {
		const policy = buildMediaRetryPolicy(options.retries);
		const maxAttempts = policy.retries + 1;
		let attempt = 0;
		let refreshed = false;
		let url = task.item.url;
		let lastError;
		while (attempt < maxAttempts) {
			if (signal?.aborted) throw createAbortError$1(signal);
			attempt += 1;
			let response;
			try {
				response = await this.deps.http.open({
					url,
					referer: options.referer,
					timeoutMs: options.timeoutMs,
					allowedHosts: options.allowedHosts,
					signal
				});
				if (response.contentLength !== void 0 && response.contentLength > options.maxBytes) throw new MediaInvalidResponseError("Media file exceeds maxBytes before download.", {
					reason: "too-large",
					contentLength: response.contentLength,
					maxBytes: options.maxBytes
				});
				const ext = resolveExtension({
					contentType: response.contentType,
					url: response.finalUrl,
					type: task.media.type,
					variant: task.variant
				});
				const finalPath = this.deps.store.resolve(options.dir, buildMediaFileName({
					mblogId: task.mblogId,
					index: task.item.index,
					mediaId: task.item.mediaId,
					type: task.media.type,
					variant: task.variant,
					ext
				}));
				if (finalPath !== task.item.path && !options.overwrite) {
					const stat = await this.deps.store.stat(finalPath);
					if (stat && stat.size > 0) return skippedItem({
						...task.item,
						path: finalPath,
						url,
						attempts: attempt
					}, "exists", { bytes: stat.size });
				}
				const result = await persistStream(response.body, {
					store: this.deps.store,
					finalPath,
					overwrite: options.overwrite,
					maxBytes: options.maxBytes,
					idleTimeoutMs: options.idleTimeoutMs,
					expectedBytes: response.contentLength,
					signal,
					random: this.deps.random,
					timers: options.timers
				});
				return {
					...task.item,
					path: finalPath,
					url,
					attempts: attempt,
					status: "downloaded",
					bytes: result.bytes,
					contentType: response.contentType,
					refreshed
				};
			} catch (error) {
				lastError = error;
				if (isAbortError(error, signal)) throw error;
				if (isStorageError(error)) {
					await safeOnItemError(options.onItemError, error, {
						mblogId: task.mblogId,
						mediaId: task.item.mediaId,
						index: task.item.index,
						type: task.item.type,
						variant: task.variant,
						url,
						attempts: attempt,
						fatal: true,
						httpStatus: httpStatusOf(error)
					});
					halt();
					return failedItem({
						base: {
							...task.item,
							url
						},
						error,
						attempts: attempt
					});
				}
				if (isExpiredError(error) && options.refreshExpired && !refreshed) {
					const refresh = this.refreshOnce();
					if (!refresh) return this.fail(task, options, error, attempt, url, halt);
					refreshed = true;
					try {
						const nextUrl = findRefreshedUrl(await refresh, task);
						if (nextUrl && nextUrl !== url) {
							url = nextUrl;
							task.item.url = nextUrl;
							continue;
						}
					} catch (refreshError) {
						lastError = refreshError;
						return this.fail(task, options, refreshError, attempt, url, halt);
					}
					return this.fail(task, options, error, attempt, url, halt);
				}
				if (classifyMediaError(error) && attempt < maxAttempts) {
					const delay = computeMediaBackoff({
						attempt,
						policy,
						error,
						random: this.deps.random
					});
					await clock.sleep(delay);
					continue;
				}
				return this.fail(task, options, error, attempt, url, halt);
			} finally {
				response?.dispose();
			}
		}
		return this.fail(task, options, lastError ?? /* @__PURE__ */ new Error("Media download failed."), attempt, url, halt);
	}
	refreshOnce() {
		if (!this.deps.refresh) return void 0;
		this.refreshPromise ??= this.deps.refresh();
		return this.refreshPromise;
	}
	async fail(task, options, error, attempt, url, halt) {
		const item = failedItem({
			base: {
				...task.item,
				url
			},
			error,
			attempts: attempt
		});
		await safeOnItemError(options.onItemError, error, {
			mblogId: task.mblogId,
			mediaId: task.item.mediaId,
			index: task.item.index,
			type: task.item.type,
			variant: task.variant,
			url,
			attempts: attempt,
			fatal: false,
			httpStatus: item.httpStatus
		});
		if (options.failFast) halt(error);
		return item;
	}
};
//#endregion
//#region src/services/internal/media/MediaFileStore.ts
let cachedStore;
let didResolveStore = false;
/** 惰性获取 Node 内置模块；浏览器/受限沙箱返回 `undefined`。 */
function getNodeModule(id) {
	const proc = globalThis.process;
	if (typeof proc?.getBuiltinModule !== "function") return void 0;
	try {
		return proc.getBuiltinModule(id);
	} catch {
		return;
	}
}
function errorCode(error) {
	if (!error || typeof error !== "object") return void 0;
	const code = error.code;
	return typeof code === "string" ? code : void 0;
}
function toStorageError(error, path, syscall) {
	if (error instanceof MediaStorageError) return error;
	const code = errorCode(error);
	if (code === "ENOENT" && syscall === "unlink") return new MediaStorageError("Media file does not exist.", {
		path,
		syscall,
		code
	});
	return new MediaStorageError(`Media storage ${syscall} failed: ${error instanceof Error ? error.message : String(error)}`, {
		path,
		syscall,
		code
	});
}
/**
* 创建 Node 文件系统适配；没有 `node:fs` / `node:path` 时返回 `undefined`。
*
* 不静态 import `node:*`，保证浏览器构建仍可打包。
*/
function createNodeMediaFileStore() {
	if (didResolveStore) return cachedStore;
	didResolveStore = true;
	const fs = getNodeModule("node:fs");
	const path = getNodeModule("node:path");
	if (!fs?.promises || !path) return void 0;
	const platform = globalThis.process?.platform ?? "";
	cachedStore = {
		resolve: (...parts) => path.resolve(...parts),
		dirname: (value) => path.dirname(value),
		caseInsensitive: platform === "win32" || platform === "darwin",
		async ensureDir(dir) {
			try {
				await fs.promises.mkdir(dir, { recursive: true });
			} catch (error) {
				throw toStorageError(error, dir, "mkdir");
			}
		},
		async stat(target) {
			try {
				return { size: (await fs.promises.stat(target)).size };
			} catch (error) {
				if (errorCode(error) === "ENOENT") return void 0;
				throw toStorageError(error, target, "stat");
			}
		},
		createWriteStream(target) {
			return fs.createWriteStream(target);
		},
		async rename(from, to) {
			try {
				await fs.promises.rename(from, to);
			} catch (error) {
				throw toStorageError(error, to, "rename");
			}
		},
		async unlink(target) {
			try {
				await fs.promises.unlink(target);
			} catch (error) {
				if (errorCode(error) !== "ENOENT") throw toStorageError(error, target, "unlink");
			}
		},
		async writeFile(target, data) {
			try {
				await fs.promises.writeFile(target, data);
			} catch (error) {
				throw toStorageError(error, target, "writeFile");
			}
		}
	};
	return cachedStore;
}
//#endregion
//#region src/services/internal/media/MediaHttpClient.ts
/** 媒体 CDN 默认主机后缀白名单。 */
const DEFAULT_MEDIA_ALLOWED_HOSTS = [
	"sinaimg.cn",
	"sina.com.cn",
	"weibo.com",
	"weibo.cn",
	"weibocdn.com",
	"wbimg.cn",
	"weiboimg.cn"
];
const MEDIA_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36";
const REDIRECT_STATUSES = /* @__PURE__ */ new Set([
	301,
	302,
	303,
	307,
	308
]);
function createAbortError(signal) {
	const reason = signal?.reason;
	if (reason instanceof Error) return reason;
	const error = /* @__PURE__ */ new Error("The operation was aborted.");
	error.name = "AbortError";
	return error;
}
function parseProxy(proxyUrl) {
	if (!proxyUrl) return false;
	try {
		const parsed = new URL(proxyUrl);
		return {
			host: parsed.hostname,
			port: Number.parseInt(parsed.port) || 80,
			protocol: parsed.protocol.replace(":", "")
		};
	} catch {
		return false;
	}
}
function createDefaultTransport(proxyUrl) {
	const client = axios.create({
		responseType: "stream",
		maxRedirects: 0,
		validateStatus: () => true,
		proxy: parseProxy(proxyUrl)
	});
	return { async request(config) {
		const response = await client.request(config);
		return {
			status: response.status,
			headers: response.headers,
			data: response.data
		};
	} };
}
function getHeader(headers, name) {
	const target = name.toLowerCase();
	for (const [key, value] of Object.entries(headers)) {
		if (key.toLowerCase() !== target) continue;
		if (Array.isArray(value)) return value.length > 0 ? String(value[0]) : void 0;
		if (typeof value === "string") return value;
		if (typeof value === "number") return String(value);
	}
}
function normalizeContentType(value) {
	return value?.split(";")[0]?.trim().toLowerCase() || void 0;
}
function parseContentLength(value) {
	if (value === void 0) return void 0;
	const parsed = Number(value);
	return Number.isFinite(parsed) && parsed >= 0 ? parsed : void 0;
}
function destroyBody(body) {
	try {
		body.destroy?.();
	} catch {}
}
function toTransportError(error, url) {
	if (error instanceof WeiboSDKError) return error;
	const code = error && typeof error === "object" && typeof error.code === "string" ? error.code : void 0;
	const reason = code === "ECONNABORTED" || code === "ETIMEDOUT" ? "timeout" : "network";
	return new MediaDownloadError(`Media request failed: ${error instanceof Error ? error.message : String(error)}`, {
		url,
		reason,
		code
	});
}
function mapStatus(status, url, headers) {
	if (status === 403 || status === 404 || status === 410) return new MediaDownloadError(`Media URL is expired or unavailable (HTTP ${status}).`, {
		url,
		status,
		reason: "expired"
	});
	if (status === 408) return new MediaDownloadError("Media request timed out (HTTP 408).", {
		url,
		status,
		reason: "timeout"
	});
	if (status === 429) return new MediaDownloadError("Media request was rate limited (HTTP 429).", {
		url,
		status,
		reason: "rate-limit",
		retryAfterMs: parseRetryAfter(getHeader(headers, "retry-after"), Date.now())
	});
	if (status >= 500) return new MediaDownloadError(`Media server error (HTTP ${status}).`, {
		url,
		status,
		reason: "http"
	});
	return new MediaInvalidResponseError(`Unexpected media HTTP status: ${status}.`, {
		url,
		status
	});
}
function assertAllowedUrl(url, allowedHosts) {
	let parsed;
	try {
		parsed = new URL(url);
	} catch {
		throw new MediaInvalidResponseError("Media URL is invalid.", {
			url,
			reason: "invalid-url"
		});
	}
	if (parsed.protocol !== "http:" && parsed.protocol !== "https:") throw new MediaInvalidResponseError("Media URL must use http(s).", {
		url,
		protocol: parsed.protocol,
		reason: "invalid-protocol"
	});
	if (!isAllowedHost(parsed.hostname, allowedHosts)) throw new MediaInvalidResponseError("Media host is not allowed.", {
		url,
		host: parsed.hostname,
		reason: "host-not-allowed"
	});
	return parsed;
}
/**
* 创建媒体 HTTP 客户端。
*
* 与 `FetcherService` 完全独立：不携带 Cookie / XSRF，支持流式响应、手动重定向与主机白名单。
*/
function createAxiosMediaHttpClient(deps = {}) {
	const transport = deps.transport ?? createDefaultTransport(deps.proxyUrl);
	return { async open(request) {
		if (request.signal?.aborted) throw createAbortError(request.signal);
		const redirectLimit = request.redirectLimit ?? 5;
		let currentUrl = request.url;
		for (let hop = 0;; hop += 1) {
			assertAllowedUrl(currentUrl, request.allowedHosts);
			let response;
			try {
				const proxy = deps.proxy === void 0 ? void 0 : parseProxy(await deps.proxy(currentUrl));
				response = await transport.request({
					method: "GET",
					url: currentUrl,
					responseType: "stream",
					maxRedirects: 0,
					validateStatus: () => true,
					timeout: request.timeoutMs,
					signal: request.signal,
					...proxy === void 0 ? {} : { proxy },
					headers: {
						"referer": request.referer,
						"user-agent": MEDIA_USER_AGENT,
						"accept": "*/*",
						"accept-encoding": "identity"
					}
				});
			} catch (error) {
				if (request.signal?.aborted) throw createAbortError(request.signal);
				throw toTransportError(error, currentUrl);
			}
			const headers = response.headers ?? {};
			if (REDIRECT_STATUSES.has(response.status)) {
				const location = getHeader(headers, "location");
				destroyBody(response.data);
				if (!location) throw new MediaInvalidResponseError("Media redirect is missing Location.", {
					url: currentUrl,
					status: response.status,
					reason: "bad-redirect"
				});
				if (hop >= redirectLimit) throw new MediaInvalidResponseError("Media redirect limit exceeded.", {
					url: currentUrl,
					status: response.status,
					reason: "too-many-redirects"
				});
				currentUrl = new URL(location, currentUrl).toString();
				continue;
			}
			if (response.status === 200) {
				let disposed = false;
				const dispose = () => {
					if (disposed) return;
					disposed = true;
					destroyBody(response.data);
				};
				return {
					status: response.status,
					finalUrl: currentUrl,
					contentType: normalizeContentType(getHeader(headers, "content-type")),
					contentLength: parseContentLength(getHeader(headers, "content-length")),
					body: response.data,
					dispose
				};
			}
			destroyBody(response.data);
			throw mapStatus(response.status, currentUrl, headers);
		}
	} };
}
//#endregion
//#region src/services/public/MediaService.ts
/** 游标归一化：缺省 / 空串 / `0` / `-1` 统一为第一页哨兵 `0`；其余原样字符串化。 */
function normalizeCursor(cursor) {
	if (cursor === void 0 || cursor === null) return "0";
	const text = String(cursor).trim();
	if (text === "" || text === "0" || text === "-1") return "0";
	return text;
}
/** 翻页上限归一化：缺省 / 非有限数 = 不限；其余取非负整数。 */
function normalizeMaxPages$2(maxPages) {
	if (maxPages === void 0 || !Number.isFinite(maxPages)) return Number.POSITIVE_INFINITY;
	return Math.max(0, Math.floor(maxPages));
}
/** 判断上游游标是否还能继续翻页（非空、非 0、且与本次请求游标不同）。 */
function canAdvance(next, current, rawCount) {
	return rawCount > 0 && next !== void 0 && next !== "" && next !== "0" && next !== "-1" && next !== current;
}
function clampNumber(value, fallback, min, max) {
	if (typeof value !== "number" || !Number.isFinite(value)) return fallback;
	return Math.min(max, Math.max(min, Math.floor(value)));
}
function booleanOr(value, fallback) {
	return typeof value === "boolean" ? value : fallback;
}
function resolveInclude(values) {
	const all = Object.values(MediaType);
	if (values === void 0) return new Set(all);
	if (!Array.isArray(values) || values.length === 0) throw new InvalidConfigError("Media download include must not be empty.", { field: "include" });
	const allowed = new Set(all);
	const result = /* @__PURE__ */ new Set();
	for (const value of values) {
		if (typeof value !== "string" || !allowed.has(value)) throw new InvalidConfigError(`Unknown media type in include: ${String(value)}`, {
			field: "include",
			value
		});
		result.add(value);
	}
	return result;
}
/** 解析 URL 字符串；非法输入返回 undefined（错误语义由调用方决定）。 */
function tryParseUrl(input) {
	try {
		return new URL(input);
	} catch {
		return;
	}
}
function resolveReferer(value) {
	const referer = typeof value === "string" && value.trim() !== "" ? value.trim() : "https://weibo.com/";
	const parsed = tryParseUrl(referer);
	if (parsed === void 0 || parsed.protocol !== "http:" && parsed.protocol !== "https:") throw new InvalidConfigError(`Media download referer must be an http(s) URL: ${referer}`, {
		field: "referer",
		value
	});
	return referer;
}
function resolveAllowedHosts(value) {
	if (value === void 0) return DEFAULT_MEDIA_ALLOWED_HOSTS;
	if (!Array.isArray(value) || value.length === 0 || value.some((host) => typeof host !== "string" || host.trim() === "")) throw new InvalidConfigError("Media download allowedHosts must be a non-empty string array.", {
		field: "allowedHosts",
		value
	});
	return value.map((host) => host.trim());
}
function resolveDownloadOptions(options, mblogId, timers, defaultTimeoutMs = 3e4) {
	if (typeof mblogId !== "string" || mblogId.trim() === "") throw new InvalidConfigError("Media download requires a non-empty mblogId.", { field: "mblogId" });
	if (!options || typeof options.dir !== "string" || options.dir.trim() === "") throw new InvalidConfigError("Media download requires a non-empty dir.", { field: "dir" });
	return {
		dir: options.dir.trim(),
		include: resolveInclude(options.include),
		concurrency: clampNumber(options.concurrency, 3, 1, 8),
		retries: clampNumber(options.retries, 2, 0, 10),
		timeoutMs: clampNumber(options.timeoutMs, defaultTimeoutMs, 1e3, 6e5),
		idleTimeoutMs: clampNumber(options.idleTimeoutMs, 2e4, 1e3, 3e5),
		maxBytes: clampNumber(options.maxBytes, 536870912, 1, 4 * 1024 ** 3),
		overwrite: booleanOr(options.overwrite, false),
		referer: resolveReferer(options.referer),
		allowedHosts: resolveAllowedHosts(options.allowedHosts),
		refreshExpired: booleanOr(options.refreshExpired, true),
		dryRun: booleanOr(options.dryRun, false),
		signal: options.signal,
		failFast: booleanOr(options.failFast, false),
		onProgress: options.onProgress,
		onItemError: options.onItemError,
		timers
	};
}
function errorDescription(error) {
	const weiboError = error instanceof WeiboSDKError ? error : void 0;
	return {
		error_name: error instanceof Error ? error.name : typeof error,
		error_message: error instanceof Error ? error.message : String(error),
		error_code: weiboError?.code,
		error_level: weiboError?.level,
		error_retryable: weiboError?.retryable
	};
}
function errorRecord(item) {
	const weiboError = item.error instanceof WeiboSDKError ? item.error : void 0;
	return {
		mediaId: item.mediaId,
		index: item.index,
		type: item.type,
		variant: item.variant,
		url: item.url,
		path: item.path,
		attempts: item.attempts,
		code: item.code,
		level: weiboError?.level,
		retryable: item.retryable,
		httpStatus: item.httpStatus,
		message: item.message,
		context: weiboError?.context
	};
}
/**
* 用户媒体集合服务（D4 / D5）与单条微博媒体下载。
*
* - 图片墙：`GET /ajax/profile/getImageWall`，游标为 `sinceid`；
* - 视频瀑布：`GET /ajax/profile/getWaterFallContent`，游标为 `cursor`；
* - 下载：`downloadTweetMedia` / `downloadByMblogId`，使用独立 CDN 客户端（不携带 Cookie）。
*/
var MediaService = class extends FetcherService {
	mediaConfig;
	downloadDeps;
	/**
	* @param mediaConfig SDK 配置（Cookie / 限流 / hooks / telemetry）
	* @param deps 可选依赖覆盖（axios 实例、Auth/RateLimit 服务、hooks），主要用于测试注入
	* @param downloadDeps 下载依赖覆盖（HTTP / 文件系统 / 时钟），主要用于测试注入
	*/
	constructor(mediaConfig, deps, downloadDeps = {}) {
		super(mediaConfig, deps);
		this.mediaConfig = mediaConfig;
		this.downloadDeps = downloadDeps;
	}
	/**
	* 拉取一页图片墙原始响应（未归一化；归档层用于生成 `schemaDigest`）。
	*
	* @param uid 用户 UID
	* @param options 分页选项（`options.sinceId` 为起始游标）
	*/
	async fetchRawImagePage(uid, options = {}) {
		const sinceId = normalizeCursor(options.sinceId);
		return await this.request(imageWallSpec, {
			uid,
			sinceid: sinceId
		});
	}
	/**
	* 拉取一页视频瀑布原始响应（未归一化；归档层用于生成 `schemaDigest` 并归一化微博）。
	*
	* @param uid 用户 UID
	* @param options 分页选项（`options.cursor` 为起始游标）
	*/
	async fetchRawVideoPage(uid, options = {}) {
		const cursor = normalizeCursor(options.cursor);
		return await this.request(waterfallSpec, {
			uid,
			cursor
		});
	}
	/**
	* 获取用户相册列表（D4）。
	*
	* 复用相册 tab 的真实请求：`getImageWall?uid=&sinceid=0&has_album=true`，
	* 从 `data.album_list` 读取 `pc_profile_album` 形态的 containerid（可直接进入 `listAlbumPhotos`）。
	*
	* @param uid 用户 UID
	* @returns 相册列表（过滤 containerid 为空的条目）
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async listAlbums(uid) {
		const startAt = Date.now();
		const albums = ((await this.request(imageWallSpec, {
			uid,
			sinceid: 0,
			has_album: true
		})).data.album_list ?? []).map(normalizeAlbum).filter((album) => album.containerId.length > 0);
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: this.newTraceId(),
			model: "UserAlbum",
			count: albums.length,
			duration_ms: Date.now() - startAt
		});
		return { albums };
	}
	/**
	* 获取并归一化一页相册照片（D4，`GET /ajax/profile/getAlbumDetail`）。
	*
	* @param containerId 相册 containerid（来自 `listAlbums`）
	* @param options 分页选项
	* @param options.sinceId 起始游标（缺省 = 第一页；下一页传上一页 `sinceId`）
	* @returns 本页照片资产 + 下一页游标 + `hasMore`
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async listAlbumPhotos(containerId, options = {}) {
		const sinceId = normalizeCursor(options.sinceId);
		const startAt = Date.now();
		const raw = await this.request(albumDetailSpec, {
			containerid: containerId,
			since_id: sinceId
		});
		const assets = raw.data.list.map(normalizeImageWallItem).filter((asset) => asset.id.length > 0);
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: this.newTraceId(),
			model: "UserMediaAsset",
			count: assets.length,
			duration_ms: Date.now() - startAt
		});
		const nextSinceId = raw.data.since_id === void 0 || raw.data.since_id === null ? void 0 : String(raw.data.since_id);
		return {
			sinceId: nextSinceId,
			hasMore: canAdvance(nextSinceId, sinceId, raw.data.list.length),
			assets
		};
	}
	/**
	* 流式遍历相册照片（`since_id` 游标自动翻页 + 跨页按 `pid` 去重）。
	*
	* 停止条件（任一命中）：空页 / 无新条目（整页重复）/ `maxPages`。
	*
	* @example
	* for await (const photo of sdk.media.streamAlbumPhotos(album.containerId)) {
	*   console.log(photo.id, photo.url)
	* }
	*/
	async *streamAlbumPhotos(containerId, options = {}) {
		const maxPages = normalizeMaxPages$2(options.maxPages);
		const range = createStreamRange(options);
		const seen = /* @__PURE__ */ new Set();
		let cursor = normalizeCursor(options.sinceId);
		let pages = 0;
		let processed = 0;
		while (pages < maxPages) {
			const result = await this.listAlbumPhotos(containerId, { sinceId: cursor });
			pages += 1;
			if (result.assets.length === 0) break;
			const fresh = result.assets.filter((asset) => {
				if (seen.has(asset.id)) return false;
				seen.add(asset.id);
				return true;
			});
			if (fresh.length === 0) break;
			for (const asset of fresh) {
				const decision = range.decide(asset);
				if (decision === "stop") break;
				if (decision === "skip") continue;
				processed += 1;
				yield asset;
			}
			try {
				await options.onProgress?.({
					containerId,
					cursor,
					page: pages,
					processed,
					pageSize: result.assets.length
				});
			} catch {}
			if (range.stopped) break;
			if (!result.hasMore || result.sinceId === void 0) break;
			cursor = result.sinceId;
		}
	}
	/**
	* 获取并归一化一页图片墙。
	*
	* @param uid 用户 UID
	* @param options 分页选项
	* @param options.sinceId 起始游标（缺省 = 第一页）
	* @returns 本页媒体资产 + 下一页游标 + `hasMore`
	*
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async listImages(uid, options = {}) {
		const startAt = Date.now();
		const raw = await this.fetchRawImagePage(uid, options);
		const sinceId = normalizeCursor(options.sinceId);
		const assets = raw.data.list.map(normalizeImageWallItem).filter((asset) => asset.id.length > 0);
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: this.newTraceId(),
			model: "UserMediaAsset",
			count: assets.length,
			duration_ms: Date.now() - startAt
		});
		const nextSinceId = raw.data.since_id === void 0 || raw.data.since_id === null ? void 0 : String(raw.data.since_id);
		return {
			sinceId: nextSinceId,
			hasMore: canAdvance(nextSinceId, sinceId, raw.data.list.length),
			assets
		};
	}
	/**
	* 流式遍历图片墙（游标自动翻页 + 跨页按 `pid` 去重）。
	*
	* 停止条件（任一命中）：空页 / 无新条目（整页重复）/ `maxPages`。
	*
	* @example
	* for await (const asset of sdk.media.streamImages('1111681197', { maxPages: 2 })) {
	*   console.log(asset.id, asset.url)
	* }
	*/
	async *streamImages(uid, options = {}) {
		const maxPages = normalizeMaxPages$2(options.maxPages);
		const range = createStreamRange(options);
		const seen = /* @__PURE__ */ new Set();
		let cursor = normalizeCursor(options.sinceId);
		let pages = 0;
		let processed = 0;
		while (pages < maxPages) {
			const result = await this.listImages(uid, { sinceId: cursor });
			pages += 1;
			if (result.assets.length === 0) break;
			const fresh = result.assets.filter((asset) => {
				if (seen.has(asset.id)) return false;
				seen.add(asset.id);
				return true;
			});
			if (fresh.length === 0) break;
			for (const asset of fresh) {
				const decision = range.decide(asset);
				if (decision === "stop") break;
				if (decision === "skip") continue;
				processed += 1;
				yield asset;
			}
			try {
				await options.onProgress?.({
					uid,
					source: "image",
					cursor,
					page: pages,
					processed,
					pageSize: result.assets.length
				});
			} catch {}
			if (range.stopped) break;
			if (!result.hasMore || result.sinceId === void 0) break;
			cursor = result.sinceId;
		}
	}
	/**
	* 获取并归一化一页视频瀑布。
	*
	* @param uid 用户 UID
	* @param options 分页选项
	* @param options.cursor 起始游标（缺省 = 第一页）
	* @returns 本页视频资产 + 下一页游标 + `hasMore`
	*
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async listVideos(uid, options = {}) {
		const startAt = Date.now();
		const raw = await this.fetchRawVideoPage(uid, options);
		const cursor = normalizeCursor(options.cursor);
		const assets = raw.data.list.map(normalizeWaterfallVideo).filter((asset) => asset !== void 0);
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: this.newTraceId(),
			model: "UserMediaAsset",
			count: assets.length,
			duration_ms: Date.now() - startAt
		});
		const nextCursor = raw.data.next_cursor === void 0 || raw.data.next_cursor === null ? void 0 : String(raw.data.next_cursor);
		return {
			cursor: nextCursor,
			hasMore: canAdvance(nextCursor, cursor, raw.data.list.length),
			assets
		};
	}
	/**
	* 流式遍历视频瀑布（游标自动翻页 + 跨页按资产 id 去重）。
	*
	* 停止条件（任一命中）：空页 / 无新条目（整页重复）/ `maxPages`。
	*
	* @example
	* for await (const asset of sdk.media.streamVideos('1111681197', { maxPages: 2 })) {
	*   console.log(asset.sourceMblogId, asset.url)
	* }
	*/
	async *streamVideos(uid, options = {}) {
		const maxPages = normalizeMaxPages$2(options.maxPages);
		const range = createStreamRange(options);
		const seen = /* @__PURE__ */ new Set();
		let cursor = normalizeCursor(options.cursor);
		let pages = 0;
		let processed = 0;
		while (pages < maxPages) {
			const result = await this.listVideos(uid, { cursor });
			pages += 1;
			if (result.assets.length === 0) break;
			const fresh = result.assets.filter((asset) => {
				if (seen.has(asset.id)) return false;
				seen.add(asset.id);
				return true;
			});
			if (fresh.length === 0) break;
			for (const asset of fresh) {
				const decision = range.decide(asset);
				if (decision === "stop") break;
				if (decision === "skip") continue;
				processed += 1;
				yield asset;
			}
			try {
				await options.onProgress?.({
					uid,
					source: "video",
					cursor,
					page: pages,
					processed,
					pageSize: result.assets.length
				});
			} catch {}
			if (range.stopped) break;
			if (!result.hasMore || result.cursor === void 0) break;
			cursor = result.cursor;
		}
	}
	/**
	* 下载一条已归一化微博的媒体。
	*
	* 不额外拉取微博；仅在媒体 URL 过期（403/404/410）且 `refreshExpired` 为 true 时
	* 重新拉取一次该微博换新 URL。
	*
	* @param tweet 已归一化微博（可为 `Tweet` 或任意 `ITweet`）
	* @param options 下载选项
	* @returns 逐项结果、失败清单路径与统计
	*
	* @throws `InvalidConfigError`（选项非法 / 无 Node 文件系统）、取消错误、`failFast` 时的首个媒体错误
	*/
	async downloadTweetMedia(tweet, options) {
		const resolved = resolveDownloadOptions(options, tweet.mblogId, this.downloadDeps.timers, this.mediaConfig.timeout ?? 3e4);
		const store = this.downloadDeps.fileStore === null ? void 0 : this.downloadDeps.fileStore ?? createNodeMediaFileStore();
		if (!store) throw new InvalidConfigError("Media download requires a Node filesystem (node:fs).", { field: "runtime" });
		resolved.dir = store.resolve(resolved.dir);
		const http = this.downloadDeps.http ?? this.createMediaHttpClient();
		const traceId = this.newTraceId();
		const userOnItemError = resolved.onItemError;
		let refreshed = 0;
		resolved.onItemError = async (error, context) => {
			await this.emitTelemetry({
				event_name: "media_download_item_error",
				timestamp: Date.now(),
				trace_id: traceId,
				mblogId: context.mblogId,
				media_id: context.mediaId,
				index: context.index,
				media_type: context.type,
				variant: context.variant,
				attempts: context.attempts,
				http_status: context.httpStatus,
				fatal: context.fatal,
				...errorDescription(error)
			});
			await userOnItemError?.(error, context);
		};
		await this.emitTelemetry({
			event_name: "media_download_start",
			timestamp: Date.now(),
			trace_id: traceId,
			mblogId: tweet.mblogId,
			dry_run: resolved.dryRun,
			concurrency: resolved.concurrency
		});
		const result = await new MediaDownloader({
			http,
			store,
			clock: this.downloadDeps.clock,
			now: this.downloadDeps.now,
			random: this.downloadDeps.random,
			refresh: resolved.refreshExpired ? () => this.refreshTweet(tweet.mblogId) : void 0
		}).run(tweet, resolved);
		refreshed = result.items.filter((item) => {
			return item.status === "downloaded" && item.refreshed;
		}).length;
		const errorsFile = await this.writeMediaErrors(store, tweet.mblogId, resolved.dir, resolved.dryRun, result);
		await this.emitTelemetry({
			event_name: "media_download_done",
			timestamp: Date.now(),
			trace_id: traceId,
			mblogId: tweet.mblogId,
			total: result.totals.total,
			downloaded: result.totals.downloaded,
			skipped: result.totals.skipped,
			failed: result.totals.failed,
			planned: result.totals.planned,
			bytes: result.totals.bytes,
			duration_ms: result.durationMs,
			refreshed
		});
		return {
			mblogId: tweet.mblogId,
			dir: resolved.dir,
			dryRun: resolved.dryRun,
			items: result.items,
			failures: result.failures,
			totals: result.totals,
			errorsFile,
			durationMs: result.durationMs
		};
	}
	/**
	* 先按微博 id 拉取微博（不补长文），再下载其媒体。
	*
	* @param mblogId 微博 id：mblogId / 数字 mid / 微博状态 URL（自动归一化）
	* @param options 下载选项
	*/
	async downloadByMblogId(mblogId, options) {
		const id = normalizeTweetIdInput(mblogId);
		const tweet = await this.getTweetForMedia(id);
		return this.downloadTweetMedia(tweet, options);
	}
	createMediaHttpClient() {
		const proxy = this.mediaConfig.proxy;
		if (proxy === void 0) return createAxiosMediaHttpClient();
		if (proxy === false) return createAxiosMediaHttpClient({ proxy: () => false });
		if (typeof proxy === "string") return createAxiosMediaHttpClient({ proxyUrl: proxy });
		return createAxiosMediaHttpClient({ proxy: (url) => proxy.getProxy({
			url,
			method: "GET",
			attempt: 1,
			traceId: this.newTraceId()
		}) });
	}
	async getTweetForMedia(mblogId) {
		return new Tweet(await this.request(statusShowSpec, {
			id: normalizeTweetIdInput(mblogId),
			isGetLongText: false
		}));
	}
	async refreshTweet(mblogId) {
		return this.getTweetForMedia(mblogId);
	}
	async writeMediaErrors(store, mblogId, dir, dryRun, result) {
		if (dryRun) return void 0;
		const file = store.resolve(dir, `${sanitizePathSegment(mblogId, "tweet")}-media-errors.json`);
		if (result.failures.length === 0) {
			await store.unlink(file);
			return;
		}
		const payload = {
			schemaVersion: 1,
			mblogId,
			generatedAt: (/* @__PURE__ */ new Date()).toISOString(),
			dir,
			totals: result.totals,
			failures: result.failures.map(errorRecord)
		};
		await store.writeFile(file, JSON.stringify(payload, null, 2));
		return file;
	}
};
//#endregion
//#region src/models/data/Notification.ts
function isRecord$3(value) {
	return !!value && typeof value === "object" && !Array.isArray(value);
}
function text(value) {
	return typeof value === "string" ? value : "";
}
/**
* 归一化评论通知（`/ajax/message/cmt` 的 `data.comments[]`）。
*
* 纯函数；`status`（被评论微博）缺失或不是有效微博时返回 `undefined`，
* 由服务层跳过该条（schema 正常响应里 `status` 必存在）。
*/
function normalizeCommentNotification(raw) {
	const record = isRecord$3(raw) ? raw : {};
	const status = record.status;
	if (!isRecord$3(status) || typeof status.mblogid !== "string") return void 0;
	return {
		comment: normalizeComment(record),
		tweet: normalizeTweet(status)
	};
}
/**
* 归一化点赞通知（`/ajax/message/attitudes` 的 `data.attitudes[]`）。
*
* 纯函数；`status` 缺失时返回 `undefined`。
*/
function normalizeLikeNotification(raw) {
	const record = isRecord$3(raw) ? raw : {};
	const status = record.status;
	if (!isRecord$3(status) || typeof status.mblogid !== "string") return void 0;
	return {
		id: text(record.idStr) || text(record.id),
		createdAt: text(record.created_at),
		attitude: text(record.attitude),
		source: text(record.source),
		user: normalizeTweetUser(record.user),
		tweet: normalizeTweet(status)
	};
}
//#endregion
//#region src/services/endpoints/notifications.ts
const IdSchema$2 = union([string(), number()]);
const CursorSchema$1 = union([number(), string()]);
const NotificationUserSchema = object({
	id: IdSchema$2.optional(),
	idstr: string().optional(),
	screen_name: string().optional(),
	name: string().optional(),
	profile_image_url: string().optional(),
	avatar_hd: string().optional(),
	avatar_large: string().optional(),
	verified: boolean().optional(),
	verified_type: number().optional()
}).loose();
/**
* 消息中心分页参数（`/ajax/message/cmt` 与 `/ajax/message/attitudes` 共用）。
*
* 实测（2026-10-20）：`page=<n>` 与 `max_id=<上一页 data.next_cursor>` 等价；
* `cursor=<id>` 被忽略；到底时 `next_cursor: 0` + 空数组。
*/
const MessageArgsSchema = object({
	max_id: number().optional(),
	page: number().optional()
}).strict();
const MessageCommentsResponseSchema = object({
	ok: number(),
	data: object({
		comments: array(MyCommentItemSchema),
		next_cursor: CursorSchema$1.optional(),
		previous_cursor: CursorSchema$1.optional(),
		total_number: number().optional(),
		hasvisible: boolean().optional(),
		interval: number().optional()
	}).loose()
}).loose();
const AttitudeItemSchema = object({
	id: IdSchema$2.optional(),
	idStr: string().optional(),
	created_at: string().optional(),
	/** 点赞类型（实测 `heart`） */
	attitude: string().optional(),
	attitude_mask: number().optional(),
	attitude_type: number().optional(),
	last_attitude: string().optional(),
	source: string().optional(),
	user: NotificationUserSchema,
	status: MyMBlogItemSchema.optional()
}).loose();
const MessageAttitudesResponseSchema = object({
	ok: number(),
	data: object({
		attitudes: array(AttitudeItemSchema),
		next_cursor: CursorSchema$1.optional(),
		previous_cursor: CursorSchema$1.optional(),
		total_number: number().optional(),
		hasvisible: boolean().optional(),
		interval: number().optional()
	}).loose()
}).loose();
const messageCommentsSpec = defineEndpoint({
	resourceType: "MESSAGE_COMMENTS",
	endpoint: "ajax/message/cmt",
	argsSchema: MessageArgsSchema,
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/message/cmt",
		headers: { referer: "https://weibo.com/" }
	}),
	okPolicy: { mode: "require_ok_1" },
	schema: MessageCommentsResponseSchema
});
const messageAttitudesSpec = defineEndpoint({
	resourceType: "MESSAGE_ATTITUDES",
	endpoint: "ajax/message/attitudes",
	argsSchema: MessageArgsSchema,
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/message/attitudes",
		headers: { referer: "https://weibo.com/" }
	}),
	okPolicy: { mode: "require_ok_1" },
	schema: MessageAttitudesResponseSchema
});
//#endregion
//#region src/services/public/NotificationService.ts
/** `max_id` 归一化：接受正有限数或数字字符串，其余按「未指定」处理。 */
function normalizeMaxId$1(maxId) {
	if (maxId === void 0 || maxId === null) return void 0;
	const parsed = typeof maxId === "number" ? maxId : typeof maxId === "string" && maxId.trim() !== "" ? Number(maxId) : NaN;
	return Number.isFinite(parsed) && parsed > 0 ? parsed : void 0;
}
/** 页码归一化：只接受 >= 1 的有限数；其余按「未指定」处理。 */
function normalizePage$2(page) {
	if (page === void 0 || !Number.isFinite(page)) return void 0;
	const normalized = Math.floor(page);
	return normalized >= 1 ? normalized : void 0;
}
/** 翻页上限归一化：缺省 / 非有限数 = 不限；其余取非负整数。 */
function normalizeMaxPages$1(maxPages) {
	if (maxPages === void 0 || !Number.isFinite(maxPages)) return Number.POSITIVE_INFINITY;
	return Math.max(0, Math.floor(maxPages));
}
/** 游标解析：上游 `next_cursor` 声明为 number | string；非法值按 `0`（到底）处理。 */
function parseCursor$1(value) {
	const parsed = typeof value === "number" ? value : typeof value === "string" && value.trim() !== "" ? Number(value) : NaN;
	return Number.isFinite(parsed) ? parsed : 0;
}
/** `total_number` 实测可能缺失或为异常值；只接受有限的非负数。 */
function parseTotal$1(value) {
	const parsed = typeof value === "number" ? value : typeof value === "string" && value.trim() !== "" ? Number(value) : void 0;
	return parsed !== void 0 && Number.isFinite(parsed) && parsed >= 0 ? parsed : void 0;
}
/** 组装上游参数：`max_id` 优先，其次 `page`，都不给则首屏。 */
function buildArgs(options) {
	const maxId = normalizeMaxId$1(options.maxId);
	if (maxId !== void 0) return { max_id: maxId };
	const page = normalizePage$2(options.page);
	return page !== void 0 ? { page } : {};
}
/**
* 消息中心服务（D10）。
*
* - `comments`：`GET /ajax/message/cmt` —— 别人评论我 / 回复我的通知；
* - `likes`：`GET /ajax/message/attitudes` —— 别人赞我的通知。
*
* 两者都是游标分页：翻页用 `max_id=<上一页 data.next_cursor>`（`page` 等价），
* 到底时 `next_cursor === 0` 且数组为空。服务层同时做「游标不前进 / 整页重复 / maxPages」保护。
*
* 注意：`/ajax/message/count` 与 `/ajax/message/likeNotice` 已失效（200 + HTML 404 页），
* 因此本服务不提供「未读数」能力。
*/
var NotificationService = class extends FetcherService {
	/**
	* @param config SDK 配置（Cookie / 限流 / hooks / telemetry）
	* @param deps 可选依赖覆盖（axios 实例、Auth/RateLimit 服务、hooks），主要用于测试注入
	*/
	constructor(config, deps) {
		super(config, deps);
	}
	/**
	* 获取一页评论通知。
	*
	* @param options 分页选项（`maxId` 优先于 `page`）
	* @returns 归一化通知 + 下一页游标
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async listComments(options = {}) {
		const startAt = Date.now();
		const page = await this.fetchCommentsPage(options);
		await this.emitNormalize("CommentNotification", page.items.length, startAt);
		const result = {
			cursor: page.cursor,
			hasMore: page.cursor !== 0 && page.items.length > 0,
			items: page.items
		};
		if (page.total !== void 0) result.total = page.total;
		return result;
	}
	/**
	* 流式获取评论通知（游标自动翻页 + 跨页按评论 id 去重）。
	*
	* 停止条件（任一命中）：`next_cursor === 0`、空页、游标不前进、整页重复、达到 `maxPages`。
	*
	* @example
	* for await (const notification of sdk.notifications.streamComments({ maxPages: 3 })) {
	*   console.log(notification.tweet.mblogId, notification.comment.text)
	* }
	*/
	async *streamComments(options = {}) {
		yield* this.streamPages({
			source: "comment",
			options,
			fetchPage: (requestOptions) => this.fetchCommentsPage(requestOptions),
			itemId: (item) => item.comment.id,
			getTime: (item) => item.comment.createdAt,
			emit: (count, startAt) => this.emitNormalize("CommentNotification", count, startAt)
		});
	}
	/**
	* 获取一页点赞通知。
	*
	* @param options 分页选项（`maxId` 优先于 `page`）
	* @returns 归一化通知 + 下一页游标
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async listLikes(options = {}) {
		const startAt = Date.now();
		const page = await this.fetchLikesPage(options);
		await this.emitNormalize("LikeNotification", page.items.length, startAt);
		const result = {
			cursor: page.cursor,
			hasMore: page.cursor !== 0 && page.items.length > 0,
			items: page.items
		};
		if (page.total !== void 0) result.total = page.total;
		return result;
	}
	/**
	* 流式获取点赞通知（游标自动翻页 + 跨页按通知 id 去重）。
	*
	* @example
	* for await (const notification of sdk.notifications.streamLikes()) {
	*   console.log(notification.tweet.mblogId, notification.user.name)
	* }
	*/
	async *streamLikes(options = {}) {
		yield* this.streamPages({
			source: "attitude",
			options,
			fetchPage: (requestOptions) => this.fetchLikesPage(requestOptions),
			itemId: (item) => item.id,
			getTime: (item) => item.createdAt,
			emit: (count, startAt) => this.emitNormalize("LikeNotification", count, startAt)
		});
	}
	/**
	* 通用游标流：评论 / 点赞通知只在「原始条目类型」和「去重键」上不同。
	*
	* `yield*` 委托给生成器，避免在两个公开方法里复制分页保护逻辑。
	*/
	async *streamPages(params) {
		const { source, options, fetchPage, itemId, getTime, emit } = params;
		const maxPages = normalizeMaxPages$1(options.maxPages);
		const range = createStreamRange(options, getTime);
		const seen = /* @__PURE__ */ new Set();
		let cursor = normalizeMaxId$1(options.maxId);
		let pageNo = normalizePage$2(options.page) ?? 1;
		let pagesFetched = 0;
		let processed = 0;
		let total;
		while (pagesFetched < maxPages) {
			const requestOptions = cursor !== void 0 ? { maxId: cursor } : options.page !== void 0 ? { page: pageNo } : {};
			const startAt = Date.now();
			const page = await fetchPage(requestOptions);
			pagesFetched += 1;
			if (page.rawCount === 0) break;
			const fresh = page.items.filter((item) => {
				const id = itemId(item);
				if (!id) return true;
				if (seen.has(id)) return false;
				seen.add(id);
				return true;
			});
			if (fresh.length === 0) break;
			for (const item of fresh) {
				const decision = range.decide(item);
				if (decision === "stop") break;
				if (decision === "skip") continue;
				processed += 1;
				yield item;
			}
			await emit(fresh.length, startAt);
			if (page.total !== void 0) total = page.total;
			const progress = {
				source,
				cursor: page.cursor,
				page: pageNo,
				processed,
				pageSize: page.items.length
			};
			if (total !== void 0) progress.total = total;
			try {
				await options.onProgress?.(progress);
			} catch {}
			if (range.stopped) break;
			if (page.cursor === 0) break;
			if (cursor !== void 0 && page.cursor === cursor) break;
			cursor = page.cursor;
			pageNo += 1;
		}
	}
	async fetchCommentsPage(options) {
		const raw = await this.request(messageCommentsSpec, buildArgs(options));
		const seen = /* @__PURE__ */ new Set();
		const items = [];
		for (const item of raw.data.comments) {
			const normalized = normalizeCommentNotification(item);
			if (!normalized) continue;
			const id = normalized.comment.id;
			if (id) {
				if (seen.has(id)) continue;
				seen.add(id);
			}
			items.push(normalized);
		}
		return {
			items,
			cursor: parseCursor$1(raw.data.next_cursor),
			total: parseTotal$1(raw.data.total_number),
			rawCount: raw.data.comments.length
		};
	}
	async fetchLikesPage(options) {
		const raw = await this.request(messageAttitudesSpec, buildArgs(options));
		const seen = /* @__PURE__ */ new Set();
		const items = [];
		for (const item of raw.data.attitudes) {
			const normalized = normalizeLikeNotification(item);
			if (!normalized) continue;
			if (normalized.id) {
				if (seen.has(normalized.id)) continue;
				seen.add(normalized.id);
			}
			items.push(normalized);
		}
		return {
			items,
			cursor: parseCursor$1(raw.data.next_cursor),
			total: parseTotal$1(raw.data.total_number),
			rawCount: raw.data.attitudes.length
		};
	}
	async emitNormalize(model, count, startAt) {
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: this.newTraceId(),
			model,
			count,
			duration_ms: Date.now() - startAt
		});
	}
};
//#endregion
//#region src/services/endpoints/search.ts
/**
* 搜索 API 使用 m.weibo.cn（移动端 API），而非 weibo.com。
*
* containerid 编码格式：`100103type={type}&q={query}&t=`
* - type=3 → 用户搜索
* - type=1 → 微博搜索
*
* 鉴权：两个 spec 保持默认 `auth: 'cookie'`。G5（guest 搜索）经产品决定**暂缓**：
* 访客身份下 m 站搜索不稳定，需产品确认后再改为 `guest`，避免静默降级。
*/
const SearchArgsSchema = object({
	q: string(),
	page: number().optional()
}).strict();
function buildContainerId(type, query) {
	return `100103type=${type}&q=${encodeURIComponent(query)}&t=`;
}
const SearchUserCardSchema = object({
	id: number(),
	idstr: string().optional(),
	screen_name: string(),
	profile_image_url: string().optional(),
	avatar_hd: string().optional(),
	avatar_large: string().optional(),
	verified: boolean().optional(),
	verified_type: number().optional(),
	followers_count: union([number(), string()]).optional(),
	description: string().optional(),
	gender: string().optional()
}).loose();
const SearchUsersResponseSchema = object({
	ok: number(),
	data: object({
		cards: array(object({
			card_type: number().optional(),
			card_group: array(object({ user: SearchUserCardSchema.optional() }).loose()).optional()
		}).loose()),
		cardlistInfo: object({
			page: number().nullable().optional(),
			total: number().optional(),
			containerid: string().optional()
		}).loose().optional()
	}).loose()
}).loose();
const SearchTweetsResponseSchema = object({
	ok: number(),
	data: object({
		cards: array(object({
			card_type: number().optional(),
			mblog: record(string(), unknown()).optional(),
			card_group: array(unknown()).optional()
		}).loose()),
		cardlistInfo: object({
			page: number().nullable().optional(),
			total: number().optional()
		}).loose().optional()
	}).loose()
}).loose();
const searchUsersSpec = defineEndpoint({
	resourceType: "SEARCH_USERS",
	endpoint: "api/container/getIndex",
	argsSchema: SearchArgsSchema,
	buildResource: ({ q, page }) => ({
		method: "GET",
		url: `https://m.weibo.cn/api/container/getIndex?containerid=${encodeURIComponent(buildContainerId(3, q))}&page_type=searchall${page ? `&page=${page}` : ""}`,
		headers: { referer: `https://m.weibo.cn/search?containerid=${encodeURIComponent(buildContainerId(1, q))}` }
	}),
	okPolicy: { mode: "require_ok_1" },
	schema: SearchUsersResponseSchema
});
const searchTweetsSpec = defineEndpoint({
	resourceType: "SEARCH_TWEETS",
	endpoint: "api/container/getIndex",
	argsSchema: SearchArgsSchema,
	buildResource: ({ q, page }) => ({
		method: "GET",
		url: `https://m.weibo.cn/api/container/getIndex?containerid=${encodeURIComponent(buildContainerId(1, q))}&page_type=searchall${page ? `&page=${page}` : ""}`,
		headers: { referer: `https://m.weibo.cn/search?containerid=${encodeURIComponent(buildContainerId(1, q))}` }
	}),
	okPolicy: { mode: "require_ok_1" },
	schema: SearchTweetsResponseSchema
});
//#endregion
//#region src/services/public/SearchService.ts
function isRecord$2(value) {
	return !!value && typeof value === "object" && !Array.isArray(value);
}
function pageOf(page) {
	return page !== void 0 && Number.isFinite(page) ? Math.max(1, Math.floor(page)) : 1;
}
function collectUsers(raw) {
	const users = [];
	const seen = /* @__PURE__ */ new Set();
	for (const card of raw.data.cards) for (const group of card.card_group ?? []) {
		if (!group.user) continue;
		const user = normalizeUserBrief(group.user);
		if (user.id === "" || seen.has(user.id)) continue;
		seen.add(user.id);
		users.push(user);
	}
	return users;
}
function collectTweets(raw) {
	const tweets = [];
	const seen = /* @__PURE__ */ new Set();
	const push = (mblog) => {
		const record = { ...mblog };
		if (typeof record.mblogid !== "string" || record.mblogid === "") {
			const id = typeof record.mid === "string" || typeof record.mid === "number" ? String(record.mid) : typeof record.id === "string" || typeof record.id === "number" ? String(record.id) : void 0;
			if (id === void 0) return;
			const mblogid = midToMblogId(id);
			if (mblogid === "") return;
			record.mblogid = mblogid;
		}
		const tweet = new Tweet(record);
		if (seen.has(tweet.mblogId)) return;
		seen.add(tweet.mblogId);
		tweets.push(tweet);
	};
	for (const card of raw.data.cards) {
		if (card.mblog) push(card.mblog);
		for (const group of card.card_group ?? []) if (isRecord$2(group) && isRecord$2(group.mblog)) push(group.mblog);
	}
	return tweets;
}
/**
* 搜索领域服务（用户 / 微博）。
*
* ⚠️ 当前为 **known-issue**：微博已移除公开 JSON 搜索 API，两个方法对真实调用都会失败
* （详见各方法注释与 `docs/planning/backlog.md`），保留接口仅为契约稳定与 fixture 回放能力。
*/
var SearchService = class extends FetcherService {
	/**
	* @param config SDK 配置（Cookie / 限流 / hooks / telemetry）
	* @param deps 可选依赖覆盖（axios 实例、Auth/RateLimit 服务、hooks），主要用于测试注入
	*/
	constructor(config, deps) {
		super(config, deps);
	}
	/**
	* 拉取用户搜索原始响应（低层数据源，公开使用请走 `searchUsers`）
	*
	* ⚠️ 上游接口已失效（2026-08 实测）：m.weibo.cn wap 需独立登录态（weibo.com cookie 不适用），
	* 且微博已移除公开 JSON 搜索 API。本方法当前对真实调用通常抛错，属 known-issue。
	*/
	async fetchRawSearchUsers(query, page) {
		const args = { q: query };
		if (typeof page === "number") args.page = page;
		return await this.request(searchUsersSpec, args);
	}
	/**
	* 拉取微博搜索原始响应（低层数据源，公开使用请走 `searchTweets`）
	*
	* ⚠️ 失效状态同 `fetchRawSearchUsers`（known-issue，见 backlog）。
	*/
	async fetchRawSearchTweets(query, page) {
		const args = { q: query };
		if (typeof page === "number") args.page = page;
		return await this.request(searchTweetsSpec, args);
	}
	/**
	* 搜索用户（归一化）
	*
	* ⚠️ **上游接口已失效（2026-08 实测）**：m.weibo.cn wap 需独立登录态（weibo.com cookie 不适用），
	* 且微博已移除公开 JSON 搜索 API。本方法当前对真实调用会抛 `UnexpectedAPIResponseError`。
	*
	* @param query 搜索关键词
	* @param page 分页（从 1 开始）
	* @returns 归一化用户 + 总数 + 下一页判断（fixture 回放可用；真实调用通常抛错）
	*/
	async searchUsers(query, page) {
		const raw = await this.fetchRawSearchUsers(query, page);
		const users = collectUsers(raw);
		const current = pageOf(page);
		const total = raw.data.cardlistInfo?.total;
		const result = {
			users,
			page: current,
			hasMore: users.length > 0 && (total === void 0 || current * users.length < total)
		};
		if (total !== void 0) result.total = total;
		return result;
	}
	/**
	* 搜索微博（归一化）
	*
	* ⚠️ 失效状态同 `searchUsers`（known-issue，见 backlog）。
	*
	* @param query 搜索关键词
	* @param page 分页（从 1 开始）
	* @returns 归一化微博 + 总数 + 下一页判断（fixture 回放可用；真实调用通常抛错）
	*/
	async searchTweets(query, page) {
		const raw = await this.fetchRawSearchTweets(query, page);
		const tweets = collectTweets(raw);
		const current = pageOf(page);
		const total = raw.data.cardlistInfo?.total;
		const result = {
			tweets,
			page: current,
			hasMore: tweets.length > 0 && (total === void 0 || current * tweets.length < total)
		};
		if (total !== void 0) result.total = total;
		return result;
	}
};
//#endregion
//#region src/models/data/SuperTopic.ts
function isRecord$1(value) {
	return !!value && typeof value === "object" && !Array.isArray(value);
}
function getString(value) {
	if (typeof value === "string" && value.length > 0) return value;
	if (typeof value === "number" && Number.isFinite(value)) return String(value);
}
/**
* 归一化超话分类（`/ajax/stopic/cates` 的 `data[]`）。
*/
function normalizeSuperTopicCategory(raw) {
	const record = isRecord$1(raw) ? raw : {};
	const id = typeof record.id === "number" ? record.id : Number(record.id);
	const name = getString(record.name);
	if (!Number.isFinite(id) || id < 0 || !name) return void 0;
	return {
		id,
		name
	};
}
/**
* 归一化超话条目（`/ajax/stopic/list` 的 `data[]`）。
*
* `page_id` 缺失的条目跳过（无法回跳超话页）。
*/
function normalizeSuperTopic(raw) {
	const record = isRecord$1(raw) ? raw : {};
	const pageId = getString(record.page_id);
	const title = getString(record.title);
	if (!pageId || !title) return void 0;
	const topic = {
		pageId,
		title,
		isCircle: record.is_circle === 1
	};
	const description = getString(record.description);
	if (description) topic.description = description;
	const coverUrl = getString(record.image);
	if (coverUrl) topic.coverUrl = coverUrl;
	const icon = getString(record.icon);
	if (icon) topic.icon = icon;
	return topic;
}
//#endregion
//#region src/services/endpoints/topic.ts
/**
* 超话分类（D7）：`GET /ajax/stopic/cates`
*
* 真实响应（`tests/fixtures/raw/stopic_cates.json`）：
* `{ ok: 1, code: 1, data: [{ id, name }] }`，共 19 个分类；
* `sort_id` 取这里返回的 `id`（如「最近使用」= 123333）。
*/
const STopicCatesArgsSchema = object({}).strict();
const STopicCategorySchema = object({
	id: number(),
	name: string()
}).loose();
const stopicCatesSpec = defineEndpoint({
	resourceType: "STOPIC_CATES",
	endpoint: "ajax/stopic/cates",
	argsSchema: STopicCatesArgsSchema,
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/stopic/cates",
		headers: { referer: "https://weibo.com/" }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		code: number().optional(),
		data: array(STopicCategorySchema)
	}).loose()
});
/**
* 超话列表 / 搜索（D7）：`GET /ajax/stopic/list?sort_id=&keyword=&page=`
*
* 真实响应（`tests/fixtures/raw/stopic_list_p1.json` / `stopic_list_search.json`）：
* - `data` 是超话数组，`count` 是**总页数**（30 条/页），`page` 从 1 开始；
* - 分类浏览：`sort_id=<cates id>` + `keyword=`；
* - 关键词搜索：`sort_id=0` + `keyword=<关键词>`；
* - 失败时返回 `{ errno, errmsg, errcode }`（无 `ok`），仍按 `ok` 校验兜底为业务错误。
*/
const STopicListArgsSchema = object({
	sort_id: number().optional(),
	keyword: string().optional(),
	page: number().optional()
}).strict();
const STopicItemSchema = object({
	page_id: string().optional(),
	title: string().optional(),
	description: string().optional(),
	image: string().optional(),
	icon: string().optional(),
	is_circle: number().optional(),
	ori_rank: number().optional()
}).loose();
const stopicListSpec = defineEndpoint({
	resourceType: "STOPIC_LIST",
	endpoint: "ajax/stopic/list",
	argsSchema: STopicListArgsSchema,
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/stopic/list",
		headers: { referer: "https://weibo.com/" }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		code: number().optional(),
		count: number().optional(),
		since_id: union([string(), number()]).optional(),
		data: array(STopicItemSchema)
	}).loose()
});
//#endregion
//#region src/services/public/TopicService.ts
/** 页码归一化：只接受 >= 1 的有限数；其余按第一页处理。 */
function normalizePage$1(page) {
	if (page === void 0 || !Number.isFinite(page)) return 1;
	return Math.max(1, Math.floor(page));
}
/**
* 超话服务（D7）：分类列表、超话列表 / 关键词搜索。
*
* 端点均来自网页端 bundle 的真实调用点：
* - `GET /ajax/stopic/cates` → 分类；
* - `GET /ajax/stopic/list?sort_id=&keyword=&page=` → 分类浏览 / 搜索（`count` 是总页数）。
*/
var TopicService = class extends FetcherService {
	/**
	* @param config SDK 配置（Cookie / 限流 / hooks / telemetry）
	* @param deps 可选依赖覆盖（axios 实例、Auth/RateLimit 服务、hooks），主要用于测试注入
	*/
	constructor(config, deps) {
		super(config, deps);
	}
	/**
	* 获取超话分类（`/ajax/stopic/cates`）。
	*
	* @returns 分类列表（`id` 可直接作为 `list({ sortId })`）
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async cates() {
		const startAt = Date.now();
		const categories = (await this.request(stopicCatesSpec, {})).data.map(normalizeSuperTopicCategory).filter((category) => category !== void 0);
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: this.newTraceId(),
			model: "SuperTopicCategory",
			count: categories.length,
			duration_ms: Date.now() - startAt
		});
		return categories;
	}
	/**
	* 获取一页超话列表 / 搜索结果。
	*
	* @param options 列表选项
	* @param options.sortId 分类 id（`cates()` 返回）
	* @param options.keyword 关键词（非空时按搜索）
	* @param options.page 页码（从 1 开始）
	* @returns 归一化超话 + 下一页页码
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async list(options = {}) {
		const page = normalizePage$1(options.page);
		const keyword = options.keyword?.trim();
		const args = { page };
		if (keyword) {
			args.sort_id = options.sortId ?? 0;
			args.keyword = keyword;
		} else if (options.sortId !== void 0) {
			args.sort_id = options.sortId;
			args.keyword = "";
		}
		const startAt = Date.now();
		const raw = await this.request(stopicListSpec, args);
		const seen = /* @__PURE__ */ new Set();
		const topics = [];
		for (const item of raw.data) {
			const topic = normalizeSuperTopic(item);
			if (!topic || seen.has(topic.pageId)) continue;
			seen.add(topic.pageId);
			topics.push(topic);
		}
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: this.newTraceId(),
			model: "SuperTopic",
			count: topics.length,
			duration_ms: Date.now() - startAt
		});
		const result = {
			page: page + 1,
			hasMore: topics.length > 0 && (raw.count === void 0 || page < raw.count),
			topics
		};
		if (raw.count !== void 0) result.totalPages = raw.count;
		return result;
	}
	/**
	* 流式遍历超话列表 / 搜索结果（page 游标 + 跨页按 pageId 去重）。
	*
	* 停止条件（任一命中）：空页、整页重复、达到上游 `count` 页数、`maxPages`。
	*
	* @example
	* for await (const topic of sdk.topics.stream({ keyword: '游戏' })) {
	*   console.log(topic.pageId, topic.title)
	* }
	*/
	async *stream(options = {}) {
		yield* paginate(async (cursor) => {
			const page = normalizePage$1(cursor);
			const result = await this.list({
				sortId: options.sortId,
				keyword: options.keyword,
				page
			});
			const out = {
				items: result.topics,
				hasMore: result.hasMore
			};
			if (result.hasMore) out.next = page + 1;
			return out;
		}, {
			initialCursor: normalizePage$1(options.page),
			maxPages: normalizeMaxPages$4(options.maxPages),
			maxItems: options.maxItems,
			getKey: (topic) => topic.pageId,
			onProgress: options.onProgress
		});
	}
};
//#endregion
//#region src/models/data/Trend.ts
function isRecord(value) {
	return !!value && typeof value === "object" && !Array.isArray(value);
}
function firstText(...values) {
	for (const value of values) {
		if (typeof value === "string" && value.trim() !== "") return value;
		if (typeof value === "number" && Number.isFinite(value)) return String(value);
	}
}
/**
* 归一化热搜 / 话题 / 文娱榜条目（`bandUnified` 的 `data.realtime[]`）。
*
* 纯函数；`word` 为空的条目返回 `undefined`（无法展示，也无法作为稳定标识）。
*/
function normalizeTrendItem(raw) {
	if (!isRecord(raw)) return void 0;
	const word = firstText(raw.word);
	if (!word) return void 0;
	const item = { word };
	if (typeof raw.realpos === "number" && Number.isFinite(raw.realpos)) item.realpos = raw.realpos;
	if (typeof raw.rank === "number" && Number.isFinite(raw.rank)) item.rank = raw.rank;
	if (typeof raw.num === "number" && Number.isFinite(raw.num)) item.heat = raw.num;
	const category = firstText(raw.category);
	if (category) item.category = category;
	const label = firstText(raw.label_name);
	if (label) item.label = label;
	const icon = firstText(raw.icon_desc);
	if (icon) item.icon = icon;
	if (typeof raw.flag === "number" && Number.isFinite(raw.flag)) item.flag = raw.flag;
	const schemeUrl = firstText(raw.word_scheme);
	if (schemeUrl) item.schemeUrl = schemeUrl;
	return item;
}
//#endregion
//#region src/services/endpoints/side.ts
const BandUnifiedArgsSchema = object({ type: string() }).strict();
const BandItemSchema = object({
	word: string(),
	num: number().optional(),
	category: string().optional(),
	label_name: string().optional(),
	icon_desc: string().optional(),
	flag: number().optional(),
	word_scheme: string().optional(),
	realpos: number().optional(),
	rank: number().optional()
}).loose();
const bandUnifiedSpec = defineEndpoint({
	resourceType: "SIDE_BANDUNIFIED",
	endpoint: "ajax/side/bandUnified",
	argsSchema: BandUnifiedArgsSchema,
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/side/bandUnified",
		headers: { referer: "https://weibo.com/" }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		data: object({
			realtime: array(BandItemSchema).optional(),
			hotgovs: array(unknown()).optional(),
			hotgov: record(string(), unknown()).optional()
		}).loose()
	}).loose()
});
//#endregion
//#region src/services/public/TrendsService.ts
/**
* 热搜领域服务。
*
* 只读上游 `ajax/side/bandUnified`，按 `type` 取不同榜单（热搜 / 话题 / 文娱），
* `hotBand` 返回归一化条目；完整上游响应走 `fetchRawBand`。
*/
var TrendsService = class extends FetcherService {
	/**
	* @param config SDK 配置（Cookie / 限流 / hooks / telemetry）
	* @param deps 可选依赖覆盖（axios 实例、Auth/RateLimit 服务、hooks），主要用于测试注入
	*/
	constructor(config, deps) {
		super(config, deps);
	}
	/**
	* 获取榜单原始响应（低层数据源，公开使用请走 `hotBand`）
	*
	* `GET https://weibo.com/ajax/side/bandUnified?type=hot`
	*/
	async fetchRawBand(type = "hot") {
		return await this.request(bandUnifiedSpec, { type });
	}
	/**
	* 获取热搜榜单（归一化）
	*
	* @param type 榜单类型：hot（热搜）、topic（话题）、entertainment（文娱）；默认 `hot`
	* @returns 归一化榜单条目（`word` 为空的条目已跳过）
	*/
	async hotBand(type = "hot") {
		const raw = await this.fetchRawBand(type);
		const items = [];
		for (const item of raw.data.realtime ?? []) {
			const normalized = normalizeTrendItem(item);
			if (normalized) items.push(normalized);
		}
		return items;
	}
};
//#endregion
//#region src/services/endpoints/likers.ts
const IdSchema$1 = union([string(), number()]);
/**
* 点赞者条目里的用户。
*
* 真实样本来自 `m.weibo.cn/api/attitudes/show`（见 `likers_p1.json`）：
* 用户字段与网页端基本同构，但部分计数以字符串下发（`followers_count: "300"`），
* 这里只声明归一化实际读取的字段，其余 passthrough。
*/
const LikerUserSchema = object({
	id: IdSchema$1.optional(),
	idstr: string().optional(),
	screen_name: string().optional(),
	name: string().optional(),
	profile_image_url: string().optional(),
	avatar_hd: string().optional(),
	avatar_large: string().optional(),
	verified: boolean().optional(),
	verified_type: number().optional()
}).loose();
const LikerItemSchema = object({
	id: IdSchema$1.optional(),
	created_at: string().optional(),
	source: string().optional(),
	user: LikerUserSchema
}).loose();
const LikersArgsSchema = object({
	/** 微博 mid（数字 id 字符串，不是字母 mblogid） */
	id: union([string(), number()]),
	page: number().optional()
}).strict();
/**
* m 站空结果文案。
*
* 2026-10-23 实测：微博还没有人点赞时返回 `{ ok: 0, msg: '还没有人赞过' }`，
* 且**不带 `data` 字段**。这是正常空页，不应报 `API_NOT_OK`。
*/
const EMPTY_RESULT_MESSAGES = /* @__PURE__ */ new Set([
	"还没有人赞过",
	"暂无数据",
	"这里还没有内容"
]);
function isEmptyLikersPage(raw) {
	if (raw === null || typeof raw !== "object" || Array.isArray(raw)) return false;
	const record = raw;
	return record.ok === 0 && typeof record.msg === "string" && EMPTY_RESULT_MESSAGES.has(record.msg);
}
/**
* 微博点赞者列表（D8）。
*
* **端点漂移（2026-10-20 实测）**：网页端 `weibo.com/ajax/statuses/likeShow?id=<mid>&page=<n>`
* 仍识别微博并返回正确的 `total_number`，但 `data` 恒为 `[]`（疑似隐私/风控门控）；
* `m.weibo.cn/api/attitudes/show?id=<mid>&page=<n>` 可正常返回点赞用户。
* 因此 SDK 采用 m 站端点，字段结构与网页端一致（`data.data[]` / `total_number`）。
*
* 分页为 page 型（1 基）；越界页返回 `data: null`（仍 `ok: 1`），服务层按空页处理。
*/
const likersSpec = defineEndpoint({
	resourceType: "TWEET_LIKERS",
	endpoint: "api/attitudes/show",
	argsSchema: LikersArgsSchema,
	buildResource: ({ id }) => ({
		method: "GET",
		url: "https://m.weibo.cn/api/attitudes/show",
		headers: { referer: `https://m.weibo.cn/status/${id}` }
	}),
	auth: "guest",
	okPolicy: {
		mode: "require_ok_1",
		isEmptyResult: ({ raw }) => isEmptyLikersPage(raw)
	},
	schema: object({
		ok: number(),
		msg: string().optional(),
		/** 空结果响应不带 `data`；正常页 / 越界页才有。 */
		data: object({
			/** 当前请求页码（上游回显；仅用于诊断） */
			max: union([number(), string()]).optional(),
			total_number: number().optional(),
			/** 越界页为 null；正常页为数组 */
			data: array(LikerItemSchema).nullable().optional()
		}).loose().optional()
	}).loose()
});
//#endregion
//#region src/services/public/tweet/comments.ts
/**
* 评论 / 楼中楼共用的分页循环。
*
* `max_id` 游标 + 按评论 id 去重；停止条件：空页、整页重复、游标缺失 / 为 0 / 不前进、`maxPages`。
* 不能用 `total_number` 判断结束（顶层评论的 total 包含楼中楼 / 不可见评论）。
*/
async function* streamCommentPagesFrom(mblogId, options, fetchPage) {
	const maxPages = normalizeMaxPages$4(options.maxPages);
	const range = createStreamRange(options);
	const seen = /* @__PURE__ */ new Set();
	let cursor = options.maxId;
	let page = 1;
	let pages = 0;
	let processed = 0;
	while (pages < maxPages) {
		const raw = await fetchPage(cursor);
		pages += 1;
		const items = raw.data ?? [];
		if (items.length === 0) break;
		const fresh = [];
		for (const item of items) {
			const comment = normalizeComment(item);
			if (comment.id) {
				if (seen.has(comment.id)) continue;
				seen.add(comment.id);
			}
			fresh.push(comment);
		}
		if (fresh.length === 0) break;
		for (const comment of fresh) {
			const decision = range.decide(comment);
			if (decision === "stop") break;
			if (decision === "skip") continue;
			processed += 1;
			yield comment;
		}
		const progress = {
			mblogId,
			page,
			processed,
			pageSize: items.length,
			total: raw.total_number
		};
		try {
			await options.onProgress?.(progress);
		} catch {}
		if (range.stopped) break;
		const next = typeof raw.max_id === "number" && raw.max_id > 0 ? raw.max_id : void 0;
		if (next === void 0 || next === cursor) break;
		cursor = next;
		page += 1;
	}
}
//#endregion
//#region src/types/domain/ITweetContext.ts
/**
* Agent 视角的单条微博上下文（`weibo.tweet-context/v1`）。
*
* 与 `ITweet` 的关系：
* - `ITweet` 是存档终局契约（v1 冻结，只增不改），忠实保留微博记录；
* - `ITweetContext` 是**确定性投影**，回答「AI 理解这条微博需要哪些上下文」：
*   谁说的、什么时候、作者本人说了什么、配了什么、和谁有关、别人怎么反应、哪些是未知。
*
* 该结构不调用任何 LLM，也不做总结；OCR / 视觉描述 / 视频转写由调用方回填到
* `TweetContextMedia` 的可选槽位。
*/
const TWEET_CONTEXT_SCHEMA = "weibo.tweet-context/v1";
//#endregion
//#region src/models/view/TweetContext.ts
const MONTHS = {
	Jan: "01",
	Feb: "02",
	Mar: "03",
	Apr: "04",
	May: "05",
	Jun: "06",
	Jul: "07",
	Aug: "08",
	Sep: "09",
	Oct: "10",
	Nov: "11",
	Dec: "12"
};
const VISIBILITY = {
	[0]: "public",
	[1]: "private",
	[2]: "friends",
	[3]: "followers",
	[4]: "group"
};
const MEDIA_TYPE = {
	["pic"]: "pic",
	["gif"]: "gif",
	["livephoto"]: "livephoto",
	["video"]: "video",
	["unknown"]: "unknown"
};
const ZERO_WIDTH = /[\u200B-\u200D\uFEFF]/g;
const TCN_RE = /https?:\/\/t\.cn\/[A-Za-z0-9]+/g;
/**
* 微博时间格式 → UTC ISO + 带偏移本地时间。
*
* 微博网页 / m 站的 `created_at` 常见两种形态：
* - `Tue Oct 20 15:40:07 +0800 2026`（空格分隔，年份在最后）
* - ISO `2026-10-20T15:40:07+08:00`
*
* 解析失败时原样返回，不猜测时区。
*/
function normalizeTweetDate(value) {
	const raw = value.trim();
	const weibo = raw.match(/^[a-z]{3} ([a-z]{3}) (\d{1,2}) (\d{2}):(\d{2}):(\d{2}) ([+-])(\d{2})(\d{2}) (\d{4})$/i);
	if (weibo) {
		const [, mon, day, hh, mm, ss, sign, offH, offM, year] = weibo;
		const month = MONTHS[mon];
		if (month) {
			const local = `${year}-${month}-${String(day).padStart(2, "0")}T${hh}:${mm}:${ss}${sign}${offH}:${offM}`;
			const parsed = new Date(local);
			if (!Number.isNaN(parsed.getTime())) return {
				publishedAt: parsed.toISOString(),
				publishedAtLocal: local
			};
		}
	}
	const parsed = new Date(raw);
	if (!Number.isNaN(parsed.getTime())) return /(?:Z|[+-]\d{2}:\d{2})$/.test(raw) ? {
		publishedAt: parsed.toISOString(),
		publishedAtLocal: raw
	} : { publishedAt: parsed.toISOString() };
	return { publishedAt: raw };
}
/** 清理正文：去零宽字符、HTML 实体、行尾空格与多余空行。 */
function cleanTweetText(value) {
	return value.replace(ZERO_WIDTH, "").replace(/<br\s*\/?>/gi, "\n").replace(/<[^>]*>/g, "").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, "\"").replace(/&#39;/g, "'").replace(/&nbsp;/g, " ").replace(/[ \t]+\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
}
function truncate(value, maxChars) {
	if (!maxChars || maxChars <= 0 || value.length <= maxChars) return {
		text: value,
		truncated: false
	};
	return {
		text: `${value.slice(0, maxChars)}…`,
		truncated: true
	};
}
function booleanFlag(raw, ...keys) {
	for (const key of keys) {
		const value = raw[key];
		if (typeof value === "boolean") return value;
	}
}
/** 追加一条 unknowns / hints，已存在则跳过（同一附件出现两次时不重复说同一句话）。 */
function pushUnique(list, message) {
	if (!list.includes(message)) list.push(message);
}
function toRecord(value) {
	return value !== null && typeof value === "object" && !Array.isArray(value) ? value : {};
}
function authorFromUser(tweet, author) {
	if (author) return author;
	return {
		id: tweet.user.id,
		name: tweet.user.name,
		verified: tweet.user.verified,
		verifiedType: tweet.user.verifiedType
	};
}
function collectMentions(tweet, ownText) {
	const out = [];
	for (const user of tweet.atUsers ?? []) if (user.name && ownText.includes(`@${user.name}`) && !out.includes(user.name)) out.push(user.name);
	return out;
}
function collectLinks(tweet, ownText, unknowns) {
	const out = [];
	const shortUrls = /* @__PURE__ */ new Set();
	for (const card of tweet.linkCards ?? []) {
		if (!card.url) continue;
		if (card.shortUrl) shortUrls.add(card.shortUrl);
		if (card.shortUrl && !ownText.includes(card.shortUrl)) continue;
		out.push({
			title: card.title,
			url: card.url
		});
	}
	const unresolved = ownText.match(TCN_RE)?.filter((url) => !shortUrls.has(url)) ?? [];
	if (unresolved.length > 0) unknowns.push(`正文有 ${unresolved.length} 个未解析的 t.cn 短链`);
	return out;
}
function textReferencesImages(text) {
	return /图\s*[1-9一二三四五六七八九]|左图|右图|上图|下图|配图/.test(text);
}
function mediaType(type) {
	return MEDIA_TYPE[type] ?? "unknown";
}
function mediaHints(media) {
	const hints = [];
	const ratio = media.height > 0 ? media.width / media.height : 0;
	if (ratio > 0 && ratio < .45) hints.push("tall_image:likely_long_screenshot");
	if (media.type === "video") hints.push("video:needs_transcript");
	if (media.type === "gif" || media.type === "livephoto") hints.push("animated:static_cover_only");
	return hints;
}
function buildMedia(media, owner, maxMedia, unknowns) {
	const limited = maxMedia && maxMedia > 0 ? media.slice(0, maxMedia) : media;
	if (limited.length < media.length) unknowns.push(`媒体只列出了前 ${limited.length} 个（共 ${media.length} 个）`);
	return limited.map((item, index) => {
		const out = {
			index: index + 1,
			mediaId: item.id,
			owner,
			type: mediaType(item.type),
			url: item.videoUrl ?? item.imageUrl,
			width: item.width,
			height: item.height,
			aspectRatio: item.height > 0 ? Number((item.width / item.height).toFixed(2)) : 0,
			temporary: true,
			hints: mediaHints(item)
		};
		if (item.videoUrl && item.imageUrl) out.coverUrl = item.imageUrl;
		if (item.duration !== void 0) out.duration = item.duration;
		return out;
	});
}
function buildComments(comments, tweet, maxChars, unknowns) {
	const out = comments.map((comment) => {
		const item = {
			author: comment.user.name,
			text: truncate(cleanTweetText(comment.text), maxChars).text,
			likes: comment.likes
		};
		if (comment.user.id) item.userId = comment.user.id;
		if (comment.totalReplies !== void 0) item.replies = comment.totalReplies;
		if (comment.user.id === tweet.user.id) item.isAuthor = true;
		return item;
	});
	if (out.length > 0) unknowns.push(`评论只抽样了 ${out.length} 条，不代表整体舆论`);
	return out;
}
/**
* 把 `ITweet.attachments` 投影为 Agent 视角的最小字段集（纯函数，不发请求）。
*
* 与 `media` / `links` 一致：能确定性展开的就展开（投票选项、直播状态），
* 展开不了的写进 `unknowns`；同一句话只写一次（去重），保持 `attachments` 顺序不变。
*/
function buildAttachments(attachments, unknowns, hints) {
	const out = [];
	for (const attachment of attachments) {
		const item = {
			kind: attachment.kind,
			title: attachment.title,
			url: attachment.url
		};
		switch (attachment.kind) {
			case "article":
				if (attachment.summary) item.summary = attachment.summary;
				if (attachment.author) item.author = attachment.author;
				if (attachment.isPaid !== void 0) {
					item.isPaid = attachment.isPaid;
					if (attachment.isPaid) pushUnique(unknowns, "付费文章，正文可能不完整");
				}
				pushUnique(unknowns, "文章正文未抓取（只有元数据）");
				break;
			case "vote":
				item.multiSelect = attachment.multiSelect;
				if (attachment.totalVotes !== void 0) item.totalVotes = attachment.totalVotes;
				if (attachment.expiresAt !== void 0) item.expiresAt = attachment.expiresAt;
				if (attachment.options.length > 0) item.options = attachment.options.map((option) => {
					const projected = { text: option.text };
					if (option.votes !== void 0) projected.votes = option.votes;
					if (option.ratio !== void 0) projected.ratio = option.ratio;
					if (option.selected !== void 0) projected.selected = option.selected;
					return projected;
				});
				pushUnique(hints, "投票票数是抓取时快照，不代表实时");
				break;
			case "live":
				if (attachment.status !== void 0) {
					item.liveStatus = attachment.status;
					pushUnique(unknowns, "直播状态码语义未确认");
				}
				if (attachment.startedAt !== void 0) item.startedAt = attachment.startedAt;
				if (attachment.viewerCount !== void 0) item.viewerCount = attachment.viewerCount;
				if (attachment.streamUrl) item.streamUrl = attachment.streamUrl;
				if (attachment.replayUrl) item.replayUrl = attachment.replayUrl;
				pushUnique(hints, "直播流/回放地址是临时地址，需要及时处理");
				break;
			case "lottery": pushUnique(unknowns, "抽奖详情未抓取（只有链接）");
		}
		out.push(item);
	}
	return out;
}
/**
* 把 `ITweet` 投影为 Agent 视角的 `ITweetContext`（纯函数）。
*
* 语义保证：
* - `post.text` 只包含当前作者本人的发言（转发时取 `repostChain[0]`）；
* - `mentions` 只包含当前作者正文里的 @；
* - `media[]` 只包含当前微博自己的媒体，原微博媒体在 `quoted.media[]`；
* - 无法确定的信息写入 `unknowns`，可推导的确定性提示写入 `hints`。
*/
function buildTweetContext(tweet, options = {}) {
	const depth = options.depth ?? 0;
	const relation = options.mediaRelation ?? (depth === 0 ? "self" : "quoted");
	const maxChars = options.maxChars;
	const unknowns = [];
	const hints = [];
	const raw = toRecord(options.raw);
	const chain = tweet.repostChain;
	const ownTextRaw = chain && chain.length > 0 ? chain[0]?.text ?? "" : tweet.text;
	const longTextValue = options.longText && options.longText.length > 0 ? options.longText : void 0;
	const longTextApplied = longTextValue !== void 0;
	const ownText = truncate(cleanTweetText(longTextValue ?? ownTextRaw), maxChars);
	if (ownText.truncated) unknowns.push(`正文超过 ${maxChars} 字符，已截断`);
	const { publishedAt, publishedAtLocal } = normalizeTweetDate(tweet.createdAt);
	const flags = {};
	const isAd = booleanFlag(raw, "isAd", "is_ad");
	const isPaid = booleanFlag(raw, "is_paid", "isPaid");
	const isLongText = booleanFlag(raw, "isLongText", "is_long_text");
	if (isAd !== void 0) flags.isAd = isAd;
	if (isPaid !== void 0) flags.isPaid = isPaid;
	if (typeof raw.content_auth === "number" && raw.content_auth !== 0) flags.contentAuth = raw.content_auth;
	if (tweet.stats.edits !== void 0 && tweet.stats.edits > 0) flags.edited = true;
	if (tweet.flags?.pinned) flags.pinned = true;
	if (isLongText && !longTextApplied) {
		flags.textTruncated = true;
		unknowns.push("上游标记 isLongText=true：当前正文可能被截断");
	}
	if (isAd) hints.push("advertisement");
	if (options.authorError) unknowns.push(`作者资料未拉取：${options.authorError}`);
	const links = collectLinks(tweet, ownText.text, unknowns);
	const media = buildMedia(tweet.media, {
		mblogId: tweet.mblogId,
		relation
	}, options.maxMedia, unknowns);
	const attachments = buildAttachments(tweet.attachments ?? [], unknowns, hints);
	const post = {
		kind: tweet.retweetedStatus ? "repost" : chain && chain.length > 0 ? "repost" : "original",
		id: tweet.id,
		mblogId: tweet.mblogId,
		author: authorFromUser(tweet, options.author),
		publishedAt,
		source: tweet.source,
		visibility: VISIBILITY[tweet.visible] ?? "unknown",
		text: ownText.text,
		topics: tweet.topics ?? [],
		mentions: collectMentions(tweet, ownText.text),
		links,
		attachments,
		stats: { ...tweet.stats },
		flags
	};
	if (tweet.sourceUrl) post.url = tweet.sourceUrl;
	if (publishedAtLocal) post.publishedAtLocal = publishedAtLocal;
	if (tweet.regionName) post.location = tweet.regionName.replace(/^发布于\s*/, "");
	if (tweet.stats.reads !== void 0) post.stats.reads = tweet.stats.reads;
	if (post.text.length === 0 && media.length > 0) hints.push("no_text:content_is_in_media_only");
	const repostChain = chain && chain.length > 0 && options.includeRepostChain !== false ? chain.map((entry) => {
		const item = {
			index: entry.index,
			text: truncate(cleanTweetText(entry.text), maxChars).text,
			role: "commentary"
		};
		if (entry.authorName) item.author = entry.authorName;
		return item;
	}) : void 0;
	if (repostChain && repostChain.length > 1) hints.push("repost_chain:each_level_is_commentary_not_original");
	const quoted = options.includeQuoted !== false && depth < 1 && tweet.retweetedStatus ? buildTweetContext(tweet.retweetedStatus, {
		...options,
		depth: depth + 1,
		mediaRelation: "quoted",
		raw: options.quotedRaw,
		author: void 0,
		comments: void 0,
		longText: void 0,
		longTextFetched: false
	}) : void 0;
	if (tweet.retweetedStatus && !quoted) unknowns.push("转发的原微博未展开");
	if (quoted && quoted.media.length > 0 && media.length === 0) hints.push("media_from_quoted_post:not_the_poster_own_media");
	if (media.length >= 6 || (quoted?.media.length ?? 0) >= 6) hints.push("photo_dump:order_matters");
	if ((media.length > 0 || (quoted?.media.length ?? 0) > 0) && textReferencesImages(ownText.text)) hints.push("text_references_images");
	if (quoted) hints.push("quoted_post:author_is_not_the_poster");
	const effectiveMedia = [...media, ...quoted?.media ?? []];
	if (effectiveMedia.length > 0) {
		unknowns.push(`有 ${effectiveMedia.length} 个媒体：只给了 URL/尺寸，没有画面内容描述或 OCR 文本`);
		if (effectiveMedia.some((item) => item.type === "video")) unknowns.push("视频没有字幕/转写");
	} else if (!quoted) hints.push(tweet.retweetedStatus ? "no_media_in_context:quoted_post_not_expanded" : "no_media");
	const discussion = options.comments && options.comments.length > 0 ? buildComments(options.comments, tweet, maxChars, unknowns) : void 0;
	if (options.comments !== void 0 && options.comments.length === 0 && tweet.stats.comments > 0) pushUnique(unknowns, `上游计数显示有 ${tweet.stats.comments} 条评论，但本次抽样返回 0 条：可能是风控 / 权限挡住，不代表没有评论`);
	const context = {
		schema: TWEET_CONTEXT_SCHEMA,
		post,
		media,
		provenance: {
			fetchedAt: new Date(options.now ?? Date.now()).toISOString(),
			via: options.authMode ? `sdk.tweets.context (${options.authMode})` : "sdk.tweets.context",
			...discussion ? { commentsSampled: discussion.length } : {},
			...options.longTextFetched ? { longTextFetched: true } : {},
			...options.authMode ? { authMode: options.authMode } : {}
		},
		unknowns,
		hints
	};
	if (repostChain) context.repostChain = repostChain;
	if (quoted) context.quoted = quoted;
	if (discussion) context.discussion = discussion;
	return context;
}
//#endregion
//#region src/services/public/tweet/context.ts
/** 把作者 raw 资料归一化为 `TweetContextAuthor`；缺失字段省略，不填假值。 */
function normalizeContextAuthor(raw, fallback) {
	const record = raw !== null && typeof raw === "object" && !Array.isArray(raw) ? raw : {};
	const author = {
		id: String(record.idstr || record.id || fallback.id),
		name: String(record.screen_name || fallback.name),
		verified: typeof record.verified === "boolean" ? record.verified : fallback.verified,
		verifiedType: typeof record.verified_type === "number" ? record.verified_type : fallback.verifiedType
	};
	const profileUrl = typeof record.profile_url === "string" ? record.profile_url : "";
	if (profileUrl) author.url = /^https?:\/\//.test(profileUrl) ? profileUrl : `https://weibo.com${profileUrl}`;
	if (typeof record.verified_reason === "string" && record.verified_reason.length > 0) author.verifiedReason = record.verified_reason;
	if (typeof record.description === "string" && record.description.length > 0) author.description = record.description;
	const followers = Number(record.followers_count);
	if (Number.isFinite(followers)) author.followers = followers;
	if (typeof record.following === "boolean") author.following = record.following;
	if (typeof record.follow_me === "boolean") author.followedBy = record.follow_me;
	return author;
}
/**
* 构造 Agent 视角的单条微博上下文（`weibo.tweet-context/v1`）。
*
* 只负责按需补数据；纯投影在 `buildTweetContext` 中完成。
* 语义要点：
* - 转发微博的 `post.text` 只取当前作者（`repostChain[0]`），不是拍平的 `//@` 链；
* - `mentions` 只保留当前作者正文里的 @；
* - 当前微博的媒体与转发的原微博媒体分开归属；
* - 不调用任何 LLM；OCR / 视觉描述 / 转写由调用方回填。
*/
async function loadTweetContext(source, deps, mblogId, options = {}) {
	const id = normalizeTweetIdInput(mblogId);
	const raw = await source.fetchRawStatus(id, true);
	const tweet = new Tweet(raw);
	const rawRecord = raw;
	const wantsLongText = options.longText !== false && rawRecord.isLongText === true;
	const longTextPromise = wantsLongText ? source.longText(id).then((response) => response.text) : void 0;
	const authorProfile = deps.authorProfile;
	const authorPromise = options.author !== false && tweet.user.id && authorProfile ? authorProfile(tweet.user.id).then((profile) => ({ author: normalizeContextAuthor(profile, tweet.user) })).catch((error) => ({ authorError: error instanceof Error ? error.message : String(error) })) : void 0;
	const limit = options.comments !== void 0 && Number.isFinite(options.comments) ? Math.max(0, Math.floor(options.comments)) : 0;
	const commentsPromise = limit > 0 ? (async () => {
		const collected = [];
		const commentsId = options.commentFlow === "time" ? tweet.id : tweet.mblogId;
		for await (const comment of source.streamComments(commentsId, {
			maxItems: limit,
			flow: options.commentFlow === "time" ? 1 : 0
		})) collected.push(comment);
		return collected;
	})() : void 0;
	const [longText, authorResult, comments] = await Promise.all([
		longTextPromise,
		authorPromise,
		commentsPromise
	]);
	const author = authorResult?.author;
	const authorError = authorResult?.authorError;
	return buildTweetContext(tweet, {
		...author ? { author } : {},
		...comments ? { comments } : {},
		raw,
		quotedRaw: rawRecord.retweeted_status,
		...longText !== void 0 ? { longText } : {},
		...wantsLongText ? { longTextFetched: true } : {},
		...options.maxChars !== void 0 ? { maxChars: options.maxChars } : {},
		...options.maxMedia !== void 0 ? { maxMedia: options.maxMedia } : {},
		...options.includeQuoted !== void 0 ? { includeQuoted: options.includeQuoted } : {},
		...options.includeRepostChain !== void 0 ? { includeRepostChain: options.includeRepostChain } : {},
		...options.now !== void 0 ? { now: options.now } : {},
		...options.authMode ? { authMode: options.authMode } : {},
		...authorError ? { authorError } : {}
	});
}
//#endregion
//#region src/services/public/tweet/helpers.ts
/** 过滤掉广告等无效微博（E2：入参 `unknown[]`，经 `isRawTweet` 收窄为 `RawTweet`）。 */
function filterRawTweets(rawList) {
	return rawList.filter((item) => isRawTweet(item) && !item.isAd);
}
/** 评论 raw 页 → 归一化分页。 */
function commentsPageFromRaw(raw) {
	const comments = (raw.data ?? []).map((item) => normalizeComment(item));
	const cursor = typeof raw.max_id === "number" ? raw.max_id : 0;
	const notice = raw.trendsText ?? raw.tip_msg;
	const page = {
		comments,
		cursor,
		hasMore: cursor !== 0 && comments.length > 0
	};
	if (raw.total_number !== void 0) page.total = raw.total_number;
	if (notice) page.notice = notice;
	if (comments.length === 0) page.emptyReason = emptyCommentsReason(raw);
	return page;
}
/**
* 空评论页的语义。
*
* 空页有两种来源，响应结构上无法区分：热度排序先返回空页（上游 `max_id` 仍非 0），
* 或者这一页被风控 / 权限挡住。因此：
* - `total_number === 0`：上游明确说没有评论 → `none`；
* - 其余（`total > 0` 或没有计数）：只能标 `unknown`。
*
* `trendsText` / `tip_msg` 是上游文案（可能是防火墙提示，也可能只是「已加载全部评论」），
* 原样保留在 `notice`，不参与分类。
*/
function emptyCommentsReason(raw) {
	if (raw.total_number === 0) return "none";
	return "unknown";
}
/** 解析 `searchProfile` 的 `data.total`（number 或数字字符串）。 */
function parseSearchTotal(value) {
	const parsed = typeof value === "number" ? value : typeof value === "string" && value.trim() !== "" ? Number(value) : NaN;
	return Number.isFinite(parsed) && parsed >= 0 ? parsed : void 0;
}
/** 首页 Feed 游标归一化：正数 / 非空非 0 字符串；其余（0 / -1 / 空串）视为没有下一页。 */
function normalizeFeedCursor(value) {
	if (typeof value === "number" && Number.isFinite(value) && value > 0) return String(value);
	if (typeof value === "string" && value !== "" && value !== "0" && value !== "-1") return value;
}
/** 页码归一化：只接受 >= 1 的有限数；其余按第一页处理（上游 `page=0` 与 1 等价）。 */
function normalizeLikerPage(page) {
	if (page === void 0 || !Number.isFinite(page)) return 1;
	const normalized = Math.floor(page);
	return normalized >= 1 ? normalized : 1;
}
/** 翻页上限归一化：缺省 / 非有限数 = 不限；其余取非负整数。 */
function normalizeLikerMaxPages(maxPages) {
	if (maxPages === void 0 || !Number.isFinite(maxPages)) return Number.POSITIVE_INFINITY;
	return Math.max(0, Math.floor(maxPages));
}
//#endregion
//#region src/services/public/tweet/detail.ts
/** 获取并归一化单条微博详情。 */
async function loadTweetDetail(source, mblogId, isGetLongText = true) {
	const traceId = source.newTraceId("getByMblogId");
	const raw = await source.fetchRawStatus(mblogId, isGetLongText);
	const startAt = Date.now();
	const tweet = new Tweet(raw);
	await source.emitNormalizeDone({
		count: 1,
		durationMs: Date.now() - startAt,
		traceId
	});
	return tweet;
}
/** 补拉单条微博：raw 与归一化模型一起返回，可选补长文。 */
async function enrichTweet(source, mblogId, options = {}) {
	const traceId = source.newTraceId("enrich");
	const id = normalizeTweetIdInput(mblogId);
	const [raw, longTextResponse] = await Promise.all([source.fetchRawStatus(id, options.isGetLongText ?? true), options.includeLongText ? source.longText(id) : void 0]);
	const startAt = Date.now();
	const tweet = new Tweet(raw);
	const longText = longTextResponse?.text;
	await source.emitNormalizeDone({
		count: 1,
		durationMs: Date.now() - startAt,
		traceId
	});
	return {
		tweet,
		raw,
		longText
	};
}
/** 按日期范围检索用户微博（归一化）。`hasMore` 依据上游 `total` 与本页条数估算。 */
function loadSearchByDatePage(raw, options) {
	const page = options?.page !== void 0 && Number.isFinite(options.page) ? Math.max(1, Math.floor(options.page)) : 1;
	const tweets = raw.data.list.map((item) => new Tweet(item));
	const total = parseSearchTotal(raw.data.total);
	const result = {
		tweets,
		page,
		hasMore: tweets.length > 0 && (total === void 0 || page * tweets.length < total)
	};
	if (total !== void 0) result.total = total;
	return result;
}
//#endregion
//#region src/services/public/tweet/likers.ts
/** 获取一页微博点赞者（`m.weibo.cn/api/attitudes/show`，上游只接受数字 mid）。 */
async function loadLikersPage(source, mblogId, options = {}) {
	const page = normalizeLikerPage(options.page);
	const startAt = Date.now();
	const id = await source.resolveMid(mblogId);
	const raw = await source.fetchPage(id, page);
	const rawLikers = raw.data?.data ?? [];
	const seen = /* @__PURE__ */ new Set();
	const likers = [];
	for (const item of rawLikers) {
		const liker = normalizeLiker(item);
		if (liker.id) {
			if (seen.has(liker.id)) continue;
			seen.add(liker.id);
		}
		likers.push(liker);
	}
	await source.emitNormalizeDone({
		count: likers.length,
		durationMs: Date.now() - startAt
	});
	const total = raw.data?.total_number;
	const hasMore = likers.length > 0 && (total === void 0 || page * rawLikers.length < total);
	const result = {
		page,
		hasMore,
		likers
	};
	if (hasMore) result.nextPage = page + 1;
	if (total !== void 0) result.total = total;
	return result;
}
/**
* 流式获取微博点赞者（page 游标 + 跨页按用户 id 去重）。
*
* 停止条件（任一命中）：空页（越界页 `data: null`）、整页重复、达到 `total_number`、`maxPages`。
*/
async function* streamLikersFrom(source, mblogId, options = {}) {
	const normalized = normalizeTweetIdInput(mblogId);
	const id = await source.resolveMid(normalized);
	const maxPages = normalizeLikerMaxPages(options.maxPages);
	const range = createStreamRange(options);
	const seen = /* @__PURE__ */ new Set();
	let page = normalizeLikerPage(options.page);
	let pages = 0;
	let processed = 0;
	let total;
	while (pages < maxPages) {
		const result = await loadLikersPage(source, id, { page });
		pages += 1;
		if (result.likers.length === 0) break;
		const fresh = result.likers.filter((liker) => {
			if (!liker.id) return true;
			if (seen.has(liker.id)) return false;
			seen.add(liker.id);
			return true;
		});
		if (fresh.length === 0) break;
		for (const liker of fresh) {
			const decision = range.decide(liker);
			if (decision === "stop") break;
			if (decision === "skip") continue;
			processed += 1;
			yield liker;
		}
		if (result.total !== void 0) total = result.total;
		const progress = {
			mblogId: normalized,
			page,
			processed,
			pageSize: result.likers.length
		};
		if (total !== void 0) progress.total = total;
		try {
			await options.onProgress?.(progress);
		} catch {}
		if (range.stopped) break;
		if (total !== void 0 && processed >= total) break;
		if (!result.hasMore || result.nextPage === void 0) break;
		page = result.nextPage;
	}
}
//#endregion
//#region src/services/public/tweet/reposts.ts
/** 获取并归一化一页转发（`page` 游标）。 */
async function loadRepostsPage(source, mblogId, options) {
	const raw = await source.fetchPage(mblogId, options);
	const page = options?.page !== void 0 && Number.isFinite(options.page) ? Math.max(1, Math.floor(options.page)) : 1;
	const reposts = (raw.data ?? []).map((item) => new Tweet(item));
	const result = {
		reposts,
		page,
		hasMore: reposts.length > 0 && (raw.max_page === void 0 || page < raw.max_page)
	};
	if (raw.total_number !== void 0) result.total = raw.total_number;
	if (raw.max_page !== void 0) result.maxPage = raw.max_page;
	if (reposts.length === 0) Object.assign(result, describeEmptyReposts(raw));
	return result;
}
/**
* 空转发页的语义。
*
* 上游在访客 / 风控下会返回 `data: []` + `empty_tip`（「前方拥堵，请登录后使用」），
* 与「这条微博真的没有转发」在结构上完全一样。前者标 `gated` 并保留原文，
* 后者才是 `none`；计数与条目矛盾（`total_number > 0` 但空数组）标 `unknown`。
*/
function describeEmptyReposts(raw) {
	const emptyTip = raw.empty_tip?.trim();
	if (emptyTip) return {
		emptyReason: "gated",
		emptyTip
	};
	if (typeof raw.total_number === "number" && raw.total_number > 0) return { emptyReason: "unknown" };
	return { emptyReason: "none" };
}
/** 流式遍历一条微博的转发（page 游标 + 按转发微博 mblogId 去重）。 */
async function* streamRepostsFrom(source, mblogId, options = {}) {
	const normalized = normalizeTweetIdInput(mblogId);
	const maxPages = normalizeMaxPages$4(options.maxPages);
	const range = createStreamRange(options, (tweet) => tweet.createdAt);
	const seen = /* @__PURE__ */ new Set();
	let page = options.page !== void 0 ? Math.max(1, Math.floor(options.page)) : 1;
	let pages = 0;
	let processed = 0;
	while (pages < maxPages) {
		const raw = await source.fetchPage(normalized, {
			page,
			count: options.count
		});
		pages += 1;
		const items = raw.data ?? [];
		if (items.length === 0) break;
		const fresh = [];
		for (const item of items) {
			if (item.mblogid) {
				if (seen.has(item.mblogid)) continue;
				seen.add(item.mblogid);
			}
			fresh.push(item);
		}
		if (fresh.length === 0) break;
		for (const item of fresh) {
			const tweet = new Tweet(item);
			const decision = range.decide(tweet);
			if (decision === "stop") break;
			if (decision === "skip") continue;
			processed += 1;
			yield tweet;
		}
		const progress = {
			mblogId: normalized,
			page,
			processed,
			pageSize: items.length,
			total: raw.total_number
		};
		try {
			await options.onProgress?.(progress);
		} catch {}
		if (range.stopped) break;
		if (raw.total_number !== void 0 && raw.total_number > 0 && processed >= raw.total_number) break;
		page += 1;
	}
}
//#endregion
//#region src/services/public/tweet/timeline.ts
/** 获取并归一化一页用户微博（mymblog；guest 走 m 站第一页）。 */
async function loadUserTimeline(source, uid, options) {
	const { page, count } = options ?? {};
	const traceId = source.newTraceId("listByUserId");
	if (source.authMode === "guest") {
		if (page !== void 0 && page > 1) throw new InvalidConfigError("Guest mode can only read the first page of a user timeline; anonymous page 2 is login-gated.", {
			field: "page",
			page,
			uid,
			guestPagination: "first_page"
		});
		const startedAt = Date.now();
		const mobile = await source.fetchMobileContainer(uid);
		const tweets = extractMobileMblogs(mobile).filter(isRawTweet).map((item) => new Tweet(item));
		await source.emitNormalizeDone({
			count: tweets.length,
			durationMs: Date.now() - startedAt,
			traceId
		});
		const total = mobile.data.cardlistInfo?.total;
		return {
			hasMore: false,
			...total === void 0 ? {} : { total },
			partial: true,
			tweets
		};
	}
	const rawList = (await source.fetchRawPage(uid, page, count)).data.list ?? [];
	const filtered = filterRawTweets(rawList);
	const hasMore = rawList.length > 0;
	const startAt = Date.now();
	const tweets = filtered.map((item) => new Tweet(item));
	await source.emitNormalizeDone({
		count: tweets.length,
		durationMs: Date.now() - startAt,
		traceId
	});
	return {
		page: (page ?? 1) + 1,
		hasMore,
		tweets
	};
}
/** 流式遍历用户时间线（page 游标）。 */
async function* streamUserTimelineFrom(source, uid, options = {}) {
	const maxPages = normalizeMaxPages$4(options.maxPages);
	const range = createStreamRange(options, (tweet) => tweet.createdAt);
	let page = options.page !== void 0 ? Math.max(1, Math.floor(options.page)) : 1;
	let pages = 0;
	let filteredPages = 0;
	while (pages < maxPages) {
		const result = await loadUserTimeline(source, uid, {
			page,
			count: options.count
		});
		pages += 1;
		if (result.tweets.length === 0) {
			if (!result.hasMore) break;
			filteredPages += 1;
			if (filteredPages >= 3) break;
			page = result.page ?? page + 1;
			continue;
		}
		filteredPages = 0;
		for (const tweet of result.tweets) {
			const decision = range.decide(tweet);
			if (decision === "stop") break;
			if (decision === "skip") continue;
			yield tweet;
		}
		if (range.stopped || !result.hasMore) break;
		page = result.page ?? page + 1;
	}
}
/** 获取并归一化一页首页「最新微博」关注时间线（`max_id` 游标）。 */
async function loadFriendTimeline(source, options) {
	const traceId = source.newTraceId("friendTimeline");
	const args = {};
	if (options?.listId !== void 0) args.list_id = options.listId;
	if (options?.fid !== void 0) args.fid = options.fid;
	if (options?.maxId !== void 0) args.max_id = options.maxId;
	if (options?.sinceId !== void 0) args.since_id = options.sinceId;
	if (options?.count !== void 0) args.count = options.count;
	if (options?.refresh !== void 0) args.refresh = options.refresh;
	const raw = await source.request(args);
	const filtered = filterRawTweets(raw.statuses || []);
	const lastId = raw.statuses?.[raw.statuses.length - 1]?.id;
	const nextMaxId = raw.max_id !== void 0 || raw.max_id_str !== void 0 ? normalizeFeedCursor(raw.max_id) ?? normalizeFeedCursor(raw.max_id_str) : normalizeFeedCursor(lastId);
	const hasMore = filtered.length > 0 && nextMaxId !== void 0 && (options?.maxId === void 0 || String(options.maxId) !== nextMaxId);
	const startAt = Date.now();
	const tweets = filtered.map((item) => new Tweet(item));
	await source.emitNormalizeDone({
		count: tweets.length,
		durationMs: Date.now() - startAt,
		traceId
	});
	const result = {
		hasMore,
		tweets
	};
	if (nextMaxId !== void 0) result.maxId = nextMaxId;
	if (raw.total_number !== void 0) result.total = raw.total_number;
	return result;
}
/** 流式遍历首页关注时间线（`max_id` 游标 + 跨页 `mblogId` 去重）。 */
async function* streamFriendTimelineFrom(source, options = {}) {
	const range = createStreamRange(options, (tweet) => tweet.createdAt);
	if (options.sinceId !== void 0) {
		const page = await loadFriendTimeline(source, {
			sinceId: options.sinceId,
			listId: options.listId,
			fid: options.fid,
			count: options.count,
			refresh: options.refresh
		});
		for (const tweet of page.tweets) {
			const decision = range.decide(tweet);
			if (decision === "stop") break;
			if (decision === "skip") continue;
			yield tweet;
		}
		return;
	}
	yield* paginate(async (cursor, page) => {
		const result = await loadFriendTimeline(source, {
			maxId: cursor,
			listId: options.listId,
			fid: options.fid,
			count: options.count,
			refresh: page === 1 ? options.refresh : void 0
		});
		return {
			items: result.tweets,
			next: result.maxId,
			hasMore: result.hasMore,
			total: result.total
		};
	}, {
		initialCursor: options.maxId === void 0 ? void 0 : String(options.maxId),
		maxPages: options.maxPages,
		maxItems: options.maxItems,
		since: options.since,
		until: options.until,
		getTime: (tweet) => tweet.createdAt,
		getKey: (tweet) => tweet.mblogId,
		onProgress: options.onProgress === void 0 ? void 0 : (progress) => options.onProgress({
			page: progress.page,
			cursor: progress.cursor,
			processed: progress.processed,
			pageSize: progress.pageSize,
			total: progress.total
		})
	});
}
//#endregion
//#region src/services/public/TweetService.ts
let normalizeSeq$1 = 0;
/**
* 微博领域服务。
*
* 覆盖时间线（mymblog / friendstimeline）、单条详情、长文、评论、转发与按日期检索；
* 公开面以归一化方法为主：
*
* - 时间线：`listByUserId` / `streamByUserId` / `listFriendTimeline` / `streamFriendTimeline`
* - 单条：`getByMblogId` / `enrich` / `context`
* - 评论与转发：`comments` / `streamComments` / `replies` / `streamReplies` / `getReposts` / `streamReposts`
*
* `fetchRawUserTimelinePage` 是归档层使用的低层 raw 数据源。
* 归一化方法会发出 `normalize_done` Wide Event，并在内部过滤广告等无效项。
*/
var TweetService = class extends FetcherService {
	contextDeps;
	/**
	* @param config SDK 配置（Cookie / 限流 / hooks / telemetry）
	* @param deps 可选依赖覆盖（axios 实例、Auth/RateLimit 服务、hooks），主要用于测试注入
	* @param contextDeps `context()` 的跨领域依赖（作者资料），由 `WeiboSDK` 注入
	*/
	constructor(config, deps, contextDeps = {}) {
		super(config, deps);
		this.contextDeps = contextDeps;
	}
	/** 归一化完成的统一事件出口（时间线 / 详情 / 检索共用）。 */
	async emitNormalizeDone(params) {
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: params.traceId,
			model: "Tweet",
			count: params.count,
			duration_ms: params.durationMs
		});
	}
	nextNormalizeTrace(label) {
		return `${Date.now()}-${label}-${++normalizeSeq$1}`;
	}
	/**
	* 拉取一页用户微博原始响应（mymblog，低层数据源）
	*
	* 说明：mymblog 曾在 2026-08 把分页从 `since_id` 漂移为 `page`（`since_id` 恒空串、`total` 恒 -1）；
	* 2026-10-20 实测两种游标均可用且等价（`since_id` 为 number 或带后缀的 string，`total` 为真实值）。
	* 归一化分页仍以 `page` 为主，避免大 ID 在后缀形态下丢失。翻到底时 `data.list` 为空数组。
	*
	* 归档层依赖该原始页生成 `schemaDigest`；普通读取请用 `listByUserId` / `streamByUserId`。
	*
	* @param uid 用户 UID
	* @param page 页码（从 1 开始；缺省 = 第一页）
	* @param count 每页条数
	* @returns mymblog 原始响应（`data.list` 含广告等需过滤项）
	*/
	async fetchRawUserTimelinePage(uid, page, count) {
		const args = { uid };
		if (page !== void 0) args.page = page;
		if (typeof count === "number") args.count = count;
		return await this.request(myMblogSpec, args);
	}
	/**
	* 获取并归一化微博列表（最小字段，page 游标）
	*
	* 支持两种调用方式：
	* - `listByUserId(uid)` —— 第一页
	* - `listByUserId(uid, { page?, count? })` —— 指定页/每页条数
	*
	* 广告（`isAd`）等无效项会被过滤；`hasMore` 依据过滤后是否有内容判断
	* （不依赖 `total`：其形态在 -1 与真实总数之间漂移过）。
	*
	* @param uid 用户 UID
	* @param options 分页选项
	* @param options.page 页码（从 1 开始，缺省 1）
	* @param options.count 每页条数（缺省由上游决定）
	* @returns 归一化后的本页微博 + 下一页页码（`page` 为**下一页**页码）
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async listByUserId(uid, options) {
		return await loadUserTimeline(this.userTimelineSource(), uid, options);
	}
	userTimelineSource() {
		return {
			authMode: this.authMode,
			fetchRawPage: (uid, page, count) => this.fetchRawUserTimelinePage(uid, page, count),
			fetchMobileContainer: (uid) => this.request(mobileContainerSpec, { containerid: `107603${uid}` }),
			emitNormalizeDone: (params) => this.emitNormalizeDone(params),
			newTraceId: (label) => this.nextNormalizeTrace(label)
		};
	}
	/**
	* 流式获取用户微博时间线
	*
	* 自动翻页直到无更多数据（mymblog page 游标）。
	*
	* 逐条产出归一化后的 `Tweet`；翻页依赖 `hasMore`，可用 `options.count` 调整每页条数。
	* `maxItems` 限制总条数；时间倒序的流可用 `since` / `until` 按日期早停。
	* 中途请求失败会直接抛错，已产出的条目由调用方自行保存（若需断点续传请用 `sdk.archive`）。
	*
	* @param uid 用户 UID
	* @param options 翻页 / 范围选项
	* @param options.page 起始页码（从 1 开始，缺省 1）
	* @param options.count 每页条数（缺省由上游决定）
	* @param options.maxPages 最多翻页数（默认不限）
	* @param options.maxItems 最多产出条数（默认不限）
	* @param options.since 时间下界（含当天）；更早的条目停止翻页
	* @param options.until 时间上界（含当天）；更晚的条目跳过
	*
	* @example
	* for await (const tweet of sdk.tweets.streamByUserId('1111681197')) {
	*   console.log(tweet.id, tweet.text)
	* }
	*/
	async *streamByUserId(uid, options = {}) {
		yield* streamUserTimelineFrom(this.userTimelineSource(), uid, options);
	}
	/**
	* 拉取单条微博原始响应（低层数据源，供归一化 / enrich / context 使用）
	*
	* `GET https://weibo.com/ajax/statuses/show?id=${mblogid}&isGetLongText=true`
	*
	* @param mblogId 微博 id：mblogId / 数字 mid / 微博状态 URL（自动归一化）
	* @param isGetLongText 是否请求长文（默认 true，仅影响上游返回的长文标记，不额外发请求）
	*/
	async fetchRawStatus(mblogId, isGetLongText = true) {
		return await this.request(statusShowSpec, {
			id: normalizeTweetIdInput(mblogId),
			isGetLongText
		});
	}
	/**
	* 获取并归一化单条微博详情
	*
	* @param mblogId 微博 id：mblogId / 数字 mid / 微博状态 URL（自动归一化）
	* @param isGetLongText 是否请求长文（默认 true）
	* @returns 归一化微博（与 `enrich` 的 `tweet` 字段同构）；同时发出 `normalize_done` 事件
	* @throws `WeiboAPINotOkError`（微博不存在 / 被删）/ `UnexpectedAPIResponseError` / 传输层错误
	*/
	async getByMblogId(mblogId, isGetLongText = true) {
		return await loadTweetDetail(this.detailSource(), mblogId, isGetLongText);
	}
	/**
	* 补拉单条微博：同时返回原始响应与归一化模型（P1-9）。
	*
	* 用于下游需要保存 raw、或仅需刷新单条微博媒体 URL 的场景。
	*
	* @param mblogId 微博 id：mblogId / 数字 mid / 微博状态 URL（自动归一化）
	* @param options `isGetLongText`（默认 true）；`includeLongText: true` 时额外请求 `longtext` 补拉全文（默认 false）
	* @returns `{ tweet, raw, longText? }`；`longText` 仅在 `includeLongText: true` 时有值
	*
	* @example
	* const { tweet, raw, longText } = await sdk.tweets.enrich('QqsYymYOS', { includeLongText: true })
	* await saveRaw(tweet.mblogId, raw)
	*/
	async enrich(mblogId, options = {}) {
		return await enrichTweet(this.detailSource(), mblogId, options);
	}
	detailSource() {
		return {
			fetchRawStatus: (id, isGetLongText) => this.fetchRawStatus(id, isGetLongText),
			longText: (id) => this.longText(id),
			emitNormalizeDone: (params) => this.emitNormalizeDone(params),
			newTraceId: (label) => this.nextNormalizeTrace(label)
		};
	}
	/**
	* 构造 Agent 视角的单条微博上下文（`weibo.tweet-context/v1`）。
	*
	* 与 `ITweet` 的区别：`ITweet` 忠实保留记录；本方法把「谁说的 / 什么时候 /
	* 当前作者说了什么 / 配了什么 / 和谁有关 / 哪些是未知」显式化。纯投影在
	* `buildTweetContext` 中完成，本方法只负责按需补数据。
	*
	* 语义要点：
	* - 转发微博的 `post.text` 只取当前作者（`repostChain[0]`），不是拍平的 `//@` 链；
	* - `mentions` 只保留当前作者正文里的 @；
	* - 当前微博的媒体与转发的原微博媒体分开归属；
	* - 不调用任何 LLM；OCR / 视觉描述 / 转写由调用方回填。
	*
	* @param mblogId 微博 id：mblogId / 数字 mid / 微博状态 URL（自动归一化）
	* @param options 是否补作者 / 长文 / 评论，以及文本与媒体上限
	* @returns Agent 视角上下文
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*
	* @example
	* const context = await sdk.tweets.context('QqsYymYOS', {
	*   comments: 5,
	*   maxChars: 4000,
	* })
	* console.log(context.post.text)
	* console.log(context.media.map(media => media.url))
	*/
	async context(mblogId, options = {}) {
		return await loadTweetContext({
			fetchRawStatus: (id, isGetLongText) => this.fetchRawStatus(id, isGetLongText),
			longText: (id) => this.longText(id),
			streamComments: (id, streamOptions) => this.streamComments(id, streamOptions)
		}, this.contextDeps, mblogId, options);
	}
	/**
	* 评论接口的 id 归一化：`flow=1`（按时间）要求数字 mid，字母 mblogId 会被上游 400。
	* 默认热度序（flow=0）两种形态都可用，所以只在需要时多请求一次 `statuses/show`。
	* 二级评论路径的 `id` 本身就是数字评论 id，不做解析。
	*/
	async resolveCommentsId(id, options) {
		const normalized = normalizeTweetIdInput(id);
		if (options?.flow !== 1 || options.isReply === 1 || /^\d+$/.test(normalized)) return normalized;
		return await this.resolveTweetMid(normalized);
	}
	/**
	* 把任意微博 id 输入解析为数字 mid（`statuses/show` 兜底）。
	*
	* 点赞者等端点只接受数字 mid；mblogId / 微博 URL 需要先解析一次。
	* 已经是纯数字时直接返回，不产生额外请求。
	*/
	async resolveTweetMid(input) {
		const normalized = normalizeTweetIdInput(input);
		if (/^\d+$/.test(normalized)) return normalized;
		const raw = await this.fetchRawStatus(normalized, false);
		const mid = raw.idstr ?? (raw.id === void 0 ? void 0 : String(raw.id));
		if (!mid) throw new UnexpectedAPIResponseError("statuses/show did not return a numeric mid.", {
			endpoint: "ajax/statuses/show",
			args: { id: normalized }
		});
		return mid;
	}
	/**
	* 获取微博评论列表 `GET /ajax/statuses/buildComments`
	*
	* 2026-10-20 真实浏览器抓包确认的参数事实：
	* - 固定补齐 `is_reload=1` / `is_show_bulletin=2` / `is_mix=0` / `fetch_level=0`；
	* - **不要传 `type=feed`**：带上它首屏只返回 3 条（`total_number` / `max_id` 仍正常，
	*   属于静默降级）；浏览器真实请求不带该参数，首屏返回 20 条；
	* - `count` 被上游忽略（传 10 / 20 均返回 20 条）；
	* - `flow=1`（按时间）要求 `id` 为**数字 mid**，传字母 mblogId 会 HTTP 400；
	*   本方法会在 `flow=1` 且入参非数字时自动用 `statuses/show` 解析 mid；
	* - 翻页必须使用响应顶层的 `max_id`；不要把「最后一条评论的 id」当游标；
	* - 顶层评论的 `total_number` 包含楼中楼（以及可能不可见的评论），不能用它判断剩余条数。
	*
	* @param mblogId 微博 id：mblogId / 数字 mid / 微博状态 URL（自动归一化）；
	*   读取二级评论时直接传一级评论 id（见 `replies`）
	* @param options 评论分页/过滤选项（全部可选）
	* @param options.maxId 上一页返回的分页游标（首屏省略；来自响应顶层 `max_id`）
	* @param options.count 每页条数（上游忽略）
	* @param options.flow 排序方式（0=热度 / 1=时间；时间序必须使用数字 mid，方法内自动解析）
	* @param options.uid 以哪个用户视角读取（影响「我的赞」等字段）
	* @param options.isReply 是否读取二级评论（1 = 是；此时 `mblogId` 必须是一级评论 id）
	* @param options.rootId 可选透传；二级评论不需要（真实请求用 `id=<一级评论 id>`）
	* @param options.fetchLevel 拉取层级（0 = 一级评论，1 = 二级评论）
	* @returns 校验后的评论响应；`max_id === 0` 或空页即到底
	*/
	async fetchRawComments(mblogId, options) {
		const args = {
			id: await this.resolveCommentsId(mblogId, options),
			is_reload: 1,
			is_show_bulletin: 2,
			is_mix: 0,
			fetch_level: options?.fetchLevel ?? 0
		};
		if (options?.maxId) args.max_id = options.maxId;
		if (options?.count) args.count = options.count;
		if (options?.flow !== void 0) args.flow = options.flow;
		if (options?.uid) args.uid = options.uid;
		if (options?.isReply !== void 0) args.is_reply = options.isReply;
		if (options?.rootId !== void 0) args.rootid = options.rootId;
		return await this.request(buildCommentsSpec, args);
	}
	/**
	* 获取一条一级评论下的二级评论（D13，`is_reply=1` + `rootid`）。
	*
	* **真实请求的 `id` 必须是一级评论 id，不是微博 mblogid**（2026-10-20 实测：
	* 传字母 mblogid 会返回 HTTP 400「parameter (id)'s value invalid」）。因此本方法
	* 用 `rootCommentId` 作为 `id`；`mblogId` 仅用于调用方上下文 / 进度标识。
	* 分页仍用响应里的 `max_id`（`max_id === 0` 即到底）。
	*
	* @param _mblogId 微博 mblogId（仅调用上下文，不进入请求）
	* @param rootCommentId 一级评论 id（`ITweetComment.id` / `idstr`）
	* @param options 分页 / 排序选项
	* @param options.maxId 上一页返回的分页游标（首屏省略）
	* @param options.count 每页条数
	* @param options.flow 排序方式（0 / 1）
	* @param options.uid 以哪个用户视角读取
	*/
	async fetchRawReplies(_mblogId, rootCommentId, options) {
		return await this.fetchRawComments(rootCommentId, {
			...options,
			isReply: 1,
			fetchLevel: 1
		});
	}
	/**
	* 获取微博评论列表（归一化）。
	*
	* @returns 归一化评论 + 下一页游标
	*/
	async comments(mblogId, options) {
		return commentsPageFromRaw(await this.fetchRawComments(mblogId, options));
	}
	/**
	* 获取一条一级评论下的二级评论（归一化）。
	*
	* @returns 归一化评论 + 下一页游标
	*/
	async replies(_mblogId, rootCommentId, options) {
		return commentsPageFromRaw(await this.fetchRawReplies(_mblogId, rootCommentId, options));
	}
	/**
	* 获取长微博全文 `GET /ajax/statuses/longtext`
	*
	* @param mblogId 微博 id：mblogId / 数字 mid / 微博状态 URL（自动归一化）
	* @returns 含 `data.longTextContent` / `data.longTextContent_raw` 的响应（前者已是 HTML 片段）
	*/
	async fetchRawLongText(mblogId) {
		return await this.request(longtextSpec, { id: normalizeTweetIdInput(mblogId) });
	}
	/**
	* 获取长微博全文（归一化）。
	*
	* @param mblogId 微博 id：mblogId / 数字 mid / 微博状态 URL（自动归一化）
	* @returns `text` 优先取 `longTextContent_raw`，缺失时退回 `longTextContent`
	*/
	async longText(mblogId) {
		return normalizeLongText(await this.fetchRawLongText(mblogId));
	}
	/**
	* 获取微博转发列表 `GET /ajax/statuses/repostTimeline`
	*
	* 分页用 `page`（实测 `next_cursor` 参数无效，两页返回相同数据）。
	*
	* @param mblogId 原微博 id：mblogId / 数字 mid / 微博状态 URL（自动归一化）
	* @param options 分页选项
	* @param options.page 页码（从 1 开始；缺省 = 第一页）
	* @param options.count 每页条数
	* @returns 校验后的转发响应；`data` 为转发微博数组，`total_number` 为总数
	*/
	async fetchRawReposts(mblogId, options) {
		const args = { id: normalizeTweetIdInput(mblogId) };
		if (options?.page !== void 0) args.page = options.page;
		if (options?.count !== void 0) args.count = options.count;
		return await this.request(repostTimelineSpec, args);
	}
	/**
	* 获取微博转发列表（归一化）。
	*
	* @param mblogId 原微博 id：mblogId / 数字 mid / 微博状态 URL（自动归一化）
	* @param options 分页选项
	* @returns 归一化转发微博 + 下一页判断
	*/
	async getReposts(mblogId, options) {
		return await loadRepostsPage(this.repostsSource(), mblogId, options);
	}
	/**
	* 按日期范围搜索用户微博 GET /ajax/statuses/searchProfile
	*
	* `starttime` / `endtime` 支持两种写法，请求前统一换算为**unix 秒**（上游只认秒，
	* 直接传日期字符串会被静默忽略）：
	* - 数字 / 纯数字字符串：按 unix 秒原样使用
	* - `YYYY-MM-DD` / `YYYYMMDD`：`starttime` 取当天 00:00:00、`endtime` 取当天 23:59:59
	*   （**运行环境本地时区**）
	*
	* 非法日期或无法识别的格式抛 `InvalidConfigError`（`CONFIG_INVALID`），不再静默透传。
	*
	* `has*` 系列过滤位（`0` / `1`）语义未经上游文档确认，默认不传即不加限制。
	*
	* @param uid 用户 UID
	* @param options 检索选项（全部可选）
	* @param options.page 页码（从 1 开始；缺省 = 第一页）
	* @param options.q 关键词（个人主页内搜索；缺省 = 不按关键词过滤）
	* @param options.starttime 时间下界（unix 秒或日期字符串，含）
	* @param options.endtime 时间上界（unix 秒或日期字符串，含）
	* @param options.hasori 是否包含原创（0 / 1）
	* @param options.hasret 是否包含转发（0 / 1）
	* @param options.hastext 是否包含纯文字（0 / 1）
	* @param options.haspic 是否包含图片（0 / 1）
	* @param options.hasvideo 是否包含视频（0 / 1）
	* @param options.hasmusic 是否包含音乐（0 / 1）
	* @returns 校验后的 searchProfile 响应（`data.total` 为 number | string，需自行解析）
	*/
	async fetchRawSearchByDate(uid, options) {
		const args = { uid };
		if (options) {
			if (options.page !== void 0) args.page = options.page;
			if (options.q !== void 0 && options.q !== "") args.q = options.q;
			if (options.starttime !== void 0) args.starttime = resolveTimeInput(options.starttime, {
				boundary: "start",
				field: "starttime"
			});
			if (options.endtime !== void 0) args.endtime = resolveTimeInput(options.endtime, {
				boundary: "end",
				field: "endtime"
			});
			if (options.hasori !== void 0) args.hasori = options.hasori;
			if (options.hasret !== void 0) args.hasret = options.hasret;
			if (options.hastext !== void 0) args.hastext = options.hastext;
			if (options.haspic !== void 0) args.haspic = options.haspic;
			if (options.hasvideo !== void 0) args.hasvideo = options.hasvideo;
			if (options.hasmusic !== void 0) args.hasmusic = options.hasmusic;
		}
		return await this.request(searchProfileSpec, args);
	}
	/**
	* 按日期范围搜索用户微博（归一化）。
	*
	* @param uid 用户 UID
	* @param options 检索选项（全部可选）
	* @returns 归一化微博 + 上游报告总数 + 下一页判断
	*/
	async searchByDate(uid, options) {
		return loadSearchByDatePage(await this.fetchRawSearchByDate(uid, options), options);
	}
	/**
	* 获取并归一化首页「最新微博」关注时间线（单页）
	*
	* 翻旧页用 `max_id`（响应 `maxId` 即下一页游标，缺省表示到底）；`since_id` 只做增量过滤。
	* `hasMore` 依据「本页非空 + 游标存在且前进」判断；不使用 `total_number`
	* （实测恒为 2000 上限值，不代表剩余条数）。
	*
	* @param options Feed 选项
	* @param options.maxId 翻旧页游标（上一页 `maxId`；首屏省略）
	* @param options.sinceId 增量过滤（只返回比该微博 id 更新的条目）
	* @param options.listId 关注分组 id（可选）
	* @param options.fid 分组过滤参数（可选）
	* @param options.count 每页条数（上游实测忽略）
	* @param options.refresh 刷新标记（透传上游）
	* @returns 归一化后的本页微博 + 下一页游标（`maxId`）
	*/
	async listFriendTimeline(options) {
		return await loadFriendTimeline(this.friendTimelineSource(), options);
	}
	/**
	* 流式遍历首页「最新微博」关注时间线（`max_id` 游标 + 跨页 `mblogId` 去重）。
	*
	* - 默认从最新一条开始向旧翻页（`max_id` = 上一页 `maxId`）；
	* - 传 `sinceId` 时只请求一页，返回比该微博 id 更新的条目（增量）；
	* - `maxItems` 限制总条数；`since` / `until` 按日期早停 / 跳过；
	* - 停止条件：空页、整页重复、游标不前进、`maxPages`、范围边界。
	*
	* @example
	* for await (const tweet of sdk.tweets.streamFriendTimeline({ maxPages: 3 })) {
	*   console.log(tweet.mblogId, tweet.text)
	* }
	*/
	async *streamFriendTimeline(options = {}) {
		yield* streamFriendTimelineFrom(this.friendTimelineSource(), options);
	}
	friendTimelineSource() {
		return {
			request: (args) => this.request(friendstimelineSpec, args),
			emitNormalizeDone: (params) => this.emitNormalizeDone(params),
			newTraceId: (label) => this.nextNormalizeTrace(label)
		};
	}
	/**
	* 获取一页微博点赞者（D8）。
	*
	* 端点采用 `m.weibo.cn/api/attitudes/show`：网页端 `ajax/statuses/likeShow` 目前恒返回空数组
	* （见 `likersSpec` 注释）。**上游只接受数字 mid**（如 `tweet.id`），因此传入
	* mblogId / 微博 URL 时会自动用 `statuses/show` 解析一次数字 mid。
	*
	* @param mblogId 微博 id：数字 mid / mblogId / 微博状态 URL（自动解析为 mid）
	* @param options 分页选项
	* @returns 归一化点赞者 + 下一页页码
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async likers(mblogId, options = {}) {
		return await loadLikersPage(this.likersSource(), mblogId, options);
	}
	/**
	* 流式获取微博点赞者（page 游标 + 跨页按用户 id 去重）。
	*
	* 入参支持数字 mid / mblogId / 微博状态 URL；非数字形态会在开始时解析一次 mid。
	* 停止条件（任一命中）：空页（越界页 `data: null`）、整页重复、达到 `total_number`、`maxPages`。
	*
	* @example
	* for await (const liker of sdk.tweets.streamLikers('5355873276528697', { maxPages: 2 })) {
	*   console.log(liker.id, liker.name)
	* }
	*/
	async *streamLikers(mblogId, options = {}) {
		yield* streamLikersFrom(this.likersSource(), mblogId, options);
	}
	likersSource() {
		return {
			resolveMid: (input) => this.resolveTweetMid(input),
			fetchPage: (id, page) => this.request(likersSpec, {
				id,
				page
			}),
			emitNormalizeDone: ({ count, durationMs }) => this.emitTelemetry({
				event_name: "normalize_done",
				timestamp: Date.now(),
				trace_id: this.newTraceId(),
				model: "TweetLiker",
				count,
				duration_ms: durationMs
			})
		};
	}
	/**
	* 流式遍历一条微博的评论（`max_id` 游标 + 按评论 id 去重）。
	*
	* 入参支持 mblogId / 数字 mid / 微博状态 URL。只产出顶层评论；楼中楼仍在
	* `comment.replies` 中。停止条件（任一命中）：
	* 空页、整页重复、`max_id` 缺失 / 为 0 / 不前进、`maxPages`。
	*
	* 注意：上游 `total_number` 包含楼中楼（以及可能不可见的评论），不能作为停止条件；
	* hot 排序可能先返回空页（此时 `max_id` 仍非 0），按空页停止即可。
	*
	* @example
	* for await (const comment of sdk.tweets.streamComments('QqsYymYOS', { maxPages: 3 })) {
	*   console.log(comment.id, comment.text)
	* }
	*/
	async *streamComments(mblogId, options = {}) {
		const normalized = normalizeTweetIdInput(mblogId);
		const id = await this.resolveCommentsId(normalized, options);
		yield* streamCommentPagesFrom(normalized, options, (cursor) => this.fetchRawComments(id, {
			maxId: cursor,
			count: options.count,
			flow: options.flow,
			uid: options.uid
		}));
	}
	/**
	* 流式遍历一条一级评论下的二级评论（D13，`is_reply=1` + `fetch_level=1`，请求 `id=<一级评论 id>`）。
	*
	* 与 `streamComments` 共享分页 / 去重 / 停止语义；固定 `fetch_level: 1`。
	* `mblogId` 支持 mblogId / 数字 mid / 微博状态 URL；`rootCommentId` 必须是一级评论 id。
	*
	* @example
	* for await (const reply of sdk.tweets.streamReplies('QqsYymYOS', 'rootCommentId')) {
	*   console.log(reply.id, reply.text)
	* }
	*/
	async *streamReplies(mblogId, rootCommentId, options = {}) {
		const normalized = normalizeTweetIdInput(mblogId);
		yield* streamCommentPagesFrom(normalized, options, (cursor) => this.fetchRawReplies(normalized, rootCommentId, {
			maxId: cursor,
			count: options.count,
			flow: options.flow,
			uid: options.uid
		}));
	}
	/**
	* 流式遍历一条微博的转发（page 游标 + 按转发微博 mblogId 去重）。
	*
	* 入参支持 mblogId / 数字 mid / 微博状态 URL。
	* 停止条件（任一命中）：空页、整页重复、达到 `total_number`、`maxPages`。
	*
	* @example
	* for await (const repost of sdk.tweets.streamReposts('QqsYymYOS', { maxPages: 2 })) {
	*   console.log(repost.mblogId, repost.user.name)
	* }
	*/
	async *streamReposts(mblogId, options = {}) {
		yield* streamRepostsFrom(this.repostsSource(), mblogId, options);
	}
	repostsSource() {
		return { fetchPage: (mblogId, options) => this.fetchRawReposts(mblogId, options) };
	}
};
//#endregion
//#region src/services/public/userArchive/complete.ts
function dedupeById(items) {
	const seen = /* @__PURE__ */ new Set();
	const out = [];
	for (const item of items) {
		if (item.id) {
			if (seen.has(item.id)) continue;
			seen.add(item.id);
		}
		out.push(item);
	}
	return out;
}
const REPLY_CONCURRENCY = 4;
async function mapWithConcurrency(items, limit, worker) {
	let next = 0;
	const runners = Array.from({ length: Math.min(limit, items.length) }, async () => {
		while (true) {
			const index = next;
			next += 1;
			if (index >= items.length) return;
			await worker(items[index]);
		}
	});
	await Promise.all(runners);
}
/** 拉取一条微博的全部一级评论，并按需展开每条评论的楼中楼。 */
async function collectComments(deps, tweet, options, issues) {
	if (!options.includeComments) return [];
	if (tweet.stats.comments <= 0) return [];
	const flow = options.commentOrder === "hot" ? 0 : 1;
	const comments = [];
	try {
		for await (const comment of deps.streamComments(tweet.id, {
			flow,
			...options.maxComments === void 0 ? {} : { maxItems: options.maxComments },
			...options.maxCommentPages === void 0 ? {} : { maxPages: options.maxCommentPages }
		})) comments.push(comment);
	} catch (error) {
		issues.push(toUserArchiveIssue("comments", error, { mblogId: tweet.mblogId }));
	}
	if (!options.includeReplies) return comments;
	await mapWithConcurrency(comments, REPLY_CONCURRENCY, async (comment) => {
		const inline = comment.replies ?? [];
		const expected = comment.totalReplies ?? 0;
		if (inline.length === 0 && expected <= 0) return;
		const fetched = [];
		try {
			for await (const reply of deps.streamReplies(tweet.id, comment.id, {
				flow,
				...options.maxReplies === void 0 ? {} : { maxItems: options.maxReplies },
				...options.maxReplyPages === void 0 ? {} : { maxPages: options.maxReplyPages }
			})) fetched.push(reply);
		} catch (error) {
			issues.push(toUserArchiveIssue("replies", error, {
				mblogId: tweet.mblogId,
				commentId: comment.id
			}));
		}
		const merged = dedupeById([...inline, ...fetched]);
		if (merged.length > 0) comment.replies = merged;
	});
	return comments;
}
/** 拉取一条微博的转发列表；与详情 / 评论互不依赖。 */
async function collectReposts(deps, tweet, options, issues) {
	const reposts = [];
	if (tweet.stats.reposts <= 0) return reposts;
	try {
		for await (const repost of deps.streamReposts(tweet.mblogId, {
			...options.maxReposts === void 0 ? {} : { maxItems: options.maxReposts },
			...options.maxRepostPages === void 0 ? {} : { maxPages: options.maxRepostPages }
		})) reposts.push(repost);
	} catch (error) {
		issues.push(toUserArchiveIssue("reposts", error, { mblogId: tweet.mblogId }));
	}
	return reposts;
}
/** 补全单条微博：详情 + 长文 + 评论区（+ 可选转发列表），三个子请求并行。 */
async function completeUserArchiveTweet(deps, base, options) {
	const issues = [];
	const record = {
		mblogId: base.mblogId,
		source: "timeline",
		tweet: base,
		comments: []
	};
	const detailTask = deps.enrich(base.mblogId).then((detail) => detail.tweet).catch((error) => {
		issues.push(toUserArchiveIssue("detail", error, { mblogId: base.mblogId }));
	});
	const commentsTask = collectComments(deps, base, options, issues);
	const repostsTask = options.includeReposts ? collectReposts(deps, base, options, issues) : Promise.resolve(void 0);
	const [detail, comments, reposts] = await Promise.all([
		detailTask,
		commentsTask,
		repostsTask
	]);
	if (detail) record.tweet = detail;
	record.comments = comments;
	if (reposts !== void 0) record.reposts = reposts;
	return {
		tweet: record,
		issues
	};
}
//#endregion
//#region src/services/public/userArchive/slices.ts
const DAY_SECONDS = 86400;
/** 把 [since, until] 切成连续、无重叠、无空洞的固定窗口；0 表示不拆分。 */
function planUserArchiveSlices(since, until, sliceDays) {
	const chunk = sliceDays * DAY_SECONDS;
	if (sliceDays <= 0 || until - since + 1 <= chunk) return [{
		index: 0,
		key: `s000-${since}-${until}`,
		since,
		until
	}];
	const slices = [];
	for (let start = since; start <= until; start += chunk) {
		const end = Math.min(until, start + chunk - 1);
		const index = slices.length;
		slices.push({
			index,
			key: `s${String(index).padStart(3, "0")}-${start}-${end}`,
			since: start,
			until: end
		});
	}
	return slices;
}
//#endregion
//#region src/services/public/userArchive/config.ts
const WEIBO_EPOCH = "2009-08-14";
function configError(field, value, reason) {
	return new InvalidConfigError(`Invalid ${field}: ${JSON.stringify(value)}. ${reason}`, {
		field,
		value,
		reason
	});
}
/** 非负整数；`0` 与缺省都表示「不限制」。 */
function positiveInt(value, field) {
	if (value === void 0 || value === null) return void 0;
	if (typeof value === "string" && value.trim() === "") return void 0;
	const parsed = typeof value === "number" ? value : Number(value);
	if (!Number.isInteger(parsed) || parsed < 0) throw configError(field, value, "Expected a non-negative integer.");
	return parsed === 0 ? void 0 : parsed;
}
/** 页数上限：缺省用默认值，`0` 表示不限。 */
function pageLimit(value, fallback, field) {
	if (value === void 0 || value === null) return fallback;
	if (typeof value === "string" && value.trim() === "") return fallback;
	const parsed = typeof value === "number" ? value : Number(value);
	if (!Number.isInteger(parsed) || parsed < 0) throw configError(field, value, "Expected a non-negative integer (0 = all pages).");
	return parsed === 0 ? void 0 : parsed;
}
function resolveUserArchiveConcurrency(value) {
	if (value === void 0 || !Number.isFinite(value)) return 6;
	if (value < 1) throw configError("concurrency", value, `Expected an integer >= 1 (max 32).`);
	return Math.min(32, Math.floor(value));
}
function resolveUserArchiveResume(value) {
	if (value === void 0 || value === null || value === "") return "strict";
	if (value === "strict" || value === "merge") return value;
	throw configError("resume", value, "Expected \"strict\" or \"merge\".");
}
function resolveUserArchiveSliceDays(value) {
	if (value === void 0 || !Number.isFinite(value)) return 30;
	if (value < 0 || value > 3660 || !Number.isInteger(value)) throw configError("sliceDays", value, "Expected an integer between 0 and 3660.");
	return value;
}
function parseCommentOrder(value) {
	if (value === void 0) return "time";
	if (value === "time" || value === "hot") return value;
	throw configError("commentOrder", value, "Expected \"time\" or \"hot\".");
}
/** 把 SDK 选项解析成可持久化、可比较的运行配置。 */
function buildUserArchiveConfig(uid, options) {
	const sinceInput = options.since === void 0 ? WEIBO_EPOCH : String(options.since);
	const untilInput = options.until === void 0 ? String(Math.floor(Date.now() / 1e3)) : String(options.until);
	const sinceUnix = resolveTimeInput(sinceInput, {
		boundary: "start",
		field: "since"
	});
	const untilUnix = resolveTimeInput(untilInput, {
		boundary: "end",
		field: "until"
	});
	if (sinceUnix > untilUnix) throw configError("since", sinceInput, `--since (${sinceInput}) must not be later than until (${untilInput}).`);
	const contentOptions = {
		includeComments: options.includeComments ?? true,
		includeReplies: options.includeReplies ?? true,
		includeReposts: options.includeReposts ?? false,
		commentOrder: parseCommentOrder(options.commentOrder),
		maxComments: positiveInt(options.maxComments, "maxComments"),
		maxCommentPages: pageLimit(options.maxCommentPages, 2, "maxCommentPages"),
		maxReplies: positiveInt(options.maxReplies, "maxReplies"),
		maxReplyPages: pageLimit(options.maxReplyPages, 2, "maxReplyPages"),
		maxReposts: positiveInt(options.maxReposts, "maxReposts"),
		maxRepostPages: positiveInt(options.maxRepostPages, "maxRepostPages")
	};
	return {
		uid,
		range: {
			since: {
				input: sinceInput,
				unix: sinceUnix
			},
			until: {
				input: untilInput,
				unix: untilUnix
			}
		},
		sliceDays: resolveUserArchiveSliceDays(options.sliceDays),
		options: contentOptions
	};
}
/**
* 续跑时用 journal 里的配置补齐未显式传入的选项。
*
* `strict` 连范围一起沿用，保证与 journal 可比较；`merge` 只沿用内容选项和切片天数，
* 范围按本次传入值 / 默认值重新解析，这样「最近 N 天」这类相对范围每次都能推进。
*/
function applyUserArchiveResumeDefaults(options, existing, resume = "strict") {
	if (!existing) return options;
	const inheritRange = resume === "strict";
	return {
		...options,
		...inheritRange ? { since: options.since ?? existing.range.since.input } : {},
		...inheritRange ? { until: options.until ?? existing.range.until.input } : {},
		sliceDays: options.sliceDays ?? existing.sliceDays,
		includeComments: options.includeComments ?? existing.options.includeComments,
		includeReplies: options.includeReplies ?? existing.options.includeReplies,
		includeReposts: options.includeReposts ?? existing.options.includeReposts,
		commentOrder: options.commentOrder ?? existing.options.commentOrder,
		maxComments: options.maxComments ?? existing.options.maxComments,
		maxCommentPages: options.maxCommentPages ?? existing.options.maxCommentPages ?? 0,
		maxReplies: options.maxReplies ?? existing.options.maxReplies,
		maxReplyPages: options.maxReplyPages ?? existing.options.maxReplyPages ?? 0,
		maxReposts: options.maxReposts ?? existing.options.maxReposts,
		maxRepostPages: options.maxRepostPages ?? existing.options.maxRepostPages
	};
}
function resumeError(mismatch, message, actual, expected) {
	return new ResumeMismatchError(message, {
		field: "resume",
		mismatch,
		actual,
		expected
	});
}
function assertSame(field, actual, expected) {
	if (JSON.stringify(actual) !== JSON.stringify(expected)) throw resumeError(field, `Resume config mismatch for ${field}: got ${JSON.stringify(actual)}, journal has ${JSON.stringify(expected)}. Use the original options, pass resume: "merge" (CLI: --resume merge) to keep records, or clear the store before starting over.`, actual, expected);
}
/**
* 续跑时校验 journal 与本次配置。
*
* `strict` 要求 uid / 范围 / 切片天数 / 内容选项 / 切片计划全部一致；
* `merge` 只校验 uid —— 账号不能混归档，范围与选项可以变。
*/
function validateUserArchiveResume(meta, config, resume = "strict") {
	if (meta.config.uid !== config.uid) throw resumeError("uid", `Journal belongs to uid ${meta.config.uid}, got ${config.uid}. Clear the store before archiving another account.`, config.uid, meta.config.uid);
	if (resume === "merge") return;
	assertSame("since", config.range.since.unix, meta.config.range.since.unix);
	assertSame("until", config.range.until.unix, meta.config.range.until.unix);
	assertSame("sliceDays", config.sliceDays, meta.config.sliceDays);
	assertSame("options", config.options, meta.config.options);
	const planned = planUserArchiveSlices(config.range.since.unix, config.range.until.unix, config.sliceDays);
	if (!(planned.length === meta.slices.length && planned.every((slice, index) => slice.key === meta.slices[index].key))) throw resumeError("slices", "Resume slice plan does not match the journal. Pass resume: \"merge\" (CLI: --resume merge) to keep records and re-plan the slices, or clear the store to start over.", planned.map((slice) => slice.key), meta.slices.map((slice) => slice.key));
}
/**
* `merge` 续跑：用新配置重建 meta，保留用户快照与 createdAt，切片计划按新范围重算。
* 进度（totals）只保留 key 仍存在的部分，其余切片重新枚举。
*/
function mergeUserArchiveMeta(meta, config) {
	const slices = planUserArchiveSlices(config.range.since.unix, config.range.until.unix, config.sliceDays);
	const keys = new Set(slices.map((slice) => slice.key));
	const totals = Object.fromEntries(Object.entries(meta.totals ?? {}).filter(([key]) => keys.has(key)));
	return {
		type: "meta",
		schema: USER_ARCHIVE_JOURNAL_SCHEMA,
		createdAt: meta.createdAt,
		config,
		slices,
		user: meta.user,
		...Object.keys(totals).length === 0 ? {} : { totals }
	};
}
//#endregion
//#region src/services/public/UserArchiveService.ts
function createLimiter(limit) {
	let active = 0;
	const waiting = [];
	const acquire = () => new Promise((resolve) => {
		if (active < limit) {
			active += 1;
			resolve();
			return;
		}
		waiting.push(() => {
			active += 1;
			resolve();
		});
	});
	const release = () => {
		active -= 1;
		waiting.shift()?.();
	};
	return async (task) => {
		await acquire();
		try {
			return await task();
		} finally {
			release();
		}
	};
}
async function runPool(items, limit, worker, shouldStop = () => false) {
	let next = 0;
	const runners = Array.from({ length: Math.min(limit, items.length) }, async () => {
		while (!shouldStop()) {
			const index = next;
			next += 1;
			if (index >= items.length) return;
			await worker(items[index]);
		}
	});
	await Promise.all(runners);
}
/**
* 范围 + 深度归档一个用户：按日期切片枚举、逐条补全、可断点续跑。
*
* 与 `ArchiveService.streamArchive` 的分工：
* - `streamArchive` 负责单账号的完整镜像（timeline / likes / favorites / media）；
* - `UserArchiveService` 负责「指定范围 + 单条深度补全 + 单文件产出」，复用前者的切片枚举能力。
*/
var UserArchiveService = class {
	deps;
	constructor(deps) {
		this.deps = deps;
	}
	/**
	* 流式执行一次范围归档。
	*
	* 事件顺序：`meta` → 每个切片 `slice-start` / `record*` / `issue*` / `slice-done` → `done`。
	* 运行期错误会转成 `issue` 事件并继续（致命错误停止后续切片）；配置 / 访客模式错误在首次迭代前抛出。
	*/
	async *stream(uid, options = {}) {
		if (this.deps.authMode === "guest") throw new InvalidConfigError("Guest mode cannot run a full user archive: anonymous m.weibo.cn lists are first-page only. Provide a signed-in cookie for archive, or read individual posts/comments instead.", {
			field: "userArchive",
			authMode: "guest",
			uid
		});
		const resume = resolveUserArchiveResume(options.resume);
		const store = options.store ?? createMemoryUserArchiveStore();
		let meta = await store.loadMeta();
		const config = buildUserArchiveConfig(uid, applyUserArchiveResumeDefaults(options, meta?.config, resume));
		const concurrency = resolveUserArchiveConcurrency(options.concurrency);
		if (meta) {
			validateUserArchiveResume(meta, config, resume);
			if (resume === "merge") meta = await this.refreshMetaUser(mergeUserArchiveMeta(meta, config), store, true);
			else meta = await this.refreshMetaUser(meta, store);
		} else {
			const user = await this.deps.getUser(uid);
			meta = {
				type: "meta",
				schema: USER_ARCHIVE_JOURNAL_SCHEMA,
				createdAt: (/* @__PURE__ */ new Date()).toISOString(),
				config,
				slices: planUserArchiveSlices(config.range.since.unix, config.range.until.unix, config.sliceDays),
				user
			};
			await store.saveMeta(meta);
		}
		yield {
			type: "meta",
			meta
		};
		const runConfig = meta.config;
		const slices = meta.slices;
		const loadedSlices = await store.loadSlices();
		const sliceStates = new Map(loadedSlices.map((state) => [state.slice.key, state]));
		const recordIndex = await loadUserArchiveRecordIndex(store);
		const completed = recordIndex.completed;
		const retryTargets = recordIndex.retryTargets;
		const attempted = /* @__PURE__ */ new Set();
		const limit = createLimiter(concurrency);
		const traceId = `${Date.now()}-user-archive-${uid}`;
		const sliceTotals = new Map(Object.entries(meta.totals ?? {}));
		const sliceIndexByKey = new Map(slices.map((slice) => [slice.key, slice.index]));
		const overallTotal = () => {
			if (sliceTotals.size === 0) return void 0;
			let total = 0;
			for (const value of sliceTotals.values()) total += value;
			return total > 0 ? total : void 0;
		};
		let fatalError;
		let processed = completed.size;
		const report = async (progress) => {
			const sliceIndex = sliceIndexByKey.get(progress.slice);
			const payload = {
				...progress,
				overallTotal: overallTotal(),
				sliceTotal: slices.length,
				...sliceIndex === void 0 ? {} : { sliceIndex }
			};
			try {
				await options.onProgress?.(payload);
			} catch {}
			try {
				await this.deps.telemetry?.emit({
					event_name: "user_archive_progress",
					timestamp: Date.now(),
					trace_id: traceId,
					uid,
					slice: payload.slice,
					phase: payload.phase,
					processed: payload.processed,
					source: payload.source,
					page: payload.page,
					total: payload.total,
					remaining: payload.remaining,
					overall_total: payload.overallTotal,
					slice_index: payload.sliceIndex,
					slice_total: payload.sliceTotal
				});
			} catch {}
		};
		const reportIssue = async (issue, slice) => {
			try {
				await options.onIssue?.(issue, slice?.key);
			} catch {}
			try {
				await this.deps.telemetry?.emit({
					event_name: "user_archive_item_error",
					timestamp: Date.now(),
					trace_id: traceId,
					uid,
					slice: slice?.key,
					stage: issue.stage,
					mblogId: issue.mblogId,
					commentId: issue.commentId,
					error_code: issue.code,
					error_level: issue.level === "transport" || issue.level === "protocol" || issue.level === "business" || issue.level === "storage" ? issue.level : void 0,
					error_retryable: issue.retryable,
					error_name: issue.code,
					error_message: issue.message
				});
			} catch {}
		};
		const commit = async (pending) => {
			const { tweet, issues } = await pending.task;
			const entry = {
				slice: pending.slice,
				mblogId: pending.mblogId,
				record: tweet,
				issues,
				...pending.checkpoint === void 0 ? {} : { checkpoint: pending.checkpoint }
			};
			await store.appendRecord(entry);
			recordIndex.add(entry);
			processed += 1;
			try {
				await options.onRecord?.(entry);
			} catch {}
			await report({
				uid,
				slice: pending.slice,
				phase: "complete",
				processed
			});
			return entry;
		};
		const runCompletion = (tweet) => limit(async () => {
			const result = await completeUserArchiveTweet({
				enrich: this.deps.enrich,
				streamComments: this.deps.streamComments,
				streamReplies: this.deps.streamReplies,
				streamReposts: this.deps.streamReposts
			}, tweet, runConfig.options);
			return {
				tweet: result.tweet,
				issues: result.issues
			};
		});
		for (const slice of slices) {
			if (fatalError !== void 0 || options.signal?.aborted) break;
			const state = sliceStates.get(slice.key);
			if (state?.done) {
				yield {
					type: "slice-start",
					slice,
					resumed: true
				};
				await report({
					uid,
					slice: slice.key,
					phase: "slice-done",
					processed
				});
				yield {
					type: "slice-done",
					slice: slice.key
				};
				continue;
			}
			yield {
				type: "slice-start",
				slice,
				resumed: state?.checkpoint !== void 0
			};
			await report({
				uid,
				slice: slice.key,
				phase: "enumerate",
				processed
			});
			const sliceIssues = [];
			const pending = [];
			try {
				for await (const item of this.deps.streamArchive(uid, {
					timelineSource: "search",
					since: slice.since,
					until: slice.until,
					...runConfig.sliceDays <= 0 ? {} : { sliceWindow: slice.until - slice.since + 1 },
					includeReposts: false,
					includeFavorites: false,
					includeComments: false,
					...state?.checkpoint === void 0 ? {} : { checkpoint: state.checkpoint },
					onProgress: async (progress) => {
						if (progress.total !== void 0 && sliceTotals.get(slice.key) !== progress.total) {
							sliceTotals.set(slice.key, progress.total);
							meta.totals = Object.fromEntries(sliceTotals);
							try {
								await store.saveMeta(meta);
							} catch {}
						}
						await report({
							uid,
							slice: slice.key,
							phase: "enumerate",
							processed,
							source: progress.source,
							page: progress.page,
							total: progress.total,
							remaining: progress.remaining
						});
					},
					onItemError: (error, context) => {
						const stage = context.stage === "comments" ? "comments" : context.stage === "reposts" ? "reposts" : "timeline";
						sliceIssues.push(toUserArchiveIssue(stage, error, { mblogId: context.mblogId ?? context.parentMblogId }));
					}
				})) {
					if (options.signal?.aborted) break;
					if (item.source !== "timeline" || !item.tweet || !item.mblogId) continue;
					const tweet = item.tweet;
					if (completed.has(item.mblogId)) {
						if (item.checkpoint !== void 0) await store.saveCheckpoint(slice, item.checkpoint);
						continue;
					}
					if (attempted.has(item.mblogId)) continue;
					if (!withinUserArchiveRange(tweet, runConfig.range.since.unix, runConfig.range.until.unix)) {
						if (item.checkpoint !== void 0) await store.saveCheckpoint(slice, item.checkpoint);
						continue;
					}
					attempted.add(item.mblogId);
					pending.push({
						mblogId: item.mblogId,
						slice: slice.key,
						...item.checkpoint === void 0 ? {} : { checkpoint: item.checkpoint },
						task: runCompletion(tweet)
					});
					if (pending.length >= concurrency) yield {
						type: "record",
						entry: await commit(pending.shift())
					};
				}
			} catch (error) {
				if (isFatalUserArchiveError(error)) fatalError ??= error;
				sliceIssues.push(toUserArchiveIssue("timeline", error));
			} finally {
				while (pending.length > 0) try {
					yield {
						type: "record",
						entry: await commit(pending.shift())
					};
				} catch (error) {
					fatalError ??= error;
					sliceIssues.push(toUserArchiveIssue("detail", error));
				}
			}
			for (const issue of sliceIssues) {
				await store.appendIssue(issue, slice);
				await reportIssue(issue, slice);
				yield {
					type: "issue",
					slice: slice.key,
					issue
				};
			}
			if (fatalError === void 0) {
				await store.markSliceDone(slice);
				await report({
					uid,
					slice: slice.key,
					phase: "slice-done",
					processed
				});
				yield {
					type: "slice-done",
					slice: slice.key
				};
			} else break;
		}
		const retryEntries = [];
		if (fatalError === void 0 && !options.signal?.aborted) await runPool([...retryTargets.values()].filter((entry) => !attempted.has(entry.mblogId)), concurrency, async (entry) => {
			if (attempted.has(entry.mblogId)) return;
			attempted.add(entry.mblogId);
			const { tweet, issues } = await runCompletion(entry.record.tweet);
			const line = {
				slice: entry.slice,
				mblogId: entry.mblogId,
				record: tweet,
				issues
			};
			await store.appendRecord(line);
			recordIndex.add(line);
			processed += 1;
			try {
				await options.onRecord?.(line);
			} catch {}
			retryEntries.push(line);
		}, () => fatalError !== void 0);
		for (const entry of retryEntries) yield {
			type: "record",
			entry
		};
		const finalIssues = await store.loadIssues();
		const stats = recordIndex.stats();
		const aborted = options.signal?.aborted === true;
		const allIssues = dedupeUserArchiveIssues([
			...finalIssues,
			...aborted ? [{
				stage: "timeline",
				code: "ABORTED",
				message: "Archive aborted by signal."
			}] : [],
			...fatalError === void 0 ? [] : [toUserArchiveIssue("timeline", fatalError)],
			...recordIndex.issues()
		]);
		const complete = !aborted && fatalError === void 0 && allIssues.length === 0;
		const estimatedTotal = overallTotal();
		const coverage = estimatedTotal === void 0 ? void 0 : Math.min(1, stats.tweets / estimatedTotal);
		yield {
			type: "done",
			summary: {
				uid,
				tweets: stats.tweets,
				comments: stats.comments,
				replies: stats.replies,
				errors: allIssues.length,
				complete,
				...estimatedTotal === void 0 ? {} : { estimatedTotal },
				...coverage === void 0 ? {} : { coverage }
			}
		};
	}
	/**
	* 执行一次范围归档并返回完整 `ArchiveFile`。
	*
	* 与 `stream()` 一样，运行期失败进入 `file.errors` 并返回 `complete: false`；
	* 只有配置错误 / 访客模式在开始前抛出。
	*/
	async run(uid, options = {}) {
		const store = options.store ?? createMemoryUserArchiveStore();
		let meta;
		for await (const event of this.stream(uid, {
			...options,
			store
		})) if (event.type === "meta") meta = event.meta;
		if (!meta) throw new InvalidConfigError("User archive did not produce a meta record.", {
			field: "userArchive",
			uid
		});
		const records = await store.loadRecords();
		const issues = await store.loadIssues();
		const { file, complete, summary } = assembleUserArchive({
			meta,
			records,
			issues,
			...options.signal?.aborted ? { aborted: true } : {}
		});
		return {
			file,
			complete,
			summary,
			user: meta.user
		};
	}
	/**
	* 续跑时刷新用户信息；失败则沿用 journal 里的快照。
	*
	* `persist` 用于 `merge` 重建后的 meta：即使用户信息刷新失败，新的切片计划也必须落盘。
	*/
	async refreshMetaUser(meta, store, persist = false) {
		try {
			const user = await this.deps.getUser(meta.config.uid);
			const next = {
				...meta,
				user
			};
			await store.saveMeta(next);
			return next;
		} catch {
			if (persist) await store.saveMeta(meta);
			return meta;
		}
	}
};
//#endregion
//#region src/models/data/Group.ts
function firstString(...values) {
	for (const value of values) {
		if (typeof value === "string" && value.length > 0) return value;
		if (typeof value === "number" && Number.isFinite(value)) return String(value);
	}
}
/**
* 拍平 `/ajax/feed/allGroups` 的分类结构（`groups[].group[]`），按 `gid` 去重。
*
* 纯函数；缺失 `gid` 的条目会跳过（无法作为稳定标识）。
*/
function normalizeUserGroups(raw) {
	const out = [];
	const seen = /* @__PURE__ */ new Set();
	for (const category of raw.groups) for (const group of category.group) {
		const id = firstString(group.gid);
		if (id === void 0 || seen.has(id)) continue;
		seen.add(id);
		const item = {
			id,
			title: group.title ?? ""
		};
		if (category.title !== void 0) item.category = category.title;
		if (group.count !== void 0) item.count = group.count;
		const type = firstString(group.type);
		if (type !== void 0) item.type = type;
		if (group.apipath !== void 0) item.apiPath = group.apipath;
		out.push(item);
	}
	return out;
}
/**
* 归一化 `/ajax/mblog/querygroup` 的 `data.join_groups`，按 `id` 去重。
*
* 纯函数；`name` 为空时退回 `system_name`，两者都为空则保留空串（仍可用 id 标识）。
*/
function normalizeMblogGroups(raw) {
	const out = [];
	const seen = /* @__PURE__ */ new Set();
	for (const group of raw.data.join_groups) {
		const id = firstString(group.id);
		if (id === void 0 || seen.has(id)) continue;
		seen.add(id);
		const item = {
			id,
			name: firstString(group.name, group.system_name) ?? ""
		};
		if (group.system_name !== void 0) item.systemName = group.system_name;
		if (group.page_objectid !== void 0) item.pageObjectId = group.page_objectid;
		out.push(item);
	}
	return out;
}
//#endregion
//#region src/services/endpoints/groups.ts
const IdSchema = union([string(), number()]);
const FeedGroupItemSchema = object({
	gid: IdSchema.optional(),
	uid: IdSchema.optional(),
	title: string().optional(),
	navigation_title: string().optional(),
	count: number().optional(),
	type: IdSchema.optional(),
	sysgroup: number().optional(),
	apipath: string().optional(),
	is_unread: number().optional()
}).loose();
const FeedGroupsArgsSchema = object({}).strict();
/**
* `GET /ajax/feed/allGroups`（D11）。
*
* 真实 fixture：`feed_groups.json`。顶层 `groups[]` 是分组分类（默认分组 / 我的分组 / 订阅分组 / 我的频道），
* 每个分类下 `group[]` 才是真正的分组；`type` 可能为 string 或 number。
*/
const FeedGroupsResponseSchema = object({
	ok: number(),
	groups: array(object({
		title: string().optional(),
		group_type: number().optional(),
		group: array(FeedGroupItemSchema)
	}).loose()),
	total_number: number().optional(),
	fetch_hot: union([string(), number()]).optional(),
	is_new_segment: union([string(), number()]).optional(),
	feed_default: number().optional(),
	trans_param: string().optional()
}).loose();
/** `GET /ajax/mblog/querygroup`（D11）：`data.join_groups` 为当前账号加入的微博分组。 */
const MblogGroupsArgsSchema = object({ gid: IdSchema.optional() }).strict();
const MblogGroupsResponseSchema = object({
	ok: number(),
	data: object({
		total: number().optional(),
		join_groups: array(object({
			page_objectid: string().optional(),
			name: string().optional(),
			system_name: string().optional(),
			id: IdSchema.optional()
		}).loose()),
		result: unknown().optional(),
		ts: number().optional()
	}).loose()
}).loose();
const feedGroupsSpec = defineEndpoint({
	resourceType: "FEED_GROUPS",
	endpoint: "ajax/feed/allGroups",
	argsSchema: FeedGroupsArgsSchema,
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/feed/allGroups",
		headers: { referer: "https://weibo.com/" }
	}),
	auth: "none",
	okPolicy: { mode: "require_ok_1" },
	schema: FeedGroupsResponseSchema
});
const mblogGroupsSpec = defineEndpoint({
	resourceType: "MBLOG_GROUPS",
	endpoint: "ajax/mblog/querygroup",
	argsSchema: MblogGroupsArgsSchema,
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/mblog/querygroup",
		headers: { referer: "https://weibo.com/" }
	}),
	auth: "cookie",
	okPolicy: { mode: "require_ok_1" },
	schema: MblogGroupsResponseSchema
});
//#endregion
//#region src/services/endpoints/mentions.ts
const CursorSchema = union([number(), string()]);
const mentionsSpec = defineEndpoint({
	resourceType: "MENTIONS_STATUSES",
	endpoint: "ajax/statuses/mentions",
	argsSchema: object({
		max_id: number().optional(),
		page: number().optional()
	}).strict(),
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/statuses/mentions",
		headers: { referer: "https://weibo.com/" }
	}),
	okPolicy: { mode: "require_ok_1" },
	schema: object({
		ok: number(),
		data: object({
			statuses: array(MyMBlogItemSchema),
			previous_cursor: CursorSchema.optional(),
			next_cursor: CursorSchema.optional(),
			total_number: number().optional(),
			hasvisible: boolean().optional(),
			interval: number().optional()
		}).loose()
	}).loose()
});
//#endregion
//#region src/services/endpoints/user.ts
const UserInfoArgsSchema = object({
	uid: string(),
	scene: string().optional()
}).strict();
const UserDetailsArgsSchema = object({ uid: string() }).strict();
const LabelModeSchema = object({
	word_color: string().optional(),
	background_color: string().optional()
}).loose();
const LabelDescSchema = object({
	name: string().optional(),
	normal_mode: LabelModeSchema.optional(),
	dark_mode: LabelModeSchema.optional(),
	scheme_url: string().optional()
}).loose();
const UserInfoResponseSchema = object({
	ok: number(),
	data: object({ user: object({
		id: number().optional(),
		idstr: string().optional(),
		screen_name: string().optional(),
		avatar_hd: string().optional(),
		avatar_large: string().optional(),
		profile_image_url: string().optional(),
		cover_image_phone: string().optional(),
		profile_url: string().optional(),
		description: string().optional(),
		location: string().optional(),
		gender: string().optional(),
		verified: boolean().optional(),
		verified_type: number().optional(),
		verified_reason: string().optional(),
		followers_count: number().optional(),
		friends_count: number().optional(),
		statuses_count: number().optional(),
		svip: number().optional(),
		mbrank: number().optional()
	}).loose() }).loose()
}).loose();
const UserDetailsResponseSchema = object({
	ok: number(),
	data: object({
		created_at: string().optional(),
		desc_text: string().optional(),
		ip_location: string().optional(),
		gender: string().optional(),
		birthday: string().optional(),
		description: string().optional(),
		education: object({ school: string().optional() }).loose().optional(),
		sunshine_credit: object({ level: string().optional() }).loose().optional(),
		followers: object({ total_number: number().optional() }).loose().optional(),
		label_desc: array(LabelDescSchema).optional(),
		verified_url: string().optional(),
		friend_info: string().optional(),
		links: array(object({
			title: string().optional(),
			url: string().optional()
		}).loose()).optional(),
		real_name: object({
			name: string().optional(),
			career: string().optional()
		}).loose().optional(),
		company: string().optional(),
		career: object({ company: string().optional() }).loose().optional(),
		hometown: string().optional()
	}).loose()
}).loose();
const userInfoSpec = defineEndpoint({
	resourceType: "USER_INFO",
	endpoint: "ajax/profile/info",
	argsSchema: UserInfoArgsSchema,
	buildResource: ({ uid }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/profile/info",
		headers: { referer: `https://weibo.com/u/${uid}` }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: UserInfoResponseSchema
});
const userDetailsSpec = defineEndpoint({
	resourceType: "USER_DETAILS",
	endpoint: "ajax/profile/detail",
	argsSchema: UserDetailsArgsSchema,
	buildResource: ({ uid }) => ({
		method: "GET",
		url: "https://weibo.com/ajax/profile/detail",
		headers: { referer: `https://weibo.com/u/${uid}` }
	}),
	auth: "guest",
	okPolicy: { mode: "require_ok_1" },
	schema: UserDetailsResponseSchema
});
const myDetailsSpec = defineEndpoint({
	argsSchema: object({}).strict(),
	resourceType: "USER_DETAILS",
	endpoint: "ajax/profile/detail",
	buildResource: () => ({
		method: "GET",
		url: "https://weibo.com/ajax/profile/detail",
		headers: { referer: "https://weibo.com/" }
	}),
	auth: "cookie",
	okPolicy: {
		mode: "require_ok_1",
		notOkError: ({ endpoint, ok, message, raw }) => new WeiboSessionExpiredError("Weibo session expired or cookie is invalid.", {
			endpoint,
			ok,
			message,
			raw
		})
	},
	schema: UserDetailsResponseSchema
});
//#endregion
//#region src/services/public/UserService.ts
let normalizeSeq = 0;
/** `max_id` 归一化：接受正有限数或数字字符串，其余按「未指定」处理。 */
function normalizeMaxId(maxId) {
	if (maxId === void 0 || maxId === null) return void 0;
	const parsed = typeof maxId === "number" ? maxId : typeof maxId === "string" && maxId.trim() !== "" ? Number(maxId) : NaN;
	return Number.isFinite(parsed) && parsed > 0 ? parsed : void 0;
}
/** 页码归一化：只接受 >= 1 的有限数；其余按「未指定」处理。 */
function normalizePage(page) {
	if (page === void 0 || !Number.isFinite(page)) return void 0;
	const normalized = Math.floor(page);
	return normalized >= 1 ? normalized : void 0;
}
/** 翻页上限归一化：缺省 / 非有限数 = 不限；其余取非负整数。 */
function normalizeMaxPages(maxPages) {
	if (maxPages === void 0 || !Number.isFinite(maxPages)) return Number.POSITIVE_INFINITY;
	return Math.max(0, Math.floor(maxPages));
}
/** 游标解析：上游 `next_cursor` 声明为 number | string；非法值按 `0`（到底）处理。 */
function parseCursor(value) {
	const parsed = typeof value === "number" ? value : typeof value === "string" && value.trim() !== "" ? Number(value) : NaN;
	return Number.isFinite(parsed) ? parsed : 0;
}
/** `total_number` 实测可能缺失或为异常值；只接受有限的非负数。 */
function parseTotal(value) {
	const parsed = typeof value === "number" ? value : typeof value === "string" && value.trim() !== "" ? Number(value) : void 0;
	return parsed !== void 0 && Number.isFinite(parsed) && parsed >= 0 ? parsed : void 0;
}
/** 组装 `mentions` 参数：`max_id` 优先，其次 `page`，都不给则首屏。 */
function buildMentionArgs(options) {
	const maxId = normalizeMaxId(options.maxId);
	if (maxId !== void 0) return { max_id: maxId };
	const page = normalizePage(options.page);
	return page !== void 0 ? { page } : {};
}
/**
* 用户领域服务。
*
* 公开面走归一化路径 `getById`；`fetchRawInfo` / `fetchRawDetails` 是低层 raw 数据源，
* 供 hooks、归档与 schema 快照使用。
*
* 继承 `FetcherService`：自动处理 Cookie 注入、限流、hooks 与 Wide Events，
* 失败时抛出 `WeiboSDKError` 子类（`WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误）。
*/
var UserService = class extends FetcherService {
	/**
	* @param config SDK 配置（Cookie / 限流 / hooks / telemetry）
	* @param deps 可选依赖覆盖（axios 实例、Auth/RateLimit 服务、hooks），主要用于测试注入
	*/
	constructor(config, deps) {
		super(config, deps);
	}
	/**
	* 拉取用户信息原始响应（低层数据源，公开使用请走 `getById`）
	* @param id 用户ID (uid)
	*/
	async fetchRawInfo(id) {
		return await this.request(userInfoSpec, { uid: id });
	}
	/**
	* 拉取用户详情原始响应（低层数据源，公开使用请走 `getById`）
	* @param id 用户ID (uid)
	* @returns 未校验（passthrough）的 `ajax/profile/detail` 响应，含上游新增字段
	*/
	async fetchRawDetails(id) {
		return await this.request(userDetailsSpec, { uid: id });
	}
	/**
	* 获取当前登录用户的详情（不带 uid 参数）。
	*
	* 该接口常用于会话自检：Cookie 过期/未登录时，通常会返回 `ok !== 1`。
	*
	* 说明：内部以 `skipPreflight` 发出，避免自检请求反过来触发 SDK 自身的 lazy 自检。
	*
	* @throws `WeiboSessionExpiredError`（登录态缺失）或 `WeiboAPINotOkError` 等业务错误
	*/
	async fetchRawMyDetails() {
		return await this.request(myDetailsSpec, {}, { skipPreflight: true });
	}
	/**
	* 获取当前登录用户的资料（归一化）。
	*
	* 该端点只返回详情侧字段（IP 属地 / 教育 / 公司 / 标签等），不含昵称、头像与计数；
	* 完整资料请用 `getById(uid)`，`uid` 可从返回值的 `uid` 字段取得。
	*/
	async myDetails() {
		return normalizeSelfProfile((await this.fetchRawMyDetails()).data);
	}
	/**
	* 获取用户详情信息，返回解析后的 User 类
	*
	* 实现：并行请求 `fetchRawInfo` 与 `fetchRawDetails`，两者都成功后按 fallback 链归一化，
	* 并发出 `normalize_done` Wide Event（`model: 'User'`）。
	*
	* @param id 用户 UID（数字串或 `idstr`）
	* @returns 归一化后的 `IUser`（缺失字段为 `undefined`，不伪造默认值）
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误（任一请求失败即整体失败）
	*/
	async getById(id) {
		const traceId = `${Date.now()}-getById-${++normalizeSeq}`;
		const [info, details] = await Promise.all([this.fetchRawInfo(id), this.fetchRawDetails(id)]);
		const startAt = Date.now();
		const user = new User(info.data.user, details.data);
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: traceId,
			model: "User",
			count: 1,
			duration_ms: Date.now() - startAt
		});
		return user;
	}
	/**
	* 获取一页 `@我的微博`（D9）。
	*
	* `GET /ajax/statuses/mentions`：`max_id` 与 `page` 等价，`since_id` 被上游忽略。
	*
	* @param options 分页选项（`maxId` 优先于 `page`）
	* @returns 归一化微博 + 下一页游标
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async listMentions(options = {}) {
		const startAt = Date.now();
		const page = await this.fetchMentionPage(options);
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: this.newTraceId(),
			model: "Tweet",
			count: page.tweets.length,
			duration_ms: Date.now() - startAt
		});
		const result = {
			cursor: page.cursor,
			hasMore: page.cursor !== 0 && page.tweets.length > 0,
			tweets: page.tweets
		};
		if (page.total !== void 0) result.total = page.total;
		return result;
	}
	/**
	* 流式获取 `@我的微博`（游标自动翻页 + 跨页按 `mblogid` 去重）。
	*
	* 停止条件（任一命中）：`next_cursor === 0`、空页、游标不前进、整页重复、达到 `maxPages`。
	*
	* @example
	* for await (const tweet of sdk.users.streamMentions({ maxPages: 3 })) {
	*   console.log(tweet.mblogId, tweet.text)
	* }
	*/
	async *streamMentions(options = {}) {
		const maxPages = normalizeMaxPages(options.maxPages);
		const range = createStreamRange(options, (tweet) => tweet.createdAt);
		const seen = /* @__PURE__ */ new Set();
		let cursor = normalizeMaxId(options.maxId);
		let pageNo = normalizePage(options.page) ?? 1;
		let pagesFetched = 0;
		let processed = 0;
		let total;
		while (pagesFetched < maxPages) {
			const requestOptions = cursor !== void 0 ? { maxId: cursor } : options.page !== void 0 ? { page: pageNo } : {};
			const startAt = Date.now();
			const page = await this.fetchMentionPage(requestOptions);
			pagesFetched += 1;
			if (page.rawCount === 0) break;
			const fresh = page.tweets.filter((tweet) => {
				if (seen.has(tweet.mblogId)) return false;
				seen.add(tweet.mblogId);
				return true;
			});
			if (fresh.length === 0) break;
			for (const tweet of fresh) {
				const decision = range.decide(tweet);
				if (decision === "stop") break;
				if (decision === "skip") continue;
				processed += 1;
				yield tweet;
			}
			await this.emitTelemetry({
				event_name: "normalize_done",
				timestamp: Date.now(),
				trace_id: this.newTraceId(),
				model: "Tweet",
				count: fresh.length,
				duration_ms: Date.now() - startAt
			});
			if (page.total !== void 0) total = page.total;
			const progress = {
				cursor: page.cursor,
				page: pageNo,
				processed,
				pageSize: page.tweets.length
			};
			if (total !== void 0) progress.total = total;
			try {
				await options.onProgress?.(progress);
			} catch {}
			if (range.stopped) break;
			if (page.cursor === 0) break;
			if (cursor !== void 0 && page.cursor === cursor) break;
			cursor = page.cursor;
			pageNo += 1;
		}
	}
	/**
	* 获取关注分组（D11，`/ajax/feed/allGroups`）。
	*
	* 上游按「默认分组 / 我的分组 / 订阅分组 / 我的频道」分类，归一化后拍平，
	* 用 `category` 保留分类名。
	*
	* @returns 去重后的分组列表
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async groups() {
		const startAt = Date.now();
		const groups = normalizeUserGroups(await this.request(feedGroupsSpec, {}));
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: this.newTraceId(),
			model: "UserGroup",
			count: groups.length,
			duration_ms: Date.now() - startAt
		});
		return groups;
	}
	/**
	* 获取微博分组（D11，`/ajax/mblog/querygroup` 的 `data.join_groups`）。
	*
	* 无参数即返回当前账号加入的分组；`gid` 参数上游接受但实测不影响返回。
	*
	* @returns 去重后的微博分组列表
	* @throws `WeiboAPINotOkError` / `UnexpectedAPIResponseError` / 传输层错误
	*/
	async mblogGroups() {
		const startAt = Date.now();
		const groups = normalizeMblogGroups(await this.request(mblogGroupsSpec, {}));
		await this.emitTelemetry({
			event_name: "normalize_done",
			timestamp: Date.now(),
			trace_id: this.newTraceId(),
			model: "MblogGroup",
			count: groups.length,
			duration_ms: Date.now() - startAt
		});
		return groups;
	}
	/** 拉取一页 mentions 并做单页去重 / 游标与总数解析。 */
	async fetchMentionPage(options) {
		const raw = await this.request(mentionsSpec, buildMentionArgs(options));
		const seen = /* @__PURE__ */ new Set();
		const tweets = [];
		for (const item of raw.data.statuses) {
			const tweet = new Tweet(item);
			if (seen.has(tweet.mblogId)) continue;
			seen.add(tweet.mblogId);
			tweets.push(tweet);
		}
		return {
			tweets,
			cursor: parseCursor(raw.data.next_cursor),
			total: parseTotal(raw.data.total_number),
			rawCount: raw.data.statuses.length
		};
	}
};
//#endregion
//#region src/WeiboSDK.ts
let sdkTraceSeq = 0;
function createSdkTraceId() {
	sdkTraceSeq += 1;
	return `${Date.now()}-${sdkTraceSeq}`;
}
/**
* 自检失败是否值得缓存。
*
* 只缓存确定性失败（Cookie 失效、配置错误、协议不匹配）：这些错误重试也不会自愈。
* 网络抖动 / 限流（`retryable: true`）必须在下次调用时重新探测，否则一次瞬时失败会
* 永久毒化实例——这对长驻归档进程是致命缺陷。
*/
function isDeterministicSelfCheckError(error) {
	return error instanceof WeiboSDKError && !error.retryable;
}
/**
* 微博 SDK 门面（Facade）。
*
* 用一份 `config` 统一装配 Cookie/XSRF 鉴权、限流、hooks 与 telemetry，
* 并把能力拆成领域 Service 暴露给下游：
*
* - `users` / `tweets` / `followings` / `favorites` / `trends` / `search`：领域服务（继承 HTTP 核心）
* - `archive`：单账号归档流（timeline + favorites，可断点续传）
*
* 构造本身**不发请求**（例外：`config.selfCheck.mode: 'eager'` 会在后台启动一次自检，
* 失败不产生未处理 rejection，而是在后续请求前抛出）。
*
* @example
* const sdk = new WeiboSDK({ cookie: process.env.WEIBO_COOKIE ?? '' })
* const me = await sdk.users.myDetails()
*/
var WeiboSDK = class {
	config;
	/** 用户领域服务：用户信息 / 详情 / 当前登录用户（也用于会话自检）。 */
	users;
	/** 微博领域服务：列表 / 详情 / 评论 / 转发 / 日期检索 / 首页 Feed，含归一化路径。 */
	tweets;
	/** 关注关系服务：关注列表与粉丝列表（cursor 分页）。 */
	followings;
	/** 收藏服务：收藏夹内容与收藏标签。 */
	favorites;
	/** 点赞服务：我赞过的微博（page 游标，无 total）。 */
	likes;
	/** 历史评论服务：当前登录用户发表过的评论（max_id 游标，只读自己的）。 */
	commentHistory;
	/** 媒体服务：用户图片墙与视频瀑布（cursor 分页）。 */
	media;
	/** 消息通知服务：评论通知 / 点赞通知（max_id 游标）。 */
	notifications;
	/** 超话服务：分类、列表与关键词搜索（D7）。 */
	topics;
	/** 热搜服务：热搜 / 话题 / 文娱榜单。 */
	trends;
	/** 搜索服务：搜索用户与微博（上游接口当前失效，见方法注释）。 */
	search;
	/** 归档服务：把 timeline + favorites 串成可恢复的 AsyncIterator。 */
	archive;
	/** 范围归档服务：指定时间范围 + 单条深度补全（详情 / 评论 / 楼中楼 / 转发），可续跑。 */
	userArchive;
	authContext;
	pipeline;
	loggerBridge;
	selfCheckMode;
	readyPromise;
	readyError;
	session;
	sessionPromise;
	/**
	* 装配全部子 Service 并发出 `sdk_init` 生命周期事件。
	*
	* `config.selfCheck.mode: 'eager'` 时会在构造末尾立即（不 await）触发一次会话自检。
	*
	* @param config SDK 配置；Cookie 模式需要非空的 `cookie`，`auth: 'guest'` 或无 Cookie 时使用访客身份
	* @throws `InvalidConfigError`（code `CONFIG_INVALID`）`auth: 'cookie'` 但没有 Cookie 时抛出
	*/
	constructor(config) {
		this.config = config;
		this.loggerBridge = createLoggerBridge(config.logger);
		this.config = {
			...config,
			cookie: resolveCookieInput(config.cookie ?? ""),
			telemetry: combineTelemetry(config.telemetry, this.loggerBridge?.telemetry)
		};
		this.validateConfig(this.config);
		this.pipeline = createPluginPipeline(this.config.plugins);
		this.authContext = createAuthContext(this.config, { telemetry: this.config.telemetry });
		this.selfCheckMode = this.config.selfCheck?.mode ?? "lazy";
		const rateLimitService = new RateLimitService(this.config.burst ?? 3, this.config.delay ?? 1e3, void 0, this.config.telemetry);
		const deps = {
			hooks: this.config.hooks,
			preflight: () => this.ensureReady(),
			auth: this.authContext,
			pipeline: this.pipeline,
			rateLimitService
		};
		this.users = new UserService(this.config, deps);
		this.tweets = new TweetService(this.config, deps, { authorProfile: async (uid) => (await this.users.fetchRawInfo(uid)).data.user });
		this.followings = new FollowingsService(this.config, deps);
		this.favorites = new FavoriteService(this.config, deps);
		this.likes = new LikeService(this.config, deps);
		this.commentHistory = new CommentHistoryService(this.config, deps);
		this.media = new MediaService(this.config, deps);
		this.notifications = new NotificationService(this.config, deps);
		this.topics = new TopicService(this.config, deps);
		this.trends = new TrendsService(this.config, deps);
		this.search = new SearchService(this.config, deps);
		this.archive = new ArchiveService({
			tweets: this.tweets,
			favorites: this.favorites,
			likes: { fetchRawPage: (uid, page) => this.likes.fetchRawPage(uid, page) },
			commentHistory: { fetchRawPage: (options) => this.commentHistory.fetchRawPage(options) },
			media: {
				fetchRawImagePage: (uid, options) => this.media.fetchRawImagePage(uid, options),
				fetchRawVideoPage: (uid, options) => this.media.fetchRawVideoPage(uid, options)
			},
			sessionUid: async () => (await this.getSession()).uid,
			authMode: this.authContext.mode,
			telemetry: this.config.telemetry
		});
		this.userArchive = new UserArchiveService({
			streamArchive: (uid, options) => this.archive.streamArchive(uid, options),
			enrich: (mblogId) => this.tweets.enrich(mblogId),
			streamComments: (mblogId, options) => this.tweets.streamComments(mblogId, options),
			streamReplies: (mblogId, commentId, options) => this.tweets.streamReplies(mblogId, commentId, options),
			streamReposts: (mblogId, options) => this.tweets.streamReposts(mblogId, options),
			getUser: (uid) => this.users.getById(uid),
			authMode: this.authContext.mode,
			telemetry: this.config.telemetry
		});
		this.emitLifecycle({
			event_name: "sdk_init",
			timestamp: Date.now(),
			trace_id: createSdkTraceId()
		});
		if (this.selfCheckMode === "eager") this.ensureReady().catch(() => {});
	}
	validateConfig(config) {
		resolveAuthMode(config);
	}
	/**
	* 启动自检：配置 + Cookie 会话有效性。
	*
	* 说明：该方法会触发一次 `ajax/profile/detail` 请求（不带 uid），用于判断 Cookie 是否过期。
	*
	* 自检结果会被缓存：成功后续不再重复请求；确定性失败（Cookie 失效 / 配置错误 /
	* 协议不匹配）缓存后直接重抛，网络抖动 / 限流等可重试失败会在下次调用时重新探测。
	*
	* @throws `InvalidConfigError` / 会话相关的结构化错误（`WeiboSDKError` 子类，携带 `code` / `level` / `retryable`）
	*/
	async selfCheck() {
		this.validateConfig(this.config);
		await this.ensureReady();
	}
	/**
	* `selfCheck()` 的 lazy/eager 实现：保证在首次请求前完成自检，且不会产生未处理的 Promise rejection。
	*/
	async ensureReady() {
		if (this.selfCheckMode === "none") return;
		if (this.readyError) throw this.readyError;
		if (this.readyPromise) return this.readyPromise;
		const traceId = createSdkTraceId();
		const readyPromise = (async () => {
			await this.emitLifecycle({
				event_name: "self_check_start",
				mode: this.selfCheckMode,
				timestamp: Date.now(),
				trace_id: traceId
			});
			try {
				await this.getSession();
				await this.emitLifecycle({
					event_name: "self_check_ok",
					timestamp: Date.now(),
					trace_id: traceId
				});
			} catch (error) {
				if (isDeterministicSelfCheckError(error)) this.readyError = error;
				await this.emitLifecycle({
					event_name: "self_check_error",
					error,
					timestamp: Date.now(),
					trace_id: traceId
				});
				throw error;
			}
		})();
		this.readyPromise = readyPromise;
		try {
			await readyPromise;
		} catch (error) {
			this.readyPromise = void 0;
			throw error;
		}
	}
	async emitLifecycle(event) {
		this.loggerBridge?.lifecycle(event);
		this.pipeline.observe(event);
		await this.config.hooks?.onLifecycle?.(event);
	}
	/**
	* 返回 SDK 能力清单（离线静态注册表，不发请求）。
	*
	* 适合 Agent / 脚本在运行时发现「有哪些能力、是否需要 Cookie、分页类型、当前状态」。
	*
	* @param filter 可按服务名 / 状态过滤
	*/
	capabilities(filter = {}) {
		return listCapabilities(filter);
	}
	/**
	* 解析当前登录会话（uid / 详情 / 检查时间）。
	*
	* 实现要点：
	* - **不额外请求**：复用启动自检（lazy / eager）已经发出的 `ajax/profile/detail`；
	* - **single-flight + 实例级缓存**：并发调用共享同一个 Promise，成功后续直接返回；
	* - `selfCheck: { mode: 'none' }` 时依然可用，首次调用会主动探测一次；
	* - 失败不缓存，下次调用会重新探测。
	*
	* 适用场景：需要判断「目标 uid 是否为登录账号」的能力（收藏 / 历史评论 / 通知），
	* 以及 `whoami` 这类会话诊断。不要在高频循环里调用 `refresh: true`。
	*
	* @throws 会话相关的结构化错误（如 `AUTH_SESSION_EXPIRED`）
	*/
	async getSession(options = {}) {
		if (options.refresh) {
			this.session = void 0;
			this.sessionPromise = void 0;
		} else if (this.session) return this.session;
		if (this.sessionPromise) return this.sessionPromise;
		this.sessionPromise = (async () => {
			try {
				if (this.authContext.mode === "guest") {
					const tokens = this.authContext.guestTokens;
					if (!tokens) throw new WeiboSessionExpiredError("Guest token service is not initialized.", { auth_mode: "guest" });
					if (options.refresh) {
						if (!await tokens.refresh()) throw new WeiboSessionExpiredError("Failed to refresh the guest token.", {
							auth_mode: "guest",
							reason: "guest_token_issue"
						});
					}
					const token = await tokens.getToken();
					const context = {
						authMode: "guest",
						checkedAt: Date.now(),
						guestTokenIssuedAt: token.issuedAt
					};
					this.session = context;
					return context;
				}
				const profile = await this.users.myDetails();
				const context = {
					authMode: "cookie",
					uid: profile.uid,
					profile,
					checkedAt: Date.now()
				};
				this.session = context;
				return context;
			} catch (error) {
				this.sessionPromise = void 0;
				throw error;
			}
		})();
		return this.sessionPromise;
	}
	/** 当前有效鉴权模式（构造时已确定，不随 Cookie 失效改变）。 */
	get authMode() {
		return this.authContext.mode;
	}
	/**
	* 访客 token 状态（不含 token 明文）。
	*
	* guest 模式下若尚未发放 token，会触发一次发放（single-flight）。
	*/
	async getGuestTokenStatus() {
		const tokens = this.authContext.guestTokens;
		if (!tokens) return void 0;
		const token = await tokens.getToken();
		return {
			issuedAt: token.issuedAt,
			scope: token.scope,
			source: token.source
		};
	}
	/**
	* 检查当前会话有效性（不会抛出业务错误，失败则返回 false）
	*
	* 与 `getSession()` 共享缓存：同一实例只会在首次（或 `refresh: true`）时探测一次，
	* 适合 CLI 里的「是否登录」提示。
	*
	* @returns `true` 表示 Cookie 仍可用；任何异常（含网络错误）都归为 `false`
	*/
	async checkSession(options = {}) {
		try {
			await this.getSession(options);
			return true;
		} catch {
			return false;
		}
	}
};
//#endregion
//#region src/index.ts
const VERSION = version$1;
//#endregion
export { ARCHIVE_SCHEMA_ID, ARCHIVE_SCHEMA_URL, ConnectionTimeoutError, Gender, InvalidConfigError, MediaDownloadError, MediaInvalidResponseError, MediaStorageError, MediaType, NetworkRequestError, RateLimitError, ResumeMismatchError, TWEET_CONTRACT_VERSION, TransportFailure, TweetVisible, USER_ARCHIVE_JOURNAL_SCHEMA, UnexpectedAPIResponseError, UpstreamRejectedError, VERSION, VerificationType, WEIBO_CAPABILITIES, WeiboAPINotOkError, WeiboSDK, WeiboSDKError, WeiboSessionExpiredError, createConsoleLogger, createJsonlLogger, createJsonlTelemetry, createLoggerPlugin, createMemoryUserArchiveStore, createMultiLogger, fetchTransport, formatArchiveProgress, isArchiveProgress, listCapabilities, mergeArchiveFiles };
