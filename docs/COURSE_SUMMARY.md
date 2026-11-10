# 암호학 강의 정리 + Keycloak SSO 과제 레퍼런스

> 이 문서는 프로젝트 작업 내내 기준으로 삼는 참고 문서입니다.
> 강의: Cryptography, 인천대학교 컴퓨터공학부 박기석 교수. 원본은 `docs/*.pdf`(1·2강은 열기 비밀번호가 걸려 있음, 저장소에는 포함하지 않음).
> 표기: 【슬라이드】는 슬라이드에 적힌 내용, 【보충】은 정리하면서 덧붙인 설명·검산입니다. `p.N`은 해당 PDF의 페이지 번호입니다.

## 목차
- [Part A. 과제](#part-a-과제)
- [Part B. 프로젝트 결정 사항](#part-b-프로젝트-결정-사항)
- [Part C. 강의 정리](#part-c-강의-정리)
  - 1강 Number Theory · 2강 Applied Number Theory · 3강 Hash Function and Digital Signature · 4강 Finite Field
  - 5강 Elliptic Curve Cryptography · 6강 Applied Elliptic Curve · 7강 Adaptor Signature · 8강 Bilinear Pairing
- [Part D. 과제와 강의의 연결](#part-d-과제와-강의의-연결)

---

## Part A. 과제

### 1. 과제 목표
Keycloak을 이용하여 두 개의 웹 서비스에 SSO(Single Sign-On)를 적용하고, 실제 동작을 확인한다.

### 2. 수행 내용
**① 웹 서비스 구현**
- 웹 서비스 A, B를 각각 구현한다. (생성형 AI를 활용하여 개발해도 무방하지만, 서비스 기능에 대해 충분히 설명되어야 함)
- Keycloak을 이용하여 두 서비스의 인증 기능을 구현한다.

**② SSO 동작 검증**
- 서비스 A에 로그인한 후 서비스 B에 접근했을 때 추가 로그인 없이 접속되는지 확인한다.
- 로그아웃하거나 새로운 브라우저 세션에서 접근했을 때 인증이 필요한지 확인한다.
- 테스트 결과를 화면 캡처와 함께 정리한다.

**③ 동작 원리 정리**
- Keycloak을 이용하여 SSO가 동작하는 원리를 간단히 설명한다.

### 3. 제출 방법
PPT 10~20장 내외로 제출. 최소 PPT 구성 권장:
1. 시스템 구성도 (Keycloak, 서비스 A, 서비스 B)
2. 구현 환경 및 Keycloak 설정
3. 웹 서비스 A, B 구현 화면
4. 서비스 A 로그인 동작 확인
5. 서비스 B SSO 동작 확인
6. 로그아웃 또는 재접속 테스트 결과
7. SSO 동작 원리 및 실습 소감

- ※ (가점사항 #1) 발표영상 제작하여 YouTube 링크를 발표자료에 포함하는 경우
- ※ (가점사항 #2) 암호학 기술이 적용된 서비스를 개발하는 경우
- ※ 각 동작 검증에는 실행 화면을 캡처하여 포함할 것.
- ※ 마지막 슬라이드에 소스코드 GitHub 주소 또는 프로젝트 공유 링크를 기재할 것.
- ※ 해당 프로젝트는 과제점수(10점)에 반영됩니다.

### 4. 체크리스트
- [x] 서비스 A, B 구현 + 기능 설명 (`service_a/`, `service_b/`, README)
- [x] Keycloak 인증 연동 (A, B)
- [x] A 로그인 → B 무로그인 접속 캡처 (`screenshots/08_b_home_sso.png`, 리다이렉트 경로 기록)
- [x] 로그아웃 후 재인증 요구 캡처 (`screenshots/18~20`)
- [x] 새 브라우저 세션에서 인증 요구 캡처 (`screenshots/21~22`)
- [x] SSO 동작 원리 설명 (PPT 13~14장, README)
- [x] PPT 10~20장: `presentation/암호학_SSO과제_202102279_유찬영.pptx` (19장, `scripts/build_ppt.py`로 생성)
- [ ] 마지막 슬라이드에 GitHub 주소 → 저장소 생성 후 `build_ppt.py`의 19번 슬라이드 수정 (현재 자리만 비워 둠)
- [x] 가점 #2: 암호학 기술 적용 서비스 (ECDSA 게시판, Adaptor 마켓, ID 토큰 직접 재검증)
- [ ] 가점 #1: 발표영상 YouTube 링크 (보류, PPT에 자리만 있음. 발표자 노트를 대본으로 활용 가능)
- [ ] 실습 소감(18장)은 초안 → 본인 경험으로 수정

---

## Part B. 프로젝트 결정 사항

| 항목 | 결정 |
|---|---|
| Keycloak | 26.8.2, Docker 없이 `keycloak-server/bin/kc.sh start-dev --http-port 8080`, `JAVA_HOME`=Temurin 17 (동작 확인됨) |
| 관리자 | `admin` / `admin` (로컬 실습 전용) |
| Realm | `crypto-sso` |
| 사용자 | `alice` / `alice1234`, `bob` / `bob1234` |
| Client | `service-a` (http://localhost:5001, 시크릿 `service-a-secret`, 토큰 서명 **ES256**), `service-b` (http://localhost:5002, 시크릿 `service-b-secret`, 토큰 서명 **RS256**) |
| 인증 흐름 | OIDC Authorization Code Flow + PKCE(S256), confidential client |
| 로그아웃 | RP-Initiated Logout + Front-channel Logout (`/frontchannel-logout`, sid 필수) |
| 서비스 스택 | Python 3.9 + Flask 3.1 + Authlib 1.6 (`.venv`) |
| 세션 쿠키 | `a_session`, `b_session`로 분리 (localhost는 포트가 달라도 쿠키를 공유하므로) |
| 서비스 A | ECDSA(secp256k1) 서명 게시판: 6강 ECDSA를 직접 구현 |
| 서비스 B | ECDSA Adaptor Signature 공정 교환 마켓: 7강 시나리오 구현 |
| 설정 재현 | `scripts/setup_keycloak.py` (Admin REST API, 반복 실행 안전) → `keycloak/realm-export.json` |
| 캡처 | Playwright(`channel="chrome"`)로 시나리오 자동 실행 → `screenshots/` |

---

## Part C. 강의 정리

### 1강. Number Theory (49쪽)

**구성**
| 페이지 | 내용 |
|---|---|
| 1–2 | 표지, Goal |
| 3–7 | Divisibility and Division Algorithm |
| 8–15 | Euclidean Algorithm (p.9 백준 "최대공약수와 최소공배수" 문제 캡처) |
| 16–29 | Modular Arithmetic, Euclidean Revisited, Extended Euclidean (p.16 Algorithm 3.4 의사코드) |
| 30–34 | Prime Numbers, 소인수분해 |
| 35–39 | Fermat's and Euler's Theorems, totient |
| 40–49 | Discrete Logarithms, primitive root, mod 19 dlog 표 |

**Divisibility (p.4–7)**
- b|a: a = mb인 정수 m이 존재 (b ≠ 0). 성질: a|1 ⇒ a = ±1, a|b·b|a ⇒ a = ±b, a|b·b|c ⇒ a|c, **b|g·b|h ⇒ b|(mg + nh)** (강조).
- Division algorithm: **a = qn + r, 0 ≤ r < n, q = ⌊a/n⌋**. 예: 11 = 1·7 + 4, −11 = (−2)·7 + 3 (음수도 r ≥ 0).

**GCD와 Euclidean Algorithm (p.8–15, 25–26)**
- gcd(a,b) = max[k : k|a and k|b], gcd(a,b) = gcd(|a|,|b|), gcd(a,0) = |a|. gcd = 1이면 **relatively prime**.
- d = gcd(a,b)이면 d|r₁ (a = q₁b + r₁) ⇒ gcd(a,b) = gcd(b, r₁). 반복하면 마지막 0이 아닌 나머지 r_n이 gcd.
- **gcd(a,b) = gcd(b, a mod b)**, 재귀: `Euclid(a,b): if b=0 return a; else return Euclid(b, a mod b)`.
- 예: gcd(78,66) = 6, gcd(710,310) = 10, gcd(1160718174, 316258250) = 1078.

**Modular Arithmetic (p.17–24)**
- a = ⌊a/n⌋·n + (a mod n). 11 mod 7 = 4, −11 mod 7 = 3.
- a ≡ b (mod n) ⇔ (a mod n) = (b mod n) ⇔ n|(a − b).
- [(a mod n) ∘ (b mod n)] mod n = (a ∘ b) mod n (∘ = +, −, ×).
- Z_n = {0, …, n−1}: 교환·결합·분배, 항등원, 덧셈 역원.
- mod 8 곱셈 역원: 1, 3, 5, 7만 존재(각자 자기 자신). 0, 2, 4, 6은 없음.
- ★ **(a × b) ≡ (a × c) (mod n) ⇒ b ≡ c는 a와 n이 서로소일 때만 성립**. 반례: 6·3 ≡ 6·7 ≡ 2 (mod 8)이지만 3 ≢ 7. a=6은 Z₈을 many-to-one으로 매핑, a=5는 순열.

**Extended Euclidean (p.16, 27–29)**
- **ax + by = d = gcd(a,b)**인 x, y (부호가 반대). ax + by의 최소 양수값이 gcd.
- r_i = ax_i + by_i 유지: **x_i = x_{i−2} − q_i x_{i−1}, y_i = y_{i−2} − q_i y_{i−1}**. 초기값 (r₋₁, x₋₁, y₋₁) = (a, 1, 0), (r₀, x₀, y₀) = (b, 0, 1).
- 【보충】 42, 30 → 6 = (−2)·42 + 3·30. RSA의 d = e⁻¹ mod φ(n) 계산에 사용.

**Primes (p.30–34)**
- 소수: 약수가 ±1, ±p뿐. 소인수분해의 유일성 a = ∏ p^{a_p}.
- k = ab ⇒ k_p = a_p + b_p, a|b ⇒ a_p ≤ b_p, **gcd ⇒ k_p = min(a_p, b_p)** (예: gcd(18,300) = 6).

**Fermat / Euler (p.36–39)**
- **Fermat**: p 소수, p ∤ a ⇒ **a^{p−1} ≡ 1 (mod p)**. 다른 형태 a^p ≡ a (mod p). 예: 7¹⁸ ≡ 1 (mod 19).
- **φ(n)**: n보다 작고 n과 서로소인 양의 정수 개수. φ(1) = 1, **φ(p) = p − 1**, **φ(pq) = (p−1)(q−1)**. 예: φ(35) = 24, φ(21) = 12.
- **Euler**: gcd(a,n) = 1 ⇒ **a^{φ(n)} ≡ 1 (mod n)**. 예: 3⁴ ≡ 1 (mod 10), 2¹⁰ ≡ 1 (mod 11). 다른 형태 a^{φ(n)+1} ≡ a (mod n) 【보충: n이 square-free일 때, 예 RSA의 n = pq】.

**Discrete Logarithm (p.40–49)**
- 서로소 a, n에 대해 a^m ≡ 1인 최소 m이 주기(order). 7의 거듭제곱 mod 19: 7, 11, 1 (주기 3).
- mod 19의 모든 수열 길이는 φ(19) = 18의 약수. 길이 18인 밑이 **primitive root: 2, 3, 10, 13, 14, 15**.
- primitive root a에 대해 **b ≡ a^i (mod p)인 유일한 i** = **dlog_{a,p}(b)**. dlog(1) = 0, dlog(a) = 1.
- p.48: a가 primitive root일 때만 유일한 이산로그 존재. **i를 계산하기는 매우 어렵다**.
- p.47 연습문제: "a는 9의 원시근이다. dlog_{a,9}(8) 계산하시오." 【보충】 원시근 2, 5 모두 답 3.

**시험 포인트 (추정)**: 유클리드/확장 유클리드 표 채우기, ★ 서로소 조건, φ(n) 계산, Fermat·Euler 계산, primitive root 판정, dlog 연습문제.

### 2강. Applied Number Theory: Diffie-Hellman and RSA (33쪽)

**구성**
| 페이지 | 내용 |
|---|---|
| 1–6 | 보안의 4요소(Confidentiality, Integrity, Availability, Authenticity), 대칭 암호 모델, Eavesdropping |
| 7–17 | Diffie-Hellman Key Exchange, 예제, Man-in-the-Middle Attack |
| 18–25 | Public-Key Cryptosystems: Confidentiality, Authentication, Combining, Applications, Requirements |
| 26–33 | RSA: Description, 알고리즘, 예제, 다중 블록, Security / Factoring |

【주의】 CRT, ElGamal, 소수판정, OAEP/PSS 패딩은 1·2강에 없음. 인증서는 p.17에 이름만 등장.

**대칭 암호 (p.3–6, 12)**: Y = E(K, X), X = D(K, Y). 키 K를 secure channel로 공유해야 하는 문제(p.12 빨간 원)가 DH의 동기.

**Diffie-Hellman (p.7–14)**
- 공개: 소수 **q**, q의 primitive root **α** (α < q).
- Alice: X_A < q, **Y_A = α^{X_A} mod q**. Bob: X_B < q, **Y_B = α^{X_B} mod q**. Y는 공개, "Keep the X value private".
- **K = (Y_B)^{X_A} mod q = α^{X_A X_B} mod q = (Y_A)^{X_B} mod q**
- 예 (p.14): q = 353, α = 3, X_A = 97, X_B = 233 → Y_A = 40, Y_B = 248, **K = 160**. 공격자는 3^a mod 353 = 40을 풀어야 함(이산로그).

**Man-in-the-Middle (p.15–17)**: Darth가 Y_D1, Y_D2로 끼어들어 Alice와 K2, Bob과 K1을 공유 → 도청·변조 가능. **해결책: "the use of digital signatures and public-key certificates"**. 【보충】 기본 DH에는 상대 인증이 없음.

**Public-Key Cryptosystems (p.18–25)**
- 암호화 키 ≠ 복호화 키, 공개키로 개인키를 구하기 불가, 한쪽으로 암호화하면 다른 쪽으로 복호화.
- 기밀성: Y = E[PU_b, X], X = D[PR_b, Y].
- **Authentication (p.22)**: Y = E[PR_a, X], X = D[PU_a, Y] → 암호화된 메시지가 **digital signature** 역할. "safe from alteration but **not from eavesdropping**".
- 기밀성 + 인증 (p.23): **Z = E(PU_b, E(PR_a, X))**, X = D(PU_a, D(PR_b, Z)).
- Applications (p.24): Encryption/Decryption, **Digital signature**(메시지 또는 메시지에서 유도한 작은 블록에 적용), Key exchange(session key).
- Requirements (p.25): 키 생성·암호화·복호화는 쉬움, PU로 PR을 구하거나 (PU, C)로 M을 구하기는 불가, 두 키는 어느 순서로든 적용 가능.

**RSA (p.26–33)**
- **C = M^e mod n, M = C^d mod n = M^{ed} mod n**. **PU = {e, n}, PR = {d, n}**.
- **ed ≡ 1 (mod φ(n))**, d ≡ e⁻¹ (mod φ(n)).
| 파라미터 | 구분 |
|---|---|
| p, q | private, chosen |
| n = pq | public, calculated |
| e: gcd(φ(n), e) = 1, 1 < e < φ(n) | public, chosen |
| d ≡ e⁻¹ (mod φ(n)) | private, calculated |
- KeyGen: p, q 선택 → n = pq → φ(n) = (p−1)(q−1) → e 선택 → d 계산. 암호화 C = M^e mod n (M < n), 복호화 M = C^d mod n. 【슬라이드 오류】 p.29 "Decryption … with Alice's Public Key"는 Private Key가 맞음.
- **예 (p.30–31)**: p=17, q=11, n=187, φ=160, e=7, **d=23** (7·23 = 161). M=88 → **C = 88⁷ mod 187 = 11**, C=11 → **11²³ mod 187 = 88** (88² ≡ 77, 88⁴ ≡ 132 / 11² = 121, 11⁴ ≡ 55, 11⁸ ≡ 33, 반복 제곱).
- 다중 블록 (p.32): 2^i < n ≤ 2^{i+1}. p=73, q=151, n=11023, e=11, d=5891, "How_are_you?" → 블록 3314, 2262, 0017, 0462, 2414, 2066.
- **안전성 (p.33)**: n의 소인수분해가 어려움. 공격: ① n을 소인수분해 ② φ(n)을 직접 구함 ③ d를 직접 구함. RSA Factorization 진행표: 512 bit(1999), 768 bit(2009) 분해됨.

**시험 포인트 (추정)**: DH 수치 예제, RSA 키 생성·암복호화 손계산, p.28 public/private·chosen/calculated 표, MITM 7단계, 서명이 도청을 막지 못하는 이유.

### 3강. Applied RSA: Hash Functions and Digital Signatures (38쪽)

**구성**
| 페이지 | 내용 |
|---|---|
| 1–2 | 표지, Cryptographic Hash Function 정의 |
| 3–7 | 해시 응용: Message Authentication (a)–(d), Digital Signature (a)(b) |
| 8–13 | Hash Function Requirements: Pre-image/Collision 정의, 요구사항 표, brute-force, birthday |
| 14–27 | SHA: 파라미터 표, SHA-512 구조·패딩·IV·라운드 함수·메시지 스케줄·의사코드 |
| 28–29 | Digital Signature Process, 서명 종류 |
| 30–35 | Schnorr Digital Signature (수치 예제) |
| 36–38 | NIST DSA |

**해시 정의 (p.2, 9)**
- h = H(M): 가변 길이 M → 고정 길이 h. 주목적은 **data integrity**.
- 계산적으로 불가능해야 할 것: (a) 주어진 해시값의 원상 찾기 → **one-way**, (b) 같은 해시값의 두 데이터 찾기 → **collision-free**.
- Pre-image: h = H(x)이면 x는 h의 preimage (H는 many-to-one). Collision: x ≠ y, H(x) = H(y).
- 해시 n bit, 메시지 b bit (b > n)이면 **해시값 하나당 preimage가 2^(b−n)개**.

**요구사항 표 (p.10, 12)**
| # | Requirement | Description |
|---|---|---|
| 1 | Variable input size | 임의 크기 입력 |
| 2 | Fixed output size | 고정 길이 출력 |
| 3 | Efficiency | H(x) 계산이 쉬움 |
| 4 | Preimage resistant (one-way) | h에 대해 H(y) = h인 y를 찾기 불가 |
| 5 | Second preimage resistant (weak collision resistant) | x에 대해 y ≠ x, H(y) = H(x)인 y를 찾기 불가 |
| 6 | Collision resistant (strong collision resistant) | H(x) = H(y)인 임의의 쌍 (x ≠ y)을 찾기 불가 |
| 7 | Pseudorandomness | 출력이 의사난수 테스트 통과 |
- **Weak hash function**: 1–5번 만족. **Strong hash function**: 6번까지 만족.

**공격 (p.11, 13, 15)**
- Preimage / second preimage brute-force: m-bit 해시에 **2^m**.
- Collision: **Birthday paradox**, [0, N−1]에서 약 √N번 뽑으면 중복 확률 > 0.5 ⇒ **2^(m/2)**.
- SHA-512: second preimage O(2^512), collision O(2^256) (p.15 한국어 주석).
- p.4 MITM: 키 없이 data‖H(data)만 보내면 Darth가 data′‖H(data′)로 바꿔치기 가능.

**Message Authentication / Digital Signature (p.4–7)**
| 방식 | 전송 | 기밀성 | 키 |
|---|---|---|---|
| (a) p.5 | E(K, [M ‖ H(M)]) | O | 대칭키 K |
| (b) p.5 | M ‖ E(K, H(M)) | X (부담 감소) | 대칭키 K |
| (c) p.6 | M ‖ H(M ‖ S) | X (암호화 없음) | 공유 비밀 S |
| (d) p.6 | E(K, [M ‖ H(M ‖ S)]) | O | K, S |
| 서명 (a) p.7 | M ‖ E(PR_a, H(M)) | X | PR_a / PU_a |
| 서명 (b) p.7 | E(K, [M ‖ E(PR_a, H(M))]) | O | PR_a, PU_a, K |
- Digital Signature (p.7): 해시값을 개인키로 암호화. "Only the sender could have produced the encrypted hash code." 공개키를 아는 누구나 검증 가능.
- p.28 흐름: Bob: M → H → h → 서명 생성(Bob 개인키) → M ‖ S. Alice: M → H → h, (h, S, Bob 공개키) → 검증 → valid / not valid.
- p.29 서명 종류: **RSA**, Elgamal, **Schnorr**, DSA (NIST), **ECDSA**(빨간색).

**SHA (p.14–27)**
| Algorithm | Message Size | Block | Word | Digest |
|---|---|---|---|---|
| SHA-1 | < 2^64 | 512 | 32 | 160 |
| SHA-256 | < 2^64 | 512 | 32 | 256 |
| SHA-384 | < 2^128 | 1024 | 64 | 384 |
| **SHA-512** | **< 2^128** | **1024** | **64** | **512** |
- SHA-3: Keccak 기반 (SHA-3-256, SHA-3-512).
- **SHA-512 구조**: 메시지 + padding + 128-bit 길이 → N×1024 bits. IV = H_0, H_i = H_{i−1} + F(M_i, H_{i−1}) (word별 mod 2^64), 결과 H_N. 【보충】 Merkle–Damgård 구조.
  - Step 1 padding: 길이 ≡ **896 (mod 1024)**, 항상 추가하므로 **1–1024 bit**, "1" 뒤에 0.
  - Step 2: 원래 메시지 길이를 128-bit unsigned 정수로 덧붙임.
  - Step 3 IV: 64-bit 레지스터 8개 a–h. a = 6A09E667F3BCC908, b = BB67AE8584CAA73B, c = 3C6EF372FE94F82B, d = A54FF53A5F1D36F1, e = 510E527FADE682D1, f = 9B05688C2B3E6C1F, g = 1F83D9ABFB41BD6B, h = 5BE0CD19137E2179.
  - Step 4: 블록마다 80 rounds, 라운드마다 W_t와 K_t 사용. K_t = 처음 80개 소수의 세제곱근 소수부 앞 64비트 ("randomized" 상수).
  - Step 5: H_i = SUM_64(H_{i−1}, abcdefgh_i), MD = H_N.
- **라운드 함수 (p.24–25)**
  - T1 = h + Ch(e,f,g) + Σ1(e) + W_t + K_t, T2 = Σ0(a) + Maj(a,b,c)
  - h = g; g = f; f = e; **e = d + T1**; d = c; c = b; b = a; **a = T1 + T2**
  - Ch(e,f,g) = (e AND f) ⊕ (NOT e AND g), Maj(a,b,c) = (a AND b) ⊕ (a AND c) ⊕ (b AND c)
  - Σ0(a) = ROTR^28 ⊕ ROTR^34 ⊕ ROTR^39, Σ1(e) = ROTR^14 ⊕ ROTR^18 ⊕ ROTR^41
  - 출력 8워드 중 6개(b,c,d,f,g,h)는 permutation, 2개(a,e)만 substitution.
- **Message schedule (p.26)**: W_0..W_15 = 블록의 64-bit 워드. t > 15: **W_t = σ1(W_{t−2}) + W_{t−7} + σ0(W_{t−15}) + W_{t−16}**, σ0 = ROTR^1 ⊕ ROTR^8 ⊕ SHR^7, σ1 = ROTR^19 ⊕ ROTR^61 ⊕ SHR^6.
- 【슬라이드 오류】 p.24 "512-bit input block" → 1024-bit. p.26 SHR은 right shift. p.27 H_{i,j} 식이 모두 a로 적혀 있음 (b, c, …, h가 맞음).

**Schnorr Digital Signature (p.30–35)**
- **KeyGen (p.31)**
  1. 소수 p, q (q는 p − 1의 소인수)
  2. a^q ≡ 1 (mod p)인 a. (a, p, q)는 global public key.
  3. private key s: 0 < s < q
  4. **public key v = a^(−s) mod p**
- **Sign (p.33)**
  1. r 랜덤 (0 < r < q), **x = a^r mod p** (메시지와 무관한 preprocessing)
  2. **e = H(M ‖ x)**
  3. **y = (r + se) mod q**, 서명 = (e, y)
- **Verify (p.35)**: **x′ = a^y v^e mod p**, **e = H(M ‖ x′)** 확인.
  - 정확성: x′ ≡ a^y a^(−se) ≡ a^(y−se) ≡ a^r ≡ x (mod p).
  - "Prover가 개인키 s를 알고 있음을 s에 관한 정보 전달 없이 증명한 것"
- **수치 예제 (p.32–35)**: p=101, q=5, a=95, s=4 → v = (95^4)^(−1) = 84^(−1) mod 101 = **95**. r=2 → x=36, e=522 (예시값), y = (2 + 4·522) mod 5 = **0** → 서명 (522, 0). 검증 x′ = 95^0 · 95^522 = 95^2 = 36 = x ✓.

**NIST DSA (p.36–38)**
- Global: 소수 p (2^(L−1) < p < 2^L, 512 ≤ L ≤ 1024, 64의 배수), q는 p − 1의 소인수 (N비트), g = h^((p−1)/q) mod p > 1.
- 키: private x (0 < x < q), public **y = g^x mod p**, per-message k (0 < k < q).
- **Sign**: **r = (g^k mod p) mod q**, **s = [k⁻¹(H(M) + xr)] mod q**
- **Verify**: w = (s′)⁻¹ mod q, u1 = [H(M′)w] mod q, u2 = (r′)w mod q, **v = [(g^u1 y^u2) mod p] mod q**, v = r′이면 통과.
- "r does not depend on the message at all." "It is infeasible for an opponent to recover k from r or to recover x from s."

**시험 포인트 (추정)**: Schnorr 수치 계산, 방식 (a)–(d)의 기밀성 여부, SHA-512 패딩 길이 계산, 2^512 vs 2^256, weak/strong hash 정의.

### 4강. Finite Fields (39쪽)

**구성**
| 페이지 | 내용 |
|---|---|
| 1–6 | Goal, Groups / Rings / Fields 공리 |
| 7–13 | GF(p): 정의, GF(2)·GF(7)·Z_8 예, Summary |
| 14–22 | Polynomial Arithmetic (보통 / Z_p 계수 / GF(p^n)), division algorithm, irreducible, GCD |
| 23–34 | GF(2^n): Z_8의 문제, 다항식 기반 GF(2^3), AES GF(2^8), 확장 유클리드 역원, XOR/xtime |
| 35–39 | Generator 표현 |

**대수 구조 (p.3–6)**
- **Group {G, ·}**: (A1) Closure (A2) Associative (A3) Identity (A4) Inverse. +(A5) Commutative → **abelian group**. 원소가 유한하면 finite group, order = 원소 수.
- **Ring {R, +, ×}**: 덧셈에 대해 abelian group(A1–A5) + (M1) 곱셈 닫힘 (M2) 곱셈 결합 (M3) 분배. +(M4) 곱셈 교환 → commutative ring. +(M5) 곱셈 항등원, (M6) No zero divisors → integral domain.
- **Field {F, +, ×}**: integral domain + **(M7) 0이 아닌 a에 곱셈 역원 a⁻¹ 존재**. "A field is a set of elements in which we can do addition, subtraction, multiplication, and division without leaving the set."
- 유한체의 order는 소수의 거듭제곱 **p^n**, GF(p^n) (Galois field). n = 1: GF(p) **prime field**, n > 1: **extension field**.

**GF(p) (p.9–13)**
- Z_p = {0, …, p−1}, 연산 mod p. p가 소수이면 0이 아닌 모든 원소가 p와 서로소 ⇒ 곱셈 역원 존재.
- GF(2): + = XOR, × = AND. GF(7) 역원: 1→1, 2→4, 3→5, 4→2, 5→3, 6→6.
- Z_8 (슬라이드 제목은 "GF(8)"): 역원이 1, 3, 5, 7에만 있어 field가 아님.

**다항식 연산 (p.14–22)**
- 세 가지: ① ordinary ② 계수 mod p ③ GF(p^n) (계수 mod p, 다항식 mod m(x)).
- "The set of all integers is not a field and does not support polynomial division." Z_7에서 5/3 = 5·3⁻¹ = 5·5 mod 7 = 4, (5x²)/(3x) = 4x.
- Division algorithm: **f(x) = q(x)g(x) + r(x)**, deg q = n − m, deg r ≤ m − 1.
- GF(2) 예 (p.20): f = x^7+x^5+x^4+x^3+x+1, g = x^3+x+1 → f+g = x^7+x^5+x^4, f×g = x^10+x^4+x^2+1, f÷g = x^4+1 (나머지 0).
- **Irreducible = prime polynomial** (p.21). x^4+1 = (x+1)(x^3+x^2+x+1)은 reducible, x^3+x+1은 irreducible.
- GCD (p.22): a = x^6+…+x+1, b = x^4+x^2+x+1 → gcd = **x^3+x^2+1**.

**GF(2^n) (p.24–34)**
- Z_{2^n} (mod 2^n)은 2^n이 소수가 아니라서 field가 아님. ★ Z_8 곱셈표: 1–7의 등장 횟수가 4, 8, 4, 12, 4, 8, 4로 불균등.
- ★ GF(2^3) (다항식 방식): 1–7이 각 **7번씩** 균등. 역원 1→1, 2→5, 3→6, 4→7, 5→2, 6→3, 7→4. −w = w.
- 원소: 차수 n−1 이하의 다항식(계수 ∈ {0,1}), 총 2^n개. 계수는 mod 2, 곱셈 결과는 차수 n인 **irreducible m(x)**로 나눈 나머지.
- **AES 예 (p.29)**: m(x) = **x^8 + x^4 + x^3 + x + 1**. f = x^6+x^4+x^2+x+1, g = x^7+x+1 → f+g = x^7+x^6+x^4+x^2, f×g mod m = **x^7+x^6+1**.
- **계산 (p.32–34)**: 덧셈 = **bitwise XOR**. x^8 mod m(x) = x^4+x^3+x+1. x를 곱하면 1bit left shift, b_7 = 1이면 ⊕ **00011011**. 예: (01010111)×(10000011) = **11000001**.
- **확장 유클리드 역원 (p.31)**: (x^7+x+1)⁻¹ mod (x^8+x^4+x^3+x+1). q1 = x, q2 = x^3+x^2+1, q3 = x^3+x^2+x, r3 = 1 → **w3 = x^7**. 【보충】 r_i = r_{i−2} − q_i r_{i−1}, w_i = w_{i−2} − q_i w_{i−1} (GF(2)에서 − = +).

**Generator (p.35–39)**
- q개 원소 유한체의 generator g: g의 q−1개 거듭제곱이 0이 아닌 모든 원소를 생성. m(x)의 근 g가 generator.
- GF(2^3), m(x) = x^3+x+1: g^3 = g+1, g^4 = g^2+g, g^5 = g^2+g+1, g^6 = g^2+1, g^7 = 1. **g^k = g^(k mod 7)**.
| Power | Poly | Binary |
|---|---|---|
| g^0 | 1 | 001 |
| g^1 | g | 010 |
| g^2 | g^2 | 100 |
| g^3 | g+1 | 011 |
| g^4 | g^2+g | 110 |
| g^5 | g^2+g+1 | 111 |
| g^6 | g^2+1 | 101 |
- "Why G?": g^4 × g^6 = g^(10 mod 7) = g^3 = g+1 (다항식 나눗셈 결과와 같음). 【슬라이드 오류】 p.38의 "g^4+g^3+g^2+1"은 "+g"의 오타.

**시험 포인트 (추정)**: group/ring/field 공리 구분, GF(7) 역원표, Z_8이 field가 아닌 이유, GF(2) 다항식 연산, AES 곱셈과 xtime, 확장 유클리드 표, generator 표현표.

### 5강. Elliptic Curve Cryptography (48쪽)

**구성**
| 페이지 | 내용 |
|---|---|
| 1–2 | 표지, Goal (EC 연산 이해, ECC 개요, ECDSA 이해 / ECC는 RSA보다 "Far smaller key size") |
| 3–4 | Diffie-Hellman 복습, DLP, 곱셈 = 반복 덧셈 |
| 5–6 | ECC 정의, 유한 아벨 군 공리 A1–A5 |
| 7 | EC 연산 개요 (① 실수 ② Z_p ③ GF(2^m)), ⚠ "단순 좌표 간 덧셈이 아님" |
| 8–11 | 실수 위 타원곡선: Weierstrass 형태, 단순형 E(a,b), 예시 곡선 |
| 12–18 | 기하학적 덧셈 규칙 1–5 |
| 19–24 | 덧셈의 대수적 표현, 실수 예제 |
| 25–32 | 스칼라 곱(반복 덧셈) 그림 |
| 33–37 | GF(p), GF(2^m) 위 곡선, E23(1,1)의 점 |
| 38–42 | Z_p 위 덧셈 규칙, E23(1,1) 계산 예제 |
| 43 | 점 개수 (Hasse 범위) |
| 44–48 | GF(2^m) 위 곡선, E_{2^4}(g^4,1), 덧셈 규칙 |

【주의】 5강 슬라이드에는 ECDSA·ECDH 본문, 키 길이 비교표, 공격 기법이 없습니다(ECDSA는 6강).

**Diffie-Hellman 복습 (p.3–4)**
1. 공개: 소수 q, q의 primitive root α (α < q).
2. Alice: X_A < q 선택, Y_A = α^{X_A} mod q. Bob: X_B < q, Y_B = α^{X_B} mod q.
3. 공개키 Y_A, Y_B 교환.
4. 공유키 K = (Y_B)^{X_A} mod q = (Y_A)^{X_B} mod q.
- DLP: a와 a^k로부터 k를 구하기 어렵다. ECC에서는 곱셈을 **반복 덧셈**으로 정의하고(a × k = a + … + a), a와 a×k로부터 k를 구하기 어렵다(ECDLP).

**정의 (p.5–8)**
- y² = x³ + ax + b (implicit curve, a·b가 모양 결정).
- 곡선 위 점 + 덧셈 연산 = 유한 아벨 군. 공리 (A1) Closure (A2) Associative (A3) Identity (A4) Inverse (A5) Commutative.
- Weierstrass: y² + axy + by = x³ + cx² + dx + e.
- 단순형 **E(a,b): y² = x³ + ax + b, 4a³ + 27b² ≠ 0** (박스 강조).
- 무한원점 **O**: 덧셈의 항등원으로 곡선의 한 점에 포함.
- p.9 y² = x³ − 3x + 2 = (x−1)²(x+2): 【보충】 4a³+27b² = 0인 singular curve 예시.
- p.10–11 E(−1,0), E(1,1). 빨간 박스: **"If three points on an elliptic curve lie on a straight line, their sum is O"**.

**기하학적 덧셈 규칙 (p.12–18)**
1. O는 항등원: O = −O, P + O = P.
2. −P = (x, −y), P + (−P) = O.
3. x좌표가 다른 P, Q: 직선의 세 번째 교점 R. P + Q + R = O ⇒ P + Q = −R (R의 x축 대칭점).
4. P와 −P: 수직선, 무한원점에서 교차 ⇒ P + (−P) + O = O.
5. 2Q: Q의 접선의 다른 교점 S. Q + Q + S = O ⇒ 2Q = −S.

**대수적 표현, 실수 (p.19–22)**
- P ≠ −Q: Δ = (y_Q − y_P)/(x_Q − x_P), 세 근의 합 x_P + x_Q + x_R = Δ²
  - **x_R = Δ² − x_P − x_Q**, **y_R = −y_P + Δ(x_P − x_R)**
- P = Q (y_P ≠ 0): **x_R = ((3x_P² + a)/(2y_P))² − 2x_P**, **y_R = ((3x_P² + a)/(2y_P))(x_P − x_R) − y_P**
- 예제 (p.23–24): y² = x³ − 7x + 10, P=(1,2), Q=(3,4) → Δ = 1, x_R = −3, y_R = 2, **R = (−3, 2)**. 【보충】 슬라이드 대입식 (3−1)/(4−2)는 분자·분모가 바뀐 표기(값은 같음).

**Z_p 위 타원곡선 (p.33–42)**
- **E_p(a,b): y² mod p = (x³ + ax + b) mod p, (4a³ + 27b²) mod p ≠ 0**. 점은 (0,0)~(p−1, p−1) 범위.
- 덧셈 규칙 (p.38–41, 빨간 박스):
  1. O = −O, P + O = P
  2. −P = (x_P, −y_P)
  3. P ≠ −Q일 때 R = P + Q:
     - **x_R = (λ² − x_P − x_Q) mod p**
     - **y_R = (λ(x_P − x_R) − y_P) mod p**
     - **λ = ((y_Q − y_P)/(x_Q − x_P)) mod p (P ≠ Q)**, **λ = ((3x_P² + a)/(2y_P)) mod p (P = Q)**
  4. ☆ **"Multiplication is defined as repeated addition"** (4P = P + P + P + P)
- **E23(1,1) 예제**
  - 점 판정 (p.35): (9,7) → 49 mod 23 = 3, 739 mod 23 = 3 ⇒ 곡선 위의 점.
  - 점 목록 (p.36, O 제외 27개): (0,1) (0,22) (1,7) (1,16) (3,10) (3,13) (4,0) (5,4) (5,19) (6,4) (6,19) (7,11) (7,12) (9,7) (9,16) (11,3) (11,20) (12,4) (12,19) (13,7) (13,16) (17,3) (17,20) (18,3) (18,20) (19,5) (19,18). 대칭축 y = 11.5 (p.37). 【보충】 O 포함 28개.
  - Negation (p.39): P=(13,7) → −P = (13, −7 mod 23) = **(13,16)**. (4,0)의 negative는 자기 자신.
  - P + Q (p.40–41): P=(3,10), Q=(9,7) → λ = (−3/6) = (−1/2) mod 23 = 11, x_R = 109 mod 23 = 17, y_R = −164 mod 23 = 20 ⇒ **(17,20)**.
  - ☆ 2P (p.42): P=(3,10) → λ = (28/20) = (5/20) = (1/4) mod 23 = 6, x_R = 30 mod 23 = 7, y_R = −34 mod 23 = 12 ⇒ **2P = (7,12)**.
- 점 개수 (p.43): **p + 1 − 2√p ≤ N ≤ p + 1 + 2√p** (【보충】 Hasse 정리).
- p.34: y² = x³ + x mod 13 → "20 points (infinity not shown)".

**GF(2^m) 위 타원곡선 (p.33, 44–48)**
- **y² + xy = x³ + ax² + b**, 변수·계수는 GF(2^m) 원소.
- 규칙 (p.47–48):
  - P + O = P, **−P = (x_P, x_P + y_P)** (밑줄 강조, Z_p의 (x, −y)와 다름)
  - P ≠ ±Q: **λ = (y_Q + y_P)/(x_Q + x_P)**, **x_R = λ² + λ + x_P + x_Q + a**, **y_R = λ(x_P + x_R) + x_R + y_P**
  - 2P: **λ = x_P + y_P/x_P**, **x_R = λ² + λ + a**, **y_R = x_P² + (λ + 1)x_R**
- 예제 (p.45–46): f(x) = x⁴ + x + 1, g⁴ = 0011, g⁵ = 0110, …, g¹⁵ = 0001.
  - **E_{2^4}(g⁴, 1): y² + xy = x³ + g⁴x² + 1**, 점 15개(O 제외): (0,1), (1,g⁶), (1,g¹³), (g³,g⁸), (g³,g¹³), (g⁵,g³), (g⁵,g¹¹), (g⁶,g⁸), (g⁶,g¹⁴), (g⁹,g¹⁰), (g⁹,g¹³), (g¹⁰,g), (g¹⁰,g⁸), (g¹²,0), (g¹²,g¹²).
  - (g⁵,g³) 검증: g⁶ + g⁸ = g¹⁵ + g¹⁴ + 1 → 1100 + 0101 = 0001 + 1001 + 0001 → 1001 = 1001.

**시험 포인트 (추정)**: E23(1,1)의 P+Q, 2P, −P 계산(모듈러 역원 포함), 곡선 위 점 판정, 실수 곡선 R 계산, GF(2^4) 점 검증.

### 6강. Applied Elliptic Curve (25쪽)

**구성**
| 페이지 | 내용 |
|---|---|
| 1–3 | 표지, ECDLP 정의, E23(9,17) 이산로그 예제 |
| 4 | 목차: 1. ECDH 2. EC Encryption/Decryption 3. ECDSA |
| 5–10 | ECDH: base point, order, mod 19 거듭제곱 표, "7 Points"/"28 Points" 그래프, 키 교환 |
| 11 | EC Encryption/Decryption |
| 12 | Security of ECC: 키 크기 비교표 |
| 13–16 | ECDSA 개요 그림 |
| 17–22 | ECDSA 수치 예제 (E23(1,1), G=(5,4), n=7) + 전체 흐름도 |
| 23 | ECDSA Use Case in Blockchain (Sepolia 트랜잭션의 r, s) |
| 24–25 | secp256k1, Pollard's Rho |

**정의**
- **ECDLP (p.2)**: "Multiple addition is the counterpart of modular exponentiation." Q = kP (Q, P ∈ E_p(a,b), k < p). k, P → Q는 쉽고, Q, P → **k**는 어렵다.
- 예제 (p.3): E23(9,17), P=(16,5), Q=(4,5). P, 2P=(20,20), 3P=(14,14), 4P=(19,20), 5P=(13,10), 6P=(7,3), 7P=(8,7), 8P=(12,17), 9P=(4,5) ⇒ **k = 9**. "In a real application, k would be so large as to make the brute-force approach infeasible."
- **order (p.5)**: 점 G의 order n은 **nG = O**인 가장 작은 양의 정수. 군은 cyclic이고 generator G를 반복 적용하면 모든 원소를 얻는다.
- p.17 주석: "n이 Prime number(order)가 되도록 G(base point)를 선택 (일반적으로 n을 최대한 크게)". G는 "이산대수에서의 원시근"에 해당. E23(1,1)에서 G=(0,1)이면 n=28 (전체 점 생성).
- E23(1,1), G=(5,4)의 배수 (p.18): G=(5,4), 2G=(17,20), 3G=(13,16), 4G=(13,7), 5G=(17,3), 6G=(5,19), 7G=O. 【보충】 cofactor 4. 슬라이드는 G 위치에 "7G" 라벨도 붙였으나 7G=O이고 G=8G.
- p.18 공식(mod p): 덧셈 x_R = Δ² − x_P − x_Q, y_R = −y_P + Δ(x_P − x_R) / 두 배 x_R = ((3x_P²+a)/(2y_P))² − 2x_P, y_R = ((3x_P²+a)/(2y_P))(x_P − x_R) − y_P.

**(1) ECDH (p.9–10)**
- Global: E_q(a,b), order n인 G. (q는 소수 또는 2^m)
- A: private n_A < n, public P_A = n_A × G. B: private n_B < n, public P_B = n_B × G.
- **K = n_A × P_B = n_A × (n_B × G) = n_B × (n_A × G) = n_B × P_A** (빨간 박스)
- 【모호】 K는 점이며, 어느 좌표를 대칭키로 쓰는지는 슬라이드에 없음.

**(2) EC Encryption/Decryption (p.11)**
- 평문 m을 곡선 위의 점 P_m으로 인코딩 (인코딩 방법은 슬라이드에 없음).
- Receiver 키: n_B (private), P_B = n_B × G (public).
- 암호문(점 두 개): **C_m = {kG, P_m + kP_B}** (k: random)
- 복호: **P_m + kP_B − n_B(kG) = P_m + k(n_B G) − n_B(kG) = P_m**

**(3) 키 크기 비교표 (p.12)**
| Symmetric | DH/DSA | RSA (n bits) | ECC (modulus bits) |
|---|---|---|---|
| 80 | L=1024, N=160 | 1024 | 160–223 |
| 112 | L=2048, N=224 | 2048 | 224–255 |
| 128 | L=3072, N=256 | 3072 | 256–383 |
| 192 | L=7680, N=384 | 7680 | 384–511 |
| 256 | L=15,360, N=512 | 15,360 | 512+ |

**(4) ECDSA (p.13–22)** ※ 서비스 A 구현 기준
- Global domain parameters: q, a, b, G, n (모든 참여자가 공유).
- **KeyGen (p.19)**: d ∈ [1, n−1] 랜덤, **Q = d·G**
- **Sign (p.20, p.22)**
  1. k ∈ [1, n−1] 랜덤 ("k: secret (매번 다르게 생성)")
  2. P = (x, y) = k·G, **r = x mod n** (r = 0이면 k 재선택)
  3. t = k⁻¹ mod n
  4. e = H(m)
  5. **s = k⁻¹(e + dr) mod n** (s = 0이면 k 재선택)
  6. 서명 = (r, s)
- **Verify (p.21, p.22)**
  1. r, s ∈ [1, n−1] 확인 (아니면 Reject)
  2. e = H(m)
  3. w = s⁻¹ mod n
  4. u₁ = ew mod n, u₂ = rw mod n
  5. X = (x₁, y₁) = u₁G + u₂Q (X = O이면 Reject)
  6. **v = x₁ mod n, v = r이면 Accept**
- **수치 예제 (p.17, 19–21)**: E23(1,1), G=(5,4), n=7, d=4 → Q=(13,7). k=3 → kG=(13,16), r = 13 mod 7 = 6, k⁻¹ = 5, e=101, s = 5·(101 + 24) mod 7 = **2** ⇒ (r, s) = **(6, 2)**.
  - 검증: w = 2⁻¹ mod 7 = 4, u₁ = 404, u₂ = 24.
  - 슬라이드: X = 404G + 24Q = 6G + 96G = 4G = (13,7), v = 6 = r.
  - **【슬라이드 오류】** 404 mod 7 = **5** (7·57 = 399). 바른 계산: u₁ ≡ 5, u₂ ≡ 3, X = 5G + 12G = 17G = 3G = **(13,16)** (= kG). (13,7)은 (13,16)의 역원이라 x좌표가 같아서 v = 6이라는 결론은 우연히 맞음. **테스트 기준값은 X = (13,16).**
- **Blockchain 사례 (p.23)**: Sepolia `eth_getTransactionByHash` 응답에 "r":"0x3cee10a4…831094", "s":"0x614770dc…5f7a43", "v":"0x1", "yParity":"0x1". "거래에 서명이 포함되어 있는 것을 확인할 수 있음". 【보충】 v/yParity는 공개키 복원용 recovery id, Ethereum은 Keccak-256 사용.
- **secp256k1 (p.24–25)**: **y² = x³ + 7 (mod p)**, p = 2²⁵⁶ − 2³² − 977. Private key 256 bit, Public key x 256 bit + y 256 bit.
  - Gx = 79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
  - Gy = 483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
  - 【보충, 표준값】 n = FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141, h = 1
  - Pollard's Rho: O(√p), p ≈ 2²⁵⁶이면 2¹²⁸ ≈ 3.4 × 10³⁸.
- 변수명 주의: 6강의 t = k⁻¹ mod n, 7강의 t = witness. 코드에서는 이름을 구분.

### 7강. Adaptor Signature (20쪽)

**구성**
| 페이지 | 내용 |
|---|---|
| 1–2 | 표지, ECDSA 복습과 Proof |
| 3–6 | Buyer/Seller(Client Agent/Server Agent) 시나리오, Fairness Issues, Atomicity, Atomic Swap |
| 7 | Adaptor Signature 개념: pre-signature ŝ (Incomplete Signature), Seller가 t로 완성 |
| 8–15 | Ideal System(escrow) Workflow |
| 16 | ECDSA Adaptor Signature 설정 |
| 17–20 | ❶ PreSign ❷ PreVerify ❸ Adapt ❹ Extract |

**ECDSA 복습 (p.2)**: R = (x_R, y_R) = kG, r = x_R mod n, s = k⁻¹(e + dr) mod n. 검증 R' = u₁G + u₂Q (u₁ = H(m)s⁻¹, u₂ = rs⁻¹ mod n).
- Proof: R' = s⁻¹(eG + rQ) = s⁻¹(e + rd)G = k(e + rd)⁻¹(e + rd)G = kG.

**시나리오 (p.3–6)**
- Client Agent(Buyer)는 Payment, Server Agent(Seller)는 Output Artifacts (Files/Data).
- Fairness Issues: 돈을 받고 결과물을 안 주거나, 결과물을 받고 돈을 안 내는 문제.
- **Atomicity**: "The client must receive the corresponding output if and only if the payment is successfully completed. In other words, either both the payment and output delivery succeed, or neither does."

**Ideal System Workflow (p.8–15)**
1. (p.8) Buyer가 돈을 escrow로 Ideal System에 맡김. "Once a valid signature is submitted, the payment is automatically transferred to the designated recipient."
2. (p.9) Buyer → Seller: pre-signature **ŝ**. Seller는 secret t 보유.
3. (p.10) Seller → Buyer: **"Output Artifacts encrypted by secret key (t)"** (잠긴 소포).
4. (p.11) Seller가 완성한 Valid Signature s를 Ideal System에 제출.
5. (p.12) Ideal System이 s를 확인하고 돈을 Seller에게 지급.
6. (p.13) Buyer가 Ideal System에서 공개된 s를 확인.
7. (p.14) Buyer: 그림식 `s − ŝ = t`.
8. (p.15) Buyer가 t로 결과물을 Decryption.
- 【주의】 p.14의 뺄셈은 비유이고, 실제 ECDSA 공식은 p.20의 곱셈형 **t = ŝ s⁻¹ mod n**. 구현은 p.20을 따름.

**ECDSA Adaptor Signature (p.16–20)** ※ 서비스 B 구현 기준
- 역할: **Buyer가 d, k를 갖고 (pre)서명**, **Seller가 witness t를 가짐**. Global: G, n.
- **Setup (p.16)**: Buyer: d, Q = d·G, m, e = H(m). Seller: Witness t, **Statement T = t·G**. Seller → Buyer: T, Buyer → Seller: Q, m.
- **❶ PreSign (p.17, Buyer)**
  1. k ∈ [1, n−1] 랜덤
  2. **R = (x_R, y_R) = kT = k(tG) = (kt)G**, **r = x_R mod n** (G가 아니라 T에 k를 곱함)
  3. **ŝ = k⁻¹(e + rd) mod n**
  4. Buyer → Seller: **ŝ, R, K** (K = kG). p.19에서는 **π_DLEQ** 추가.
- **❷ PreVerify (p.17–18, Seller)**
  - **ŝK =? eG + rQ**
  - Proof: ŝK = k⁻¹(e + rd)·kG = (e + rd)G = eG + rQ
  - "The seller can verify the buyer's signature without knowing the buyer's private key."
- **❸ Adapt (p.19, Seller)**
  - **s = ŝ t⁻¹ mod n** = (kt)⁻¹(e + rd) mod n
  - Seller → Verifier(Blockchain): (r, s), m. Verifier는 표준 ECDSA 검증: R' = u₁G + u₂Q, x₁ mod n = r이면 Verified. 【보충】 R' = s⁻¹(e + rd)G = (kt)G = R.
- **❹ Extract (p.20, Buyer)**
  - Blockchain에서 공개된 s를 받아 **t = ŝ s⁻¹ mod n**. 【보충】 ŝ/s = k⁻¹(e + rd)·(kt)(e + rd)⁻¹ = t.
- **π_DLEQ**: 기호만 있고 정의는 없음. 【보충】 log_G K = log_T R (K = kG와 R = kT가 같은 k)임을 증명. Chaum–Pedersen: w 랜덤, A₁ = wG, A₂ = wT, c = H(G, T, K, R, A₁, A₂) mod n, z = w + ck mod n. 검증 zG = A₁ + cK, zT = A₂ + cR. 이 증명이 없으면 Buyer가 kT가 아닌 R을 보내 Seller의 adapt를 무효로 만들 수 있음.
- 7강에는 수치 예제가 없음. 【보충, 직접 계산한 테스트 벡터】 E23(1,1), G=(5,4), n=7, d=4, Q=(13,7), e=101, t=2, k=3:
  - T = 2G = (17,20), K = 3G = (13,16), R = kT = 6G = (5,19), r = 5
  - ŝ = 3⁻¹·(101 + 20) = 5·121 ≡ 3 (mod 7)
  - PreVerify: ŝK = 9G = 2G, eG + rQ = 121G = 2G ✓
  - Adapt: s = 3·2⁻¹ = 3·4 ≡ 5
  - Verify: w = 5⁻¹ = 3, u₁ = 303 ≡ 2, u₂ = 15 ≡ 1, X = 2G + 4G = 6G = (5,19), x = 5 = r ✓
  - Extract: t = 3·5⁻¹ = 3·3 ≡ 2 ✓
- **구현 시 보충할 점 (슬라이드에 없음)**: r = x(R) mod n을 Seller가 직접 계산, R ≠ O·ŝ ≠ 0·점이 곡선 위인지 검사, t로 암호화하는 방식(예: SHA-256(t) → AES-GCM 키), low-s 정규화 시 Extract 결과가 −t가 되므로 t·G = T 확인, m에 escrow id·금액·수신자를 넣어 바인딩, k는 매번 새로 생성, timeout 환불은 범위 밖.

### 8강. Bilinear Pairing (21쪽)

**구성**
| 페이지 | 내용 |
|---|---|
| 1–2 | 표지, Motivation: "we cannot multiply two elliptic curve points P × Q" |
| 3–7 | Prover/Verifier 질문: a+b=r (가능), a×b=r (EC 점만으로 불가능), 덧셈·곱셈 동형성 |
| 8 | BILINEAR PAIRING 개념도 |
| 9–15 | 함수 기초, Cartesian product, Linear·Bilinear 정의, B(x,y)=xy 예제 |
| 16–17 | e: G0 × G1 → GT, symmetric/asymmetric |
| 18–19 | Bilinearity 성질과 유도 |
| 20–21 | a×b=r 증명, ☆ p1p2 = q1q2 확인 |

**핵심 내용**
- p.8: "Bilinear pairings can be used **to prove that a 3rd number is the product of the first two** without knowing the first two original numbers." (EC 덧셈군 → 유한체 곱셈군으로 mapping)
- **a + b = r 증명 (p.3–6)**: Prover가 P = aG, Q = bG, R = rG를 보내고 Verifier는 **P + Q ≟ R** 확인. 예: 100G + 522G = 622G. Verifier는 이산로그(100, 522)를 알 수 없다.
  - ☆ Homomorphic under Addition: **aG + bG = (a + b)G**
- ☆ **Homomorphic under Multiplication (p.5, RSA)**: **E(x)E(y) ≡ x^e y^e ≡ (xy)^e ≡ E(xy) (mod n)**. 예: x=32, y=45 → E(32)·E(45) = E(1450), 복호화하면 1450 (가정 n = pq > 1450).
- ☆ **"Elliptic curve points are not homomorphic under multiplication"** (p.7): P × Q ≟ R은 계산 불가.
- **Linear (p.11)**: f(a + b) = f(a) + f(b), f(ka) = kf(a).
- **Bilinear (p.12)**: 한 인자를 고정하면 다른 인자에 대해 linear.
  - B(a + b, c) = B(a,c) + B(b,c), B(a, b + c) = B(a,b) + B(a,c)
  - B(λa, b) = λB(a,b), B(a, μb) = μB(a,b)
  - 예 (p.13–15): B(x,y) = xy. B(2+4, 3) = 18 = 6 + 12, B(2, 3+5) = 16 = 6 + 10, B(4×2, 3) = 24 = 4·6 ⇒ **B(ax, by) = abB(x,y)**. 【보충】 p.15의 "Fixing y = 2"는 x = 2의 오타.
- ☆ **Pairing 정의 (p.16–17)**: **e: G0 × G1 → GT**, GT는 유한체의 곱셈 부분군. "takes elements from two groups G0 and G1, and returns an element in the target group GT".
  - **G0 = G1: symmetric pairing**, **G0 ≠ G1: asymmetric pairing**
  - 【보충】 p.16–17 그림의 G0/G1 라벨이 본문과 어긋나 있음(슬라이드 표기 불일치).
- **Bilinearity (p.18–19)**: P, Q ∈ G0, S, T ∈ G1일 때
  - **e(P + Q, S) = e(P,S) × e(Q,S)**, **e(P, S + T) = e(P,S) × e(P,T)** (덧셈 → 곱셈)
  - 유도: e(aP, bS) = e((a−1)P, bS) × e(P, bS) = … = e(P, bS)^a = … = **e(P,S)^{ab} = e(P, abS) = e(abP, S)**
- **a × b = r 증명 (p.20)**: P = aG, Q = bG, R = rG (G 공개). Verifier는 **e(P,Q) ≟ e(R,G)** 확인. 근거: e(aG, bG) = e(G,G)^{ab} = e(abG, G) = e(R,G). 【보충】 symmetric pairing 가정.
- ☆ **두 곱이 같은지 확인 (p.21)**: P1 = p1G, P2 = p2G, Q1 = q1G, Q2 = q2G일 때 이산로그를 공개하지 않고 p1p2 = q1q2를 **e(P1, P2) ≟ e(Q1, Q2)**로 확인.

**시험 포인트 (추정)**: e(aP, bS) = e(P,S)^{ab} 유도, e(P,Q) = e(R,G) 검증식과 근거, B(x,y) = xy로 bilinear 성질 확인, symmetric/asymmetric 정의, RSA 곱셈 동형성 수식.

【보충】 비밀값이 작으면 전수조사로 이산로그가 드러남. 페어링은 DLP를 GT로 옮김(MOV attack). textbook RSA의 곱셈 동형성은 malleability이기도 해서 실무는 OAEP 패딩 사용.

---

## Part D. 과제와 강의의 연결

| 과제 요소 | 관련 강의 개념 | 근거 |
|---|---|---|
| Keycloak ID 토큰(JWT) 서명 **RS256** (서비스 B) | RSA 디지털 서명: 개인키로 서명, 공개키(JWKS)로 검증. "작은 블록" = SHA-256 해시 | 2강 p.22–31, 3강 p.7, p.28 |
| Keycloak ID 토큰 서명 **ES256** (서비스 A) | ECDSA (P-256 곡선 + SHA-256) | 6강 p.13–22 |
| JWT는 서명만 할 뿐 암호화가 아님 (payload는 누구나 읽음) | "safe from alteration but not from eavesdropping" → 기밀성은 TLS(HTTPS)가 담당 | 2강 p.22–23 |
| 토큰 위변조 불가 | 해시의 collision resistance + 서명 | 3강 p.10–13 |
| TLS의 (EC)DHE 키 교환, 인증서로 MITM 방지 | DH / ECDH, MITM과 해결책(서명 + 인증서) | 2강 p.7–17, 6강 p.9–10 |
| PKCE (code_verifier → SHA-256 → code_challenge) | 해시의 preimage resistance (one-way) | 3강 p.10 |
| 서비스 A: 글 서명·검증 게시판 | ECDSA over secp256k1, EC 점 연산 | 5강 p.38–42, 6강 p.19–25 |
| 서비스 B: 공정 교환 마켓 | ECDSA Adaptor Signature (PreSign/PreVerify/Adapt/Extract) | 7강 p.16–20 |
| 서비스 B: 산출물 암호화 키 | t → SHA-256 → AES-GCM 키 (GF(2^8)·GF(2^128) 연산 기반) | 4강 p.29–34, 7강 p.10 |
| 모듈러 역원 k⁻¹, t⁻¹, s⁻¹ | 확장 유클리드, Fermat | 1강 p.16·27–29, p.36 |

**구현에서 지킨 슬라이드 보정 사항**
- 6강 ECDSA 검증 예제: 슬라이드의 X = (13,7)은 계산 실수(404 mod 7 = 5), 테스트는 **X = (13,16)** 사용.
- 7강 p.14의 `s − ŝ = t`는 비유, 실제 공식은 **t = ŝ s⁻¹ mod n** (p.20).
- 7강 π_DLEQ는 정의가 없어 Chaum–Pedersen 증명으로 구현.
- secp256k1의 n은 슬라이드에 없어 표준값 사용.
