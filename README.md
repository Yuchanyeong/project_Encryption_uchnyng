# Keycloak SSO + 암호 기술을 적용한 두 웹 서비스

Keycloak 으로 서로 독립된 두 웹 서비스에 SSO 를 적용한 프로젝트입니다.
두 서비스는 로그인만 Keycloak 으로 공유하고, 각 서비스가 가진 보안 문제는 암호 기술로 해결했습니다.

## 서비스

| 서비스 | 문제 | 해결 |
|---|---|---|
| 공통 | 서비스마다 따로 로그인 | Keycloak SSO (OIDC Authorization Code + PKCE) |
| A · 전자제품 쇼핑몰 | DB 유출 시 배송지 · 연락처 노출 | ECDH 공유키 + AES-256-GCM 으로 배송정보 암호화 |
| A · 전자제품 쇼핑몰 | 주문 금액 조작, 주문 부인 | 주문서에 ECDSA 서명 |
| B · 디지털 중고거래 | 선입금 먹튀 | ECDSA Adaptor Signature + Escrow (돈과 상품 코드를 동시에 교환) |
| B · 디지털 중고거래 | 가짜 · 이미 쓴 코드로 바꿔치기 | 상품 SHA-256 commitment 사전 공개 |

## 구성

```
                 ┌─────────────────────────────┐
                 │  Keycloak 26.8.2  (:8080)   │
                 │  realm: crypto-sso          │
                 └───────▲─────────────▲───────┘
           OIDC + PKCE   │             │   OIDC + PKCE
       (ID 토큰 ES256)    │             │   (ID 토큰 RS256)
 ┌───────────────────────┴──┐   ┌──────┴────────────────────┐
 │ Service A  (:5001)        │   │ Service B  (:5002)         │
 │ 전자제품 쇼핑몰            │   │ 디지털 중고거래 안전결제     │
 └───────────────────────────┘   └───────────────────────────┘
```

- 서비스: Python · Flask · Authlib
- 로그아웃: RP-Initiated Logout + Front-channel Logout (한쪽에서 로그아웃하면 다른 쪽도 로그아웃)
- 테스트 계정: `alice` / `alice1234`, `bob` / `bob1234` (Keycloak 관리자 `admin` / `admin`)

## 실행

```bash
python3 -m venv .venv && .venv/bin/pip install flask authlib requests cryptography
# Keycloak 26.8.2 를 받아 keycloak-server/ 에 풀어 둔다 (Java 17 이상 필요)
scripts/run_all.sh     # Keycloak 실행 + 설정 + 서비스 A·B 실행
scripts/stop_all.sh    # 중지
```

브라우저에서 http://localhost:5001 (A), http://localhost:5002 (B) 로 접속합니다.

## SSO 동작

1. A 에 접속하면 로그인 세션이 없으므로 Keycloak 로그인 화면으로 이동한다.
2. 로그인하면 Keycloak 이 SSO 세션 쿠키를 만들고, 인가 코드를 붙여 A 로 돌려보낸다.
3. A 는 서버끼리 코드를 ID 토큰으로 바꾸고, 토큰 서명을 확인한 뒤 로그인시킨다.
4. 같은 브라우저로 B 에 접속하면 Keycloak 쿠키가 있으므로 로그인 화면 없이 바로 들어간다.
5. 한쪽에서 로그아웃하면 Keycloak 세션과 두 서비스 세션이 모두 끝난다.

## 코드 구조

```
common/      타원곡선 · ECDH · ECDSA · Adaptor Signature 구현, Keycloak 연동
service_a/   서비스 A (쇼핑몰)
service_b/   서비스 B (중고거래)
scripts/     실행 · Keycloak 설정 · 발표 자료 생성
tests/       암호 모듈 테스트
```

## 참고

학습용 프로젝트입니다. 개인키를 서버 메모리에 두고, 직접 구현한 타원곡선 연산은 상수 시간이 아니며, Keycloak 은 dev 모드(HTTP)로 실행합니다.
