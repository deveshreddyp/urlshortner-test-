
from datetime import datetime, timezone


ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BASE = len(ALPHABET)


def encode_base62(num: int) -> str:
    if num == 0:
        return ALPHABET[0]
    result = ""
    while num > 0:
        remainder = num % BASE
        result = ALPHABET[remainder] + result
        num = num // BASE
    return result


def utc_naive(value: datetime) -> datetime:
    if value.tzinfo is not None and value.utcoffset() is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    local_tz = datetime.now().astimezone().tzinfo
    return value.replace(tzinfo=local_tz).astimezone(timezone.utc).replace(tzinfo=None)