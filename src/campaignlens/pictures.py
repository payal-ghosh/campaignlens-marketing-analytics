"""Money in and money back, as SVG discs whose areas are to scale."""
import math
from html import escape

COLOURS = ("#d4ff3a", "#ff3d81", "#8fe3ff", "#ffb03a")


def discs(campaigns):
    """campaigns holds (name, spend, revenue). The larger disc is drawn first, so the smaller one stays visible."""
    scale = 150 / math.sqrt(max((max(float(a), float(b)) for _, a, b in campaigns), default=0) or 1)
    parts, x = [], 0
    for n, (name, spend, revenue) in enumerate(campaigns):
        back, paid = scale * math.sqrt(max(revenue, 0)), scale * math.sqrt(max(spend, 0))
        wide = max(back, paid, 95)
        x += wide
        rings = sorted(((back, COLOURS[n % len(COLOURS)]), (paid, "#0b1240")), reverse=True)
        parts += [f'<circle cx="{x:.0f}" cy="{310 - r:.0f}" r="{r:.1f}" fill="{colour}"/>' for r, colour in rings]
        ratio = f"{float(revenue) / float(spend):.2f}×" if spend else "Unavailable"
        parts.append(f'<text x="{x:.0f}" y="346" font-size="27" font-weight="900">{ratio}</text>'
                     f'<text x="{x:.0f}" y="372" font-size="17" font-weight="600">{escape(name)}</text>')
        x += wide + 24
    return (f'<div style="overflow-x:auto"><svg viewBox="0 0 {x:.0f} 385" style="width:100%;min-width:{x * .6:.0f}px;max-width:{x:.0f}px;fill:#fff;text-anchor:middle" role="img"'
            f' aria-label="Revenue for each rupee spent. The table below holds the figures.">{"".join(parts)}</svg></div>')
