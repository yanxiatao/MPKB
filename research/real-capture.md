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
