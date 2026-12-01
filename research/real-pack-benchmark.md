# 固定真实仓库性能测试

与此前合成有效行基准分开。本次使用 research/README.md 的三个固定公开仓库 commit。E6/E6E 共享仓库不能证明实际 Expert 模式组合，ATM9 与 GTNH 同样不是已安装发行版。不会执行上游 JS、Mod 代码或启动 Minecraft；不下载未确认可授权再分发的游戏构件。

提取实际 FTBQuests 任务定义（逐任务解析可选逗号 SNBT）、BetterQuesting 任务定义（不重复计 QuestLines）、物品/方块名称和别名、配方及标签 JSON、KubeJS recipes 回调内可静态读出的字面量调用。未知/动态表达式单列，不将源声明认定为已生效配方。M1 当前不能表达完整 shaped 布局和所有序列化器，保留原声明文档并单列可表达的参与项投影；未解析 provider 不伪造，名称声明不是注册表证明。大型原文按有界段拆分，统计额外段数。

先构建保留未解析声明的物理投影（与此前有效行物理基准同 build_view），记录每包实际新增字节/文件、各层大小、构建阶段时间/RSS。再发布/语义回读，合并原 Rspress 构建产物并按免费 Pages 预算统计实际上传目录；Rspress 自带 llms.txt/llms-full.txt 由知识入口替代。最后另行从临时固定 Git 源进行完整 M1 编译，记录其行数、耗时、文件及失败原因（若有）。完整源编译丢失未解析槽位并不代表所有知识已覆盖。

只上传统计 JSON，不提交、部署或上传上游任务、脚本、资源正文或构建资产。完整游戏数据仍需要固定版本的实际 Mod JAR、注册表/配方/标签导出和脚本最终行为。当前结果不得据此估算所有模组配方的上限。

复现：运行 GitHub Actions real-pack-benchmark.yml 或固定 checkout 三仓库、安装项目依赖及 acorn@8.15.0、生成 site-build 后运行 `python -m tools.benchmark_real_packs --e6e PATH --atm9 PATH --gtnh PATH --frontend site-build --full-source --output real-packs.json`。
