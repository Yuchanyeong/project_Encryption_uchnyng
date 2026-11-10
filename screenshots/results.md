# SSO 검증 결과 (scripts/capture.py 자동 실행)

| 검증 항목 | 결과 | 비고 |
|---|---|---|
| A 접속 시 Keycloak 로그인 화면으로 이동 | ✅ PASS | client_id=service-a |
| A 로그인 성공 (alice), ES256 ID 토큰 직접 검증 | ✅ PASS | sid=sNv_1z9b… |
| A: 본문 변조 시 ECDSA 검증 실패 | ✅ PASS |  |
| B 접속 시 로그인 화면 없이 진입 (SSO) | ✅ PASS | Keycloak 을 거쳤지만 비밀번호 입력 없음 |
| A·B 가 같은 Keycloak SSO 세션 (sid 동일) | ✅ PASS | sid=sNv_1z9b… |
| B: RS256 ID 토큰 직접 검증 (s^e mod n) | ✅ PASS |  |
| B: Adaptor 7단계 완료 · t 복원 · 결과물 복호화 | ✅ PASS |  |
| B: 위조된 R 은 PreVerify 에서 거부 | ✅ PASS |  |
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
302  http://localhost:8080/realms/crypto-sso/protocol/openid-connect/auth?response_type=code&client_id=service-b&redirect_uri=http%3A%2F%2Flocalhost%3A5002%2Fcallback&scope=openid+profile+email&state=SqAcGAMLwfZq7EtOqHE1Yup1jrcFU5&nonce=8MJGFIXkTAYreDZls5bI&code_challenge=XjKa7yp3dhCc6nrVpFdm6guXIFESXB4_EqEwlAK80LA&code_challenge_method=S256
302  http://localhost:5002/callback?state=SqAcGAMLwfZq7EtOqHE1Yup1jrcFU5&session_state=sNv_1z9bsBpLeTvizuZ43D7A&iss=http%3A%2F%2Flocalhost%3A8080%2Frealms%2Fcrypto-sso&code=30fb234e-5e9f-0186-0d60-08e071359d64.sNv_1z9bsBpLeTvizuZ43D7A.5f19f658-ee20-4ec1-a4c1-e5fdc3c35590
200  http://localhost:5002/
```