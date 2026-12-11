
"""验收：与重扫参照一致、顺序无关、退役一致性、非法输入、内存上限、吞吐倍数。"""
import random
import time
import tracemalloc

import _golden
import cases
from core.core import UnionStats

MEM_BUDGET = 16 * 1024
MIN_SPEEDUP = 20.0
KEYS = 4096
SHARDS = 6


def recompute(events, keys, shards):
    """性能基线：每读一次就把全部事件重扫一遍。"""
    masks = {}
    for key, shard in events:
        m = masks.get(key, 0)
        b = 1 << shard
        if not m & b:
            masks[key] = m | b
    hist = [0] * (shards + 1)
    per = [0] * shards
    for m in masks.values():
        c = m.bit_count()
        hist[c] += 1
        for s in range(shards):
            if m >> s & 1:
                per[s] += 1
    return (len(masks), tuple(per), tuple(hist[1:]))


def main():
    events = cases.make_events(seed=5)
    assert len(events) == 20000
    want = recompute(events, KEYS, SHARDS)
    assert want[0] > 2000

    stats = UnionStats(KEYS, SHARDS)
    chunks = cases.chunked(events, 50)
    for i, chunk in enumerate(chunks):
        stats.push(chunk)
        if i % 8 == 0:
            assert stats.stats() == recompute(events[:(i + 1) * 50], KEYS, SHARDS), i
    assert stats.stats() == want

    shuffled = list(events)
    random.Random(7).shuffle(shuffled)
    other = UnionStats(KEYS, SHARDS)
    for chunk in cases.chunked(shuffled, 137):
        other.push(chunk)
    assert other.stats() == want
    for size in (1, 64, len(events)):
        again = UnionStats(KEYS, SHARDS)
        for chunk in cases.chunked(events, size):
            again.push(chunk)
        assert again.stats() == want, size

    small = cases.make_events(seed=19, count=900, keys=256, shards=4)
    small_stats = UnionStats(256, 4)
    for chunk in cases.chunked(small, 33):
        small_stats.push(chunk)
    assert small_stats.stats() == _golden.DATA["stats"]

    after_two = UnionStats(KEYS, SHARDS)
    for chunk in chunks:
        after_two.push(chunk)
    after_two.retire(2)
    keep = [ev for ev in events if ev[1] != 2]
    assert after_two.stats() == recompute(keep, KEYS, SHARDS)
    assert after_two.stats()[1][2] == 0
    after_two.retire(0)
    after_two.retire(1)
    after_two.retire(3)
    after_two.retire(4)
    after_two.retire(5)
    gone = after_two.stats()
    assert gone[0] == 0 and sum(gone[2]) == 0 and gone[1] == (0,) * SHARDS
    after_two.push([(7, 4)])
    assert after_two.stats() == (1, (0, 0, 0, 0, 1, 0), (1, 0, 0, 0, 0, 0))

    guard = UnionStats(64, 4)
    guard.push([(1, 0), (2, 1)])
    before = guard.stats()
    bad = [
        [(64, 0)],
        [(-1, 0)],
        [(1, 4)],
        [(1, -1)],
        [(1,)],
        [None],
        [("a", 0)],
        [(1.5, 0)],
        [[1, 0]],
        [(1, 2, 3)],
    ]
    for chunk in bad:
        try:
            guard.push(chunk)
        except Exception:
            pass
        else:
            raise AssertionError("非法事件未被拒绝: %r" % (chunk,))
        assert guard.stats() == before
    for bad_shard in (-1, 4, "0", None):
        try:
            guard.retire(bad_shard)
        except Exception:
            pass
        else:
            raise AssertionError("非法退役未被拒绝: %r" % (bad_shard,))
        assert guard.stats() == before
    guard.push([(3, 3)])
    assert guard.stats()[0] == 3
    guard.reset()
    assert guard.stats() == (0, (0, 0, 0, 0), (0, 0, 0, 0))

    tracemalloc.start()
    try:
        mem = UnionStats(KEYS, SHARDS)
        peak = 0
        for chunk in chunks:
            tracemalloc.reset_peak()
            mem.push(chunk)
            mem.stats()
            peak = max(peak, tracemalloc.get_traced_memory()[1])
        mem.retire(1)
    finally:
        tracemalloc.stop()
    assert peak <= MEM_BUDGET, "峰值额外内存 %d 字节超过上限" % peak

    fast = UnionStats(KEYS, SHARDS)
    t0 = time.perf_counter()
    for chunk in chunks:
        fast.push(chunk)
        fast.stats()
    t1 = time.perf_counter()
    store = []
    for chunk in chunks:
        store.extend(chunk)
        recompute(store, KEYS, SHARDS)
    t2 = time.perf_counter()
    got = fast.stats()
    slow = t2 - t1
    quick = t1 - t0
    assert got == want
    assert quick > 0.0
    assert slow >= MIN_SPEEDUP * quick, "加速比 %.1f 不足" % (slow / quick)
    print("OK shard_union events=%d distinct=%d peak=%d fast=%.4fs slow=%.4fs speedup=%.1f"
          % (len(events), got[0], peak, quick, slow, slow / quick))


main()
