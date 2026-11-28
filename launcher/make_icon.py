"""审美裁判 图标 v3：相机光圈（审美/看图）+ 评分表盘（裁判/打分）。
用 SVG 描述，交给 Edge 无头模式渲染（渐变、发光、高光都靠浏览器引擎），再用 PIL 打包多尺寸 ICO。
大尺寸 (≥40px) 用完整版，16~32px 用简化版（去掉刻度和细高光，加粗）。
输出：launcher/icon.ico、static/favicon.ico、static/logo.png、static/logo_small.png、launcher/icon_preview.png"""
import math
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
C = 512  # 画布中心（1024 画布）


def pt(r, deg):
    a = math.radians(deg)
    return C + r * math.cos(a), C + r * math.sin(a)


def aperture(R, r_open, rot, small):
    """6 叶光圈。R 外半径，r_open 中心六边形开口外接圆半径。"""
    n = 6
    v = [pt(r_open, rot + i * 360 / n) for i in range(n)]
    out = []
    Q = []
    for i in range(n):
        a, b = v[i], v[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        # 从 b 沿 a→b 方向延长到外圆
        fx, fy = b[0] - C, b[1] - C
        A = dx * dx + dy * dy
        B = 2 * (fx * dx + fy * dy)
        Cc = fx * fx + fy * fy - R * R
        t = (-B + math.sqrt(B * B - 4 * A * Cc)) / (2 * A)
        Q.append((b[0] + t * dx, b[1] + t * dy))
    for i in range(n):
        p0 = v[(i + 1) % n]
        q0 = Q[i]
        q1 = Q[(i + 1) % n]
        d = (f"M{p0[0]:.2f},{p0[1]:.2f} L{q0[0]:.2f},{q0[1]:.2f} "
             f"A{R},{R} 0 0 1 {q1[0]:.2f},{q1[1]:.2f} Z")
        out.append(d)
    hexagon = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in v) + " Z"
    return out, hexagon


def arc_path(r, a0, a1):
    x0, y0 = pt(r, a0)
    x1, y1 = pt(r, a1)
    large = 1 if (a1 - a0) % 360 > 180 else 0
    return f"M{x0:.2f},{y0:.2f} A{r},{r} 0 {large} 1 {x1:.2f},{y1:.2f}"


def svg(small: bool) -> str:
    # 几何参数
    inset = 0 if small else 44
    rx = 200 if small else 228
    R_ap = 250 if small else 214         # 光圈外半径
    r_open = 92 if small else 78         # 开口
    R_g = 372 if small else 318          # 表盘半径
    track_w = 70 if small else 30
    a0, sweep = 135, 270                 # 表盘从左下开始顺时针 270°
    score = 0.72                         # 金弧占比（象征打分）
    a_end = a0 + sweep * score

    blades, hexagon = aperture(R_ap, r_open, -90 + 15, small)
    # 叶片明暗交替，模拟金属反光
    blade_fills = ["url(#gA)", "url(#gB)", "url(#gC)", "url(#gA)", "url(#gB)", "url(#gD)"]
    blade_svg = "\n".join(
        f'<path d="{d}" fill="{blade_fills[i]}" stroke="#3a2608" stroke-opacity="{0.9 if small else 0.55}" '
        f'stroke-width="{10 if small else 4}" stroke-linejoin="round"/>' for i, d in enumerate(blades))

    ticks = ""
    if not small:
        for k in range(11):
            ang = a0 + sweep * k / 10
            major = k % 5 == 0
            r1, r2 = R_g + 30, R_g + (58 if major else 46)
            x1, y1 = pt(r1, ang)
            x2, y2 = pt(r2, ang)
            lit = k / 10 <= score + 1e-6
            col = "#f3cf7a" if lit else "#5b6890"
            ticks += (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" '
                      f'stroke-width="{10 if major else 6}" stroke-linecap="round" opacity="{1 if lit else .8}"/>')

    knob = pt(R_g, a_end)
    hl = "" if small else f"""
      <!-- 顶部玻璃高光 -->
      <path d="M{inset+40},{inset+rx*0.9} Q{C},{inset-30} {1024-inset-40},{inset+rx*0.9} L{1024-inset-40},{inset+rx} Q{C},{inset+110} {inset+40},{inset+rx} Z"
            fill="url(#gloss)" opacity=".28" filter="url(#blur8)"/>
      <rect x="{inset+2}" y="{inset+2}" width="{1024-2*inset-4}" height="{1024-2*inset-4}" rx="{rx-2}"
            fill="none" stroke="url(#rim)" stroke-width="4"/>"""
    shadow = "" if small else f"""
      <rect x="{inset}" y="{inset+18}" width="{1024-2*inset}" height="{1024-2*inset}" rx="{rx}" fill="#000" opacity=".35" filter="url(#blur30)"/>"""
    glare = "" if small else f"""
      <ellipse cx="{C-60}" cy="{C-95}" rx="120" ry="60" fill="#fff" opacity=".16" transform="rotate(-30 {C-60} {C-95})" filter="url(#blur8)"/>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#26335a"/><stop offset=".55" stop-color="#141c33"/><stop offset="1" stop-color="#0a0e1b"/>
    </linearGradient>
    <radialGradient id="halo" cx=".5" cy=".5" r=".5">
      <stop offset="0" stop-color="#f0b453" stop-opacity=".30"/><stop offset=".55" stop-color="#f0b453" stop-opacity=".07"/>
      <stop offset="1" stop-color="#f0b453" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="gA" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff0c2"/><stop offset=".45" stop-color="#f1c661"/><stop offset="1" stop-color="#b9802a"/></linearGradient>
    <linearGradient id="gB" x1="1" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f6d585"/><stop offset=".6" stop-color="#d8a043"/><stop offset="1" stop-color="#8f5d1b"/></linearGradient>
    <linearGradient id="gC" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#a86f22"/><stop offset=".5" stop-color="#e2ae4d"/><stop offset="1" stop-color="#fbe3a0"/></linearGradient>
    <linearGradient id="gD" x1=".5" y1="0" x2=".5" y2="1"><stop offset="0" stop-color="#c88b33"/><stop offset="1" stop-color="#7d4f15"/></linearGradient>
    <linearGradient id="arc" x1="0" y1="1" x2="1" y2="0">
      <stop offset="0" stop-color="#c9842c"/><stop offset=".6" stop-color="#f3c862"/><stop offset="1" stop-color="#fff1c4"/>
    </linearGradient>
    <radialGradient id="hole" cx=".42" cy=".38" r=".7">
      <stop offset="0" stop-color="#2d3e6e"/><stop offset=".7" stop-color="#0c1224"/><stop offset="1" stop-color="#05070e"/>
    </radialGradient>
    <linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".22"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <linearGradient id="rim" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8aa0d8" stop-opacity=".55"/><stop offset=".5" stop-color="#8aa0d8" stop-opacity=".08"/><stop offset="1" stop-color="#000" stop-opacity=".3"/></linearGradient>
    <filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="{6 if small else 14}" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <filter id="drop" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="{6 if small else 14}" stdDeviation="{6 if small else 16}" flood-color="#000" flood-opacity=".55"/></filter>
    <filter id="blur30"><feGaussianBlur stdDeviation="22"/></filter>
    <filter id="blur8"><feGaussianBlur stdDeviation="10"/></filter>
    <clipPath id="sq"><rect x="{inset}" y="{inset}" width="{1024-2*inset}" height="{1024-2*inset}" rx="{rx}"/></clipPath>
  </defs>
  {shadow}
  <g clip-path="url(#sq)">
    <rect x="0" y="0" width="1024" height="1024" fill="url(#bg)"/>
    <circle cx="{C}" cy="{C}" r="{R_g+120}" fill="url(#halo)"/>
    {hl}
  </g>
  <!-- 表盘：底轨 + 金色分数弧 + 刻度 + 端点 -->
  <path d="{arc_path(R_g, a0, a0 + sweep)}" fill="none" stroke="#2b3760" stroke-width="{track_w}" stroke-linecap="round"/>
  <path d="{arc_path(R_g, a0, a_end)}" fill="none" stroke="url(#arc)" stroke-width="{track_w}" stroke-linecap="round" filter="url(#glow)"/>
  {ticks}
  <circle cx="{knob[0]:.1f}" cy="{knob[1]:.1f}" r="{track_w*0.62 if small else 26}" fill="#fff8e1" filter="url(#glow)"/>
  <!-- 光圈 -->
  <g filter="url(#drop)">
    <circle cx="{C}" cy="{C}" r="{R_ap + (8 if small else 14)}" fill="#3a2608"/>
    {blade_svg}
    <path d="{hexagon}" fill="url(#hole)" stroke="#2a1a05" stroke-width="{8 if small else 4}" stroke-linejoin="round"/>
  </g>
  {glare}
  {"" if small else f'<circle cx="{C}" cy="{C}" r="{R_ap + 14}" fill="none" stroke="#ffe7a8" stroke-opacity=".45" stroke-width="3"/>'}
</svg>"""


def render_svg(svg_text: str, px: int, out_png: Path):
    html = (f"<html><head><style>html,body{{margin:0;background:transparent;overflow:hidden}}"
            f"svg{{width:{px}px;height:{px}px;display:block}}</style></head><body>{svg_text}</body></html>")
    with tempfile.TemporaryDirectory() as td:
        hp = Path(td) / "icon.html"
        hp.write_text(html, encoding="utf-8")
        subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=1", "--default-background-color=00000000",
                        f"--user-data-dir={td}\\prof", f"--window-size={px},{px}",
                        f"--screenshot={out_png}", hp.as_uri()],
                       check=True, capture_output=True, timeout=60)
    im = Image.open(out_png).convert("RGBA")
    return im.crop((0, 0, px, px))


def down(im, px):
    return im.convert("RGBa").resize((px, px), Image.LANCZOS).convert("RGBA")


def build():
    work = ROOT / "launcher" / "_render"
    work.mkdir(exist_ok=True)
    (work / "icon_full.svg").write_text(svg(False), encoding="utf-8")
    (work / "icon_small.svg").write_text(svg(True), encoding="utf-8")
    full = render_svg(svg(False), 1024, work / "full.png")
    small = render_svg(svg(True), 512, work / "small.png")

    sizes = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]
    frames = [down(small if s <= 32 else full, s) for s in sizes]
    ico = ROOT / "launcher" / "icon.ico"
    frames[-1].save(ico, format="ICO", sizes=[(s, s) for s in sizes], append_images=frames[:-1])
    fav = [16, 32, 48, 64]
    down(full, 64).save(ROOT / "static" / "favicon.ico", format="ICO", sizes=[(s, s) for s in fav],
                        append_images=[down(small if s <= 32 else full, s) for s in fav])
    down(full, 512).save(ROOT / "static" / "logo.png")
    down(small, 96).save(ROOT / "static" / "logo_small.png")

    W = sum(s + 28 for s in sizes) + 28
    prev = Image.new("RGB", (W, 600), (240, 240, 240))
    ImageDraw.Draw(prev).rectangle((0, 300, W, 600), fill=(28, 28, 30))
    x = 28
    for s, f in zip(sizes, frames):
        prev.paste(f, (x, 150 - s // 2), f)
        prev.paste(f, (x, 450 - s // 2), f)
        x += s + 28
    prev.save(ROOT / "launcher" / "icon_preview.png")
    down(full, 512).save(ROOT / "launcher" / "icon_512.png")
    print("ok", ico)


if __name__ == "__main__":
    build()
