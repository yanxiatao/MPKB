# MPKB — Minecraft Modpack Knowledge Base

> 0.1 Preview · 静态优先的多整合包版本化知识库。当前所有数据均为虚构的测试 fixture，不能作为 E6E 或任何真实整合包的攻略使用。

## Cloudflare 一键部署（四个独立节点）

按表格顺序点击四个按钮，使用同一个 Cloudflare 账户并保留默认 Worker 名称。选择 Workers Free。四个项目均为 assets-only，无运行时 Worker 脚本。

| 节点 | Worker 名称 | 部署 |
|---|---|---|
| 1. 知识数据块 | `mpkb-data-00` | [![Deploy to Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https%3A%2F%2Fgithub.com%2Fyanxiatao%2FMPKB%2Ftree%2Fmain%2Fone-click%2Fdata) |
| 2. 快照与查询索引 | `mpkb-index-00` | [![Deploy to Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https%3A%2F%2Fgithub.com%2Fyanxiatao%2FMPKB%2Ftree%2Fmain%2Fone-click%2Findex) |
| 3. LLM 静态文档 | `mpkb-docs-00` | [![Deploy to Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https%3A%2F%2Fgithub.com%2Fyanxiatao%2FMPKB%2Ftree%2Fmain%2Fone-click%2Fdocs) |
| 4. 玩家主站 | `mpkb-web` | [![Deploy to Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https%3A%2F%2Fgithub.com%2Fyanxiatao%2FMPKB%2Ftree%2Fmain%2Fone-click%2Fweb) |

如部署界面要求填写构建设置：构建命令为 `npm run build`，部署命令为 `npx wrangler deploy`；对应根目录为 `one-click/data`、`one-click/index`、`one-click/docs`、`one-click/web`（若已选中子目录，无需重复填写）。每个模板自带完整构建源码。

四个节点部署完成后，访问 `https://mpkb-web.<account>.workers.dev/`。主站自动从生产地址推导同账户的其他节点，不需手填 API Token。LLM 可直接访问 `https://mpkb-docs-00.<account>.workers.dev/llms.txt`。如需要主站 llms.txt 包含绝对链接，或使用自定义域名，在主站构建环境设置 `CF_WORKERS_SUBDOMAIN` 为账户子域名，再重新部署。

四个入口使用同一份演示快照；跨节点更新时应先部署 data、index、docs，最后部署 web。更新主源码后运行 `python scripts/prepare_deploy_buttons.py` 同步部署模板。初版仍不支持自动保留历史资产，不要用于覆盖正式历史知识库。

## 初版功能

- Python 编译器：从完整版本快照生成内容哈希数据块、跨整合包/跨版本记录级去重、独立索引、固定版本文档。
- 浏览器查询：中英文名称、注册 ID、简单关键词匹配、配方输入输出索引、版本切换、详情页、复制 AI 上下文。
- LLM 入口：实际静态 HTML、`llms.txt`、按类型聚合的版本化文档；不依赖 JavaScript 渲染。
- 纯静态 Cloudflare Workers Static Assets：主站、数据、索引、文档四个节点，配置无 `main`，没有 Worker 执行脚本。所有业务查询均由客户端进行。
- 自动测试：Python 完整性与可重复构建检查、Node HTTP 静态查询测试。

## 本地运行

需要 Python 3.11+；测试需要 Node.js 22+ 和 Bash/curl。编译与运行本身不依赖 npm 或 pip 安装第三方包。

```bash
python src/compiler.py
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

打开 <http://127.0.0.1:8000/web/>。LLM 文档入口是 <http://127.0.0.1:8000/docs/>。

搜索 `钢锭`，在 Demo Expert 的 1.0 和 1.1 之间切换，可以看到虚构配方中碳粉用量的变化；旧版指南在 1.1 中不存在。Demo Tech 与 Demo Expert 1.0 共用相同的基础记录。21 条逻辑记录去重为 9 条唯一记录。

```bash
bash tests/run.sh
```

Windows 可以使用 Git Bash 或 WSL 执行测试；也可先执行 `python tests/test_build.py`，再启动上述本地服务，另开终端运行 `node tests/query.mjs http://127.0.0.1:8000/web/`。

## 架构

```
fixtures/demo.json
      | Python compiler
      +-- dist/web/     catalog, storage map, versions, client
      +-- dist/data/    immutable content-addressed blocks
      +-- dist/index/   snapshots, sharded indexes
      +-- dist/docs/    HTML and llms.txt
```

协议草案：见 [docs/FORMAT.md](docs/FORMAT.md)。源码与构建产物分离；`dist` 不提交入 Git。

## 免费 Cloudflare 部署（可选）

1. 在 Cloudflare 开通 Workers Free 并设置 `workers.dev` 子域名。
2. 在 GitHub 仓库创建 `production` Environment，配置 Secrets `CLOUDFLARE_ACCOUNT_ID`、`CLOUDFLARE_API_TOKEN`，Variable `CF_WORKERS_SUBDOMAIN`（仅填写账户子域名）。不要把 API Token 提交到公开仓库。
3. 在 Actions 手动运行 `Deploy MPKB preview (assets only)`。先构建及测试，再依次部署数据、索引、文档、主站。
4. 打开 `https://mpkb-web.<subdomain>.workers.dev/`。在 Cloudflare 控制台检查是否有 Worker script invocations，并验证跨域请求及各节点 404。

也可本地 `python src/compiler.py --subdomain YOUR_SUBDOMAIN`，再 `npx --yes wrangler@4 login`，依次运行 `npx --yes wrangler@4 deploy --config deploy/data.json`、`deploy/index.json`、`deploy/docs.json`、`deploy/web.json`。部署前检查名称不会覆盖既有项目。正式部署前锁定实测的 Wrangler 版本。

注意：目前未实际连接 Cloudflare 部署。静态资产的免费额度以平台现行政策为准。部署配置不包含脚本入口、动态网关、R2、D1 或 KV。每节点文件数预检为 16000，单文件不超过 25 MiB。引用完整性测试仅在本地完成；线上部署目前仅检查 health probes。

## 当前限制 / 后续路线

- 当前编译器只面向合成 demo 数据；E6E/Forge、FTB Quests、KubeJS、JEI 等真实提取器尚未实现。来源、可信度标记、配方类型均为演示子集。
- 首版从完整输入重新生成本地输出。跨快照记录级去重有效；尚未实现跨构建追加块、历史快照保留、压实和垃圾回收。静态部署会替换资产清单。**勿在生产节点上使用当前工作流覆盖已有历史快照；** 先实现保留历史资产和引用验证，再发布真实数据。
- 查询索引支持自适应哈希分片；单条超大 posting 暂时拒绝构建，分页、压缩编码、通用全文排序尚未实现。当前数据量不能证明百万级性能。LLM 文档按类型聚合，尚无完整语义导航或网页 LLM 抓取实测。
- 客户端使用内存缓存，尚无 IndexedDB 持久缓存、生产链计算或在线模型 API。AI 功能仅复制上下文，用户可以粘贴到 DeepSeek 等工具。
- 尚未进行正式许可选定或真实模组资源分发。公开仓库不等同于授予开源许可；请仓库所有者选择许可证后再对外发布。

本地 Python 和 Node HTTP 查询测试已通过；当前执行环境的 Chromium 访问策略阻止了 localhost 页面加载，因此未完成浏览器 UI 自动化测试。

下一步：真实 E6E 运行时导出器 → 通用 Schema/适配器 → 增量发布及历史保留 → 百万级性能基准 → LLM 查询能力验证。
