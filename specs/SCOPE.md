# MPKS 适用范围、环境与版本语义

目标协议：0.3.0-draft。知识维护范围和实际适用性独立；LAYERS 定义组合。

## 1. 范围与目标环境

知识层可按精确 MC 版本、Mod identity、精确 Mod 构件/发行版本集合、明确 Mod 组合、整合包及规则 Profile 组织。M1 仅要求有限的精确值/集合及明确条件，不构建通用版本范围 DSL；缺失不是 any。Mod + MC 通用维护范围不证明其全部发行版本生效；精确版本、加载器及依赖对有关知识必须记录。

| 层次 | 含义 |
| --- | --- |
| MC / Mod baseline | 独立的基础知识查询范围；Mod 基线可涉及多个明确版本或尚未确定的版本条件 |
| Pack Release | 稳定 pack_id 与精确发行版、MC/加载器、Mod 构件清单 |
| Knowledge Profile | 当前受支持 Pack Release 的已声明知识规则/配置变体，固定 Composition Plan |
| Instance / Observation | 实际安装、服务器或不完整观察，不自动等同 Profile |

Profile ID 受控，描述修订固定；影响知识的配置、脚本、资源、依赖及游戏模式参与适用性判断，画面、键位、语言通常不参与。规则改变须更新组合/描述并按影响范围分配 Profile；不完整观察有独立 ID，两个 unknown 不意味着环境相同。实例映射 confirmed/tentative/unresolved，后两者不能冒充精确目标。Profile 不是完整安装目录指纹；局部覆盖可独立记录。

Snapshot 目标为明确 baseline 或 pack Profile。MC 版本默认隔离；相同内容允许字节去重但不推断语义跨版本。整合包查询固定实际清单及规则；不需要为每个 Mod 精确版本建立独立公开知识库，特殊机制以该包的实际证据及覆盖为准。

## 2. 范围匹配、适用性与证据

| 维度 | 值/语义 |
| --- | --- |
| scope_match | match / no_match / indeterminate：声明范围对目标是否匹配 |
| applicability | confirmed / statically_resolved / inferred / baseline_only / unknown / not_applicable |
| impact | none_known / potential / changed：是否检测到可能影响；none_known 不是未变证明 |
| evidence method | file_declaration、static_model、runtime_observation、manual_observation、document 等；含命题、条件及证据范围 |
| coverage | complete / partial / unknown / not_applicable，按领域与观察层次 |
| review/evidence strength/validity/conflict | KNOWLEDGE、REPOSITORY 定义，独立于以上维度 |

confirmed 表示足够证据支持该具体命题在目标范围成立（可以是文件定义命题，不自动成为运行时行为命题）；statically_resolved 表示在明确受支持的静态模型和条件下得出的预测；inferred 是依据稳定机制或继承规则推定；baseline_only 是仅知道默认定义；unknown 无法判断；not_applicable 有明确不匹配/失效依据。impact potential 必须保守降级相关尚未证实的结论；直接独立证据若足以涵盖影响范围可解除阻断，保留理由。静态模型的完整性不自动升级为运行时行为的完整性。

Scope 选择器使用明确 exact/one_of/any/unknown；any 必须有证据或已接受政策，复杂区间后置。匹配不等于生效；仅匹配范围不能自动赋 confirmed。运行条件（通电、温度、机器工作模式等）独立于 Profile。未知输入不得默认满足限制。

## 3. 继承及当前版本

按 LAYERS 的固定依赖及显式覆盖组合。允许程序根据固定基线、变化及覆盖证据批量复用，亦允许受权推定继承但必须标注。未检测到修改不等于没有修改；不完整分析与未知影响须降低适用性。精确 Mod 版本/配置变化造成的例外可在包层维护或共享 delta；包的实际有效证据优先于通用默认知识，不能无条件覆盖其他范围。

每个目录/authority 下每个 pack_id 默认一个明确当前受支持 Pack Release（不强制上游 latest），可包含多个有意维护的规则 Profile。旧发行版默认 retired/unsupported，允许自愿额外历史支持，但非基础要求。用户指定旧版时不得偷换到当前版本。已收录 MC 版本及其通用 Mod 知识长期保留，与包历史分离；仍被当前包使用的精确版本例外保留。发布回滚和审计不等于历史包在线服务，见 PUBLISHING。

区分协议/类型、MC/加载器/Mod、Pack Release、Profile/Layer 修订、Record/Binding、Snapshot、Release 和 Catalog Revision。固定历史发布在其承诺保留窗口内不可改写；不要求兼容旧架构原型。

### 3.1 外部资料的适用范围

Wiki、教程、视频等可具有明确 MC/Mod/包版本范围，也可仅与某主题关联而版本未知。未知范围允许作为独立参考结果展示，不推定适用于全部 MC 版本或当前整合包。旧包专用资料可按许可保留为标注旧版的独立链接，不构成恢复该包历史有效快照的承诺；当前包推荐默认优先当前适用/已知相关资料，历史及未知范围另行标明。详见 EXTERNAL-RESOURCES。

## 4. 覆盖、否定与冲突

Coverage 描述具体目标、领域/注册表、观察层次（文件定义/静态模型/实际运行）、来源方法版本、输入清单、边界、限制。complete 只对明确有限领域与命题成立。未知脚本/注入可能影响全域时降低相关实际结论覆盖，仍可保持“文件声明已完整扫描”的独立覆盖。确认不存在只允许直接否定证据或完整适用领域的确定性精确规则；网络失败、搜索未命中、预算截断、静态预测删除均不自动成为实际 confirmed_absent。

同一 Snapshot 每逻辑 ID 至多一个正常有效选定修订；候选冲突和合法多值按 TYPES/LAYERS 处理。测试：两个 MC 版本、同 Mod 精确版本例外、语言变化不产生 Profile、两个未知观察不合并、配置/脚本潜在影响、基线查询与包实际结果分离、旧版退役不替换、仍被当前组合引用的基础层保留。
