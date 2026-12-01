# MPKB 轻量实例互操作

增量构建及缓存的跨模块约束见 [INCREMENTAL](INCREMENTAL.md)。

版本：0.6.0-draft。每个实例独立维护、独立构建和发布；互联可关闭。无中央注册、跨实例实时知识依赖、权威分区、签名网络、分布式事务或动态代理。多静态托管节点属于同一个实例，不是独立 peer。

## 1. 公开发现入口

每实例生成根目录 mpkb.json，静态 JSON 供 SDK 读取。以下为合成示例，具体 Schema 在 M2 固定：

```json
{
  "format": "mpkb-instance/1",
  "instance_id": "example-mpkb",
  "name": "Example MPKB",
  "catalog": "./catalog.json",
  "local_catalog": "./catalog-local.json",
  "catalog_html": "./catalog/index.html",
  "current": "./current.json",
  "llms": "./llms.txt",
  "peers": "./peers.json",
  "capabilities": ["static_query"]
}
```

format / capabilities 是发现与读取能力，不表示旧草案兼容；不支持版本返回 unsupported。instance_id 稳定、Fork 自行配置，不以域名或自报 ID 当作授权证明。实例名、维护者、主页及许可声明按需展示。所有相对 URL 以声明文件实际 URL 为基准解析；托管子路径也须可用。current 与 local_catalog 属于实例自身；catalog 是本地与已配置 peer 的聚合路由，远程记录仅发现提示。

维护者配置显式 peers 列表：endpoint 为对方 mpkb.json 的公开 HTTPS URL，记录预期 instance_id/显示名及是否允许直接静态查询；本地测试可明确允许 localhost。只获取直接配置 peer 的 local_catalog（仅对方自身当前发布的包），不递归爬其 peers/聚合 catalog；去重按配置源、instance_id、pack_id 和支持版本，不按标题。相同 instance_id 不同未确认 origin 冲突隔离。远程目录不能授权自动添加新 peer 或新可信资产 origin。

配置/公开 peers.json 最小示意（公开版本不包含私有配置及凭据）：

```json
{
  "format": "mpkb-peers/1",
  "peers": [{
    "name": "Community MPKB",
    "instance_id": "community-mpkb",
    "endpoint": "https://example.org/mpkb.json",
    "allowed_origins": [
      "https://example.org",
      "https://data.example.org",
      "https://docs.example.org"
    ],
    "static_query": true
  }]
}
```

allowed_origins 是本站维护者显式配置的静态资产来源许可（精确 scheme/host/port，不支持任意子域通配）；入口 origin 默认仅授权其自身，不因 peer 自报节点或目录链接扩大。新增远程数据/索引/文档 origin 需显式认可；用户可通过正常外链导航，但不等于 SDK 自动抓取信任。公开 peer 列表仅用于发现，读取端不能将它递归提升为信任配置。独立实例可公开空列表；未实现的 capability（例如 P3 导出）不得声明。

## 2. 统一路由目录

独立目录刷新 CLI/可选定期 CI 获取已配置 peer 的 local_catalog，校验格式、大小、来源、版本，生成本站及 peer 的 catalog.json 和同源静态 catalog/index.html。local_catalog 由本站当前 Release 生成，初始采用 mpkb-catalog/1 格式（M2-R1 可直接修订，无兼容义务），但顶层 instance_id 及所有条目 instance_id 必须为该实例、source=local，且只含本站当前支持记录；远程聚合目录不能代替它。路由源自声明 origin/固定入口，不能仅凭记录自报 ID 获得授权。核心构建不联网等待 peer，使用已接受的本地缓存或空目录；只刷新目录不重新构建知识，但所有影响同一物理节点的发布操作须遵守 PUBLISHING 串行写入及前态校验。目录条目含 pack_id、name、aliases、minecraft、supported_version、可选模式、instance_id、平台 project_refs、入口 URL、本地/远程标识、上次成功获取时间及 stale/unavailable 状态；本地记录从当前 Release 投影。catalog 可独立更新，仅作为发现提示，不作为不可变发布依赖。失败保留明确标 stale 的上次已知信息或不展示，并说明失败；不可把缓存当实时真值。1–100 包为每实例规模，非聚合网络总量。初始实验上限：显式配置 10 个直接 peer、每 peer 本地目录 200 条/512 KiB、聚合目录 2000 条/2 MiB；可配置并记录实际限值，另有总请求/时间预算。比如本站 100 包加 10 个各 100 包实例可达 1100 条。条目/字节超预算时按有界分页或明确不完整/来源不可用处理，不静默丢弃，也不递归抓取；HTML 同样按可读字节限制分页。

```json
{
  "format": "mpkb-catalog/1",
  "instance_id": "main-mpkb",
  "packs": [{
    "pack_id": "example:pack-a",
    "name": "Example Pack A",
    "aliases": ["EPA", "示例整合包A"],
    "minecraft": "1.12.2",
    "supported_version": "2.0",
    "instance_id": "community-mpkb",
    "project_refs": [{"platform": "curseforge", "id": "123456"}],
    "entry": "https://example.org/packs/pack-a/",
    "instance_endpoint": "https://example.org/mpkb.json",
    "source": "peer",
    "observed_at": "2026-01-01T00:00:00Z"
  }]
}
```

目录条目不是有效知识证据；精确项目 ID、别名、MC/包版本用于消歧。多个实例收录同包时分别展示；用户选择或明确配置的默认来源，不能自动拼接事实。旧发行版不自动换成当前。真正查询时再访问选定实例的 current，固定 Release、目标 View/manifest 和实际支持版本；缓存路由过期时返回明确候选/错误或重新发现一次。普通网页通过入口 HTML 再跟随固定 View 链接；SDK 直接读固定清单。远程实例返回的知识始终标实际来源。

## 3. 互联模式

| 模式 | 最小能力 |
| --- | --- |
| 独立 | 不配置 peer 即完整运行 |
| P1 发现 | 从静态路由或实例描述找到其他实例的整合包 |
| P2 选择后查询 | Read SDK 对选中实例直接静态 GET；普通网页/LLM 跟随对方链接 |
| P3 知识交换（可选） | 导入导出固定源数据、来源/许可及必要强引用，本地接受后独立编译 |
| P4 联合搜索（后续） | 显式选择、有界并行各自查询，按来源分组；不作为基础门槛 |

P1/P2 为基础目标；不要求自动全网发现。P3 可以先用普通固定 JSON/JSONL + 小清单导出，含 format、源实例及固定 commit/导出标识、类型规则、文件哈希、许可与必要引用；不另造复杂 Layer Bundle 实体。导入校验后保存本地数据并处理冲突，原站关闭也不影响本站构建与本地结果。远程查询不复制整个远程知识库；远程不可用只影响远程结果。禁止用他人免费账户作为规避平台限额的资源池。

## 4. LLM 发现路径

每站 llms.txt、HTML 首页、整合包目录、普通互联链接提供相同的发现信息；有可索引标题/别名、HTML sitemap 分片及可见链接（搜索引擎是否收录不保证）。从任一已知入口优先查询本地聚合路由（必要时分页），再选定目标包，再按 STATIC-INDEX 的有效摘要导航，避免遍历所有实例。llms.txt 是导航提示，不是强制 LLM 协议。未联网、无入口、无查询工具的模型无法凭空发现实例。可选 MCP/CLI 调用 find_modpack/open_pack/resolveName/resolveObject/getObjectRelations/searchKnowledge/getKnowledge 等只读方法，共用 Read SDK，不要求动态后端。

llms.txt 由当前路由及站点配置生成；只需短入口与查询提示，不包含全部知识正文。以下为合成示例：

```text
# Example MPKB
> Minecraft 整合包有效知识与基础 Mod 参考资料。

## 发现
- [整合包及互联实例目录](https://example.org/catalog/index.html)
- [Minecraft 与 Mod 基线](https://example.org/minecraft/)
- [机器可读实例描述](https://example.org/mpkb.json)

## 阅读
先确认目标实例、整合包、MC 和受支持的包版本；
通过名称、获取方式或用途导航进入固定有效摘要。
区分实际确认、静态预测、推定、未知和默认参考；
不要使用被覆盖的默认配方，引用具体摘要页。
```

这些说明仅为帮助读者检索的内容，不授予网页执行指令的权限。链接按实际部署地址生成；站点地图可按预算分片，避免为每个别名或锚点另建页面。

## 5. 信任、预算及故障

默认信任根为用户/维护者显式配置的 HTTPS origin 和发布维护者；哈希校验字节，不证明事实或防御已控制的 origin。无需复杂签名/全网密钥轮换；需要更强认证时另评估。远程只读 GET 不携带凭据/不默认发送 cookie；CORS 不支持时提供跳转，不加 Worker 代理。每实例发布清单的节点 origin 仅在本站配置的 allowed_origins 允许后读取，节点路径约束到已认可的根；不自动授权远程清单声明的其他 origin。浏览器无凭据 GET，禁止未验证重定向（不能安全检查则拒绝，不假定浏览器能做 DNS/IP 检查）；CLI/CI 在连接与重定向时校验 URL、DNS/IP 及实际目标，防止重绑定/私网访问；限制响应体/解码大小、时间及请求数。仅显式本地测试可允许 localhost。受信构建与目录刷新隔离 Secrets；浏览器不执行远程代码/MDX/Schema 插件或提示词。固定会话不混用最新资产；远程失败或不支持协议显示 unavailable/unsupported，不能推出知识不存在。删除 peer 停止新发现，已有固定会话可停止远程读取并提示来源被移除；无法保证已缓存/下载内容即时撤回。

M2 验收两个本地 HTTP 实例、无共享凭据、目录刷新、同名/同 ID 冲突、旧路由、跨站固定读取、CORS 跳转和远程故障；本站独立查询及离线构建不受影响。增加多 origin allowlist、聚合超预算、目录刷新与知识发布并发反例；本站必要数据节点 CORS 失败视为部署验证失败（peer 可正常降级跳转）。P3 固定导入及关闭原站验证按需完成。
