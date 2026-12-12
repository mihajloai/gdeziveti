"""Latinica -> ćirilica za gotove HTML stranice (ista pravila kao toCyr u src/assets/app.js).

Prevodi se samo tekst koji čitalac vidi i nekoliko atributa (title, alt, aria-label, placeholder,
opis i naslov za Google i deljenje). Ne dira se sadržaj <script>, <style>, <code>, <textarea>,
elemenata sa klasom no-translit, adrese i oznake HTML-a, niti reči koje su adrese sajtova.
"""
import html
import re
from html.parser import HTMLParser

DIGRAPHS = {"Lj": "Љ", "LJ": "Љ", "lj": "љ", "Nj": "Њ", "NJ": "Њ", "nj": "њ", "Dž": "Џ", "DŽ": "Џ", "dž": "џ"}
_LAT = "ABVGDĐEŽZIJKLMNOPRSTĆUFHCČŠabvgdđežzijklmnoprstćufhcčš"
_CYR = "АБВГДЂЕЖЗИЈКЛМНОПРСТЋУФХЦЧШабвгдђежзијклмнопрстћуфхцчш"
SINGLE = dict(zip(_LAT, _CYR))
_KEEP = re.compile(r"://|@|\b[\w-]+\.(?:rs|com|org|net|gov|io|dev|eu)\b", re.I)
# Oznake čestica i jedinice (PM10, PM2.5, µg/m³) ostaju latinicom, kao u ćiriličnim izveštajima SEPA.
_KEEP_UNITS = re.compile(r"PM\d|µg")


def _word(s):
    out, i = [], 0
    while i < len(s):
        two = s[i:i + 2]
        if two in DIGRAPHS:
            out.append(DIGRAPHS[two])
            i += 2
            continue
        out.append(SINGLE.get(s[i], s[i]))
        i += 1
    return "".join(out)


def to_cyr(text):
    return "".join(tok if _KEEP.search(tok) or _KEEP_UNITS.search(tok) else _word(tok)
                   for tok in re.split(r"(\s+)", text))


_ATTRS = re.compile(r'(\s(?:title|alt|aria-label|placeholder)=")([^"]*)(")')
_META_CONTENT = re.compile(r'(\scontent=")([^"]*)(")')
_META_TEXT = ('name="description"', 'property="og:title"', 'property="og:description"', 'property="og:image:alt"',
              'property="og:site_name"')
_SKIP = {"script", "style", "code", "textarea"}


def _attr_sub(m):
    return m.group(1) + html.escape(to_cyr(html.unescape(m.group(2))), quote=True) + m.group(3)


class _Translit(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []
        self.skip_tag, self.skip_depth = None, 0

    def handle_starttag(self, tag, attrs):
        raw = self.get_starttag_text()
        if self.skip_tag:
            if tag == self.skip_tag:
                self.skip_depth += 1
            self.out.append(raw)
            return
        cls = (dict(attrs).get("class") or "").split()
        if tag in _SKIP or "no-translit" in cls:
            self.skip_tag, self.skip_depth = tag, 1
            self.out.append(raw)
            return
        raw = _ATTRS.sub(_attr_sub, raw)
        if tag == "meta" and any(x in raw for x in _META_TEXT):
            raw = _META_CONTENT.sub(_attr_sub, raw)
        self.out.append(raw)

    def handle_startendtag(self, tag, attrs):
        raw = self.get_starttag_text()
        if not self.skip_tag:
            raw = _ATTRS.sub(_attr_sub, raw)
        self.out.append(raw)

    def handle_endtag(self, tag):
        if self.skip_tag and tag == self.skip_tag:
            self.skip_depth -= 1
            if self.skip_depth == 0:
                self.skip_tag = None
        self.out.append(f"</{tag}>")

    def handle_data(self, data):
        self.out.append(data if self.skip_tag else to_cyr(data))

    def handle_entityref(self, name):
        self.out.append(f"&{name};")

    def handle_charref(self, name):
        self.out.append(f"&#{name};")

    def handle_comment(self, data):
        self.out.append(f"<!--{data}-->")

    def handle_decl(self, decl):
        self.out.append(f"<!{decl}>")

    def handle_pi(self, data):
        self.out.append(f"<?{data}>")

    def unknown_decl(self, data):
        self.out.append(f"<![{data}]>")


def html_to_cyr(doc):
    p = _Translit()
    p.feed(doc)
    p.close()
    return "".join(p.out)


if __name__ == "__main__":
    assert to_cyr("Gde živeti — Njegoš, Džep, LJUBOVIJA") == "Где живети — Његош, Џеп, ЉУБОВИЈА"
    assert to_cyr("vidi gdeziveti.rs i https://x.rs") == "види gdeziveti.rs и https://x.rs"
    assert html_to_cyr('<p title="Plata &amp; cena">Novi Sad <b>plata</b> &amp; <script>var a="Novi"</script></p>') == \
        '<p title="Плата &amp; цена">Нови Сад <b>плата</b> &amp; <script>var a="Novi"</script></p>'
    print("ok")
