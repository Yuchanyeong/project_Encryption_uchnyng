# Keycloak SSO + 암호 기술을 적용한 두 웹 서비스

암호와 인증(박기석 교수) 과제: Keycloak 으로 두 웹 서비스에 SSO 를 적용하고 동작을 검증한다.
SSO 교재 데모(쇼핑몰 A · B)처럼 **서로 독립된 두 서비스**를 만들고, 공유하는 것은 Keycloak 로그인뿐이다.
가점 #2 로 각 서비스가 겪는 문제를 강의에서 배운 암호 기술로 해결했다.

## 서비스별 문제와 해결

| 서비스 | 문제 | 해결 | 강의 |
|---|---|---|---|
| 공통 | 서비스마다 로그인 → 비밀번호 노출 지점 증가 | Keycloak SSO + ID 토큰 서명 직접 재검증 | 2강 RSA · 6강 ECDSA |
| A · 전자제품 쇼핑몰 | 쇼핑몰 DB 유출 → 배송지 · 연락처 노출 | ECDH 공유키 + AES-256-GCM (DB 에는 배송정보 암호문만) | 6강 p.9–10 |
| A · 전자제품 쇼핑몰 | 주문 금액 조작, "그런 주문 안 했다" | 주문 조건 + 암호문 지문에 ECDSA 서명 | 6강 p.13–22 |
| B · 디지털 중고거래 안전결제 | 돈 먼저? 코드 먼저? (선입금 먹튀) | ECDSA Adaptor Signature + Escrow | 7강 |
| B · 디지털 중고거래 안전결제 | 이미 쓴 코드 · 가짜 코드로 바꿔치기 | 상품 SHA-256 commitment 선공개 | 3강 |

## 시스템 구성

```
                 ┌────────────────────────────────────┐
                 │  Keycloak 26.8.2  (localhost:8080) │
                 │  realm: crypto-sso                 │
                 │  SSO 세션 쿠키 · ID 토큰 서명       │
                 │  (RS256 / ES256 키, JWKS 공개)      │
                 └──────────▲──────────────▲──────────┘
             OIDC Code+PKCE │              │ OIDC Code+PKCE
          (ID 토큰: ES256)   │              │ (ID 토큰: RS256)
 ┌──────────────────────────┴───┐   ┌──────┴───────────────────────────┐
 │ Service A (localhost:5001)    │   │ Service B (localhost:5002)        │
 │ 전자제품 쇼핑몰               │   │ 디지털 중고거래 안전결제          │
 │ 배송정보 ECDH + 주문서 ECDSA  │   │ Adaptor Signature + commitment    │
 └───────────────────────────────┘   └───────────────────────────────────┘
                     ▲  같은 브라우저 = 같은 Keycloak SSO 세션  ▲
```

| 구성 요소 | 내용 |
|---|---|
| IdP | Keycloak 26.8.2 (Docker 없이 Java 17로 실행, dev 모드) |
| 서비스 | Python 3.9, Flask 3.1, Authlib 1.6 |
| 인증 흐름 | OpenID Connect Authorization Code Flow + PKCE(S256), confidential client |
| 로그아웃 | RP-Initiated Logout + Front-channel Logout (한 서비스에서 로그아웃하면 다른 서비스도 로그아웃) |
| 테스트 계정 | `alice` / `alice1234`, `bob` / `bob1234` (Keycloak 관리자 `admin` / `admin`) |

## 실행 방법

```bash
python3 -m venv .venv && .venv/bin/pip install flask authlib requests cryptography pytest playwright
# Keycloak 26.8.2 zip 을 받아 keycloak-server/ 에 풀어 둔다 (https://github.com/keycloak/keycloak/releases)
scripts/run_all.sh          # Keycloak 실행 → realm/client/user 자동 설정 → 서비스 A·B 실행
.venv/bin/pytest -q         # 암호 모듈 단위 테스트 (강의 예제 숫자 포함)
.venv/bin/python scripts/capture.py   # SSO 검증 시나리오 자동 실행 + 화면 캡처 (Chrome 필요)
.venv/bin/python scripts/record_videos.py   # 슬라이드 7·8·9 시연 영상 녹화 (videos/raw/)
.venv/bin/python scripts/render_videos.py   # 자막 · 주소창 · 이동 경로를 합성해 videos/*.mp4 생성 (ffmpeg 필요)
scripts/stop_all.sh         # 전체 중지
```

Keycloak 설정은 `scripts/setup_keycloak.py` 가 Admin REST API 로 만든다(여러 번 실행해도 같은 결과). 설정 결과는 `keycloak/realm-export.json` 에 내보낸다.

## SSO 동작 원리

1. 사용자가 서비스 A 에 접속하면 A 는 로컬 세션이 없으므로 Keycloak 인증 엔드포인트로 보낸다(`state`, `nonce`, `code_challenge` 포함).
2. 사용자가 Keycloak 에 로그인하면 Keycloak 은 **SSO 세션을 만들고 브라우저에 세션 쿠키**(`KEYCLOAK_IDENTITY` 등)를 심는다. 그리고 인가 코드를 붙여 A 로 돌려보낸다.
3. A 는 서버 간 통신으로 코드를 토큰으로 교환하고, **ID 토큰의 서명을 Keycloak 공개키(JWKS)로 검증**한 뒤 자기 세션을 만든다.
4. 같은 브라우저로 서비스 B 에 접속하면 B 도 Keycloak 으로 보낸다. 이번에는 브라우저가 Keycloak SSO 쿠키를 들고 가므로 **로그인 화면 없이 곧바로 코드가 발급**된다.
   실제 기록된 경로: `B(302) → Keycloak /auth (302, 로그인 화면 없음) → B /callback (302) → B (200)`
5. A 에서 로그아웃하면 Keycloak SSO 세션이 끝나고, Keycloak 이 B 의 `/frontchannel-logout` 을 호출해 B 의 세션도 지운다. 새 브라우저 세션에는 SSO 쿠키가 없으므로 다시 로그인해야 한다.

## 검증 결과

`scripts/capture.py` 가 실제 Chrome 으로 아래 항목을 자동 확인한다. 결과는 [screenshots/results.md](screenshots/results.md), 화면은 [screenshots/](screenshots/) 에 있다.

| 검증 항목 | 결과 |
|---|---|
| A 접속 시 Keycloak 로그인 화면으로 이동 | ✅ |
| A 로그인 성공, ES256 ID 토큰 직접 검증 | ✅ |
| B 접속 시 로그인 화면 없이 진입 (SSO), A·B 의 sid 동일 | ✅ |
| B 의 RS256 ID 토큰 직접 검증 | ✅ |
| A 로그아웃 후 A·B 모두 다시 로그인 요구 | ✅ |
| 새 브라우저 세션에서 로그인 요구, 다른 사용자(bob)로 SSO | ✅ |
| A: 배송정보 ECDH 암호화 → 판매자만 복호화, 주문서 ECDSA 서명 유효 | ✅ |
| A: 배송정보 암호문 1 bit 변조 / 주문 금액 조작 → GCM 복호화 실패 + 서명 실패 | ✅ |
| B: Adaptor 7단계 완료, t 복원, 기프티콘 코드 복호화, commitment 일치 / 위조 R 거부 / pre-signature 제출 거부 | ✅ |

## 서비스 기능

### Service A · 전자제품 쇼핑몰 (6강)
- 상품(노트북 · 이어폰 · 모니터)을 고르고 수량과 배송 정보(받는 사람 · 전화 · 주소 · 요청)를 입력해 주문한다.
- **ECDH**: `S = d_U·Q_S` (주문자 개인키 × 판매자 공개키) → `K = SHA-256(x_S)` → **AES-256-GCM** 으로 배송 정보를 암호화. AAD 로 주문 번호 · 주문자 · 상품 · 금액을 묶는다.
- **ECDSA**: `m = {주문#, 주문자, 상품, 수량, 금액, SHA-256(nonce‖C), 시각}` 에 서명 (encrypt-then-sign).
- "쇼핑몰 DB" 화면은 운영자 · 공격자 시점(암호문만), "판매자 화면"은 판매자가 `S = d_S·Q_U` 로 복호화해 송장을 만드는 시점.
- 주문 상세 화면에서 ECDH · 서명 검증 중간값을 보여 주고, "암호문 1 bit 변조", "금액 1/10 조작" 버튼으로 공격을 시연한다.
- "교재 예제" 화면에서 6강 E23(1,1) ECDH · ECDSA 예제를 같은 코드로 다시 계산한다.

### Service B · 디지털 중고거래 안전결제 (7강)
- 판매자가 기프티콘 · 모바일 티켓 · 게임 아이템 코드 같은 중고 디지털 상품을 팔고, 상품의 SHA-256 commitment 를 미리 공개한다.
- ① Escrow 예치 → ② 판매자가 T = tG 전달 → ③ 구매자 PreSign (R = kT, ŝ = k⁻¹(e + rd)) → ④ 판매자 PreVerify (ŝK = eG + rQ, π_DLEQ) 후 t 로 암호화한 키 전달 → ⑤ Adapt (s = ŝt⁻¹) 제출 → ⑥ Escrow 가 일반 ECDSA 로 검증하고 대금 지급, s 공개 → ⑦ 구매자 Extract (t = ŝs⁻¹) 후 복호화, commitment 비교.
- 공격 시연: 판매자가 t 없이 ŝ 를 그대로 제출하면 Escrow 가 거부, 구매자가 R 을 위조하면 PreVerify 에서 거부 · 환불.

### 공통 · Keycloak ID 토큰을 직접 구현한 코드로 재검증
- A 의 ES256 토큰: P-256 곡선 위에서 직접 구현한 ECDSA Verify 로 확인 (6강).
- B 의 RS256 토큰: `M = Sᵉ mod n` 을 계산해 PKCS#1 v1.5 블록(`00 01 FF…FF 00 ‖ DigestInfo ‖ SHA-256`)과 비교 (2강 RSA, 3강 디지털 서명).

## 코드 구조

```
common/ec.py           타원곡선 연산 (덧셈·두 배·스칼라 곱), secp256k1 · P-256 · E23(1,1)
common/ecdsa.py        ECDSA KeyGen / Sign / Verify (6강 공식)
common/e2e.py          ECDH 공유키 + AES-256-GCM 암호화 (6강 p.9–10)
common/protocol.py     쇼핑몰 A 주문서 서명 메시지 m 과 AAD 형식
common/adaptor.py      ECDSA Adaptor Signature: PreSign / PreVerify / Adapt / Extract + π_DLEQ
common/jwt_inspect.py  ID 토큰 서명을 직접 구현한 ECDSA / RSA 로 재검증
common/oidc.py         Keycloak OIDC 연동 (login, callback, logout, front-channel logout)
service_a/  service_b/ 두 Flask 서비스
scripts/               Keycloak 설정, 실행·중지, 자동 검증·캡처
tests/test_crypto.py   강의 예제 숫자 + OpenSSL(cryptography) 교차 검증
```

## 강의 내용과 다르게 처리한 부분
- 6강 p.21 ECDSA 검증 예제: 슬라이드는 404 mod 7 을 6 으로 계산해 X = (13,7) 로 적었지만 올바른 값은 5 이고 X = (13,16) 이다. 테스트는 올바른 값을 쓴다(결론 v = r 은 같다).
- 7강 p.14 의 `s − ŝ = t` 는 그림 속 비유이고, 구현은 p.20 공식 `t = ŝ·s⁻¹ mod n` 을 따른다.
- 7강 π_DLEQ 는 슬라이드에 정의가 없어 Chaum–Pedersen 증명으로 구현했다.

## 한계 (실습용 단순화)
- 사용자 개인키를 서버 메모리에 보관한다. 실제 서비스라면 개인키는 사용자 기기에만 두어야 부인방지가 성립한다.
- 직접 구현한 타원곡선 연산은 상수 시간이 아니므로 학습용이다. 실제 서비스는 검증된 라이브러리를 써야 한다.
- 데이터는 메모리에만 저장하며, Keycloak 은 dev 모드(HTTP)로 실행한다.
