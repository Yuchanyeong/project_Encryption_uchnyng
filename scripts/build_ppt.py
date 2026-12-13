"""과제 제출용 PPT 생성 (python-pptx). 디자인: 인천대 템플릿 (블록체인 최종발표와 같은 양식).

실행: .venv/bin/python scripts/build_ppt.py
입력: screenshots/*.png (scripts/capture.py 결과)
출력: presentation/암호학_SSO과제_202102279_유찬영.pptx
"""
from __future__ import annotations

import pathlib
import re

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Emu, Inches, Pt

from pptx_math import add_equation

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
OUTDIR = ROOT / "presentation"
BUILD = OUTDIR / "_build"
OUTDIR.mkdir(exist_ok=True)
BUILD.mkdir(exist_ok=True)
OUTFILE = OUTDIR / "암호학_SSO과제_202102279_유찬영.pptx"
ASSETS = OUTDIR / "assets"

# ---- 팔레트: 인천대 남색 템플릿 ----
INK, TEXT, MUTED, LINE, SOFT, WHITE = "03489B", "262626", "595959", "D9D9D9", "ECF1F8", "FFFFFF"
NAVY, NAVY2, GREY = "03489B", "004080", "F2F2F2"
KC, KC_SOFT = "595959", "F2F2F2"
A, A_SOFT = "03489B", "ECF1F8"
B, B_SOFT = "2E75B6", "EAF2FA"
RED, RED_SOFT, OK = "C0392B", "FBE9E4", "1F7A4D"
LATIN, MONO = "Arial", "Consolas"

prs = Presentation(str(ASSETS / "template_inu.pptx"))
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
LAYOUT = prs.slide_layouts[0]
TOTAL = 17
_page = 0


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


# ---------------- 텍스트 ----------------
def style_run(run, size=16, bold=False, color=TEXT, mono=False, italic=False, baseline=0):
    f = run.font
    f.size, f.bold, f.italic = Pt(size), bold, italic
    f.color.rgb = rgb(color)
    f.name = MONO if mono else LATIN
    if baseline:                       # 아래첨자 -25000 / 위첨자 30000
        run._r.get_or_add_rPr().set("baseline", str(baseline))


def var(name, **opts):
    """문장 속 변수: var("d_U") -> d(기울임) + U(아래첨자),  v("ŝ"), v("k^-1")."""
    base, sub, sup = name, None, None
    if "_" in base:
        base, sub = base.split("_", 1)
    if "^" in base:
        base, sup = base.split("^", 1)
    runs = [(base, {**opts, "italic": True})]
    if sub:
        runs.append((sub, {**opts, "italic": sub.isalpha(), "baseline": -25000}))
    if sup:
        runs.append((sup.replace("-", "−"), {**opts, "baseline": 30000}))
    return runs


def eq(slide, x, y, w, h, src, size=16, color=TEXT, align="ctr", anchor="ctr", bold=False):
    """PowerPoint 수식 개체 (scripts/pptx_math.py). src 는 작은 LaTeX 문법."""
    return add_equation(slide, x, y, w, h, src, size=size, color=color, align=align, anchor=anchor, bold=bold,
                        out_dir=BUILD)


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
                      italic=opts.get("italic", False), baseline=opts.get("baseline", 0))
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
def new_slide(kicker=None, title=None, kicker_color=None, dark=False, notes="", bar=None):
    """인천대 양식: 상단 남색 바 + 흰 제목 + 우측 INU 로고, 우측 하단 쪽 번호."""
    global _page
    _page += 1
    s = prs.slides.add_slide(LAYOUT)
    for ph in list(s.placeholders):
        ph._element.getparent().remove(ph._element)
    bar = bar or (re.sub(r"^\d+\s+", "", kicker) if kicker else None)
    if bar:
        box(s, -0.03, -0.04, 13.38, 1.19, fill=NAVY, shape=MSO_SHAPE.RECTANGLE, name="TitleBar")
        text(s, 0.27, 0.23, 11.4, 0.92, [[(bar, {"bold": True})]], size=32, color=WHITE,
             anchor=MSO_ANCHOR.MIDDLE, name="Title")
        s.shapes.add_picture(str(ASSETS / "inu_logo.png"), Inches(11.80), Inches(-0.02), Inches(1.50), Inches(1.14))
        tb = text(s, 10.22, 6.94, 2.91, 0.38, [[(str(_page), {"italic": True})]], size=16, color=TEXT,
                  align=PP_ALIGN.RIGHT, name="PageNo")
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def caption(slide, x, y, w, t, color=MUTED, size=11, h=0.3, align=PP_ALIGN.LEFT):
    return text(slide, x, y, w, h, t, size=size, color=color, align=align)


def tag(slide, x, y, label, fill, color=WHITE, w=None, size=11):
    w = w or (0.2 + 0.11 * len(label))
    return box_text(slide, x, y, w, 0.3, [[(label, {"bold": True})]], fill=fill, size=size, color=color,
                    align=PP_ALIGN.CENTER, margin=0.03, radius=0.3)


def ox_table(s, rows, x, y, widths, row_h, size=13, first_col_fill=SOFT, last_col_fill=None):
    """레퍼런스 양식 표: 남색 헤더, O(남색)/X(빨강)."""
    tbl = s.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)),
                             Inches(row_h * len(rows))).table
    for c, w in enumerate(widths):
        tbl.columns[c].width = Inches(w)
    for r, row in enumerate(rows):
        tbl.rows[r].height = Inches(row_h)
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.fill.solid()
            if r == 0:
                fill = NAVY
            elif c == 0:
                fill = first_col_fill
            elif last_col_fill and c == len(widths) - 1:
                fill = last_col_fill
            else:
                fill = WHITE
            cell.fill.fore_color.rgb = rgb(fill)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            tf.paragraphs[0].text = ""
            col = WHITE if r == 0 else (NAVY if val.startswith("O") else (RED if val == "X" else TEXT))
            fill_tf(tf, [val], size=size, bold=(r == 0 or c == 0 or val.startswith("O")), color=col,
                    space_after=0, align=PP_ALIGN.CENTER)
    return tbl


# ---------------- 아이콘 ----------------
ICONS = ASSETS / "icons"


def ico(slide, name, x, y, d, color="w"):
    slide.shapes.add_picture(str(ICONS / f"{name}_{color}.png"), Inches(x), Inches(y), Inches(d), Inches(d))


def badge(slide, name, x, y, d, fill=NAVY, color="w"):
    """원 안의 아이콘 (덱 전체의 반복 모티프)."""
    box(slide, x, y, d, d, fill=fill, shape=MSO_SHAPE.OVAL)
    pad = d * 0.22
    ico(slide, name, x + pad, y + pad, d - 2 * pad, color)


def icon_row(slide, name, x, y, w, title, desc, fill=NAVY, d=0.62, tsize=16, dsize=12):
    badge(slide, name, x, y, d, fill=fill)
    text(slide, x + d + 0.2, y - 0.02, w - d - 0.2, 0.36, [[(title, {"bold": True})]], size=tsize, color=NAVY)
    text(slide, x + d + 0.2, y + 0.33, w - d - 0.2, 0.5, desc, size=dsize, color=MUTED, space_after=0)


def pill(slide, x, y, label, fill, color=WHITE, w=None, size=10):
    w = w or (0.18 + 0.095 * len(label))
    return box_text(slide, x, y, w, 0.26, [[(label, {"bold": True})]], fill=fill, size=size, color=color,
                    align=PP_ALIGN.CENTER, margin=0.02, radius=0.5)


# =====================================================================
# 1. 표지 (인천대 양식)
# =====================================================================
s = new_slide(notes=(
    '안녕하세요, 202102279 유찬영입니다. 이번 암호와 인증 과제로 Keycloak을 이용해 두 웹 서비스에 SSO를 적용하고, 두 서비스에는 각각 수업에서 배운 암호 기술을 적용했습니다. 서비스 A는 전자제품 쇼핑몰, 서비스 B는 디지털 중고거래 안전결제 서비스입니다. '))
box(s, -0.02, 5.83, 13.38, 1.79, fill=NAVY, shape=MSO_SHAPE.RECTANGLE)
card = box(s, 0.78, 0.82, 11.83, 5.76, fill=WHITE, shape=MSO_SHAPE.RECTANGLE)
eff = OxmlElement("a:effectLst")
sh = OxmlElement("a:outerShdw")
for k, v in (("blurRad", "546523"), ("dist", "253565"), ("dir", "3120000"), ("algn", "tl"), ("rotWithShape", "0")):
    sh.set(k, v)
clr = OxmlElement("a:prstClr"); clr.set("val", "black")
al = OxmlElement("a:alpha"); al.set("val", "40000"); clr.append(al); sh.append(clr); eff.append(sh)
card._element.spPr.append(eff)
s.shapes.add_picture(str(ASSETS / "emblem.png"), Inches(10.47), Inches(0.89), Inches(2.08), Inches(1.79))
text(s, 1.50, 2.2, 9.0, 1.7, [[("암호와 인증 프로젝트", {"bold": True, "size": 22})],
                               [("Keycloak SSO 와 암호 기술을 적용한 두 웹 서비스", {"bold": True, "size": 30})]],
     color=NAVY, anchor=MSO_ANCHOR.BOTTOM, space_after=6)
ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(1.50), Inches(3.98), Inches(8.6), Inches(3.98))
ln.line.color.rgb = rgb("7F7F7F"); ln.line.width = Pt(1)
text(s, 1.55, 4.2, 8.2, 1.1, [[("Date : 2026-12-15", {"bold": True})], [("Presenter :  유찬영 (202102279)", {"bold": True})]],
     size=16, color="000000", space_after=6)
text(s, 0.95, 6.15, 9.5, 0.4, "Department of Computer Science & Engineering, Incheon National University.",
     size=14, color="A6A6A6")

# =====================================================================
# 목차
# =====================================================================
s = new_slide(bar="목차", notes="발표 순서입니다. 기획 배경과 구성, Keycloak 설정을 먼저 말씀드리고, 두 서비스와 각 서비스의 암호화 기능을 설명한 뒤 SSO 동작을 확인하겠습니다.")
agenda = [("1", "기획 배경", "왜 서비스 A, B를 만드는가"),
          ("2", "시스템 구성도", "두 서비스와 Keycloak 연결"),
          ("3", "구현 환경 · 코드 구조", ""),
          ("4", "Keycloak 설정", "기본 설정 · 추가한 설정"),
          ("5", "서비스 A · 전자제품 쇼핑몰", "배송정보 ECDH · 주문서 ECDSA"),
          ("6", "서비스 B · 디지털 중고거래 안전결제", "Adaptor Signature"),
          ("7", "서비스 A 로그인 동작", ""),
          ("8", "서비스 B 연결 동작", ""),
          ("9", "로그아웃 · 재접속 테스트", ""),
          ("10", "SSO 동작 원리 · 실습 소감", "")]
for i, (n, t, d) in enumerate(agenda):
    col, row = divmod(i, 5)
    x, y = 0.9 + col * 6.2, 1.6 + row * 1.02
    box_text(s, x, y, 0.62, 0.62, [[(n, {"bold": True})]], fill=NAVY, color=WHITE, size=16,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=MSO_SHAPE.OVAL, margin=0)
    text(s, x + 0.85, y + (0.0 if (d or n == "8") else 0.12), 5.0, 0.4, [[(t, {"bold": True})]], size=18, color=NAVY)
    if d:
        text(s, x + 0.85, y + 0.38, 5.0, 0.3, d, size=12, color=MUTED)

# =====================================================================
# 2. 기획 배경
# =====================================================================
s = new_slide(bar="1. 기획 배경", notes=(
    '교재의 SSO 데모처럼 서로 독립된 두 웹 서비스를 만들고, 로그인만 Keycloak으로 묶었습니다. 그리고 각 서비스가 실제로 겪는 문제를 하나씩 골라 암호 기술로 해결했습니다. 서비스 A는 전자제품 쇼핑몰입니다. 쇼핑몰 DB에는 이름, 전화번호, 배송지가 쌓이는데, 2025년 쿠팡에서는 3370만 명의 이름, 전화번호, 배송지 주소, 공동현관 출입번호까지 유출됐고, 개인정보위가 4000억 원이 넘는 과징금을 부과했습니다. 서비스 B는 기프티콘, 모바일 티켓, 게임 아이템 코드 같은 디지털 상품의 중고거래 안전결제 서비스입니다. 2024년 경찰에 신고된 중고거래 사기는 10만 건이 넘고 피해액은 3340억 원인데, 주된 수법은 선입금을 받고 잠적하는 먹튀입니다. 코드는 한 번 보여 주면 끝이라 누가 먼저 줄지가 문제이고, 이미 쓴 기프티콘 바코드를 파는 사기도 있습니다.\n따라서 저는, A는 배송정보를 판매자만 읽을 수 있도록, B는 돈과 코드가 동시에 교환될 수 있도록, 하면서 동시에 두 서비스를 통합하는 SSO를 구현해보려고 합니다.'))
text(s, 0.45, 1.40, 7.30, 0.45, [[("문제", {"bold": True})]], size=20, color=NAVY)
box_text(s, 0.45, 1.95, 7.30, 1.60, [
    [("①  쇼핑몰 DB 가 털리면 배송지 · 연락처가 그대로 샌다", {"bold": True, "size": 16, "color": NAVY})],
    "주문할 때마다 이름 · 전화번호 · 주소 · 공동현관 비밀번호가 쇼핑몰 DB 에 평문으로 쌓임",
    "2025년 쿠팡 : 3370만 명의 이름 · 전화번호 · 배송지 · 공동현관 출입번호 유출"],
    fill=SOFT, size=12, anchor=MSO_ANCHOR.MIDDLE, margin=0.2)
tag(s, 6.55, 2.02, "서비스 A", A, w=1.05)
box_text(s, 0.45, 3.70, 7.30, 1.75, [
    [("②  디지털 중고거래 : 돈 먼저? 코드 먼저?", {"bold": True, "size": 16, "color": NAVY})],
    "기프티콘 · 모바일 티켓 · 게임 아이템 코드는 한 번 보여 주면 끝 → 먼저 주는 쪽이 손해",
    "2024년 중고거래 사기 신고 10만 건 · 피해 3340억 원, 주 수법은 선입금 먹튀",
    "이미 쓴 기프티콘 바코드 · 가짜 코드를 파는 사기도 있음"],
    fill=SOFT, size=12, anchor=MSO_ANCHOR.MIDDLE, margin=0.2)
tag(s, 6.55, 3.77, "서비스 B", B, w=1.05)
# 실제 뉴스 캡처 (사용자가 직접 넣은 이미지, assets/news_13.png · news_14.png)
s.shapes.add_picture(str(ASSETS / "news_13.png"), Emu(7332568), Emu(1472504), Inches(3.6102788713910763), Inches(3.389650043744532))
s.shapes.add_picture(str(ASSETS / "news_14.png"), Emu(8457881), Emu(2864447), Inches(3.6336821959755032), Inches(2.5374015748031495))
box_text(s, 0.45, 5.70, 12.45, 0.90, [[("목표 : A는 배송정보를 판매자만 읽게, B는 돈과 코드가 동시에 교환되게 하며 두 서비스는 Keycloak으로 한 번만 로그인", {"bold": True})]],
         fill=NAVY, size=15, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# =====================================================================
# 시스템 구성도
# =====================================================================
s = new_slide(bar="2. 시스템 구성도", notes=(
    "시스템은 Keycloak, 서비스 A, 서비스 B 세 개로 구성됩니다. 사용자는 브라우저로 각 서비스에 접속하고, 로그인은 모두 Keycloak이 처리합니다. "
    "Keycloak은 로그인에 성공하면 브라우저에 SSO 세션 쿠키를 남기고, 각 서비스는 Keycloak이 서명한 ID 토큰을 받아 자기 세션을 만듭니다. "
    "SSO 교재 데모의 쇼핑몰 A와 B처럼 두 서비스는 서로 데이터를 주고받지 않고, 공유하는 것은 Keycloak 로그인 하나뿐입니다."))
# Keycloak
box(s, 4.65, 1.5, 4.05, 1.25, fill=SOFT, line=NAVY, line_w=1.5, radius=0.12)
badge(s, "key", 4.85, 1.72, 0.8)
text(s, 5.85, 1.68, 2.8, 0.45, [[("Keycloak  (IdP)", {"bold": True})]], size=20, color=NAVY)
text(s, 5.85, 2.15, 2.8, 0.4, "realm crypto-sso  ·  :8080", size=12, color=MUTED)
# 브라우저
box(s, 5.6, 3.5, 2.15, 0.85, fill=NAVY, radius=0.5)
ico(s, "browser", 5.8, 3.65, 0.55)
text(s, 6.45, 3.62, 1.25, 0.6, [[("브라우저", {"bold": True})]], size=15, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
arrow(s, 6.67, 2.75, 6.67, 3.5, color=NAVY, width=2, both=True)
text(s, 6.82, 2.92, 2.2, 0.35, [[("SSO 세션 쿠키", {"bold": True})]], size=11, color=NAVY)
# 서비스 A, B
for x, icon, title, sub, sig in [(0.6, "shoppingcart", "서비스 A · 전자제품 쇼핑몰", ":5001  ·  ID 토큰 ES256", ["lock", "signature"]),
                                 (8.75, "package", "서비스 B · 디지털 중고거래 안전결제", ":5002  ·  ID 토큰 RS256", ["arrowsexchange", "hash"])]:
    box(s, x, 4.9, 4.0, 1.6, fill=WHITE, line=NAVY, line_w=1.5, radius=0.12)
    badge(s, icon, x + 0.22, 5.12, 0.8)
    text(s, x + 1.2, 5.05, 2.75, 0.75, [[(title, {"bold": True})]], size=15, color=NAVY)
    text(s, x + 1.2, 5.75, 2.75, 0.3, sub, size=11, color=MUTED)
    for k, nm in enumerate(sig):
        ico(s, nm, x + 1.2 + k * 0.42, 6.08, 0.32, "n")
arrow(s, 5.6, 4.1, 3.1, 4.9, color=NAVY, width=2, both=True)
arrow(s, 7.75, 4.1, 10.25, 4.9, color=NAVY, width=2, both=True)
caption(s, 3.0, 4.05, 1.8, "302 redirect", size=11, color=MUTED)
caption(s, 8.6, 4.05, 1.8, "302 redirect", size=11, color=MUTED)
arrow(s, 2.0, 4.9, 4.65, 2.3, color=MUTED, width=1.25, dash=True)
arrow(s, 11.3, 4.9, 8.7, 2.3, color=MUTED, width=1.25, dash=True)
caption(s, 1.0, 3.05, 2.6, "토큰 교환 · JWKS\n(서버 간 통신)", size=11, h=0.5)
caption(s, 9.85, 3.05, 2.6, "토큰 교환 · JWKS\n(서버 간 통신)", size=11, h=0.5)
# A ↔ B 연결 없음
ico(s, "circlex", 6.0, 5.4, 0.42, "m")
text(s, 6.5, 5.3, 2.1, 0.6, [[("A ↔ B 연결 없음", {"bold": True})], "로그인만 Keycloak 공유"], size=11, color=MUTED,
     space_after=0)
box_text(s, 0.6, 1.55, 3.6, 0.55, [[("OIDC Authorization Code + PKCE", {"bold": True})]], fill=GREY, size=12,
         color=NAVY, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
box_text(s, 9.15, 1.55, 3.6, 0.55, [[("로그아웃 : front-channel logout", {"bold": True})]], fill=GREY, size=12,
         color=NAVY, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)

# =====================================================================
# 구현 환경 · 코드 구조
# =====================================================================
s = new_slide(bar="3. 구현 환경 · 코드 구조", notes=(
    "구현 환경입니다. Keycloak 26.8.2를 Docker 없이 Java 17로 실행했고, 두 서비스는 Python Flask와 Authlib로 만들었습니다. "
    "타원곡선 연산, ECDH, ECDSA, Adaptor Signature는 라이브러리 없이 강의 공식 그대로 직접 구현했고, 강의 예제 숫자로 단위 테스트를 했습니다. "
    "오른쪽은 코드 구조입니다. 암호 모듈은 타원곡선 연산이 5강, ECDH와 ECDSA가 6강, Adaptor Signature가 7강, 토큰 서명 재검증이 2강 RSA와 6강 ECDSA 내용입니다."))
for i, (icon, t, d) in enumerate([
        ("key", "Keycloak 26.8.2", "Java 17 위에서 직접 실행 (Docker 없이)"),
        ("brandpython", "Python 3.9 · Flask · Authlib", "두 서비스와 OIDC 클라이언트"),
        ("math", "암호 알고리즘 직접 구현", "타원곡선 · ECDH · ECDSA · Adaptor Signature")]):
    icon_row(s, icon, 0.6, 1.9 + i * 1.5, 5.2, t, d)
box(s, 6.35, 1.45, 6.55, 5.3, fill=GREY, radius=0.05)
tree = [(0, "folder", "common/", "공통 암호 · 인증 모듈", None),
        (1, "filecode", "ec.py", "타원곡선 점 연산", None),
        (1, "filecode", "e2e.py", "ECDH + AES-GCM", None),
        (1, "filecode", "ecdsa.py", "ECDSA 서명 · 검증", None),
        (1, "filecode", "adaptor.py", "Adaptor Signature", None),
        (1, "filecode", "jwt_inspect.py", "ID 토큰 서명 재검증", None),
        (1, "filecode", "oidc.py", "Keycloak 로그인 · 로그아웃", ("SSO", "595959")),
        (0, "folder", "service_a/", "전자제품 쇼핑몰", ("A", A)),
        (0, "folder", "service_b/", "디지털 중고거래 안전결제", ("B", B)),
        (0, "folder", "scripts/", "Keycloak 설정 · 자동 검증", None),
        (0, "folder", "tests/", "강의 예제 단위 테스트", None)]
for i, (lv, icon, name, desc, tg) in enumerate(tree):
    y = 1.68 + i * 0.45
    x = 6.6 + lv * 0.42
    if lv:
        ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(6.72), Inches(y + 0.16), Inches(x - 0.03), Inches(y + 0.16))
        ln.line.color.rgb = rgb("B4BFCF"); ln.line.width = Pt(1)
    ico(s, icon, x, y, 0.32, "n")
    text(s, x + 0.42, y - 0.02, 2.2, 0.36, [[(name, {"bold": lv == 0})]], size=13, color=NAVY if lv == 0 else TEXT,
         mono=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 9.35, y - 0.02, 2.75, 0.36, desc, size=12, color=MUTED, anchor=MSO_ANCHOR.MIDDLE)
    if tg:
        pill(s, 12.1, y + 0.03, tg[0], tg[1], w=0.62)
ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(6.72), Inches(2.04), Inches(6.72), Inches(4.09))
ln.line.color.rgb = rgb("B4BFCF"); ln.line.width = Pt(1)

# =====================================================================
# 4. Keycloak 설정
# =====================================================================
s = new_slide(bar="4. Keycloak 설정", notes=(
    "Keycloak 설정은 SSO 교재의 순서를 그대로 따랐습니다. realm을 만들고, 두 서비스를 client로 등록해 Client ID와 Secret을 받고, redirect URI를 등록했습니다. "
    "여기에 몇 가지를 추가했습니다. 인가 코드 요청에 state와 PKCE를 붙였고, 한쪽에서 로그아웃하면 다른 서비스 세션도 지워지도록 front-channel logout을 등록했습니다. "
    "또 서비스 A의 ID 토큰은 ES256, 서비스 B는 RS256으로 서명하게 해서, 각 서비스가 받은 토큰의 서명을 6강 ECDSA와 2강 RSA 공식으로 직접 다시 검증했습니다. "
    "설정은 Admin REST API를 호출하는 스크립트로 자동화했습니다."))
for x, icon, head, col, rows in [
        (0.6, "settings", "기본 설정", NAVY,
         [("settings", "Realm 생성", "crypto-sso  (Issuer …/realms/crypto-sso)"),
          ("users", "Client 2개 등록", "service-a · service-b  /  Client ID + Secret"),
          ("login", "Redirect URI", "/callback, 로그아웃 후 / 로 복귀")]),
        (6.85, "plus", "추가한 설정", B,
         [("route", "state + PKCE", "인가 코드 가로채기 · CSRF 방지"),
          ("logout", "front-channel logout", "A 에서 로그아웃 → B 세션도 삭제"),
          ("certificate", "토큰 서명 ES256 · RS256", "받은 ID 토큰을 ECDSA · RSA 공식으로 직접 검증"),
          ("terminal2", "설정 자동화", "setup_keycloak.py (Admin REST API)")])]:
    box(s, x, 1.45, 5.9, 0.55, fill=col, radius=0.3)
    ico(s, icon, x + 0.2, 1.52, 0.4)
    text(s, x + 0.72, 1.45, 5.0, 0.55, [[(head, {"bold": True})]], size=16, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
    for i, (ic, t, d) in enumerate(rows):
        icon_row(s, ic, x + 0.1, 2.25 + i * 0.8, 5.8, t, d, fill=col, d=0.5, tsize=14, dsize=11)
img(s, stack("el_kc_clients.png", [(0, 0, 2152, 84), (0, 791, 2152, 1030)], "kc_clients_rows.png"), 0, 0,
    fit=(0.7, 5.05, 5.7, 1.1))
caption(s, 0.7, 6.2, 5.7, "Keycloak 관리 콘솔 : 등록한 두 client", size=11)
img(s, stack("el_kc_keys.png", [(0, 0, 2152, 106), (0, 106, 2152, 348), (0, 796, 2152, 1050)], "kc_keys_rows.png"), 0, 0,
    fit=(6.95, 5.45, 5.7, 1.0))
caption(s, 6.95, 6.48, 5.7, "Realm keys : RS256 (B) · ES256 (A)", size=11)

# =====================================================================
# 5. 서비스 A · 전자제품 쇼핑몰
# =====================================================================
s = new_slide(bar="5. 서비스 A · 전자제품 쇼핑몰", notes=('서비스 A는 전자제품 쇼핑몰입니다. 사용자는 상품을 고르고 수량과 배송 정보를 입력해 주문합니다. 이 쇼핑몰에서 보여 드릴 기능은 세 가지입니다. 배송 정보를 판매자만 열 수 있게 암호화하는 것, 주문서에 서명을 붙여 금액 조작과 부인을 막는 것, 그리고 쇼핑몰 DB와 판매자 화면에서 각각 무엇이 보이는지 비교하는 것입니다. 이어서 두 암호 기능을 차례로 설명하겠습니다.'))
img(s, crop("03b_a_order_form.png", (320, 170, 2410, 1360), "03b_crop.png"), 0, 0, fit=(0.6, 1.5, 7.6, 5.25))
for hy, hicon, head, rows in [(1.5, "handclick", "할 수 있는 것", [
          ('shoppingcart', '상품 고르고 주문', '노트북 · 이어폰 · 모니터, 수량 선택'),
          ('truckdelivery', '배송 정보 입력', '받는 사람 · 전화 · 주소 · 공동현관 비밀번호')]),
        (3.55, "devicedesktopanalytics", "소개 기능", [
          ('lock', '배송정보 암호화  → 5-1', '판매자만 열 수 있음 (ECDH)'),
          ('signature', '주문서 서명  → 5-2', '금액 조작 · 주문 부인 방지 (ECDSA)'),
          ('database', '쇼핑몰 DB · 판매자 화면', '누가 무엇을 볼 수 있는지 비교')])]:
    ico(s, hicon, 8.55, hy + 0.02, 0.36, "n")
    text(s, 9.0, hy, 3.8, 0.4, [[(head, {"bold": True})]], size=15, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
    for i, (ic, t, d) in enumerate(rows):
        icon_row(s, ic, 8.6, hy + 0.55 + i * 0.78, 4.3, t, d, fill=A, d=0.5, tsize=14, dsize=11)

# =====================================================================
# 가점 ① ECDH
# =====================================================================
s = new_slide(bar="5-1. 서비스 A 암호화 ① 배송정보 ECDH", notes=(
    "서비스 A의 배송정보 유출 문제는 6강의 ECDH로 해결했습니다. 주문자는 자기 개인키 d_U와 판매자 공개키 Q_S를 곱하고, 판매자는 자기 개인키 d_S와 주문자 공개키 Q_U를 곱합니다. "
    "두 값은 d_U d_S G로 같은 점이 되고, 이 점의 x 좌표를 SHA-256에 넣어 AES 키를 만들었습니다. 슬라이드에는 어느 좌표를 키로 쓸지 나와 있지 않아서 이렇게 정했습니다. "
    "배송 정보를 AES-GCM으로 암호화하고, 주문 번호와 금액을 추가 인증 데이터로 묶었습니다. 아래 왼쪽처럼 쇼핑몰 DB에는 암호문만 있고, 오른쪽처럼 판매자만 배송 정보를 열 수 있습니다. "
    "DB를 훔친 공격자가 공개키 두 개만으로 공유키를 구하려면 ECDLP를 풀어야 합니다. 데모에서는 판매자 키도 같은 서버에 있으므로, 정확히는 쇼핑몰 DB에 평문이 없다는 뜻입니다."))
badge(s, "user", 0.6, 1.5, 0.85)
text(s, 1.6, 1.48, 2.6, 0.9, [[("주문자", {"bold": True, "size": 17, "color": NAVY})], [("개인키 ", {}), *var("d_U"), ("  ·  공개키 ", {}), *var("Q_U")]],
     size=12, color=MUTED, space_after=2)
badge(s, "truckdelivery", 11.9, 1.5, 0.85)
text(s, 9.1, 1.48, 2.65, 0.9, [[("판매자 (배송센터)", {"bold": True, "size": 17, "color": NAVY})], [("개인키 ", {}), *var("d_S"), ("  ·  공개키 ", {}), *var("Q_S")]],
     size=12, color=MUTED, align=PP_ALIGN.RIGHT, space_after=2)
box(s, 4.35, 1.5, 4.65, 0.85, fill=SOFT, line=NAVY, line_w=1.25)
eq(s, 4.35, 1.53, 4.65, 0.48, r"S=d_U Q_S=d_S Q_U", size=19, color=NAVY)
eq(s, 4.35, 1.99, 4.65, 0.32, r"=d_U d_S G\ \ \text{(같은 점)}", size=12, color=MUTED)
arrow(s, 3.95, 1.93, 4.33, 1.93, color=NAVY, width=2)
arrow(s, 9.4, 1.93, 9.02, 1.93, color=NAVY, width=2)
arrow(s, 6.67, 2.35, 6.67, 2.68, color=NAVY, width=2)
badge(s, "key", 6.37, 2.7, 0.6)
eq(s, 3.3, 2.7, 2.95, 0.6, r"K=\mathrm{SHA-256}(x_S)", size=16, color=NAVY, align="r")
arrow(s, 6.99, 3.0, 7.43, 3.0, color=NAVY, width=2)
badge(s, "lock", 7.45, 2.7, 0.6)
eq(s, 8.15, 2.7, 4.6, 0.6, r"C=\mathrm{AES-GCM}_K(\text{배송정보})", size=16, color=NAVY, align="l")
for x, icon, color, t, d in [(0.6, "eyeoff", "r", "쇼핑몰 DB · 공격자 시점", [("배송정보 암호문만", {})]),
                             (6.85, "eye", "g", "판매자 시점", [*var("d_S"), (" 로 복호화 → 송장", {})])]:
    ico(s, icon, x, 3.62, 0.38, color)
    text(s, x + 0.48, 3.58, 5.4, 0.46, [[(t + "   ", {"bold": True, "color": RED if color == "r" else OK}),
                                         *[(tt, {**o, "color": MUTED}) for tt, o in d]]],
         size=13, anchor=MSO_ANCHOR.MIDDLE)
img(s, "el_a_db_view.png", 0, 0, fit=(0.6, 4.12, 5.9, 2.7))
img(s, "el_a_seller_view.png", 0, 0, fit=(6.85, 4.12, 5.9, 2.7))

# =====================================================================
# 가점 ② ECDSA
# =====================================================================
s = new_slide(bar="5-2. 서비스 A 암호화 ② 주문서 ECDSA 서명", notes=(
    "서비스 A의 금액 조작과 주문 부인 문제는 6강의 ECDSA로 해결했습니다. 서명 대상은 주문 번호, 주문자, 상품, 수량, 금액, 그리고 배송정보 암호문의 SHA-256입니다. "
    "암호화한 뒤 서명하는 구조라서, 배송 정보를 모르는 쇼핑몰도 서명은 검증할 수 있습니다. "
    "DB를 장악한 공격자가 암호문을 1비트 바꾸거나 금액을 1/10로 바꾸면 복호화와 서명 검증이 모두 실패합니다. 개인키 없이는 새 서명을 만들 수 없기 때문입니다. "
    "구현은 6강 교재 예제와 OpenSSL 기반 라이브러리로 교차 검증했고, 그 과정에서 교재의 404 mod 7 계산 실수도 찾았습니다."))
steps = [("filecode", "주문서 m", [r"m=(\text{상품, 수량, 금액},\,\mathrm{SHA-256}(C))", "C : 배송정보 암호문"]),
         ("signature", "서명 (주문자)", [r"(r,s)=\mathrm{Sign}(d_U,\,H(m))", r"r=x(kG),\ \ s=k^{-1}(e+d_U r)"]),
         ("shieldcheck", "검증 (누구나)", [r"X=u_1 G+u_2 Q_U", r"x_1\ \mathrm{mod}\ n\stackrel{?}{=}r"])]
for i, (icon, t, lines) in enumerate(steps):
    x = 0.6 + i * 4.15
    box(s, x, 1.5, 3.85, 1.95, fill=SOFT, radius=0.08)
    badge(s, icon, x + 0.22, 1.68, 0.66)
    text(s, x + 1.05, 1.68, 2.7, 0.66, [[(t, {"bold": True})]], size=16, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
    for k, ln in enumerate(lines):
        if ln.startswith("C :"):
            text(s, x + 0.25, 2.5 + k * 0.44, 3.5, 0.38, [[*var("C"), (" : 배송정보 암호문", {})]], size=11, color=MUTED,
                 anchor=MSO_ANCHOR.MIDDLE)
        else:
            eq(s, x + 0.25, 2.5 + k * 0.44, 3.5, 0.4, ln, size=14, align="l")
    if i < 2:
        arrow(s, x + 3.87, 2.47, x + 4.13, 2.47, color=NAVY, width=2)
text(s, 0.6, 3.68, 8, 0.4, [[("공격 시연 : DB 를 장악한 공격자가 값만 바꾸면 (서명은 그대로)", {"bold": True})]], size=14, color=NAVY)
for i, (shot_, what) in enumerate([("el_a_tamper_ct.png", "배송정보 암호문 1 bit 변조"),
                                   ("el_a_tamper_total.png", "금액 1,290,000 → 129,000원")]):
    y = 4.15 + i * 1.05
    img(s, shot_, 0.6, y, w=7.4)
    ico(s, "circlex", 8.25, y + 0.25, 0.42, "r")
    text(s, 8.75, y + 0.12, 4.0, 0.7, [[(what, {"bold": True})], [("복호화 실패  ·  서명 검증 실패", {"color": RED})]],
         size=12, color=TEXT, space_after=0)
box_text(s, 0.6, 6.3, 12.15, 0.48, [[("개인키 ", {"bold": True}), *var("d_U", bold=True),
                                      ("  없이는 새 서명을 만들 수 없다  →  주문 부인 · 금액 조작 불가", {"bold": True})]],
         fill=NAVY, size=14, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# =====================================================================
# 6. 서비스 B · 디지털 중고거래 안전결제
# =====================================================================
s = new_slide(bar="6. 서비스 B · 디지털 중고거래 안전결제", notes=('서비스 B는 기프티콘 · 모바일 티켓 · 게임 아이템 코드 같은 디지털 상품의 중고거래 안전결제 서비스로, 서비스 A와는 아무 연결 없이 따로 동작합니다. 구매자는 대금을 Escrow에 맡기고, 판매자는 상품의 해시를 미리 공개합니다. 보여 드릴 기능은 Adaptor Signature로 돈과 코드를 동시에 교환하는 것과, 해시로 바꿔치기를 막는 것, 그리고 공격 시연입니다.'))
img(s, crop("09_b_market.png", (320, 170, 2410, 870), "09__crop.png"), 0, 0, fit=(0.6, 1.5, 7.6, 5.25))
for hy, hicon, head, rows in [(1.5, "handclick", "할 수 있는 것", [
          ('license', '디지털 중고거래', '기프티콘 · 모바일 티켓 · 게임 아이템'),
          ('coins', 'Escrow 에 대금 예치', '판매자에게 바로 보내지 않음')]),
        (3.55, "devicedesktopanalytics", "소개 기능", [
          ('arrowsexchange', 'Adaptor Signature  → 6-1', '돈이 나가는 순간 코드도 열림'),
          ('hash', 'hash commitment  → 6-1', '이미 쓴 · 가짜 코드 바꿔치기 탐지'),
          ('bug', '공격 시연  → 6-2', '먹튀 · 위조 시도는 거부')])]:
    ico(s, hicon, 8.55, hy + 0.02, 0.36, "n")
    text(s, 9.0, hy, 3.8, 0.4, [[(head, {"bold": True})]], size=15, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
    for i, (ic, t, d) in enumerate(rows):
        icon_row(s, ic, 8.6, hy + 0.55 + i * 0.78, 4.3, t, d, fill=B, d=0.5, tsize=14, dsize=11)

# =====================================================================
# 16. 가점 B 프로토콜
# =====================================================================
s = new_slide("6-1. 서비스 B 암호화 · Adaptor Signature 안전거래", kicker_color=B, notes=(
    "가점 세 번째는 서비스 B의 디지털 중고거래 문제로, 7강의 ECDSA Adaptor Signature를 썼습니다. 판매자는 상품의 해시를 판매 전에 공개해 두고, 구매자가 Escrow에 돈을 맡기면 비밀값 t로 statement T를 만들어 보냅니다. "
    "구매자는 R = kT로 pre-signature ŝ를 만들어 보내고, 판매자는 구매자 개인키 없이 ŝK = eG + rQ로 이를 검증한 뒤 t로 암호화한 기프티콘 코드를 보냅니다. "
    "판매자가 대금을 받으려면 s = ŝ·t⁻¹로 완성한 서명을 Escrow에 내야 하고, Escrow가 이를 공개하는 순간 구매자는 t = ŝ·s⁻¹로 t를 얻어 코드를 복호화합니다. "
    "그래서 돈이 나가면 코드도 반드시 받게 되는 원자성이 보장됩니다."))
lane_def = [("구매자", A_SOFT, A, 1.6), ("판매자", KC_SOFT, KC, 3.05), ("Escrow", SOFT, MUTED, 4.5)]
for name, fill, col, y in lane_def:
    box(s, 0.6, y, 12.15, 1.3, fill=fill)
    text(s, 0.72, y + 0.45, 1.0, 0.4, [[(name, {"bold": True})]], size=15, color=col)
# 각 줄: 문자열 = 수식(LaTeX), 리스트 = 글자 run
chips = [(0, "① 예치", [[("Escrow 에", {})], [("대금 잠금", {})]]),
         (1, "② Setup", [[*var("t"), (" 선택", {})], r"T=tG"]),
         (0, "③ PreSign", [r"R=kT", r"\hat{s}=k^{-1}(e+rd)"]),
         (1, "④ PreVerify", [r"\hat{s}K=eG+rQ", r"\to\ \mathrm{Enc}_t(\text{코드})"]),
         (1, "⑤ Adapt", [r"s=\hat{s}t^{-1}", [("(", {}), *var("r"), (", ", {}), *var("s"), (") 제출", {})]]),
         (2, "⑥ 검증·지급", [[("ECDSA 검증", {})], [("대금 지급, ", {}), *var("s"), (" 공개", {})]]),
         (0, "⑦ Extract", [r"t=\hat{s}s^{-1}", [("코드 복호화", {})]])]
prev = None
for i, (lane, t, lines) in enumerate(chips):
    x = 1.85 + i * 1.57
    y = lane_def[lane][3] + 0.12
    col = lane_def[lane][2]
    box_text(s, x, y, 1.45, 1.06, [[(t, {"bold": True, "size": 12, "color": col})]],
             fill=WHITE, line=col, size=12, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.TOP, margin=0.06, line_w=1.25)
    for k, ln in enumerate(lines):
        ly = y + 0.4 + k * 0.31
        if isinstance(ln, str):
            eq(s, x, ly, 1.45, 0.3, ln, size=12)
        else:
            text(s, x, ly, 1.45, 0.3, [ln], size=10.5, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, space_after=0)
    if prev:
        px, py = prev
        arrow(s, px + 1.45, py + 0.53, x, y + 0.53, color=MUTED, width=1.25)
    prev = (x, y)
box_text(s, 0.6, 6.0, 12.15, 0.75, [[("판매자가 대금을 받으려고 ", {}), *var("s"), (" 를 공개하는 순간 구매자는 ", {}), *var("t"),
                                      (" 를 얻는다 → ", {}), ("돈이 나가면 코드도 받는다 (Atomicity)", {"bold": True, "color": B})]],
         fill=B_SOFT, size=15, align=PP_ALIGN.CENTER)

# =====================================================================
# 가점 ③ 실행 결과
# =====================================================================
s = new_slide(bar="6-2. 서비스 B 암호화 · 실행 결과와 공격 시연", notes=(
    "실행 결과입니다. 정상 거래에서는 구매자가 공개된 s로 t를 복원하고 기프티콘 코드를 복호화했고, 코드의 해시가 판매 전에 공개한 commitment와 일치했습니다. "
    "부정행위 시연으로, 판매자가 t 없이 pre-signature를 그대로 제출하면 유효한 ECDSA 서명이 아니어서 Escrow가 거부합니다. "
    "구매자가 R을 위조하면 판매자의 PreVerify에서 DLEQ 증명과 등식 검증이 실패해 거래가 중단되고 예치금은 환불됩니다."))
ico(s, "circlecheck", 0.6, 1.5, 0.4, "g")
text(s, 1.1, 1.47, 5.7, 0.46, [[("정상 거래", {"bold": True, "color": OK}), ("   돈이 나가는 순간 코드 복호화", {"color": MUTED})]],
     size=14, anchor=MSO_ANCHOR.MIDDLE)
img(s, "el_b_step7.png", 0, 0, fit=(0.6, 2.05, 6.1, 2.1))
caption(s, 0.6, 4.2, 6.1, [[("공개된 ", {}), *var("s"), (" 로 ", {}), *var("t"), (" 복원 → 기프티콘 코드 복호화 → commitment 일치", {})]], size=11)
img(s, "el_b_step4.png", 0, 0, fit=(0.6, 4.6, 6.1, 2.1))
ico(s, "circlex", 7.1, 1.5, 0.4, "r")
text(s, 7.6, 1.47, 5.2, 0.46, [[("공격 시도", {"bold": True, "color": RED}), ("   모두 거부", {"color": MUTED})]], size=14,
     anchor=MSO_ANCHOR.MIDDLE)
img(s, "el_b_cheat.png", 0, 0, fit=(7.1, 2.05, 5.65, 0.85))
caption(s, 7.1, 2.95, 5.65, [[("① 판매자가 ", {}), *var("t"), (" 없이 ", {}), *var("ŝ"), (" 제출 → Escrow 거부 (돈만 받기 불가)", {})]], color=RED, size=11)
img(s, "el_b_forged_preverify.png", 0, 0, fit=(7.1, 3.45, 5.65, 2.55))
caption(s, 7.1, 6.05, 5.65, [[("② 구매자가 ", {}), *var("R"), (" 위조 → PreVerify 실패 → 거래 중단 · 환불", {})]], color=RED, size=11)

# =====================================================================
# 7·8·9. 시연 영상 슬라이드 (scripts/record_videos.py → render_videos.py 결과 videos/*.mp4)
# =====================================================================
VIDEOS = ROOT / "videos"
VX, VY, VW = 0.45, 1.42, 8.55          # 왼쪽 16:9 영상 자리
VH = VW * 9 / 16
RX, RW = 9.25, 3.65                    # 오른쪽 요약 열


def movie(slide, name, label):
    """시연 영상 삽입 (포스터 프레임 = videos/posters/<name>.png). 클릭하면 재생."""
    mp4, poster = VIDEOS / f"{name}.mp4", VIDEOS / "posters" / f"{name}.png"
    mv = slide.shapes.add_movie(str(mp4), Inches(VX), Inches(VY), Inches(VW), Inches(VH),
                                poster_frame_image=str(poster), mime_type="video/mp4")
    mv.name = f"Video {name}"
    mv.line.color.rgb = rgb(LINE)
    mv.line.width = Pt(0.75)
    caption(slide, VX, VY + VH + 0.04, VW, f"▶ 시연 영상 · {label} (실제 실행 화면, 자막 포함) — 슬라이드쇼에서 클릭하면 재생",
            size=10.5, align=PP_ALIGN.CENTER)
    return mv


def step(slide, y, n, head, body, col=NAVY, h=0.95):
    circle_num(slide, RX, y + 0.02, 0.4, n, col, size=12)
    text(slide, RX + 0.5, y - 0.04, RW - 0.5, h, [[(head, {"bold": True})], body], size=12.5, space_after=2)


s = new_slide("7. 서비스 A 로그인 동작 확인", "로컬 세션이 없으면 Keycloak 로그인 화면으로 이동한다", notes=(
    "서비스 A에 처음 접속하면 A에는 로그인 세션이 없기 때문에 Keycloak의 인증 화면으로 리다이렉트됩니다. "
    "alice 계정으로 로그인하면 Keycloak이 인가 코드를 붙여 A로 돌려보내고, A는 토큰을 받아 ID 토큰 서명을 검증한 뒤 로그인 화면을 보여줍니다. "
    "이때 판정은 '새 인증'이고, SSO 세션 ID인 sid가 발급됩니다."))
movie(s, "07_a_login", "서비스 A 로그인")
step(s, 1.45, "1", "localhost:5001 접속", "로컬 세션 없음 → 302 → Keycloak /auth (client_id=service-a, state · PKCE)", A, 1.2)
step(s, 2.75, "2", "alice / alice1234 로그인", "비밀번호는 Keycloak 에만 입력 → SSO 세션 생성 → code 발급", A, 1.2)
step(s, 4.05, "3", "code → ID 토큰 교환 (서버 간)", "A 로그인 완료 · sid 발급 · 판정 \"새 인증\"", A, 1.0)
step(s, 5.1, "4", "ES256 서명 직접 검증", "Keycloak 공개키(JWKS)로 ECDSA 서명 검증", A, 1.0)
box_text(s, VX, 6.58, 12.45, 0.32, [[("→ 비밀번호는 Keycloak 에만 입력하고, 서비스 A 는 서명된 ID 토큰만 받는다", {"bold": True})]],
         fill=NAVY, size=12, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0.03)

s = new_slide(bar="8. SSO 로 서비스 B 연결 (추가 로그인 없음)", notes=(
    "이제 과제의 핵심인 SSO 확인입니다. 왼쪽은 서비스 A에 alice로 로그인한 상태입니다. 이 상태에서 같은 브라우저로 서비스 B 주소에 접속하면, "
    "가운데 화면처럼 로그인 화면이 나오지 않고 바로 서비스 B가 alice로 열립니다. "
    "오른쪽은 이때 실제로 기록한 이동 경로입니다. B도 Keycloak으로 한 번 이동하지만, 브라우저에 Keycloak의 SSO 쿠키가 있어서 비밀번호를 묻지 않고 바로 코드를 발급합니다. "
    "두 서비스의 SSO 세션 번호 sid가 같고, Keycloak이 이번 인증이 기존 세션 재사용이라고 표시한 것으로도 확인했습니다."))
movie(s, "08_b_sso", "A 로그인 상태에서 B 접속")
text(s, RX, 1.4, RW, 0.36, [[("실제 이동 경로 (자동 기록)", {"bold": True})]], size=13, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
box(s, RX, 1.8, RW, 1.72, fill=GREY)
text(s, RX + 0.1, 1.86, RW - 0.15, 1.62, [
    [("302 ", {"color": MUTED}), ("localhost:5002/", {})],
    [("302 ", {"color": MUTED}), ("localhost:5002/login", {})],
    [("302 ", {"color": MUTED}), ("localhost:8080/…/auth", {"color": NAVY, "bold": True})],
    [("  ↳ SSO 쿠키 확인, 로그인 화면 없음", {"color": OK, "bold": True})],
    [("302 ", {"color": MUTED}), ("localhost:5002/callback?code=…", {})],
    [("200 ", {"color": OK}), ("localhost:5002/  (alice)", {})]],
    size=10.5, color=TEXT, mono=True, space_after=3)
ox_table(s, [("확인 항목", "결과"),
             ("B 접속 시 로그인 화면", "O 안 나옴"),
             ("A · B 의 sid", "O 같음"),
             ("Keycloak 판정 (acr)", "O 세션 재사용"),
             ("B ID 토큰 (RS256)", "O 직접 검증")],
         RX, 3.75, [2.15, 1.5], 0.45, size=11)
box_text(s, VX, 6.58, 12.45, 0.32, [[("→ 서비스 A 에 로그인한 뒤 서비스 B 는 추가 로그인 없이 접속됨", {"bold": True})]],
         fill=NAVY, size=12, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0.03)

s = new_slide(bar="9. 로그아웃 · 재접속 테스트", notes=(
    "로그아웃 테스트입니다. 서비스 A에서 로그아웃하면 A는 자기 세션을 지우고 Keycloak의 logout 엔드포인트로 보냅니다. Keycloak은 SSO 세션과 쿠키를 지우고, "
    "front-channel logout으로 서비스 B의 세션도 지웁니다. 그래서 B에 다시 접속하면 로그인 화면이 나옵니다. 교재 데모에서는 Client-2에서 로그아웃해도 Client-1 세션이 남았는데, 이번에는 B 세션까지 지워지게 했습니다. "
    "오른쪽은 새 브라우저 세션, 즉 시크릿 창으로 접속한 경우입니다. SSO 쿠키가 없으므로 로그인 화면이 나오고, bob으로 로그인하면 bob도 서비스 A로 SSO 진입이 됩니다. "
    "이 시나리오들은 실제 Chrome으로 자동 실행해 모두 통과했습니다."))
movie(s, "09_logout", "로그아웃 → B 재접속 → 새 브라우저 세션")
for y, icon, head, rows in [
        (1.42, "logout", "A 에서 로그아웃",
         [("logout", "A 세션 삭제", "302 → Keycloak /logout"),
          ("key", "Keycloak SSO 세션 삭제", "front-channel logout 으로 B 세션도"),
          ("circlex", "B 재접속 → 로그인 화면", "추가 로그인 없이 못 들어감")]),
        (3.98, "browser", "새 브라우저 세션 (시크릿 창)",
         [("cookie", "SSO 쿠키 없음", "B 접속 → 로그인 화면"),
          ("users", "bob 으로 로그인", "세션마다 인증이 다시 필요")])]:
    box(s, RX, y, RW, 0.46, fill=NAVY, radius=0.3)
    ico(s, icon, RX + 0.14, y + 0.06, 0.34)
    text(s, RX + 0.58, y, RW - 0.6, 0.46, [[(head, {"bold": True})]], size=13, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
    for k, (ic, t, d) in enumerate(rows):
        icon_row(s, ic, RX + 0.05, y + 0.6 + k * 0.62, RW - 0.05, t, d, d=0.4, tsize=12, dsize=10)
box_text(s, VX, 6.58, 12.45, 0.3, [[("자동 검증 16 / 16 통과 (SSO 10 · 암호 기능 6)   ·   로그아웃하면 B 세션까지 함께 삭제", {"bold": True})]],
         fill=SOFT, size=11, color=NAVY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0.02)

# =====================================================================
# 13. SSO 동작 원리
# =====================================================================
s = new_slide("10. SSO 동작 원리", notes=(
    "SSO 동작 원리를 SSO 교재의 Breaking Down the Flow와 같은 방식으로, 실제 기록한 HTTP 메시지로 정리했습니다. "
    "서비스 A의 login으로 가면 A는 302 Found와 Location 헤더로 브라우저를 Keycloak의 auth 엔드포인트로 보냅니다. 이때 client_id, response_type=code, state를 함께 보내고, "
    "OAuth 2.0 교재에서 배운 것처럼 state는 CSRF를 막기 위한 값입니다. 사용자가 로그인하면 Keycloak은 KEYCLOAK_IDENTITY와 KEYCLOAK_SESSION 쿠키를 심고, code를 붙여 A의 callback으로 돌려보냅니다. "
    "A는 브라우저를 거치지 않고 서버끼리 code와 Client Secret으로 ID 토큰을 받아 자기 세션 쿠키를 만듭니다. "
    "이후 B에 접속하면 브라우저가 Keycloak 쿠키를 함께 보내므로 로그인 화면 없이 바로 code가 발급됩니다. 오른쪽 표는 실제 브라우저에 남은 쿠키를 시점별로 기록한 것입니다. "
    "아래 보안 포인트의 state 는 OAuth 2.0 교재 35쪽, 쿠키 속성은 Session 교재 12쪽 Cookie Attributes 내용입니다."))
lanes = [("브라우저", 1.25, NAVY, WHITE), ("Service A", 3.05, A_SOFT, A), ("Keycloak", 4.85, KC_SOFT, NAVY2),
         ("Service B", 6.65, B_SOFT, B)]
for name, cx, fill, col in lanes:
    box_text(s, cx - 0.75, 1.4, 1.5, 0.45, [[(name, {"bold": True})]], fill=fill, size=13,
             color=col, align=PP_ALIGN.CENTER, line=None if fill == NAVY else col)
    arrow(s, cx, 1.85, cx, 6.8, color=LINE, width=1.25, dash=True).line._get_or_add_ln().remove(
        s.shapes[-1].line._get_or_add_ln().find(qn("a:tailEnd")))
X = {n: cx for n, cx, *_ in lanes}
seq = [("브라우저", "Service A", "① GET :5001/login  (A 세션 없음)", MUTED, False),
       ("브라우저", "Keycloak", "② 302 Found → /auth?client_id=service-a&response_type=code&state…", MUTED, False),
       ("Keycloak", "브라우저", "③ 로그인 → Set-Cookie: KEYCLOAK_IDENTITY · SESSION", NAVY2, False),
       ("브라우저", "Service A", "④ 302 → /callback?state&session_state&iss&code", MUTED, False),
       ("Service A", "Keycloak", "⑤ code + Client Secret → ID Token (서버 간)", A, True),
       ("Service A", "브라우저", "⑥ Set-Cookie: a_session (세션 생성)", A, False),
       ("브라우저", "Keycloak", "⑦ B 접속 → /auth  (Keycloak 쿠키 전송 → 로그인 화면 없음)", OK, False),
       ("Keycloak", "Service B", "⑧ code → ID Token → b_session", B, True)]
for i, (a, b, label, col, dash) in enumerate(seq):
    y = 2.3 + i * 0.56
    x1, x2 = X[a], X[b]
    arrow(s, x1, y, x2, y, color=col, width=2 if col != MUTED else 1.5, dash=dash)
    lx = min(x1, x2)
    text(s, lx + 0.06, y - 0.3, max(6.7 - lx, 2.6), 0.3, [[(label, {"bold": col in (OK, NAVY2)})]], size=10.5,
         color=col if col != MUTED else TEXT)
text(s, 7.75, 1.4, 5.2, 0.35, [[("브라우저 쿠키로 본 SSO (실제 기록)", {"bold": True})]], size=14, color=NAVY)
ox_table(s, [("쿠키", "A 로그인 후", "B 접속 후", "A 로그아웃 후"),
             ("KEYCLOAK_IDENTITY\nKEYCLOAK_SESSION", "O", "O", "X  삭제"),
             ("a_session (A)", "O", "O", "비움"),
             ("b_session (B)", "X", "O", "비움")],
         7.75, 1.85, [1.9, 1.1, 1.1, 1.15], 0.55, size=11)
box_text(s, 7.75, 4.2, 5.25, 1.25, [
    [("B 가 비밀번호를 묻지 않은 이유", {"bold": True, "color": NAVY})],
    "Keycloak 쿠키(path /realms/crypto-sso)가 ⑦ 에서 함께 전송",
    "→ Keycloak 이 기존 SSO 세션을 확인하고 바로 code 발급"], fill=SOFT, size=11.5, anchor=MSO_ANCHOR.MIDDLE)
box_text(s, 7.75, 5.6, 5.25, 1.2, [
    [("보안 포인트", {"bold": True, "color": NAVY})],
    "state 로 CSRF 방지  ·  code ↔ token 교환은 서버 간",
    "세션 쿠키 HttpOnly · SameSite=Lax"], fill=GREY, size=11, anchor=MSO_ANCHOR.MIDDLE)

# =====================================================================
# 마무리 · 실습 소감 · 링크
# =====================================================================
s = new_slide(bar="10. 실습 소감 · 마무리", notes=(
    "정리하면, 서로 독립된 두 서비스의 로그인을 Keycloak 한 곳으로 모았고, 서비스 A에서는 배송 정보를 ECDH로, 주문 조건을 ECDSA 서명으로 지켰으며, "
    "서비스 B에서는 돈과 상품 코드의 교환을 Adaptor Signature로 보장했습니다. "
    "이 프로젝트를 준비하기 전에는 암호화나 보안이 제 일상에 직접 다가오는 문제라고는 잘 느끼지 못했습니다. 로그인은 그냥 아이디와 비밀번호를 넣는 일이고, 쇼핑몰에 주소를 적는 것도 당연한 일이라 그 뒤에서 무슨 일이 일어나는지 크게 생각해 본 적이 없었습니다. "
    "그런데 쿠팡 개인정보 유출 기사를 찾아보고 직접 쇼핑몰을 만들어 보니 생각이 달라졌습니다. 배송지나 공동현관 비밀번호 같은 정보가 암호화 없이 DB에 그대로 쌓여 있으면 한 번의 유출이 수천만 명의 피해로 번집니다. "
    "중고거래 먹튀도 결국 누가 먼저 믿고 보내느냐의 문제였는데, 암호 기술로 그 불안을 없앨 수 있다는 게 신기했습니다. 암호화가 빠진 작은 빈틈 하나의 나비효과가 얼마나 강한지 다시금 상기할 수 있었습니다. "
    "SSO도 마찬가지였습니다. 평소에 아무 생각 없이 누르던 구글로 로그인 같은 버튼도 이와 비슷한 원리라는 걸 알고 나니, 서비스마다 비밀번호를 따로 맡기던 것보다 얼마나 편하고 간편하면서도 안전하게 제 정보를 쓰고 있었는지 느낄 수 있었습니다. "
    "A에서 한 번 로그인하니 B가 비밀번호 없이 열리고, 로그아웃하면 둘 다 같이 닫히는 걸 직접 확인했을 때 특히 그랬습니다. "
    "소스코드는 GitHub에 올렸습니다. 감사합니다."))
for i, (icon, h, b_, col) in enumerate([("login", "공통 · 로그인", "Keycloak SSO · 토큰 서명 검증", NAVY2),
                                        ("shoppingcart", "서비스 A · 쇼핑몰", "ECDH 암호화 · ECDSA 서명", A),
                                        ("package", "서비스 B · 안전거래", "Adaptor Signature · commitment", B)]):
    x = 0.6 + i * 4.12
    box(s, x, 1.45, 3.92, 1.15, fill=SOFT, radius=0.1)
    badge(s, icon, x + 0.2, 1.68, 0.7, fill=col)
    text(s, x + 1.05, 1.6, 2.8, 0.85, [[(h, {"bold": True, "color": NAVY})], [(b_, {"size": 12, "color": MUTED})]], size=15,
         space_after=2, anchor=MSO_ANCHOR.MIDDLE)
text(s, 0.6, 2.72, 8, 0.4, [[("실습 소감", {"bold": True})]], size=16, color=NAVY)
box(s, 0.6, 3.12, 12.15, 2.6, fill=SOFT, radius=0.05)
ico(s, "user", 0.85, 3.3, 0.42, "n")
text(s, 1.45, 3.2, 11.1, 2.45, [
    '이 프로젝트를 준비하기 전에는 사실 암호화나 보안이 내 일상에 직접 다가오는 문제라고는 잘 느끼지 못했던 것 같다. 로그인은 그냥 아이디와 비밀번호를 넣는 일이고, 쇼핑몰에 주소를 적는 것도 당연한 일이라 그 뒤에서 무슨 일이 일어나는지는 구체적으로 생각해 본 적이 없었던 것 같다.',
    "이번 프로젝트를 진행하며 여러 개인정보 유출 기사를 찾아보고, 직접 쇼핑몰을 만들어 보면서, 내 개인정보가 암호화 없이 어떤 서비스의 DB에 그대로 쌓여 있으면, 한 번의 유출이 수천만 명의 피해로 번질 수 있다는 걸 새삼 다시금 알게 된 것 같고, 중고거래 먹튀도 결국 '누가 먼저 믿고 보내느냐'의 문제였는데, 두가지 모두 암호 기술을 더 잘 적용한다면 불안을 없앨 수 있다는게 세상에 꼭 필요한 기술이구나 라는 생각이 들었던 것 같다.",
    'SSO도 마찬가지로, 평소에 아무 생각 없이 누르던 구글로 로그인 같은 버튼도 이와 비슷한 원리라는 걸 알고 나니, 서비스마다 비밀번호를 따로 맡기던 것보다 얼마나 편하고 간편하면서도 안전하게 내 정보를 쓰고 있었는지 느낄 수 있었다.',
    ],
    size=12, color=TEXT, space_after=6, line_spacing=1.15, anchor=MSO_ANCHOR.MIDDLE)
for i, (icon, label, val) in enumerate([("brandgithub", "GitHub", "https://github.com/Yuchanyeong/project_Encryption_uchnyng"),
                                        ("brandyoutube", "발표영상", "(링크 추가 예정)")]):
    x = 0.6 + i * 6.15
    box(s, x, 5.85, 6.0, 0.5, fill=WHITE, line=NAVY, radius=0.3)
    ico(s, icon, x + 0.15, 5.92, 0.36, "n")
    text(s, x + 0.6, 5.85, 5.3, 0.5, [[(label + "   ", {"bold": True, "color": NAVY}), (val, {})]], size=12,
         anchor=MSO_ANCHOR.MIDDLE)

assert _page == TOTAL, _page
prs.save(OUTFILE)
print("saved", OUTFILE)
