"""XXTEA + Base64 codec used by the 高德 (Amap) app protocol.

The key is the one embedded in the app's ``libserverkey.so``.

Before encrypting, the app frames the text: a NUL terminator, then padding
to a multiple of four with bytes that hold the pad length (1-4), as PKCS#7
does. The gateway expects that frame. Without it the server still decrypts
the request but cuts the end off, so whichever parameters come last never
reach the API. :func:`amap_encode` adds the frame, :func:`amap_decode`
removes it.
"""

from __future__ import annotations

import base64

KEY = b"LXlvWaosMcJCJwVn1"
DELTA = 0x9E3779B9
_MASK = 0xFFFFFFFF


def _to_int_array(data: bytes) -> list[int]:
    n = (len(data) + 3) // 4
    result = [0] * n
    for i, byte in enumerate(data):
        result[i >> 2] |= byte << ((i & 3) << 3)
    return result


def _to_byte_array(data: list[int]) -> bytes:
    result = bytearray(len(data) * 4)
    for i in range(len(result)):
        result[i] = (data[i >> 2] >> ((i & 3) << 3)) & 0xFF
    return bytes(result)


def _key_ints(key: bytes) -> list[int]:
    ints = _to_int_array(key)
    if len(ints) < 4:
        ints += [0] * (4 - len(ints))
    return ints


def _mix(total: int, y: int, z: int, k: list[int], p: int, e: int) -> int:
    # (z>>>5 ^ y<<2) + (y>>>3 ^ z<<4) ^ (sum ^ y) + (key[p&3^e] ^ z)
    return (
        ((z >> 5) ^ ((y << 2) & _MASK)) + ((y >> 3) ^ ((z << 4) & _MASK))
    ) ^ ((total ^ y) + (k[(p & 3) ^ e] ^ z))


def encrypt(data: bytes, key: bytes = KEY) -> bytes:
    if not data:
        return data
    dec = _to_int_array(data)
    k = _key_ints(key)
    n = len(dec)
    rounds = 6 + 52 // n
    total = 0
    z = dec[n - 1]
    while rounds > 0:
        total = (total + DELTA) & _MASK
        e = (total >> 2) & 3
        for p in range(n - 1):
            y = dec[p + 1]
            mx = _mix(total, y, z, k, p, e)
            z = dec[p] = (dec[p] + mx) & _MASK
        y = dec[0]
        mx = _mix(total, y, z, k, n - 1, e)
        z = dec[n - 1] = (dec[n - 1] + mx) & _MASK
        rounds -= 1
    return _to_byte_array(dec)


def decrypt(data: bytes, key: bytes = KEY) -> bytes:
    if not data:
        return data
    enc = _to_int_array(data)
    k = _key_ints(key)
    n = len(enc)
    rounds = 6 + 52 // n
    total = (rounds * DELTA) & _MASK
    y = enc[0]
    z = enc[n - 1]
    while total != 0:
        e = (total >> 2) & 3
        for p in range(n - 1, 0, -1):
            z = enc[p - 1]
            mx = _mix(total, y, z, k, p, e)
            y = enc[p] = (enc[p] - mx) & _MASK
        z = enc[n - 1]
        mx = _mix(total, y, z, k, 0, e)  # p == 0 after the loop
        y = enc[0] = (enc[0] - mx) & _MASK
        total = (total - DELTA) & _MASK
    return _to_byte_array(enc)


def pack(text: str) -> bytes:
    """Frame ``text`` the way the app does before encryption."""
    data = text.encode("utf-8") + b"\x00"
    pad = 4 - len(data) % 4  # 1..4, never 0
    return data + bytes([pad]) * pad


def unpack(data: bytes) -> str:
    """Undo :func:`pack`. Plain zero padding (no frame) is accepted too."""
    pad = data[-1] if data else 0
    framed = len(data) > pad and data[-pad:] == bytes([pad]) * pad
    if 1 <= pad <= 4 and framed and data[-pad - 1] == 0:
        data = data[:-pad]
    return data.rstrip(b"\x00").decode("utf-8")


def amap_encode(text: str) -> str:
    """Return the app's Base64(XXTEA(utf-8 text)) string."""
    return base64.b64encode(encrypt(pack(text))).decode("ascii")


def amap_decode(text: str) -> str:
    """Inverse of :func:`amap_encode`."""
    return unpack(decrypt(base64.b64decode(text)))
