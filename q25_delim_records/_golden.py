"""只读数据金标：由参照实现在出题时生成，只含数据，不含源码。请勿修改。"""
import base64 as _b64
import marshal as _m
import zlib as _z

_PAYLOAD = (
    b"eNptVcty4jAQJOEVTMDBQHhstrbCF+SuX9HFbKhNqkjIOpzmG/YL2U/Zy0rdkjV25QK2rBl19/SM/l2G1eHnqXr+/Pun0+lI1xor"
    b"+fPheC6zX+XbW2l+7ypZ4jHbH86lSY9y576Z8vjxUmbnF/9NFmkFm5FIRq8nl058yD1T49dgGbtld/j4fD2e3o0Py+ILN4c36eHQ"
    b"efzIYxje598MMAIYnr0ADg3SE2KqngcgBJPh+YGcmSYxCKdcWyP3TEUCSRDhFpLM981wGfllnHDpyNAyv0wCEyYL0jAiIACmDTKT"
    b"gmmGTL3cflMAUfBFa3i5stIFZSTrc+NCFTQVB/XkF54mfavkmjVqhKWcrJNTxsiGvFb6yC1L6q5sgdiQOyMA7HTSUOk8WcMkq2Ex"
    b"umFMoBTiTmomUMDKpqGUUbYTkA2KjRUqGVgCvnbxk1oWoPwOzl9VAsqttA7aMqMkzYaHtJyFA0dM6XflnmgU2i+syZMa2hBF+1Jx"
    b"fdyiNpreOIDSrppIUnV9ow9NkHpN6Iih66LCLgzhNwj2T1ltECO7pDa0oc5RFar7I75+2dBO5UckSc2kFQ6UZkSRJZuTQNEAy8Kp"
    b"QRMmAusbij2MzG6im+RW94pMqHLQWuYEZhvuWSvfuU8QnOlzPdvcCVXP4cQPO3Clp5N2b65NiLaSQ7OCyiBLcGQR1PwZUDRqk6fG"
    b"5qgpmEvqPnTsOJRw3liJX/e89eyWokXex3YAn4FQpi15EZIaLHBnGosmjW6qRvKb9iiq9XPzA+S/ofR67ia9glRpYMuj8pFuHT6j"
    b"6Ft9HbRM/6CHjGn5V/rEPNfXRNSzSK1d2yswKIKFtMwr1TVW36rLNPvDCbw5uUWNhjp37M8a5qzZZ96L8EXP+Ot9Qvpxc6HcF9dQ"
    b"3y3BtUcK0ExbdcZNpCbaNF0l2H/bwIc5wt6RucQbIc3vp/9qvgo0"
)

DATA = _m.loads(_z.decompress(_b64.b64decode(_PAYLOAD)))
