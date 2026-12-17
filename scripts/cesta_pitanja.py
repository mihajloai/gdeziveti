"""Stranica „Česta pitanja“ (/cesta-pitanja/): kratki odgovori na pitanja koja ljudi postavljaju Google-u i ChatGPT-u
(„gde su najveće plate u Srbiji“, „gde su najjeftiniji stanovi“…).

Svaki odgovor se pravi iz istih rang lista kao ostatak sajta (build.py → build_rankings), pa se menja sam posle
mesečnog ažuriranja. U odgovoru su uvek brojevi, period i izvor, da bi se mogao citirati kao samostalan pasus.
"""

TOP_N = 5

# (pitanje, slug rang liste, uvodni tekst odgovora; None = uzima se „top“ natpis rang liste)
RANK_QUESTIONS = [
    ("Gde su najveće plate u Srbiji?", "prosecne-plate-po-opstinama",
     "Najveće prosečne mesečne neto plate imaju"),
    ("Gde su najveće plate van Beograda?", "prosecne-plate-po-opstinama",
     "Van beogradskih gradskih opština, najveće prosečne neto plate imaju"),
    ("Gde su najjeftiniji stanovi u Srbiji?", "cene-stanova-po-gradovima",
     "Najjeftiniji kvadrat stana (srednja cena iz stvarnih kupoprodaja) imaju"),
    ("Gde je najlakše kupiti stan od plate?", "koliko-plata-za-stan",
     "Najmanje godina rada za stan od 50 m² (ako bi se cela prosečna plata odvajala za stan) treba u ovim mestima:"),
    ("Gde je najzagađeniji vazduh u Srbiji?", "kvalitet-vazduha-po-gradovima",
     "Najveći godišnji prosek sitnih čestica PM2.5 (granica je 25 µg/m³) izmeren je u ovim mestima:"),
    ("Gde je najmanja nezaposlenost u Srbiji?", "nezaposlenost-po-opstinama",
     "Najnižu stopu registrovane nezaposlenosti imaju"),
    ("Gde živi najmlađe stanovništvo u Srbiji?", "prosecna-starost-po-opstinama",
     "Najmlađe stanovništvo (najniža prosečna starost) imaju"),
]


def _list(rows):
    return ", ".join(f"{r['u']['name']} – {r['value']}" for r in rows)


def _end(t):
    """Završava rečenicu tačkom, bez duple tačke posle skraćenice („god.“)."""
    return t if t.endswith(".") else t + "."


SOURCES = ("Republički zavod za statistiku (plate, broj stanovnika, starost, priraštaj, vrtići, kriminal, turizam), "
           "Republički geodetski zavod (cene stanova iz stvarnih kupoprodaja), Nacionalna služba za zapošljavanje "
           "(nezaposlenost), Agencija za zaštitu životne sredine (vazduh), Institut za javno zdravlje „Batut“ (voda) "
           "i OpenStreetMap (vreme vožnje do većeg grada, auto-puta i aerodroma)")


def build_faq(rankings, data, checked):
    """Vraća spisak {q, a (običan tekst), link (slug rang liste ili None)}."""
    by_slug = {r["slug"]: r for r in rankings}
    out = []
    for q, slug, lead in RANK_QUESTIONS:
        r = by_slug.get(slug)
        if not r:
            continue
        rows = r["rows"]
        if "van Beograda" in q:
            rows = [x for x in rows if x["u"].get("region") != "BG"]
        top = rows[:TOP_N]
        if not top:
            continue
        a = _end(f"{lead} {_list(top)}")
        if "van Beograda" not in q:
            a += " " + _end(f"{r['bottom']}: {r['last']['u']['name']} – {r['last']['value']}")
        if r["n"] < len(data["units"]):
            a += f" Podatak postoji za {r['n']} od {len(data['units'])} mesta u Srbiji."
        a += f" Period: {r['period'].rstrip('.')}. Izvor: {r['source']}."
        out.append({"q": q, "a": a, "link": slug, "card": r["card"]})

    a = ("Svi brojevi su iz javnih zvaničnih izvora: " + SOURCES + ". "
         "Sajt svakog meseca proverava da li su izvori objavili nove podatke i sam se ažurira")
    a += f" (poslednja provera: {checked})." if checked else "."
    a += " Za svaki pokazatelj piše na koji period se odnosi, a stariji podaci su posebno označeni."
    out.append({"q": "Odakle su podaci na sajtu Gde živeti i koliko su sveži?", "a": a, "link": None, "about": True})
    out.append({"q": "Kako da izaberem mesto za život u Srbiji?",
                "a": (f"Na sajtu Gde živeti možeš da uporediš svih {len(data['units'])} opština i gradova Srbije po platama, "
                      "cenama stanova, nezaposlenosti, vazduhu, vodi, vrtićima i povezanosti. Kviz „Gde da živim?“ "
                      "predlaže mesta prema onome što je tebi važno, a stranica „Uporedi“ stavlja dva ili tri mesta "
                      "jedno pored drugog."),
                "link": None, "quiz": True})
    return out
