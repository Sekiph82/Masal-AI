"""Code-drawn Masal face (SVG), parameterised so expressions can be animated smoothly.

Every feature is a function of a small set of controls (mouth open/smile, brows, eyelids, cheeks).
Neutral = all controls 0. Rendering: resvg (pip install resvg-py). Canvas 672x672.

Usage: py -3 Tools/masal_face.py out.png [--glasses]
"""
from __future__ import annotations
import argparse
from dataclasses import dataclass
from pathlib import Path

W = 672
SKIN = "#e9b8a3"
SKIN_SHADE = "#c98f7a"
HAIR = "#6b4330"
HAIR_DARK = "#3f2519"
HAIR_LIGHT = "#9a6a4b"
LIP = "#c77f78"
IRIS = "#5a3a2a"


@dataclass
class Face:
    smile: float = 0.0      # 0..1 mouth corners up, cheeks lift, eyes narrow
    open: float = 0.0       # 0..1 jaw/lips open
    upper_lip: float = 0.0  # 0..1 upper lip lift (speech)
    brow_up: float = 0.0    # -1..1 brows down (serious) .. up (surprise)
    brow_in: float = 0.0    # 0..1 inner brows raise (concern/sad)
    lids: float = 0.0       # -1 wide .. 1 closed
    wink_left: float = 0.0  # 0..1 viewer-left eye closed
    look_x: float = 0.0     # -1..1 gaze
    look_y: float = 0.0
    frown: float = 0.0      # 0..1 mouth corners down
    head_tilt: float = 0.0  # degrees


def _eye(cx: float, cy: float, f: Face, closed: float, side: int) -> str:
    w, h = 36.0, 31.0
    close = max(0.0, min(1.0, closed))
    wide = max(0.0, -closed)
    top = cy - h - 4 * wide
    bottom = cy + h * 0.72 - 6 * f.smile
    # upper lid edge moves from the eye's top (open) to the lower lash line (closed)
    lid = top + (bottom - top) * close * 0.98
    ix, iy = cx + f.look_x * 9, cy + 1 + f.look_y * 6
    clip = f"eye{side}"
    outline = f"M{cx-w},{cy+2} C{cx-w*0.6},{top} {cx+w*0.6},{top} {cx+w},{cy-1} C{cx+w*0.6},{bottom} {cx-w*0.6},{bottom} {cx-w},{cy+2}Z"
    lid_path = (f"M{cx-w-6},{top-40} L{cx+w+6},{top-40} L{cx+w+6},{cy-1} "
                f"C{cx+w*0.6},{lid + (cy-lid)*0.1} {cx-w*0.6},{lid + (cy-lid)*0.1} {cx-w-6},{cy+2}Z")
    lash = f"M{cx-w},{cy+2} C{cx-w*0.6},{lid + (cy-lid)*0.1} {cx+w*0.6},{lid + (cy-lid)*0.1} {cx+w},{cy-1}"
    return f"""
  <clipPath id="{clip}"><path d="{outline}"/></clipPath>
  <path d="{outline}" fill="#f7f0ea"/>
  <g clip-path="url(#{clip})">
    <circle cx="{ix}" cy="{iy}" r="19" fill="url(#iris)"/>
    <circle cx="{ix}" cy="{iy}" r="19" fill="none" stroke="#3a2418" stroke-width="2"/>
    <circle cx="{ix}" cy="{iy}" r="8" fill="#160d09"/>
    <circle cx="{ix+5}" cy="{iy-6}" r="3.6" fill="#fff" opacity="0.92"/>
    <path d="{lid_path}" fill="url(#lid)"/>
  </g>
  <path d="{lash}" fill="none" stroke="#2e1b12" stroke-width="3.6" stroke-linecap="round"/>
  <path d="M{cx-w+3},{cy+4} C{cx-w*0.5},{bottom+1} {cx+w*0.5},{bottom+1} {cx+w-3},{cy+2}" fill="none" stroke="#a8725f" stroke-width="1.5" opacity="0.55"/>
  <path d="M{cx-w+2},{top-6 + 10*close} C{cx-w*0.4},{top-14+10*close} {cx+w*0.4},{top-14+10*close} {cx+w},{top-4+10*close}" fill="none" stroke="#c08a76" stroke-width="2.2" opacity="0.5"/>
"""


def _brow(cx: float, cy: float, f: Face, side: int) -> str:
    # side: -1 viewer-left, +1 viewer-right; inner end is toward the nose.
    lift = -f.brow_up * 14
    inner_lift = -f.brow_in * 12
    ix, ox = cx - side * 40, cx + side * 48
    iy = cy + lift + inner_lift + 2
    oy = cy + lift + 6 + f.brow_in * 4
    mx, my = cx + side * 6, cy + lift - 7 + inner_lift * 0.4
    return (f'<path d="M{ix},{iy} Q{mx},{my} {ox},{oy} Q{mx},{my+8} {ix},{iy+9}Z" '
            f'fill="#5a3726" opacity="0.88"/>')


def _mouth(f: Face) -> str:
    cx, cy = 360.0, 441.0
    half = 47 + 10 * f.smile - 4 * f.open
    corner = cy - 10 * f.smile + 9 * f.frown
    gap = 26 * f.open
    up = gap * 0.35 + 7 * f.upper_lip
    down = gap * 0.65
    top_mid = cy - up
    bot_mid = cy + down
    parts = []
    if gap > 1.5:
        parts.append(
            f'<path d="M{cx-half+4},{corner} Q{cx},{top_mid-2} {cx+half-4},{corner} '
            f'Q{cx},{bot_mid+gap*0.35+6*f.smile} {cx-half+4},{corner}Z" fill="#5b2a2c"/>')
        if f.smile > 0.3:
            parts.append(f'<path d="M{cx-half*0.7},{top_mid+1} Q{cx},{top_mid+8} {cx+half*0.7},{top_mid+1} '
                         f'L{cx+half*0.6},{top_mid+7} Q{cx},{top_mid+12} {cx-half*0.6},{top_mid+7}Z" fill="#f4ece6"/>')
    # upper lip: cupid's bow
    parts.append(
        f'<path d="M{cx-half},{corner} Q{cx-half*0.55},{top_mid-12} {cx-9},{top_mid-11} Q{cx},{top_mid-7} {cx+9},{top_mid-11} '
        f'Q{cx+half*0.55},{top_mid-12} {cx+half},{corner} Q{cx},{top_mid+3} {cx-half},{corner}Z" fill="{LIP}"/>')
    # lower lip
    parts.append(
        f'<path d="M{cx-half+3},{corner+1} Q{cx},{bot_mid+2} {cx+half-3},{corner+1} '
        f'Q{cx+half*0.5},{bot_mid+23-4*f.smile} {cx},{bot_mid+24-4*f.smile} Q{cx-half*0.5},{bot_mid+23-4*f.smile} {cx-half+3},{corner+1}Z" fill="url(#lowerlip)"/>')
    parts.append(f'<path d="M{cx-half+2},{corner} Q{cx},{(top_mid+bot_mid)/2+2+3*f.smile} {cx+half-2},{corner}" '
                 f'fill="none" stroke="#8a4b48" stroke-width="2.2" stroke-linecap="round"/>')
    return "\n  ".join(parts)


def _strands() -> str:
    import math
    import random
    rnd = random.Random(7)
    out = []
    for side in (-1, 1):
        for i in range(26):
            x0 = 352 + side * rnd.uniform(4, 30)
            spread = rnd.uniform(0.0, 1.0)
            pts = []
            for k in range(13):
                t = k / 12
                y = 16 + t * 650
                # follows the head outward, then falls down; inner strands hug the face
                bulge = math.sin(min(t * 2.2, 1) * math.pi / 2)
                x = x0 + side * (bulge * (150 + 90 * spread) + t * 26 * spread)
                x += math.sin(t * 9 + i) * 6 * t
                pts.append((x, y))
            d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}" + "".join(
                f" Q{pts[j][0]:.1f},{pts[j][1]:.1f} {(pts[j][0]+pts[j+1][0])/2:.1f},{(pts[j][1]+pts[j+1][1])/2:.1f}"
                for j in range(1, 12))
            color = rnd.choice([HAIR_LIGHT, HAIR_DARK, "#7d5139", "#b0805c"])
            out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{rnd.uniform(1.5, 3.5):.1f}" opacity="{rnd.uniform(0.25, 0.55):.2f}"/>')
    return "".join(out)


def svg(f: Face, glasses: bool = False) -> str:
    lid = max(-1.0, min(1.0, f.lids)) * 0.85 + f.smile * 0.25
    cheek = 0.22 + 0.4 * f.smile
    glasses_svg = ""
    if glasses:
        glasses_svg = """
  <g fill="#f0c3b6" fill-opacity="0.12" stroke="#d9a493" stroke-opacity="0.85" stroke-width="7">
    <rect x="206" y="266" width="150" height="90" rx="20"/>
    <rect x="366" y="266" width="152" height="90" rx="20"/>
  </g>
  <path d="M356,300 Q363,292 370,300" fill="none" stroke="#d9a493" stroke-width="6"/>"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{W}" viewBox="0 0 {W} {W}">
<defs>
  <radialGradient id="bg" cx="50%" cy="40%" r="75%"><stop offset="0" stop-color="#7d7b84"/><stop offset="1" stop-color="#5b5961"/></radialGradient>
  <radialGradient id="skin" cx="50%" cy="42%" r="62%"><stop offset="0" stop-color="#f1c6b1"/><stop offset="0.7" stop-color="{SKIN}"/><stop offset="1" stop-color="{SKIN_SHADE}"/></radialGradient>
  <radialGradient id="cheek" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#e0857a" stop-opacity="{cheek}"/><stop offset="1" stop-color="#e0857a" stop-opacity="0"/></radialGradient>
  <linearGradient id="lid" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{SKIN}"/><stop offset="1" stop-color="#d9a38e"/></linearGradient>
  <filter id="soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="14"/></filter>
  <filter id="hairsoft"><feGaussianBlur stdDeviation="1.2"/></filter>
  <radialGradient id="iris" cx="45%" cy="40%" r="60%"><stop offset="0" stop-color="#8a5b3c"/><stop offset="1" stop-color="{IRIS}"/></radialGradient>
  <linearGradient id="hair" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#5a3626"/><stop offset="0.45" stop-color="{HAIR}"/><stop offset="1" stop-color="{HAIR_LIGHT}"/></linearGradient>
  <linearGradient id="lowerlip" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c47c74"/><stop offset="1" stop-color="#d99a90"/></linearGradient>
  <linearGradient id="neck" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#b9806c"/><stop offset="0.35" stop-color="{SKIN}"/></linearGradient>
</defs>
<rect width="{W}" height="{W}" fill="url(#bg)"/>
<g transform="rotate({f.head_tilt} 360 400)">
  <!-- back hair -->
  <path d="M150,250 C140,90 250,8 352,10 C470,10 560,90 548,250 C560,400 600,520 640,672 L60,672 C100,520 140,400 150,250Z" fill="url(#hair)"/>
  <!-- neck and shirt -->
  <path d="M304,500 L300,612 Q360,642 420,612 L416,500Z" fill="url(#neck)"/>
  <ellipse cx="360" cy="540" rx="70" ry="22" fill="#9e6656" opacity="0.5" filter="url(#soft)"/>
  <path d="M40,672 C90,612 200,598 290,600 Q360,640 430,592 C520,585 600,600 640,672Z" fill="#ece5dc"/>
  <path d="M290,592 Q360,640 430,592" fill="none" stroke="#d6cdc2" stroke-width="5"/>
  <!-- face -->
  <path id="face" d="M212,262 C206,178 270,130 360,130 C450,130 514,178 508,262 C514,330 524,402 502,456 C480,508 422,536 360,536 C298,536 240,508 218,456 C196,402 206,330 212,262Z" fill="url(#skin)"/>
  <clipPath id="faceclip"><path d="M212,262 C206,178 270,130 360,130 C450,130 514,178 508,262 C514,330 524,402 502,456 C480,508 422,536 360,536 C298,536 240,508 218,456 C196,402 206,330 212,262Z"/></clipPath>
  <g clip-path="url(#faceclip)" filter="url(#soft)">
    <ellipse cx="208" cy="330" rx="40" ry="150" fill="#b77a66" opacity="0.45"/>
    <ellipse cx="512" cy="330" rx="40" ry="150" fill="#b77a66" opacity="0.45"/>
    <ellipse cx="360" cy="560" rx="170" ry="50" fill="#b77a66" opacity="0.45"/>
    <ellipse cx="360" cy="135" rx="150" ry="30" fill="#c08672" opacity="0.4"/>
    <ellipse cx="292" cy="392" rx="46" ry="30" fill="#fbdccd" opacity="0.55"/>
    <ellipse cx="428" cy="392" rx="46" ry="30" fill="#fbdccd" opacity="0.55"/>
    <ellipse cx="360" cy="214" rx="70" ry="38" fill="#fbdccd" opacity="0.45"/>
    <ellipse cx="292" cy="336" rx="44" ry="12" fill="#cf957f" opacity="0.35"/>
    <ellipse cx="428" cy="336" rx="44" ry="12" fill="#cf957f" opacity="0.35"/>
    <ellipse cx="360" cy="486" rx="40" ry="16" fill="#fbdccd" opacity="0.5"/>
    <ellipse cx="360" cy="472" rx="34" ry="7" fill="#c98e7a" opacity="0.4"/>
  </g>
  <ellipse cx="266" cy="410" rx="54" ry="38" fill="url(#cheek)"/>
  <ellipse cx="454" cy="410" rx="54" ry="38" fill="url(#cheek)"/>
  <!-- brows and eyes -->
  {_brow(292, 246, f, -1)}
  {_brow(430, 246, f, 1)}
  {_eye(292, 299, f, lid + f.wink_left, 1)}
  {_eye(428, 299, f, lid, 2)}
  <!-- nose -->
  <path d="M348,322 Q344,350 336,366" fill="none" stroke="#c58b78" stroke-width="2.4" opacity="0.45"/>
  <ellipse cx="360" cy="366" rx="24" ry="18" fill="#f3c2ad"/>
  <path d="M342,330 Q336,356 334,372" fill="none" stroke="#d29c88" stroke-width="7" opacity="0.35"/>
  <path d="M378,330 Q384,356 386,372" fill="none" stroke="#d29c88" stroke-width="7" opacity="0.35"/>
  <path d="M330,378 Q326,364 338,360 M390,378 Q394,364 382,360" fill="none" stroke="#c2826f" stroke-width="2.6" opacity="0.7"/>
  <path d="M336,382 Q344,374 352,383 M384,382 Q376,374 368,383" fill="none" stroke="#8f5546" stroke-width="3.4" stroke-linecap="round"/>
  <path d="M340,386 Q360,394 380,386" fill="none" stroke="#c98d7a" stroke-width="2" opacity="0.5"/>
  <!-- philtrum -->
  <path d="M353,394 L351,418 M367,394 L369,418" stroke="#d29a86" stroke-width="2" opacity="0.4"/>
  {_mouth(f)}
  <circle cx="332" cy="497" r="2.6" fill="#8a5a48" opacity="0.8"/>
  <!-- front hair strands framing the face -->
  <path d="M352,12 C296,58 244,118 226,186 C210,248 206,330 210,420 C214,500 236,560 286,600 L300,672 L170,672 C140,560 140,420 150,300 C160,170 236,58 352,12Z" fill="url(#hair)"/>
  <path d="M352,12 C412,58 474,118 496,186 C514,248 518,330 514,420 C510,500 488,560 436,600 L420,672 L556,672 C584,560 584,420 572,300 C562,170 482,58 352,12Z" fill="url(#hair)"/>
  <mask id="hairmask"><path d="M150,250 C140,90 250,8 352,10 C470,10 560,90 548,250 C560,400 600,520 640,672 L60,672 C100,520 140,400 150,250Z" fill="#fff"/>
    <path d="M212,262 C206,178 270,130 360,130 C450,130 514,178 508,262 C514,330 524,402 502,456 C480,508 422,536 360,536 C298,536 240,508 218,456 C196,402 206,330 212,262Z" fill="#000"/>
    <path d="M300,500 L300,620 Q360,650 420,620 L420,500Z M40,672 C90,612 200,598 290,600 Q360,640 430,592 C520,585 600,600 640,672Z" fill="#000"/></mask>
  <g filter="url(#hairsoft)" mask="url(#hairmask)">{_strands()}</g>
  {glasses_svg}
</g>
</svg>"""


def render(face: Face, glasses: bool = False) -> bytes:
    import resvg_py
    return bytes(resvg_py.svg_to_bytes(svg_string=svg(face, glasses)))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--glasses", action="store_true")
    a = p.parse_args()
    a.out.write_bytes(render(Face(), a.glasses))


if __name__ == "__main__":
    main()
