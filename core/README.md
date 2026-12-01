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

大块机器索引（384 KiB 目标/512 KiB 硬上限）、256 KiB 摘要、768 KiB 数据块和跨对象共享 HTML 续页；可见正文仍限制32 KiB。最终 Pages 上传目录预检：`python -m core pages-capacity --root <upload-dir>`。默认20000文件、预留4000及25 MiB单文件限制，非实际账户配额保证。历史发布保留策略不变。本轮测试结果以 Actions 为准。
