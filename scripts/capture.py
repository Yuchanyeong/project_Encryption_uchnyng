"""SSO 검증 시나리오를 실제 브라우저(Chrome)로 자동 실행하고 화면을 캡처한다.

실행: scripts/run_all.sh 후  .venv/bin/python scripts/capture.py [--headed]
결과: screenshots/*.png, screenshots/results.md (각 단계 검증 결과와 리다이렉트 경로)
"""
from __future__ import annotations

import pathlib
import re
import sys

from playwright.sync_api import Page, expect, sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"
OUT.mkdir(exist_ok=True)
A, B, KC = "http://localhost:5001", "http://localhost:5002", "http://localhost:8080"
KC_AUTH = re.compile(r"localhost:8080/realms/crypto-sso/protocol/openid-connect/auth")
RESULTS: list[str] = []
COOKIES: dict = {}


def dump_cookies(ctx, label: str) -> None:
    """교재(5강 SSO) 처럼 각 시점에 브라우저에 어떤 쿠키가 있는지 기록한다 (값은 앞부분만)."""
    COOKIES[label] = [{"name": c["name"], "domain": c["domain"], "path": c["path"],
                       "httpOnly": c["httpOnly"], "sameSite": c.get("sameSite"),
                       "value": c["value"][:12] + "…"} for c in ctx.cookies()]


def shot(page: Page, name: str, full: bool = False) -> None:
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
    print(f"  📸 {name}.png")


def check(label: str, cond: bool, detail: str = "") -> None:
    RESULTS.append(f"| {label} | {'✅ PASS' if cond else '❌ FAIL'} | {detail} |")
    print(f"  {'PASS' if cond else 'FAIL'}  {label}  {detail}")
    if not cond:
        raise AssertionError(label)


def el(page: Page, selector: str, name: str, nth: int = 0) -> None:
    """특정 요소(카드)만 캡처 - PPT 용."""
    page.locator(selector).nth(nth).screenshot(path=str(OUT / f"el_{name}.png"))
    print(f"  🔎 el_{name}.png")


def kc_login(page: Page, user: str, pw: str) -> None:
    page.fill("#username", user)
    page.fill("#password", pw)
    page.click("#kc-login")


def track_navigation(page: Page) -> list[str]:
    """메인 프레임의 페이지 이동 요청을 응답 코드와 함께 기록 (302 리다이렉트 포함)."""
    chain: list[str] = []

    def on_response(resp):
        req = resp.request
        if req.is_navigation_request() and req.frame == page.main_frame:
            chain.append(f"{resp.status}  {req.url}")
    page.on("response", on_response)
    return chain


def reset_keycloak_sessions() -> None:
    """이전 실행에서 남은 SSO 세션을 모두 종료해 깨끗한 상태에서 시작한다."""
    import requests
    tok = requests.post(f"{KC}/realms/master/protocol/openid-connect/token",
                        data={"grant_type": "password", "client_id": "admin-cli",
                              "username": "admin", "password": "admin"}, timeout=10).json()["access_token"]
    requests.post(f"{KC}/admin/realms/crypto-sso/logout-all",
                  headers={"Authorization": f"Bearer {tok}"}, timeout=10).raise_for_status()


def main(headed: bool) -> None:
    reset_keycloak_sessions()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=not headed)
        opts = dict(viewport={"width": 1366, "height": 900}, locale="ko-KR", device_scale_factor=2)

        # ---------- 시나리오 1: 서비스 A 로그인 ----------
        print("[1] 서비스 A 접속 → Keycloak 로그인")
        ctx = browser.new_context(**opts)
        page = ctx.new_page()
        page.goto(A + "/")
        page.wait_for_url(KC_AUTH)
        check("A 접속 시 Keycloak 로그인 화면으로 이동", KC_AUTH.search(page.url) is not None,
              "client_id=service-a")
        shot(page, "01_a_redirect_to_keycloak")
        kc_login(page, "alice", "alice1234")
        page.wait_for_url(A + "/")
        expect(page.locator("#whoami")).to_contain_text("alice")
        expect(page.locator("#jwt-result")).to_contain_text("서명 유효")
        sid_a = page.locator("#sid").inner_text()
        check("A 로그인 성공 (alice), ES256 ID 토큰 직접 검증", True, f"sid={sid_a[:8]}…")
        dump_cookies(ctx, "1_after_A_login")
        shot(page, "02_a_home_logged_in", full=True)
        el(page, "#sso-card", "a_sso")
        el(page, "#jwt-card", "a_jwt")

        # ---------- 서비스 A 기능: 전자제품 쇼핑몰 (배송정보 ECDH 암호화 + 주문서 ECDSA 서명) ----------
        print("[A] 전자제품 쇼핑몰 주문")
        page.goto(A + "/shop")
        shot(page, "03_a_shop")
        page.click("#buy-laptop")
        shot(page, "03b_a_order_form", full=True)
        page.click("#submit-order")
        expect(page.locator("#verify-result")).to_contain_text("복호화 성공")
        expect(page.locator("#verify-result")).to_contain_text("서명 검증 성공")
        check("A: 배송정보 ECDH 암호화 → 판매자만 복호화, 주문서 ECDSA 서명 유효", True)
        shot(page, "04_a_order_sealed", full=True)
        el(page, "#db-view", "a_db_view")
        el(page, "#seller-view", "a_seller_view")
        el(page, "#ecdh-steps", "a_ecdh")
        el(page, "#sig-steps", "a_sig")
        page.click("#tamper-ct")
        expect(page.locator("#verify-result")).to_contain_text("복호화 실패")
        expect(page.locator("#verify-result")).to_contain_text("서명 검증 실패")
        check("A: 배송정보 암호문 1 bit 변조 → GCM 복호화 실패 + 서명 실패", True)
        shot(page, "05_a_tamper_ct", full=True)
        el(page, ".hero", "a_tamper_ct")
        page.click("#tamper-total")
        expect(page.locator("#verify-result")).to_contain_text("복호화 실패")
        expect(page.locator("#verify-result")).to_contain_text("서명 검증 실패")
        check("A: 주문 금액 조작 → AAD 불일치로 복호화 실패 + 서명 실패", True)
        el(page, ".hero", "a_tamper_total")
        page.click("#restore")
        expect(page.locator("#verify-result")).to_contain_text("서명 검증 성공")
        page.goto(A + "/order/earbuds")
        page.fill("#ship-address", "서울특별시 강남구 테헤란로 427, 10층")
        page.click("#submit-order")
        expect(page.locator("#verify-result")).to_contain_text("서명 검증 성공")
        page.goto(A + "/admin/db")
        shot(page, "06_a_admin_db", full=True)
        el(page, ".card", "a_admin_db", 1)
        page.goto(A + "/seller")
        shot(page, "06b_a_seller", full=True)
        el(page, "#seller-table", "a_seller_table")
        page.goto(A + "/wallet")
        shot(page, "07_a_wallet", full=True)
        page.goto(A + "/lecture")
        shot(page, "07b_a_lecture_example", full=True)

        # ---------- 시나리오 2: 서비스 B SSO ----------
        print("[2] 서비스 B 접속 → 추가 로그인 없이 진입")
        chain = track_navigation(page)
        page.goto(B + "/")
        page.wait_for_url(B + "/")
        passed_kc = any(KC_AUTH.search(u) for u in chain)
        saw_form = page.locator("#kc-login").count() > 0
        sid_b = page.locator("#sid").inner_text()
        check("B 접속 시 로그인 화면 없이 진입 (SSO)", passed_kc and not saw_form,
              "Keycloak 을 거쳤지만 비밀번호 입력 없음")
        check("A·B 가 같은 Keycloak SSO 세션 (sid 동일)", sid_a == sid_b, f"sid={sid_b[:8]}…")
        expect(page.locator("#sso-verdict")).to_contain_text("SSO 세션 재사용")
        expect(page.locator("#jwt-result")).to_contain_text("서명 유효")
        check("B: RS256 ID 토큰 직접 검증 (s^e mod n)", True)
        shot(page, "08_b_home_sso", full=True)
        el(page, "#sso-card", "b_sso")
        el(page, "#jwt-card", "b_jwt")
        (OUT / "sso_redirect_chain.txt").write_text("\n".join(chain))
        dump_cookies(ctx, "2_after_B_sso")

        # ---------- 서비스 B 기능: 디지털 중고거래 안전결제 (Adaptor Signature) ----------
        print("[B] 디지털 중고거래 안전결제")
        page.goto(B + "/market")
        shot(page, "09_b_market")
        page.click("#buy-1")
        for i in range(1, 8):
            page.click("#next-step")
            page.wait_for_load_state()
            if i == 3:
                page.goto(page.url.split("#")[0])
                page.click("#cheat")
                expect(page.locator("#cheat-result")).to_contain_text("거부")
                shot(page, "11_b_cheat_rejected", full=True)
                el(page, "#cheat-result", "b_cheat")
        expect(page.locator("#order-status")).to_have_text("완료")
        expect(page.locator("#plaintext")).to_contain_text("기프티콘 바코드")
        check("B: Adaptor 7단계 완료 · t 복원 · 기프티콘 코드 복호화 · commitment 일치", True)
        page.goto(page.url.split("#")[0])
        shot(page, "10_b_order_complete", full=True)
        for sid in ("step2", "step3", "step4", "step5", "step6", "step7"):
            el(page, f"#{sid}", f"b_{sid}")
        el(page, ".card", "b_steps_table", 1)
        page.goto(B + "/market")
        page.click("button[title='R 을 위조하는 악의적 Buyer']")
        for _ in range(4):
            if page.locator("#next-step").count():
                page.click("#next-step")
        expect(page.locator("#order-status")).to_contain_text("PreVerify 실패")
        check("B: 위조된 R 은 PreVerify 에서 거부 · 환불", True)
        page.goto(page.url.split("#")[0])
        shot(page, "12_b_forged_R_rejected", full=True)
        el(page, "#step4", "b_forged_preverify")
        page.goto(B + "/ledger")
        shot(page, "13_b_ledger", full=True)

        # ---------- Keycloak 관리 콘솔: 세션 / 설정 ----------
        print("[KC] 관리 콘솔 캡처")
        admin = browser.new_context(**opts)
        ap = admin.new_page()
        ap.goto(KC + "/admin/master/console/#/crypto-sso/sessions")
        kc_login(ap, "admin", "admin")
        ap.wait_for_selector("text=alice", timeout=30000)
        ap.wait_for_timeout(1500)
        shot(ap, "14_kc_sessions")
        el(ap, "table", "kc_sessions")
        ap.goto(KC + "/admin/master/console/#/crypto-sso/clients")
        ap.wait_for_selector("text=service-a", timeout=30000)
        ap.fill("input[placeholder*='Search']", "service")
        ap.keyboard.press("Enter")
        ap.wait_for_timeout(1500)
        shot(ap, "15_kc_clients")
        el(ap, "table", "kc_clients")
        ap.goto(KC + "/admin/master/console/#/crypto-sso/realm-settings/keys")
        ap.wait_for_selector("text=ES256", timeout=30000)
        ap.wait_for_timeout(1500)
        shot(ap, "16_kc_keys")
        el(ap, "table", "kc_keys")
        ap.goto(KC + "/admin/master/console/#/crypto-sso/users")
        ap.wait_for_selector("text=bob", timeout=30000)
        ap.wait_for_timeout(1000)
        shot(ap, "17_kc_users")
        admin.close()

        # ---------- 시나리오 3: 로그아웃 ----------
        print("[3] 서비스 A 로그아웃 → 서비스 B 재접속")
        page.goto(A + "/")
        page.click("#logout")
        page.wait_for_url(KC_AUTH, timeout=20000)   # A 로 돌아왔다가 세션이 없으므로 다시 로그인 화면
        check("A 로그아웃 후 A 는 다시 로그인 요구", page.locator("#kc-login").count() > 0)
        shot(page, "18_a_after_logout")
        page.goto(B + "/")
        page.wait_for_url(KC_AUTH)
        check("A 로그아웃 후 B 접속 시에도 로그인 요구 (front-channel logout)",
              page.locator("#kc-login").count() > 0)
        shot(page, "19_b_after_logout_login_required")
        dump_cookies(ctx, "3_after_A_logout")
        kc_login(page, "alice", "alice1234")
        page.wait_for_url(B + "/")
        expect(page.locator("#sso-verdict")).to_contain_text("새 인증")
        check("B 재로그인 시 새 SSO 세션 (sid 변경)", page.locator("#sid").inner_text() != sid_a)
        shot(page, "20_b_relogin_new_session", full=True)
        el(page, "#sso-card", "b_relogin_sso")
        el(page, "#events", "b_events")
        ctx.close()

        # ---------- 시나리오 4: 새 브라우저 세션 ----------
        print("[4] 새 브라우저 세션(시크릿 창)에서 B 접속")
        ctx2 = browser.new_context(**opts)
        p2 = ctx2.new_page()
        p2.goto(B + "/")
        p2.wait_for_url(KC_AUTH)
        check("새 브라우저 세션은 SSO 쿠키가 없어 로그인 요구", p2.locator("#kc-login").count() > 0)
        shot(p2, "21_new_session_login_required")
        kc_login(p2, "bob", "bob1234")
        p2.wait_for_url(B + "/")
        expect(p2.locator("#whoami")).to_contain_text("bob")
        check("새 세션에서 다른 사용자(bob) 로그인", True)
        p2.goto(A + "/")
        p2.wait_for_url(A + "/")
        expect(p2.locator("#whoami")).to_contain_text("bob")
        check("bob 도 A 로 SSO 진입", True)
        shot(p2, "22_new_session_bob_a_sso", full=True)

        ctx2.close()
        browser.close()

    md = ["# SSO 검증 결과 (scripts/capture.py 자동 실행)", "",
          "| 검증 항목 | 결과 | 비고 |", "|---|---|---|", *RESULTS, "",
          "## 서비스 B 접속 시 리다이렉트 경로 (SSO)", "```",
          (OUT / "sso_redirect_chain.txt").read_text(), "```"]
    (OUT / "results.md").write_text("\n".join(md))
    import json
    (OUT / "cookies.json").write_text(json.dumps(COOKIES, ensure_ascii=False, indent=1))
    print(f"\n✅ 전체 {len(RESULTS)}개 검증 통과 → screenshots/results.md")


if __name__ == "__main__":
    main(headed="--headed" in sys.argv)
