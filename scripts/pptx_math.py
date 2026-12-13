"""PPT 에 PowerPoint 수식(OMML) 개체를 넣는 도우미.

python-pptx 에는 수식 기능이 없으므로, PowerPoint 가 저장하는 형식 그대로 만든다.
  <mc:AlternateContent>
    <mc:Choice Requires="a14">  수식 개체가 든 텍스트 상자 (PowerPoint 에서 더블클릭해 편집 가능)
    <mc:Fallback>               같은 수식을 그린 그림 (수식을 모르는 프로그램 · LibreOffice PDF 용)

수식은 작은 LaTeX 문법으로 적는다.
  x_S  k^{-1}  d_{U}  \\hat{s}  \\cdot  \\to  \\stackrel{?}{=}  \\mathrm{SHA\\text{-}256}  \\text{배송정보}
  한 글자 영문은 기울임(변수), \\mathrm{...} · \\text{...} 은 똑바로(함수 이름 · 한글).
"""
from __future__ import annotations

import copy
import hashlib
import io
import pathlib
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from lxml import etree  # noqa: E402
from pptx.opc.constants import RELATIONSHIP_TYPE as RT  # noqa: E402
from pptx.util import Emu, Inches, Pt  # noqa: E402

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "a14": "http://schemas.microsoft.com/office/drawing/2010/main",
}
NSDECL = " ".join(f'xmlns:{k}="{v}"' for k, v in NS.items())

MATH_FONT = "Cambria Math"
KO_FONT = "맑은 고딕"

# ------------------------------------------------------------------ 파서
SYMBOLS = {r"\cdot": "·", r"\to": "→", r"\times": "×", r"\,": " ", r"\;": " ", r"\ ": " "}


def _group(src: str, i: int) -> tuple[str, int]:
    """src[i] 가 '{' 이면 짝 맞는 '}' 까지, 아니면 한 글자."""
    if src[i] != "{":
        return src[i], i + 1
    depth, j = 0, i
    while j < len(src):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[i + 1:j], j + 1
        j += 1
    raise ValueError(f"괄호 짝이 안 맞음: {src}")


def parse(src: str, plain: bool = False) -> list:
    """노드: ('r', text, plain) | ('acc', nodes) | ('sub'|'sup'|'subsup', base, a[, b]) | ('over', top, base)"""
    out: list = []
    i = 0
    while i < len(src):
        c = src[i]
        if c == "\\":
            j = i + 1
            while j < len(src) and src[j].isalpha():
                j += 1
            cmd = src[i:j] if j > i + 1 else src[i:i + 2]
            i = j if j > i + 1 else i + 2
            if cmd in SYMBOLS:
                out.append(("r", SYMBOLS[cmd], True))
            elif cmd in (r"\mathrm", r"\text"):
                g, i = _group(src, i)
                inner = parse(g, plain=True)
                if all(n[0] == "r" for n in inner):       # 한 덩어리로 (AES-GCM_K 의 밑이 전체가 되도록)
                    inner = [("r", "".join(n[1] for n in inner), True)]
                out.extend(inner)
            elif cmd == r"\hat":
                g, i = _group(src, i)
                out.append(("acc", parse(g, plain)))
            elif cmd == r"\stackrel":
                top, i = _group(src, i)
                base, i = _group(src, i)
                out.append(("over", parse(top, True), parse(base, True)))
            else:
                raise ValueError(f"모르는 명령 {cmd} in {src}")
        elif c in "_^":
            g, i = _group(src, i + 1)
            arg = parse(g, plain)
            base = out.pop() if out else ("r", "", True)
            if base[0] == "r" and len(base[1]) > 1 and not base[2]:   # 'kG_1' 같은 경우 마지막 글자만 밑
                out.append(("r", base[1][:-1], base[2]))
                base = ("r", base[1][-1], base[2])
            if base[0] == "sub" and c == "^":
                out.append(("subsup", base[1], base[2], arg))
            else:
                out.append(("sub" if c == "_" else "sup", base, arg))
        elif c in "{}":
            g, i = _group(src, i)
            out.extend(parse(g, plain))
        elif c == " " and not plain:      # 수식 안의 띄어쓰기는 무시 (간격은 연산자가 알아서), 필요하면 \ 또는 \,
            i += 1
        else:
            if c == "-" and plain:          # 이름 안의 '-' 는 빼기가 아니라 붙임표 (AES-GCM, SHA-256)
                c = "\u2011"
            is_plain = plain or not (c.isascii() and c.isalpha())
            if out and out[-1][0] == "r" and out[-1][2] == is_plain:
                out[-1] = ("r", out[-1][1] + c, is_plain)
            else:
                out.append(("r", c, is_plain))
            i += 1
    return out


# ------------------------------------------------------------------ OMML
def _rpr(color: str, size: float, bold: bool) -> str:
    b = ' b="1"' if bold else ""
    return (f'<a:rPr lang="en-US" sz="{int(size * 100)}" i="0"{b}><a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
            f'<a:latin typeface="{MATH_FONT}"/><a:ea typeface="{KO_FONT}"/><a:cs typeface="{MATH_FONT}"/></a:rPr>')


def omml(nodes: list, rp: str) -> str:
    ctrl = f"<m:ctrlPr>{rp}</m:ctrlPr>"
    out = []
    for n in nodes:
        k = n[0]
        if k == "r":
            if not n[1]:
                continue
            sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if n[2] else ""
            r = rp if n[2] else rp.replace(' i="0"', ' i="1"')
            out.append(f'<m:r>{sty}{r}<m:t xml:space="preserve">{escape(n[1])}</m:t></m:r>')
        elif k == "acc":
            out.append(f'<m:acc><m:accPr><m:chr m:val="̂"/>{ctrl}</m:accPr><m:e>{omml(n[1], rp)}</m:e></m:acc>')
        elif k in ("sub", "sup"):
            tag = "sSub" if k == "sub" else "sSup"
            out.append(f"<m:{tag}><m:{tag}Pr>{ctrl}</m:{tag}Pr><m:e>{omml([n[1]], rp)}</m:e>"
                       f"<m:{k}>{omml(n[2], rp)}</m:{k}></m:{tag}>")
        elif k == "subsup":
            out.append(f"<m:sSubSup><m:sSubSupPr>{ctrl}</m:sSubSupPr><m:e>{omml([n[1]], rp)}</m:e>"
                       f"<m:sub>{omml(n[2], rp)}</m:sub><m:sup>{omml(n[3], rp)}</m:sup></m:sSubSup>")
        elif k == "over":
            out.append(f"<m:limUpp><m:limUppPr>{ctrl}</m:limUppPr><m:e>{omml(n[2], rp)}</m:e>"
                       f"<m:lim>{omml(n[1], rp)}</m:lim></m:limUpp>")
    return "".join(out)


# ------------------------------------------------------------------ 대체 그림 (matplotlib mathtext)
plt.rcParams.update({"mathtext.fontset": "custom", "mathtext.rm": "Noto Sans CJK JP",
                     "mathtext.it": "STIXGeneral:italic", "mathtext.bf": "Noto Sans CJK JP:bold",
                     "mathtext.sf": "Noto Sans CJK JP", "mathtext.tt": "DejaVu Sans Mono",
                     "mathtext.cal": "STIXGeneral", "mathtext.fallback": "stix"})


def _mathtext(nodes: list) -> str:
    out = []
    for n in nodes:
        k = n[0]
        if k == "r":
            t = n[1]
            for a, b in (("\\", r"\backslash "), ("{", r"\{"), ("}", r"\}"), ("#", r"\#"), ("%", r"\%"),
                         ("$", r"\$"), ("_", r"\_"), ("&", r"\&")):
                t = t.replace(a, b)
            t = t.replace(" ", r"\ ").replace(" ", r"\,").replace("·", r"\cdot ").replace("→", r"\rightarrow ")
            out.append(rf"\mathrm{{{t}}}" if n[2] else t)
        elif k == "acc":
            out.append(rf"\hat{{{_mathtext(n[1])}}}")
        elif k == "sub":
            out.append(rf"{{{_mathtext([n[1]])}}}_{{{_mathtext(n[2])}}}")
        elif k == "sup":
            out.append(rf"{{{_mathtext([n[1]])}}}^{{{_mathtext(n[2])}}}")
        elif k == "subsup":
            out.append(rf"{{{_mathtext([n[1]])}}}_{{{_mathtext(n[2])}}}^{{{_mathtext(n[3])}}}")
        elif k == "over":
            out.append(rf"\overset{{{_mathtext(n[1])}}}{{{_mathtext(n[2])}}}")
    return "".join(out)


def render_png(src: str, size: float, color: str, out_dir: pathlib.Path, dpi: int = 400) -> tuple[pathlib.Path, float, float]:
    """수식 그림을 만들고 (경로, 폭 inch, 높이 inch) 를 돌려준다. 크기는 size pt 글자 기준 실제 크기."""
    key = hashlib.sha1(f"{src}|{size}|{color}|{dpi}".encode()).hexdigest()[:16]
    p = out_dir / f"eq_{key}.png"
    fig = plt.figure(figsize=(0.01, 0.01))
    fig.text(0, 0, "$" + _mathtext(parse(src)) + "$", fontsize=size, color="#" + color)
    buf = io.BytesIO()
    fig.savefig(buf, dpi=dpi, transparent=True, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    p.write_bytes(buf.getvalue())
    from PIL import Image
    w, h = Image.open(p).size
    return p, w / dpi, h / dpi


# ------------------------------------------------------------------ 슬라이드에 넣기
_id = [5000]


def add_equation(slide, x, y, w, h, src, size=16, color="262626", bold=False, align="ctr", anchor="ctr",
                 out_dir: pathlib.Path | None = None, name: str | None = None):
    """(x, y, w, h) 상자 안에 수식 하나를 넣는다 (inch). align: l | ctr | r,  anchor: t | ctr | b.

    PowerPoint 에서는 상자 전체가 수식 텍스트 상자, 다른 프로그램에서는 실제 크기 그림이 같은 자리에 보인다.
    """
    out_dir = out_dir or pathlib.Path(".")
    nodes = parse(src)
    rp = _rpr(color, size, bold)
    png, pw, ph = render_png(src, size, color, out_dir)
    # 그림은 상자 안에서 정렬 위치에 실제 크기로
    gx = x if align == "l" else (x + w - pw if align == "r" else x + (w - pw) / 2)
    gy = y if anchor == "t" else (y + h - ph if anchor == "b" else y + (h - ph) / 2)
    img_part, rid = slide.part.get_or_add_image_part(str(png))
    _id[0] += 2
    sid = _id[0]
    nm = escape(name or f"수식 {sid}")
    jc = {"l": "left", "ctr": "center", "r": "right"}[align]
    E = lambda v: int(Inches(v))  # noqa: E731
    xml = f"""<mc:AlternateContent {NSDECL}>
  <mc:Choice Requires="a14">
    <p:sp>
      <p:nvSpPr><p:cNvPr id="{sid}" name="{nm}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>
      <p:spPr><a:xfrm><a:off x="{E(x)}" y="{E(y)}"/><a:ext cx="{E(w)}" cy="{E(h)}"/></a:xfrm>
        <a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>
      <p:txBody><a:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0" anchor="{anchor}"><a:noAutofit/></a:bodyPr><a:lstStyle/>
        <a:p><a:pPr algn="{align}"/><a14:m><m:oMathPara><m:oMathParaPr><m:jc m:val="{jc}"/></m:oMathParaPr>
          <m:oMath>{omml(nodes, rp)}</m:oMath></m:oMathPara></a14:m><a:endParaRPr lang="ko-KR" sz="{int(size * 100)}"/></a:p>
      </p:txBody>
    </p:sp>
  </mc:Choice>
  <mc:Fallback>
    <p:sp>
      <p:nvSpPr><p:cNvPr id="{sid + 1}" name="{nm}"/><p:cNvSpPr txBox="1"><a:spLocks noRot="1" noChangeAspect="1" noMove="1" noResize="1" noEditPoints="1" noAdjustHandles="1" noChangeArrowheads="1" noChangeShapeType="1" noTextEdit="1"/></p:cNvSpPr><p:nvPr/></p:nvSpPr>
      <p:spPr><a:xfrm><a:off x="{E(gx)}" y="{E(gy)}"/><a:ext cx="{E(pw)}" cy="{E(ph)}"/></a:xfrm>
        <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        <a:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></a:blipFill></p:spPr>
      <p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="ko-KR"><a:noFill/></a:rPr><a:t> </a:t></a:r></a:p></p:txBody>
    </p:sp>
  </mc:Fallback>
</mc:AlternateContent>"""
    el = etree.fromstring(xml)
    slide.shapes._spTree.append(el)
    return el
