
"""种子语料：量级悬殊、成对抵消的加权梯度分片。"""
import random

BIG = 1e12


def make_batches(seed=0, count=1248, width=8, shards=4):
    """每四步里有一次 ±BIG 量级的大分量，成对抵消，其余是 1e-3 量级的小分量。"""
    assert count % 4 == 0
    rnd = random.Random(seed)
    big_steps = count // 4
    plus = big_steps // 2
    out = []
    seen = 0
    for step in range(count):
        shard = step % shards
        if step % 4 == 0:
            sign = 1.0 if seen < plus else -1.0
            seen += 1
            out.append((shard, [sign * BIG] * width, 1.0))
        else:
            out.append((shard,
                        [rnd.uniform(-1e-3, 1e-3) for _ in range(width)],
                        rnd.uniform(0.5, 1.5)))
    return out
