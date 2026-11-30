# MPKB 0.5.0 深度审计整改

版本：0.5.0-draft。现行决定替换旧草案；历史实现见 Git。[基线](https://github.com/yanxiatao/MPKB/actions/runs/46491498345) 显示高基数、索引冗余及单包内存问题；新架构未实测。

| 缺陷 | 整改 | 规范 |
| --- | --- | --- |
| 高基数重复键 | object/name/identity 三根，名称仅发现 | STATIC-INDEX / QUERY |
| 全局编号写放大 | 稳定分桶、局部编号、完整键 | IDENTITY / STORAGE |
| CSR 静态随机读取 | 空/单/短数组、可选局部 CSR、大关系分页 | STATIC-INDEX |
| 摘要复制 | 共享优先，接受更多有界请求及传输；覆盖仅必要/实测有益 | STATIC-INDEX / QUERY |
| 物品中心/二元边 | 类型化对象及多元参与位置，角色/概率/条件 | TYPES / IDENTITY |
| 集合爆炸 | 因式分解、有限 join、分组续读/诊断 | STATIC-INDEX |
| 跨包重复 | 构建时合成、发布时共享，不运行时继承 | STORAGE |
| 内存/哈希上限 | 分批磁盘校验、外部排序、有界逻辑哈希树 | BUILD |
| JSON | 紧凑 JSON 先行，二进制按体积/构建实测 | STORAGE |
| HTML 膨胀 | 聚合对象锚点、名称发现、唯一正文，测修订写放大 | STATIC-INDEX |
| 哈希正确但错边/漏边 | 双向语义对账、格式感知闭包 | BUILD / PUBLISHING |
| 性能 | 体积和构建时间优先，内存有界，读成本次级；10k→100k | ROADMAP |
| 兼容 | 无旧 wire/SDK/迁移器；同版本固定发布仍一致 | ARCHITECTURE |

保留 Git 权威、有限覆盖、具体命题证据/范围、自动对账、外部参考、未知影响、许可/撤回、安全隔离、单人静态部署、独立实例/互联、串行发布/持久归档。Rspress 官方 Default 和唯一玩家/LLM 正文不变。仅修订规范，实施阶段清理旧原型；未部署。
