
"""分隔符记录流入口（待实现）。

输入是若干段文本，记录之间的分隔符是单个换行符。记录内部的约定：
- 反斜杠把紧随其后的一个字符转为普通字符：反斜杠加字母 n 表示记录内的换行，反斜杠加字母 t 表示制表符，
  反斜杠加反斜杠表示反斜杠本身，反斜杠加其它字符表示该字符本身；
- 双引号在记录内切换引用状态，引用状态下的换行不切分记录，引号自身不进记录内容；
- 一条记录以解析后的原样返回，连续的分隔符会产生空记录。
feed(chunk) 返回本次已经完整的记录列表，end() 返回剩余记录并结束当前流。
整块合法才生效：chunk 不是文本、或含有除换行与制表符之外的控制字符时抛异常，且状态与调用前完全一致
（非法输入必须被拒绝且不影响后续）。流在结束点上仍处于引用状态或悬着转义时，end() 同样必须抛异常。

性能基线：每收到一段就从头把已收文本整份重切一遍的读法。
"""


class RecordSplitter:
    """按分隔符切出记录。"""

    def __init__(self):
        raise NotImplementedError("RecordSplitter.__init__")

    def feed(self, chunk):
        raise NotImplementedError("RecordSplitter.feed")

    def end(self):
        raise NotImplementedError("RecordSplitter.end")
