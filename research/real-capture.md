# 真实安装资源 / 运行时导出：第一阶段

基于 m2-real-packs 的固定 E6/E6E、ATM9、GTNH 仓库基准。此前 11785 条声明中 1180 条在完整 M1 中被过滤；现在 unresolved base 保留原符号槽、原条件及原因，独立于有效槽仲裁，诊断计数聚合。重跑相同三个仓库，要求编译行数与输入逐包一致。仅未知状态和身份保存，不自动升格为已生效配方。

## 现代包

`tools.fetch_public_mod_samples` 对 E6E 1.13.0 MODLIST、ATM9 固定 modlist.json 的列出文件名选取少量样本，通过 Modrinth 公共 API 查找 MC/Forge/文件名完全匹配的可下载文件，核对 API SHA512 和大小，不猜下载 URL、不换成新版本；缺失单列。跨平台同文件名不证明字节与 CurseForge 相同。实际下载后 `tools.installed_resources` 从 ZIP 中读取 recipes、items/blocks/fluids tags、en_us/zh_cn 语言，保留 jar SHA256 和路径，拒绝越界/过大/重复条目，不执行 Java、脚本或提取目录。未支持 serializer 保留原声明文档，投影覆盖率单列。运行时输出可通过 --dump 输入已整理为 data/<namespace>/recipes/...、data/<namespace>/tags/... 的目录，仍以声明处理。

本地可在已由合法启动器安装的完整实例执行：

    python -m tools.installed_resources --pack e6e --mods /path/to/.minecraft/mods --version 1.13.0 --output e6e-jars.json
    python -m tools.installed_resources --pack atm9 --mods /path/to/.minecraft/mods --version YOUR_PACK_VERSION --dump /path/to/normalized-dump --output atm9-runtime.json

原始 runtime dump 尚未取得，不声称完成 E6E/ATM9 游戏导出；ATM9 可在备份的实例使用 RecipeDumper 1.20.1（https://github.com/RedstoneWizard08/RecipeDumper），核对 /dump recipes、tags 命令及实际输出，再整理为上述目录。E6E 1.16.5 需要对应 Forge/KubeJS 最终 RecipeManager、注册表/标签导出；不能把 recipes 回调中的字面量当最终行为。需要额外记录实际实例版本、配置、mod hashes 和导出器版本。

## GTNH 真实运行时样本

独立版本 GTNH 2.8.0，ShadowTheAge format-v5 导出，来源 https://github.com/dacurse/gtnh-recipe-browser/tree/3dec319ba17029dfdb98a1ea03334424b79fd6d5/tests/fixtures/shadowtheage-v5-2.8.0 。固定数据 SHA256 b0ff8d63f3104e979628c64e650cab17bf0b442e01bdb00c1d8f54c458a3eccc，按上游 decoder.ts / word-reader.ts 的格式独立读取。上游测试预期 41091 搜索物品、1542 流体、625 矿辞、154 配方类型、190080 配方。先核对完整 inventory、参与位置与集合，再按固定均匀序号抽取10000个真实配方及其引用对象和集合成员。用户可 review 后用 workflow_dispatch 扩大至100000或190080个配方；支持的统计行数并不等于配方数。来源局部 ID 使用完整 SHA256 派生不碰撞的 opaque 资源，保持原有大小写、元数据、NBT 原字符串、GT电压/耗时/元数据双精度位、槽位、概率原值；并非已解析的 Minecraft 注册表/真实 provider。无法表达的配方作为声明文档，独立统计；不将导出器去重/覆盖等局限冒充整个游戏。该负载不能与之前 GTNH 开发分支的任务知识合并为同一个版本。后续原生导出参考 GTNH NEI JSONL 和 ExportRecipe。

工作流仅保留统计 JSON（包含 JAR 文件名、SHA、计数、文件体积/数量、提取及构建耗时），不上传 Mod JAR、配方原文、导出数据、知识资产，不发布 Pages。当前 benchmark 是物理投影，不包含全部安装运行时编译/发布。旧仓库单独运行完整 M1 和发布测试。

## 第二阶段：GTNH 10k 同机复测与 100k

首轮已实测 190080 导出配方、753728 参与项、41098 关联物品、1542 流体、625 集合和4628成员关系。10000 配方抽样生成25907行、157611130字节、1652文件，物理27.445秒、提取48.465秒。现代 Mod 样本 E6E 两个 JAR、ATM9 五个 JAR，仍不是完整发行版；原仓库 M1 11785/11785 行全部保留。

新候选将固定导出来源 ID 改为可逆的 UTF-8 字节编码（':' 为 '/'；原斜杠、下划线、大写和其他字节转义；独立全 SHA256 回退域），保留原始 export_id 并检查碰撞。配方来源 slots 以紧凑数组保留 kind/slot/amount/raw_probability，按原始 slots 的输入或输出方向顺序重建，身份使用对应参与项的来源坐标；未建模文档保留完整原始 goods ID。源类型/机器信息仍保留。提取写入临时 SQLite，物理阶段释放 reader/caches；独立报告 RSS、提取 spool、各层资产与 Release 闭包验证时间。全量配方模式额外纳入无配方的导出物品/流体/集合。

100k 工作流先在同 runner 上对 46e2dfe 的 10k 与候选 10k 做规模、体积、文件数与耗时对照，并要求真实配方数量/投影行类型不变、文件数与体积不回退及候选闭包验证通过。再构建真实100000配方及其关联知识，报告包括 Release 清单的 stage 容量（不等于含前端和历史的最终上传目录）。当前不自动启动全190080配方，先核对100k结果与文件额度。

## 第三阶段：GTNH 完整真实导出基准

100k 同 runner 已通过：旧/新 10k 体积157611130/139821182字节、1652/1362文件、30.428/26.963秒，均25907行；新100k 142913行、891197217字节、8635物理文件，Release stage 893043994字节/8655文件，提取358.732秒、物理162.909秒、语义与闭包验证224.378秒，峰值349044 KiB。100k 已通过，不再重复运行该基准。

m2-gtnh-full 使用相同核心存储、同一导出 SHA256，先100配方验证完整本地上传路径，再全190080配方。全量严格核对配方保留计数、42640物品/流体、625集合、4628成员关系与物理行计数。包含无关联配方的导出对象；不把未建模配方文档当成结构化覆盖。记录每阶段 checkpoint、HTML分类、峰值RSS与实际本地发布/归档/完整上传组装耗时。原 Rspress 前端的 llms 文本镜像仍由知识发布入口替代。只测当前一个在线发布，不虚构旧版本，不计算实际线上部署传播。

本地测试目录允许大于16000/20000文件以便测量超限的真实目录（不修改生产发布默认预算）；最终使用 pages_capacity 默认平台与预留预算判定。超过预算是性能观察，工作流发出警告并保留完整统计，不伪造部署成功。仅上传 JSON 指标，临时源与资产不部署。此测试完整覆盖固定导出数据中的配方和上述实体/集合数量，不证明完整游戏语义、全 GTNH 原生注册表、任务、脚本或其它未导出的系统覆盖。

## 第四阶段：真实全量后的物理压缩同机对照

全量 8a31ad5 已通过：237974 行、14838 物理文件、1544851538 物理字节；含 Rspress 的上传目录14906文件/1548726926字节，峰值518156 KiB；提取848.884秒、物理355.060秒、完整发布/归档861.470秒、上传组装234.350秒。HTML 11727文件（主7665、对象1881、关系1986、名称192、其他3），数据738320741字节。

候选 Content/2、Rows/3 无损块内字典和 shared-fields-html/4 静态共享值/紧凑摘要；逻辑 View ID、源/记录/关系计数必须相同。HTML 48/128 KiB硬上限是容量优先取舍，非旧32/96 KiB兼容。用同一个实际 runner、相同固定二进制、同一 Rspress 产物和同一测量脚本；基线 core/SDK 固定8a31ad5，只复制测量脚本及查询探针（报告脚本SHA256），不改旧核心。先旧/新10k完整本地发布，语义与闭包校验、真实SDK冷查询、数据体积和HTML文件数门槛通过后，依次旧/新全190080完整本地发布与上传快照。独立报告内容/有效行/摘要/其他索引和HTML各类资产、内存及总时间。1 GB、10000文件和15分钟只是观察目标，不为通过而删减数据或跳过校验。仅上传统计结果。没有真实 Cloudflare 部署、旧版本保留并集或完整原生 M1导出证明。

### 10k 首轮同机结果与探针修正

8284a19 的 CI 通过，旧/新10k均完整本地发布、逻辑 View ID 和各知识/关系计数一致。数据63196695→23324637字节（-63.09%）、HTML 1012→644文件、摘要16398168→9182127字节、上传140815747→93354650字节/1404→958文件、物理26.349→31.576秒、完整流程155.808→148.121秒。旧/新查询探针都因为缺少固定 profile（SDK 默认null）在 open 阶段 target unavailable，未进入内容解码；门槛阻止全量测试。修正探针显式 pack/version/profile，并加100配方双端 HTTP 预检；要求基线和候选查询均通过且返回相同完整 row_hash，不降低验收要求。
