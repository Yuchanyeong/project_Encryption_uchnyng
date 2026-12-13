"""슬라이드 7·8·9 용 시연 영상 녹화 (1단계: 실제 브라우저 화면 + 타임라인 기록).

실제 Chrome 을 Playwright 로 조작하면서 CDP screencast 로 화면 프레임(JPEG)을 받고,
자막 · 클릭 위치 · 페이지 이동(302 포함) 을 시간과 함께 timeline.json 에 남긴다.
2단계 scripts/render_videos.py 가 이것을 합성해 mp4 로 만든다.

실행: scripts/run_all.sh 후  python scripts/record_videos.py
결과: videos/raw/<name>/frames/*.jpg, videos/raw/<name>/timeline.json
"""
from __future__ import annotations

import asyncio
import base64
import json
import pathlib
import re
import shutil
import time

from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "videos" / "raw"
A, B, KC = "http://localhost:5001", "http://localhost:5002", "http://localhost:8080"
KC_AUTH = re.compile(r"localhost:8080/realms/crypto-sso/protocol/openid-connect/auth")
VIEW = {"width": 1600, "height": 745}
DSF = 1.2                      # 1600x745 CSS px -> 1920x894 (영상에서 주소창·자막 띠 사이 영역)


def reset_keycloak_sessions() -> None:
    import requests
    tok = requests.post(f"{KC}/realms/master/protocol/openid-connect/token",
                        data={"grant_type": "password", "client_id": "admin-cli",
                              "username": "admin", "password": "admin"}, timeout=10).json()["access_token"]
    requests.post(f"{KC}/admin/realms/crypto-sso/logout-all",
                  headers={"Authorization": f"Bearer {tok}"}, timeout=10).raise_for_status()


class Rec:
    """한 영상의 기록기. page 를 바꿔 끼울 수 있다(새 브라우저 세션 장면)."""

    def __init__(self, name: str, title: str):
        self.dir = RAW / name
        shutil.rmtree(self.dir, ignore_errors=True)
        (self.dir / "frames").mkdir(parents=True)
        self.t0 = time.time()
        self.tl = {"title": title, "frames": [], "captions": [], "clicks": [], "nav": [], "boxes": [], "url": [],
                   "scene": []}
        self.n = 0
        self.cdp = None
        self.page = None

    def now(self) -> float:
        return round(time.time() - self.t0, 3)

    async def attach(self, page, scene: str = "") -> None:
        if self.cdp:
            await self.detach()
        self.page = page
        self.tl["scene"].append([self.now(), scene])
        self.cdp = await page.context.new_cdp_session(page)

        async def on_frame(ev):
            self.n += 1
            p = self.dir / "frames" / f"{self.n:05d}.jpg"
            p.write_bytes(base64.b64decode(ev["data"]))
            self.tl["frames"].append([self.now(), p.name])
            try:
                await self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
            except Exception:
                pass

        self.cdp.on("Page.screencastFrame", lambda ev: asyncio.ensure_future(on_frame(ev)))
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92,
                                                     "maxWidth": 1920, "maxHeight": 894})

        def on_resp(resp):
            req = resp.request
            if req.is_navigation_request() and req.frame == page.main_frame:
                self.tl["nav"].append([self.now(), resp.status, req.url])
        page.on("response", on_resp)
        page.on("framenavigated", lambda fr: fr == page.main_frame and self.tl["url"].append([self.now(), fr.url]))
        self.tl["url"].append([self.now(), page.url])

    async def detach(self) -> None:
        try:
            await self.cdp.send("Page.stopScreencast")
        except Exception:
            pass
        self.cdp = None

    def cap(self, text: str) -> None:
        self.tl["captions"].append([self.now(), text])

    async def hold(self, s: float) -> None:
        await asyncio.sleep(s)

    async def point_click(self, selector: str, pause: float = 0.7) -> None:
        loc = self.page.locator(selector).first
        await loc.scroll_into_view_if_needed()
        bb = await loc.bounding_box()
        x, y = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
        self.tl["clicks"].append([self.now(), x * DSF, y * DSF, "move"])
        await asyncio.sleep(pause)
        self.tl["clicks"].append([self.now(), x * DSF, y * DSF, "click"])
        await loc.click()

    async def box(self, selector: str, dur: float, color: str = "#E8A317") -> None:
        bb = await self.page.locator(selector).first.bounding_box()
        self.tl["boxes"].append([self.now(), self.now() + dur, bb["x"] * DSF, bb["y"] * DSF,
                                 bb["width"] * DSF, bb["height"] * DSF, color])

    async def scroll_to(self, selector: str, offset: int = 120) -> None:
        await self.page.evaluate(
            """([sel, off]) => { const e = document.querySelector(sel);
                 window.scrollTo({top: e.getBoundingClientRect().top + window.scrollY - off, behavior: 'smooth'}); }""",
            [selector, offset])
        await asyncio.sleep(1.2)

    async def scroll_top(self) -> None:
        await self.page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
        await asyncio.sleep(1.0)

    async def type_login(self, user: str, pw: str, before_submit: str = "") -> None:
        for sel, val in (("#username", user), ("#password", pw)):
            await self.point_click(sel, pause=0.5)
            await self.page.locator(sel).press_sequentially(val, delay=110)
            await asyncio.sleep(0.3)
        if before_submit:
            self.cap(before_submit)
            await asyncio.sleep(1.2)
        await self.point_click("#kc-login", pause=0.6)

    async def save(self) -> None:
        await asyncio.sleep(0.8)
        await self.detach()
        self.tl["end"] = self.now()
        (self.dir / "timeline.json").write_text(json.dumps(self.tl, ensure_ascii=False, indent=1))
        print(f"  saved {self.dir.name}: {self.n} frames, {self.tl['end']:.1f}s")


async def main() -> None:
    reset_keycloak_sessions()
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="chrome")
        opts = dict(viewport=VIEW, locale="ko-KR", device_scale_factor=DSF)
        ctx = await browser.new_context(**opts)
        page = await ctx.new_page()
        await page.goto("about:blank")

        # ---------------- 7. 서비스 A 로그인 ----------------
        r = Rec("07_a_login", "7. 서비스 A 로그인 동작")
        await r.attach(page)
        r.cap("서비스 A (localhost:5001) 에 처음 접속합니다")
        await r.hold(1.5)
        await page.goto(A + "/")
        await page.wait_for_url(KC_AUTH)
        await page.wait_for_load_state("networkidle")
        r.cap("A 에 로그인 세션이 없어서 Keycloak (localhost:8080) 로그인 화면으로 이동했습니다")
        await r.hold(3.5)
        r.cap("alice 계정으로 로그인합니다 (비밀번호는 Keycloak 에만 입력)")
        await r.hold(1.0)
        await r.type_login("alice", "alice1234",
                           before_submit="Keycloak 이 code 를 주고, A 가 서버끼리 code 를 ID 토큰으로 교환합니다")
        await page.wait_for_url(A + "/")
        await page.wait_for_load_state("networkidle")
        await r.hold(3.5)
        await r.box("#whoami", 3.0)
        r.cap("서비스 A 로그인 완료 · 사용자 alice")
        await r.hold(3.0)
        await r.scroll_to("#sso-card")
        await r.box("#sid", 4.0)
        r.cap("Keycloak SSO 세션 id (sid) 가 A 세션에 저장됩니다")
        await r.hold(4.0)
        await r.scroll_to("#jwt-result", 470)
        await r.box("#jwt-result", 4.0)
        r.cap("A 는 ID 토큰의 ES256 서명을 Keycloak 공개키로 직접 검증합니다")
        await r.hold(4.5)
        await r.scroll_top()
        await r.save()

        # ---------------- 8. SSO 로 B 연결 ----------------
        r = Rec("08_b_sso", "8. 서비스 B 연결 동작 (SSO)")
        await r.attach(page)
        r.cap("서비스 A 에 alice 로 로그인한 상태입니다")
        await r.hold(3.0)
        r.cap("같은 브라우저에서 서비스 B 로 이동합니다")
        await r.hold(1.0)
        await r.point_click("a[href='http://localhost:5002/']", pause=0.9)
        await page.wait_for_url(B + "/")
        await page.wait_for_load_state("networkidle")
        r.cap("B → Keycloak → B : 브라우저의 SSO 쿠키 덕분에 로그인 화면 없이 통과했습니다")
        await r.hold(5.0)
        await r.box("#whoami", 3.0)
        r.cap("비밀번호를 다시 입력하지 않고 서비스 B 에 alice 로 로그인되었습니다")
        await r.hold(4.0)
        await r.scroll_to("#sso-card")
        await r.box("#sid", 4.5)
        r.cap("B 의 SSO 세션 id (sid) 가 A 와 같습니다 → 같은 Keycloak 세션")
        await r.hold(4.5)
        await r.box("#sso-verdict", 4.0)
        r.cap("Keycloak 이 기존 세션을 재사용했다고 판정했습니다")
        await r.hold(4.0)
        await r.scroll_to("#jwt-result", 470)
        await r.box("#jwt-result", 4.0)
        r.cap("B 도 자기 ID 토큰(RS256) 서명을 직접 검증합니다")
        await r.hold(4.0)
        await r.scroll_top()
        await r.save()

        # ---------------- 9. 로그아웃 · 재접속 ----------------
        r = Rec("09_logout", "9. 로그아웃 · 재접속 테스트")
        await page.goto(A + "/")
        await page.wait_for_load_state("networkidle")
        await r.attach(page, "같은 브라우저")
        r.cap("서비스 A 에서 로그아웃합니다")
        await r.hold(2.0)
        await r.point_click("#logout", pause=0.9)
        await page.wait_for_url(KC_AUTH, timeout=20000)
        await page.wait_for_load_state("networkidle")
        r.cap("A 세션과 Keycloak SSO 세션이 모두 지워져 A 는 다시 로그인을 요구합니다")
        await r.hold(4.5)
        r.cap("같은 브라우저로 서비스 B (localhost:5002) 에 접속해 봅니다")
        await r.hold(2.0)
        await page.goto(B + "/")
        await page.wait_for_url(KC_AUTH)
        await page.wait_for_load_state("networkidle")
        r.cap("B 도 로그인 화면이 나옵니다 → Keycloak 이 B 세션까지 함께 끝냈습니다 (front-channel logout)")
        await r.hold(5.0)

        ctx2 = await browser.new_context(**opts)
        page2 = await ctx2.new_page()
        await page2.goto("about:blank")
        await r.attach(page2, "새 브라우저 세션 (시크릿 창)")
        r.cap("이번에는 쿠키가 하나도 없는 새 브라우저 세션(시크릿 창)으로 B 에 접속합니다")
        await r.hold(2.5)
        await page2.goto(B + "/")
        await page2.wait_for_url(KC_AUTH)
        await page2.wait_for_load_state("networkidle")
        r.cap("새 브라우저 세션에는 SSO 쿠키가 없어서 로그인 화면이 나옵니다")
        await r.hold(4.0)
        r.cap("다른 사용자 bob 으로 로그인합니다")
        await r.hold(0.8)
        r.page = page2
        await r.type_login("bob", "bob1234")
        await page2.wait_for_url(B + "/")
        await page2.wait_for_load_state("networkidle")
        await r.box("#whoami", 3.5)
        r.cap("새 세션에서는 bob 으로 따로 인증됩니다 → 세션마다 인증이 다시 필요")
        await r.hold(4.0)
        await r.save()

        await ctx2.close()
        await ctx.close()
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
