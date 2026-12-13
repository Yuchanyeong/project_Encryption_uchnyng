# 인수인계 메모 — 암호와 인증 Keycloak SSO 과제 (2026-12-13 기준)

새 계정의 Claude 에게: 이 파일과 README.md 를 먼저 읽고 이어서 작업해 주세요.

## 과제 요구사항 (박기석 교수님, 암호와 인증)
- Keycloak 으로 웹 서비스 A, B 에 SSO 적용
- A 로그인 후 B 에 추가 로그인 없이 접속되는지, 로그아웃 / 새 브라우저 세션에서는 다시 인증이 필요한지 확인
- SSO 동작 원리 설명, PPT 10~20장 제출, 마지막 슬라이드에 GitHub URL
- 가점 1: YouTube 발표 영상 / 가점 2: 암호 기술을 적용한 서비스

## 현재 구현 (모두 이 폴더에 있음)
- Keycloak 26.8.2, realm `crypto-sso`, 클라이언트 `service-a`(ID 토큰 ES256), `service-b`(RS256)
  - OIDC Authorization Code + state + PKCE, RP-initiated logout + front-channel logout
  - 계정: alice / alice1234, bob / bob1234, 관리자 admin / admin
  - 설정 스크립트: `scripts/setup_keycloak.py` (결과 `keycloak/realm-export.json`)
- 서비스 A `:5001` 전자제품 쇼핑몰 (`service_a/`)
  - 배송정보를 ECDH + AES-256-GCM 으로 암호화 → 판매자만 복호화 (쿠팡 2025 유출 사례가 동기)
  - 주문서에 ECDSA 서명 (encrypt-then-sign), 변조 시연 기능
- 서비스 B `:5002` 디지털 중고거래 안전결제 (`service_b/`)
  - 상품: 기프티콘, 콘서트 모바일 티켓, 게임 아이템 거래 코드
  - ECDSA Adaptor Signature + Escrow 로 "돈이 나가는 순간 코드도 열림"(원자성), SHA-256 commitment 로 바꿔치기 방지
  - 공격 시연: 판매자 cheat, 구매자 위조 R
- A 와 B 는 서로 API 연결 없음. 로그인만 Keycloak 으로 공유
- 암호 연산(타원곡선, ECDH, ECDSA, Adaptor)은 `common/` 에 직접 구현. 테스트 `tests/` 16개 통과
- 실행: `scripts/run_all.sh` (Keycloak + A + B), 중지 `scripts/stop_all.sh`
- 자동 검증 + 캡처: `scripts/capture.py` → `screenshots/` (16/16 PASS)

## 발표 자료
- `presentation/암호학_SSO과제_202102279_유찬영.pptx` (+ .pdf), 17장, INU 스타일
- 생성기: `scripts/build_ppt.py` (python-pptx, 템플릿 `presentation/assets/template_inu.pptx`)
  - 3번 슬라이드의 뉴스 캡처 2장은 사용자가 직접 넣은 것 → `presentation/assets/news_13.png`, `news_14.png` 로 빌더에 포함됨
  - 다시 빌드하면 PPT 를 직접 손본 내용은 사라지므로, 손으로 고친 것이 있으면 먼저 빌더에 옮길 것
- `… - 복구됨.pptx` 는 이전 사본(지워도 됨)
- 슬라이드 순서: 표지 / 목차 / 1 기획 배경 / 2 시스템 구성도 / 3 구현 환경·코드 구조 / 4 Keycloak 설정 /
  5 서비스 A, 5-1 ECDH, 5-2 ECDSA / 6 서비스 B, 6-1 Adaptor, 6-2 결과 / 7 A 로그인 / 8 SSO 로 B 연결 /
  9 로그아웃·재접속 / 10 SSO 동작 원리 / 실습 소감·마무리
- 용어 규칙: 웹 인증 교재는 이름으로 인용("SSO 교재", "OAuth 2.0 교재 p.35", "Session 교재 p.12"), "N강" 은 암호학 강의

## 기획 배경 근거 뉴스
- 쿠팡(2025-12): 3370만 명, 이름·전화번호·배송지 주소록·공동현관 출입번호 유출, 개인정보위 과징금 4000억 원+
- 중고거래 사기(한국경제 2025-09): 2024년 신고 10만539건, 피해 3340억 원, 주 수법 선입금 먹튀. 피해 품목 1위 공연 티켓·상품권. 기프티콘 바코드 복원·재판매 사기(문화일보)

## 2026-12-13 PPT 표기 정리 (사용자 요청)
- 슬라이드 글자에서 "N강 p.N" 같은 강의 출처 표기와 "교재" 언급을 뺐다. 출처는 발표자 노트(대본)에만 둔다
- "보여주는 기능" → "소개 기능"
- 수식은 PowerPoint 수식 개체로 넣는다: `scripts/pptx_math.py` 의 `eq(...)` (작은 LaTeX 문법). 수식을 모르는 프로그램(LibreOffice PDF 등)에는 같은 수식 그림이 대신 보인다
  문장 속 변수는 `var("d_U")` (기울임 + 아래첨자)
- 서비스 A·B 화면에서도 강·쪽 표시, "근거" 열, "교재" 문구를 지웠고(A 메뉴 "교재 예제" → "수치 예제"), 캡처(16/16 통과)·시연 영상을 다시 만들었다. 코드 주석의 강 표기는 그대로

## 최종본 (2026-12-13 18:57)
- **`presentation/암호학_SSO과제_202102279_유찬영.pptx` 가 최종본** (사용자가 PowerPoint 에서 직접 고친 판: 3쪽 목표 문장, 17쪽 실습 소감, 마무리 띠 삭제, 1·3쪽 노트). PDF 도 이 파일로 다시 만듦
- `scripts/build_ppt.py` 에도 같은 문구를 옮겨 두었지만, 최종본은 다시 빌드하지 말고 PowerPoint 파일을 그대로 쓴다
- PowerPoint 가 빌더 출력 파일을 열 때 "복구" 처리를 하면 `… - 복구됨.pptx` 사본으로 저장된다. 손으로 고친 내용이 그 사본에 들어가지 않았는지 확인할 것 (현재 복구됨 사본 = 최종본과 동일, 지워도 됨)

## 남은 일
1. ~~슬라이드 7·8·9 시연 영상~~ **완료 (2026-12-13)** — 사용자가 보고 나레이션을 입힐 차례
   - `videos/07_a_login.mp4`(33초) · `08_b_sso.mp4`(32초) · `09_logout.mp4`(35초), 1920x1080 / 30fps, 소리 없음
   - 화면 구성: 위 주소창(현재 URL, 새 브라우저 세션이면 어두운 시크릿 창) / 실제 화면 + 커서 · 클릭 링 · 강조 박스 · 오른쪽 "이동 경로(HTTP 응답)" 패널 / 아래 자막 띠
   - 다시 만들기: `scripts/run_all.sh` → `python scripts/record_videos.py`(녹화, 약 2분) → `python scripts/render_videos.py`(합성, 약 1분) → `python scripts/build_ppt.py`
     - 녹화 화면 1600x745 CSS px → 영상에서 1.2배(1920x894). 자막 문구는 `record_videos.py` 의 `r.cap(...)` 에서 고친다
     - 포스터 프레임: `videos/posters/*.png` (`render_videos.py` 의 `POSTER_CAPTION`)
   - PPT 7·8·9 슬라이드: 왼쪽 영상(클릭하면 재생) + 오른쪽 요약. 기존 스크린샷은 영상으로 대체
   - 녹화 원본 프레임 `videos/raw/` 는 .gitignore 에 추가 (mp4 만 올림)
2. 8번 슬라이드 제목("8. SSO 로 서비스 B 연결 (추가 로그인 없음)")을 목차의 "서비스 B 연결 동작" 과 맞출지 결정
3. GitHub: https://github.com/Yuchanyeong/project_Encryption_uchnyng (마지막 슬라이드에 URL 넣음). 첫 push 대기 중
4. YouTube 발표 영상 링크 (가점 1)
5. 실습 소감 문구 사용자 수정, 표지 날짜 확인 (현재 2026-12-15)
