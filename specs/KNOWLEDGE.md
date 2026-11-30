# MPKS 最小知识模型

版本：0.4.0-draft；逻辑字段示例，M1 固定正式 Schema。源以 Git commit 固定，不再要求 Record/Content/Binding/ChangeSet 等七类独立持久化对象和父修订链。

## 1. 源数据及发布投影

| 源结构 | 语义 |
| --- | --- |
| Knowledge | 稳定 id、type/type_version、slot（可无）、payload、scope、claim_kind、证据及生产来源 |
| Scope | MC、Mod family/distribution/artifact、包及必要规则模式；可内嵌 |
| Override | 包内针对槽位的 add/replace/mask、预期前态、证据 |
| Evidence | 具体命题、来源定位、方法、边界、必要哈希及许可；可内嵌或共享引用 |
| Coverage | 领域、目标环境、观察层次、完整/部分/未知与潜在影响 |
| External Resource | 独立链接知识及可多范围的 subject 关联 |

以上是结构而非六套存储系统。Source manifest 固定分批数据、类型与环境清单；证据可按需引用，不能强制每条记录一个文件。Git 历史用于修订及审核；独立内容哈希仅用于规范化去重、预期前态、完整性。稳定 ID 不由正文哈希派生。

发布 View 是固定目标环境的有效投影，包含槽位、选中内容/来源 ID、解析资源、适用性、证据、未知影响及覆盖。可同时保留冲突候选及屏蔽说明。Release 固定各 View 与物理资产；无可变查询写入，不能反推生成产物为源。发布内容可共享哈希相同 payload，独立保存环境、证据、状态和定位。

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
  "evidence": [{"method": "static_model", "source": "scripts/example.zs", "claim": "effective_behavior", "limits": "synthetic static model"}],
  "synthetic": true
}
```

例为虚构。slot 是类型规则产生的结构化键，含必要条件/成员区分；不能依赖分隔符碰撞。具体含义见 IDENTITY/TYPES。claim_kind 只描述命题：declaration（文件/源码声明）、effective_behavior（目标游戏机制）、reference（背景/外部资源）。静态预测是 effective_behavior 的证据方法和适用性，而非实际已确认的事实；同一 payload 不同命题不可相互冒充。允许将观察文件声明作为 evidence 支持一个预测，但不得自动升级为确认实际行为。M1 规定方法和命题兼容表。

## 3. 类型、数值和条件

强类型数据保留原料、产物、角色、数量、概率、可选/替代及顺序；通用事实/关系用主体、谓词、值和简单条件；长文档保留语言、章节及明确引用；外部资源见 EXTERNAL-RESOURCES。精确量为规范化十进制字符串+单位，不把缺失、unknown、不适用、0、否定混为一谈。条件与环境 Scope 分开：运行模式、温度、通电等只用有限明确相等/集合语义；未知或重叠条件保留候选，非通用推理器。

资源/集合引用在目标 View 解析。相同正文可能因 Tag/OreDictionary、provider 等映射变化而行为不同。合法多值按类型声明区分；同一实际事实槽位的互斥值才是冲突，不能按主体名合并所有配方。文档/经验无稳定语义键时保留独立 ID，不猜测等价。

## 4. 证据、状态和历史

Evidence 至少有被支持/反驳的具体命题、适用范围、采集方法、可定位来源、必要时间/哈希、公开及许可限制；支持/反驳/背景区分。LLM 总结非原始证据；外链只有检查到的具体章节/时间点/命题才支持事实。分析器版本、机制指纹、输入清单不进入正文去重哈希。私有原件不写公开 Git；保留合法的脱敏依据。派生值固定实际输入内容/环境指纹、算法版本及参数，不引用包含自身的未来输出 View；依赖变化标待复核。

只持久化必要的证据、范围、已接受源内容及覆盖。Git 接受不升级证据；适用性由有限判定规则（SCOPE）生成。查询的冲突、存在性、分页、执行失败是投影/查询状态，不必为每条记录永久保存全部状态。历史 Git commit 和审计引用可离线保存，不要求所有历史正文在线。撤回依法优先。

## 5. 写入及验收

统一导入接收最小 typed payload、范围和来源，稳定 ID/slot，必要覆盖意图；产生可审核文件差异，不再建立 ChangeSet 操作账本。非受权草稿不得进入源。M1 验证合成正反例、不同命题的同值、同槽位不同 ID、合法多值、外部资源多范围、未知引用与精确数量；M2 同一 View 的 JSON/HTML 一致。
