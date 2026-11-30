# 数据与部署

MPKB 0.5.0 目标规范采用分片式类型化对象索引、名称发现、混合邻接、共享知识摘要和磁盘辅助构建。优先压缩体积和构建耗时，兼顾有界静态请求与传输。原版、Mod 与包覆盖从固定源构建为有效知识；玩家和普通网页 LLM 共用同一固定 HTML 正文。

单人维护、独立 Fork、轻量互联，普通静态 HTTP 或多个 Web/Data/Index/Docs 节点，不需要在线数据库。当前 M1/M2 为待重构原型，新架构尚未实现。

[架构规范](https://github.com/yanxiatao/MPKB/tree/main/specs)
