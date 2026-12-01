# MPKS 环境、命题与适用性

> 0.6.0 阶段说明：本文旧有效行/哈希/物理定位为 I2 可执行基线；I3–I5 新目标以 [INCREMENTAL](INCREMENTAL.md) 为准，正式切换时整体替换，不保留旧格式兼容。

版本：0.6.0-draft。按 MC 版本组织，维护范围与实际生效分离。

## 1. 目标环境

- MC/Mod baseline：固定 MC、Mod distribution、已知加载器条件；描述通用知识，不冒充包实际机制。
- Pack：稳定项目 ID、当前明确支持的精确发行版、MC/加载器、Mod distribution/artifact 清单（有缺失显式标明）、影响规则的配置/脚本及内容指纹。
- Profile：同一包确有不同知识规则时的可选模式；普通单一规则包不需复杂 Profile 模型。语言/画面/键位通常不构成模式。
- Observation：具体实例、服务器或不完整观察；unknown 不自动等同另一个 unknown。匹配已知目标才能作为该包证据。

选择器最小支持 exact/one_of/any/unknown，any 须有依据或明确无相关限制；缺失非 any。避免通用版本区间 DSL。实际运行条件（能量、机器模式等）独立于环境。封闭枚举域内的精确子范围可拆分（LAYERS）；未知条件不是全域，未给运行模式不将不同条件下的结果混为一个值。每包默认支持一个明确发行版而非强制上游 latest；旧版本请求返回 retired/unsupported，不代换。已收录的各 MC 版本及 Mod 基础知识长期独立维护；仍在当前包使用的精确 Mod 例外保留。

## 2. 明确命题与证据

claim_kind 为 declaration / effective_behavior / reference。方法 file_declaration、static_model、inheritance、runtime_observation、manual_observation、document 等均需限定被支持命题、范围、条件与覆盖。证据接受/来源信誉不自动确定实际生效。先核对 claim fingerprint 的主体、具体值、范围和条件，再核对原观察环境及依赖；继承/缩小条件不得扩大原证据的支持范围。反驳/支持冲突不能用状态等级或最新时间自动裁决。静态预测是 effective_behavior 的预测，不能因文件声明 confirmed 而升级。覆盖按环境、领域、观察层次分别记录输入完整性、解析成功、语义支持、缺失/超限；不是一个全局百分比。

| 依据 | 对应命题/允许适用性 |
| --- | --- |
| 明确文件值已提取 | declaration confirmed（仅文件声明） |
| 有限静态模型完整求解且条件匹配 | effective_behavior statically_resolved |
| 有理由继承且相关影响未阻断 | effective_behavior inferred；充分独立证据才 confirmed |
| 基线可读但包适用未建立 | baseline_only |
| 未知条件/潜在修改/证据不足 | unknown，附 impact=potential 或具体原因 |
| 直接充分证据（含适用条件下实测） | 对明确命题 confirmed，不推广未观察范围 |
| 明确不匹配/不适用 | not_applicable |

状态最小为 confirmed/statically_resolved/inferred/baseline_only/unknown/not_applicable；scope_match（match/no_match/indeterminate）及 impact（none_known/potential/changed）可在编译时生成。none_known 不代表已经证明未变。覆盖 complete/partial/unknown/not_applicable；声明扫描 complete 不等于行为 complete。未知影响按最小安全领域传播，只有足够明确且覆盖该影响的证据解除；无关领域可独立判断。允许推定结果正常显示但标注，不把所有不确定知识隐藏，也不能把它显示为确认。

## 3. 否定、参考及冲突

明确否定的命题必须标明 domain 和 claim_kind。撤销一条自动提取记录只代表源知识不再有效，非游戏不存在。精确槽位未收录只能说明索引未找到，不能推出游戏中不存在；confirmed_absent 仅在适用的完整有限域或直接否定证据支持相应命题时返回。静态预测删除可作为预测屏蔽/否定，不是实际 confirmed_absent；网络失败、预算截断及普通搜索未命中不是否定。结果的执行、存在、适用性、冲突及查询完整性分开（QUERY）。

参考资料可以有多个 MC/Mod/包范围或 unknown；按关联过滤，旧版/范围未知作为标注参考，不承诺历史包有效视图。冲突候选不能当唯一确定事实，合法多值不误判。测试：跨 MC、同名 Mod fork、不同配置、声明与行为冲突、两个未知观察不合并、旧包退役、无证据否定。
