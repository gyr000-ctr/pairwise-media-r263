
"""种子语料：带转义、引用与空记录的分隔符文本（按种子现场生成）。"""
import random

WORDS = ("alpha", "beta", "gamma", "delta", "epsilon", "zeta", "theta", "iota")


def _field(rnd):
    r = rnd.random()
    if r < 0.30:
        return rnd.choice(WORDS)
    if r < 0.52:
        return '"' + rnd.choice(WORDS) + "\n" + rnd.choice(WORDS) + '"'
    if r < 0.70:
        return rnd.choice(WORDS) + "\\n" + rnd.choice(WORDS)
    if r < 0.82:
        return 'q\\"r'
    if r < 0.92:
        return "\\\\"
    return ""


def make_text(seed=0, records=1300):
    """生成源文本：引号、转义与空记录混排，末尾不一定带分隔符。"""
    rnd = random.Random(seed)
    lines = []
    for _ in range(records):
        n = rnd.randrange(1, 4)
        lines.append(";".join(_field(rnd) for _ in range(n)))
    text = "\n".join(lines)
    if rnd.random() < 0.5:
        text += "\n"
    return text


def chunked(text, size):
    return [text[i:i + size] for i in range(0, len(text), size)]
