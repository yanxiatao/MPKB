# MPKB 静态双索引与有效摘要

版本：0.4.1-draft。构建时从同一有效 View 生成机器 JSON、无 JS 的 HTML 语义导航和有效知识摘要；共享长正文，复制必要短结论。接口为具体初始设计，M1/M2 固定 wire Schema、正反测试与实际阈值。以下内容均为虚构示例。

## 1. 路径与固定性

逻辑路径（实际 origin 由 Release/节点配置决定）：

```text
/mpkb.json
/llms.txt
/catalog.json
/catalog-local.json
/catalog/index.html
/current.json
/releases/<release-hash>.json
/data/content/<prefix>/<block-hash>.json
/data/rows/<prefix>/<block-hash>.json
/views/<view-id>/manifest-<manifest-hash>.json
/index/<kind>/<prefix>/<block-hash>.json
/packs/<pack-id>/
/docs/packs/<pack-id>/<doc-revision>/<topic>/<page>.html
/docs/mods/<mc>/<distribution>/<doc-revision>/<page>.html
/docs/vanilla/<mc>/<doc-revision>/<page>.html
/docs/resources/<doc-revision>/<page>.html
```

路径为布局建议；生成器安全编码段，引用使用实际固定 URL/节点定位，不猜测路径。View ID 固定逻辑投影/规则；manifest 另按自身字节哈希，固定 index roots、coverage/resource map、doc_revision 及导航入口、实际 HTML 文件哈希与必要资产位置。不同物理布局可有相同 View ID、不同 manifest 哈希；读取固定二者。Release 最后引用 manifest 及资产根。

JSON 内容及索引块使用实际字节哈希定位；HTML 不要求自身文件名是正文哈希。每个目标包 View 或共享基线/资源文档集合在渲染前计算 doc_revision，固定其完整公开语义/证据显示输入、实例/环境、渲染器版本、稳定页面分组/路径计划、URL 布局/配置及所需固定共享资料引用；不包含未来 HTML/索引/Release 字节哈希。先固定所有同集合页面逻辑路径，再渲染页面，记录实际文件哈希；同修订固定路径若已有不同字节则拒绝覆盖。包内主题、用途、产物、多页及双向链接使用该修订路径（允许普通 HTML 链接环，不允许哈希依赖环）。包文档可链接先固定的共享 Mod/原版正文；共享正文不反向固定依赖包文档，只可链接注明可变的发现入口。任意跨 View 引用须用已确定、不引入循环哈希的固定定位；不得偷偷引用 latest 作为固定证据。初期包级命名空间优先，包修订变更可重写该包整个 HTML 路径集合；未变的其他 View 或共享文档复用。主题级复用待实测，不增设复杂文档依赖图。

可变 /packs/<pack-id>/ 入口从当前 Release 生成，指向固定 View 文档首页；固定页明确修订并链接核对当前包。旧入口缓存、固定旧页按 PUBLISHING 的保留政策处理。哈希校验由 SDK/发布验证完成，普通 HTML 读者不需要自行计算哈希。

## 2. 机器索引

| kind | 键 | 命中对象 |
| --- | --- | --- |
| identity | slot 的规范化元组或稳定 knowledge ID | 精确记录/候选/屏蔽 |
| name | 版本化归一化名称、译名、别名、注册 ID | 资源/主题/知识 |
| recipe_output | 目标资源/变体/已定义集合 | 获取方式及产出角色/概率 |
| recipe_input | 原料资源/集合、匹配条件 | 用途及消耗/催化/工具角色 |
| membership | 资源→集合、集合→资源（已编译成员及匹配条件） | 有界查询集合关系 |
| subject | MC、Mod、机器、物品、任务、主题 ID | 事实/关系 |
| external_resource | 带类型的 subject、kind/语言等 | Wiki、教程、视频 |

M2 最小实现 identity/name、input/output、membership、subject 和外部资源发现，可共享通用倒排构建器。名称精确/别名优先，再固定词或前缀；索引声明支持的归一化/分词规则，不承诺任意自然语言搜索。哈希路由只支持完整索引键定位，不支持自然排序范围扫描；如启用 token/前缀搜索，应生成带查询模式区分的明确 token/前缀键及有界 posting，或使用独立有界的排序范围目录；初版可只做精确名/别名及明确 token 键。不得扫描所有哈希桶伪装为廉价前缀检索。多语言名称是同一记录入口，不为每个别名复制数据。关系索引使用目标 View 的资源映射及已编译集合成员；保留 consumes/catalyst/tool/produces/chance_output/byproduct/requires 等角色及确定性、概率、数量、替代组、适用条件。未解析集合/匹配器保留引用与不完整标记，不虚构成员。

### 2.1 集合关系与读取放大

对 Tag/OreDictionary 等已编译集合，默认支持因式分解：资源→符合已知变体/匹配条件的集合、集合→引用它的配方 posting；必要时提供反向成员列表。小集合可直接展开到资源 posting，大集合不默认展开成员×配方乘积。例：200 成员×1000 配方是 20万直接边，拆为 200 条成员关系+1000 条集合引用（未含反向/其他索引），不减少事实。SDK 只做已编译关系的有界查找、角色过滤和按稳定有效行键去重，不能自行执行游戏匹配器或 Layer 组合。一个成员属于多个集合时合并直接及集合命中；无法确认匹配条件则诊断，不承诺确定可用。分页保持稳定排序与去重；相同有效行的多个匹配角色/替代条件合并为有界匹配信息，不能去重时丢失角色。扇出预算不足以确定全局排序时按 QUERY 显式不完整或要求按集合/角色细化，不生成伪完整全局页。M2 固定最小合并/游标语义；HTML 可直接链接已确定的集合成员与集合用途聚合页，明确该物品何种条件适用，不要求 LLM 猜测成员资格。

### 2.2 根和分页

每种索引 root 声明 kind、format、normalization_version、路由前缀算法和有界路由节点引用。初始使用 SHA-256(规范化键 UTF-8 / JCS 元组) 的十六进制前缀分桶，按实际字节递归增加前缀位；固定根指向有界子目录/叶页。查询完整键而非仅比较哈希；极端桶/同键大 posting 用独立有界排序页及有界目录（不能把全部页 URL 放进一个无限增长 root）。固定排序键为完整规范键、稳定目标键/候选键，禁止按构建遍历顺序。分页游标绑定固定 View/manifest、索引类型、归一化键/过滤、排序和页位置；验证长度/范围，不用游标作任意 URL。

索引叶目标 64–128 KiB、硬上限 512 KiB 解码后字节；超大单键分页；Content/Effective Row 块各自目标 256–512 KiB、硬上限 1 MiB。超过预算显式分段/拒绝，不能截断伪造完整。M2 简单完整索引优先，不实现复杂增量合并或无界历史链。

### 2.3 叶页及直接定位示例

```json
{
  "format": "mpkb-index/1",
  "kind": "recipe_output",
  "entries": [{
    "key": "example:steel_ingot",
    "hits": [{
      "slot": ["recipe", "example:pressing", "example:steel"],
      "target": 0,
      "summary": {
        "title": "钢锭：压制机加工",
        "machine": "example:press",
        "text": "4 铁粉 → 1 钢锭；200 ticks",
        "relation": "produces",
        "claim_kind": "effective_behavior",
        "state": "selected",
        "applicability": "statically_resolved",
        "impact": "changed"
      }
    }]
  }],
  "targets": [{
    "block": {"node": "data-00", "path": "data/rows/ab/ab123.json", "hash": "sha256:<block-hash>"},
    "row": 17,
    "row_hash": "sha256:<effective-row-hash>",
    "content_hash": "sha256:<content-hash>",
    "document": {"node": "docs-00", "path": "docs/packs/pack-a/doc-r37/metals/001.html", "anchor": "recipe-steel"}
  }]
}
```

哈希为占位示意而非有效向量。targets 表为页内位置去重，target 是有界零基下标，row 指 Effective Row Block 内行；搜索直接返回 summary + 目标定位，不默认下载 row/content。summary 的最小字段为标题、查询相关核心值或标明缺失/续读、角色/条件、命题、状态、适用性、必要影响/覆盖提示及固定详情/文档定位；必须足以筛选，不把预测或概率省略为确认/必然。字段从同一有效行生成，允许紧凑字典编码。get 验证 row block 哈希、行位置、目标记录/slot、row_hash 及 content_hash，再通过行内 content locator 读取必要正文块并验证内容，证据按需读取。row_hash 的哈希域见 STORAGE，不把物理位置或局部字典下标当语义；M2 固定正反向量。物理路径相对于清单声明节点根；禁止目录穿越/任意 URL。详情按独立预算获取，不要求为搜索 20 条结果下载 20 个块，也不引入全局 Content Hash 查找表。

正向获取/用途索引仅包含目标环境中 state=selected、claim_kind=effective_behavior、适用性为 confirmed/statically_resolved/inferred 且表达正向途径的行；预测和推定显式分组，未决条件不作无条件结论。declaration、masked、conflict、reference、unknown、baseline_only、not_applicable 或否定命题均不得作为正向途径；独立基线 View 的结论只适用于其标明的基线范围。另提供按主体/原料/产物的屏蔽、冲突、基线和未知影响诊断索引或状态分组，同一语义入口可发现。Coverage 按域共享，检索未命中仍能读取相应未知域说明；不能因为某个删除条目没有正向命中而断言所有途径不存在。按集合展开关系时统计规模与边界，不能静默遗漏。

## 3. 统一有效投影与物理行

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

上例是展开后的逻辑投影，并非物理行必须保存完整 value。物理行最小示意（共同字段可在块内字典表示；哈希为占位）：

```json
{
  "slot": ["recipe", "example:pressing", "example:steel"],
  "claim_kind": "effective_behavior",
  "state": "selected",
  "applicability": "statically_resolved",
  "impact": "changed",
  "content": {
    "node": "data-00",
    "path": "data/content/cd/cd123.json",
    "block_hash": "sha256:<content-block-hash>",
    "row": 8,
    "content_hash": "sha256:<content-hash>"
  },
  "source_ids": ["mpkb:example/recipe/steel-pack-a"],
  "evidence_refs": ["example:evidence/steel-override"],
  "row_hash": "sha256:<effective-row-hash>"
}
```

实际行还需固定适用环境/条件/资源解析和必要覆盖，可用块字典/固定 manifest 上下文及直接有界引用表达；evidence_refs 也应通过行内或有界字典直接定位已公开的必要证据，不要求为每个证据独立 HTTP 文件；验证 row_hash 时解析语义字段，哈希计算排除 row_hash 自身与纯物理位置。内容哈希不能代替命题证据。真实投影含稳定来源 ID/类型、slot、明确命题、状态、值/条件、适用性、范围证据/覆盖及必要引用；环境公共字段由固定 View manifest 提供。state 区分 selected/masked/conflict/reference；applicability 按 SCOPE，不使用单个 verified 混淆。静态分析预测用 claim_kind=effective_behavior + static_model + statically_resolved；declaration confirmed 仍只确认声明。屏蔽说明保留删除的命题及旧配方定位，未知域不能假装完整。HTML 从同一投影生成，不另行让 LLM 创作事实摘要。

## 4. HTML 语义导航

每包入口有 MC/包发行版/可选模式、来源实例、明确固定知识入口；直接给出高频获取/用途/机器的名称分片入口，减少仅用于分类的跳转。类别：物品与方块、配方/获取方式、用途、机器/机制、多方块、任务/科技路线、Wiki/教程。按 Mod/机器/主题，以及名称/别名/资源 ID（英文、中文等）组织可见链接；按固定、可解释的名称排序/分组动态分片，显示可读首尾名称、代表键、中文分组或可选拼音提示（无语言索引时提供注册 ID/英文/Mod 替代路径），LLM 不必计算哈希或 Unicode 排序。中文/英文/注册 ID/所属 Mod 多入口指向同一主要摘要。主配方导航按产物聚合，不按配方 ID 命名空间决定获取方式；用途、原料、主题索引指向同一结果/诊断，而不重复长文本。

每语义导航页目标不超过 150–200 项且受字节上限；大型名称/产物组拆层，按实际名称/别名键和关系条目计数。每个产物不同途径优先在同一主题组集中用简洁表格/独立条目呈现；超大组明确全部已收录数量、页数/范围、继续链接及覆盖限制；分页不能声称完整游戏机制。组入口及分页全部使用 §1 固定 doc_revision 内预分配的逻辑路径，列出各页普通链接（包括回链）；实际字节哈希由清单验证。锚点由规范化 slot + 条件单元/稳定 ID 及必要候选键安全生成、检测冲突；不为每条/别名创建独立文件。

## 5. 有效知识摘要

每页数十条相关记录，普通 HTML 标题、段落、列表/表格，禁依赖 JS、图片、SVG、悬浮或 iframe 才能看到关键事实。只生成一种默认 HTML，不强制全量 Markdown/多语言副本；原文可按需提供。页面标题包含主题、包、版本；页首注明来源实例、固定 doc_revision、MC/模式、知识修订可能被替代及核对当前包的普通链接；每条独立 article 或可定位表格行有稳定锚点、名称/注册 ID、具体结论（数量/单位/机器/条件、角色及概率）、目标环境和来源/修订关键限定（紧邻记录）、验证/影响状态、必要证据链接。不能用可变 current 作为固定证据；引用固定页面及锚点。无明确值时标未知，不能用默认值填空。已删除的配方和可能存在未解析途径可直接读到；长正文链接注明基础知识性质，不要求 LLM 计算继承。

```html
<main>
  <header>
    <h1>钢锭与钢材生产 · Example Pack A</h1>
    <p>Example Pack A 2.0 | MC 1.12.2 | Normal | Example MPKB | doc-r37</p>
    <p>固定知识修订，可能已被替代；<a href="/packs/pack-a/">核对当前包知识</a>。</p>
    <p>虚构示例。当前目标环境；已收录途径不代表全覆盖。</p>
  </header>
  <article id="recipe-steel">
    <h2>钢锭：压制机加工</h2>
    <p>Steel Ingot | example:steel_ingot</p>
    <p>Example MPKB · Example Pack A 2.0 · MC 1.12.2 · Normal · doc-r37：</p>
    <p>消耗 4 铁粉 → 确定产出 1 钢锭；压制机；200 ticks。</p>
    <p>有效行为预测：静态分析，未经运行时验证。</p>
    <p>整合包覆盖：默认 2 铁粉，现预测为 4 铁粉。</p>
    <p>证据：scripts/recipes.zs:42。</p>
  </article>
  <article id="smelting-masked">
    <h2>钢锭：熔炉烧制</h2>
    <p>Example MPKB · Example Pack A 2.0 · MC 1.12.2 · Normal · doc-r37：静态模型预测该途径已移除；
    不应推荐默认熔炉配方。</p>
  </article>
  <p>其他自定义机器配方：分析不完整，是否还有其他途径未知。</p>
</main>
```

示例展示结构而非完整网页（链接实际由配置生成，兼容子路径）。真实固定来源和共享长正文使用可点击普通链接；当前目录及 sitemap 只广告当前 View/文档，固定旧页保留时在普通文本中注明可能被替代；可在平台支持时对已过时固定路径提供 noindex 等索引控制，不改写承诺不可变正文，不保证搜索引擎或 LLM 缓存及时更新。外部引用和状态均转义、不自动执行脚本。未修改且适用的短结论也可重复生成在各包，长 Mod 说明共享。未知/基线-only 作为参考注明；不在默认有效组显示为确认。掩码、冲突和失败显示准确层次。内容被搜索引擎或 LLM 截取时关键限定仍紧邻结论。JSON 和 HTML 同一 View/渲染规则、抽样及语义一致性测试。

## 6. 分片预算与增量

| 指标 | 初始实验值 |
| --- | --- |
| 每页有效摘要 | 约 25–64 条，规划均值 50，非固定计数 |
| 可见 UTF-8 正文 | 目标 16–24 KiB，硬上限 32 KiB |
| HTML 文件 | 目标 32–64 KiB，硬上限 96 KiB |
| 导航页 | 150–200 项目标上限，且同样按字节限制 |
| 长正文 | 章节分段、固定导航 |

按主题及稳定键排序、兼顾实际记录/正文/HTML 字节；单条超长拆可读语义章节，摘要保留必要结论及可见继续入口。不得删除状态/条件换取容量。初期每包完整有效索引及必要可读短结论，按产物/主题聚合而非假定每条记录单独一段；诊断和覆盖可通过可见导航访问，不默默删结论。JSON 同字节块共享；HTML 同一 doc_revision 固定路径复用，跨修订即使内容相似也可能重写路径，不在每页嵌入全局 Release/生成时间。页内包版本及实际上下文不可为去重删除。按包/Mod/领域增量，统计整包 doc_revision 变化的写放大；若实测需要再考虑主题级固定命名空间、小分桶、基础+差异索引（客户端只合并已编译结果）。不能用相同正文 hash 代替不同有效投影。

## 7. 验收

禁用 JS 从目录通过别名、名称、资源 ID 查找包内实际获取方式、用途、机制、外部教程；目标 3–5 次页面访问（从已知入口起，复杂分页/消歧可更多）。证明跨实例选择不遍历全部库；源/目标版本一致；魔改/屏蔽/未知不冒充默认机制；大 posting/大型产物组分页、集合关系去重/角色概率、完整键碰撞和游标反例；HTML/JSON 语义一致；双向主题链接无哈希环、旧页可核对当前、相同输入确定输出、未变修订复用、固定旧链接按承诺可达；M2 提前测 10万–100万有效行的 cold search/get、随机命中分散块、实际解码字节/文件数/页数/导航跳数、更新写放大。普通网页 LLM 实际抓取、上下文截断及成功率依平台能力，需后续实测，不保证遵循导航。

### M2.1 实现收敛补充

同一固定知识修订的 HTML 正文及 URL 必须是玩家与普通网页 LLM 共用的唯一公开知识详情。Rspress 继续使用官方 Default 主题，网站首页、搜索及导航链接到该正文；正式主题整合不得通过复制所有知识为第二套 MDX/Markdown、HTML、全量 hydration 数据或 llms-full.txt 来实现。llms.txt 仅入口/导航。结构化 Content/Row、紧凑机器检索索引仍独立存在，不等于两套自然语言正文。M2.1 索引按实际页大小合并小 posting，页内共享摘要、块定位、文档路径及匹配角色字典；大 posting 有界分页，search 不额外逐条读取详情。物理 JSON 资产按实际字节哈希，语义 JCS 哈希不变；读端完整键及有效行校验不变。
