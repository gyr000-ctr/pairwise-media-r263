"""分片并集统计。

事件是 (key, shard) 二元组：key 在 [0, keys) 内，shard 在 [0, shards) 内。
push(chunk) 吃进一段事件，stats() 返回 (去重总数, 各路计数, 出现次数直方图)：
- 去重总数：至少被一路报过一次的键的个数；
- 各路计数：元组，第 s 项是经由第 s 路报过的键的个数；
- 出现次数直方图：元组，第 k 项是在恰好 k 路里出现过的键的个数（k 从 1 起）。

实现要点：
- 每个键只存一个分片位图（默认每键 1 字节，分片多时自动加宽），
  直方图和各路计数在 push/retire 时增量维护，stats() 为 O(1)。
- push 先整批校验再落状态，非法批次抛异常且状态不变。
- retire 只撤回该路已上报的位并清零该路计数；该路之后再次上报的事件照常计入，
  重复退役是幂等的空操作。
- 所有公开方法由一把锁保护，多线程下与单线程逐条处理结果一致。
"""

import threading
from array import array as _array


class UnionStats:
    """多分片去重与分组统计。"""

    def __init__(self, keys, shards):
        if type(keys) is not int or type(shards) is not int:
            raise TypeError("keys/shards 必须是整数")
        if keys < 0 or shards < 0:
            raise ValueError("keys/shards 不能为负")
        self._keys = keys
        self._shards = shards
        self._lock = threading.Lock()
        self._alloc()

    def _alloc(self):
        keys = self._keys
        shards = self._shards
        if shards <= 8:
            self._masks = bytearray(keys)
            self._is_bytearray = True
        elif shards <= 32:
            self._masks = _array("I", bytes(4 * keys))
            self._is_bytearray = False
        elif shards <= 64:
            self._masks = _array("Q", bytes(8 * keys))
            self._is_bytearray = False
        else:
            # 超过 64 路时分片位图没有定宽整数可用，退回任意精度整数列表。
            self._masks = [0] * keys
            self._is_bytearray = False
        self._per = [0] * shards
        # 下标 k 表示恰好出现在 k 路里；下标 0 不用，保留便于增减。
        self._hist = [0] * (shards + 1)
        self._distinct = 0

    def push(self, chunk):
        with self._lock:
            keys = self._keys
            shards = self._shards
            # 先物化成列表：既保证整批合法才生效，也支持一次性迭代器。
            if not hasattr(chunk, "__len__") or not hasattr(chunk, "__getitem__"):
                chunk = list(chunk)
            # 第一遍只校验，不落状态。
            for ev in chunk:
                if type(ev) is not tuple or len(ev) != 2:
                    raise TypeError("事件必须是 (key, shard) 二元组: %r" % (ev,))
                key, shard = ev
                if type(key) is not int:
                    raise TypeError("键类型不符: %r" % (key,))
                if type(shard) is not int:
                    raise TypeError("分片类型不符: %r" % (shard,))
                if key < 0 or key >= keys:
                    raise ValueError("键越界: %r" % (key,))
                if shard < 0 or shard >= shards:
                    raise ValueError("分片号越界: %r" % (shard,))
            # 第二遍落状态。
            masks = self._masks
            per = self._per
            hist = self._hist
            distinct = self._distinct
            for ev in chunk:
                key = ev[0]
                shard = ev[1]
                m = masks[key]
                bit = 1 << shard
                if not m & bit:
                    if m:
                        c = m.bit_count()
                        hist[c] -= 1
                        hist[c + 1] += 1
                    else:
                        distinct += 1
                        hist[1] += 1
                    masks[key] = m | bit
                    per[shard] += 1
            self._distinct = distinct

    def stats(self):
        with self._lock:
            return (self._distinct, tuple(self._per), tuple(self._hist[1:]))

    def retire(self, shard):
        if type(shard) is not int:
            raise TypeError("分片类型不符: %r" % (shard,))
        if shard < 0 or shard >= self._shards:
            raise ValueError("分片号越界: %r" % (shard,))
        with self._lock:
            bit = 1 << shard
            masks = self._masks
            per = self._per
            hist = self._hist
            distinct = self._distinct
            if self._keys > 0 and self._is_bytearray:
                items = enumerate(masks)
            else:
                items = ((key, masks[key]) for key in range(self._keys))
            for key, m in items:
                if m & bit:
                    if m == bit:
                        distinct -= 1
                        hist[1] -= 1
                    else:
                        c = m.bit_count()
                        hist[c] -= 1
                        hist[c - 1] += 1
                    masks[key] = m & ~bit
                    per[shard] -= 1
            self._distinct = distinct

    def reset(self):
        with self._lock:
            keys = self._keys
            shards = self._shards
            if self._is_bytearray:
                self._masks[:] = b"\x00" * keys
            else:
                for i in range(keys):
                    self._masks[i] = 0
            self._per[:] = [0] * shards
            self._hist[:] = [0] * (shards + 1)
            self._distinct = 0
