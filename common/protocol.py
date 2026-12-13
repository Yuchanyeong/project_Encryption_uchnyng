"""쇼핑몰 A 주문서 형식: ECDSA 서명 대상 m 과 AES-GCM AAD.

주문 조건(상품·수량·금액)은 공개하고, 배송 정보(이름·주소·전화번호)는 암호화한다.
서명은 주문 조건 + 암호문 지문에 붙인다 (encrypt-then-sign).
"""
from __future__ import annotations

import hashlib
import json

from .e2e import ciphertext_hash


def order_message(oid: int, sub: str, product_id: str, qty: int, total: int, nonce_hex: str,
                  ct_hex: str, created_at: int) -> bytes:
    """m = {주문 번호, 주문자, 상품, 수량, 금액, SHA-256(nonce ‖ 배송정보 암호문), 시각}."""
    return json.dumps({"order": oid, "buyer_sub": sub, "product": product_id, "qty": qty,
                       "total": total, "shipping_ciphertext_sha256": ciphertext_hash(nonce_hex, ct_hex),
                       "created_at": created_at},
                      ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def order_aad(oid: int, sub: str, product_id: str, total: int) -> bytes:
    """AES-GCM AAD: 배송정보 암호문을 이 주문·이 금액에 묶는다."""
    return f"order#{oid}|{sub}|{product_id}|{total}".encode()


def message_hash(m: bytes) -> str:
    return hashlib.sha256(m).hexdigest()
