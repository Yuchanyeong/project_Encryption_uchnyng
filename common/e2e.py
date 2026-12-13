"""ECDH 기반 종단간 암호화 (6강 Applied Elliptic Curve p.9–10 ECDH + AES-256-GCM).

목적: 의뢰서 본문을 의뢰한 사용자와 담당 에이전트만 읽을 수 있게 한다.
      플랫폼(서비스 A)의 DB 에는 암호문만 저장된다.

ECDH (6강 p.10)
  사용자   : private d_U,  public Q_U = d_U·G
  에이전트 : private d_A,  public Q_A = d_A·G
  공유 비밀 S = d_U·Q_A = d_U·(d_A·G) = d_A·(d_U·G) = d_A·Q_U     ← 같은 점
  슬라이드에는 "점 K 의 어느 좌표를 키로 쓰는가"가 없으므로 여기서는
  K_sym = SHA-256("ECDH-AESGCM" ‖ x_S) 로 256-bit 대칭키를 만든다 (x 좌표 + 해시, 일반적인 KDF 방식).

AES-256-GCM
  C = AES-GCM_{K_sym}(nonce, 평문, AAD)
  AAD(추가 인증 데이터) = 의뢰 번호·사용자·에이전트·가격. 암호화하지는 않지만 태그로 묶이므로,
  암호문을 다른 의뢰로 옮기거나 가격을 바꾸면 복호화가 실패한다.
  암호문이 1 bit 라도 바뀌면 인증 태그 검증이 실패한다 (기밀성 + 무결성).
"""
from __future__ import annotations

import hashlib
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .ec import Curve, Point, is_on_curve, mul


def shared_point(c: Curve, d: int, Q_other: Point) -> Point:
    """S = d · Q_other (상대 공개키에 내 개인키를 곱한다)."""
    if Q_other is None or not is_on_curve(c, Q_other):
        raise ValueError("invalid public key")
    S = mul(c, d, Q_other)
    if S is None:
        raise ValueError("shared point is O")
    return S


def kdf(c: Curve, S: Point) -> bytes:
    """K_sym = SHA-256("ECDH-AESGCM" ‖ x_S)."""
    return hashlib.sha256(b"ECDH-AESGCM" + S[0].to_bytes(c.byte_len, "big")).digest()


def encrypt(c: Curve, d_sender: int, Q_receiver: Point, plaintext: str, aad: bytes) -> dict:
    S = shared_point(c, d_sender, Q_receiver)
    key = kdf(c, S)
    nonce = os.urandom(12)
    ct = AESGCM(key).encrypt(nonce, plaintext.encode(), aad)
    return {"nonce": nonce.hex(), "ct": ct.hex(), "S": S, "key": key.hex()}


def decrypt(c: Curve, d_receiver: int, Q_sender: Point, nonce_hex: str, ct_hex: str,
            aad: bytes) -> dict:
    """복호화 결과와 중간값을 반환한다. 실패하면 ok=False."""
    S = shared_point(c, d_receiver, Q_sender)
    key = kdf(c, S)
    out = {"S": S, "key": key.hex(), "ok": False}
    try:
        out["plaintext"] = AESGCM(key).decrypt(bytes.fromhex(nonce_hex), bytes.fromhex(ct_hex),
                                               aad).decode()
        out["ok"] = True
    except (InvalidTag, ValueError):
        out["reason"] = "GCM 인증 태그 불일치 (암호문 또는 AAD 가 바뀜, 혹은 키가 다름)"
    return out


def ciphertext_hash(nonce_hex: str, ct_hex: str) -> str:
    """서명 대상에 넣을 암호문 지문: SHA-256(nonce ‖ ct)."""
    return hashlib.sha256(bytes.fromhex(nonce_hex) + bytes.fromhex(ct_hex)).hexdigest()
