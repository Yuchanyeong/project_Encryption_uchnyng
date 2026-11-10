"""ECDSA (6강 Applied Elliptic Curve p.13-22) - 강의 공식 그대로 구현.

KeyGen  d ∈ [1, n-1],  Q = d·G
Sign    k ∈ [1, n-1] (매번 새로),  (x, y) = k·G,  r = x mod n  (r = 0 이면 k 재선택)
        e = H(m),  s = k^{-1}(e + d·r) mod n  (s = 0 이면 k 재선택)  → 서명 (r, s)
Verify  r, s ∈ [1, n-1] 확인,  w = s^{-1} mod n,  u1 = e·w mod n,  u2 = r·w mod n
        X = (x1, y1) = u1·G + u2·Q  (X = O 이면 reject),  v = x1 mod n,  v == r 이면 accept

학습용 구현이다. 실제 서비스에서는 상수 시간 연산을 쓰는 검증된 라이브러리를 사용해야 한다.
"""
from __future__ import annotations

import hashlib
import secrets
from typing import Optional

from .ec import Curve, Point, add, inv_mod, is_on_curve, mul


def hash_to_int(c: Curve, message: bytes) -> int:
    """e = H(m): SHA-256 해시를 정수로 바꾼 뒤 mod n."""
    return int.from_bytes(hashlib.sha256(message).digest(), "big") % c.n


def rand_scalar(c: Curve) -> int:
    """[1, n-1] 범위의 암호학적 난수."""
    return secrets.randbelow(c.n - 1) + 1


def keygen(c: Curve, d: Optional[int] = None) -> tuple[int, Point]:
    d = rand_scalar(c) if d is None else d
    if not 1 <= d < c.n:
        raise ValueError("d must be in [1, n-1]")
    return d, mul(c, d, c.G)


def sign(c: Curve, d: int, e: int, k: Optional[int] = None) -> dict:
    """서명 생성. 화면에 보여 주기 위해 중간값(k, kG, k^-1)도 함께 반환한다."""
    while True:
        kk = rand_scalar(c) if k is None else k
        P = mul(c, kk, c.G)
        r = P[0] % c.n
        if r == 0:
            if k is not None:
                raise ValueError("r = 0, choose another k")
            continue
        k_inv = inv_mod(kk, c.n)
        s = k_inv * (e + d * r) % c.n
        if s == 0:
            if k is not None:
                raise ValueError("s = 0, choose another k")
            continue
        return {"r": r, "s": s, "k": kk, "kG": P, "k_inv": k_inv, "e": e}


def verify(c: Curve, Q: Point, e: int, r: int, s: int) -> dict:
    """서명 검증. 결과(valid)와 중간값을 함께 반환한다."""
    out = {"valid": False, "e": e, "r": r, "s": s}
    if Q is None or not is_on_curve(c, Q):
        out["reason"] = "public key is not a valid curve point"
        return out
    if not (1 <= r < c.n and 1 <= s < c.n):
        out["reason"] = "r, s must be in [1, n-1]"
        return out
    w = inv_mod(s, c.n)
    u1 = e * w % c.n
    u2 = r * w % c.n
    X = add(c, mul(c, u1, c.G), mul(c, u2, Q))
    out.update({"w": w, "u1": u1, "u2": u2, "X": X})
    if X is None:
        out["reason"] = "X = O"
        return out
    v = X[0] % c.n
    out["v"] = v
    out["valid"] = v == r
    if not out["valid"]:
        out["reason"] = "v != r"
    return out
