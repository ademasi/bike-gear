"""Draw the Bike Gear brand images (chainring + battery badge) into custom_components/bike_gear/brand/.

Run from the repo root: uv run assets/make_brand.py  (needs rsvg-convert and oxipng).
"""

import math
import subprocess
from pathlib import Path

OUT = Path("custom_components/bike_gear/brand")
BLUE_A, BLUE_B, BADGE = "#2196F3", "#1565C0", "#0D47A1"


def chainring(cx: float, cy: float) -> str:
    teeth, r_tip, r_root = 30, 168, 150
    pts = []
    for i in range(teeth):
        a0 = 2 * math.pi * i / teeth
        step = 2 * math.pi / teeth
        for frac, r in ((0.00, r_root), (0.22, r_tip), (0.50, r_tip), (0.72, r_root)):
            a = a0 + frac * step
            pts.append(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}")
    ring = f"M{' L'.join(pts)} Z"
    r_in = 118  # inner edge of the ring band
    hole = (f"M{cx + r_in},{cy} A{r_in},{r_in} 0 1,0 {cx - r_in},{cy} "
            f"A{r_in},{r_in} 0 1,0 {cx + r_in},{cy} Z")
    arms = []
    for k in range(5):
        a = math.radians(-90 + 72 * k)
        x1, y1 = cx + 40 * math.cos(a), cy + 40 * math.sin(a)
        x2, y2 = cx + 128 * math.cos(a), cy + 128 * math.sin(a)
        arms.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                    f'stroke="#fff" stroke-width="30" stroke-linecap="round"/>')
        bx, by = cx + 104 * math.cos(a), cy + 104 * math.sin(a)
        arms.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="7" fill="{BLUE_B}"/>')
    return (f'<path d="{ring} {hole}" fill="#fff" fill-rule="evenodd"/>'
            + "".join(arms)
            + f'<circle cx="{cx}" cy="{cy}" r="50" fill="#fff"/>'
            + f'<circle cx="{cx}" cy="{cy}" r="22" fill="{BLUE_B}"/>')


def battery_badge(cx: float, cy: float) -> str:
    w, h = 74, 40
    x, y = cx - w / 2 - 4, cy - h / 2
    bars = "".join(
        f'<rect x="{x + 9 + i * 19}" y="{y + 9}" width="14" height="{h - 18}" rx="2" fill="#fff"/>'
        for i in range(3)
    )
    return (f'<circle cx="{cx}" cy="{cy}" r="76" fill="{BADGE}" stroke="#fff" stroke-width="10"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="none" stroke="#fff" stroke-width="6"/>'
            f'<rect x="{x + w + 3}" y="{cy - 9}" width="9" height="18" rx="3" fill="#fff"/>' + bars)


def icon_svg() -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="{BLUE_A}"/><stop offset="1" stop-color="{BLUE_B}"/></linearGradient></defs>
<rect width="512" height="512" rx="112" fill="url(#g)"/>
{chainring(236, 236)}
{battery_badge(392, 392)}
</svg>'''


def logo_svg(text_color: str) -> str:
    # icon on the left, wordmark on the right; rendered wide, then trimmed and scaled
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="512" viewBox="0 0 1800 512">
<g>{icon_svg().split(">", 1)[1].rsplit("</svg>", 1)[0]}</g>
<text x="580" y="318" font-family="Noto Sans, Inter, sans-serif" font-weight="700" font-size="200"
 fill="{text_color}" letter-spacing="-4">Bike Gear</text>
</svg>'''


def render(svg: str, name: str, width: int | None, height: int) -> None:
    """Render; width None = keep the aspect ratio after trimming the empty margin."""
    path = OUT / name
    if width is not None:
        subprocess.run(["rsvg-convert", "-w", str(width), "-h", str(height), "-o", str(path)],
                       input=svg.encode(), check=True)
    else:
        big = subprocess.run(["rsvg-convert", "-h", "1024"], input=svg.encode(),
                             check=True, capture_output=True).stdout
        subprocess.run(["magick", "png:-", "-trim", "+repage", "-resize", f"x{height}", str(path)],
                       input=big, check=True)
    subprocess.run(["oxipng", "-q", "-o", "max", "--strip", "safe", str(path)], check=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    (Path(__file__).parent / "icon.svg").write_text(icon_svg())
    render(icon_svg(), "icon.png", 256, 256)
    render(icon_svg(), "icon@2x.png", 512, 512)
    for prefix, color in (("", "#1C2B39"), ("dark_", "#FFFFFF")):
        render(logo_svg(color), f"{prefix}logo.png", None, 128)
        render(logo_svg(color), f"{prefix}logo@2x.png", None, 256)
