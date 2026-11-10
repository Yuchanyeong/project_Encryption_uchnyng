"""Keycloak 이 서명한 ID 토큰(JWT)을 '직접 구현한' 암호 코드로 다시 검증한다.

- ES256 (서비스 A): ECDSA over P-256 + SHA-256  → common.ecdsa.verify (6강 공식)
- RS256 (서비스 B): RSASSA-PKCS1-v1_5 + SHA-256 → m = s^e mod n (2강 RSA 공식)

토큰 자체의 검증(서명·iss·aud·exp·nonce)은 Authlib 이 이미 수행한다.
여기서는 같은 서명을 강의 공식으로 한 번 더 확인하고, 중간값을 화면에 보여 주기 위한 용도이다.
"""
from __future__ import annotations

import base64
import hashlib
import json
import time

import requests

from . import ecdsa
from .ec import P256, is_on_curve

_JWKS_CACHE: dict = {"at": 0.0, "keys": []}
# SHA-256 DigestInfo (DER) 접두사: PKCS#1 v1.5 서명 블록에 들어가는 해시 알고리즘 식별자
SHA256_DIGEST_INFO = bytes.fromhex("3031300d060960864801650304020105000420")


def b64url_decode(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def b64url_int(s: str) -> int:
    return int.from_bytes(b64url_decode(s), "big")


def split_jwt(token: str) -> tuple[dict, dict, bytes, bytes]:
    h, p, s = token.split(".")
    return (json.loads(b64url_decode(h)), json.loads(b64url_decode(p)),
            f"{h}.{p}".encode(), b64url_decode(s))


def fetch_jwks(jwks_uri: str, max_age: int = 300) -> list:
    if time.time() - _JWKS_CACHE["at"] > max_age or not _JWKS_CACHE["keys"]:
        _JWKS_CACHE["keys"] = requests.get(jwks_uri, timeout=5).json()["keys"]
        _JWKS_CACHE["at"] = time.time()
    return _JWKS_CACHE["keys"]


def short(x: int | str, keep: int = 10) -> str:
    s = format(x, "x") if isinstance(x, int) else x
    return s if len(s) <= 2 * keep + 3 else f"{s[:keep]}…{s[-keep:]}"


def verify_with_own_crypto(token: str, jwks_uri: str) -> dict:
    header, payload, signing_input, sig = split_jwt(token)
    out = {"alg": header.get("alg"), "kid": header.get("kid"), "header": header,
           "valid": False, "steps": []}
    key = next((k for k in fetch_jwks(jwks_uri) if k.get("kid") == header.get("kid")), None)
    if key is None:
        out["error"] = "JWKS 에서 kid 에 해당하는 공개키를 찾지 못함"
        return out
    digest = hashlib.sha256(signing_input).digest()
    steps = out["steps"]
    steps.append(("서명 대상", "BASE64URL(header) + '.' + BASE64URL(payload)"))
    steps.append(("H = SHA-256(서명 대상)", short(digest.hex())))

    if header["alg"] == "ES256":
        # JWS 의 ES256 서명은 r || s (각 32바이트) 형식
        r, s = int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")
        Q = (b64url_int(key["x"]), b64url_int(key["y"]))
        e = int.from_bytes(digest, "big") % P256.n
        res = ecdsa.verify(P256, Q, e, r, s)
        steps += [
            ("곡선", "NIST P-256  (y² = x³ − 3x + b mod p)"),
            ("Keycloak 공개키 Q (JWKS)", f"x={short(Q[0])}, y={short(Q[1])}  곡선 위: {is_on_curve(P256, Q)}"),
            ("서명 (r, s)", f"r={short(r)}, s={short(s)}"),
            ("e = H mod n", short(e)),
            ("w = s⁻¹ mod n", short(res.get("w", 0))),
            ("u₁ = e·w,  u₂ = r·w (mod n)", f"u₁={short(res.get('u1', 0))}, u₂={short(res.get('u2', 0))}"),
            ("X = u₁G + u₂Q", f"x₁={short(res['X'][0])}" if res.get("X") else "O"),
            ("v = x₁ mod n  ==  r ?", f"v={short(res.get('v', 0))}  →  {res['valid']}"),
        ]
        out["valid"] = res["valid"]
        out["lecture"] = "6강 ECDSA Verify (p.21–22)"

    elif header["alg"] == "RS256":
        n, e_pub = b64url_int(key["n"]), b64url_int(key["e"])
        k = (n.bit_length() + 7) // 8
        s_int = int.from_bytes(sig, "big")
        m = pow(s_int, e_pub, n)                 # 2강: M = S^e mod n (공개키로 '복호화')
        em = m.to_bytes(k, "big")
        expected = b"\x00\x01" + b"\xff" * (k - 3 - len(SHA256_DIGEST_INFO) - 32) \
            + b"\x00" + SHA256_DIGEST_INFO + digest
        steps += [
            ("Keycloak 공개키 (n, e)", f"n: {n.bit_length()} bit ({short(n)}), e = {e_pub}"),
            ("서명 S", f"{len(sig)} bytes ({short(sig.hex())})"),
            ("M = Sᵉ mod n", short(em.hex(), 16)),
            ("기대값 EM = 00 01 FF…FF 00 ‖ DigestInfo ‖ H", short(expected.hex(), 16)),
            ("M 끝 32바이트 == H ?", str(em[-32:] == digest)),
            ("M == EM ?", str(em == expected)),
        ]
        out["valid"] = em == expected
        out["lecture"] = "2강 RSA (p.27–31) + 3강 디지털 서명 (p.7, p.28)"
    else:
        out["error"] = f"지원하지 않는 alg: {header['alg']}"
    return out
