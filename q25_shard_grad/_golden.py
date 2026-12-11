"""只读数据金标：由参照实现在出题时生成，只含数据，不含源码。请勿修改。"""
import base64 as _b64
import marshal as _m
import zlib as _z

_PAYLOAD = (
    b"eNoBRQC6//vaBnZhbHVlc1sGAAAAZ4OQkmObSoS/Z0xZpMdMPVY/ZzNui8PeS2m/Z3jelpYWwwg/Z08c9nZ2X4E/Z3XjqH9QIIe/"
    b"MAo9Hkg="
)

DATA = _m.loads(_z.decompress(_b64.b64decode(_PAYLOAD)))
