"""프로젝트 전체 흐름을 화면에 띄운 Chrome 으로 천천히 시연한다 (발표 영상 녹화용으로도 사용 가능).

실행: scripts/run_all.sh 후  .venv/bin/python scripts/demo.py [--fast] [--shots DIR]
  --fast       대기 시간을 줄여 빠르게 진행
  --shots DIR  단계별 화면을 DIR 에 저장
"""
from __future__ import annotations

import pathlib
import re
import sys

import requests
from playwright.sync_api import Page, sync_playwright

A, B, KC = "http://localhost:5001", "http://localhost:5002", "http://localhost:8080"
KC_AUTH = re.compile(r"localhost:8080/realms/crypto-sso/protocol/openid-connect/auth")
FAST = "--fast" in sys.argv
SHOTS = pathlib.Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
PAUSE = 700 if FAST else 2200
_n = 0


def say(title: str, detail: str = "") -> None:
    print(f"\n━━ {title}")
    if detail:
        print(f"   {detail}")


def note(msg: str) -> None:
    print(f"   · {msg}")


def snap(page: Page, name: str, full: bool = False) -> None:
    global _n
    if SHOTS:
        _n += 1
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(SHOTS / f"{_n:02d}_{name}.png"), full_page=full)


def focus(page: Page, selector: str, wait: int = PAUSE) -> None:
    """요소로 스크롤하고 잠시 테두리를 강조한다."""
    loc = page.locator(selector).first
    loc.scroll_into_view_if_needed()
    loc.evaluate("e => { e.style.outline = '4px solid #ff9800'; e.style.outlineOffset = '4px'; }")
    page.wait_for_timeout(wait)
    loc.evaluate("e => { e.style.outline = ''; }")


def kc_login(page: Page, user: str, pw: str) -> None:
    page.wait_for_timeout(PAUSE // 2)
    page.locator("#username").press_sequentially(user, delay=60)
    page.locator("#password").press_sequentially(pw, delay=60)
    page.wait_for_timeout(PAUSE // 3)
    page.click("#kc-login")


def reset_sessions() -> None:
    tok = requests.post(f"{KC}/realms/master/protocol/openid-connect/token",
                        data={"grant_type": "password", "client_id": "admin-cli",
                              "username": "admin", "password": "admin"}, timeout=10).json()["access_token"]
    requests.post(f"{KC}/admin/realms/crypto-sso/logout-all",
                  headers={"Authorization": f"Bearer {tok}"}, timeout=10).raise_for_status()


def cell(page: Page, card: str, label: str) -> str:
    """카드 안 표에서 th 라벨에 해당하는 td 텍스트."""
    row = page.locator(card).first.locator("tr", has=page.locator("th", has_text=label)).first
    return row.locator("td").inner_text().strip().replace("\n", " ")


def main() -> None:
    reset_sessions()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False, slow_mo=0 if FAST else 120,
                                    args=["--window-size=1400,950"])
        ctx = browser.new_context(viewport={"width": 1366, "height": 860}, locale="ko-KR")
        page = ctx.new_page()

        # ─────────────── 1. 서비스 A 접속 → Keycloak 로그인 ───────────────
        say("1. 서비스 A 접속", "로그인 세션이 없으므로 Keycloak 로그인 화면으로 이동해야 한다")
        page.goto(A + "/")
        page.wait_for_url(KC_AUTH)
        note(f"이동한 주소: {page.url.split('?')[0]}  (client_id=service-a, PKCE 포함)")
        snap(page, "keycloak_login_from_A")
        kc_login(page, "alice", "alice1234")
        page.wait_for_url(A + "/")
        sid_a = page.locator("#sid").inner_text()
        note(f"로그인 사용자: {page.locator('#whoami').inner_text()}  /  SSO 세션 sid = {sid_a}")
        note(f"acr = {page.locator('#acr').inner_text()} → 판정: " + page.locator("#sso-verdict").inner_text().split("\n")[0])
        snap(page, "A_home")
        focus(page, "#sso-card")
        focus(page, "#jwt-card")
        note("ID 토큰 서명: " + page.locator("#jwt-result").inner_text()
             + "  (" + cell(page, "#jwt-card", "kid").split()[0][:12] + "…, ES256 → 직접 구현한 ECDSA 로 검증)")
        snap(page, "A_jwt_verified")

        # ─────────────── 2. 서비스 A 기능: ECDSA 서명 게시판 ───────────────
        say("2. 서비스 A: ECDSA 서명 게시판", "글을 쓰면 alice 의 secp256k1 개인키로 서명한다")
        page.click("nav >> text=서명 게시판")
        page.wait_for_timeout(PAUSE // 2)
        page.locator("#content").press_sequentially("안녕하세요! 이 글은 ECDSA 로 서명됩니다.", delay=25)
        page.wait_for_timeout(PAUSE // 2)
        page.click("#submit-post")
        note("결과: " + page.locator("#verify-result").inner_text())
        note("서명 r = " + cell(page, ".grid .card >> nth=0", "r = x mod n"))
        note("서명 s = " + cell(page, ".grid .card >> nth=0", "s = k"))
        snap(page, "A_post_signed")
        focus(page, ".grid")
        say("   변조 공격", "서명은 그대로 두고 저장된 본문만 바꾼다")
        page.click("#tamper-btn")
        note("본문: " + page.locator("#post-content").inner_text())
        note("결과: " + page.locator("#verify-result").inner_text())
        note("e (현재 본문 해시) = " + cell(page, ".grid .card >> nth=1", "e = H(m)"))
        snap(page, "A_post_tampered")
        focus(page, ".grid .card >> nth=1")
        page.click("#tamper-btn")
        note("복구 후: " + page.locator("#verify-result").inner_text().split("—")[0].strip())
        page.click("nav >> text=교재 예제")
        focus(page, "main .grid")
        note("6강 E23(1,1) 예제 재계산: 서명 (6, 2), 검증 X = (13,16) → Verified")
        snap(page, "A_lecture_example")

        # ─────────────── 3. 서비스 B 로 이동 (SSO) ───────────────
        say("3. 서비스 B 로 이동", "같은 브라우저이므로 비밀번호를 묻지 않아야 한다")
        chain: list[str] = []
        page.on("response", lambda r: chain.append(f"{r.status} {r.request.url.split('?')[0]}")
                if r.request.is_navigation_request() and r.request.frame == page.main_frame else None)
        page.click("header >> text=서비스 B (Adaptor 마켓)")
        page.wait_for_url(B + "/")
        page.remove_listener("response", page.listeners("response")[-1]) if hasattr(page, "listeners") else None
        for c in chain:
            note("redirect  " + c)
        sid_b = page.locator("#sid").inner_text()
        note(f"sid(A) = {sid_a}")
        note(f"sid(B) = {sid_b}   → {'같음: 같은 SSO 세션' if sid_a == sid_b else '다름!'}")
        note(f"acr = {page.locator('#acr').inner_text()} → 판정: " + page.locator("#sso-verdict").inner_text().split("\n")[0])
        snap(page, "B_home_sso")
        focus(page, "#sso-verdict")
        focus(page, "#jwt-card")
        note("ID 토큰 서명: " + page.locator("#jwt-result").inner_text() + "  (RS256 → M = S^e mod n 으로 검증)")
        snap(page, "B_jwt_verified")

        # ─────────────── 4. 서비스 B 기능: Adaptor Signature 거래 ───────────────
        say("4. 서비스 B: Adaptor Signature 공정 교환", "alice(Buyer)가 Seller Agent 에게 결과물을 구매")
        page.click("nav >> text=마켓")
        page.wait_for_timeout(PAUSE)
        snap(page, "B_market")
        page.click("#buy-1")
        for step in range(1, 8):
            label = page.locator("#next-step").inner_text().replace("▶ 다음 단계: ", "")
            page.click("#next-step")
            page.wait_for_load_state()
            note(f"단계 {step}: {label}")
            focus(page, f"#step{step}", PAUSE // 2 if FAST else PAUSE)
            if step == 3:
                note("   ŝ (pre-signature) = " + cell(page, "#step3", "ŝ = k"))
            if step == 4:
                note("   PreVerify: " + cell(page, "#step4", "판정"))
            if step == 6:
                note("   Escrow: " + cell(page, "#step6", "x₁ mod n == r"))
            if step == 7:
                note("   복원한 t = " + cell(page, "#step7", "t = ŝ"))
                note("   t·G == T ? " + cell(page, "#step7", "t·G == T"))
                note("   복호화 결과: " + cell(page, "#step7", "AES-GCM"))
                note("   commitment: " + cell(page, "#step7", "commitment"))
        snap(page, "B_order_complete", full=True)

        say("   부정행위 ① Seller 가 t 없이 ŝ 를 Escrow 에 제출")
        page.click("nav >> text=마켓")
        page.click("#buy-2")
        for _ in range(3):
            page.click("#next-step")
        page.click("#cheat")
        focus(page, "#cheat-result")
        note("결과: " + cell(page, "#cheat-result", "결과"))
        snap(page, "B_cheat_rejected")
        page.click("text=⏱ 타임아웃 환불")
        note("Escrow 환불 후 상태: " + page.locator("#order-status").inner_text())

        say("   부정행위 ② Buyer 가 R 을 위조한 pre-signature 를 보냄")
        page.click("nav >> text=마켓")
        page.click("button[title='R 을 위조하는 악의적 Buyer']")
        for _ in range(4):
            if page.locator("#next-step").count():
                page.click("#next-step")
        focus(page, "#step4")
        note("PreVerify: " + cell(page, "#step4", "판정"))
        note("주문 상태: " + page.locator("#order-status").inner_text())
        snap(page, "B_forged_R")
        page.click("nav >> text=Escrow 원장")
        focus(page, "main .card")
        note("원장 이벤트: " + ", ".join(t.strip() for t in page.locator("td b").all_inner_texts()))
        snap(page, "B_ledger")

        # ─────────────── 5. 로그아웃 ───────────────
        say("5. 서비스 A 에서 로그아웃", "Keycloak SSO 세션이 끝나고 B 도 front-channel logout 되어야 한다")
        page.goto(A + "/")
        page.wait_for_timeout(PAUSE // 2)
        page.click("#logout")
        page.wait_for_url(KC_AUTH, timeout=20000)
        note("A 로그아웃 후 A 는 → Keycloak 로그인 화면")
        page.wait_for_timeout(PAUSE)
        page.goto(B + "/")
        page.wait_for_url(KC_AUTH)
        note("B 접속 → Keycloak 로그인 화면 (B 세션도 삭제됨)")
        snap(page, "B_after_logout")
        page.wait_for_timeout(PAUSE)
        kc_login(page, "alice", "alice1234")
        page.wait_for_url(B + "/")
        note(f"B 재로그인 sid = {page.locator('#sid').inner_text()} (이전 {sid_a} 와 다름)")
        note(f"acr = {page.locator('#acr').inner_text()} → 판정: " + page.locator("#sso-verdict").inner_text().split("\n")[0])
        focus(page, "#events")
        note("B 이벤트 로그: " + " | ".join(
            t.split("  ")[0] for t in page.locator("#events li").all_inner_texts()[:4]))
        snap(page, "B_relogin_events")
        ctx.close()

        # ─────────────── 6. 새 브라우저 세션 ───────────────
        say("6. 새 브라우저 세션 (시크릿 창)", "SSO 쿠키가 없으므로 다시 로그인해야 한다")
        ctx2 = browser.new_context(viewport={"width": 1366, "height": 860}, locale="ko-KR")
        p2 = ctx2.new_page()
        p2.goto(B + "/")
        p2.wait_for_url(KC_AUTH)
        note("새 세션에서 B 접속 → Keycloak 로그인 화면")
        snap(p2, "new_session_login")
        kc_login(p2, "bob", "bob1234")
        p2.wait_for_url(B + "/")
        note(f"bob 로그인 (B) sid = {p2.locator('#sid').inner_text()}, acr = {p2.locator('#acr').inner_text()}")
        p2.goto(A + "/")
        p2.wait_for_url(A + "/")
        note(f"bob 으로 A 접속 → sid = {p2.locator('#sid').inner_text()}, acr = {p2.locator('#acr').inner_text()}")
        note("판정: " + p2.locator("#sso-verdict").inner_text().split("\n")[0])
        focus(p2, "#sso-card")
        snap(p2, "bob_A_sso")
        p2.wait_for_timeout(PAUSE)
        browser.close()
    print("\n✅ 시연 완료")


if __name__ == "__main__":
    main()
