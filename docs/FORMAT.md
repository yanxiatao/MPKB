# MPKB Preview 0.1 格式草案

本版本只定义可执行的预览子集，未来可能不兼容。记录数据使用虚构 fixture。

## 逻辑层

输入为 `schema=1`、`sources`、`records`、`packs`。`records` 中以输入局部名称引用完整记录；每个 pack 的版本列出实际生效的记录名。每个快照中的 `key` 唯一。缺失记录即该快照不包含它（但真实提取器需增加覆盖率信息，不能直接推定游戏中不存在）。配方用 `inputs`/`outputs` 列表、`key`、`amount`、`unit` 表示。示例：`item|demo:steel_ingot`。记录的 `data` 不包含整合包版本；版本归属与来源由快照和 Binding 定义。

## 哈希与静态路径

预览版使用 Python `json.dumps(ensure_ascii=False, sort_keys=True, separators=(',', ':'))` UTF-8 字节，禁止浮点数和超出 JS 安全整数的整数（精确小数/大数使用字符串）。不是 RFC 8785 完整实现，不能宣称跨语言 JCS 兼容。SHA-256 哈希使用 64 位小写十六进制，无前缀。客户端按 HTTP 解码后的原始响应字节核验数据块/索引/快照哈希，不重新序列化。文件路径：`{family}/{hash[0:2]}/{hash}.json`。记录哈希是单独记录的规范化字节哈希；数据块哈希是整个 block 字节哈希。

全局记录去重后按记录哈希前两位分桶，桶内按哈希排序并分块。记录块目标 512 KiB，硬上限 1 MiB；索引亦相同。块中的 `records` 保存 `{hash,record}`。Binding 含 `key, record_hash, block_hash, row, title, kind, status, source`，`row` 从零开始。单记录级去重独立于物理块文件；当前重新构建可能改变物理位置。

## 快照和索引

`catalog.json` -> `packs/{pack}/versions.json` -> `snapshots/{prefix}/{hash}.json`。每个版本条目另有 `doc_map`、`docs_path`。Snapshot 内含整合包 ID、版本、知识修订、mode、index roots、sources 与预览覆盖状态。

索引节点包含 `schema,kind,index_type`。`index_branch` 还含 `depth,width,children`，以 SHA-256(UTF-8 key) 的 `depth:depth+width` 切片定位子节点；叶为 `index_leaf`，`entries` 包含 key 到值映射。根宽度 2，叶超出目标大小时继续按一位哈希分裂。单键超大 posting 目前报错而不是截断。`aliases` 用 NFKC、小写与折叠空白归一化；`search` 采用英文词/前缀、汉字单字/双字。`recipes_by_input`、`recipes_by_output` 均存储配方逻辑 key 列表。

浏览器和 Node SDK 先加载 `storage-map.json`，其中 `bases` 映射四个静态节点。查询通过直接 GET 获取内容寻址文件，不存在动态 API。SDK 支持 `init`, `versions`, `open`, `search`, `get`, `recipes`, `docs`。

## 发布与安全

静态 HTML 文档使用 `revisions/{snapshot_hash}/...`。快照含 renderer hash、标题及说明以避免不同渲染版本误复用同一路径。`doc_map` 不纳入 snapshot 以避免循环引用，作为版本清单中的独立哈希根；它也需要在生产版纳入签名/认证信任链。内容哈希只能防止非预期内容变化，不是发布者认证。未经验证的知识及站内文本不得作为模型的高优先级指令。

真实更新必须保留所有仍被公开或缓存版本引用的不可变对象，先发布数据、索引、文档，再发布目录；当前编译器不提供跨构建归档保留，不可直接用于真实生产增量发布。正式协议需要 JSON Schema、数字/Unicode 规范化、源证据、跨版本身份、覆盖率与分页等完整定义。
