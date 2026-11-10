"""ECDSA Adaptor Signature (7강 p.16-20) - 강의 공식 그대로 구현.

역할   Buyer : 서명 키 d (Q = dG), nonce k 보유 → PreSign, Extract 수행
       Seller: witness t, statement T = tG 보유 → PreVerify, Adapt 수행
Setup      Seller → Buyer : T          Buyer → Seller : Q, m
❶ PreSign  k ∈ [1, n-1],  R = kT = (kt)G,  r = x_R mod n,  ŝ = k^{-1}(e + r·d) mod n
           Buyer → Seller : ŝ, R, K (= kG), π_DLEQ
❷ PreVerify ŝ·K == e·G + r·Q  (+ π_DLEQ 검증, r == x_R mod n 확인)
❸ Adapt    s = ŝ·t^{-1} mod n   → (r, s) 는 일반 ECDSA 서명 (escrow/blockchain 이 검증)
❹ Extract  t = ŝ·s^{-1} mod n

π_DLEQ: 슬라이드에는 기호만 있다. 여기서는 Chaum-Pedersen 증명(Fiat-Shamir)으로
        log_G(K) == log_T(R), 즉 K = kG 와 R = kT 가 같은 k 로 만들어졌음을 증명한다.
"""
from __future__ import annotations

import hashlib
from typing import Optional

from .ec import Curve, Point, add, inv_mod, is_on_curve, mul, point_hex
from .ecdsa import rand_scalar


# ---------- π_DLEQ (Chaum-Pedersen) ----------
def _challenge(c: Curve, *points: Point) -> int:
    h = hashlib.sha256()
    for P in points:
        h.update(point_hex(c, P).encode())
    return int.from_bytes(h.digest(), "big") % c.n


def dleq_prove(c: Curve, k: int, T: Point, K: Point, R: Point,
               w: Optional[int] = None) -> dict:
    """K = kG, R = kT 에 대해 k 를 공개하지 않고 같은 k 임을 증명."""
    w = rand_scalar(c) if w is None else w
    A1 = mul(c, w, c.G)
    A2 = mul(c, w, T)
    ch = _challenge(c, c.G, T, K, R, A1, A2)
    z = (w + ch * k) % c.n
    return {"A1": A1, "A2": A2, "c": ch, "z": z}


def dleq_verify(c: Curve, T: Point, K: Point, R: Point, proof: dict) -> bool:
    A1, A2, z = proof["A1"], proof["A2"], proof["z"]
    ch = _challenge(c, c.G, T, K, R, A1, A2)
    if ch != proof["c"]:
        return False
    return (mul(c, z, c.G) == add(c, A1, mul(c, ch, K))
            and mul(c, z, T) == add(c, A2, mul(c, ch, R)))


# ---------- Setup ----------
def seller_setup(c: Curve, t: Optional[int] = None) -> tuple[int, Point]:
    """Seller: witness t, statement T = tG."""
    t = rand_scalar(c) if t is None else t
    return t, mul(c, t, c.G)


# ---------- ❶ PreSign (Buyer) ----------
def presign(c: Curve, d: int, e: int, T: Point, k: Optional[int] = None,
            w: Optional[int] = None) -> dict:
    while True:
        kk = rand_scalar(c) if k is None else k
        R = mul(c, kk, T)            # R = kT = (kt)G   ← G 가 아니라 T 에 곱한다
        if R is None or R[0] % c.n == 0:
            if k is not None:
                raise ValueError("bad k")
            continue
        r = R[0] % c.n
        s_hat = inv_mod(kk, c.n) * (e + r * d) % c.n
        if s_hat == 0:
            if k is not None:
                raise ValueError("bad k")
            continue
        K = mul(c, kk, c.G)          # K = kG
        proof = dleq_prove(c, kk, T, K, R, w)
        return {"r": r, "s_hat": s_hat, "R": R, "K": K, "proof": proof, "k": kk}


# ---------- ❷ PreVerify (Seller) ----------
def preverify(c: Curve, Q: Point, e: int, T: Point, ps: dict) -> dict:
    R, K, r, s_hat = ps["R"], ps["K"], ps["r"], ps["s_hat"]
    checks = {}
    checks["points_on_curve"] = all(P is not None and is_on_curve(c, P) for P in (Q, T, R, K))
    checks["r_matches_R"] = checks["points_on_curve"] and r == R[0] % c.n
    checks["ranges"] = 1 <= r < c.n and 1 <= s_hat < c.n
    if checks["points_on_curve"]:
        lhs = mul(c, s_hat, K)                                  # ŝ·K
        rhs = add(c, mul(c, e, c.G), mul(c, r, Q))              # e·G + r·Q
        checks["sK_eq_eG_plus_rQ"] = lhs == rhs
        checks["dleq"] = dleq_verify(c, T, K, R, ps["proof"])
    else:
        lhs = rhs = None
        checks["sK_eq_eG_plus_rQ"] = checks["dleq"] = False
    return {"valid": all(checks.values()), "checks": checks, "lhs": lhs, "rhs": rhs}


# ---------- ❸ Adapt (Seller) ----------
def adapt(c: Curve, s_hat: int, t: int) -> int:
    return s_hat * inv_mod(t, c.n) % c.n       # s = ŝ·t^{-1} mod n


# ---------- ❹ Extract (Buyer) ----------
def extract(c: Curve, s_hat: int, s: int, T: Point) -> int:
    t = s_hat * inv_mod(s, c.n) % c.n          # t = ŝ·s^{-1} mod n
    # 검증자가 low-s 정규화로 s 를 n-s 로 바꿨다면 -t 가 나오므로 보정
    if mul(c, t, c.G) != T:
        t = (-t) % c.n
    if mul(c, t, c.G) != T:
        raise ValueError("extracted t does not match statement T")
    return t
