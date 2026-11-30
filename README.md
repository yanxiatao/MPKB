# MPKB — Minecraft Modpack Knowledge Base

> 0.1 Preview · 静态优先的多整合包版本化知识库。当前所有数据均为虚构的测试 fixture，不能作为 E6E 或任何真实整合包的攻略使用。

## 开发状态：基础架构重建

当前 0.1 是可运行的虚构数据原型。项目已进入通用知识框架重建阶段，不要求兼容原型数据格式、SDK 或编译器，不导入真实整合包。采用 0.4.1-draft 审计收敛架构：单人部署为主，每实例支持 1–100 个整合包；Git 优先治理、原版/Mod/包有限覆盖、离线分析优先；允许独立 Fork 和轻量静态实例互联，不建设重型联邦。机器索引与无 JS 语义导航/有效摘要由同一 View 生成，长正文共享；Wiki、教程、视频是独立参考资源。0.4.1 细化共享正文/有效行/索引摘要、search/get 分离、有限条件覆盖、命题级证据、自动提取对账、固定文档修订路径、互联来源许可及发布互斥；容量模型计入实际有效行，M2 提前做合成基准。旧草案及原型均无需兼容。先最小纵向闭环，Analyzer 独立并优先建设离线基础能力，LLM 生产和查询均独立可选。

- [总体架构与设计规范](specs/ARCHITECTURE.md)
- [规范索引](specs/README.md)
- [重建路线及阶段验收](specs/ROADMAP.md)
- [架构评审修订追踪](specs/REVIEW-RESOLUTION.md)
- [知识层](specs/LAYERS.md) · [离线分析](specs/OFFLINE-ANALYSIS.md) · [实例互联](specs/INTEROP.md) · [静态索引与摘要](specs/STATIC-INDEX.md) · [外部知识资源](specs/EXTERNAL-RESOURCES.md)

下文为现有 0.1 原型运行/部署说明，不代表新协议已实现。新架构通过验收后再替换原型，旧实现由 Git 历史保留。当前不需要部署。

## Cloudflare 部署（维护者：复用当前 GitHub 仓库）

**如果你已经拥有或 fork 了 MPKB，不要用下方的 Deploy to Cloudflare 模板按钮。** 官方按钮会为每个模板创建一个新的 Git 仓库，适用于首次复制项目的用户，不适用于已有仓库的维护者。

### 方案 A：从 GitHub Actions 一次部署四个节点（推荐）

复用当前仓库，无需创建新 Git 仓库。按照下文“免费 Cloudflare 部署”配置一次 GitHub Environment 的两个 Secrets 与账户子域名 Variable，然后在 [Actions → Deploy MPKB preview (assets only)](../../actions/workflows/deploy.yml) 点击 **Run workflow**。工作流按 data → index → docs → web 顺序部署。

### 方案 B：Cloudflare Dashboard 导入现有仓库（无需自行创建 API Token）

进入 [Workers & Pages](https://dash.cloudflare.com/?to=/:account/workers-and-pages)，选择 Create application → GitHub / Import a repository，连接 GitHub 后选择现有 MPKB 仓库。重复四次，每次仅创建 Worker，不创建 Git 仓库。保持同一个 Cloudflare 账户、生产分支 `main`、Workers Free 与以下名称：

| 顺序 | Worker 名称 | Root directory |
|---|---|---|
| 1 | `mpkb-data-00` | `one-click/data` |
| 2 | `mpkb-index-00` | `one-click/index` |
| 3 | `mpkb-docs-00` | `one-click/docs` |
| 4 | `mpkb-web` | `one-click/web` |

四个项目的 Build command 均为 `npm run build`，Deploy command 均为 `npx wrangler deploy`。可选 Build watch paths 设为各自子目录（例如 `one-click/data/**`）。构建包更新前执行 `python scripts/prepare_deploy_buttons.py`，将更新后的模板提交到仓库。

注意：各 Worker 的 Git 自动部署独立运行，无法保证跨节点发布顺序；真实数据版本应采用方案 A 的顺序部署，并先实现历史资产保留。不要同时开启两套自动部署机制。

官方说明：[导入 Git 仓库](https://developers.cloudflare.com/workers/ci-cd/builds/)、[Monorepo 部署](https://developers.cloudflare.com/workers/ci-cd/builds/advanced-setups/)、[构建设置](https://developers.cloudflare.com/workers/ci-cd/builds/configuration/)。

## Cloudflare 模板按钮（新用户复制项目，创建新仓库）

**注意：每个按钮都会创建新的 Git 仓库；已有 MPKB 仓库的用户请使用上面的方案。**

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

## Rspress 2 Default 主题

主站采用 Rspress 2 官方默认主题（首页、导航栏、文档侧栏、深浅色及文档搜索）。物品/配方专用查询继续使用原有 MPKB 分片 SDK；其余三个静态节点保持原有数据格式和构建方式。主站提供独立的知识查询页面和 AI 阅读指南。

完整主题构建需要 Node.js 22+。在仓库根目录执行 `npm install` 后运行 `npm run build`，再启动 `python -m http.server 8000 --directory dist`，访问 `/web/`。仅运行 Python 编译器会生成旧版最小测试界面，不是 Rspress 发布版本。GitHub Actions 自动构建主题；四节点部署仍使用现有 Secrets 和 Variable。

## 初版功能

- Python 编译器：从完整版本快照生成内容哈希数据块、跨整合包/跨版本记录级去重、独立索引、固定版本文档。
- 浏览器查询：中英文名称、注册 ID、简单关键词匹配、配方输入输出索引、版本切换、详情页、复制 AI 上下文。
- LLM 入口：实际静态 HTML、`llms.txt`、按类型聚合的版本化文档；不依赖 JavaScript 渲染。
- 纯静态 Cloudflare Workers Static Assets：主站、数据、索引、文档四个节点，配置无 `main`，没有 Worker 执行脚本。所有业务查询均由客户端进行。
- 自动测试：Python 完整性与可重复构建检查、Node HTTP 静态查询测试。

## 本地运行

需要 Python 3.11+；测试需要 Node.js 22+ 和 Bash/curl。数据编译器不依赖第三方 Python 包；Rspress 主题需要安装 npm 依赖。

```bash
npm install
npm run build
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

注意：0.1 原型的四节点静态部署已通过线上健康检查；Rspress 迁移版本已通过 CI，但尚未要求线上部署。静态资产的免费额度以平台现行政策为准。部署配置不包含脚本入口、动态网关、R2、D1 或 KV。每节点文件数预检为 16000，单文件不超过 25 MiB。引用完整性测试仅在本地完成；线上部署目前仅检查 health probes。

## 当前限制 / 后续路线

- 当前编译器只面向合成 demo 数据；E6E/Forge、FTB Quests、KubeJS、JEI 等真实提取器尚未实现。来源、可信度标记、配方类型均为演示子集。
- 首版从完整输入重新生成本地输出。跨快照记录级去重有效；尚未实现跨构建追加块、历史快照保留、压实和垃圾回收。静态部署会替换资产清单。**勿在生产节点上使用当前工作流覆盖已有历史快照；** 先实现保留历史资产和引用验证，再发布真实数据。
- 查询索引支持自适应哈希分片；单条超大 posting 暂时拒绝构建，分页、压缩编码、通用全文排序尚未实现。当前数据量不能证明百万级性能。LLM 文档按类型聚合，尚无完整语义导航或网页 LLM 抓取实测。
- 客户端使用内存缓存，尚无 IndexedDB 持久缓存、生产链计算或在线模型 API。AI 功能仅复制上下文，用户可以粘贴到 DeepSeek 等工具。
- 尚未进行正式许可选定或真实模组资源分发。公开仓库不等同于授予开源许可；请仓库所有者选择许可证后再对外发布。

现有原型 Python、Node HTTP 查询、Rspress 构建及 CI Playwright 浏览器测试已通过；新协议尚未实现。

下一步：最小 MPKS/slot/条件单元/命题证据 → 有限组合、静态 search/get 双索引闭环（两独立实例）、分批构建及 10万–100万有效行早期基准 → 离线分析与对账 → 查询与文档 → 1/10/100 包容量及增量发布 → 可选深入分析/LLM → 综合验收 → 真实数据。详见 [重建路线](specs/ROADMAP.md)。
