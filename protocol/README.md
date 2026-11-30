# MPKS M1 实现契约

当前可执行 M1 协议原型；目标架构为 0.5.0-draft，M2-R1/R2 可按新规范直接修订协议与分批校验，不维护旧格式。此目录为独立的纯协议库，不使用旧版编译器或静态格式。JSON Schema 2020-12 固定结构；Python 受信语义规则必须同时校验。规范中的早期 JSON 示例为设计示意，以本目录可执行格式为准。

## 文件与 API

| 文件 | 职责 |
| --- | --- |
| mpks.schema.json | 源记录、目录、资源、条件、证据、覆盖、分析报告及分片结构 |
| strict.py / strict.mjs | 有界严格 UTF-8 JSON、拒绝重复键/非安全整数/分数/指数/-0/BOM/孤立代理；RFC 8785 安全整数子集 |
| model.py | 类型注册、规范化、内容与命题指纹、身份目录、源批次引用校验 |
| compose.py | 资源身份解析、单封闭枚举轴条件单元、显式前态覆盖、证据适用性及诊断 |
| reconcile.py | 已接受生产者贡献与当前报告的纯对账提案，不修改 Git |
| __main__.py | 本地 canonical/validate/hash CLI |

```sh
python -m protocol validate fixture.json --kind knowledge
python -m protocol hash fixture.json
python -m protocol canonical fixture.json
```

源 record 的最小必需字段为 id、type、type_version、claim_kind、polarity、domain、scope、condition、payload、evidence；slot 由受信类型规则生成，输入如提供必须匹配。scope 选择器为 exact / one_of / any（需 reason）/ unknown；缺失的相关环境字段需由调用方的 required 参数判为不确定。condition 支持 unconditional / unknown / exact / one_of / any；当前只允许一个已声明的封闭枚举轴，最多 256 单元，不做区间或任意条件求解。

内置类型 1.0.0：mpkb:entity、mpkb:fact、mpkb:relation、mpkb:document、minecraft:recipe、minecraft:membership、mpkb:external_resource。扩展需要受信本地 TypeRule，禁止从数据执行代码。数量/概率为规范化十进制字符串或 unknown；有序配方保持顺序，无序列表排序但不删除重复输入。集合及别名按明确定义规范化。

## 哈希

使用 digest(domain,value) = SHA256(JCS({format:"mpks/"+domain+"/1",value}))，小写十六进制加 sha256: 前缀。content、claim、prestate、override-claim、report-part 独立域。content 仅包含 type、type_version、payload；claim 包含内容哈希、受信 slot/独立 ID、具体命题正负、范围、条件、领域。prestate 固定具体 claim、已解析 slot 和条件单元。旧证据不匹配具体 claim 时不支持新值。运行时证据仅确认明确观察的目标环境；未知影响保守降级，不以证据数量或状态等级自动裁决冲突。

## 对账

调用者提供受信 management、当前输入和规则哈希及准确 environment；previous 为已接受的独立贡献封套 {management,input_hash,ruleset_hash,item}。人工贡献 management=null。生产者标识/稳定维护目标/领域/dataset 作为稳定管理键，跨构件版本不变。全量完整且明确覆盖当前环境、所有声明分片校验通过时才允许按缺项提出撤销；增量仅显式修改，失败或不完整不按缺项删除。其他来源与人工补充保留，实际接受仍由后续 Git 工作流负责。当前对账只输出 upsert/withdraw/stale/keep；不宣称游戏事实不存在。

## 测试与边界

运行 bash tests/run.sh。tests/protocol/vectors.json 提供确定字节向量；两语言比较域哈希并检查非法输入。Python 测试覆盖协议结构、类型、身份、内容/证据、有限组合、自动对账和外链。M1 是最小代表类型及纯求值/对账，不是完整知识编译器。资源映射及目标环境由受信调用方提供；未解析匹配器、未知条件和复杂证据保持诊断。CLI 的 report/coverage 校验为结构校验；完整报告授权与分片对账须调用 reconcile。发布、物理行/索引、SDK、真实 Minecraft 提取、外部网络检查和完整目标语义场景不属于本阶段。

原 Rspress 官方 Default 模板保留，页面仅展示开发状态；M2/M4 实现新版查询。
