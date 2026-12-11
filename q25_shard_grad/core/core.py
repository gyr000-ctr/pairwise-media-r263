# -*- coding: utf-8 -*-
"""分片梯度归约实现。

契约（见 README 与 check.py）
----------------------------
``push(shard, values, weight)`` 把一次上报的整行梯度按 ``weight`` 并入；
``reduce()`` 返回长度恒为 ``width`` 的列表，第 ``j`` 项等于所有合法上报项
``weight * values[j]`` 之**精确和**再按最近舍入（偶数优先）取到双精度。
该结果只取决于上报项的多重集合，与到达顺序、分片切块方式、线程交错无关，
因此乱序重送、同分片号多次上报都得到逐位一致的答案。

实现思路
~~~~~~~~
不能边到边做浮点加法：浮点加法不满足结合律，换序后末位会变。这里为每个分量
维护一个精确的二进有理数累加器 ``(A, K)``，满足当前精确和恰为 ``A * 2**K``
（``A`` 是任意精度有符号整数，``K`` 是二进指数）。

* 每条上报的乘积 ``term = values[j] * weight`` 沿用 Python 原生运算，与只读
  参照里的 ``Fraction(values[j] * weight)`` 求值方式完全相同（int*int 仍是
  精确整数；只要有一个操作数是 float 就得到 IEEE 双精度乘积）。
* 有限 float 用 ``float.as_integer_ratio()`` 精确拆成 ``S * 2**k``；int 项
  直接记为 ``S * 2**0``。
* 并入时只做整数移位与加减完成指数对齐，全程零浮点舍入。不同到达顺序只会
  产生不同的 ``(A, K)`` 写法，有理数本身相同。
* 读取时用 ``A / 2**(-K)``（int/int 真除法，CPython 按 IEEE 就近舍入）得到
  唯一的双精度结果，等价于参照的 ``float(Fraction(总和))``。

状态规模只与列数 ``width`` 线性相关，不保存任何上报分片或历史明细，常驻内存
不随步数/上报条数增长。所有输入校验与精确分解都在触碰状态之前完成，畸形上报
（列数不符、权重非有限或类型非法、分片号越界、元素非数/非有限）一律抛
``ValueError`` 且状态保持调用前不变，之后可继续处理。一把互斥锁把整条 push
的提交与 reduce/reset 的快照串行化，保证八线程并发写入时无数据竞争。

只使用 Python 标准库。
"""

import math
import threading

__all__ = ["ShardReducer"]


def _is_real_number(x):
    """严格的有限数值判定：只接受 int/float，排除 bool 与字符串等。"""
    if isinstance(x, bool):
        return False
    if isinstance(x, (int, float)):
        return True
    return False


def _decompose(term):
    """把一个精确数值项拆成 ``(S, k)``，使 ``term == S * 2**k``。

    返回的 ``S`` 为有符号整数，``k`` 为整数指数。有限 float 的
    ``as_integer_ratio`` 分母必为 2 的幂；int 本身即 ``S * 2**0``。
    """
    if isinstance(term, int):
        return term, 0
    # term 是有限 float（调用方已保证）
    numerator, denominator = term.as_integer_ratio()
    return numerator, -(denominator.bit_length() - 1)


def _dyadic_to_float(a, k):
    """把精确二进有理数 ``a * 2**k`` 按 IEEE-754 就近舍入到 float64。

    本实现中所有项的分解指数 ``k <= 0``，对齐后累加器指数 ``K`` 也恒 <= 0，
    故这里走 ``a / 2**(-K)`` 的整数真除法——它与 ``float(Fraction(a, 2**-K))``
    是同一个正确舍入运算。溢出时返回带符号无穷，绝不向调用方抛异常。
    """
    if a is None:
        return 0.0
    try:
        if k >= 0:  # 实际数据流中 k 恒 <= 0，保留通用分支
            return float(a << k)
        return a / (1 << (-k))
    except OverflowError:
        return math.copysign(math.inf, 1.0 if a >= 0 else -1.0)


class ShardReducer:
    """多分片梯度归约器：精确、顺序无关、线程安全、有界常驻。"""

    def __init__(self, width, shards):
        if isinstance(width, bool) or not isinstance(width, int) or width < 0:
            raise ValueError("width 必须是非负整数: %r" % (width,))
        if isinstance(shards, bool) or not isinstance(shards, int) or shards <= 0:
            raise ValueError("shards 必须是正整数: %r" % (shards,))
        self._width = width
        self._shards = shards
        # 每列一个精确累加器：_acc[j] 为整数 A（None 表示该列尚无上报），
        # _exp[j] 为指数 K，精确和 = _acc[j] * 2**_exp[j]。
        self._acc = [None] * width
        self._exp = [0] * width
        # 单锁串行化所有状态变更与快照读取；校验在锁外完成以缩短临界区。
        self._lock = threading.Lock()

    # ---- 校验 ---------------------------------------------------------

    def _validate(self, shard, values, weight):
        """校验整次上报；返回可遍历的列序列。任何不合法都抛 ValueError。"""
        if isinstance(shard, bool) or not isinstance(shard, int):
            raise ValueError("分片号必须是整数: %r" % (shard,))
        if shard < 0 or shard >= self._shards:
            raise ValueError(
                "分片号越界: shard=%r，声明分片数=%d（合法范围 0..%d）"
                % (shard, self._shards, self._shards - 1)
            )

        if isinstance(weight, bool) or not isinstance(weight, (int, float)):
            raise ValueError("权重必须是 int/float 数值: %r" % (weight,))
        if isinstance(weight, float) and not math.isfinite(weight):
            raise ValueError("权重必须是有限值，收到 %r" % (weight,))

        # values 约定为等长数值序列；兼容无 len 的可迭代对象。
        try:
            count = len(values)
        except TypeError:
            try:
                values = list(values)
            except TypeError as exc:
                raise ValueError("values 必须是长度为 %d 的数值序列" % self._width) from exc
            count = len(values)

        if count != self._width:
            raise ValueError(
                "列数不符: 上报 %d 列，构造声明 %d 列" % (count, self._width)
            )

        for j, value in enumerate(values):
            if not _is_real_number(value):
                raise ValueError("第 %d 列元素不是数值（混入非数）: %r" % (j, value))
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError("第 %d 列元素不是有限数值: %r" % (j, value))
        return values

    # ---- 核心提交 -----------------------------------------------------

    def _merge_column(self, j, s, k):
        """在持有锁时把精确项 ``S*2**k`` 并入第 j 列累加器。"""
        acc = self._acc[j]
        if acc is None:
            self._acc[j] = s
            self._exp[j] = k
            return
        exp = self._exp[j]
        if k >= exp:
            # 项的尺度更粗（指数更大）：把项对齐到当前 K 的单位。
            self._acc[j] = acc + (s << (k - exp))
        else:
            # 项的尺度更细：把已有累加器放大到项的指数 K=k，再相加。
            self._acc[j] = (acc << (exp - k)) + s
            self._exp[j] = k

    def push(self, shard, values, weight=1.0):
        """并入一次分片上报。

        整批合法才生效：校验与精确分解全部成功后才在锁内提交；任一畸形输入
        抛异常且状态与调用前完全一致。
        """
        values = self._validate(shard, values, weight)

        # 锁外完成全部乘积与精确分解（纯函数式计算），既保证失败时零状态
        # 改动，又把锁内临界区压缩为纯整数对齐加法。
        contributions = []
        for value in values:
            term = value * weight
            if isinstance(term, float) and not math.isfinite(term):
                # 有限输入相乘溢出到 inf：按畸形/不可表示上报拒绝，保持原子性。
                raise ValueError("上报项乘积超出有限浮点范围: %r * %r" % (value, weight))
            contributions.append(_decompose(term))

        with self._lock:
            for j, (s, k) in enumerate(contributions):
                self._merge_column(j, s, k)

    # ---- 读取与维护 ---------------------------------------------------

    def reduce(self):
        """返回当前各列归约值（全新 list，长度等于构造时列数）。"""
        with self._lock:
            return [
                _dyadic_to_float(self._acc[j], self._exp[j])
                for j in range(self._width)
            ]

    def shards(self):
        """返回构造时声明的分片数。"""
        return self._shards

    def reset(self):
        """清空全部已并入状态，回到空批次（reduce 全 0）。"""
        with self._lock:
            self._acc = [None] * self._width
            self._exp = [0] * self._width
