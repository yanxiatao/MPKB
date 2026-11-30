# MPKB 静态双索引与有效摘要

版本：0.4.0-draft。构建时从同一有效 View 生成机器 JSON、无 JS 的 HTML 语义导航和有效知识摘要；共享长正文，复制必要短结论。接口为具体初始设计，M1/M2 固定 wire Schema、正反测试与实际阈值。以下内容均为虚构示例。

## 1. 路径与固定性

逻辑路径（实际 origin 由 Release/节点配置决定）：

```text
/mpkb.json
/llms.txt
/catalog.json
/catalog/index.html
/current.json
/releases/<release-hash>.json
/data/<prefix>/<block-hash>.json
/views/<view-id>/manifest-<manifest-hash>.json
/index/<kind>/<prefix>/<block-hash>.json
/docs/nav/<nav-id>.html
/docs/packs/<pack-id>/<topic>-<page-hash>.html
/docs/mods/<mc>/<distribution>/<page-hash>.html
/docs/vanilla/<mc>/<page-hash>.html
/docs/resources/<page-hash>.html
```

路径是布局建议；生成器安全编码段，引用使用实际固定 URL/节点定位，不猜测物理路径。View ID 由固定逻辑投影与语义/渲染规则确定；manifest 另按自身字节哈希，固定 index roots、coverage/resource map、摘要导航入口及必要资产定位。不同物理布局可以有同一逻辑 View ID、不同 manifest 哈希；读取固定二者。Release 最后引用 manifest 及必要节点/资产根；文档不写未来 Release/self hash。可变包入口从当前 Release 生成并指向固定 View 导航，缓存过期仍指向可读旧资产或明确退役。

## 2. 机器索引

| kind | 键 | 命中对象 |
| --- | --- | --- |
| identity | slot 的规范化元组或稳定 knowledge ID | 精确记录/候选/屏蔽 |
| name | 版本化归一化名称、译名、别名、注册 ID | 资源/主题/知识 |
| recipe_output | 目标资源/变体/已定义集合 | 获得方式 |
| recipe_input | 原料资源/集合、匹配条件 | 用途 |
| subject | MC、Mod、机器、物品、任务、主题 ID | 事实/关系 |
| external_resource | 带类型的 subject、kind/语言等 | Wiki、教程、视频 |

M2 最小实现 identity/name、input/output、subject 和外部资源发现，可共享通用倒排构建器。名称精确/别名优先，再固定词或前缀；索引声明支持的归一化/分词规则，不承诺任意自然语言搜索。哈希路由只支持完整索引键定位，不支持自然排序范围扫描；如启用 token/前缀搜索，应生成带查询模式区分的明确 token/前缀键及有界 posting，或使用独立有界的排序范围目录；初版可只做精确名/别名及明确 token 键。不得扫描所有哈希桶伪装为廉价前缀检索。多语言名称是同一记录入口，不为每个别名复制数据。关系索引使用目标 View 的资源映射和集合成员；未解析集合保留集合引用和不完整标记，不虚构成员。

### 2.1 根和分页

每种索引 root 声明 kind、format、normalization_version、路由前缀算法和有界路由节点引用。初始使用 SHA-256(规范化键 UTF-8 / JCS 元组) 的十六进制前缀分桶，按实际字节递归增加前缀位；固定根指向有界子目录/叶页。查询完整键而非仅比较哈希；极端桶/同键大 posting 用独立有界排序页及有界目录（不能把全部页 URL 放进一个无限增长 root）。固定排序键为完整规范键、稳定目标键/候选键，禁止按构建遍历顺序。分页游标绑定固定 View/manifest、索引类型、归一化键/过滤、排序和页位置；验证长度/范围，不用游标作任意 URL。

索引叶目标 64–128 KiB、硬上限 512 KiB 解码后字节；超大单键分页；数据块目标 256–512 KiB、硬上限 1 MiB。超过预算显式分段/拒绝，不能截断伪造完整。M2 简单完整索引优先，不实现复杂增量合并或无界历史链。

### 2.2 叶页示例

```json
{
  "format": "mpkb-index/1",
  "kind": "recipe_output",
  "entries": [{
    "key": "example:steel_ingot",
    "hits": [{"slot": ["recipe", "example:pressing", "example:steel"], "target": 0, "state": "selected"}]
  }],
  "targets": [{
    "block": {"node": "data-00", "path": "data/ab/ab123.json", "hash": "sha256:<block-hash>"},
    "row": 17,
    "row_hash": "sha256:<effective-row-hash>",
    "content_hash": "sha256:<content-hash>",
    "document": {"node": "docs-00", "path": "docs/packs/pack-a/steel-c91a.html", "anchor": "recipe-steel"}
  }]
}
```

哈希为占位示意而非有效向量。targets 表为页内位置去重，target 是有界零基下标，row 是数据块内行；验证块哈希、位置、目标记录/slot 及内容。row_hash 固定规范化后的有效行身份，包含命题、范围/条件、状态、适用性及内容引用；同正文不同命题/适用性不得混用。M2 落定有效行哈希域及正反向量。详情及证据按需批量读取；避免每条命中先走全局 JOIN。物理节点路径相对于清单声明的节点根；禁止目录穿越/任意 URL。索引页内可携带标题、有效状态、证据摘要；不复制长正文。

正向获取/用途索引仅包含目标环境中 state=selected、claim_kind=effective_behavior、适用性为 confirmed/statically_resolved/inferred 且表达正向途径的行；预测和推定显式分组，未决条件不作无条件结论。declaration、masked、conflict、reference、unknown、baseline_only、not_applicable 或否定命题均不得作为正向途径；独立基线 View 的结论只适用于其标明的基线范围。另提供按主体/原料/产物的屏蔽、冲突、基线和未知影响诊断索引或状态分组，同一语义入口可发现。Coverage 按域共享，检索未命中仍能读取相应未知域说明；不能因为某个删除条目没有正向命中而断言所有途径不存在。按集合展开关系时统计规模与边界，不能静默遗漏。

## 3. 统一有效投影

```json
{
  "slot": ["recipe", "example:pressing", "example:steel"],
  "type": "minecraft:recipe",
  "subject": "example:steel_ingot",
  "name": "钢锭",
  "aliases": ["Steel Ingot"],
  "state": "selected",
  "claim_kind": "effective_behavior",
  "applicability": "statically_resolved",
  "impact": "changed",
  "value": {
    "machine": "example:press",
    "inputs": [{"item": "example:iron_dust", "count": "4"}],
    "outputs": [{"item": "example:steel_ingot", "count": "1"}],
    "processing_ticks": 200
  },
  "origin": {"kind": "pack_override", "baseline_ref": "mpkb:example/recipe/steel"},
  "evidence": [{"method": "static_model", "path": "scripts/recipes.zs", "line": 42}],
  "synthetic": true
}
```

逻辑示例，不要求重复存储每份正文。真实投影含稳定来源 ID/类型、slot、明确命题、状态、值/条件、适用性、范围证据/覆盖及必要引用；环境公共字段由固定 View manifest 提供。state 区分 selected/masked/conflict/reference；applicability 按 SCOPE，不使用单个 verified 混淆。静态分析预测用 claim_kind=effective_behavior + static_model + statically_resolved；declaration confirmed 仍只确认声明。屏蔽说明保留删除的命题及旧配方定位，未知域不能假装完整。HTML 从同一投影生成，不另行让 LLM 创作事实摘要。

## 4. HTML 语义导航

每包入口有 MC/包发行版/可选模式、来源实例、明确固定知识入口。类别：物品与方块、配方/获取方式、用途、机器/机制、多方块、任务/科技路线、Wiki/教程。按 Mod/机器/主题，以及名称/别名/资源 ID（英文、中文等）组织可见链接；按归一化名称的实际范围动态分片，显示首尾名称及代表键，LLM 不必计算哈希或排序。中文/英文/注册 ID/所属 Mod 多入口指向同一主要摘要。主配方导航按产物聚合，不按配方 ID 命名空间决定获取方式；用途、原料、主题索引指向同一结果/诊断，而不重复长文本。

每语义导航页目标不超过 150–200 项且受字节上限；大型名称/产物组拆层。每个产物的不同途径优先集中，超大组明确全部已收录数量、页数/范围、继续链接及覆盖限制；分页不能声称完整游戏机制。多页的组导航使用由固定组逻辑输入、渲染规则和布局配置预先计算的 group-id（非未来 HTML 哈希），列出各页固定链接。正文若需继续导航，链接该固定组入口、标第几页/总页及部分覆盖；组入口实际字节哈希由发布清单验证。避免互相引用未来内容哈希造成环；组变化可能重写该组分页页面，必须计入写放大。单页主要摘要使用正文实际字节哈希定位，锚点由稳定 slot/ID 规范化安全生成、检测冲突；不为每条/别名创建独立文件。

## 5. 有效知识摘要

每页数十条相关记录，普通 HTML 标题、段落、列表/表格，禁依赖 JS、图片、SVG、悬浮或 iframe 才能看到关键事实。只生成一种默认 HTML，不强制全量 Markdown/多语言副本；原文可按需提供。页面标题包含主题、包、版本；每条独立 article 有稳定锚点、名称/注册 ID、具体结论（数量/单位/机器/条件）、目标环境（页首且关键限定紧邻记录）、验证/影响状态、来源、必要证据链接。无明确值时标未知，不能用默认值填空。已删除的配方和可能存在未解析途径可直接读到；长正文链接注明基础知识性质，不要求 LLM 计算继承。

```html
<main>
  <header>
    <h1>钢锭与钢材生产 · Example Pack A</h1>
    <p>Example Pack A 2.0 | MC 1.12.2 | Normal</p>
    <p>虚构示例。当前目标环境；已收录途径不代表全覆盖。</p>
  </header>
  <article id="recipe-steel">
    <h2>钢锭：压制机加工</h2>
    <p>Steel Ingot | example:steel_ingot</p>
    <p>Example Pack A 2.0：4 铁粉 → 1 钢锭；压制机；200 ticks。</p>
    <p>有效行为预测：静态分析，未经运行时验证。</p>
    <p>整合包覆盖：默认 2 铁粉，现预测为 4 铁粉。</p>
    <p>证据：scripts/recipes.zs:42。</p>
  </article>
  <article id="smelting-masked">
    <h2>钢锭：熔炉烧制</h2>
    <p>Example Pack A 2.0：静态模型预测该途径已移除；
    不应推荐默认熔炉配方。</p>
  </article>
  <p>其他自定义机器配方：分析不完整，是否还有其他途径未知。</p>
</main>
```

示例展示结构而非完整网页。真实固定来源和共享长正文使用可点击普通链接；外部引用和状态均转义、不自动执行脚本。未修改且适用的短结论也可重复生成在各包，长 Mod 说明共享。未知/基线-only 作为参考注明；不在默认有效组显示为确认。掩码、冲突和失败显示准确层次。内容被搜索引擎或 LLM 截取时关键限定仍紧邻结论。JSON 和 HTML 同一 View/渲染规则、抽样及语义一致性测试。

## 6. 分片预算与增量

| 指标 | 初始实验值 |
| --- | --- |
| 每页有效摘要 | 约 25–64 条，规划均值 50，非固定计数 |
| 可见 UTF-8 正文 | 目标 16–24 KiB，硬上限 32 KiB |
| HTML 文件 | 目标 32–64 KiB，硬上限 96 KiB |
| 导航页 | 150–200 项目标上限，且同样按字节限制 |
| 长正文 | 章节分段、固定导航 |

按主题及稳定键排序、兼顾实际记录/正文/HTML 字节；单条超长拆可读语义章节，摘要保留必要结论及可见继续入口。不得删除状态/条件换取容量。初期每包完整有效索引及摘要；同字节页共享，不在每页嵌入全局 Release/生成时间。页内包版本及实际上下文不可为去重删除。按包/Mod/领域增量，未变化文件哈希复用；若随机修改导致页广泛变化，实测后再考虑稳定更小分桶、基础+差异索引（客户端只合并已编译结果）。不能用相同正文 hash 代替不同有效投影。

## 7. 验收

禁用 JS 从目录通过别名、名称、资源 ID 查找包内实际获取方式、用途、机制、外部教程；目标 3–5 次页面访问（从已知入口起，复杂分页/消歧可更多）。证明跨实例选择不遍历全部库；源/目标版本一致；魔改/屏蔽/未知不冒充默认机制；大 posting/大型产物组分页、完整键碰撞和游标反例；HTML/JSON 语义一致；相同输入确定输出、未变页共享、固定旧链接可达；统计解码字节/文件数/页数/导航跳数、更新写放大。普通网页 LLM 实际抓取、上下文截断及成功率依平台能力，需后续实测，不保证遵循导航。
