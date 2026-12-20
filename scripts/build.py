#!/usr/bin/env python3
"""Build the static site into dist/.

Inputs (all optional except the unit list):
  data/clean/zarade.csv          naziv,neto
  data/clean/cene_stanova.csv    naziv,cena_m2
  data/clean/nezaposlenost.csv   naziv,stopa
  data/clean/stanovnistvo.csv    naziv,pop2011,pop2022
  data/clean/meta.json           {metric: {period, verified}}
  data/geo/opstine.geojson       municipality polygons (property 'slug' after prepare_geo.py)

Usage:  python3 scripts/build.py [--base /repo-name/]
"""
import csv
import json
import math
import os
import shutil
import statistics
import sys
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

sys.path.insert(0, str(Path(__file__).parent))
from geo_units import REGIONS, units  # noqa: E402
from metrics import GROUPS, METRICS, QUIZ_WEIGHTS  # noqa: E402
from cirilica import html_to_cyr, to_cyr  # noqa: E402
from cesta_pitanja import build_faq  # noqa: E402
from indexnow import KEY as INDEXNOW_KEY  # noqa: E402
from rang_liste import RANKINGS  # noqa: E402

CYR_DIR = "cir/"  # ćirilična verzija sajta: /cir/… (iste stranice, pravljene uz latinične)

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
DIST = ROOT / "dist"
EUR_RSD = 117.2  # NBS middle rate; overwritten by data/clean/eur.json if present


def read_csv(name):
    p = CLEAN / name
    if not p.exists():
        return {}
    with p.open(encoding="utf-8") as f:
        return {r["naziv"].strip(): r for r in csv.DictReader(f)}


def num(x):
    try:
        return float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return None


AIR_YEAR = 2025  # year of data/manual/vazduh.csv (updated by hand, see data/manual/README.md)


def conn_score(c, h, a, s=None):
    """0-100: nearest business centre (50%), motorway (25%), airport or fast-rail station,
    whichever is closer (25%)."""
    def part(minutes, zero_at):
        return max(0.0, 1 - minutes / zero_at) * 100
    far = a if s is None else min(a, s)
    return round(0.5 * part(c, 150) + 0.25 * part(h, 90) + 0.25 * part(far, 180))


def period_year(txt):
    import re
    ys = [int(y) for y in re.findall(r"(20\d\d)", txt or "")]
    return max(ys) if ys else None


def checked_date():
    """Datum poslednje provere izvora (piše ga mesečna GitHub akcija) ili None."""
    p = CLEAN / "poslednja_provera.txt"
    try:
        return date.fromisoformat(p.read_text().strip()[:10])
    except (OSError, ValueError):
        return None


def data_checked():
    """Datum poslednje provere izvora, npr. „12. 11. 2026.“."""
    d = checked_date()
    return f"{d.day}. {d.month}. {d.year}." if d else None


def excluded(meta):
    """Ručno isključeni podaci (data/manual/izuzeci.csv): naziv → pokazatelji koji se ne prikazuju.
    Izuzetak važi samo za godinu podataka koja je navedena, pa nova objava RZS-a ponovo prikazuje broj."""
    p = ROOT / "data" / "manual" / "izuzeci.csv"
    out = {}
    if p.exists():
        with p.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                year = (meta.get(r["pokazatelj"]) or {}).get("year")
                if str(year) == r["godina"].strip():
                    out.setdefault(r["naziv"], set()).add(r["pokazatelj"])
    return out


def build_dataset():
    global EUR_RSD
    meta = json.loads((CLEAN / "meta.json").read_text()) if (CLEAN / "meta.json").exists() else {}
    if (CLEAN / "eur.json").exists():
        EUR_RSD = json.loads((CLEAN / "eur.json").read_text())["rate"]
    R = {n: read_csv(f) for n, f in {
        "wages": "zarade.csv", "prices": "cene_stanova.csv", "unemp": "nezaposlenost.csv", "pop": "stanovnistvo.csv",
        "age": "starost.csv", "nat": "prirastaj.csv", "kg": "vrtici.csv", "tour": "turizam.csv", "crime": "kriminal.csv",
        "water": "voda.csv", "conn": "povezanost.csv"}.items()}
    air_p = ROOT / "data" / "manual" / "vazduh.csv"
    air = {}
    if air_p.exists():
        with air_p.open(encoding="utf-8") as f:
            air = {r["naziv"]: r for r in csv.DictReader(f)}
    meta.setdefault("vazduh", {"period": f"{AIR_YEAR}. godina", "year": AIR_YEAR, "verified": True})
    skip = excluded(meta)

    out = []
    for u in units():
        n = u["name"]
        g = lambda key, col: num(R[key].get(n, {}).get(col))  # noqa: E731
        v, c, d = {}, {}, {}
        v["neto"] = g("wages", "neto")
        v["cena_m2"] = g("prices", "cena_m2")
        v["nezaposlenost"] = g("unemp", "stopa")
        p11, p22 = g("pop", "pop2011"), g("pop", "pop2022")
        pest = g("pop", "pop_procena")
        # 2011 census was boycotted by most of the Albanian population in these three municipalities,
        # so the 2011 figure is not comparable (RZS note).
        comparable = n not in ("Preševo", "Bujanovac", "Medveđa")
        v["pop_promena"] = round((p22 / p11 - 1) * 100, 1) if p11 and p22 and comparable else None
        v["godine_stan"] = round(50 * v["cena_m2"] * EUR_RSD / (v["neto"] * 12), 1) if v["neto"] and v["cena_m2"] else None
        v["starost"] = g("age", "prosecna_starost")
        v["prirastaj"] = g("nat", "prirastaj_na_1000")
        if n in R["nat"]:
            d["prirastaj"] = {"rodjeni": g("nat", "rodjeni_na_1000"), "umrli": g("nat", "umrli_na_1000")}
        v["vrtici"] = g("kg", "odbijeni_pct")
        if n in R["kg"]:
            d["vrtici"] = {"nisu_primljeni": g("kg", "nisu_primljeni"), "upisani": g("kg", "upisani"),
                           "privatni_pct": g("kg", "privatni_pct")}
        v["turizam"] = g("tour", "nocenja_12m")
        if n in R["tour"]:
            d["turizam"] = {"po_stanovniku": g("tour", "nocenja_po_stanovniku")}
        v["kriminal"] = g("crime", "nasilni_imovinski_na_10000")
        if n in R["crime"]:
            d["kriminal"] = {"ukupno": g("crime", "osudjeni_ukupno"), "zivot": g("crime", "protiv_zivota_i_tela"),
                             "imovina": g("crime", "protiv_imovine")}
        if n in R["conn"]:
            mc, mh, ma = g("conn", "min_centar"), g("conn", "min_autoput"), g("conn", "min_aerodrom")
            ms = g("conn", "min_stanica")
            v["povezanost"] = conn_score(mc, mh, ma, ms)
            d["povezanost"] = {"centar": R["conn"][n]["centar"], "min_centar": mc, "min_autoput": mh,
                               "aerodrom": R["conn"][n]["aerodrom"], "min_aerodrom": ma,
                               "stanica": R["conn"][n]["stanica"], "min_stanica": ms}
        else:
            v["povezanost"] = None
        if n in R["water"]:
            c["voda"] = R["water"][n]["kategorija"]
            d["voda"] = {"fh": num(R["water"][n]["fizicko_hemijska_pct"]), "mb": num(R["water"][n]["mikrobioloska_pct"])}
        if n in air:
            cat = air[n]["kategorija"]
            pm25 = num(air[n].get("pm25"))
            if cat == "meri_se" and ((num(air[n]["pm10_dani"]) or 0) > 35 or (pm25 or 0) > 25):
                cat = "cesto"
            c["vazduh"] = cat
            d["vazduh"] = {"pm10_dani": num(air[n]["pm10_dani"]), "mesto": air[n]["merno_mesto"],
                           "pm25": pm25, "pm25_mesto": air[n].get("pm25_mesto") or "", "napomena": air[n]["napomena"]}
        for k in skip.get(n, ()):
            v[k] = None
            c.pop(k, None)
            d.pop(k, None)
        # broj stanovnika: najnovija godišnja procena RZS (sredina godine); popis 2022. kao rezerva i za poređenje
        row = {**u, "population": int(pest or p22) if (pest or p22) else None,
               "pop_is_estimate": bool(pest), "pop2022": int(p22) if p22 else None,
               "v": v, "c": c, "d": d}
        if skip.get(n):
            # ručno sakriveni podaci: za njih ne važi objašnjenje „missing“ (izvor broj ima, mi ga ne prikazujemo)
            row["bez"] = sorted(skip[n])
        out.append(row)

    def has(k):
        if METRICS[k].get("type") == "cat":
            return any(k in x["c"] for x in out)
        return any(x["v"].get(k) is not None for x in out)

    active = [k for k in METRICS if has(k)]
    serbia = {}
    for k in METRICS:
        vals = [x["v"].get(k) for x in out if x["v"].get(k) is not None]
        serbia[k] = round(statistics.median(vals), 1) if vals else None

    this_year = date.today().year
    metrics = {}
    for k, m in METRICS.items():
        mm = dict(m)
        mm.setdefault("type", "num")
        mm["period"] = meta.get(k, {}).get("period", "")
        if k == "godine_stan":
            mm["period"] = " / ".join(filter(None, [meta.get("neto", {}).get("period"), meta.get("cena_m2", {}).get("period")]))
        if k == "povezanost":
            mm["period"] = "putna mreža 2026."
        mm["year"] = meta.get(k, {}).get("year") or period_year(mm["period"])
        mm["verified"] = meta.get(k, {}).get("verified", True)
        age = this_year - mm["year"] if mm.get("year") else 0
        if m.get("census"):
            mm["freshness"] = "Najnoviji dostupni podaci – popis se sprovodi jednom u 10 godina."
            mm["stale"] = False
        elif age >= 3:
            mm["freshness"] = f"Najnoviji podaci koje je izvor objavio, ali su stari {age} {godina_word(age)} – noviji još nisu objavljeni."
            mm["stale"] = True
        else:
            mm["freshness"] = "Najnoviji dostupni podaci."
            mm["stale"] = False
        metrics[k] = mm

    # godina procene broja stanovnika i da li je najnovija: RZS objavljuje procenu za prethodnu godinu oko 1. jula
    pop_year = meta.get("population", {}).get("year") or period_year(meta.get("population", {}).get("period"))
    today = date.today()
    expected = today.year - 1 if today.month >= 7 else today.year - 2
    pop_info = {"year": pop_year, "latest": bool(pop_year) and pop_year >= expected}

    return {
        "updated": date.today().isoformat(),
        "pop_est": pop_info,
        "checked": data_checked(),
        "eur_rate": EUR_RSD,
        "order": active,
        "groups": GROUPS,
        "metrics": metrics,
        "regions": REGIONS,
        "serbia": serbia,
        "serbiaLabel": "medijana Srbije",
        "quizWeights": {k: v for k, v in QUIZ_WEIGHTS.items() if k in active},
        "units": out,
    }


# ---------------------------------------------------------------- map
def load_map():
    p = ROOT / "data" / "geo" / "opstine.geojson"
    if not p.exists():
        return None
    gj = json.loads(p.read_text())
    # equirectangular with cos(lat) correction, fit to 600px width
    lat0 = math.radians(44.0)
    pts = []

    def rings(geom):
        if geom["type"] == "Polygon":
            return [geom["coordinates"]]
        return geom["coordinates"]

    for f in gj["features"]:
        for poly in rings(f["geometry"]):
            for ring in poly:
                pts.extend(ring)
    xs = [x * math.cos(lat0) for x, _ in pts]
    ys = [-y for _, y in pts]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    W = 600.0
    s = W / (maxx - minx)
    H = (maxy - miny) * s

    def proj(x, y):
        return ((x * math.cos(lat0) - minx) * s, (-y - miny) * s)

    def draw(feats, proj):
        out = []
        for f in feats:
            d = []
            for poly in rings(f["geometry"]):
                for ring in poly:
                    seg = []
                    for i, (x, y) in enumerate(ring):
                        px, py = proj(x, y)
                        seg.append(("M" if i == 0 else "L") + f"{px:.1f},{py:.1f}")
                    d.append("".join(seg) + "Z")
            props = f["properties"]
            out.append({"slug": props.get("slug") or "", "name": props.get("name", ""), "d": "".join(d)})
        return out

    paths = draw(gj["features"], proj)

    # Beograd uvećano: 17 gradskih opština su na celoj mapi premale za dodir prstom
    bg_slugs = {u["slug"] for u in units() if u["region"] == "BG"}
    bg = [f for f in gj["features"] if (f["properties"].get("slug") or "") in bg_slugs]
    inset = None
    # okvir: centralne gradske opštine (ostale beogradske se vide delimično, odsečene okvirom)
    core = {"vracar", "stari-grad", "savski-venac", "novi-beograd", "zvezdara", "rakovica"}
    core_f = [f for f in bg if (f["properties"].get("slug") or "") in core]
    if bg and core_f:
        bpts = [pt for f in core_f for poly in rings(f["geometry"]) for ring in poly for pt in ring]
        bx = [x * math.cos(lat0) for x, _ in bpts]
        by = [-y for _, y in bpts]
        padx, pady = (max(bx) - min(bx)) * 0.12, (max(by) - min(by)) * 0.12
        bminx, bminy = min(bx) - padx, min(by) - pady
        bs = W / (max(bx) + padx - bminx)
        bH = (max(by) + pady - bminy) * bs

        def bproj(x, y):
            return ((x * math.cos(lat0) - bminx) * bs, (-y - bminy) * bs)

        def label_at(f):
            # težište najvećeg prstena (dovoljno dobro za kratak natpis)
            ring = max((r for poly in rings(f["geometry"]) for r in poly[:1]), key=len)
            pts = [bproj(x, y) for x, y in ring]
            a = cx = cy = 0.0
            for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                k = x0 * y1 - x1 * y0
                a += k
                cx += (x0 + x1) * k
                cy += (y0 + y1) * k
            return (cx / (3 * a), cy / (3 * a)) if a else pts[0]

        labels = []
        for f in core_f:
            x, y = label_at(f)
            labels.append({"x": round(x, 1), "y": round(y, 1), "name": f["properties"].get("name", "")})
        inset = {"w": round(W), "h": round(bH), "paths": draw(bg, bproj), "labels": labels}
    return {"w": round(W), "h": round(H), "paths": paths, "inset": inset}


# ---------------------------------------------------------------- pages
def similar_units(data, u, n=6):
    core = ["neto", "cena_m2", "nezaposlenost", "starost", "prirastaj", "povezanost"]
    keys = [k for k in core if k in data["order"] and u["v"].get(k) is not None]
    if not keys:
        return []
    spreads = {}
    for k in keys:
        vals = [x["v"][k] for x in data["units"] if x["v"].get(k) is not None]
        spreads[k] = statistics.pstdev(vals) or 1
    scored = []
    for x in data["units"]:
        if x["slug"] == u["slug"]:
            continue
        dist, cnt = 0.0, 0
        for k in keys:
            if x["v"].get(k) is None:
                continue
            dist += ((x["v"][k] - u["v"][k]) / spreads[k]) ** 2
            cnt += 1
        if cnt:
            scored.append((dist / cnt, x))
    scored.sort(key=lambda t: t[0])
    return [x for _, x in scored[:n]]


def ranks(data):
    r = {}
    for k in data["order"]:
        m = data["metrics"][k]
        if m["type"] == "cat":
            continue
        vals = [x for x in data["units"] if x["v"].get(k) is not None]
        vals.sort(key=lambda x: x["v"][k], reverse=(m["better"] != "low"))
        r[k] = {}
        for i, x in enumerate(vals):
            r[k][x["slug"]] = r[k][vals[i - 1]["slug"]] if i and vals[i - 1]["v"][k] == x["v"][k] else i + 1
        r[k]["_n"] = len(vals)
    return r


def fmt_num(v, m=None):
    if v is None:
        return "—"
    dec = m and m.get("decimals")
    s = f"{v:,.1f}" if dec else f"{v:,.0f}"
    s = s.replace(",", "#").replace(".", ",").replace("#", ".")
    if m and m.get("signed") and v > 0:
        s = "+" + s
    if m and m.get("unit"):
        s += ("" if m["unit"].startswith("/") else "\u00a0") + m["unit"]
    return s


def fmt_plain(v, dec=False):
    return fmt_num(v, {"decimals": dec}) if v is not None else "—"


def detail_text(k, u):
    d = (u.get("d") or {}).get(k)
    if not d:
        return ""
    f = fmt_plain
    if k == "povezanost":
        txt = (f"{f(d['min_centar'])} min do: {d['centar']} · {f(d['min_autoput'])} min do auto-puta · "
               f"{f(d['min_aerodrom'])} min do: {d['aerodrom']}")
        if d.get("min_stanica") is not None:
            txt += f" · {f(d['min_stanica'])} min do brzog voza ({d['stanica']})"
        return txt
    if k == "vazduh":
        parts = []
        if d.get("pm10_dani") is not None:
            parts.append(f"{f(d['pm10_dani'])} dana sa previše PM10 čestica (dozvoljeno 35)"
                         + (f", merno mesto {d['mesto']}" if d["mesto"] else ""))
        if d.get("pm25") is not None:
            pm_m = d.get("pm25_mesto") or ""
            parts.append(f"PM2.5 prosečno {f(d['pm25'])} µg/m³ godišnje (granica 25)"
                         + (f", merno mesto {pm_m}" if pm_m and pm_m != d.get("mesto") else ""))
        if d.get("napomena"):
            parts.append(d["napomena"])
        return " · ".join(parts) if (d.get("pm10_dani") is not None or d.get("pm25") is not None) else \
            "merenja postoje" + (f" · {d['napomena']}" if d.get("napomena") else "")
    if k == "voda":
        parts = []
        if d.get("fh") is not None:
            parts.append(f"hemijski neispravnih uzoraka {f(d['fh'], True)}%")
        if d.get("mb") is not None:
            parts.append(f"mikrobiološki {f(d['mb'], True)}%")
        return " · ".join(parts)
    if k == "vrtici":
        return (f"upisano dece: {f(d['upisani'])}, nije primljeno: {f(d['nisu_primljeni'])} · "
                f"u privatnim vrtićima: {f(d['privatni_pct'], True)}%")
    if k == "kriminal":
        return f"{f(d['zivot'])} protiv života i tela, {f(d['imovina'])} protiv imovine (ukupno osuđenih: {f(d['ukupno'])})"
    if k == "prirastaj":
        return f"rođeno {f(d['rodjeni'], True)}, umrlo {f(d['umrli'], True)} na 1.000 stanovnika"
    if k == "turizam" and d.get("po_stanovniku") is not None:
        return f"{f(d['po_stanovniku'], True)} noćenja po stanovniku"
    return ""


def godina_word(n):
    """Pravilan oblik reči „godina“ uz ceo broj: 1 godinu (ovde: 21, 31…), 2–4 godine, 5+ godina."""
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return "godine"
    if n % 10 == 1 and n % 100 != 11:
        return "godinu"
    return "godina"


def missing_text(m, k, u):
    """Zašto opština nema vrednost: objašnjenje iz metrics.py („missing“) ili „nema podataka“."""
    if m.get("missing") and k not in u.get("bez", ()):
        return m["missing"]
    return "nema podataka"


def opstina_word(n):
    """„opština“ uz broj: 1, 21… opština; 2–4 opštine; 5+ opština."""
    return "opštine" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "opština"


def mesta(n):
    return f"{fmt_plain(n)} {opstina_word(n)}"


def build_rankings(data, rk):
    """Rang liste (scripts/rang_liste.py): redovi, prvo/poslednje mesto i tekstovi sa brojevima iz istih podataka."""
    prices = read_csv("cene_stanova.csv")
    unemp = read_csv("nezaposlenost.csv")
    total = len(data["units"])
    M = data["metrics"]
    air_m = M.get("vazduh", {})
    severity = {"zagadjen": 0, "cesto": 1, "meri_se": 2}

    def cell(key, u):
        if key == "vs_median":
            med = data["serbia"]["neto"]
            pct = round((u["v"]["neto"] / med - 1) * 100)
            return ("+" if pct > 0 else "\u2212" if pct < 0 else "") + f"{abs(pct)}%"
        if key == "stan50":
            return fmt_num(round(u["v"]["cena_m2"] * 50, -2), {"unit": "€"})
        if key == "prodaje":
            return fmt_plain(num(prices.get(u["name"], {}).get("broj_prodaja")))
        if key == "broj_nezaposlenih":
            return fmt_plain(num(unemp.get(u["name"], {}).get("broj")))
        if key == "population":
            return fmt_plain(u.get("population"))
        if key == "vazduh_ocena":
            lv = level_of(air_m, u["c"].get("vazduh"))
            return lv["label"] if lv else ""
        if key == "pm10":
            return fmt_plain((u["d"].get("vazduh") or {}).get("pm10_dani"))
        return fmt_num(u["v"].get(key), M.get(key))

    out = []
    for r in RANKINGS:
        k = r["metric"]
        if k not in data["order"]:
            continue
        m = M[k]
        extra = []
        if k == "vazduh":
            measured = [u for u in data["units"] if u["c"].get("vazduh")]
            pm = lambda u: (u["d"].get("vazduh") or {}).get("pm25")  # noqa: E731
            ranked = sorted([u for u in measured if pm(u) is not None],
                            key=lambda u: (-pm(u), -((u["d"]["vazduh"].get("pm10_dani")) or 0)))
            extra = sorted([u for u in measured if pm(u) is None],
                           key=lambda u: (severity.get(u["c"]["vazduh"], 9), -((u["d"]["vazduh"].get("pm10_dani")) or 0), u["name"]))
            value = pm
            value_m = {"unit": "µg/m³"}
            value_label = "PM2.5 (godišnji prosek)"
            n = len(measured)
        else:
            ranked = [u for u in data["units"] if u["v"].get(k) is not None]
            ranked.sort(key=lambda u: (u["v"][k], u["name"]), reverse=False)
            if r["order"] == "desc":
                ranked.sort(key=lambda u: u["v"][k], reverse=True)
            value = lambda u, k=k: u["v"][k]  # noqa: E731
            value_m = m
            value_label = r.get("value_label") or m["short"]
            n = len(ranked)
        rows, prev = [], None
        for i, u in enumerate(ranked):
            pos = rows[-1]["rank"] if prev is not None and value(u) == prev else i + 1
            prev = value(u)
            rows.append({"rank": pos, "u": u, "value": fmt_num(value(u), value_m),
                         "cols": [cell(key, u) for _, key in r["cols"]]})
        extra_rows = [{"u": u, "cols": [cell(key, u) for _, key in r["cols"]]} for u in extra]
        if not rows:
            continue
        year = m.get("year") or ""
        period = m.get("period", "")
        fill = {"n": n, "mesta": mesta(n), "missing_mesta": mesta(total - n), "year": year,
                "period": period.rstrip(".")}
        med = statistics.median(value(u) for u in ranked) if m.get("type") != "cat" else None
        out.append({**r, "title": r["title"].format(**fill), "desc": r["desc"].format(**fill),
                    "intro": r["intro"].format(**fill), "notes": [t.format(**fill) for t in r["notes"]],
                    "rows": rows, "extra": extra_rows, "value_label": value_label, "n": n,
                    "first": rows[0], "last": rows[-1], "median": fmt_num(med, m) if med is not None else None,
                    "period": period, "source": m.get("source", ""), "stale": m.get("stale"),
                    "col_labels": [lab for lab, _ in r["cols"]]})
    return out


# kratki nazivi izvora za rečenicu na vrhu stranice opštine
SHORT_SOURCE = {"neto": "RZS", "cena_m2": "RGZ", "nezaposlenost": "NSZ"}


def unit_summary(u, data, rk):
    """Kratak pasus sa glavnim brojevima na vrhu stranice opštine (odgovor u prvim rečenicama, sa rangom,
    izvorom i periodom), da bi se mogao citirati i bez ostatka stranice."""
    M, total = data["metrics"], len(data["units"])
    out = []
    if u.get("population"):
        kad = f"procena RZS za {data['pop_est']['year']}." if u.get("pop_is_estimate") and data["pop_est"].get("year") else "popis 2022."
        out.append(f"{u['name']} ima {fmt_num(u['population'])} stanovnika ({kad}).")

    def part(k, opening, best, worst):
        v = u["v"].get(k)
        if v is None or k not in rk or u["slug"] not in rk[k]:
            return
        n, pos = rk[k]["_n"], rk[k][u["slug"]]
        od = f"od {fmt_plain(n)} mesta u Srbiji" if n == total else f"od {fmt_plain(n)} mesta sa podacima"
        # gornja polovina se broji od najboljeg („3. najveća“), donja od najgoreg („3. najmanja“)
        word, p = (best, pos) if pos <= (n + 1) / 2 else (worst, n - pos + 1)
        place = f"{word} {od}" if p == 1 else f"{p}. {word} {od}"
        per = M[k].get("period", "").rstrip(".")
        out.append(f"{opening} {fmt_num(v, M[k])}, {place} ({SHORT_SOURCE[k]}, {per}).")

    part("neto", "Prosečna neto plata je", "najveća", "najmanja")
    part("cena_m2", "Kvadrat stana u proseku košta", "najjeftiniji", "najskuplji")
    part("nezaposlenost", "Stopa registrovane nezaposlenosti je", "najniža", "najviša")
    if len(out) > 1 and data.get("checked"):
        out.append(f"Podaci provereni {data['checked']}")
    return " ".join(out)


def ld_cyr(obj):
    """Ćirilična verzija JSON-LD podataka: menja se samo tekst (nazivi, opisi, pitanja), ne adrese i datumi."""
    if isinstance(obj, dict):
        return {k: (to_cyr(v) if k in LD_TEXT and isinstance(v, str) else ld_cyr(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [ld_cyr(x) for x in obj]
    return obj


LD_TEXT = {"name", "description", "text", "variableMeasured", "alternateName"}


def level_of(m, code):
    return next((lv for lv in m.get("levels", []) if lv["code"] == code), None)


def main():
    base = "/"
    relative = "--relative" in sys.argv
    ix = "index.html" if "--explicit-index" in sys.argv else ""
    if "--base" in sys.argv:
        base = sys.argv[sys.argv.index("--base") + 1]
        if not base.endswith("/"):
            base += "/"
    data = build_dataset()
    mp = load_map()

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(ROOT / "src" / "assets", DIST / "assets")
    (DIST / "assets" / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))

    env = Environment(loader=FileSystemLoader(ROOT / "src" / "templates"), autoescape=select_autoescape(["html"]))
    env.filters["n"] = fmt_num
    env.globals["detail"] = detail_text
    env.globals["level_of"] = level_of
    env.globals["missing_text"] = missing_text
    # cache-busting: a new version of app.js/app.css gets a new URL, so phones never mix old and new files
    import hashlib
    env.globals["data_v"] = hashlib.md5((DIST / "assets" / "data.json").read_bytes()).hexdigest()[:8]
    env.globals["asset_v"] = hashlib.md5(b"".join((ROOT / "src" / "assets" / f).read_bytes() for f in ("app.js", "app.css"))).hexdigest()[:8]
    rk = ranks(data)
    rankings = build_rankings(data, rk)
    env.globals["rank_pages"] = {r["metric"]: r["slug"] for r in rankings}
    env.globals["rank_links"] = [(r["slug"], r["card"]) for r in rankings]
    # javna adresa sajta (Cloudflare Pages: SITE_URL=https://gdeziveti.rs); bez nje nema canonical/og:url/og:image
    site = os.environ.get("SITE_URL", "").rstrip("/")
    ctx = {"ix": ix, "base": base, "asset_base": base, "site": site, "site_base": base, "canonical": "", "data": data, "map": mp,
           "regions": REGIONS, "metrics": data["metrics"], "ranks": rk, "script": "lat", "alt": "", "alternates": {},
           "unverified": [k for k in data["order"] if not data["metrics"][k].get("verified", True)]}

    def url_of(path):
        return path[:-len("index.html")] if path.endswith("index.html") and not ix else path

    def write(path, tpl, **kw):
        """Piše latiničnu stranicu i njen ćirilični par u cir/ (osim 404)."""
        both = path != "404.html"
        for script in (("lat", "cyr") if both else ("lat",)):
            out_path = (CYR_DIR + path) if script == "cyr" else path
            out = DIST / out_path
            out.parent.mkdir(parents=True, exist_ok=True)
            c = dict(ctx)
            c["script"] = script
            if relative:
                c["asset_base"] = "../" * out_path.count("/") or "./"
            root = c["asset_base"]
            c["base"] = root + CYR_DIR if script == "cyr" else root
            if both:
                c["alt"] = (root + url_of(path)) if script == "cyr" else (root + CYR_DIR + url_of(path))
            if site and both:
                lat_url, cyr_url = site + base + url_of(path), site + base + CYR_DIR + url_of(path)
                c["canonical"] = cyr_url if script == "cyr" else lat_url
                c["alternates"] = {"sr-Latn": lat_url, "sr-Cyrl": cyr_url, "x-default": lat_url}
            c.update(kw)
            ld = kw.get("ld")
            if ld:
                ld = dict(ld, inLanguage="sr-Cyrl" if script == "cyr" else "sr-Latn")
                if c["canonical"]:
                    ld["url"] = c["canonical"]
                if script == "cyr":
                    ld = ld_cyr(ld)
                # „</“ ne sme da zatvori <script> blok
                c["ld_json"] = json.dumps({"@context": "https://schema.org", **ld}, ensure_ascii=False).replace("</", "<\\/")
            doc = env.get_template(tpl).render(**c)
            out.write_text(html_to_cyr(doc) if script == "cyr" else doc, encoding="utf-8")

    # strukturisani podaci (schema.org JSON-LD) i datum provere: pretraživači i AI asistenti iz njih čitaju
    # šta je na stranici i koliko je sveže
    cd = checked_date()
    checked_iso = cd.isoformat() if cd else None
    env.globals["checked_iso"] = checked_iso
    site_ref = {"@type": "WebSite", "name": "Gde živeti", **({"url": site + base} if site else {})}
    # Google za Dataset prihvata isPartOf samo kao drugi Dataset, pa rang liste sajt navode kao katalog podataka
    # uslovi korišćenja podataka (odeljak „Uslovi“ na stranici O podacima); otvorena licenca se ne navodi,
    # jer brojke pripadaju zvaničnim izvorima
    terms_url = (site + base if site else base) + "o-podacima/#uslovi"
    catalog_ref = {"@type": "DataCatalog", "name": "Gde živeti", **({"url": site + base} if site else {})}
    fresh = {"dateModified": checked_iso} if checked_iso else {}

    write("index.html", "home.html", page="home",
          ld={"@type": "WebSite", "name": "Gde živeti",
              "description": "Plate, cene stanova, nezaposlenost, vazduh, voda i vrtići u svih "
                             f"{len(data['units'])} opština Srbije, iz zvaničnih podataka."})
    write("uporedi/index.html", "compare.html", page="compare")
    write("kviz/index.html", "quiz.html", page="quiz")
    write("o-podacima/index.html", "about.html", page="about")
    for u in data["units"]:
        summary = unit_summary(u, data, rk)
        write(f"opstina/{u['slug']}/index.html", "unit.html", page="unit", u=u, similar=similar_units(data, u),
              summary=summary,
              ld={"@type": "WebPage", "name": f"{u['name']}: plate, cene stanova i život u opštini",
                  "description": summary, "isPartOf": site_ref, **fresh,
                  "about": {"@type": "AdministrativeArea", "name": u["name"],
                            "containedInPlace": {"@type": "Country", "name": "Srbija"}}})
    kim = []
    if (CLEAN / "kim_nsz.csv").exists():
        with (CLEAN / "kim_nsz.csv").open(encoding="utf-8") as f:
            kim = [dict(r, nezaposleni=int(r["nezaposleni"]), zene=int(r["zene"])) for r in csv.DictReader(f)]
    meta = json.loads((CLEAN / "meta.json").read_text()) if (CLEAN / "meta.json").exists() else {}
    write("kosovo-i-metohija/index.html", "kim.html", page="kim", kim=kim,
          kim_period=meta.get("nezaposlenost", {}).get("period", ""), kim_total=sum(r["nezaposleni"] for r in kim))
    write("rang-liste/index.html", "rankings.html", page="rankings", rankings=rankings)
    for r in rankings:
        write(f"rang-liste/{r['slug']}/index.html", "ranking.html", page="ranking", r=r, rankings=rankings,
              ld={"@type": "Dataset", "name": r["h1"], "description": r["desc"], **fresh,
                  "includedInDataCatalog": catalog_ref, "license": terms_url,
                  "creator": {"@type": "Organization", "name": "Gde živeti", **({"url": site + base} if site else {})},
                  "sourceOrganization": {"@type": "Organization", "name": r["source"]},
                  "variableMeasured": r["value_label"], "temporalCoverage": r["period"].rstrip("."),
                  "spatialCoverage": {"@type": "Place", "name": "Srbija"}, "isAccessibleForFree": True})
    faq = build_faq(rankings, data, data.get("checked"))
    write("cesta-pitanja/index.html", "faq.html", page="faq", faq=faq,
          ld={"@type": "FAQPage", "name": "Česta pitanja o životu u gradovima i opštinama Srbije", **fresh,
              "mainEntity": [{"@type": "Question", "name": f["q"],
                              "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faq]})
    write("404.html", "404.html", page="404")

    # sitemap
    if site:
        urls = ["", "uporedi/", "kviz/", "o-podacima/", "kosovo-i-metohija/", "rang-liste/", "cesta-pitanja/"]
        urls += [f"rang-liste/{r['slug']}/" for r in rankings]
        urls += [f"opstina/{u['slug']}/" for u in data["units"]]
        urls += [CYR_DIR + u for u in urls]
        lastmod = f"<lastmod>{checked_iso}</lastmod>" if checked_iso else ""
        (DIST / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            + "".join(f"<url><loc>{site}{base}{p}</loc>{lastmod}</url>" for p in urls) + "</urlset>")
        (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {site}{base}sitemap.xml\n")
    # IndexNow: datoteka sa ključem na adresi sajta dokazuje da je sajt naš (scripts/indexnow.py šalje adrese)
    (DIST / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY)
    (DIST / ".nojekyll").write_text("")
    print(f"built {len(data['units'])} unit pages, metrics: {data['order']}, map: {'yes' if mp else 'no'}")


if __name__ == "__main__":
    main()
