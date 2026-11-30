# MPKS 身份、引用与规范化

目标协议：0.3.0-draft。

## 1. 三种身份与内容相等

| 标识 | 语义 |
| --- | --- |
| Resource Coordinate | 游戏资源符号：registry + 原生 resource ID，可选经声明的 provider discriminator |
| Logical ID | 稳定逻辑实体或知识的身份，跨修订不变 |
| Record Revision ID | 不可变 Record 修订哈希 |
| Content Hash | 类型化正文的字节身份 |
| Profile ID | 已确认的知识规则环境标识；不代表完整安装实例 |
| Layer ID / Revision | 稳定知识层身份 / 不可变层及依赖哈希 |
| Binding State Hash | 某 Layer/Logical ID 的权威绑定状态哈希 |
| Authority / Partition / Publisher / Node ID | 独立维护、分区、发布、物理托管身份；不依赖 URL |
| Catalog Revision | 不可变联邦目录及固定选择哈希 |
| Snapshot / Release ID | 不可变有效视图 / 发布清单哈希 |

资源坐标可跨包使用，但只是符号，不保证同名注册项的提供者、属性或行为相同。禁止把 registry + namespace + path 当成无条件全局语义身份。Logical ID 不由标题、译名、数组位置、物理地址或内容哈希派生。

## 2. 分配及解析

逻辑 ID 初始语法 `mpkb:<authority>/<kind>/<local>`，authority、kind、各路径段采用非空 ASCII 小写字母/数字及内部点、下划线、连字符，禁止 .、..、转义、查询、片段。authority 在各 Repository 管理，加入公共目录后以 FEDERATION 的授权映射唯一分配；可由可信导入器使用稳定提供者/来源键。Fork 不自动获得上游 authority 写权限；独立命名空间/社区分支不冒充官方。authority、partition、publisher、node、layer IDs 按稳定受控命名定义，域名和 GitHub 账号只是可变定位；具体字段 M1 固定。同一可信来源的稳定标识可自动复用，未知时创建独立身份或候选映射；不得用显示名自动合并。原生 ID 另存，按注册表原生语法保留，不强制套用 MPKB ID。

每个目标 Snapshot（基线或 Profile）固定资源映射：coordinate → logical_id（以及解析状态）。同一坐标在不同 Profile 可指向同一或不同实体；同一 Snapshot 下必须唯一解析，否则返回 ambiguous 或 unresolved。provider discriminator 必须有证据并在映射中声明；不能由玩家猜测。确需多个同坐标对象时，使用可辨别的限定资源坐标或逻辑引用。映射变化生成新 Snapshot，旧映射不可被改写。合并/别名迁移保留重定向历史，拒绝循环；不得重新分配已接受的 ID。

## 3. 引用种类

- resource：registry + id，可选 provider，在固定 Snapshot 解析，适合可跨包共享的配方/标签正文。
- logical：logical_id，在明确 Snapshot 选择有效 Record，适合社区文档、任务等持久身份。
- pinned：带对象种类的固定 revision/content/snapshot 引用；用于证据、历史及可复现计算，不依赖 latest。
- unresolved：原始名称、候选及观察环境，仅在提案或明确非有效候选中出现。
- physical：发布清单中的角色、节点、相对路径及块哈希，禁止进入知识正文。
- layer/dependency：固定 Layer Revision 和必要的分区 Release/对象定位；禁止 latest 或未授权的跨分区身份覆盖。

所有解析须固定上下文、验证目标种类；无唯一结果时不得自动选第一项。跨环境查询显式分开。资源引用让相同 typed payload 得到相同 Content Hash；这只保证物理去重。两个 Profile 内引用的实体可以不同；派生结果的缓存键必须纳入固定 Snapshot 或实际依赖修订。物理位置来自受信清单，禁止越界路径、危险协议及不受信重定向。

### 3.1 外部资源身份

外部资源为普通逻辑 Record，类型 mpkb:external_resource。URL 是外部定位，不是权威身份、内容哈希或内部数据块地址。链接改址/替代可生成新修订，去重用保守规范化及来源 ID，不能按标题或猜测 URL 参数直接合并；外部来源不参加必需内部对象可达性闭包。外部引用可关联证据，但不可作为受信任的节点位置执行。

## 4. Minecraft 资源、变体与匹配

资源坐标是符号，不强制包含数量或匹配条件。Minecraft 类型扩展分开 Resource（registry/native id/provider）、Variant（旧版 metadata/状态等）、ItemStack（资源/变体/数量及 NBT 或 Data Components）、Ingredient（精确栈/资源、Tag、OreDictionary、通配 metadata、替代集合及版本相关条件）、Membership（集合成员与条件）。Tag/OreDictionary 符号解析至目标 Snapshot 的集合，不能把它们当单一物品 ID 或在配方正文提前展开全部成员；成员变化应更新有效关系索引而非无条件改写配方。不同 MC 时代的表达语义由类型定义，未知匹配器保留原始描述/未解析状态，不假设等价。核心不负责完整游戏匹配引擎。

## 5. 两阶段规范化

业务规范化先于规范化序列化，不得把 JCS 当作业务等价算法。

1. 严格解析原始 UTF-8 JSON，拒绝重复对象键、孤立代理、BOM（协议输入）、非有限数、非整数 JSON number 和超出 JS 安全整数范围的数。M1 需明确定义原始 number token 规则并测试解析前的精度/重复键问题，不能仅依赖 JSON.parse 后的 Schema。建议 M1 使用无小数点/指数的整数 token，负零拒绝或明确规范为 0（统一测试），精确量用字符串。
2. 按固定类型版本做业务规范化。精确十进制无 +、指数、无意义前导/尾随零，-0 归一为 0；单位、分数按类型规定，不随意转换。集合字段仅当声明为集合才以成员规范化字节排序去重；有序数组保序。字段 NFC 仅在类型规则要求时做；原始正文不得全局 Unicode 改写。搜索另用可版本化归一化。
3. 使用成熟 RFC 8785 JCS 实现（https://www.rfc-editor.org/rfc/rfc8785），按 UTF-16 code units 递归排序键，按 JCS 输出 UTF-8，无额外空白。使用受限 JSON 子集，安全整数边界为 ±9007199254740991。
4. 对规范化信封计算 SHA-256，文本表示 `sha256:<64 lowercase hex>`。对象种类和格式版本进入哈希域；hash 字段不参与自身哈希。Content 只覆盖固定信封、type/type_version/payload；Record、Binding、Layer Revision、Composition Plan、Snapshot、Release、Catalog Revision 等各自有固定哈希域。哈希依赖为 DAG，不含未来对象的哈希。传输块哈希基于 HTTP 解码后的原始字节；逻辑内容哈希与块哈希不可混淆。

相同哈希不证明语义等价、来源可靠、发布者身份。类型版本及业务规则须由 Release 固定。架构重建期不要求兼容旧草案/原型哈希或 ID 格式；新设计内部固定对象哈希仍不得原地更改。

## 6. 验收

Python/JS 共享规范化字节与 SHA-256 golden vectors，包含非 BMP 键排序、转义、重复键、负零/指数/小数、精度溢出、UTF-8、集合/有序数组、单位及内容/绑定分离。增加两包相同符号引用共用正文、不同提供者/配置仍分别解析、跨 Snapshot 缓存隔离等反例。M1 选择具体成熟库和依赖版本后才宣称互操作，本文不是已实现测试。
