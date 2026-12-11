
"""分隔符记录流入口：任意切分下与整份直读等价的流式状态机。

输入是若干段文本，记录之间的分隔符是单个换行符。记录内部的约定：
- 反斜杠把紧随其后的一个字符转为普通字符：反斜杠加字母 n 表示记录内的换行，反斜杠加字母 t 表示制表符，
  反斜杠加反斜杠表示反斜杠本身，反斜杠加其它字符表示该字符本身；
- 双引号在记录内切换引用状态，引用状态下的换行不切分记录，引号自身不进记录内容；
- 一条记录以解析后的原样返回，连续的分隔符会产生空记录。
feed(chunk) 返回本次已经完整的记录列表，end() 返回剩余记录并结束当前流。
整块合法才生效：chunk 不是文本、或含有除换行与制表符之外的控制字符时抛异常，且状态与调用前完全一致
（非法输入必须被拒绝且不影响后续）。流在结束点上仍处于引用状态或悬着转义时，end() 同样必须抛异常。

切分等价性靠三个跨 chunk 保持的状态量保证：当前记录的片段缓冲、悬着转义标志、引用状态标志；
切点落在转义对中间、引号中间时，下一段 feed 会原样接续，不需要回退或重扫。
每个实例自带一把锁，多线程共用同一实例时单次 feed/end 原子生效，各持实例则互不共享可变状态。

性能基线：每收到一段就从头把已收文本整份重切一遍的读法。
"""

import re
import threading

# 除换行(\\x0a)与制表符(\\x09)之外的 C0 控制字符：0x00-0x08 与 0x0b-0x1f
_BAD_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f]")
_ESCAPE = {"n": "\n", "t": "\t"}


class RecordSplitter:
    """按分隔符切出记录，转义/引用状态跨 chunk 保持。"""

    __slots__ = ("_buf", "_esc", "_quote", "_lock")

    def __init__(self):
        # 当前尚未结束的记录，已解析内容的片段列表（join 即记录正文）
        self._buf = []
        # 上一个有效字符是反斜杠：悬着的转义，等下一段的首字符来配对
        self._esc = False
        # 当前处于引用中：引用内的换行只作正文
        self._quote = False
        # 保证同一实例被多线程并发调用时单次 feed/end 的原子性
        self._lock = threading.Lock()

    def feed(self, chunk):
        if not isinstance(chunk, str):
            raise TypeError("chunk 必须是文本 str，实际类型 %s" % type(chunk).__name__)
        # 先整段校验、再动状态：非法分块在这一行抛出，实例状态与调用前完全一致
        if _BAD_CTRL.search(chunk):
            raise ValueError("分块含有除换行与制表符之外的控制字符")

        out = []
        with self._lock:
            buf = self._buf
            esc = self._esc
            quote = self._quote
            start = 0
            i = 0
            n = len(chunk)
            while i < n:
                ch = chunk[i]
                if esc:
                    # 切点落在转义对中间：本字符与上一段末尾的反斜杠配对，
                    # 转义优先级高于引号切换，\" 只产出引号不翻转引用状态
                    if i > start:
                        buf.append(chunk[start:i])
                    buf.append(_ESCAPE.get(ch, ch))
                    esc = False
                    i += 1
                    start = i
                    continue
                if ch == "\\":
                    if i > start:
                        buf.append(chunk[start:i])
                    esc = True
                    i += 1
                    start = i
                    continue
                if ch == '"':
                    if i > start:
                        buf.append(chunk[start:i])
                    quote = not quote
                    i += 1
                    start = i
                    continue
                if ch == "\n" and not quote:
                    if i > start:
                        buf.append(chunk[start:i])
                    # 连续分隔符时 buf 为空，join 得到空串，即空记录
                    out.append("".join(buf))
                    buf = []
                    i += 1
                    start = i
                    continue
                i += 1
            # 段尾的普通正文（含引用内换行）整段切片入缓冲，避免逐字符 append
            if start < n:
                buf.append(chunk[start:n])
            self._buf = buf
            self._esc = esc
            self._quote = quote
        return out

    def end(self):
        with self._lock:
            if self._esc or self._quote:
                raise ValueError("流在结束点仍有悬着转义或未闭合引用")
            # 残余为空（流尾正好是分隔符或根本没有数据）时不追加记录
            out = ["".join(self._buf)] if self._buf else []
            self._buf = []
            return out
