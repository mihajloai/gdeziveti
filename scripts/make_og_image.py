"""Pravi sliku za deljenje linka (src/assets/og.png, 1200×630) – mapa opština obojena po prosečnoj neto plati.

Pokreće se ručno, samo kad želimo novu sliku (nije deo redovnog builda):
    pip install cairosvg
    python3 scripts/make_og_image.py
"""
import sys
from pathlib import Path

import cairosvg

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402

SEQ = ["#cde2fb", "#9ec5f4", "#5598e7", "#256abf", "#104281"]
NODATA = "#e8e7e2"


def main():
    data = build.build_dataset()
    mp = build.load_map()
    vals = {u["slug"]: u["v"].get("neto") for u in data["units"]}
    known = sorted(v for v in vals.values() if v is not None)
    breaks = [known[int(len(known) * q / 5)] for q in range(1, 5)]

    def color(slug):
        v = vals.get(slug)
        if v is None:
            return NODATA
        return SEQ[sum(v >= b for b in breaks)]

    # mapa desno, visine 570 px
    mh = 570.0
    sc = mh / mp["h"]
    mw = mp["w"] * sc
    mx, my = 1200 - mw - 40, 30
    paths = "".join(f'<path d="{p["d"]}" fill="{color(p["slug"])}"/>' for p in mp["paths"])
    n = len(data["units"])
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<rect width="1200" height="630" fill="#f9f9f7"/>
<g transform="translate({mx:.1f},{my}) scale({sc:.4f})" stroke="#f9f9f7" stroke-width="{0.8 / sc:.2f}" stroke-linejoin="round">{paths}</g>
<g font-family="Inter, DejaVu Sans, sans-serif" fill="#0b0b0b">
  <path transform="translate(64,92) scale(2)" d="M16 2C10 2 5.5 6.6 5.5 12.4 5.5 20 16 30 16 30s10.5-10 10.5-17.6C26.5 6.6 22 2 16 2z" fill="#256abf"/>
  <circle cx="96" cy="117" r="8.4" fill="#f9f9f7"/>
  <text x="140" y="138" font-size="58" font-weight="800">Gde živeti</text>
  <text x="64" y="250" font-size="40" font-weight="700">Plate, cene stanova</text>
  <text x="64" y="302" font-size="40" font-weight="700">i pristupačnost u</text>
  <text x="64" y="354" font-size="40" font-weight="700">svih {n} opština Srbije</text>
  <text x="64" y="430" font-size="26" fill="#52514e">Mapa, poređenje i kviz „Gde da živim?“</text>
  <text x="64" y="468" font-size="26" fill="#52514e">Besplatno, iz zvaničnih podataka.</text>
  <text x="64" y="568" font-size="30" font-weight="700" fill="#256abf">gdeziveti.rs</text>
</g>
</svg>'''
    out = ROOT / "src" / "assets" / "og.png"
    cairosvg.svg2png(bytestring=svg.encode("utf-8"), write_to=str(out), output_width=1200, output_height=630)
    print(f"wrote {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
