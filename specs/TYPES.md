# MPKS 类型注册与扩展

目标协议：0.3.0-draft。

## 1. 通用信封

type 采用 namespace:name，ASCII 小写；type_version 为 SemVer。mpkb 为核心命名空间，minecraft 为项目维护的游戏类型（非 Mojang 官方授权）；社区使用受控命名空间。类型不是物理表或软件包。初期只实现 mpkb:entity、mpkb:claim、mpkb:relation、mpkb:document 中代表性子集及合成 minecraft:recipe、新扩展测试类型，随后补齐，不穷举 Minecraft。

## 2. 三档能力（组合，不需自研 DSL）

核心注册类型增加 mpkb:external_resource，表示外部 Wiki、教程、视频、官方文档等，不等同于 Minecraft Resource Coordinate 或 Evidence。M1 定义最小链接、类别、标题、目标关联、声明范围和语言字段，M2 验证独立读取与搜索；高级抓取、摘要、链接检查均可选。详细语义见 EXTERNAL-RESOURCES。

| 档位 | 必须支持的内容 | 阶段 |
| --- | --- | --- |
| L1 基础 | 固定 JSON Schema 2020-12、语义说明、基础字段展示与显式搜索投影；无专用核心代码 | M1/M2 |
| L2 有限声明 | 引用路径/目标种类、角色、基础关系索引、集合规范化、可选确定性身份/冲突键 | M2–M4 |
| L3 受信代码 | 复杂语义验证、计算、渲染、迁移；维护者安装并锁版本 | 可选后续 |

L1 最低定义：type/version、对象种类、维护者/许可、Schema、正反样本、基础展示及搜索字段。L2 只使用有限路径选择（例如 JSON Pointer 加明确数组逐项选择）、固定字段投影和内建规则；具体语法 M1 定义。禁止任意表达式、模板执行、任意网络调用或把 JSON Schema 演变为计算语言。

## 3. 身份及冲突声明

类型可声明稳定来源键提取、确定性冲突键、基数及条件区分字段；未声明时只检查同一明确目标绑定的并发及已知冲突，不依据文本相似度自动合并。

| 规则 | 意义 |
| --- | --- |
| single | 同一已知条件和冲突键只允许一个确定值 |
| multi | 多个合法独立事实，按来源身份或成员键区分 |
| set | 成员无序，只有声明后允许规范化去重 |
| ordered | 顺序有语义，必须保留 |
| conditional | 仅明确重叠条件下比较互斥值；不可判定则候选冲突 |

配方身份优先可信 registry 原生 ID + 来源映射，不仅按输入输出合并。机器不同工作模式能耗、多个维度生成、可替代原料应保留。条件与 Scope 分离。复杂语义由可信插件或人工审核，不在核心实现通用推理。

## 4. Minecraft 表达与层覆盖

遵循 IDENTITY 的 Resource/Variant/ItemStack/Ingredient/Membership 分离。配方保留原生 registry 身份、原料集合引用、数量、匹配条件、角色、概率和运行条件；1.12.2 metadata/OreDictionary 与现代 Tag/NBT/Data Components 通过版本相关类型表达，未知原料匹配不能当作精确匹配。最小 M1 合成配方只需资源、数量及一种集合引用，不实现所有版本的匹配器。

类型可声明有限依赖/影响域和索引投影。Layer replace 以完整 Record 修订覆盖明确目标，不要求通用字段补丁；mask 与 confirmed_absent 分离。Analyzer 的脚本、字节码及专用适配器不进入核心 Schema 执行环境。联邦 TypeDefinition 以 authority 授权及固定哈希校验，不可信远端插件不得运行。

## 5. 注册和安全

类型定义与 Schema 一经发布不可原地替换；以 (type,version) + 定义哈希固定，Release 固定实际 registry 根、规范化/索引规则版本及必要受信插件版本/哈希。相同版本不同内容拒绝。严格公共信封；payload 扩展只在 Schema 允许处。先验证原始输入及公共结构，再固定本地 Schema、引用/范围/语义检查。未知类型写端应先注册或返回 unsupported_type，读端可返回安全原始 payload 和元数据，不应使整个 Release 不可读。

禁止远程 Schema 引用、自动安装或执行提案代码。限制 Schema 大小、递归深度、引用数量、正则复杂度、输入大小和校验预算；超限拒绝或明确 unsupported，不标为校验成功。L3 仅在受信构建环境安装、测试、锁定；普通读端不下载执行插件。声明式扩展不得要求所有客户端理解其专用字段。

## 6. 版本及重建策略

稳定后不兼容字段或语义升 major，兼容扩展升 minor，非语义修正升 patch。旧定义仍可按对应 Release 解释；迁移生成新 Content/Record，不能改旧哈希。预稳定允许破坏性变更，但记录原因及测试；旧原型及所有旧架构草案无兼容、迁移器、双轨读取义务；本设计内固定发布和类型不可变约束仍适用。

## 7. 验收

新增 L1 类型无需改存储/基本 Query，L2 仅声明即可生成基础引用及关系索引；未知类型安全降级；不同版本 Schema 并存；同版本哈希冲突拒绝；非法远程/超深 Schema 拒绝；合法多值不被误判冲突。复杂插件、通用谓词推理、任意条件语言和完整单位换算均非 M1 门槛。
