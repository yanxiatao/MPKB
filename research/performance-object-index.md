# 0.5.0 物理索引首轮性能实测

物理实现：[`2015c96`](https://github.com/yanxiatao/MPKB/commit/2015c96ded74236f6d134330bbe284802e550f1e)；完整分级 [Actions](https://github.com/yanxiatao/MPKB/actions/runs/46497689081)，CI [通过](https://github.com/yanxiatao/MPKB/actions/runs/46497689039)。发布前语义 readback 与确定性结构化摘要修复：[`396cef2`](https://github.com/yanxiatao/MPKB/commit/396cef2c3fa085d7ce0afa0cf52236219bc2ee1c)，[独立 CI 通过](https://github.com/yanxiatao/MPKB/actions/runs/46498386309)。后者新增验证但未重复全部 100k 性能实验；旧基准 [5577b58](https://github.com/yanxiatao/MPKB/actions/runs/46491498345)。

## 同负载比较

runner 为 ubuntu-24.04、Python 3.12、Node 22；不同 job/runner，wall time 不能视为严格同机 A/B。体积为实际静态物理文件的字节数，RSS 为 Linux KiB，非完整源编译或部署。

| 规模/版本 | 全资产 bytes | index bytes | wall s | RSS KiB | paths | 冷搜索最大 GET | 冷搜索最大解码 bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10k 原基准 | 59932514 | — | 12.731 | 205320 | 1216 | 5 | 263057 |
| 10k 首轮对象索引 | 42161559 | 11435211 | 7.636 | 85324 | 2011 | 8 | 210164 |
| 10k 四叉/合并分片 | 41331423 | 10983461 | 7.009 | 85256 | 965 | 9 | 272896 |
| 十包100k 原基准 | 534379035 | 296164590 | 96.776 | 216820 | 11976 | 5 | 263057 |
| 十包100k 对象索引 | 348380435 | 109851628 | 116.028 | 102976 | 9516 | 9 | 272896 |
| 单包100k 原基准 | 669950579 | 359314665 | 125.765 | 1796700 | 11736 | 6 | 230767 |
| 单包100k 对象索引 | 420863711 | 112321793 | 84.148 | 267480 | 9491 | 9 | 417280 |

首轮 [10k gate](https://github.com/yanxiatao/MPKB/actions/runs/46497397942) 因2011 paths >1500 拦截 100k；未放宽 gate。四叉路由、16摘要桶和中等关系 HTML 合页后全部通过，随后十包、单包100k均成功。10k 的 wall time / bytes / paths gate 与安全读取/分页门槛均通过；100k 是测量而非全部目标硬 gate。单包100k 84.148s ≤90s、261.21MiB ≤512MiB；index 112.32MB 高于100MB目标。十包耗时上升约19.9%，同机 A/B 和阶段耗时剖析尚需进行。每次冷测24次，三页高度数查询各20条；十包 probe 仅首包。单包 detail 937850 bytes/9 GET。共享十包19000唯一正文，81000重复正文引用，合成假设非真实观测。

## 当前单包100k主要容量

| 组成 | bytes |
| --- | ---: |
| Content | 80803572 |
| Effective Row | 44086805 |
| Shared Summary | 40628402 |
| Object | 23603187 |
| Identity | 21946523 |
| Name | 14840245 |
| Adjacency | 11166195 |
| Object HTML | 73422899 |
| Relation HTML | 37531747 |
| Primary HTML | 57509283 |
| Name navigation HTML | 15130126 |

下一轮优先实测：局部匹配字典、类型化键/namespace/provider 压缩、HTML 可见上下文和链接开销；对 SQLite 排序、反复 JSON 解析、各构建阶段做独立计时。避免为少数 GET 复制大摘要。CSR/二进制不是首轮必选项。

## 边界

此为物理索引候选与独立语义对账，未完成完整源逐批校验及组合流式化、真实规模分布、增量写放大、实际托管/CORS 浏览器及 LLM。CI 的协议25项、M2 15项（含合法哈希下漏键拒绝）、双实例 HTTP、1000行 smoke 和 Rspress 通过。完整源与发布语义对账的额外时间/磁盘不计入上述物理基准。未默认百万行测试，未生产部署。
