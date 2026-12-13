"""강의 예제 숫자로 암호 모듈을 검증한다. 실행: .venv/bin/pytest -q"""
import hashlib

import pytest

from common import adaptor, ecdsa
from common.ec import E23_1_1 as C, SECP256K1, add, is_on_curve, mul, neg

# ---------------- 5강: E23(1,1) 점 연산 ----------------

def test_point_on_curve_p35():
    assert is_on_curve(C, (9, 7))


def test_curve_has_27_points_p36():
    pts = [(x, y) for x in range(23) for y in range(23) if is_on_curve(C, (x, y))]
    assert len(pts) == 27  # O 제외


def test_negation_p39():
    assert neg(C, (13, 7)) == (13, 16)
    assert neg(C, (4, 0)) == (4, 0)


def test_addition_p41():
    assert add(C, (3, 10), (9, 7)) == (17, 20)


def test_doubling_p42():
    assert add(C, (3, 10), (3, 10)) == (7, 12)


def test_multiples_of_G_lecture6_p18():
    expected = [(5, 4), (17, 20), (13, 16), (13, 7), (17, 3), (5, 19), None]
    assert [mul(C, i, C.G) for i in range(1, 8)] == expected  # 7G = O, n = 7


# ---------------- 6강: ECDSA 수치 예제 (p.19-21) ----------------

def test_ecdsa_lecture_example():
    d, Q = ecdsa.keygen(C, d=4)
    assert Q == (13, 7)
    sig = ecdsa.sign(C, d, e=101 % C.n, k=3)
    assert sig["kG"] == (13, 16)
    assert sig["k_inv"] == 5
    assert (sig["r"], sig["s"]) == (6, 2)
    res = ecdsa.verify(C, Q, 101 % C.n, 6, 2)
    assert res["valid"]
    assert res["w"] == 4
    # 슬라이드는 X = 4G = (13,7) 로 적었지만 404 mod 7 = 5 이므로 올바른 값은 3G = (13,16)
    assert (res["u1"], res["u2"]) == (5, 3)
    assert res["X"] == (13, 16)


def test_ecdsa_secp256k1_roundtrip_and_tamper():
    d, Q = ecdsa.keygen(SECP256K1)
    msg = "안녕하세요, ECDSA".encode()
    e = ecdsa.hash_to_int(SECP256K1, msg)
    sig = ecdsa.sign(SECP256K1, d, e)
    assert ecdsa.verify(SECP256K1, Q, e, sig["r"], sig["s"])["valid"]
    e2 = ecdsa.hash_to_int(SECP256K1, msg + b"!")
    assert not ecdsa.verify(SECP256K1, Q, e2, sig["r"], sig["s"])["valid"]


def test_ecdsa_matches_cryptography_library():
    """직접 구현한 서명을 표준 라이브러리(cryptography)가 검증하는지 교차 확인."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec as cec
    from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

    d, Q = ecdsa.keygen(SECP256K1)
    msg = b"cross-check with OpenSSL"
    sig = ecdsa.sign(SECP256K1, d, ecdsa.hash_to_int(SECP256K1, msg))
    pub = cec.EllipticCurvePublicNumbers(Q[0], Q[1], cec.SECP256K1()).public_key()
    pub.verify(encode_dss_signature(sig["r"], sig["s"]), msg, cec.ECDSA(hashes.SHA256()))

    # 반대로 라이브러리 서명을 직접 구현한 verify 로 검증
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    priv = cec.derive_private_key(d, cec.SECP256K1())
    r, s = decode_dss_signature(priv.sign(msg, cec.ECDSA(hashes.SHA256())))
    assert ecdsa.verify(SECP256K1, Q, ecdsa.hash_to_int(SECP256K1, msg), r, s)["valid"]


# ---------------- 7강: Adaptor Signature ----------------

def test_adaptor_toy_vector():
    """E23(1,1), d=4, e=101, t=2, k=3 로 손으로 계산한 값과 비교 (COURSE_SUMMARY 7강)."""
    d, Q = 4, (13, 7)
    e = 101 % C.n
    t, T = adaptor.seller_setup(C, t=2)
    assert T == (17, 20)
    ps = adaptor.presign(C, d, e, T, k=3, w=1)
    assert ps["K"] == (13, 16) and ps["R"] == (5, 19)
    assert (ps["r"], ps["s_hat"]) == (5, 3)
    assert adaptor.preverify(C, Q, e, T, ps)["checks"]["sK_eq_eG_plus_rQ"]
    s = adaptor.adapt(C, ps["s_hat"], t)
    assert s == 5
    res = ecdsa.verify(C, Q, e, ps["r"], s)
    assert res["valid"] and res["X"] == (5, 19)
    assert adaptor.extract(C, ps["s_hat"], s, T) == 2


def test_adaptor_secp256k1_full_flow():
    c = SECP256K1
    d, Q = ecdsa.keygen(c)
    t, T = adaptor.seller_setup(c)
    e = ecdsa.hash_to_int(c, b"escrow#1 pay 100 to seller")
    ps = adaptor.presign(c, d, e, T)
    pv = adaptor.preverify(c, Q, e, T, ps)
    assert pv["valid"], pv["checks"]
    # pre-signature 자체는 유효한 ECDSA 서명이 아니다
    assert not ecdsa.verify(c, Q, e, ps["r"], ps["s_hat"])["valid"]
    s = adaptor.adapt(c, ps["s_hat"], t)
    assert ecdsa.verify(c, Q, e, ps["r"], s)["valid"]
    assert adaptor.extract(c, ps["s_hat"], s, T) == t
    # low-s 정규화로 s 가 n - s 로 바뀌어도 t 복원
    assert ecdsa.verify(c, Q, e, ps["r"], c.n - s)["valid"]
    assert adaptor.extract(c, ps["s_hat"], c.n - s, T) == t


def test_adaptor_rejects_forged_R():
    """Buyer 가 R = kT 가 아닌 점을 보내면 DLEQ 검증에서 걸린다."""
    c = SECP256K1
    d, Q = ecdsa.keygen(c)
    t, T = adaptor.seller_setup(c)
    e = ecdsa.hash_to_int(c, b"m")
    ps = adaptor.presign(c, d, e, T)
    forged = dict(ps, R=mul(c, 12345, c.G))
    assert not adaptor.preverify(c, Q, e, T, forged)["valid"]


def test_p256_matches_cryptography_library():
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec as cec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    from common.ec import P256

    priv = cec.generate_private_key(cec.SECP256R1())
    nums = priv.public_key().public_numbers()
    assert mul(P256, priv.private_numbers().private_value, P256.G) == (nums.x, nums.y)
    msg = b"header.payload"
    r, s = decode_dss_signature(priv.sign(msg, cec.ECDSA(hashes.SHA256())))
    e = int.from_bytes(hashlib.sha256(msg).digest(), "big") % P256.n
    assert ecdsa.verify(P256, (nums.x, nums.y), e, r, s)["valid"]


# ---------- ECDH 종단간 암호화 (6강 p.9–10) ----------
from common import e2e, protocol  # noqa: E402
from common.ec import E23_1_1, SECP256K1  # noqa: E402


def test_ecdh_lecture_small_curve():
    """교재 곡선 E23(1,1): n_A·P_B == n_B·P_A."""
    T = E23_1_1
    PA, PB = mul(T, 3, T.G), mul(T, 5, T.G)
    assert mul(T, 3, PB) == mul(T, 5, PA) == mul(T, 15 % T.n, T.G)


def test_e2e_roundtrip_and_tamper():
    C = SECP256K1
    dU, QU = ecdsa.keygen(C)
    dA, QA = ecdsa.keygen(C)
    aad = protocol.order_aad(1, "sub-u", "laptop", 1290000)
    enc = e2e.encrypt(C, dU, QA, "인천시 연수구 아카데미로 119", aad)
    dec = e2e.decrypt(C, dA, QU, enc["nonce"], enc["ct"], aad)
    assert dec["ok"] and dec["plaintext"] == "인천시 연수구 아카데미로 119"
    assert dec["S"] == enc["S"]                      # d_U·Q_A == d_A·Q_U
    # 암호문 1 bit 변조 → GCM 태그 실패
    bad = bytearray(bytes.fromhex(enc["ct"])); bad[0] ^= 1
    assert not e2e.decrypt(C, dA, QU, enc["nonce"], bad.hex(), aad)["ok"]
    # AAD(금액) 변조 → 실패
    aad2 = protocol.order_aad(1, "sub-u", "laptop", 129000)
    assert not e2e.decrypt(C, dA, QU, enc["nonce"], enc["ct"], aad2)["ok"]
    # 제3자 키 → 실패
    dX, _ = ecdsa.keygen(C)
    assert not e2e.decrypt(C, dX, QU, enc["nonce"], enc["ct"], aad)["ok"]


def test_order_signature_binds_total_and_ciphertext():
    C = SECP256K1
    dU, QU = ecdsa.keygen(C)
    m = protocol.order_message(1, "sub-u", "laptop", 1, 1290000, "00" * 12, "ab" * 20, 1)
    sig = ecdsa.sign(C, dU, ecdsa.hash_to_int(C, m))
    assert ecdsa.verify(C, QU, ecdsa.hash_to_int(C, m), sig["r"], sig["s"])["valid"]
    m_price = protocol.order_message(1, "sub-u", "laptop", 1, 129000, "00" * 12, "ab" * 20, 1)
    m_ct = protocol.order_message(1, "sub-u", "laptop", 1, 1290000, "00" * 12, "ac" * 20, 1)
    for mm in (m_price, m_ct):
        assert not ecdsa.verify(C, QU, ecdsa.hash_to_int(C, mm), sig["r"], sig["s"])["valid"]
