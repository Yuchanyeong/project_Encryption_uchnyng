# SSO 검증 결과 (scripts/capture.py 자동 실행)

| 검증 항목 | 결과 | 비고 |
|---|---|---|
| A 접속 시 Keycloak 로그인 화면으로 이동 | ✅ PASS | client_id=service-a |
| A 로그인 성공 (alice), ES256 ID 토큰 직접 검증 | ✅ PASS | sid=BOFYNc7O… |
| A: 배송정보 ECDH 암호화 → 판매자만 복호화, 주문서 ECDSA 서명 유효 | ✅ PASS |  |
| A: 배송정보 암호문 1 bit 변조 → GCM 복호화 실패 + 서명 실패 | ✅ PASS |  |
| A: 주문 금액 조작 → AAD 불일치로 복호화 실패 + 서명 실패 | ✅ PASS |  |
| B 접속 시 로그인 화면 없이 진입 (SSO) | ✅ PASS | Keycloak 을 거쳤지만 비밀번호 입력 없음 |
| A·B 가 같은 Keycloak SSO 세션 (sid 동일) | ✅ PASS | sid=BOFYNc7O… |
| B: RS256 ID 토큰 직접 검증 (s^e mod n) | ✅ PASS |  |
| B: Adaptor 7단계 완료 · t 복원 · 기프티콘 코드 복호화 · commitment 일치 | ✅ PASS |  |
| B: 위조된 R 은 PreVerify 에서 거부 · 환불 | ✅ PASS |  |
| A 로그아웃 후 A 는 다시 로그인 요구 | ✅ PASS |  |
| A 로그아웃 후 B 접속 시에도 로그인 요구 (front-channel logout) | ✅ PASS |  |
| B 재로그인 시 새 SSO 세션 (sid 변경) | ✅ PASS |  |
| 새 브라우저 세션은 SSO 쿠키가 없어 로그인 요구 | ✅ PASS |  |
| 새 세션에서 다른 사용자(bob) 로그인 | ✅ PASS |  |
| bob 도 A 로 SSO 진입 | ✅ PASS |  |

## 서비스 B 접속 시 리다이렉트 경로 (SSO)
```
302  http://localhost:5002/
302  http://localhost:5002/login?next=/
302  http://localhost:8080/realms/crypto-sso/protocol/openid-connect/auth?response_type=code&client_id=service-b&redirect_uri=http%3A%2F%2Flocalhost%3A5002%2Fcallback&scope=openid+profile+email&state=j0KmVe8sGMJ51Q6XLKJEqnqdlXz5qS&nonce=XjjFofqRnc9lTWfURdvE&code_challenge=ladPmEUqI2UfxKyu8_-jBxmDd3xKj3wRzekGSE7QhSQ&code_challenge_method=S256
302  http://localhost:5002/callback?state=j0KmVe8sGMJ51Q6XLKJEqnqdlXz5qS&session_state=BOFYNc7OIAEZerCC93xQjir6&iss=http%3A%2F%2Flocalhost%3A8080%2Frealms%2Fcrypto-sso&code=a39b33e8-f561-dad0-ce4c-5b04a9740d32.BOFYNc7OIAEZerCC93xQjir6.0e33af08-6c6b-47be-8ccf-e15b0716dbf2
200  http://localhost:5002/
```