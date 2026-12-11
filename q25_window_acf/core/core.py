"""滑窗自相关（增量、数值稳定、线程安全、仅标准库）。

契约见模块 docstring 与 check.py：

    r[k] = sum((x[i] - mean) * (x[i+k] - mean)) / sum((x[i] - mean) ** 2)

其中 x 是当前窗口（最近 min(已收个数, window) 个值），mean 是该窗口自身均值；
延迟 l 的配对只统计 i + l 仍落在窗口内的下标（共 m-l 对，m 为窗口长度）。
m < 2、l >= m（延迟不短于窗口）或窗口方差严格为零时，对应系数为 0.0。

设计要点
--------
1. 数值稳定：语料基线在 1e6 量级而波动只有 O(1..100)。若直接在线维护
   Σx、Σx²、Σx_i x_{i+l} 再做去均值，~1e15 量级的 raw 矩相减会吞掉十余位
   有效数字，基线抬高时系数甚至差几个数量级。这里以“本流第一个被接受的元素”
   为固定锚点 a，所有统计都在偏差 y = x - a 上进行（目标数据 y 与 a 同量级
   且彼此接近，x-a 的减法由 Sterbenz 性质保证精确），最后在 y 空间用恒等式
       Σ(y-μy)² = Σy² - (Σy)²/m
       C_l     = P_l - μy·(2Σy - H_l - T_l) + (m-l)·μy²
   还原居中协方差。所有中间量都与波动同量级，不发生灾难性抵消。

2. 吞吐：push 逐元素增量维护标量和与每个 lag 的配对和（滚出窗口时扣除
   对应贡献，并配 Kahan 补偿抑制长流 add/sub 漂移）；大窗口 acf() 只做
   O(max_lag) 的汇总，不重算窗口。仅当 m <= 64（窗口未满/极小窗）或大窗
   方差退化时，才从环上用 math.fsum 直接重算——此时 O(m·L) 开销可忽略，
   且能让最敏感的数点系数对齐到机器精度。

3. 任意切分逐位相同：push 先整批校验（合法才生效），随后按元素在流中的
   全局顺序执行同一条确定性折叠；调用方把同一段流切成多大的块、分多少次
   push，内部浮点运算序列完全一致，因此 acf() 返回值逐位相等。

4. 内存：窗口用 array('d') 环形缓冲（W=2048 时 16 KiB）；lag 配对和只维护
   可能出现配对的 l <= min(max_lag, W-1)，同样用 array('d')（至多再 16 KiB），
   其余只有少量标量。tracemalloc 口径下峰值远低于 96 KiB。

5. 健壮性：非有限值 / 非数值（含 bool）整批拒绝且状态不变；全同值窗口精确
   判零；单点 / 空窗返回全零；max_lag >= window 时多余 lag 恒为 0 且不越界。

6. 并发：每个公开方法都在同一把可重入锁内完成，push/acf/reset 对共享状态
   线性一致；acf 每次返回新的 tuple 快照。
"""

import math
import threading
from array import array

# 窗口长度不超过该阈值时，acf() 直接从环上用 math.fsum 稳定重算。
# 小窗下 O(m·L) 开销可忽略，且三点/数点系数对累加舍入最敏感，直接重算
# 能与高精度参照对齐到机器精度；大窗口仍走 O(L) 的增量聚合热路径。
_DIRECT_LIMIT = 64


class RollingAcf:
    """滑窗自相关。"""

    def __init__(self, window, max_lag):
        if isinstance(window, bool) or not isinstance(window, int) or window <= 0:
            raise ValueError("window 必须是正整数，收到 %r" % (window,))
        if isinstance(max_lag, bool) or not isinstance(max_lag, int) or max_lag <= 0:
            raise ValueError("max_lag 必须是正整数，收到 %r" % (max_lag,))

        self._w = window
        self._L = max_lag
        # 只有 l <= W-1 时才可能存在配对 (i, i+l)；更大的 lag 系数恒为 0，
        # 无需为其维护状态（同时避免 max_lag 巨大时的内存膨胀）。
        self._pmax = min(max_lag, window - 1)

        self._lock = threading.RLock()

        # 环形窗口，存的是相对固定锚点的偏差 y = x - anchor（C double）。
        self._ring = array('d', [0.0]) * window
        # _p[l] = 当前窗口内 Σ y_i * y_{i+l}，l = 1.._pmax。
        # _pc[l] 是该累加器的 Kahan 补偿项；滑窗的“扣除旧配对”本质上是
        # 给同一求和序列加入一个负项，Kahan 对任意符号的逐项序列都有效，
        # 可把长时间 add/sub 抖动造成的累积舍入压到 eps 量级。
        self._p = array('d', [0.0]) * (self._pmax + 1)
        self._pc = array('d', [0.0]) * (self._pmax + 1)

        self._n = 0          # 已接受元素总数（全局流位置计数）
        self._anchor = None  # 固定锚点：第一个被接受的原始值（Python float）
        self._sy = 0.0       # 当前窗口 Σ y（Kahan 主和）
        self._sy_c = 0.0     # Σ y 的 Kahan 补偿
        self._sy2 = 0.0      # 当前窗口 Σ y^2（Kahan 主和）
        self._sy2_c = 0.0    # Σ y^2 的 Kahan 补偿

    # ------------------------------------------------------------------ push

    def push(self, values):
        """把一段数值按顺序并入流。整批合法才生效；非法则抛异常且状态不变。"""
        with self._lock:
            seq = values
            # 支持任意可迭代输入，但只物化一次；list/tuple 直接两遍扫描。
            if not isinstance(seq, (list, tuple)):
                seq = list(seq)

            # 第一遍：整批校验。任何一个元素非法都在触碰状态之前抛出。
            for v in seq:
                # bool 是 int 的子类，但 True/False 不是这里认可的数值元素。
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    raise ValueError(
                        "RollingAcf: 元素必须是有限数值，收到 %r" % (v,))
                try:
                    fv = float(v)
                except (OverflowError, ValueError, TypeError):
                    raise ValueError(
                        "RollingAcf: 元素无法转为有限浮点，收到 %r" % (v,))
                if not math.isfinite(fv):
                    raise ValueError(
                        "RollingAcf: 元素必须有限（拒绝 NaN/Inf），收到 %r" % (v,))

            # 第二遍：按全局顺序逐元素确定性折叠。分块方式不影响这条序列。
            ring = self._ring
            w = self._w
            pmax = self._pmax
            p = self._p
            pc = self._pc

            for v in seq:
                xf = float(v)
                if self._anchor is None:
                    # 第一个元素同时确立锚点；其偏差严格为 0。
                    self._anchor = xf
                    y = 0.0
                else:
                    y = xf - self._anchor

                t = self._n          # 新元素的全局下标（从 0 开始）
                slot = t % w         # 该元素在环中的槽位

                if t >= w:
                    # 窗口已满：槽位 slot 中正是即将被挤出的位置 e = t - w
                    # （e mod w == t mod w）。先扣除它对各聚合量的贡献。
                    ye = ring[slot]
                    ye2 = ye * ye
                    # Kahan：Σy 加入 -ye
                    yy = -ye - self._sy_c
                    tt = self._sy + yy
                    self._sy_c = (tt - self._sy) - yy
                    self._sy = tt
                    # Kahan：Σy² 加入 -ye²
                    yy = -ye2 - self._sy2_c
                    tt = self._sy2 + yy
                    self._sy2_c = (tt - self._sy2) - yy
                    self._sy2 = tt
                    # 被挤出的左端点 e 参与的 lag-l 配对 (e, e+l) 仅在
                    # l <= w-1 且 e+l 仍属旧窗口（<= t-1）时存在。
                    for l in range(1, pmax + 1):
                        yr = ring[(slot + l) % w]
                        xterm = -(ye * yr)
                        yk = xterm - pc[l]
                        sk = p[l]
                        tk = sk + yk
                        pc[l] = (tk - sk) - yk
                        p[l] = tk

                # 加入新元素自身的标量矩（Kahan）。
                yk = y - self._sy_c
                tt = self._sy + yk
                self._sy_c = (tt - self._sy) - yk
                self._sy = tt

                y2 = y * y
                yk = y2 - self._sy2_c
                tt = self._sy2 + yk
                self._sy2_c = (tt - self._sy2) - yk
                self._sy2 = tt

                # 加入以新元素为右端点的配对 (t-l, t)。新窗口左界为
                # max(0, t+1-w)，故合法 l <= min(t, w-1)。
                add_limit = pmax if pmax < t else t  # min(pmax, t)
                for l in range(1, add_limit + 1):
                    yl = ring[(t - l) % w]
                    xterm = yl * y
                    yk = xterm - pc[l]
                    sk = p[l]
                    tk = sk + yk
                    pc[l] = (tk - sk) - yk
                    p[l] = tk

                # 最后写入环（此刻之前 slot 仍保存被挤出的旧值）。
                ring[slot] = y
                self._n = t + 1

    # ------------------------------------------------------------------- acf

    def acf(self):
        """返回最近窗口上延迟 1..max_lag 的自相关系数 tuple（每次新快照）。"""
        with self._lock:
            L = self._L
            w = self._w
            n = self._n
            m = n if n < w else w

            if m < 2:
                return (0.0,) * L

            # 小窗（含“窗口未满”的早期计数）：精确判全同后直接稳定重算。
            if m <= _DIRECT_LIMIT:
                if self._ring_all_equal(m):
                    return (0.0,) * L
                return self._acf_direct(m)

            sy = self._sy
            sy2 = self._sy2
            mu = sy / m                     # y 空间的窗口均值
            s0 = sy2 - sy * sy / m          # Σ(y-μy)^2（稳定恒等式）

            scale = max(abs(sy2), abs(sy * sy / m), 1.0)
            # 大方差退化（含浮点残差导致 s0 非正或相对极小）时，先对环做
            # 精确的全同判定；确为全同值 -> 全零；否则走直接稳定重算兜底。
            if not (s0 > 0.0) or s0 <= 1e-12 * scale:
                if self._ring_all_equal(m):
                    return (0.0,) * L
                return self._acf_direct(m)

            out = [0.0] * L
            # 当前窗口在环中的起始槽位（最旧元素）。
            start = 0 if n < w else n % w

            head_sum = 0.0   # H_l = 窗口前 l 个 y 之和
            tail_sum = 0.0   # T_l = 窗口后 l 个 y 之和
            # l == m 时没有配对（m <= l），系数保持 0；只需算 l <= m-1。
            limit = L if L < m else m - 1

            for l in range(1, limit + 1):
                head_sum += self._ring[(start + l - 1) % w]
                tail_sum += self._ring[(start + m - l) % w]

                pl = self._p[l]
                # C_l = P_l - μ·(A_l+B_l) + (m-l)·μ²，
                # A_l = sy - T_l（前 m-l 个），B_l = sy - H_l（后 m-l 个）。
                centered_cov = (
                    pl
                    - mu * (2.0 * sy - head_sum - tail_sum)
                    + (m - l) * mu * mu
                )
                out[l - 1] = centered_cov / s0

            return tuple(out)

    # ----------------------------------------------------------------- reset

    def reset(self):
        """清空全部状态，等价于重新构造一个同参数实例。"""
        with self._lock:
            self._ring = array('d', [0.0]) * self._w
            self._p = array('d', [0.0]) * (self._pmax + 1)
            self._pc = array('d', [0.0]) * (self._pmax + 1)
            self._n = 0
            self._anchor = None
            self._sy = 0.0
            self._sy_c = 0.0
            self._sy2 = 0.0
            self._sy2_c = 0.0

    # ------------------------------------------------------------- internals

    def _ring_all_equal(self, m):
        """精确判断当前 m 个窗口值（偏差 y）是否全部相同。"""
        w = self._w
        n = self._n
        start = 0 if n < w else n % w
        first = self._ring[start]
        for j in range(1, m):
            if self._ring[(start + j) % w] != first:
                return False
        return True

    def _acf_direct(self, m):
        """从环上直接、稳定地重算全部系数（O(L·m)）。

        两条调用路径：m <= _DIRECT_LIMIT 的小窗主路径，以及大窗口下聚合
        方差小到可疑且并非严格全同的数值兜底。在锚点偏差 y 空间用
        math.fsum 求和，精度高于朴素双重循环。
        """
        L = self._L
        w = self._w
        n = self._n
        start = 0 if n < w else n % w

        ys = [self._ring[(start + j) % w] for j in range(m)]
        mu = math.fsum(ys) / m
        s0 = math.fsum((y - mu) * (y - mu) for y in ys)
        if s0 == 0.0:
            return (0.0,) * L

        out = [0.0] * L
        for l in range(1, min(L, m - 1) + 1):
            cov = math.fsum(
                (ys[i] - mu) * (ys[i + l] - mu)
                for i in range(m - l)
            )
            out[l - 1] = cov / s0
        return tuple(out)
