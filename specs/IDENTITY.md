# MPKS 身份、槽位、引用与规范化

> 0.6.0 阶段说明：本文旧有效行/哈希/物理定位为 I2 可执行基线；I3–I5 新目标以 [INCREMENTAL](INCREMENTAL.md) 为准，正式切换时整体替换，不保留旧格式兼容。

版本：0.6.0-draft。

## 1. 标识

| 标识 | 语义 |
| --- | --- |
| Instance ID | 独立部署的稳定身份，不是域名；Fork 自行分配，导入保留来源 |
| Mod Family / Distribution / Artifact | 项目、官方/移植/分支/加载器发行系列、确切 JAR 哈希与版本 |
| Pack ID / Project Ref | 稳定整合包项目及可核实的平台项目 ID |
| Resource Coordinate | registry + 原生 ID，可选有依据 provider discriminator |
| Knowledge ID | 本地稳定记录身份，如 mpkb:example/recipe/steel；导入保留来源或显式映射 |
| Knowledge Slot | 类型生成的主体/属性或配方/合法成员键；比较时限定目标环境、命题类别及已知条件单元 |
| Content Hash | 类型化正文规范化字节身份，不证明语义/来源相同；claim fingerprint 固定具体值和命题范围，row_hash 固定有效行 |
| View ID / Release ID | 固定逻辑投影和不可变发布清单身份 |

Mod family 可关联 CurseForge/Modrinth/官方项目，distribution 区分加载器、官方/移植/维护分支；artifact 记录确切文件哈希、声明版本及依赖。相同 mod_id、版本号或译名不能直接证明同一发行系列；未知来源保留独立候选。Pack 项目以稳定 ID、平台 ID 映射、别名消歧，不依赖显示名。独立实例相同 ID 不产生全局权威；查询身份至少为 instance_id + pack_id + view_id，冲突实例 ID 必须显式处理，不能仅据自报身份信任。

## 2. 知识槽位

slot 由固定类型版本生成的结构化有序元组，如 ["recipe","example:pressing","example:steel"]；基础比较键包括固定目标环境、解析后的资源/provider、类型语义、claim_kind、必要成员键；条件先独立表示，再按 LAYERS 将已知封闭有限域中的记录展开为不相交条件单元，最终比较键 = 基础槽位 + 条件单元。native recipe registry ID（含所需 registry/type/owner discriminator）优先；没有可靠原生 ID 的旧版/自定义配方，可用受信适配器提供且有依据的稳定来源键（如固定命名注册入口与明确成员）；文件行号、数组顺序、输入输出正文哈希仅作当前观察定位/内容去重，不能单独证明跨版本身份。无法可靠定位同一配方时保留独立 ID/候选及不确定影响，不自动覆盖或猜测同名等价。机器属性用主体、属性；合法多值用成员键。具体类型声明哪些字段必要，ID 不足时不自动合并。不同 ID 但同一可靠槽位可产生明确覆盖；相同输入输出的两种独立配方不自动合并。原始 slot 可作为候选检索键，只有目标映射明确才用于确定性覆盖。不能仅以短哈希或字符串拼接判断相等。自由文档/攻略等无可靠槽位用稳定 ID，未知条件只产生提示。

## 3. 引用

resource（registry/id/provider）和集合符号由固定 View 映射，歧义返回 unresolved/ambiguous，不能猜选第一项。logical 指本地知识 ID，pinned 指明确内容/输入哈希；physical 仅发布清单/索引内部节点路径及哈希，不能进入语义正文。必需内部引用必须存在/类型匹配；源层上下文符号允许延迟到编译，未解析不作已确认有效。派生结果固定真实输入，不引用未来自身 View/Release。

引用的保留语义：当前有效查询/构建所需为强引用；Git 历史来源、旧审计为历史引用，可冷归档不进入在线闭包；外部 URL/出处为参考，不是必需内部资产。外部资料 URL 不是知识 ID，保守规范化，不随意删除有语义参数/片段。

Minecraft 资源、变体（metadata/状态）、ItemStack（数量、NBT/Data Components）、Ingredient（精确栈、Tag、OreDictionary、通配和其他匹配条件）、Membership（成员及条件）独立建模。配方引用集合，不提前将全部成员塞进配方正文；实际匹配及关系索引由目标 View 决定。不同版本原料语义由类型表达，不实现任意匹配器。

## 4. 哈希及规范化

严格 UTF-8 JSON，拒绝重复键、孤立代理、BOM、非有限数、非整数或超 JS 安全整数范围；M1 明确整数原始 token（不允许指数/小数、负零政策固定）；精确数量为十进制字符串。业务规范化先于序列化：集合仅声明后排序去重，有序保序，单位/条件按类型；不可全局改写 Unicode 正文。搜索另用固定规则。

使用成熟 RFC 8785 JCS（https://www.rfc-editor.org/rfc/rfc8785）对规范化对象 UTF-8 编码，SHA-256 表示 sha256: 加 64 位小写十六进制。正文哈希域含 format/type/type_version/payload，不含 ID、范围、审核、证据、物理地址；claim fingerprint、覆盖前态、有效行及 View 使用不同明确哈希域，含其所需语义上下文（KNOWLEDGE/LAYERS/STORAGE）。哈希计算不得因字典局部下标或物理路径而改变逻辑命题身份。物理资产哈希覆盖 HTTP 解码后的完整字节。哈希依赖无环，不含自身或未来对象；View ID 固定逻辑投影/规则；HTML 使用渲染前确定的固定文档修订命名空间、清单另固定实际字节哈希，不由尚未生成的文档/索引哈希计算；Release 再固定 View manifest 及资产，见 PUBLISHING/STATIC-INDEX。

M1 Python/JS golden vectors 验证重复键、原始数字、非 BMP 排序、转义、集合、内容与范围/证据分离；测试同名 fork、slot 不误合并、范围不同的共享正文及上下文缓存隔离。无旧架构兼容。

## 5. 类型化对象、局部引用及 View ID

对象入口采用判别式完整规范键：注册资源/集合包含 kind、registry、原生 ID、provider，未解析符号显式标记；实际有限变体/具体栈含父资源及必要组件；任务、机器、多方块、配置、机制、主题、项目和知识使用明确 kind 与受信稳定作用域/ID。不同类型/provider/同名不合并；仅引用、歧义及未知不证明存在，不枚举无限状态。M2-R1 固定字段及正反向量。名称仅发现而非身份。RID/KID 仅构建临时编号；发布用稳定前缀、完整键、页内 ID 及固定块引用，不能跨 View 解释。参与位置在规范化有效 payload 中解释，保留实际重复/顺序。BUILD 定义有界逻辑 View 哈希，与物理布局独立。
