"""과제 제출용 PPT 생성 (python-pptx).

실행: .venv/bin/python scripts/build_ppt.py
입력: screenshots/*.png (scripts/capture.py 결과)
출력: presentation/암호학_SSO과제_202102279_유찬영.pptx
"""
from __future__ import annotations

import pathlib

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Emu, Inches, Pt

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
OUTDIR = ROOT / "presentation"
BUILD = OUTDIR / "_build"
OUTDIR.mkdir(exist_ok=True)
BUILD.mkdir(exist_ok=True)
OUTFILE = OUTDIR / "암호학_SSO과제_202102279_유찬영.pptx"

# ---- 팔레트: 앱 화면과 같은 색 (A 파랑, B 초록, Keycloak 호박색) ----
INK, TEXT, MUTED, LINE, SOFT, WHITE = "141B2D", "1D2433", "5D6676", "D9DEE7", "F3F5F9", "FFFFFF"
KC, KC_SOFT = "C98A00", "FFF5DA"
A, A_SOFT = "2457D6", "EAF0FF"
B, B_SOFT = "0F8A5F", "E6F6EF"
RED, RED_SOFT, OK = "C62828", "FDECEC", "14804A"
LATIN, EA, MONO = "Calibri", "맑은 고딕", "Consolas"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
TOTAL = 19
_page = 0


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


# ---------------- 텍스트 ----------------
def style_run(run, size=16, bold=False, color=TEXT, mono=False, italic=False):
    f = run.font
    f.size, f.bold, f.italic = Pt(size), bold, italic
    f.color.rgb = rgb(color)
    f.name = MONO if mono else LATIN
    rPr = run._r.get_or_add_rPr()
    for old in rPr.findall(qn("a:ea")):
        rPr.remove(old)
    ea = OxmlElement("a:ea")
    ea.set("typeface", EA)
    rPr.find(qn("a:latin")).addnext(ea)


def set_bullet(p, level=0, char="•", color=None):
    pPr = p._p.get_or_add_pPr()
    indent = 0.22 + 0.22 * level
    pPr.set("marL", str(int(Inches(indent))))
    pPr.set("indent", str(int(-Inches(0.2))))
    if color:
        clr = OxmlElement("a:buClr")
        s = OxmlElement("a:srgbClr")
        s.set("val", color)
        clr.append(s)
        pPr.append(clr)
    bu = OxmlElement("a:buChar")
    bu.set("char", char)
    pPr.append(bu)


def text(slide, x, y, w, h, paras, size=16, color=TEXT, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, mono=False, margin=0.0, space_after=4, line_spacing=None, name=None):
    """paras: str | list[str | list[(text, opts)] | dict(runs=..., bullet=True, level=0)]"""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(margin))
    fill_tf(tf, paras, size, color, bold, align, mono, space_after, line_spacing)
    return tb


def fill_tf(tf, paras, size=16, color=TEXT, bold=False, align=PP_ALIGN.LEFT, mono=False,
            space_after=4, line_spacing=None):
    if isinstance(paras, str):
        paras = [paras]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        if line_spacing:
            p.line_spacing = line_spacing
        bullet, level = False, 0
        if isinstance(para, dict):
            bullet, level = para.get("bullet", False), para.get("level", 0)
            para = para["runs"]
        runs = [(para, {})] if isinstance(para, str) else para
        for t, opts in runs:
            r = p.add_run()
            r.text = t
            style_run(r, size=opts.get("size", size), bold=opts.get("bold", bold),
                      color=opts.get("color", color), mono=opts.get("mono", mono),
                      italic=opts.get("italic", False))
        if bullet:
            set_bullet(p, level, color=runs[0][1].get("bullet_color"))


def bl(*runs, level=0):
    """bullet 문단. runs: str 또는 (text, opts)."""
    rr = [(r, {}) if isinstance(r, str) else r for r in runs]
    return {"runs": rr, "bullet": True, "level": level}


# ---------------- 도형 ----------------
def box(slide, x, y, w, h, fill=SOFT, line=None, radius=0.06, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
        line_w=1.0, name=None, dash=False):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    s.shadow.inherit = False
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(line_w)
        if dash:
            s.line.dash_style = MSO_LINE.DASH
    else:
        s.line.fill.background()
    if name:
        s.name = name
    tf = s.text_frame
    tf.word_wrap = True
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(0.12))
    return s


def box_text(slide, x, y, w, h, paras, fill=SOFT, line=None, size=14, color=TEXT, bold=False,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE, radius=0.06, mono=False, margin=0.12,
             shape=MSO_SHAPE.ROUNDED_RECTANGLE, name=None, dash=False, line_w=1.0):
    s = box(slide, x, y, w, h, fill, line, radius, shape, name=name, dash=dash, line_w=line_w)
    tf = s.text_frame
    tf.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(margin))
    fill_tf(tf, paras, size, color, bold, align, mono)
    return s


def circle_num(slide, x, y, d, label, fill, color=WHITE, size=14):
    return box_text(slide, x, y, d, d, [[(label, {"bold": True})]], fill=fill, size=size, color=color,
                    align=PP_ALIGN.CENTER, shape=MSO_SHAPE.OVAL, margin=0)


def arrow(slide, x1, y1, x2, y2, color=MUTED, width=1.5, dash=False, both=False, name=None):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    if dash:
        c.line.dash_style = MSO_LINE.DASH
    ln = c.line._get_or_add_ln()
    if both:
        h = OxmlElement("a:headEnd")
        h.set("type", "triangle")
        ln.append(h)
    t = OxmlElement("a:tailEnd")
    t.set("type", "triangle")
    ln.append(t)
    if name:
        c.name = name
    return c


# ---------------- 이미지 ----------------
def crop(src: str, box_px, out: str) -> pathlib.Path:
    p = BUILD / out
    Image.open(SHOTS / src).crop(box_px).save(p)
    return p


def stack(src: str, boxes, out: str) -> pathlib.Path:
    """한 이미지에서 여러 영역(표의 헤더와 특정 행)을 잘라 세로로 이어 붙인다."""
    im = Image.open(SHOTS / src)
    parts = [im.crop(b) for b in boxes]
    canvas = Image.new("RGB", (max(p.width for p in parts), sum(p.height for p in parts)), "white")
    y = 0
    for part in parts:
        canvas.paste(part, (0, y))
        y += part.height
    p = BUILD / out
    canvas.save(p)
    return p


def img(slide, path, x, y, w=None, h=None, fit=None, border=LINE, name=None):
    """fit=(bx,by,bw,bh) 이면 비율을 유지하며 상자 안 가운데에 맞춘다."""
    path = pathlib.Path(path)
    if not path.is_absolute():
        path = SHOTS / path
    iw, ih = Image.open(path).size
    if fit:
        bx, by, bw, bh = fit
        scale = min(bw / iw, bh / ih)
        w, h = iw * scale, ih * scale
        x, y = bx + (bw - w) / 2, by + (bh - h) / 2
    elif w and not h:
        h = w * ih / iw
    elif h and not w:
        w = h * iw / ih
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    if border:
        pic.line.color.rgb = rgb(border)
        pic.line.width = Pt(0.75)
    if name:
        pic.name = name
    return pic, (x, y, w, h)


# ---------------- 슬라이드 틀 ----------------
def new_slide(kicker=None, title=None, kicker_color=KC, dark=False, notes=""):
    global _page
    _page += 1
    s = prs.slides.add_slide(BLANK)
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = rgb(INK if dark else WHITE)
    if kicker:
        text(s, 0.6, 0.38, 9, 0.35, [[(kicker, {"bold": True})]], size=13, color=kicker_color, name="Kicker")
    if title:
        text(s, 0.6, 0.7, 12.1, 0.7, [[(title, {"bold": True})]], size=28, color=WHITE if dark else INK,
             name="Title")
    if not dark:
        text(s, 0.6, 7.0, 8, 0.3, "암호학 · Keycloak SSO 과제  |  202102279 유찬영", size=10, color=MUTED,
             name="Footer")
        text(s, 11.73, 7.0, 1.0, 0.3, f"{_page} / {TOTAL}", size=10, color=MUTED, align=PP_ALIGN.RIGHT,
             name="PageNo")
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def caption(slide, x, y, w, t, color=MUTED, size=11, h=0.3, align=PP_ALIGN.LEFT):
    return text(slide, x, y, w, h, t, size=size, color=color, align=align)


def tag(slide, x, y, label, fill, color=WHITE, w=None, size=11):
    w = w or (0.2 + 0.11 * len(label))
    return box_text(slide, x, y, w, 0.3, [[(label, {"bold": True})]], fill=fill, size=size, color=color,
                    align=PP_ALIGN.CENTER, margin=0.03, radius=0.3)


# =====================================================================
# 1. 표지
# =====================================================================
s = new_slide(dark=True, notes=(
    "암호학 과제 발표를 시작하겠습니다. Keycloak으로 두 개의 웹 서비스에 SSO를 적용하고 동작을 검증했습니다. "
    "가점 과제로 서비스 A에는 ECDSA 서명, 서비스 B에는 ECDSA Adaptor Signature를 직접 구현해 넣었습니다."))
text(s, 0.8, 1.55, 7.6, 0.4, [[("암호학 (Cryptography)  ·  박기석 교수님", {"bold": True})]], size=16, color="F2B630")
text(s, 0.8, 2.05, 7.8, 1.6, [[("Keycloak SSO 구현 및", {"bold": True})], [("동작 검증", {"bold": True})]],
     size=44, color=WHITE, space_after=0, line_spacing=1.05)
text(s, 0.8, 3.75, 7.6, 1.0, ["서비스 A  ECDSA 서명 게시판", "서비스 B  Adaptor Signature 공정 교환 마켓"],
     size=18, color="C7CEDB", space_after=2)
text(s, 0.8, 5.75, 7, 0.5, [[("202102279  유찬영", {"bold": True})]], size=20, color=WHITE)
text(s, 0.8, 6.25, 7, 0.4, "2026. 11", size=14, color="9AA3B5")
# 오른쪽: 구성 요약 그림 (Keycloak 하나에 서비스 두 개)
box_text(s, 9.0, 1.7, 3.5, 1.15, [[("Keycloak", {"bold": True, "size": 20})], "SSO 세션 · ID 토큰 서명"],
         fill="2A3350", line="F2B630", size=13, color=WHITE, align=PP_ALIGN.CENTER, line_w=1.5)
box_text(s, 8.6, 4.4, 2.0, 1.15, [[("Service A", {"bold": True, "size": 17})], "ECDSA 게시판"],
         fill="2A3350", line="6E93F0", size=12, color=WHITE, align=PP_ALIGN.CENTER, line_w=1.5)
box_text(s, 10.9, 4.4, 2.0, 1.15, [[("Service B", {"bold": True, "size": 17})], "Adaptor 마켓"],
         fill="2A3350", line="3CC08B", size=12, color=WHITE, align=PP_ALIGN.CENTER, line_w=1.5)
arrow(s, 10.2, 2.85, 9.6, 4.4, color="8E97AA", both=True)
arrow(s, 11.3, 2.85, 11.9, 4.4, color="8E97AA", both=True)
text(s, 8.6, 5.8, 4.3, 0.4, "한 번 로그인 → 두 서비스 모두 접속", size=13, color="9AA3B5", align=PP_ALIGN.CENTER)

# =====================================================================
# 2. 목차
# =====================================================================
s = new_slide("CONTENTS", "목차", notes="발표 순서입니다. 과제에서 권장한 일곱 가지 구성을 모두 포함하고, 가점 내용과 소스코드 링크를 덧붙였습니다.")
items = [
    ("01", "시스템 구성도", "Keycloak · 서비스 A · 서비스 B"),
    ("02", "구현 환경 및 Keycloak 설정", "realm, client, 토큰 서명 키"),
    ("03", "웹 서비스 A, B 구현 화면", "서명 게시판 / 공정 교환 마켓"),
    ("04", "서비스 A 로그인 동작 확인", "Keycloak 로그인 화면으로 이동"),
    ("05", "서비스 B SSO 동작 확인", "비밀번호 없이 접속, 같은 SSO 세션"),
    ("06", "로그아웃 · 재접속 테스트", "front-channel logout, 새 브라우저"),
    ("07", "SSO 동작 원리", "OIDC 흐름과 ID 토큰 서명"),
    ("08", "가점: 암호학 기술 적용", "ECDSA, Adaptor Signature 직접 구현"),
    ("09", "실습 소감 · 소스코드", "GitHub, 발표영상 링크"),
]
for i, (n, t, d) in enumerate(items):
    col, row = divmod(i, 5)
    x, y = 0.8 + col * 6.2, 1.75 + row * 1.0
    circle_num(s, x, y, 0.62, n, A if i < 7 else B, size=15)
    text(s, x + 0.85, y - 0.02, 5.0, 0.4, [[(t, {"bold": True})]], size=18, color=INK)
    text(s, x + 0.85, y + 0.36, 5.0, 0.3, d, size=13, color=MUTED)
tag(s, 7.0, 6.45, "01–07 과제 권장 구성", A, w=2.2)
tag(s, 9.35, 6.45, "08–09 가점 · 제출 정보", B, w=2.35)

# =====================================================================
# 3. 시스템 구성도
# =====================================================================
s = new_slide("01  시스템 구성도", "Keycloak 하나가 두 서비스의 로그인을 대신한다", notes=(
    "시스템은 Keycloak, 서비스 A, 서비스 B 세 개로 구성됩니다. 사용자는 브라우저로 각 서비스에 접속하고, "
    "로그인은 모두 Keycloak이 처리합니다. Keycloak은 로그인에 성공하면 브라우저에 SSO 세션 쿠키를 남기고, "
    "각 서비스는 Keycloak이 서명한 ID 토큰을 받아 자기 세션을 만듭니다. 토큰 교환과 공개키 조회는 서비스와 Keycloak이 서버끼리 직접 통신합니다."))
box_text(s, 2.6, 1.65, 4.4, 1.3, [[("Keycloak 26.8.2  (IdP)", {"bold": True, "size": 17})],
                                   "localhost:8080 · realm: crypto-sso",
                                   "SSO 세션 · ID 토큰 서명 (RS256 / ES256) · JWKS"],
         fill=KC_SOFT, line=KC, size=12, align=PP_ALIGN.CENTER, line_w=1.5, name="KC")
box_text(s, 3.75, 3.55, 2.1, 0.8, [[("사용자 브라우저", {"bold": True})], "alice / bob"],
         fill=INK, size=13, color=WHITE, align=PP_ALIGN.CENTER, name="Browser")
box_text(s, 0.6, 4.95, 3.7, 1.45, [[("Service A", {"bold": True, "size": 17})], "localhost:5001 · ECDSA 서명 게시판",
                                   "client: service-a · ID 토큰 ES256"],
         fill=A_SOFT, line=A, size=12, align=PP_ALIGN.CENTER, line_w=1.5, name="SvcA")
box_text(s, 5.3, 4.95, 3.7, 1.45, [[("Service B", {"bold": True, "size": 17})], "localhost:5002 · Adaptor 공정 교환 마켓",
                                   "client: service-b · ID 토큰 RS256"],
         fill=B_SOFT, line=B, size=12, align=PP_ALIGN.CENTER, line_w=1.5, name="SvcB")
arrow(s, 4.8, 2.95, 4.8, 3.55, color=KC, width=2, both=True)
caption(s, 4.92, 3.05, 1.9, "SSO 세션 쿠키", color=KC, size=11)
arrow(s, 4.1, 4.35, 2.9, 4.95, color=A, width=2, both=True)
arrow(s, 5.5, 4.35, 6.7, 4.95, color=B, width=2, both=True)
caption(s, 2.0, 4.3, 1.8, "302 redirect", size=11, align=PP_ALIGN.RIGHT)
caption(s, 6.35, 4.3, 1.8, "302 redirect", size=11)
arrow(s, 1.3, 4.95, 2.6, 2.6, color=A, dash=True)
arrow(s, 8.3, 4.95, 7.0, 2.6, color=B, dash=True)
caption(s, 0.55, 3.25, 1.6, "토큰 교환 · JWKS\n(서버 간 통신)", size=11, h=0.5)
caption(s, 7.6, 3.25, 1.6, "토큰 교환 · JWKS\n(서버 간 통신)", size=11, h=0.5)
for i, (t, d, c) in enumerate([
        ("인증 프로토콜", "OpenID Connect\nAuthorization Code + PKCE(S256)", A),
        ("세션 공유", "Keycloak SSO 세션 1개를\nA·B 가 함께 사용 (sid 동일)", KC),
        ("로그아웃", "RP-Initiated Logout +\nFront-channel Logout", B)]):
    y = 1.65 + i * 1.6
    box(s, 9.55, y, 3.2, 1.4, fill=SOFT)
    text(s, 9.75, y + 0.15, 2.9, 0.35, [[(t, {"bold": True})]], size=15, color=c)
    text(s, 9.75, y + 0.55, 2.9, 0.8, d, size=13, color=TEXT, space_after=0)

# =====================================================================
# 4. 구현 환경
# =====================================================================
s = new_slide("02  구현 환경", "Docker 없이 Java 17 위에서 Keycloak 을 직접 실행", notes=(
    "구현 환경입니다. Keycloak 26.8.2를 Docker 없이 Java 17로 dev 모드 실행했고, 두 서비스는 Python Flask와 Authlib로 만들었습니다. "
    "타원곡선 연산, ECDSA, Adaptor Signature는 라이브러리 없이 순수 파이썬으로 직접 구현했고, 강의 예제 숫자로 테스트했습니다."))
rows = [("IdP", "Keycloak 26.8.2 (Quarkus) · OpenJDK 17 (Temurin) · start-dev, Docker 미사용"),
        ("서비스", "Python 3.9 · Flask 3.1 · Authlib 1.6 (OIDC 클라이언트)"),
        ("암호 구현", "순수 Python: 타원곡선 연산 · ECDSA · Adaptor Signature\nAES-256-GCM 은 cryptography 라이브러리"),
        ("포트", "Keycloak 8080 · Service A 5001 · Service B 5002"),
        ("계정", "alice / alice1234 · bob / bob1234 · 관리자 admin"),
        ("검증", "pytest 13개 (강의 예제 + OpenSSL 교차 검증)\nPlaywright + Chrome 자동 시나리오 14개")]
tbl = s.shapes.add_table(len(rows), 2, Inches(0.6), Inches(1.65), Inches(7.3), Inches(4.9)).table
tbl.columns[0].width, tbl.columns[1].width = Inches(1.5), Inches(5.8)
for r, (k, v) in enumerate(rows):
    for c, val in enumerate((k, v)):
        cell = tbl.cell(r, c)
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(A_SOFT if c == 0 else (WHITE if r % 2 else SOFT))
        cell.margin_left = cell.margin_right = Inches(0.12)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = cell.text_frame
        tf.word_wrap = True
        tf.paragraphs[0].text = ""
        fill_tf(tf, val.split("\n"), size=14, color=A if c == 0 else TEXT, bold=(c == 0), space_after=0)
box(s, 8.3, 1.65, 4.45, 4.9, fill=INK)
text(s, 8.55, 1.8, 4.0, 0.35, [[("코드 구조", {"bold": True})]], size=15, color="F2B630")
text(s, 8.55, 2.25, 4.1, 4.2, [
    "common/", "  ec.py          타원곡선 연산", "  ecdsa.py       ECDSA (6강)", "  adaptor.py     Adaptor Sig (7강)",
    "  jwt_inspect.py 토큰 서명 재검증", "  oidc.py        Keycloak 연동", "service_a/       서명 게시판",
    "service_b/       공정 교환 마켓", "scripts/", "  setup_keycloak.py  설정 자동화", "  capture.py     자동 검증·캡처",
    "tests/test_crypto.py"], size=12, color="DCE2EC", mono=True, space_after=1)

# =====================================================================
# 5. Keycloak 설정
# =====================================================================
s = new_slide("02  Keycloak 설정", "realm 하나에 client 두 개, 서비스마다 다른 서명 알고리즘", notes=(
    "Keycloak 설정입니다. crypto-sso realm에 service-a와 service-b 두 client를 등록했습니다. 둘 다 confidential client이고 "
    "Authorization Code Flow에 PKCE S256을 강제했습니다. front-channel logout URL을 등록해 한쪽에서 로그아웃하면 다른 쪽도 로그아웃되게 했습니다. "
    "서비스 A의 ID 토큰은 ECDSA인 ES256, 서비스 B는 RSA인 RS256으로 서명하도록 해서 강의의 두 서명 방식을 모두 확인했습니다. "
    "이 설정은 Admin REST API를 호출하는 스크립트로 자동화했습니다."))
text(s, 0.6, 1.65, 5.2, 5.0, [
    bl(("Realm  ", {"bold": True}), "crypto-sso (Crypto SSO Lab)"),
    bl(("Client  ", {"bold": True}), "service-a, service-b · confidential"),
    bl(("Flow  ", {"bold": True}), "Standard flow + PKCE S256 강제"),
    bl(("Redirect URI  ", {"bold": True}), "http://localhost:5001/*, 5002/*"),
    bl(("Front-channel logout  ", {"bold": True}), "/frontchannel-logout (sid 포함)"),
    bl(("ID 토큰 서명  ", {"bold": True}), ("A = ES256 (ECDSA P-256)", {"color": A, "bold": True}), " · ",
       ("B = RS256 (RSA 2048)", {"color": B, "bold": True})),
    bl(("서명 키  ", {"bold": True}), "기본 RSA 키 + ecdsa-generated P-256 키 추가"),
    bl(("자동화  ", {"bold": True}), "scripts/setup_keycloak.py (Admin REST API, 반복 실행 안전)"),
], size=14, space_after=9)
text(s, 6.15, 1.6, 6.6, 0.3, [[("Clients", {"bold": True}), ("  — 등록한 두 서비스", {"color": MUTED})]], size=13)
kc_c = stack("el_kc_clients.png", [(0, 0, 2152, 84), (0, 791, 2152, 1030)], "kc_clients_rows.png")
img(s, kc_c, 6.15, 1.95, w=6.6)
text(s, 6.15, 3.3, 6.6, 0.3, [[("Realm keys", {"bold": True}), ("  — RS256 (서비스 B), ES256 (서비스 A)", {"color": MUTED})]],
     size=13)
kc_k = stack("el_kc_keys.png", [(0, 0, 2152, 106), (0, 348, 2152, 590), (0, 832, 2152, 1085)], "kc_keys_rows.png")
img(s, kc_k, 6.15, 3.65, w=6.6)
caption(s, 6.15, 5.65, 6.6, "Keycloak 관리 콘솔 › crypto-sso 에서 캡처 (설정은 setup_keycloak.py 로 생성)", size=11)

# =====================================================================
# 6. 서비스 A 구현 화면
# =====================================================================
s = new_slide("03  웹 서비스 A 구현 화면", "서비스 A: 글마다 작성자의 ECDSA 서명이 붙는 게시판", kicker_color=A, notes=(
    "서비스 A는 ECDSA 서명 게시판입니다. Keycloak으로 로그인한 사용자마다 secp256k1 키 쌍을 만들고, 글을 쓰면 그 글을 SHA-256으로 해시해 "
    "직접 구현한 ECDSA로 서명합니다. 목록에서 모든 글의 서명을 공개키로 검증해 유효 여부를 보여줍니다."))
img(s, "05_a_board_list.png", 0, 0, fit=(0.6, 1.6, 7.9, 5.2))
feats = [("Keycloak SSO 로그인", "로그인한 사용자만 글 작성 · sub 별 사용자 식별"),
         ("ECDSA 서명 (secp256k1)", "m = {id, 작성자, 본문, 시각} → SHA-256 → (r, s)"),
         ("공개키로 검증 · 변조 감지", "본문이 한 글자라도 바뀌면 검증 실패"),
         ("ID 토큰 직접 재검증", "Keycloak ES256 서명을 직접 구현한 ECDSA 로 확인"),
         ("교재 예제 재현", "6강 E23(1,1) ECDSA 예제를 같은 코드로 계산")]
for i, (t, d) in enumerate(feats):
    y = 1.65 + i * 1.03
    circle_num(s, 8.85, y + 0.05, 0.5, str(i + 1), A, size=13)
    text(s, 9.5, y, 3.3, 0.35, [[(t, {"bold": True})]], size=15, color=INK)
    text(s, 9.5, y + 0.37, 3.3, 0.6, d, size=12, color=MUTED, space_after=0)

# =====================================================================
# 7. 서비스 B 구현 화면
# =====================================================================
s = new_slide("03  웹 서비스 B 구현 화면", "서비스 B: 서로 믿지 않아도 안전하게 사고파는 마켓", kicker_color=B, notes=(
    "서비스 B는 7강에서 배운 Adaptor Signature로 공정 교환을 하는 마켓입니다. 로그인한 사용자가 구매자, 서버의 Seller Agent가 판매자, "
    "Escrow가 강의의 Ideal System 역할을 합니다. 구매 전에 결과물의 해시를 공개해 두고, 대금이 지급되는 순간 구매자가 결과물을 열 수 있게 됩니다."))
img(s, "09_b_market.png", 0, 0, fit=(0.6, 1.6, 7.9, 5.2))
feats = [("Buyer · Seller Agent · Escrow", "7강의 Client Agent / Server Agent / Ideal System"),
         ("Adaptor Signature 7단계", "PreSign → PreVerify → Adapt → Extract"),
         ("결과물 암호화", "Seller 의 비밀 t → SHA-256 → AES-256-GCM"),
         ("공격 시연", "t 없이 ŝ 제출 거부 · 위조 R 은 PreVerify 실패"),
         ("ID 토큰 직접 재검증", "Keycloak RS256 서명을 M = Sᵉ mod n 으로 확인")]
for i, (t, d) in enumerate(feats):
    y = 1.65 + i * 1.03
    circle_num(s, 8.85, y + 0.05, 0.5, str(i + 1), B, size=13)
    text(s, 9.5, y, 3.3, 0.35, [[(t, {"bold": True})]], size=15, color=INK)
    text(s, 9.5, y + 0.37, 3.3, 0.6, d, size=12, color=MUTED, space_after=0)

# =====================================================================
# 8. 서비스 A 로그인
# =====================================================================
s = new_slide("04  서비스 A 로그인 동작 확인", "로컬 세션이 없으면 Keycloak 로그인 화면으로 이동한다", notes=(
    "서비스 A에 처음 접속하면 A에는 로그인 세션이 없기 때문에 Keycloak의 인증 화면으로 리다이렉트됩니다. "
    "alice 계정으로 로그인하면 Keycloak이 인가 코드를 붙여 A로 돌려보내고, A는 토큰을 받아 ID 토큰 서명을 검증한 뒤 로그인 화면을 보여줍니다. "
    "이때 판정은 '새 인증'이고, SSO 세션 ID인 sid가 발급됩니다."))
img(s, "01_a_redirect_to_keycloak.png", 0, 0, fit=(0.6, 1.65, 5.6, 3.7))
img(s, crop("02_a_home_logged_in.png", (0, 0, 2732, 1800), "a_home_top.png"), 0, 0, fit=(7.13, 1.65, 5.6, 3.7))
arrow(s, 6.35, 3.5, 6.98, 3.5, color=A, width=2.5)
circle_num(s, 0.6, 5.6, 0.45, "1", A, size=13)
text(s, 1.2, 5.55, 5.0, 1.0, [[("localhost:5001 접속", {"bold": True})],
                              "로컬 세션 없음 → 302 → Keycloak /auth (client_id=service-a, PKCE)"],
     size=13, space_after=2)
circle_num(s, 7.13, 5.6, 0.45, "2", A, size=13)
text(s, 7.73, 5.55, 5.0, 1.0, [[("alice / alice1234 로그인", {"bold": True})],
                               "Keycloak SSO 세션 생성 → code → 토큰 교환 → A 로그인 완료"],
     size=13, space_after=2)

# =====================================================================
# 9. 서비스 B SSO
# =====================================================================
s = new_slide("05  서비스 B SSO 동작 확인", "서비스 B 는 비밀번호를 묻지 않고 바로 열린다", kicker_color=B, notes=(
    "A에 로그인한 상태에서 같은 브라우저로 서비스 B에 접속했습니다. B도 처음에는 Keycloak으로 리다이렉트하지만, 브라우저에 Keycloak SSO 쿠키가 있기 때문에 "
    "로그인 화면 없이 바로 인가 코드가 발급됩니다. 실제로 기록한 리다이렉트 경로를 오른쪽에 넣었습니다. "
    "A와 B의 sid 값이 같아서 같은 SSO 세션을 공유한다는 것을 알 수 있고, auth_time이 B의 로그인 시작 시각보다 앞서므로 비밀번호 입력 없이 기존 세션이 재사용된 것입니다."))
img(s, "el_a_sso.png", 0, 0, fit=(0.6, 1.6, 3.45, 4.75))
img(s, "el_b_sso.png", 0, 0, fit=(4.2, 1.6, 3.45, 4.75))
caption(s, 0.6, 6.4, 3.45, "서비스 A 의 SSO 정보", size=11, align=PP_ALIGN.CENTER)
caption(s, 4.2, 6.4, 3.45, "서비스 B 의 SSO 정보 (판정: SSO 세션 재사용)", size=11, align=PP_ALIGN.CENTER)
box(s, 7.95, 1.6, 4.8, 3.2, fill=INK)
text(s, 8.15, 1.72, 4.4, 0.35, [[("B 접속 시 실제 리다이렉트 경로", {"bold": True})]], size=14, color="F2B630")
text(s, 8.15, 2.15, 4.5, 2.6, [
    [("302 ", {"color": "8E97AA"}), ("localhost:5002/", {})],
    [("302 ", {"color": "8E97AA"}), ("localhost:5002/login", {})],
    [("302 ", {"color": "8E97AA"}), ("localhost:8080/…/auth", {"color": "F2B630"})],
    [("    ↳ SSO 쿠키 확인, 로그인 화면 없음", {"color": "7FE0B0"})],
    [("302 ", {"color": "8E97AA"}), ("localhost:5002/callback?code=…", {})],
    [("200 ", {"color": "7FE0B0"}), ("localhost:5002/  (alice)", {})]],
    size=12, color="DCE2EC", mono=True, space_after=3)
box_text(s, 7.95, 5.0, 4.8, 1.75, [
    [("✔  sid 동일", {"bold": True, "color": OK})], "A·B 가 같은 Keycloak SSO 세션을 공유",
    [("✔  auth_time < B 로그인 시작 시각", {"bold": True, "color": OK})], "비밀번호 입력 없이 기존 세션 재사용"],
    fill=B_SOFT, size=13, anchor=MSO_ANCHOR.MIDDLE)

# =====================================================================
# 10. Keycloak 세션
# =====================================================================
s = new_slide("05  서비스 B SSO 동작 확인", "Keycloak 에는 세션 하나에 client 두 개가 묶여 있다", kicker_color=B, notes=(
    "Keycloak 관리 콘솔의 Sessions 화면입니다. alice의 SSO 세션은 하나뿐인데, 그 세션에 service-a와 service-b 두 client가 함께 연결되어 있습니다. "
    "한 번의 로그인으로 만들어진 세션을 두 서비스가 같이 사용한다는 서버 쪽 증거입니다."))
img(s, crop("14_kc_sessions.png", (580, 195, 2732, 1100), "kc_sessions.png"), 0, 0, fit=(0.6, 1.6, 8.6, 4.2))
box_text(s, 9.5, 1.6, 3.25, 4.2, [
    [("세션 1개", {"bold": True, "size": 34, "color": KC})], "사용자 alice · REGULAR",
    "", [("Clients 2개", {"bold": True, "size": 34, "color": B})], "service-a, service-b",
    "", "한 번 로그인한 SSO 세션을 두 서비스가 함께 사용"], fill=SOFT, size=13, anchor=MSO_ANCHOR.MIDDLE)
caption(s, 0.6, 5.9, 8.6, "Keycloak 관리 콘솔 › crypto-sso › Sessions (캡처 직전 기존 세션을 모두 정리하고 시나리오 실행)", size=11)

# =====================================================================
# 11. 로그아웃
# =====================================================================
s = new_slide("06  로그아웃 테스트", "A 에서 로그아웃하면 B 도 다시 로그인을 요구한다", kicker_color=RED, notes=(
    "로그아웃 테스트입니다. 서비스 A에서 로그아웃하면 A는 자기 세션을 지우고 Keycloak의 end_session 엔드포인트를 호출합니다. "
    "Keycloak은 SSO 세션을 끝내고, front-channel logout으로 서비스 B의 로그아웃 URL을 호출해 B의 세션도 지웁니다. "
    "그 결과 B를 새로고침하면 다시 Keycloak 로그인 화면이 나타납니다. B의 이벤트 로그에 FRONTCHANNEL_LOGOUT이 기록된 것을 볼 수 있습니다."))
steps = [("A 에서 로그아웃", "A 세션 삭제 → Keycloak\nend_session 호출"),
         ("Keycloak", "SSO 세션 종료 → B 의\n/frontchannel-logout 호출"),
         ("B 재접속", "B 세션 없음 + SSO 쿠키 없음\n→ 로그인 화면")]
for i, (t, d) in enumerate(steps):
    x = 0.6 + i * 4.15
    box_text(s, x, 1.6, 3.75, 1.15, [[(t, {"bold": True, "size": 15})], d], fill=RED_SOFT if i != 1 else KC_SOFT,
             size=12, anchor=MSO_ANCHOR.MIDDLE)
    if i < 2:
        arrow(s, x + 3.78, 2.17, x + 4.12, 2.17, color=MUTED, width=2)
img(s, "19_b_after_logout_login_required.png", 0, 0, fit=(0.6, 3.0, 5.4, 3.55))
caption(s, 0.6, 6.6, 5.4, "A 로그아웃 후 localhost:5002 접속 → Keycloak 로그인 화면", size=11)
img(s, "el_b_events.png", 0, 0, fit=(6.3, 3.0, 6.45, 2.6))
caption(s, 6.3, 5.65, 6.45, "서비스 B 이벤트 로그: Keycloak 요청으로 세션 삭제(FRONTCHANNEL_LOGOUT) 후 새로 인증", size=11, h=0.5)
box_text(s, 6.3, 6.15, 6.45, 0.5, [[("재로그인 시 sid 가 바뀜 → 이전 SSO 세션은 완전히 종료됨", {"bold": True})]],
         fill=SOFT, size=12, anchor=MSO_ANCHOR.MIDDLE)

# =====================================================================
# 12. 새 세션 + 결과
# =====================================================================
s = new_slide("06  재접속 테스트 · 자동 검증 결과", "새 브라우저 세션에서는 다시 인증이 필요하다", kicker_color=RED, notes=(
    "새 브라우저 세션, 즉 시크릿 창에 해당하는 새 브라우저 컨텍스트로 서비스 B에 접속하면 SSO 쿠키가 없으므로 로그인 화면이 나타납니다. "
    "여기서 bob으로 로그인하면 bob 역시 서비스 A로 SSO 진입이 됩니다. 이 모든 시나리오는 Playwright로 실제 Chrome을 띄워 자동 실행했고, 14개 항목이 모두 통과했습니다."))
img(s, "21_new_session_login_required.png", 0, 0, fit=(0.6, 1.6, 5.0, 3.3))
caption(s, 0.6, 4.95, 5.0, "새 브라우저 컨텍스트(시크릿 창)로 B 접속 → 로그인 화면", size=11)
box_text(s, 0.6, 5.4, 5.0, 1.3, [[("14 / 14", {"bold": True, "size": 36, "color": OK})],
                                 "Playwright + Chrome 자동 검증 통과 (screenshots/results.md)"],
         fill=B_SOFT, size=12, align=PP_ALIGN.CENTER)
checks = [("A 접속 → Keycloak 로그인 화면", "04"), ("A 로그인 (alice), ES256 토큰 검증", "04"),
          ("B 접속 → 로그인 화면 없이 진입", "05"), ("A·B sid 동일 (같은 SSO 세션)", "05"),
          ("A 로그아웃 → A 재로그인 요구", "06"), ("A 로그아웃 → B 도 재로그인 요구", "06"),
          ("B 재로그인 → 새 SSO 세션 (sid 변경)", "06"), ("새 브라우저 세션 → 로그인 요구", "06"),
          ("새 세션 bob 로그인 → A 로 SSO", "06")]
tbl = s.shapes.add_table(len(checks) + 1, 3, Inches(6.0), Inches(1.6), Inches(6.75), Inches(5.1)).table
for c, wdt in enumerate((4.6, 0.9, 1.25)):
    tbl.columns[c].width = Inches(wdt)
for r, row in enumerate([("검증 항목", "절", "결과")] + [(t, n, "✅ PASS") for t, n in checks]):
    for c, val in enumerate(row):
        cell = tbl.cell(r, c)
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(INK if r == 0 else (WHITE if r % 2 else SOFT))
        cell.margin_left = cell.margin_right = Inches(0.1)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = cell.text_frame
        tf.paragraphs[0].text = ""
        fill_tf(tf, [val], size=13, bold=(r == 0 or c == 2),
                color=WHITE if r == 0 else (OK if c == 2 else TEXT), space_after=0,
                align=PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER)

# =====================================================================
# 13. SSO 동작 원리
# =====================================================================
s = new_slide("07  SSO 동작 원리", "핵심은 Keycloak 도메인에 남는 SSO 세션 쿠키", notes=(
    "SSO 동작 원리입니다. 처음 A에 접속하면 A는 브라우저를 Keycloak으로 보내고, 사용자가 비밀번호로 로그인하면 Keycloak은 SSO 세션을 만들고 "
    "브라우저에 자기 도메인의 세션 쿠키를 저장합니다. 그리고 인가 코드를 A에 넘기고, A는 서버 간 통신으로 코드를 ID 토큰으로 바꿉니다. "
    "이후 B에 접속하면 B도 브라우저를 Keycloak으로 보내는데, 이번에는 브라우저가 Keycloak 쿠키를 함께 보내므로 Keycloak은 로그인 화면 없이 바로 코드를 발급합니다. "
    "즉 각 서비스는 자기 세션을 따로 갖고, 로그인 상태는 Keycloak 한 곳에서만 관리하는 구조입니다."))
lanes = [("브라우저", 1.45, INK, WHITE), ("Service A", 3.85, A_SOFT, A), ("Keycloak", 6.25, KC_SOFT, KC),
         ("Service B", 8.65, B_SOFT, B)]
for name, cx, fill, col in lanes:
    box_text(s, cx - 0.9, 1.6, 1.8, 0.5, [[(name, {"bold": True})]], fill=fill, size=14,
             color=col if fill != INK else WHITE, align=PP_ALIGN.CENTER, line=None if fill == INK else col)
    arrow(s, cx, 2.1, cx, 6.75, color=LINE, width=1.25, dash=True).line._get_or_add_ln().remove(
        s.shapes[-1].line._get_or_add_ln().find(qn("a:tailEnd")))
X = {n: cx for n, cx, *_ in lanes}
seq = [("브라우저", "Service A", "① GET /  (로컬 세션 없음)", MUTED, False),
       ("브라우저", "Keycloak", "② 302 → /auth  (state · nonce · PKCE)", MUTED, False),
       ("Keycloak", "브라우저", "③ 비밀번호 로그인 → SSO 세션 쿠키 저장", KC, False),
       ("브라우저", "Service A", "④ /callback?code=…", MUTED, False),
       ("Service A", "Keycloak", "⑤ code + verifier → ID 토큰 (서버 간)", A, True),
       ("브라우저", "Service B", "⑥ B 접속 → 302 → Keycloak", MUTED, False),
       ("브라우저", "Keycloak", "⑦ SSO 쿠키 확인 → 로그인 화면 없이 code", OK, False),
       ("Keycloak", "Service B", "⑧ /callback → 토큰 교환 → B 로그인", B, True)]
for i, (a, b, label, col, dash) in enumerate(seq):
    y = 2.6 + i * 0.53
    x1, x2 = X[a], X[b]
    arrow(s, x1, y, x2, y, color=col, width=2 if col != MUTED else 1.5, dash=dash)
    lx = min(x1, x2)
    text(s, lx + 0.08, y - 0.31, abs(x2 - x1) + 1.6, 0.3, [[(label, {"bold": col in (OK, KC)})]], size=11,
         color=col if col != MUTED else TEXT)
for i, (t, d) in enumerate([("SSO 쿠키는 Keycloak 에만", "로그인 상태는 Keycloak 도메인 쿠키 하나로 관리 (③ → ⑦)"),
                            ("서비스 세션은 각자", "A·B 는 자기 세션 쿠키(a_session, b_session)를 따로 가짐"),
                            ("신뢰의 근거는 서명", "ID 토큰을 Keycloak 개인키로 서명, 서비스는 JWKS 공개키로 검증")]):
    y = 1.6 + i * 1.72
    box(s, 9.85, y, 2.9, 1.55, fill=SOFT)
    text(s, 10.0, y + 0.12, 2.65, 0.35, [[(t, {"bold": True})]], size=14, color=INK)
    text(s, 10.0, y + 0.52, 2.65, 1.0, d, size=12, color=MUTED, space_after=0)

# =====================================================================
# 14. ID 토큰 서명 = 강의
# =====================================================================
s = new_slide("07  SSO 동작 원리 · 강의 연결", "ID 토큰 서명을 강의에서 배운 공식으로 다시 검증했다", notes=(
    "SSO에서 서비스가 Keycloak을 믿는 근거는 ID 토큰의 디지털 서명입니다. 서비스 A의 토큰은 ES256, 즉 P-256 곡선의 ECDSA로 서명되어 있어서 "
    "6강에서 배운 ECDSA 검증 공식으로 직접 확인했습니다. 서비스 B의 토큰은 RS256이라 2강의 RSA 공식 M = S^e mod n을 계산해 "
    "PKCS#1 패딩과 해시가 일치하는지 확인했습니다. 서명은 위변조를 막을 뿐 내용을 숨기지는 않으므로, 실제 서비스에서는 HTTPS가 함께 필요합니다."))
img(s, "el_a_jwt.png", 0, 0, fit=(0.6, 1.6, 3.6, 5.1))
img(s, "el_b_jwt.png", 0, 0, fit=(9.15, 1.6, 3.6, 5.1))
box_text(s, 4.45, 1.6, 4.45, 2.4, [
    [("Service A · ES256", {"bold": True, "color": A, "size": 15})],
    [("ECDSA (P-256) + SHA-256  →  6강 p.21–22", {"size": 12, "color": MUTED})],
    [("w = s⁻¹,  u₁ = e·w,  u₂ = r·w", {"mono": True})],
    [("X = u₁G + u₂Q,  x₁ mod n == r ?", {"mono": True})]], fill=A_SOFT, size=13, anchor=MSO_ANCHOR.MIDDLE)
box_text(s, 4.45, 4.15, 4.45, 2.0, [
    [("Service B · RS256", {"bold": True, "color": B, "size": 15})],
    [("RSA PKCS#1 v1.5 + SHA-256  →  2강 p.27–31", {"size": 12, "color": MUTED})],
    [("M = Sᵉ mod n", {"mono": True})],
    [("M == 00 01 FF…FF 00 ‖ DigestInfo ‖ H ?", {"mono": True})]], fill=B_SOFT, size=13, anchor=MSO_ANCHOR.MIDDLE)
caption(s, 4.45, 6.25, 4.45, "서명은 위변조 방지일 뿐 암호화가 아님 → 실서비스는 HTTPS 필요 (2강 p.22)", size=11, h=0.5)

# =====================================================================
# 15. 가점 A
# =====================================================================
s = new_slide("08  가점 ① 서비스 A · ECDSA", "직접 구현한 ECDSA 로 글을 서명하고 변조를 잡아낸다", kicker_color=A, notes=(
    "가점 첫 번째, 서비스 A의 ECDSA입니다. 6강의 KeyGen, Sign, Verify 공식을 secp256k1 곡선 위에서 그대로 구현했습니다. "
    "글을 쓰면 서명이 붙고 검증에 성공합니다. 공격자가 서명은 그대로 두고 본문만 바꾸면 해시 e가 달라져서 검증 결과 v가 r과 달라지고, 검증이 실패합니다. "
    "구현이 맞는지 확인하려고 OpenSSL 기반 cryptography 라이브러리와 서로 서명을 검증하는 테스트도 통과시켰습니다. "
    "또 6강 교재 예제를 계산해 보니 슬라이드의 404 mod 7 계산이 6이 아니라 5라서 X가 (13,16)이 맞다는 것도 확인했습니다."))
box(s, 0.6, 1.6, 5.4, 3.35, fill=INK)
text(s, 0.82, 1.72, 5.0, 0.35, [[("6강 ECDSA (secp256k1)", {"bold": True})]], size=15, color="F2B630")
text(s, 0.82, 2.15, 5.1, 2.8, [
    [("KeyGen ", {"color": "8E97AA"}), ("d ∈ [1, n−1],  Q = d·G", {})],
    [("Sign   ", {"color": "8E97AA"}), ("e = SHA-256(m) mod n", {})],
    [("       ", {}), ("(x, y) = k·G,  r = x mod n", {})],
    [("       ", {}), ("s = k⁻¹(e + d·r) mod n", {})],
    [("Verify ", {"color": "8E97AA"}), ("w = s⁻¹, u₁ = e·w, u₂ = r·w", {})],
    [("       ", {}), ("X = u₁G + u₂Q,  x₁ mod n == r", {})]], size=13, color="DCE2EC", mono=True, space_after=4)
box_text(s, 0.6, 5.1, 5.4, 1.6, [
    [("구현 검증", {"bold": True, "size": 14})],
    bl("6강 E23(1,1) 예제: Q = (13,7), 서명 (6, 2) 재현"),
    bl("슬라이드 오류 발견: 404 mod 7 = 5 → X = (13,16)"),
    bl("OpenSSL(cryptography) 과 서명·검증 교차 확인")], fill=A_SOFT, size=12, anchor=MSO_ANCHOR.TOP)
img(s, "el_a_post_ok.png", 6.3, 1.6, w=6.45)
img(s, "el_a_post_tampered.png", 6.3, 2.62, w=6.45)
img(s, "el_a_verify_fail.png", 0, 0, fit=(6.3, 3.75, 3.1, 2.95))
box_text(s, 9.6, 3.75, 3.15, 2.95, [
    [("변조 공격", {"bold": True, "color": RED, "size": 15})],
    "서명은 그대로, 본문만 수정",
    "→ e 가 바뀌어 v ≠ r",
    [("→ 검증 실패", {"bold": True, "color": RED})],
    [("개인키 d 없이는 새 서명을 만들 수 없음 (ECDLP)", {"size": 11, "color": MUTED})]],
    fill=RED_SOFT, size=13, anchor=MSO_ANCHOR.MIDDLE)

# =====================================================================
# 16. 가점 B 프로토콜
# =====================================================================
s = new_slide("08  가점 ② 서비스 B · Adaptor Signature", "대금이 지급되는 순간 복호화 키 t 가 드러나게 설계", kicker_color=B, notes=(
    "가점 두 번째, 7강의 ECDSA Adaptor Signature입니다. 구매자가 먼저 Escrow에 돈을 맡기고, 판매자는 비밀값 t로 statement T를 만들어 보냅니다. "
    "구매자는 R = kT로 pre-signature ŝ를 만들어 보내고, 판매자는 구매자 개인키 없이 ŝK = eG + rQ로 이를 검증한 뒤 t로 암호화한 결과물을 보냅니다. "
    "판매자가 대금을 받으려면 s = ŝ·t⁻¹로 완성한 서명을 Escrow에 내야 하고, Escrow가 이를 공개하는 순간 구매자는 t = ŝ·s⁻¹로 t를 얻어 결과물을 복호화합니다. "
    "그래서 돈이 나가면 결과물도 반드시 받게 되는 원자성이 보장됩니다."))
lane_def = [("Buyer", A_SOFT, A, 1.6), ("Seller", KC_SOFT, KC, 3.05), ("Escrow", SOFT, MUTED, 4.5)]
for name, fill, col, y in lane_def:
    box(s, 0.6, y, 12.15, 1.3, fill=fill)
    text(s, 0.72, y + 0.45, 1.0, 0.4, [[(name, {"bold": True})]], size=15, color=col)
chips = [(0, "① 예치", "Escrow 에\n대금 잠금"), (1, "② Setup", "t 선택\nT = t·G 전달"),
         (0, "③ PreSign", "R = k·T\nŝ = k⁻¹(e+rd)"), (1, "④ PreVerify", "ŝK = eG+rQ\n→ Enc_t(결과물)"),
         (1, "⑤ Adapt", "s = ŝ·t⁻¹\n(r, s) 제출"), (2, "⑥ 검증·지급", "ECDSA 검증\n대금 지급, s 공개"),
         (0, "⑦ Extract", "t = ŝ·s⁻¹\n결과물 복호화")]
prev = None
for i, (lane, t, d) in enumerate(chips):
    x = 1.85 + i * 1.57
    y = lane_def[lane][3] + 0.12
    col = lane_def[lane][2]
    box_text(s, x, y, 1.45, 1.06, [[(t, {"bold": True, "size": 12, "color": col})], [(d, {"size": 10.5})]],
             fill=WHITE, line=col, size=11, align=PP_ALIGN.CENTER, margin=0.05, line_w=1.25)
    if prev:
        px, py = prev
        arrow(s, px + 1.45, py + 0.53, x, y + 0.53, color=MUTED, width=1.25)
    prev = (x, y)
box_text(s, 0.6, 6.0, 12.15, 0.75, [[("Seller 가 대금을 받으려고 s 를 공개하는 순간 Buyer 는 t 를 얻는다 → ", {}),
                                      ("돈이 나가면 결과물도 받는다 (Atomicity, 7강 p.5)", {"bold": True, "color": B})]],
         fill=B_SOFT, size=15, align=PP_ALIGN.CENTER)

# =====================================================================
# 17. 가점 B 결과
# =====================================================================
s = new_slide("08  가점 ② 서비스 B · 실행 결과", "정상 거래는 복호화까지 성공, 부정행위는 모두 거부", kicker_color=B, notes=(
    "실행 결과입니다. 정상 거래에서는 구매자가 공개된 s로 t를 복원했고, t·G가 T와 같은지 확인한 뒤 AES-GCM으로 결과물을 복호화했습니다. "
    "복호화한 결과물의 해시가 구매 전에 공개된 commitment와 일치해 약속한 결과물임도 확인했습니다. "
    "부정행위 시연으로, 판매자가 t 없이 pre-signature를 그대로 제출하면 유효한 ECDSA 서명이 아니어서 Escrow가 거부합니다. "
    "구매자가 R을 위조하면 판매자의 PreVerify에서 DLEQ 증명과 등식 검증이 실패해 거래가 중단됩니다."))
img(s, "el_b_step7.png", 0.6, 1.6, w=6.25)
caption(s, 0.6, 1.6 + 6.25 / 3.21 + 0.05, 6.25, "⑦ Extract: 공개된 s 로 t 복원 → AES-GCM 복호화 → commitment 일치", size=11)
_, (_, sy, _, sh) = img(s, "el_b_step4.png", 0, 0, fit=(0.6, 4.0, 6.25, 2.35))
caption(s, 0.6, sy + sh + 0.05, 6.25, "④ PreVerify 통과 (ŝK = eG + rQ, π_DLEQ) → t 로 암호화한 결과물 전달", size=11)
img(s, "el_b_cheat.png", 7.15, 1.6, w=5.6)
caption(s, 7.15, 1.6 + 5.6 / 6.84 + 0.05, 5.6, "공격 ① Seller 가 t 없이 ŝ 를 제출 → Escrow 거부", color=RED, size=11)
img(s, "el_b_forged_preverify.png", 7.15, 2.95, w=5.6)
caption(s, 7.15, 2.95 + 5.6 / 2.79 + 0.05, 5.6, "공격 ② Buyer 가 R 위조 → PreVerify(ŝK, π_DLEQ) 실패 → 거래 중단",
        color=RED, size=11)
box_text(s, 7.15, 5.55, 5.6, 1.15, [
    [("pytest: 정상 흐름 · low-s 정규화 · 위조 R 거부", {"bold": True})],
    [("7강 슬라이드에 없는 π_DLEQ 는 Chaum–Pedersen 증명으로 구현", {"size": 12, "color": MUTED})]],
    fill=SOFT, size=13)

# =====================================================================
# 18. 소감
# =====================================================================
s = new_slide("09  실습 소감", "로그인 버튼 뒤에서 일어나는 암호학을 직접 확인했다", notes=(
    "실습 소감입니다. (발표자가 자신의 경험에 맞게 수정하세요.)"))
cards = [("SSO 를 직접 만들어 보며", A, A_SOFT,
          ["로그인 상태가 서비스가 아니라 Keycloak 쿠키 하나에 있다는 것을 리다이렉트 기록으로 확인했다",
           "로그아웃은 로그인보다 까다로웠다. front-channel logout 이 없으면 B 의 세션이 그대로 남는다"]),
         ("강의 내용과의 연결", KC, KC_SOFT,
          ["Keycloak 이 발급한 토큰의 서명을 2강 RSA, 6강 ECDSA 공식으로 직접 검증하니 수업 내용이 실제로 쓰이는 곳이 보였다",
           "교재 예제를 코드로 다시 계산하다가 슬라이드의 계산 실수(404 mod 7)를 찾기도 했다"]),
         ("Adaptor Signature 를 구현하며", B, B_SOFT,
          ["서명 하나로 '돈과 결과물의 동시 교환'을 보장하는 아이디어가 인상적이었다",
           "슬라이드에 없는 DLEQ 증명과 low-s 처리처럼, 실제 구현에는 추가로 고려할 점이 많았다"])]
for i, (t, col, fill, lines) in enumerate(cards):
    x = 0.6 + i * 4.1
    box(s, x, 1.6, 3.85, 3.45, fill=fill)
    circle_num(s, x + 0.25, 1.85, 0.55, str(i + 1), col, size=15)
    text(s, x + 0.95, 1.9, 2.8, 0.5, [[(t, {"bold": True})]], size=16, color=INK)
    text(s, x + 0.25, 2.65, 3.4, 2.3, [bl(l) for l in lines], size=13, color=TEXT, space_after=10)
box_text(s, 0.6, 5.3, 12.15, 1.05, [
    [("가장 크게 배운 점  ", {"bold": True, "color": KC}),
     ("SSO 의 신뢰는 결국 디지털 서명 위에 서 있다. 서비스는 비밀번호를 모른 채 Keycloak 의 서명만 확인해 사용자를 믿는다.", {})]],
    fill=INK, size=15, color=WHITE, anchor=MSO_ANCHOR.MIDDLE, margin=0.25)
caption(s, 0.6, 6.5, 12, "※ 소감은 초안입니다. 발표자의 경험에 맞게 수정하세요.", size=11)

# =====================================================================
# 19. 소스코드 / 링크
# =====================================================================
s = new_slide(dark=True, notes="소스코드는 GitHub에 올렸고, 실행 방법과 검증 결과는 README에 정리했습니다. 감사합니다.")
text(s, 0.8, 0.9, 11, 0.5, [[("SOURCE CODE · LINKS", {"bold": True})]], size=14, color="F2B630")
text(s, 0.8, 1.35, 11, 0.9, [[("소스코드 및 발표영상", {"bold": True})]], size=36, color=WHITE)
for i, (label, val, col) in enumerate([("GitHub", "https://github.com/  (저장소 주소 추가 예정)", "6E93F0"),
                                       ("YouTube 발표영상", "(링크 추가 예정)", "FF6B6B")]):
    y = 2.65 + i * 1.15
    box(s, 0.8, y, 7.6, 0.95, fill="232C45")
    text(s, 1.05, y + 0.12, 3.0, 0.35, [[(label, {"bold": True})]], size=14, color=col)
    text(s, 1.05, y + 0.46, 7.2, 0.4, val, size=16, color=WHITE)
box(s, 0.8, 5.1, 7.6, 1.55, fill="232C45")
text(s, 1.05, 5.22, 7.2, 1.4, [[("실행 방법", {"bold": True, "color": "F2B630"})],
                               [("scripts/run_all.sh", {"mono": True}), ("   Keycloak + 설정 + 서비스 A·B", {"color": "9AA3B5"})],
                               [("scripts/capture.py", {"mono": True}), ("   SSO 검증 자동 실행 · 캡처", {"color": "9AA3B5"})],
                               [(".venv/bin/pytest -q", {"mono": True}), ("   암호 모듈 테스트", {"color": "9AA3B5"})]],
     size=13, color=WHITE, space_after=3)
for i, (big, small, col) in enumerate([("14 / 14", "SSO 자동 검증", "7FE0B0"), ("13 / 13", "암호 단위 테스트", "7FE0B0"),
                                       ("7 단계", "Adaptor Signature 프로토콜 구현", "F2B630")]):
    y = 2.65 + i * 1.35
    text(s, 9.0, y, 3.8, 0.7, [[(big, {"bold": True})]], size=36, color=col)
    text(s, 9.0, y + 0.7, 3.8, 0.4, small, size=14, color="9AA3B5")

assert _page == TOTAL, _page
prs.save(OUTFILE)
print("saved", OUTFILE)
