
"""分片梯度归约入口（待实现）。

push(shard, values, weight) 把某一分片上报的一段梯度按 weight 并入全局状态。
reduce() 返回当前各列的归约值（长度等于构造时的列数）：每一列都是所有上报项
（weight 乘以该列取值）的精确和再按最近舍入取到双精度，既不依赖上报的先后，也不依赖每次上报多长。
shards() 返回构造时声明的分片数，reset() 清空状态。
整批合法才生效：列数不符、元素不是有限数值、权重不是有限数值、分片编号越界都抛异常，
且状态与调用前完全一致（非法输入必须被拒绝且不影响后续）。

性能基线：每读一次归约值就把已收的全部分片重算一遍的读法。
"""


class ShardReducer:
    """多分片梯度归约。"""

    def __init__(self, width, shards):
        raise NotImplementedError("ShardReducer.__init__")

    def push(self, shard, values, weight=1.0):
        raise NotImplementedError("ShardReducer.push")

    def reduce(self):
        raise NotImplementedError("ShardReducer.reduce")

    def shards(self):
        raise NotImplementedError("ShardReducer.shards")

    def reset(self):
        raise NotImplementedError("ShardReducer.reset")
