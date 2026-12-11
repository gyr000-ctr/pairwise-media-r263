
"""滑窗自相关入口（待实现）。

push(values) 把一段数值顺序并入流。acf() 返回最近 min(已收个数, window) 个值上、
延迟 1 到 max_lag 的自相关系数元组：
    r[k] = sum((x[i] - mean) * (x[i+k] - mean)) / sum((x[i] - mean) ** 2)
其中 x 就是这段窗口内的值、mean 是同一段窗口的均值、内层求和对所有 i + k 落在窗口内的下标进行。
窗口内值不足两个或窗口方差为零时返回全零元组。reset() 清空。
整批合法才生效：元素不是有限数值时抛异常且状态不变（非法输入必须被拒绝且不影响后续）。

性能基线：每读一次就按窗口内的值把系数重算一遍的读法。
"""


class RollingAcf:
    """滑窗自相关。"""

    def __init__(self, window, max_lag):
        raise NotImplementedError("RollingAcf.__init__")

    def push(self, values):
        raise NotImplementedError("RollingAcf.push")

    def acf(self):
        raise NotImplementedError("RollingAcf.acf")

    def reset(self):
        raise NotImplementedError("RollingAcf.reset")
