# MPKS 类型注册

版本：0.4.0-draft。type 使用 namespace:name，type_version 使用 SemVer，注册本地固定规则；minecraft 命名空间仅表示项目游戏类型，非官方授权。

初期实现实体、事实、关系、文档、配方、外部资源代表性类型，其他类型按需注册。以 JSON Schema 2020-12、语义说明、正反样本、展示/搜索字段为基本契约。可选有限声明式字段路径、角色、集合、identity/slot、冲突键、基数、影响域及索引投影；不自研任意 DSL。复杂类型可由受信维护者安装锁定代码，读端不自动执行远程插件。

## 1. 槽位与基数

类型声明可靠稳定键、必要资源/provider、条件、成员及命题范围。single 表示同一已知条件/槽位只允许一个有效值；multi/set 表示合法多个成员，set 才可排序去重；ordered 保序；未知条件只报告候选冲突。无稳定语义键使用 ID，不按文本相似度自动合并。配方使用可信原生 recipe ID 及 registry/type/必要 owner 限定，不仅用输入输出。机器模式、维度及替代原料不能丢失。

## 2. 数据与扩展

依 IDENTITY 分离 Resource/Variant/ItemStack/Ingredient/Membership；旧 Metadata/OreDictionary 与现代 Tag/NBT/Data Components 按类型适配；未知匹配器显式未解析。完整配方支持 n 元角色、精确数量、概率、机器和运行条件。M1 最小合成配方只需资源、数量及一种集合引用。mpkb:external_resource 按独立全局资源及带范围关联建模。声明、实际行为及参考的命题/证据规则见 SCOPE；replace 使用完整记录，mask 不等于确认游戏不存在。

## 3. 版本和安全

发布固定 type/version/定义哈希、规范化/索引/渲染规则版本；已发布定义不原地变更。未知类型写端拒绝或先注册，读端安全原始展示及 unsupported_type，不误解结构。限制 Schema 大小、递归、正则和校验预算，禁远程引用/执行数据内表达式；语义扩展通过受信代码。稳定后不兼容语义升 major；当前架构重建不考虑旧版本兼容。M1 校验新增类型无需更改核心存储，合法多值及槽位冲突、类型版本、非法 Schema 及预算反例。
