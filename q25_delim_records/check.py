
"""验收：任意切分等价、非法输入、内存上限、吞吐倍数（只断行为，不比对错误编号）。"""
import time
import tracemalloc

import _golden
import cases
from core.core import RecordSplitter

MEM_BUDGET = 8 * 1024
MIN_SPEEDUP = 20.0

_ESCAPE = {"n": "\n", "t": "\t"}


def parse(text):
    """整份文本的直读：返回 (完整记录, 残余, 悬着转义, 引用中)。"""
    recs = []
    buf = []
    esc = False
    quote = False
    for ch in text:
        if esc:
            buf.append(_ESCAPE.get(ch, ch))
            esc = False
            continue
        if ch == "\\":
            esc = True
            continue
        if ch == '"':
            quote = not quote
            continue
        if ch == "\n" and not quote:
            recs.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    return recs, "".join(buf), esc, quote


class Whole(object):
    """性能基线：每段都把已收文本整份重切。"""

    def __init__(self):
        self.text = ""
        self.seen = 0

    def feed(self, chunk):
        self.text = self.text + chunk
        recs = parse(self.text)[0]
        out = recs[self.seen:]
        self.seen = len(recs)
        return out

    def end(self):
        recs, rest, esc, quote = parse(self.text)
        if esc or quote:
            raise ValueError("流未闭合")
        out = recs[self.seen:]
        if rest:
            out.append(rest)
        return out


def drive(text, size):
    splitter = RecordSplitter()
    out = []
    for i in range(0, len(text), size):
        out.extend(splitter.feed(text[i:i + size]))
    out.extend(splitter.end())
    return out


def drive_whole(text, size):
    whole = Whole()
    out = []
    for i in range(0, len(text), size):
        out.extend(whole.feed(text[i:i + size]))
    out.extend(whole.end())
    return out


def main():
    text = cases.make_text(seed=3, records=1300)
    assert 18000 < len(text) < 40000, len(text)
    want = drive_whole(text, 173)
    assert len(want) > 800
    for size in (1, 7, 173, 1013, len(text)):
        got = drive(text, size)
        assert got == want, size
    assert drive(text, 5) == drive(text, 5)
    assert len(set(want)) > 1

    small = cases.make_text(seed=11, records=140)
    assert drive(small, 3) == drive_whole(small, 3)
    assert drive(small, 64) == _golden.DATA["records"]

    splitter = RecordSplitter()
    head = splitter.feed(text[:2600])
    assert head == parse(text[:2600])[0]
    bad_chunks = [b"abc", None, 42, ["a"], "\x00x", "\r\n", "\x07", "ok\x1b"]
    for chunk in bad_chunks:
        try:
            splitter.feed(chunk)
        except Exception:
            pass
        else:
            raise AssertionError("非法分块未被拒绝: %r" % (chunk,))
    mid = splitter.feed(text[2600:5200])
    assert head + mid == parse(text[:5200])[0]

    more = splitter.feed(text[5200:7100])
    tail = splitter.feed(text[7100:])
    assert head + mid + more + tail + splitter.end() == want

    dangling = RecordSplitter()
    dangling.feed("alpha\\")
    try:
        dangling.end()
    except Exception:
        pass
    else:
        raise AssertionError("悬着转义未被拒绝")
    unclosed = RecordSplitter()
    unclosed.feed('a"b\nc')
    try:
        unclosed.end()
    except Exception:
        pass
    else:
        raise AssertionError("未闭合引用未被拒绝")
    empty = RecordSplitter()
    assert empty.end() == []
    assert empty.feed("x\ny") == ["x"]

    chunks = cases.chunked(text, 200)
    tracemalloc.start()
    try:
        mem = RecordSplitter()
        peak = 0
        for chunk in chunks:
            tracemalloc.reset_peak()
            mem.feed(chunk)
            peak = max(peak, tracemalloc.get_traced_memory()[1])
        mem.end()
    finally:
        tracemalloc.stop()
    assert peak <= MEM_BUDGET, "峰值额外内存 %d 字节超过上限" % peak

    drive(text, 100)
    t0 = time.perf_counter()
    drive(text, 100)
    t1 = time.perf_counter()
    drive_whole(text, 100)
    t2 = time.perf_counter()
    fast = t1 - t0
    slow = t2 - t1
    assert fast > 0.0
    assert slow >= MIN_SPEEDUP * fast, "加速比 %.1f 不足" % (slow / fast)
    print("OK delim_records chars=%d records=%d peak=%d fast=%.4fs slow=%.4fs speedup=%.1f"
          % (len(text), len(want), peak, fast, slow, slow / fast))


main()
