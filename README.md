# MPKB

Minecraft Modpack Knowledge Base — 面向玩家和 LLM 的静态整合包知识库框架。

当前目标架构 **0.5.0-draft**：[规范](specs/README.md) 采用分片式类型化对象索引、名称发现、混合邻接、共享知识页和磁盘辅助构建。以体积和构建时间为主，兼顾有界读取。无旧架构兼容义务。当前 M1/M2 代码仍为待重构原型，未实现或验证 0.5.0；暂无真实整合包知识及生产部署。

保留不同 MC 版本，每包默认当前受支持发行版；基础知识与包覆盖分离，明确证据和未知影响。单人部署、独立 Fork、轻量静态实例互联。继续使用 **Rspress 2 Default 官方主题**，玩家与普通网页 LLM 共用唯一固定 HTML 正文及 URL。

## 开发与规范

要求 Python 3.12、Node.js 22。当前可运行原型：

```sh
python -m pip install -r protocol/requirements.txt
npm install
bash tests/run.sh
npm run site:build
```

- [架构规范](specs/README.md) / [构建规范](specs/BUILD.md) / [路线图](specs/ROADMAP.md)
- [当前 M1 协议实现](protocol/README.md) / [Schema](protocol/mpks.schema.json)
- [当前原型状态](core/README.md) / [历史性能基线](https://github.com/yanxiatao/MPKB/actions/runs/46491498345)
- [139 个合成验收场景](specs/examples/scenarios.json)（非已执行测试）
- [真实包仓库调查](research/README.md)

此提交仅更新目标规范、验收场景及说明，未替换运行代码；package.json 中的 0.4.1 是现有原型版本而非目标规范版本，待新实现完成再更新。新实现阶段直接清理旧格式/SDK，不做迁移；当前 CI 仍测试原型。现有线上服务不会因仓库修改自动删除。
