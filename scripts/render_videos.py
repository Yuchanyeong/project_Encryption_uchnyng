"""슬라이드 7·8·9 용 시연 영상 합성 (2단계: timeline.json + 프레임 -> mp4).

scripts/record_videos.py 가 남긴 videos/raw/<name>/ 를 읽어 1920x1080 / 30fps 영상을 만든다.

  ┌ 주소창 (현재 URL, 새 브라우저 세션이면 어두운 시크릿 창 색) ─────────┐  56px
  │ 실제 브라우저 화면 1600x745 CSS px -> 1920x894                       │
  │   + 커서 · 클릭 링 · 강조 박스 · 오른쪽 "이동 경로" 패널(302 포함)    │ 894px
  └ 자막 띠 (영상 제목 + 자막, Noto Sans CJK KR) ────────────────────────┘ 130px

실행: python scripts/render_videos.py            (전부)
      python scripts/render_videos.py 08_b_sso   (하나만)
결과: videos/<name>.mp4, videos/posters/<name>.png (PPT 포스터 프레임)
필요: Pillow, numpy, ffmpeg
"""
from __future__ import annotations

import bisect
import json
import math
import pathlib
import subprocess
import sys
from functools import lru_cache
from urllib.parse import urlsplit

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "videos" / "raw"
OUT = ROOT / "videos"

W, H, FPS = 1920, 1080, 30
TOP = 56                       # 주소창 높이
PAGE_W, PAGE_H = 1920, 894     # 브라우저 화면 (record_videos.py: 1600x745 x 1.2)
BAND_Y = TOP + PAGE_H          # 자막 띠 시작 (950)
BAND_H = H - BAND_Y            # 130

AMBER = (232, 163, 23)
HOSTS = {  # host:port -> (표시 이름, 색)
    "localhost:5001": ("A", (37, 99, 235)),
    "localhost:5002": ("B", (21, 128, 61)),
    "localhost:8080": ("Keycloak", (75, 85, 99)),
}
# 포스터 프레임: 이 번호의 자막이 나온 뒤 1.2초 시점
POSTER_CAPTION = {"07_a_login": 5, "08_b_sso": 4, "09_logout": 3}

# ---------------------------------------------------------------- 글꼴
_FONT_CANDIDATES = {
    "bold": [("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 1),
             ("/System/Library/Fonts/AppleSDGothicNeo.ttc", 6)],
    "regular": [("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 1),
                ("/System/Library/Fonts/AppleSDGothicNeo.ttc", 0)],
    "mono": [("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 6),
             ("/System/Library/Fonts/Menlo.ttc", 0)],
}


@lru_cache(maxsize=None)
def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    for path, idx in _FONT_CANDIDATES[kind]:
        if pathlib.Path(path).exists():
            return ImageFont.truetype(path, size, index=idx)
    raise SystemExit(f"글꼴 없음: {kind} (Noto Sans CJK KR 설치 필요)")


def tw(f: ImageFont.FreeTypeFont, s: str) -> int:
    return int(f.getlength(s))


def ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def fade(t: float, t0: float, t1: float, d: float = 0.25) -> float:
    """t0~t1 사이 1, 앞뒤 d 초 동안 서서히."""
    if t < t0 or t > t1:
        return 0.0
    return min(1.0, (t - t0) / d, (t1 - t) / d)


# ---------------------------------------------------------------- URL 표시
def host_path(url: str) -> tuple[str, str, str]:
    u = urlsplit(url)
    if u.scheme not in ("http", "https"):
        return "", url, ""
    rest = u.path + (("?" + u.query) if u.query else "")
    return f"{u.scheme}://", u.netloc, rest


def nav_label(url: str) -> tuple[str, tuple, str]:
    """이동 경로 패널용 짧은 이름: (서버, 색, 경로)."""
    u = urlsplit(url)
    name, color = HOSTS.get(u.netloc, (u.netloc, (75, 85, 99)))
    p = u.path
    for long, short in (("/realms/crypto-sso/protocol/openid-connect/", "/"),
                        ("/realms/crypto-sso/login-actions/", "/")):
        if p.startswith(long):
            p = "/" + p[len(long):]
    if p == "/callback" and "code=" in u.query:
        p = "/callback?code=…"
    return name, color, p


# ---------------------------------------------------------------- 고정 레이어
@lru_cache(maxsize=64)
def top_bar(url: str, scene: str, incognito: bool) -> Image.Image:
    bg = (53, 54, 58) if incognito else (222, 225, 230)
    pill = (32, 33, 36) if incognito else (255, 255, 255)
    dim = (154, 160, 166) if incognito else (110, 116, 124)
    strong = (232, 234, 237) if incognito else (32, 33, 36)
    im = Image.new("RGB", (W, TOP), bg)
    d = ImageDraw.Draw(im)
    for i, c in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((20 + i * 24, 21, 34 + i * 24, 35), fill=c)
    badge_w = 0
    if scene:
        fb = font("bold", 20)
        badge_w = tw(fb, scene) + 36
    x0, x1 = 110, W - 24 - (badge_w + 16 if badge_w else 0)
    d.rounded_rectangle((x0, 9, x1, TOP - 9), radius=19, fill=pill)
    d.ellipse((x0 + 16, 19, x0 + 34, 37), outline=dim, width=2)          # (i) 아이콘
    d.line((x0 + 25, 26, x0 + 25, 32), fill=dim, width=2)
    d.point((x0 + 25, 23), fill=dim)
    scheme, host, rest = host_path(url)
    f = font("regular", 21)
    x, y, limit = x0 + 48, 14, x1 - 20
    for part, col in ((scheme, dim), (host, strong), (rest, dim)):
        if not part:
            continue
        while part and x + tw(f, part) > limit:
            part = part[:-2] + "…" if len(part) > 2 else ""
            if part.endswith("……"):
                part = part[:-1]
        d.text((x, y), part, font=f, fill=col)
        x += tw(f, part)
    if badge_w:
        bx = W - 24 - badge_w
        d.rounded_rectangle((bx, 11, bx + badge_w, TOP - 11), radius=17,
                            fill=(95, 99, 104) if incognito else AMBER)
        d.text((bx + 18, 14), scene, font=font("bold", 20), fill=(255, 255, 255))
    return im


def wrap_caption(text: str, f: ImageFont.FreeTypeFont, maxw: int) -> list[str]:
    if tw(f, text) <= maxw:
        return [text]
    words = text.split(" ")
    best = None
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        m = max(tw(f, a), tw(f, b))
        if best is None or m < best[0]:
            best = (m, [a, b])
    return best[1]


@lru_cache(maxsize=64)
def band(title: str, caption: str) -> Image.Image:
    im = Image.new("RGB", (W, BAND_H), (15, 23, 42))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 4), fill=AMBER)
    d.text((32, 14), title, font=font("bold", 20), fill=(245, 185, 66))
    if caption:
        maxw = W - 160
        for size in (40, 36, 33):
            f = font("bold", size)
            lines = wrap_caption(caption, f, maxw)
            if all(tw(f, ln) <= maxw for ln in lines):
                break
        lh = int(size * 1.35)
        y = 4 + (BAND_H - 4 + 20 - lh * len(lines)) // 2
        for ln in lines:
            d.text(((W - tw(f, ln)) // 2, y), ln, font=f, fill=(255, 255, 255))
            y += lh
    return im


@lru_cache(maxsize=1)
def cursor_img() -> Image.Image:
    s = 2  # 2배로 그린 뒤 줄여 계단 현상 줄임
    im = Image.new("RGBA", (28 * s, 40 * s), (0, 0, 0, 0))
    pts = [(1, 1), (1, 30), (8, 23), (13, 35), (18, 33), (13, 21), (23, 21)]
    ImageDraw.Draw(im).polygon([(x * s, y * s) for x, y in pts], fill=(255, 255, 255, 255),
                               outline=(0, 0, 0, 255), width=2 * s)
    return im.resize((28, 40), Image.LANCZOS)


@lru_cache(maxsize=64)
def nav_panel(rows: tuple, n_vis: int) -> Image.Image:
    """rows: ((status, url), ...) 중 앞 n_vis 줄까지 보이는 이동 경로 패널 (폭은 전체 기준)."""
    fh, fr, fs = font("bold", 21), font("regular", 20), font("regular", 17)
    items = []
    for status, url in rows:
        name, color, path = nav_label(url)
        note = ""
        if name == "Keycloak" and path == "/auth":
            note = "로그인 화면 표시" if status == 200 else "로그인 화면 없이 code 발급"
        elif name == "Keycloak" and path == "/authenticate":
            note = "비밀번호 확인 → SSO 세션 생성, code 발급"
        elif name == "Keycloak" and path == "/logout":
            note = "SSO 세션 종료"
        items.append((status, name, color, path, note))
    rh = 50
    width = max(300, max(max(82 + tw(fh, n) + 10 + tw(fr, p), 82 + tw(fs, "→ " + nt)) + 18
                             for _, n, _, p, nt in items))
    items = items[:n_vis]
    height = 58 + sum(rh + (22 if it[4] else 0) for it in items) + 10
    im = Image.new("RGBA", (width + 12, height + 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, 8, width + 6, height + 8), radius=16, fill=(0, 0, 0, 60))      # 그림자
    d.rounded_rectangle((0, 0, width, height), radius=16, fill=(255, 255, 255, 246),
                        outline=(203, 213, 225, 255), width=2)
    d.text((18, 12), "이동 경로 (HTTP 응답)", font=font("bold", 20), fill=(71, 85, 105))
    d.line((16, 48, width - 16, 48), fill=(226, 232, 240), width=2)
    y = 58
    for status, name, color, path, note in items:
        bc = (217, 119, 6) if 300 <= status < 400 else (22, 163, 74)
        d.rounded_rectangle((16, y + 8, 70, y + 38), radius=8, fill=bc)
        d.text((24, y + 9), str(status), font=font("bold", 19), fill=(255, 255, 255))
        d.text((82, y + 6), name, font=fh, fill=color)
        d.text((82 + tw(fh, name) + 10, y + 7), path, font=fr, fill=(30, 41, 59))
        y += rh
        if note:
            d.text((82, y - 10), "→ " + note, font=fs, fill=(100, 116, 139))
            y += 22
    return im


@lru_cache(maxsize=8)
def scene_card(text: str) -> Image.Image:
    f1, f2 = font("bold", 46), font("regular", 26)
    sub = "쿠키가 하나도 없는 상태에서 시작합니다"
    w = max(tw(f1, text), tw(f2, sub)) + 120
    im = Image.new("RGBA", (w, 190), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, 189), radius=24, fill=(32, 33, 36, 235), outline=AMBER + (255,), width=3)
    d.text(((w - tw(f1, text)) // 2, 36), text, font=f1, fill=(255, 255, 255))
    d.text(((w - tw(f2, sub)) // 2, 116), sub, font=f2, fill=(203, 213, 225))
    return im


# ---------------------------------------------------------------- 타임라인 해석
class Timeline:
    def __init__(self, name: str):
        self.name = name
        self.dir = RAW / name
        t = json.loads((self.dir / "timeline.json").read_text())
        self.title = t["title"]
        self.end = t["end"]
        self.frames = t["frames"]
        self.ft = [f[0] for f in self.frames]
        self.caps = t["captions"]
        self.urls = t["url"]
        self.scenes = t["scene"] or [[0.0, ""]]
        self.boxes = t["boxes"]
        self.clicks = t["clicks"]
        # 302 연쇄를 한 묶음(burst)으로: 1.6초 안에 이어진 이동
        self.bursts: list[list] = []
        for ev in t["nav"]:
            if self.bursts and ev[0] - self.bursts[-1][-1][0] < 1.6:
                self.bursts[-1].append(ev)
            else:
                self.bursts.append([ev])
        # 커서 경로: (출발 시각, 도착 시각, 목표 x, y)
        self.moves = [(c[0], c[0] + 0.55, c[1], c[2]) for c in self.clicks if c[3] == "move"]
        self.taps = [(c[0], c[1], c[2]) for c in self.clicks if c[3] == "click"]

    @staticmethod
    def at(seq: list, t: float, default=None):
        cur = default
        for ev in seq:
            if ev[0] <= t:
                cur = ev
            else:
                break
        return cur

    def frame_name(self, t: float) -> str:
        i = max(bisect.bisect_right(self.ft, t) - 1, 0)
        return self.frames[i][1]

    def caption(self, t: float) -> tuple[str, float]:
        c = self.at(self.caps, t)
        return (c[1], c[0]) if c else ("", 0.0)

    def prev_caption(self, t0: float) -> str:
        prev = [c for c in self.caps if c[0] < t0]
        return prev[-1][1] if prev else ""

    def url(self, t: float) -> str:
        u = self.at(self.urls, t)
        return u[1] if u else "about:blank"

    def scene(self, t: float) -> tuple[str, int]:
        idx = 0
        for i, s in enumerate(self.scenes):
            if s[0] <= t:
                idx = i
        return self.scenes[idx][1], idx

    def cursor(self, t: float):
        if not self.moves or t < self.moves[0][0]:
            return None
        x, y = W * 0.62, PAGE_H * 0.7
        for t0, t1, tx, ty in self.moves:
            if t < t0:
                break
            k = ease((t - t0) / (t1 - t0))
            x, y = x + (tx - x) * k, y + (ty - y) * k
        return x, y


@lru_cache(maxsize=4)
def page_frame(path: str) -> Image.Image:
    im = Image.open(path).convert("RGB")
    if im.size != (PAGE_W, PAGE_H):
        im = im.resize((PAGE_W, PAGE_H), Image.LANCZOS)
    return im


def compose(tl: Timeline, t: float) -> Image.Image:
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    scene, sidx = tl.scene(t)
    incog = "새 브라우저" in scene or "시크릿" in scene
    canvas.paste(page_frame(str(tl.dir / "frames" / tl.frame_name(t))), (0, TOP))
    canvas.paste(top_bar(tl.url(t), "시크릿 창" if incog else scene, incog), (0, 0))

    # 자막 띠 (0.25초 크로스페이드)
    cap, c0 = tl.caption(t)
    cur = band(tl.title, cap)
    if t - c0 < 0.25:
        cur = Image.blend(band(tl.title, tl.prev_caption(c0)), cur, ease((t - c0) / 0.25))
    canvas.paste(cur, (0, BAND_Y))

    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)

    # 강조 박스 (살짝 맥동)
    for t0, t1, x, y, w, h, col in tl.boxes:
        a = fade(t, t0, t1)
        if a <= 0:
            continue
        rgb = tuple(int(col[i:i + 2], 16) for i in (1, 3, 5))
        pad = 8 + 3 * math.sin((t - t0) * 2 * math.pi / 1.2)
        box = (x - pad, TOP + y - pad, x + w + pad, TOP + y + h + pad)
        d.rounded_rectangle(box, radius=10, fill=rgb + (int(34 * a),))
        d.rounded_rectangle((box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4), radius=13,
                            outline=rgb + (int(90 * a),), width=5)
        d.rounded_rectangle(box, radius=10, outline=rgb + (int(255 * a),), width=5)

    # 클릭 링
    for t0, x, y in tl.taps:
        k = (t - t0) / 0.6
        if 0 <= k <= 1:
            r = 12 + 34 * ease(k)
            d.ellipse((x - r, TOP + y - r, x + r, TOP + y + r), outline=AMBER + (int(235 * (1 - k)),), width=6)

    # 이동 경로 패널
    for bi, burst in enumerate(tl.bursts):
        t0 = burst[0][0]
        stagger = 0.35
        t_show_end = t0 + stagger * len(burst) + 5.0
        if bi + 1 < len(tl.bursts):
            t_show_end = min(t_show_end, tl.bursts[bi + 1][0][0] - 0.05)
        a = fade(t, t0, t_show_end, 0.3)
        if a <= 0:
            continue
        rows = tuple((s, u) for _, s, u in burst)
        n_vis = min(len(rows), int((t - t0) / stagger) + 1)
        panel = nav_panel(rows, n_vis).copy()
        panel.putalpha(panel.getchannel("A").point(lambda v: int(v * a)))
        over.alpha_composite(panel, (W - panel.width - 6, TOP + 64))

    # 새 브라우저 세션 카드
    if sidx > 0 and scene:
        s0 = tl.scenes[sidx][0]
        a = fade(t, s0, s0 + 2.6, 0.3)
        if a > 0:
            card = scene_card(scene).copy()
            card.putalpha(card.getchannel("A").point(lambda v: int(v * a)))
            over.alpha_composite(card, ((W - card.width) // 2, TOP + (PAGE_H - card.height) // 2 - 40))

    # 커서
    pos = tl.cursor(t)
    if pos:
        over.alpha_composite(cursor_img(), (int(pos[0]) - 2, TOP + int(pos[1]) - 2))

    canvas.paste(over, (0, 0), over)
    return canvas


def render(name: str) -> pathlib.Path:
    tl = Timeline(name)
    dur = tl.end + 0.6
    n = int(round(dur * FPS))
    OUT.mkdir(exist_ok=True)
    (OUT / "posters").mkdir(exist_ok=True)
    mp4 = OUT / f"{name}.mp4"
    k = POSTER_CAPTION.get(name)
    poster_t = tl.caps[k][0] + 1.2 if k is not None and k < len(tl.caps) else dur / 2
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-vf", f"fade=in:st=0:d=0.4,fade=out:st={dur - 0.5:.2f}:d=0.5",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(mp4)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    poster_done = False
    for i in range(n):
        t = i / FPS
        im = compose(tl, t)
        if not poster_done and t >= poster_t:
            im.save(OUT / "posters" / f"{name}.png")
            poster_done = True
        ff.stdin.write(np.asarray(im, dtype=np.uint8).tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit(f"ffmpeg 실패: {name}")
    print(f"  {mp4.relative_to(ROOT)}  {dur:.1f}s  ({n} frames)")
    return mp4


def main() -> None:
    names = sys.argv[1:] or sorted(p.name for p in RAW.iterdir() if (p / "timeline.json").exists())
    for name in names:
        render(name)


if __name__ == "__main__":
    main()
