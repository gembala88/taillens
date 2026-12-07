"""Render terminal-style PNG frames for the TailLens demo and README.

Uses only Pillow + DejaVu Sans Mono (both present on this VM). Frames:
- demo/screenshot-dd.png (README): real `taillens dd` output.
- demo/screenshot-watch.png (README): real watch explainer output.
- demo/frames/*.png: title, dd, memo, watch, architecture, closing cards
  for the demo video (1280x720).
"""

import os
import textwrap

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO = os.path.join(ROOT, "demo")
FRAMES = os.path.join(DEMO, "frames")

MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONO_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SANS_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BG = (13, 17, 23)
PANEL = (22, 27, 34)
FG = (230, 237, 243)
DIM = (139, 148, 158)
GREEN = (63, 185, 80)
BLUE = (88, 166, 255)
YELLOW = (210, 153, 34)
ACCENT = (88, 166, 255)


def _font(path, size):
    return ImageFont.truetype(path, size)


def render_terminal(lines, path, width=1280, height=720, font_size=21,
                    title="$ taillens"):
    """Render lines of terminal text into a dark PNG."""
    img = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([24, 24, width - 24, height - 24], radius=14,
                           fill=PANEL)
    # window dots
    for i, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        draw.ellipse([48 + i * 28, 44, 62 + i * 28, 58], fill=color)
    draw.text((150, 42), title, font=_font(MONO_BOLD, 18), fill=DIM)
    font = _font(MONO, font_size)
    y = 84
    line_h = int(font_size * 1.55)
    max_chars = int((width - 110) // (font_size * 0.6))
    for raw in lines:
        line = raw.rstrip("\n")
        if len(line) > max_chars:
            line = line[: max_chars - 1] + "…"
        color = FG
        if line.startswith("$ ") or line.startswith("python"):
            color = GREEN
        elif line.startswith("# ") or line.startswith("**Verdict"):
            color = BLUE
        elif line.startswith("Data source") or line.startswith("Note:"):
            color = YELLOW
        draw.text((56, y), line, font=font, fill=color)
        y += line_h
        if y > height - 60:
            break
    img.save(path)
    return path


def render_card(lines, path, width=1280, height=720, title_size=64,
                body_size=30, accent=ACCENT):
    """Render a centered title card."""
    img = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(img)
    title_font = _font(SANS_BOLD, title_size)
    body_font = _font(SANS, body_size)
    small_font = _font(MONO, 22)
    total_h = len(lines) * (body_size + 18) + 120
    y = (height - total_h) // 2
    for i, line in enumerate(lines):
        font = title_font if i == 0 else body_font
        color = FG if i == 0 else DIM
        if i == 0:
            draw.text((width // 2, y), line, font=font, fill=color,
                      anchor="ma")
            y += title_size + 30
            draw.line([width // 2 - 120, y, width // 2 + 120, y],
                      fill=accent, width=4)
            y += 40
        else:
            draw.text((width // 2, y), line, font=font, fill=color,
                      anchor="ma")
            y += body_size + 18
    draw.text((width // 2, height - 60), "github.com/gembala88/taillens",
              font=small_font, fill=DIM, anchor="ma")
    img.save(path)
    return path


def _escape_xml(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def render_terminal_svg(lines, path, width=1280, height=720, font_size=21,
                        title="$ taillens"):
    """Render terminal lines as SVG (text, so it can ship in the repo)."""
    parts = []
    parts.append(
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">'
        % (width, height))
    parts.append('<rect width="100%%" height="100%%" fill="#0d1117"/>')
    parts.append('<rect x="24" y="24" width="%d" height="%d" rx="14" '
                 'fill="#161b22"/>' % (width - 48, height - 48))
    for i, color in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        parts.append('<circle cx="%d" cy="51" r="7" fill="%s"/>'
                     % (55 + i * 28, color))
    parts.append('<text x="150" y="58" font-family="monospace" font-size="18" '
                 'fill="#8b949e">%s</text>' % _escape_xml(title))
    y = 100
    line_h = int(font_size * 1.55)
    max_chars = int((width - 110) // (font_size * 0.6))
    for raw in lines:
        line = raw.rstrip("\n")
        if len(line) > max_chars:
            line = line[: max_chars - 1] + "…"
        color = "#e6edf3"
        if line.startswith("$ ") or line.startswith("python"):
            color = "#3fb950"
        elif line.startswith("# ") or line.startswith("**Verdict"):
            color = "#58a6ff"
        elif line.startswith("Data source") or line.startswith("Note:"):
            color = "#d29922"
        parts.append('<text x="56" y="%d" font-family="monospace" '
                     'font-size="%d" fill="%s">%s</text>'
                     % (y, font_size, color, _escape_xml(line)))
        y += line_h
        if y > height - 60:
            break
    parts.append("</svg>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(parts))
    return path


def main():
    os.makedirs(FRAMES, exist_ok=True)
    with open(os.path.join(DEMO, "dd-output.txt"), encoding="utf-8") as fh:
        dd_lines = fh.read().splitlines()
    render_terminal(dd_lines[:34], os.path.join(DEMO, "screenshot-dd.png"),
                    title="$ taillens dd <BONK mint>")
    render_terminal_svg(dd_lines[:34],
                        os.path.join(DEMO, "screenshot-dd.svg"),
                        title="$ taillens dd <BONK mint>")
    with open(os.path.join(DEMO, "watch-output.txt"), encoding="utf-8") as fh:
        watch_lines = fh.read().splitlines()
    render_terminal(watch_lines, os.path.join(DEMO, "screenshot-watch.png"),
                    title="$ taillens watch <mint>")
    render_terminal_svg(watch_lines,
                        os.path.join(DEMO, "screenshot-watch.svg"),
                        title="$ taillens watch <mint>")
    render_card(["TailLens"],
                os.path.join(FRAMES, "01-title.png"))
    render_terminal(dd_lines[:30], os.path.join(FRAMES, "02-dd.png"),
                    title="$ taillens dd DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263")
    render_terminal(dd_lines[30:64], os.path.join(FRAMES, "03-memo.png"),
                    title="$ taillens dd — score breakdown")
    render_terminal(watch_lines, os.path.join(FRAMES, "04-watch.png"),
                    title="$ taillens watch <mint> — why did it move?")
    render_card(["How it works",
                 "CoinGecko API  →  market + onchain data",
                 "Solana RPC  →  mint authority, supply, holders",
                 "Transparent score  →  memo with sources"],
                os.path.join(FRAMES, "05-how.png"), title_size=56)
    render_card(["TailLens",
                 "Know the token before you touch it."],
                os.path.join(FRAMES, "06-close.png"))
    print("frames written to", FRAMES)


if __name__ == "__main__":
    main()
