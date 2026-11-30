# M2 静态纵向闭环（首轮实现）

基于 0.4.1-draft 和 MPKS M1。当前实现为本地、同源静态发布及合成知识库；非生产托管发布器。以下命令在安装 README 中依赖后运行。

## 1. 固定 Git 源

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

打开 http://127.0.0.1:8000/catalog/index.html。全部知识虚构，禁止当真实游戏结论。编译器 checkout 的 core/protocol/sdk 必须干净；固定代码 commit 和知识 commit。知识源 manifest 固定 catalog、批次文件及其 SHA-256、明确 View plan。受信本地审核决定 Git 接受，不执行知识贡献中的代码。propose 接受完整候选批次，输出规范化文件及哈希，不自动提交；更新源 manifest 后提交并 validate-source。当前聚合校验仍沿用 M1 每类 10000 条及 JSON 字节预算，不声称百万真实源已可处理。

## 2. 静态格式

- current.json → 固定 Release locator/hash → 固定 View manifest。
- locator 为 node/path/hash/bytes；路径相对节点根，哈希覆盖解码字节。
- Content Block：规范化 type/type_version/payload 与 content_hash。
- Row Block：有效语义（命题、scope、cell、状态、资源解析、证据、目标等）、content_hash、row_hash、直接内容定位。row_hash = digest("effective-row", {semantic,content_hash})，不含物理 locator。
- Index v2：规范化完整键的 JCS SHA-256 有序范围路由，比较完整键；小 posting 共享页，大 posting 有界目录及叶页；页内行、摘要字段、块定位、文档路径和匹配角色字典去重，命中使用整数引用。search 摘要、角色及固定详情定位，get 校验行与内容及其属于固定 View 的身份索引命中。
- HTML：按主题聚合，预分配 doc_revision 路径，正文/导航双向普通链接；名称/别名/关系链接到同一锚点。固定页面标注修订及当前入口，不依赖 JS。过长文章显式拒绝，请拆源文档。导航按真实相对链接 HTML 字节（48 KiB 目标）、可见名称字节（24 KiB 目标）和 200 项上限分组，不按完整绝对路径虚增分页；同一固定知识正文及锚点不复制。
- Release 的资产树固定全部必要文件；verify 校验哈希和 JSON 强 locator 闭包。

当前支持精确名称/别名/ID、完整类型化资源键、slot、输入/输出、主体、资源及集合成员；名称规范化为 ASCII trim/lower，非 ASCII 原文精确匹配。集合自动 join 仅对明确无条件的 exact membership，未知/条件/超限关系不冒充完整；分组继续读，未实现通用多路全局排序游标。有效候选状态、覆盖和本次检索完整性分开；没有证明游戏不存在的自动 confirmed_absent。

```js
import { Client } from './sdk/read.mjs';
const c = new Client('http://127.0.0.1:8000/mpkb.json', {allowLocal:true});
const routes = await c.discover('EPA');
const v = await c.open({pack:'example:pack-a',version:'2.0'});
const result = await v.search('name','钢锭');
if (result.hits.length) console.log(await v.get(result.hits[0]));
```

SDK 使用 Web Crypto、严格 JSON、JCS、明确配置根、禁止重定向/凭据、请求/解码字节/时间预算及 16 MiB 校验缓存。生产浏览器环境需 HTTPS；Node 服务端不接受不可信用户指定 URL，尚未实现 DNS 固定的生产服务端传输。

## 3. 发布及独立实例

发布前 verify + 实际保留路径并集容量预检，本地 POSIX flock 统一写入，先持久归档、复制并校验不可变资产，再切换 current；旧路径默认全部保留，无自动 GC。回滚从指定归档恢复并验证。expected 用来拒绝过期发布/刷新。当前仅本地同一物理根；多 origin 配置的实际部署/CORS 验收、保留窗和受权撤回仍待补齐，不提供 Cloudflare 凭据或上传工作流。

peer 刷新仅显式 --allow-loopback 且 loopback IP，读取直接配置的 local_catalog，独立刷新目录，远程故障标不完整。浏览器 SDK 可明确配置 HTTPS 入口/允许的资产根；不自动信任聚合目录。生产 HTTPS peer 刷新要等 DNS/IP 固定与安全 transport 完成。

分批 build --view PLAN 产生 partition.json；join --part DIR … --output STAGE 检查全部计划齐备。逻辑 View ID 一致，独立分区的 Content Block 物理打包可不同，尚未满足相同物理布局字节完全一致的最终闸门。

Rspress 2 Default 仍是应用前端。此目录生成的纯 HTML 是知识文档/本地测试入口，不替换正式 Rspress 主题；M4 再完成网站的搜索交互及同站部署整合。玩家知识详情与普通网页 LLM 必须共用唯一固定 HTML 正文及 URL；Rspress 入口/搜索链接到该正文，不复制为第二套 MDX/Markdown/HTML，不生成 llms-full.txt 或独立 LLM 正文。主题适配不得依赖 JS 才能看到结论，也不得以隐藏正文或 hydration payload 重复保存全部知识；正式主题整合仍待 M4 实测。

## 4. 验收与容量

普通 CI 执行 M1、M2 Python、本地双实例 Node HTTP、1000 行物理 smoke、Rspress 构建。容量实验使用 tools/benchmark.py：先 10000 行、单包分区、真实冷 HTTP 查询；构建 <=25 秒、<=90 MiB、<=1500 路径，冷搜索 <=12 请求且 <=1 MiB，全部满足才允许后续 100000 行（10000 行/包分区）。不自动启动百万行。阈值是初始实验门槛，非实际托管承诺。它直接生成合成有效行，测实际文件、字节、posting、RSS、wall time；非全源 M1 验证、真实分析或真实包比例，不计保留的第二发布、Release 资产树/托管成本。基准结果见 Actions 日志及 artifact，不把脚本存在当实验通过。M2 尚需完成完整容量/查询基准、物理等价、实际浏览器跨 origin 验收和上述生产边界，不能提前宣称全部通过。

## 5. 真实规模样本（仅离线调查）

采用 E6E (MC 1.16.5)、ATM9 (MC 1.20.1)、GTNH (MC 1.7.10)，以实际安装的包发行版为准：

```sh
python -m tools.survey --sample e6e --root /path/to/e6e/minecraft --version INSTALLED_VERSION --output e6e-survey.json
python -m tools.survey --sample atm9 --root /path/to/atm9/minecraft --version INSTALLED_VERSION --output atm9-survey.json
python -m tools.survey --sample gtnh --root /path/to/gtnh/minecraft --version INSTALLED_VERSION --output gtnh-survey.json
```

统计本地 JAR、静态配方 JSON、标签 JSON、语言键观测、class、脚本、配置和任务文件。只读取明确目录，不执行 Mod/脚本，不读取账号、存档或日志，不下载整合包；动态注册/实际生效仍 unknown。只有拿到实际样本报告后才用它们校准合成负载；不能把这些文件计数当成游戏完整知识数。

## 6. M2.1 第二轮物理优化

- `mpkb-rows/2`：页内字段/值/Content Block 定位字典，保留完整有效语义；展开后 row_hash 使用原独立 JCS 哈希域，不改变证据、条件或有效行身份。
- `mpkb-index-leaf/3`：至多四个命中的小 posting 可引用本 View 的共享摘要块（每块至多 96 KiB），大 posting 仍内联覆盖摘要。SDK 按需读取摘要并保持原查询结果格式、角色匹配和固定 View 绑定；不读取完整 Row/Content，超预算明确失败/不完整。按实际测试校准，不保证任意多组 join 都满足软预算。
- 多包容量实验使用同一个物理 Store 和 ContentWriter，记录唯一正文数与复用行数；此前独立分区实验没有模拟真实共享 writer。独立有效行及固定文档修订仍保留；暂不引入跨包基础+差量索引或共享证据导致范围混淆。
- Actions 先跑单包 1 万行（原门槛不变），通过后才跑十包各万行，成功后再测单包十万行；不自动测试百万行。实验仍不等于完整源校验或真实包运行分析。

三份公开仓库固定提交调查结果见 [research/pack-surveys.json](../research/pack-surveys.json)；[调查说明](../research/README.md)记录边界与复现方法。
