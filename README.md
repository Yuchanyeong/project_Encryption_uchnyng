# Keycloak SSO + 직접 구현한 ECDSA / Adaptor Signature

암호학(박기석 교수) 과제: Keycloak 으로 두 웹 서비스에 SSO 를 적용하고 동작을 검증한다.
가점 #2 로 두 서비스에 강의에서 배운 암호 기술(ECDSA, ECDSA Adaptor Signature)을 직접 구현해 넣었다.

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
 │ ECDSA 서명 게시판             │   │ Adaptor Signature 공정 교환 마켓  │
 │ secp256k1 ECDSA 직접 구현     │   │ Buyer ↔ Seller Agent ↔ Escrow    │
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
| A: 글 변조 시 ECDSA 검증 실패 | ✅ |
| B: Adaptor 7단계 완료, t 복원, 결과물 복호화 / 위조 R 거부 / pre-signature 제출 거부 | ✅ |

## 서비스 기능

### Service A · ECDSA 서명 게시판
- 로그인한 사용자마다 secp256k1 키 쌍(d, Q = dG)을 만든다.
- 글을 쓰면 `m = {id, author_sub, content, created_at}` 를 SHA-256 으로 해시해 **직접 구현한 ECDSA** 로 서명한다.
- 글 상세 화면에서 서명 생성·검증의 중간값(e, r, s, w, u₁, u₂, X, v)을 보여 준다. "본문 변조" 버튼을 누르면 서명은 그대로이고 본문만 바뀌어 검증이 실패한다.
- "교재 예제" 화면에서 6강 E23(1,1) ECDSA 예제를 같은 코드로 다시 계산한다.

### Service B · Adaptor Signature 공정 교환 마켓 (7강)
- 로그인한 사용자가 Buyer(Client Agent), 서버의 Seller Agent 🤖 가 Seller, Escrow 가 Ideal System 역할을 한다.
- ① Escrow 예치 → ② Seller 가 T = tG 전달 → ③ Buyer PreSign (R = kT, ŝ = k⁻¹(e + rd)) → ④ Seller PreVerify (ŝK = eG + rQ, π_DLEQ) 후 t 로 암호화한 결과물 전달 → ⑤ Seller Adapt (s = ŝt⁻¹) 제출 → ⑥ Escrow 가 일반 ECDSA 로 검증하고 대금 지급, s 공개 → ⑦ Buyer Extract (t = ŝs⁻¹) 후 복호화.
- 공격 시연: Seller 가 t 없이 ŝ 를 그대로 제출하면 Escrow 가 거부, Buyer 가 R 을 위조하면 PreVerify 에서 거부.

### 공통 · Keycloak ID 토큰을 직접 구현한 코드로 재검증
- A 의 ES256 토큰: P-256 곡선 위에서 직접 구현한 ECDSA Verify 로 확인 (6강).
- B 의 RS256 토큰: `M = Sᵉ mod n` 을 계산해 PKCS#1 v1.5 블록(`00 01 FF…FF 00 ‖ DigestInfo ‖ SHA-256`)과 비교 (2강 RSA, 3강 디지털 서명).

## 코드 구조

```
common/ec.py           타원곡선 연산 (덧셈·두 배·스칼라 곱), secp256k1 · P-256 · E23(1,1)
common/ecdsa.py        ECDSA KeyGen / Sign / Verify (6강 공식)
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
