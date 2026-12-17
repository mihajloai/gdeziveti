#!/usr/bin/env python3
"""Provera da li neki izvor ima novije podatke od onih na sajtu (pokreće je mesečno ažuriranje).

Za svaki pokazatelj postoji pravilo kada izvor obično objavljuje nove podatke (spisak IZVORI ispod).
Ako je taj rok prošao, a sajt i dalje prikazuje stariji period, to je upozorenje: ili je preuzimanje
zakazalo, ili se podatak ažurira ručno (vazduh) pa treba da ga ažuriramo. Za Batut (voda) rok nije
pravilan, pa skripta direktno proverava da li na sajtu Batuta postoji noviji izveštaj.

Izlaz:
  - tabela u rezimeu GitHub akcije ($GITHUB_STEP_SUMMARY) i ::warning:: za svako upozorenje
  - izveštaj u fajlu (putanja u $PROVERA_IZVESTAJ, podrazumevano provera_izvora.md) za GitHub issue
  - broj upozorenja u $GITHUB_OUTPUT (upozorenja=N)
Skripta nikad ne prekida ažuriranje (uvek završava sa kodom 0).

Lokalno: python3 scripts/proveri_izvore.py   (PROVERA_DANAS=2027-03-01 za proveru „kao da je“ neki drugi dan)
"""
import calendar
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
UA = "Mozilla/5.0 (compatible; gdeziveti-bot/1.0; +https://gdeziveti.rs)"
MESECI = ["januar", "februar", "mart", "april", "maj", "jun", "jul", "avgust", "septembar", "oktobar", "novembar",
          "decembar"]
MESECA = ["januara", "februara", "marta", "aprila", "maja", "juna", "jula", "avgusta", "septembra", "oktobra",
          "novembra", "decembra"]

# ---------------------------------------------------------------- kada izvori objavljuju podatke
# vrsta "godisnje": podaci za godinu G obično su objavljeni do datuma (G + kasni, mesec, dan).
# vrsta "mesecno": podaci za mesec M obično su objavljeni najkasnije `kasni` meseci posle njega.
# vrsta "polugodisnje": RGZ – prvo polugodište G do 1. 11. G, cela godina G do 1. 6. G+1.
# vrsta "batut": nema pravilnog roka, proverava se da li na sajtu Batuta postoji noviji izveštaj.
# Rokovi su namerno malo blaži od uobičajenih datuma objave, da upozorenje ne stiže pre vremena.
IZVORI = [
    {"k": "neto", "naziv": "Prosečna neto plata", "izvor": "RZS, otvoreni podaci", "vrsta": "mesecno", "kasni": 3,
     "kako": "preuzima se automatski (fetch_rzs.py)"},
    {"k": "nezaposlenost", "naziv": "Nezaposlenost", "izvor": "NSZ, mesečni bilten", "vrsta": "mesecno", "kasni": 2,
     "kako": "preuzima se automatski (fetch_nsz.py)"},
    {"k": "turizam", "naziv": "Noćenja turista", "izvor": "RZS, otvoreni podaci", "vrsta": "mesecno", "kasni": 3,
     "kako": "preuzima se automatski (fetch_rzs2.py)"},
    {"k": "cena_m2", "naziv": "Cena kvadrata stana", "izvor": "RGZ, Statistika cena nepokretnosti",
     "vrsta": "polugodisnje", "kako": "preuzima se automatski (fetch_rgz.py)"},
    {"k": "population", "naziv": "Broj stanovnika (procena)", "izvor": "RZS", "vrsta": "godisnje",
     "kasni": 1, "mesec": 9, "kako": "preuzima se automatski (fetch_rzs.py)"},
    {"k": "starost", "naziv": "Prosečna starost", "izvor": "RZS", "vrsta": "godisnje", "kasni": 1, "mesec": 9,
     "kako": "preuzima se automatski (fetch_rzs2.py)"},
    {"k": "prirastaj", "naziv": "Prirodni priraštaj", "izvor": "RZS", "vrsta": "godisnje", "kasni": 1, "mesec": 9,
     "kako": "preuzima se automatski (fetch_rzs2.py)"},
    {"k": "vrtici", "naziv": "Mesta u vrtićima", "izvor": "RZS", "vrsta": "godisnje", "kasni": 1, "mesec": 9,
     "kako": "preuzima se automatski (fetch_rzs2.py)"},
    {"k": "kriminal", "naziv": "Kriminal", "izvor": "RZS, „Opštine i regioni u Republici Srbiji“",
     "vrsta": "godisnje", "kasni": 2, "mesec": 2, "kako": "preuzima se automatski (fetch_rzs2.py)"},
    {"k": "vazduh", "naziv": "Kvalitet vazduha", "izvor": "SEPA, godišnji izveštaj o kvalitetu vazduha",
     "vrsta": "godisnje", "kasni": 1, "mesec": 12,
     "kako": "ažurira se RUČNO: data/manual/vazduh.csv i AIR_YEAR u scripts/build.py (uputstvo u data/manual/README.md)"},
    {"k": "voda", "naziv": "Ispravnost vode", "izvor": "Institut „Batut“, godišnji izveštaj", "vrsta": "batut",
     "kako": "preuzima se automatski (fetch_batut.py)"},
]


def danas():
    d = os.environ.get("PROVERA_DANAS")
    return date.fromisoformat(d) if d else date.today()


def kraj_meseca(g, m):
    return date(g, m, calendar.monthrange(g, m)[1])


def minus_meseci(d, n):
    i = d.year * 12 + d.month - 1 - n
    return i // 12, i % 12 + 1


# ---------------------------------------------------------------- šta sajt sada prikazuje
def kraj_perioda(izv, meta, air_year):
    """Datum kraja perioda podataka na sajtu i kako se taj period zove, ili (None, opis) ako se ne zna."""
    k = izv["k"]
    if k == "vazduh":
        return (date(air_year, 12, 31), f"{air_year}. godinu") if air_year else (None, "nepoznato")
    m = meta.get(k) or {}
    period = m.get("period", "")
    if izv["vrsta"] == "mesecno":
        found = re.findall(r"(" + "|".join(MESECI) + r")\s+(20\d\d)", period)
        if not found:
            return None, period or "nepoznato"
        mes, g = found[-1]
        return kraj_meseca(int(g), MESECI.index(mes) + 1), f"{mes} {g}."
    if izv["vrsta"] == "polugodisnje":
        y = re.search(r"(20\d\d)", period)
        if not y:
            return None, period or "nepoznato"
        g = int(y.group(1))
        return (date(g, 6, 30), f"prvo polugodište {g}.") if "polugodi" in period else (date(g, 12, 31), f"{g}. godinu")
    g = m.get("year")
    if not g:
        ys = re.findall(r"(20\d\d)", period)
        g = max(int(x) for x in ys) if ys else None
    return (date(int(g), 12, 31), f"{g}. godinu") if g else (None, period or "nepoznato")


# ---------------------------------------------------------------- šta bi izvor do danas trebalo da je objavio
def ocekivano(izv, d):
    """Kraj najnovijeg perioda koji izvor po pravilu objavi do dana d, i kako se taj period zove."""
    if izv["vrsta"] == "mesecno":
        g, m = minus_meseci(d, izv["kasni"])
        return kraj_meseca(g, m), f"{MESECI[m - 1]} {g}."
    if izv["vrsta"] == "polugodisnje":
        kandidati = []
        for g in (d.year - 2, d.year - 1, d.year):
            kandidati.append((date(g, 11, 1), date(g, 6, 30), f"prvo polugodište {g}."))
            kandidati.append((date(g + 1, 6, 1), date(g, 12, 31), f"{g}. godinu"))
        obj = [(kraj, naziv) for rok, kraj, naziv in kandidati if rok <= d]
        return max(obj)
    # godišnje: podaci za godinu G izlaze do (G + kasni)-mesec-01
    g = d.year - izv["kasni"]
    if d < date(d.year, izv["mesec"], 1):
        g -= 1
    return date(g, 12, 31), f"{g}. godinu"


def rok_tekst(izv):
    if izv["vrsta"] == "mesecno":
        return f"podaci za jedan mesec izlaze najkasnije {izv['kasni']} meseca posle njega"
    if izv["vrsta"] == "polugodisnje":
        return "prvo polugodište izlazi do novembra, cela godina do juna sledeće godine"
    if izv["kasni"] == 1:
        return f"podaci za jednu godinu izlaze do {MESECA[izv['mesec'] - 1]} sledeće godine"
    return f"podaci za jednu godinu izlaze do {MESECA[izv['mesec'] - 1]} druge godine posle nje"


# ---------------------------------------------------------------- Batut: postoji li noviji izveštaj
def batut_noviji(godina_sajta, d):
    """(godina, None) ako Batut ima noviji izveštaj; (None, None) ako nema; (None, greška) ako sajt nije odgovorio."""
    sys.path.insert(0, str(Path(__file__).parent))
    from fetch_batut import BASE, PATTERNS  # noqa: E402

    odgovorio = False
    for g in range(d.year, godina_sajta, -1):
        for pat in PATTERNS:
            url = BASE + urllib.parse.quote(pat.format(y=g))
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
                    odgovorio = True
                    if r.read(5)[:4] == b"%PDF":
                        return g, None
            except urllib.error.HTTPError:
                odgovorio = True  # 404: izveštaja za tu godinu nema
            except Exception:  # noqa: BLE001
                if not odgovorio:  # sajt ne odgovara: ne čekamo ostale adrese
                    return None, "sajt Batuta nije odgovorio"
                continue
    return None, (None if odgovorio else "sajt Batuta nije odgovorio")


# ---------------------------------------------------------------- glavno
def proveri(d=None):
    d = d or danas()
    meta = json.loads((CLEAN / "meta.json").read_text(encoding="utf-8")) if (CLEAN / "meta.json").exists() else {}
    build_src = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    m = re.search(r"^AIR_YEAR\s*=\s*(\d{4})", build_src, re.M)
    air_year = int(m.group(1)) if m else None

    redovi = []  # (izvor, status, poruka); status: "ok", "zastarelo", "nepoznato"
    for izv in IZVORI:
        kraj, opis = kraj_perioda(izv, meta, air_year)
        if izv["vrsta"] == "batut":
            if not kraj:
                redovi.append((izv, "nepoznato", "ne znam koju godinu sajt prikazuje"))
                continue
            g, greska = batut_noviji(kraj.year, d)
            if g:
                redovi.append((izv, "zastarelo",
                               f"Batut je objavio izveštaj za {g}. godinu, a sajt prikazuje {opis} — "
                               f"automatsko preuzimanje ga nije unelo, proveri zapis akcije (korak „Preuzimanje novih podataka“)."))
            elif greska:
                redovi.append((izv, "nepoznato", f"sajt prikazuje {opis}; {greska}, pa nije poznato da li postoji noviji izveštaj"))
            else:
                redovi.append((izv, "ok", f"sajt prikazuje {opis}; noviji izveštaj nije objavljen"))
            continue
        if not kraj:
            redovi.append((izv, "nepoznato", f"ne znam koji period sajt prikazuje ({opis})"))
            continue
        ocek_kraj, ocek_opis = ocekivano(izv, d)
        if kraj < ocek_kraj:
            redovi.append((izv, "zastarelo",
                           f"sajt prikazuje {opis}, a podaci za {ocek_opis} su po pravilu već objavljeni "
                           f"({rok_tekst(izv)}). Kako se ažurira: {izv['kako']}."))
        else:
            redovi.append((izv, "ok", f"sajt prikazuje {opis}"))
    return redovi


def greske_preuzimanja():
    p = os.environ.get("PROVERA_GRESKE")
    if not p or not Path(p).exists():
        return []
    return [ln.strip() for ln in Path(p).read_text(encoding="utf-8").splitlines() if ln.strip()]


def kratko(status, poruka):
    """Za tabelu: kod upozorenja samo prvi deo poruke (ceo tekst je u spisku iznad tabele)."""
    return poruka.split(" (", 1)[0] if status == "zastarelo" else poruka


def izvestaj(redovi, greske, d):
    zast = [r for r in redovi if r[1] == "zastarelo"]
    ikon = {"ok": "✅", "zastarelo": "⚠️", "nepoznato": "❔"}
    out = [f"## Provera izvora podataka ({d.day}. {d.month}. {d.year}.)", ""]
    if zast:
        out += [f"**{len(zast)} {'pokazatelj ima' if len(zast) == 1 else 'pokazatelja imaju'} novije podatke kod izvora nego na sajtu:**", ""]
        out += [f"- **{izv['naziv']}** ({izv['izvor']}): {poruka}" for izv, _, poruka in zast]
    else:
        out += ["Nijedan izvor nema novije podatke od onih na sajtu."]
    if greske:
        out += ["", "**Ovog meseca preuzimanje nije uspelo za:** " + ", ".join(greske)
                + ". Sajt zadržava prethodne podatke; ako se ponavlja, proveri zapis akcije."]
    out += ["", "| | Pokazatelj | Izvor | Stanje |", "|---|---|---|---|"]
    out += [f"| {ikon[s]} | {izv['naziv']} | {izv['izvor']} | {kratko(s, poruka)} |" for izv, s, poruka in redovi]
    out += ["", "Pravila (kada koji izvor objavljuje podatke) su u `scripts/proveri_izvore.py`, spisak `IZVORI`."]
    return "\n".join(out) + "\n"


def main():
    d = danas()
    try:
        redovi = proveri(d)
    except Exception as e:  # noqa: BLE001 – provera nikad ne sme da obori ažuriranje
        print(f"::warning::Provera izvora nije uspela: {e}")
        return
    greske = greske_preuzimanja()
    txt = izvestaj(redovi, greske, d)
    print(txt)
    for izv, s, poruka in redovi:
        if s == "zastarelo":
            print(f"::warning title=Noviji podaci: {izv['naziv']}::{poruka}")
    Path(os.environ.get("PROVERA_IZVESTAJ", "provera_izvora.md")).write_text(txt, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(txt)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"upozorenja={sum(1 for r in redovi if r[1] == 'zastarelo')}\n")


if __name__ == "__main__":
    main()
