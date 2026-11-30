# 三个公开整合包仓库规模调查

[机器可读报告](pack-surveys.json)。本轮直接读取官方 GitHub API 的完整递归树及少量清单，固定 commit；不执行上游代码、不下载完整客户端/Mod JAR，不复制任务和脚本正文。

| 样本 | 固定仓库提交 | 总 tracked blobs | 配方目录 JSON | 脚本 | 任务相关文件 | FTBQuests 章节 SNBT |
|---|---|---:|---:|---:|---:|---:|
| E6/E6E | [edf25e0](https://github.com/EnigmaticaModpacks/Enigmatica6/tree/edf25e0f50ce6b8ff052f7d10ff3c748bb90eafe) | 3150 | 18 | 852 | 93 | 38 |
| ATM9 | [255ca23](https://github.com/AllTheMods/ATM-9/tree/255ca23b91cebbb57130074e0bf7b86c266ac2a6) | 1368 | 202 | 139 | 145 | 67 |
| GTNH | [4887555](https://github.com/GTNewHorizons/GT-New-Horizons-Modpack/tree/488755505ed08eb7a48e2c6f90a4b0cb286fa867) | 9390 | 0 | 0 | 7798 | 0 |

所有树均未截断。E6/E6E 同仓库，包含普通与 Expert 模式；其 MODLIST.md 标题 1.13.0、357 个 JAR 链接。ATM9 crash_assistant/modlist.json 435 项含加载器，不能证明实际发行版或完整依赖。GTNH 主分支 README 提到 2.9.0，任务定义目录有 3809 个 JSON、任务线目录有 3983 个 JSON，后者不可作为额外任务计数。固定主分支 commit 不等于发行版 tag 或已安装实例。

## 影响

- E6E：817 个 server_scripts JS、9 个 startup_scripts JS、26 个 client_scripts JS。先处理脚本分类、模式条件和有限静态操作；循环/动态行为 unknown。
- ATM9：96 个 server_scripts JS、24 个 startup_scripts JS、19 个 client_scripts JS；配方/标签文件提取与脚本净变化结合。
- GTNH：BetterQuesting 单任务 JSON 与任务线关系需要分开统计；依赖 Mod 中的程序化配方/注册表不在此文件树内。任务文字及外链属于知识来源而不是重复镜像。
- 以上为互斥路径启发式分类，配置可能包含任务，JSON 可能是声明列表，脚本可能生成大量内容。不能把文件数、语言文件数、不同版本的文件 SHA 或 JAR 链接当有效知识数量或跨包语义去重率。需要实际安装构件和来源覆盖，暂不凭这些数字修改合成 benchmark 分布。
- 合成负载仍保持可比的 95% 配方、5% entity、90% 跨包共享正文假设（不是样本实测比例）。后续加入任务/文档、集合、配置、动态未知影响的代表负载，并按安装包调查校准。

## 复现

对本地已取得的公开仓库 Git 对象，运行：

```sh
python -m tools.repo_survey --repo /path/to/Enigmatica6 --commit edf25e0f50ce6b8ff052f7d10ff3c748bb90eafe
```

脚本仅运行 git ls-tree，统计 blob 文件数、字节、唯一 blob 数和特定路径；无需 checkout。报告中的少量清单观察另由固定 commit 文件读取取得。实际安装 JAR 统计继续使用 tools.survey（无需启动 Minecraft）。不自动获取或发布真实游戏数据。

0.5.0 新基准按 [ROADMAP](../specs/ROADMAP.md) 增加高基数对象、稀疏关系、任务/多方块、别名和完整流程；上述调查仅为历史静态观测，不推断真实知识数。
