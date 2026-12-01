# MPKB 外部知识资源

增量构建及缓存的跨模块约束见 [INCREMENTAL](INCREMENTAL.md)。

版本：0.6.0-draft。外部 Wiki、教程、视频、文档和项目主页本身是可检索知识，不要求转换为游戏事实，不建设全文镜像或自动采集服务。

## 1. 资源与范围

mpkb:external_resource 使用普通 Knowledge 结构；资源正文全局保存一次，不强制属于某精确 MC 版本层。关联可独立注明 MC、Mod family/distribution、包、主题、知识 ID、版本/模式范围及来源；相同链接适用于多个包时不重复存储。未知范围允许为参考，不能推定适用于所有版本。旧包教程可以明确标旧版保留，不构成历史包有效查询承诺。

| 字段 | 语义 |
| --- | --- |
| url | 公开 HTTP(S) 定位，保留有语义查询及片段，不含凭据/私密令牌 |
| kind | wiki/documentation/tutorial/video/playlist/project/other |
| title/description | 可读标题、原创简短说明；未知不虚构 |
| language | BCP 47 语言或 unknown，可多值 |
| source | 已知作者、发布方、合法出处 |
| subjects | 带类型的关联及独立 declared_scope；未知对象或范围明确标注 |
| access/license | 访问条件、许可及再分发限制；unknown 不等于许可复制 |
| published_at/updated_at | 可选，未知不填 |

合成示例（字段最终由 M1 Schema 固定）：

```json
{
  "id": "mpkb:example/resource/mod-guide",
  "type": "mpkb:external_resource",
  "type_version": "1.0.0",
  "claim_kind": "reference",
  "payload": {
    "url": "https://example.org/mod-guide",
    "kind": "tutorial",
    "title": "Example Mod 使用教程",
    "language": ["zh-CN"],
    "subjects": [
      {"kind": "mod_distribution", "id": "example:mod-forge", "declared_scope": {"minecraft": "1.12.2"}},
      {"kind": "pack", "id": "example:pack-a", "declared_scope": {"version": "unknown"}}
    ]
  },
  "synthetic": true
}
```

例中 unknown 仅表示关联范围未知。实际类型须校验关联与 ID；reference 无全局精确 MC 必填限制。链接改址通过 Git 修订，URL 不是稳定 ID；保守规范化 scheme/host、明确无语义的追踪参数，不能猜不同 URL 或同名视频等价。自动去重须有可靠来源 ID/已知等价，否则提示人工。

## 2. 证据与检索

链接存在或可访问不是游戏事实证据。引用某配方/机制须固定具体命题值、claim fingerprint、支持/反驳关系及观察范围、章节/时间点、来源定位、版本与当时合法取得的证据（必要哈希/摘要），遵循 KNOWLEDGE；网页后来更新不自动改变旧证据含义。LLM 不能把资源标题当作已读正文。知识贡献与资源贡献共享 Git 接受流程；外站不可访问不阻断构建或否定游戏事实。

通过 STATIC-INDEX 的对象外部参考关系、直接知识发现及 HTML 导航检索资源类型、语言、Mod/包/主题及适用范围；当前包优先有依据相关的包 Wiki/攻略，其次相关基础 Mod 资料，范围未知、历史或不匹配清晰标注。不与实际配方/机制混为确认结果。同资源正文可跨 MC 复用；每个关联的适用性独立。

## 3. 可选维护与安全

链接健康状态 unchecked/reachable/redirected/unreachable/restricted/unknown 为单独观察（checked_at、方法、边界），不等于内容可信度或机制适用性；不强制实时检查，一次 403/404 不证明永久删除。失效可保留来源或受权替换/撤回。默认只保存链接与合法元数据/原创摘要；不下载整站、完整视频/字幕、私密证据，不自动加载第三方跟踪/iframe。额外归档必须有明确许可；来源证据不能自动重新授权。可选检查/导入限制协议、重定向、私网访问、响应字节和请求预算，不携带部署凭据、不执行网页脚本/提示词。

验收：同一教程关联多个 MC/包而不复制正文、范围未知仅参考、链接和证据分离、无网络构建查询、危险 URL 拒绝、失效不否定事实、HTML 和机器索引可发现、旧包教程不自动混入当前有效答案。
