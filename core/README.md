# 当前 M2 原型状态

本分支实现 0.5.0 的物理阶段候选：磁盘辅助有效行暂存、类型化对象/名称/身份索引、桶内摘要引用、局部分页、对象聚合 HTML、新读取端及分级性能工作流。旧倒排格式 writer/decoder 已替换，不维护兼容层。历史基线见 [5577b58](https://github.com/yanxiatao/MPKB/tree/5577b58709106aa26face3612d032c24ac0d6e09)。仍待完成完整源逐批校验、组合内存收敛、独立语义对账、增量及真实负载验收；不把物理测试视为完整 M2-R1–R6 完成。

当前原型仍可运行，用于回归与可比基线（需 Python/Node 依赖）：

```sh
python -m fixtures.synthetic ./demo-knowledge
git -C demo-knowledge init
git -C demo-knowledge add knowledge
git -C demo-knowledge commit -m "Synthetic source"
COMMIT=$(git -C demo-knowledge rev-parse HEAD)
python -m core validate-source --repo demo-knowledge --commit "$COMMIT"
python -m core build --repo demo-knowledge --commit "$COMMIT" --output stage
python -m core publish --stage stage --root public-knowledge --archive archive
python -m http.server 8000 --bind 127.0.0.1 --directory public-knowledge
```

虚构知识，勿当实际游戏结论；无生产部署。当前协议测试、M2 本地 HTTP、smoke、Rspress 构建仍由 CI 执行。历史 [10k/100k 性能结果](https://github.com/yanxiatao/MPKB/actions/runs/46491498345) 仅物理合成基准；不含完整 M1/发布保留/真实包，不能作为新架构验收。新目标优先压缩实际体积和构建耗时；共享摘要及有界额外读取、磁盘辅助工作区、语义对账见 [STATIC-INDEX](../specs/STATIC-INDEX.md)、[BUILD](../specs/BUILD.md)、[ROADMAP](../specs/ROADMAP.md)。

[Rspress 官方 Default](../README.md) 保留，唯一 HTML 正文与 URL 在 M2-R5/M4 整合。真实规模调查见 [research](../research/README.md)，仅仓库静态观测。

## 物理重构测试结果

[实测报告](../research/performance-object-index.md)：10k gate、十包及单包100k 均运行成功；单包耗时与 RSS 达标，索引体积和十包构建耗时仍需优化。独立语义对账和结构化摘要确定性修复已通过 CI；未完成全源流式化及真实规模验收。

## 紧凑索引后续优化

[第二轮实测及同机对照](../research/performance-compact-index.md)。实现局部 shape/string 字典、无损紧凑哈希/文档页号、聚合 HTML、阶段计时和有界内容哈希缓存。完整源编译与真实负载仍待验收；未合入 main。

## 文件数优先候选布局

大块机器索引（384 KiB 目标/512 KiB 硬上限）、256 KiB 摘要、768 KiB 数据块和跨对象共享 HTML 续页；当前候选 HTML 可见正文硬限制48 KiB。最终 Pages 上传目录预检：`python -m core pages-capacity --root <upload-dir>`。默认20000文件、预留4000及25 MiB单文件限制，非实际账户配额保证。历史发布保留策略不变。本轮测试结果以 Actions 为准。

## 紧凑 HTML 与在线发布保留

紧凑中文状态、同页重复证据引用和按实际字节填充 HTML，仍无 JS；现候选可见/文件硬上限为48/128 KiB；新渲染器有独立固定修订。发布后在独立 archive 记录本地激活顺序。用新本地 root 避免积累旧发布，再生成完整上传目录：

```sh
python -m core prepare-pages --root public-new --archive archive --output upload-new --online-releases 2 --frontend site-dist
````

默认2个最近本地发布（含当前），可用 `--online-releases 1` 与重复 `--protect-release sha256:...` 明确窗口；不得违反已经承诺的缓存/会话支持期。前端可选；根首页由前端覆盖，知识命名空间冲突则拒绝。输出目录须不存在、容量检查通过才生成。archive 不清理，历史日志不上传；不直接部署 Pages 或删除线上文件。

GTNH 全量后的数据压缩：Content/2、Rows/3 使用无损块内字典、完整紧凑哈希和可精确还原的规范来源 JSON 文本；机器语义不变。HTML shared-fields-html/4 使用页内重复字段/状态共享、核心摘要和更大有界页面。用同一 runner 的固定 GTNH 2.8.0 输入做旧/新10k与全量对照，记录实际上传目录、逻辑 View ID、解码、耗时、RSS、容量。不得将局部物理基准视作完整原生游戏运行时语义。

## 0.6.0 增量路线

见 [INCREMENTAL](../specs/INCREMENTAL.md)。7c3bb22 GTNH 全量26.60分钟、958.54MB、9280文件。I2 首批保留现物理格式，后续直接替换不利于增量的契约。日常仅10k，不自动双全量。

I2 第一版：`python -m core build --repo demo-knowledge --commit "$COMMIT" --output stage-new --cache .mpkb-cache`。cache 目录必须为当前用户私有，不从外部下载；可删除重建，默认上限2 GiB（记录DB/Work各半，预算用尽停止新缓存）。记录级缓存不跳过全局约束；View 合成缓存键绑定实际候选及环境/影响，重用 Work 数据库副本。全局正文计划、物理写出、完整发布验证仍执行。非槽级、非跨版本投影复用。CLI stdout 仍为 current，stderr 输出缓存统计。

`incremental.yml` 首次 push 仅1000真实配方，手动可选10000；固定 GTNH 2.8.0 导出加人工同版本1%修改，比较冷缓存、原样热构建、增量编辑、无缓存冷编辑，独立验证且 Release/资产逐项相同。统计旧新路径并集、缓存命中和阶段时间；不是两个真实整合包版本的验证，不自动运行190k。
