# MPKS 最小知识模型

> 0.6.0 阶段说明：本文旧有效行/哈希/物理定位为 I2 可执行基线；I3–I5 新目标以 [INCREMENTAL](INCREMENTAL.md) 为准，正式切换时整体替换，不保留旧格式兼容。

版本：0.6.0-draft；逻辑字段示例，M1 固定正式 Schema。源以 Git commit 固定，不再要求 Record/Content/Binding/ChangeSet 等七类独立持久化对象和父修订链。

## 1. 源数据及发布投影

| 源结构 | 语义 |
| --- | --- |
| Knowledge | 稳定 id、type/type_version、slot（可无）、payload、scope、claim_kind、证据及生产来源 |
| Scope | MC、Mod family/distribution/artifact、包及必要规则模式；可内嵌 |
| Override | 包内针对槽位的 add/replace/mask、预期前态、证据 |
| Evidence | 固定具体命题值/条件/观察环境的 claim fingerprint，支持/反驳/背景、来源定位、方法、边界及许可；可内嵌或共享引用 |
| Coverage | 领域、目标环境、观察层次、完整/部分/未知与潜在影响 |
| External Resource | 独立链接知识及可多范围的 subject 关联 |

以上是结构而非六套存储系统。Source manifest 固定分批数据、类型与环境清单；证据可按需引用，不能强制每条记录一个文件。Git 历史用于修订及审核；独立内容哈希仅用于规范化去重、预期前态、完整性。稳定 ID 不由正文哈希派生。

发布 View 是固定目标环境的有效投影，包含槽位、选中内容/来源 ID、解析资源、适用性、证据、未知影响及覆盖。可同时保留冲突候选及屏蔽说明。Release 固定各 View 与物理资产；无可变查询写入，不能反推生成产物为源。发布以共享 Content、Effective Row、类型化对象/名称/身份索引、混合邻接、共享摘要和唯一 HTML 为物理投影（STORAGE/STATIC-INDEX）；相同 payload 只存一份可共享正文，目标环境、命题、状态、条件及证据按有效行或公共字典固定，不误以正文哈希代替有效行身份。

## 2. 最小记录

```json
{
  "id": "mpkb:example/recipe/steel",
  "type": "minecraft:recipe",
  "type_version": "1.0.0",
  "slot": ["recipe", "example:pressing", "example:steel"],
  "claim_kind": "effective_behavior",
  "scope": {"minecraft": "1.12.2", "distribution": "example:mod-forge"},
  "payload": {
    "recipe_type": "example:pressing",
    "inputs": [{"ref": {"kind": "resource", "registry": "minecraft:item", "id": "example:iron_dust"}, "amount": "2", "unit": "item"}],
    "outputs": [{"ref": {"kind": "resource", "registry": "minecraft:item", "id": "example:steel_ingot"}, "amount": "1", "unit": "item"}]
  },
  "evidence": [{
    "method": "static_model",
    "relation": "supports",
    "claim_ref": "sha256:<claim-fingerprint>",
    "observation_scope": {"minecraft": "1.12.2", "artifact": "sha256:<jar-hash>"},
    "source": "scripts/example.zs",
    "limits": "synthetic static model"
  }],
  "synthetic": true
}
```

例为虚构，哈希占位符不是可校验向量。slot 是类型规则产生的结构化键，含必要条件/成员区分；不能依赖分隔符碰撞。具体含义见 IDENTITY/TYPES。claim_kind 只描述命题：declaration（文件/源码声明）、effective_behavior（目标游戏机制）、reference（背景/外部资源）。静态预测是 effective_behavior 的证据方法和适用性，而非实际已确认的事实；同一 payload 不同命题不可相互冒充。允许将观察文件声明作为 evidence 支持一个预测，但不得自动升级为确认实际行为。M1 规定方法和命题兼容表。

## 3. 类型、数值和条件

强类型数据保留原料、产物、角色、数量、概率、可选/替代及顺序；通用事实/关系用主体、谓词、值和简单条件；长文档保留语言、章节及明确引用；外部资源见 EXTERNAL-RESOURCES。精确量为规范化十进制字符串+单位，不把缺失、unknown、不适用、0、否定混为一谈。条件与环境 Scope 分开：运行模式、温度、通电等只用有限明确相等/集合语义；对已声明、封闭且有界的枚举域按 LAYERS 拆成不相交单元；复杂条件/未知交集保留候选，非通用推理器。配方角色及确定/概率产出必须保留，不能将工具/催化剂当消耗、将随机产出当保证。

资源/集合引用在目标 View 解析。相同正文可能因 Tag/OreDictionary、provider 等映射变化而行为不同。合法多值按类型声明区分；同一实际事实槽位的互斥值才是冲突，不能按主体名合并所有配方。文档/经验无稳定语义键时保留独立 ID，不猜测等价。

## 4. 证据、状态和历史

Evidence 至少有 claim fingerprint（或可确定性计算该指纹的固定命题描述）、实际观察环境与条件、supports/refutes/background、采集方法、可定位来源、必要时间/输入哈希、公开及许可限制。claim fingerprint 由 type/type_version、可解析的主体/槽位或局部知识 ID、claim_kind、正/负命题、规范化值或内容哈希、命题范围/条件组成，使用 IDENTITY 的规范化及独立哈希域；不能只关联可变 Knowledge ID。被反驳的命题也固定其具体值；背景证据不证明事实。证据的原观察范围与当前命题适用范围分别保存，继承或条件拆分需显式验证原命题对目标子范围的支持，不修改原观察。具体值、单位、条件、主体、范围或依赖变化时重新检查证据；旧 80 FE/t 证据不得直接证明新 120 FE/t。证据只支持其覆盖的命题；确认/预测/推定冲突先检查范围、证据和时间，不能只按状态等级、证据数量或时间最新自动选胜者。LLM 总结非原始证据；外链只有检查到的具体章节/时间点/命题才支持事实。分析器版本、机制指纹、输入清单不进入正文去重哈希。私有原件不写公开 Git；保留合法的脱敏依据。派生值固定实际输入内容/环境指纹、算法版本及参数，不引用包含自身的未来输出 View；依赖变化标待复核。

只持久化必要的证据、范围、已接受源内容及覆盖。Git 接受不升级证据；适用性由有限判定规则（SCOPE）生成。查询的冲突、存在性、分页、执行失败是投影/查询状态，不必为每条记录永久保存全部状态。历史 Git commit 和审计引用可离线保存，不要求所有历史正文在线。撤回依法优先。

## 5. 写入及验收

统一导入接收最小 typed payload、范围和来源，稳定 ID/slot、具体命题证据、必要覆盖意图及自动产出归属（REPOSITORY）；产生可审核文件差异，不再建立 ChangeSet 操作账本。非受权草稿不得进入源。M1 验证合成正反例、不同命题的同值、同槽位不同 ID、合法多值、外部资源多范围、未知引用与精确数量；M2 同一 View 的 JSON/HTML 一致。
