# MPKB

Minecraft Modpack Knowledge Base — 面向玩家和 LLM 的静态整合包知识库框架。

当前架构：**0.4.1-draft**。已实现 M1，并推进 M2 静态纵向闭环（本地合成数据），不收录真实整合包，不启动 Minecraft，不调用模型，也不部署线上服务。

- 保留不同 Minecraft 版本；整合包默认仅支持当前受支持发行版。
- 原版/Mod 通用知识与整合包覆盖分离；明确证据、命题、适用性和未知影响。
- 单人部署优先，支持独立 Fork；后续采用轻量静态实例互联。
- 继续使用原来的 **Rspress 2 Default 官方主题**，不更换主题或自定义布局。旧预览数据、编译器、SDK、查询组件及部署工作流已清理。静态查询 SDK 与有效知识文档进入 M2；Rspress 查询应用仍在 M4 重建。

## 开发

要求 Python 3.12、Node.js 22。

```sh
python -m pip install -r protocol/requirements.txt
npm install
bash tests/run.sh
npm run site:build
```

前端仅为开发状态页面，静态输出在 site-build/；无需旧数据、旧 SDK 或旧存储映射。可以使用任意普通静态服务器预览。

## 知识协议

- [M1 实现与使用](protocol/README.md)
- [JSON Schema](protocol/mpks.schema.json)
- [架构规范](specs/README.md)
- [开发路线](specs/ROADMAP.md)
- [119 个语义验收场景](specs/examples/scenarios.json)（不是已执行测试）

测试包括 Python 语义正反例与 Python/JS RFC 8785 安全整数子集交叉向量。GitHub Actions 运行协议测试和原主题的静态构建。[M2 本地闭环与运行方式](core/README.md)：固定 Git 知识源、有效视图、静态双索引、Read SDK、本地发布/回滚、直接 peer 发现。当前不提供生产部署；完整容量基准、跨 origin 浏览器验收、真实 Analyzer、LLM 检索仍待完成。

旧原型保存在 Git 历史，不要求迁移或兼容；此仓库暂不包含可用的线上部署流程。既有线上服务不会因清理仓库而自动删除。
