
"""种子语料：基线远高于波动、带慢漂与跳变的时序数值。"""
import math
import random

BASE = 1e6
DRIFT = 60.0


def make_values(seed=0, count=8192):
    """基线在 1e6 附近慢漂，波动一个标准差，每隔 811 个点有一次跳变。"""
    rnd = random.Random(seed)
    out = []
    for i in range(count):
        base = BASE + DRIFT * math.sin(i / 97.0) + 0.4 * DRIFT * math.sin(i / 13.0)
        if i % 811 == 0:
            out.append(base + 12.0)
        else:
            out.append(base + rnd.gauss(0.0, 1.0))
    return out


def chunked(values, size):
    return [values[i:i + size] for i in range(0, len(values), size)]
