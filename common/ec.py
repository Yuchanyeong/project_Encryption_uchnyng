"""타원곡선 연산 (5강 Elliptic Curve Cryptography, 6강 p.18).

곡선  E_p(a, b):  y^2 = x^3 + a x + b  (mod p),  (4a^3 + 27b^2) mod p != 0
점    (x, y) 튜플, 무한원점 O 는 None 으로 표현한다.

덧셈 규칙 (5강 p.38-41):
  1. P + O = P,  O = -O
  2. -P = (x_P, -y_P)
  3. P != -Q 이면 R = P + Q:
        x_R = (λ^2 - x_P - x_Q) mod p
        y_R = (λ(x_P - x_R) - y_P) mod p
        λ = (y_Q - y_P)/(x_Q - x_P) mod p   (P != Q)
        λ = (3x_P^2 + a)/(2y_P) mod p       (P == Q)
  4. 스칼라 곱 kP = P + P + ... + P  (반복 덧셈, 여기서는 double-and-add 로 계산)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

Point = Optional[Tuple[int, int]]  # None == 무한원점 O


@dataclass(frozen=True)
class Curve:
    name: str
    p: int          # 유한체 GF(p) 의 소수 (좌표 연산은 mod p)
    a: int
    b: int
    G: Tuple[int, int]  # base point
    n: int          # G 의 order (nG = O), 스칼라 연산은 mod n

    def __post_init__(self):
        if (4 * self.a ** 3 + 27 * self.b ** 2) % self.p == 0:
            raise ValueError("singular curve: 4a^3 + 27b^2 = 0 (mod p)")
        if not is_on_curve(self, self.G):
            raise ValueError("G is not on the curve")

    @property
    def byte_len(self) -> int:
        return (self.p.bit_length() + 7) // 8


def inv_mod(x: int, m: int) -> int:
    """모듈러 역원 x^{-1} mod m (확장 유클리드, 1·4강). x 와 m 이 서로소여야 한다."""
    x %= m
    if x == 0:
        raise ZeroDivisionError("0 has no inverse")
    return pow(x, -1, m)


def is_on_curve(c: Curve, P: Point) -> bool:
    if P is None:
        return True
    x, y = P
    if not (0 <= x < c.p and 0 <= y < c.p):
        return False
    return (y * y - (x * x * x + c.a * x + c.b)) % c.p == 0


def neg(c: Curve, P: Point) -> Point:
    if P is None:
        return None
    x, y = P
    return (x, (-y) % c.p)


def add(c: Curve, P: Point, Q: Point) -> Point:
    if P is None:
        return Q
    if Q is None:
        return P
    xp, yp = P
    xq, yq = Q
    if xp == xq and (yp + yq) % c.p == 0:
        return None  # P + (-P) = O  (수직선, 2y_P = 0 인 경우 포함)
    if P == Q:
        lam = (3 * xp * xp + c.a) * inv_mod(2 * yp, c.p) % c.p
    else:
        lam = (yq - yp) * inv_mod(xq - xp, c.p) % c.p
    xr = (lam * lam - xp - xq) % c.p
    yr = (lam * (xp - xr) - yp) % c.p
    return (xr, yr)


def mul(c: Curve, k: int, P: Point) -> Point:
    """스칼라 곱 kP. 반복 덧셈과 같은 결과를 double-and-add 로 O(log k) 에 계산."""
    if k < 0:
        return mul(c, -k, neg(c, P))
    R: Point = None
    addend = P
    while k:
        if k & 1:
            R = add(c, R, addend)
        addend = add(c, addend, addend)
        k >>= 1
    return R


def point_hex(c: Curve, P: Point) -> str:
    """비압축 형식 04 || x || y (6강 p.25: 공개키 = x 256bit + y 256bit)."""
    if P is None:
        return "O"
    L = c.byte_len
    return "04" + P[0].to_bytes(L, "big").hex() + P[1].to_bytes(L, "big").hex()


def point_from_hex(c: Curve, h: str) -> Point:
    if h == "O":
        return None
    raw = bytes.fromhex(h)
    L = c.byte_len
    if len(raw) != 1 + 2 * L or raw[0] != 4:
        raise ValueError("invalid point encoding")
    P = (int.from_bytes(raw[1:1 + L], "big"), int.from_bytes(raw[1 + L:], "big"))
    if not is_on_curve(c, P):
        raise ValueError("point is not on the curve")
    return P


# 6강 p.24-25: secp256k1 (y^2 = x^3 + 7). n 은 표준값 (슬라이드에는 없음).
SECP256K1 = Curve(
    name="secp256k1",
    p=2 ** 256 - 2 ** 32 - 977,
    a=0,
    b=7,
    G=(0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
       0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8),
    n=0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141,
)

# NIST P-256 (secp256r1): Keycloak ES256 토큰 서명에 쓰이는 곡선 (y^2 = x^3 - 3x + b)
P256 = Curve(
    name="P-256",
    p=2 ** 256 - 2 ** 224 + 2 ** 192 + 2 ** 96 - 1,
    a=-3 % (2 ** 256 - 2 ** 224 + 2 ** 192 + 2 ** 96 - 1),
    b=0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B,
    G=(0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
       0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5),
    n=0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551,
)

# 5·6강 교재용 곡선: E23(1,1), G = (5,4), n = 7 (6강 p.17)
E23_1_1 = Curve(name="E23(1,1)", p=23, a=1, b=1, G=(5, 4), n=7)
