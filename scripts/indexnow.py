"""IndexNow: javlja pretraživačima (Bing, Yandex, Seznam, Naver i drugima) da su se stranice sajta promenile,
pa ih ponovo pročitaju za nekoliko dana umesto za nekoliko nedelja. Bing je jedan od izvora za pretragu
AI asistenata, pa sveži brojevi brže stižu i tamo. Google IndexNow ne koristi.

Ključ ispod nije tajna: build.py ga stavlja na sajt kao /<ključ>.txt, a to dokazuje da adrese šaljemo mi.

Upotreba (posle objave sajta, sa dist/ napravljenim uz SITE_URL):
    python scripts/indexnow.py            # šalje sve adrese iz dist/sitemap.xml
    python scripts/indexnow.py --proba    # samo ispiše šta bi poslao
"""
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

KEY = "814bc91a4c81372531cb96b466cba97e"
ENDPOINT = "https://api.indexnow.org/indexnow"
SITEMAP = Path(__file__).resolve().parent.parent / "dist" / "sitemap.xml"


def urls_from_sitemap(path=SITEMAP):
    return re.findall(r"<loc>([^<]+)</loc>", path.read_text(encoding="utf-8"))


def payload(urls):
    host = urlparse(urls[0]).netloc
    root = f"{urlparse(urls[0]).scheme}://{host}/"
    return {"host": host, "key": KEY, "keyLocation": f"{root}{KEY}.txt", "urlList": urls[:10000]}


def main():
    if not SITEMAP.exists():
        sys.exit("Nema dist/sitemap.xml – prvo pokreni build.py sa SITE_URL.")
    urls = urls_from_sitemap()
    if not urls:
        sys.exit("U sitemap.xml nema adresa.")
    body = payload(urls)
    if "--proba" in sys.argv:
        print(json.dumps({**body, "urlList": body["urlList"][:5] + [f"… ukupno {len(body['urlList'])}"]},
                         ensure_ascii=False, indent=2))
        return
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print(f"IndexNow: poslato {len(body['urlList'])} adresa, odgovor {r.status}")
    except urllib.error.HTTPError as e:
        # 200/202 = primljeno; 403 = ključ nije pronađen na sajtu; 422 = adrese nisu sa ovog sajta; 429 = previše slanja
        sys.exit(f"IndexNow: odgovor {e.code} {e.reason}")


if __name__ == "__main__":
    main()
