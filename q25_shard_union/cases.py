
"""种子语料：多路重复上报、乱序到达的键事件流。"""
import random


def make_events(seed=0, count=20000, keys=4096, shards=6, hot=64):
    """少量热键被多路反复上报，长尾键只出现一两次。"""
    rnd = random.Random(seed)
    out = []
    for _ in range(count):
        if rnd.random() < 0.45:
            key = rnd.randrange(hot)
        else:
            key = rnd.randrange(keys)
        out.append((key, rnd.randrange(shards)))
        if rnd.random() < 0.08:
            out.append((key, rnd.randrange(shards)))
    out = out[:count]
    rnd.shuffle(out)
    return out


def chunked(events, size):
    return [events[i:i + size] for i in range(0, len(events), size)]
