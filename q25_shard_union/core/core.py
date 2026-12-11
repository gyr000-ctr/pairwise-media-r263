
"""分片并集统计入口（待实现）。

事件是 (key, shard) 二元组：key 在 [0, keys) 内，shard 在 [0, shards) 内。
push(chunk) 吃进一段事件，stats() 返回 (去重总数, 各路计数, 出现次数直方图)：
- 去重总数：至少被一路报过一次的键的个数；
- 各路计数：元组，第 s 项是经由第 s 路报过的键的个数；
- 出现次数直方图：元组，第 k 项是在恰好 k 路里出现过的键的个数（k 从 1 起）。
retire(shard) 表示某一路整体掉线，它报过的事件全部撤回，之后的统计只反映还在的分片。
reset() 清空。整批合法才生效：元素不是二元组、键或分片编号越界、类型不符都抛异常且状态不变
（非法输入必须被拒绝且不影响后续）。

性能基线：每读一次统计就把已收的全部事件重扫一遍的读法。
"""


class UnionStats:
    """多分片去重与分组统计。"""

    def __init__(self, keys, shards):
        raise NotImplementedError("UnionStats.__init__")

    def push(self, chunk):
        raise NotImplementedError("UnionStats.push")

    def stats(self):
        raise NotImplementedError("UnionStats.stats")

    def retire(self, shard):
        raise NotImplementedError("UnionStats.retire")

    def reset(self):
        raise NotImplementedError("UnionStats.reset")
