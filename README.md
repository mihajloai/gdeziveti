# Gde živeti — gdeziveti.rs

Besplatan sajt koji poredi svih 161 gradova i opština u Srbiji (Beograd po gradskim opštinama):
plate, cene stanova, pristupačnost stana, nezaposlenost i promena broja stanovnika.

- **Mapa** sa rang listom
- **Uporedi**: 2–3 mesta jedno pored drugog (link se može deliti)
- **Kviz „Gde da živim?“**: top 10 mesta prema prioritetima korisnika
- **Stranica za svaku opštinu** (dobro za Google pretragu)
- **Rang liste** (`/rang-liste/`): plate, cene stanova, koliko plata za stan, vazduh, nezaposlenost, prosečna starost.
  Prave se iz istih podataka pri svakom build-u; spisak i tekstovi su u `scripts/rang_liste.py`.
- Latinica / ćirilica

## Kako radi (bez održavanja)

Sajt je statičan (samo HTML, CSS i JavaScript) i hostuje se besplatno na **Cloudflare Pages**
(build komanda: `python3 scripts/build.py`, izlazni folder: `dist`).
Jednom mesečno (12. u mesecu) GitHub Actions sam:

1. preuzme nove podatke (`scripts/fetch_*.py`),
2. sačuva ih u `data/clean/`,
3. proveri da se sajt pravi bez greške, a Cloudflare Pages zatim sam objavi novu verziju,
4. proveri da li neki izvor ima novije podatke nego sajt (`scripts/proveri_izvore.py`).

Ako neki izvor ne radi, zadržavaju se prethodni podaci, a sajt i dalje radi.
Ručno pokretanje: na GitHubu **Actions → Mesečno ažuriranje podataka → Run workflow**.

### Upozorenje kad podaci zastare

Za svaki pokazatelj `scripts/proveri_izvore.py` zna kada izvor obično objavljuje nove podatke
(npr. plate najkasnije 3 meseca posle meseca na koji se odnose, vazduh do decembra naredne godine).
Ako je taj rok prošao, a sajt i dalje prikazuje stariji period, to je upozorenje:

- u pregledu pokretanja (**Actions → pokretanje → Summary**) je tabela sa stanjem svakog pokazatelja,
- na glavnoj grani se otvara GitHub issue **„Izvori imaju novije podatke od sajta“** (GitHub šalje e-poštu).
  Kad se spisak promeni, u issue stiže komentar; kad sve ponovo bude u redu, issue se sam zatvara.

Upozorenje znači da preuzimanje nije uspelo ili da se podatak ažurira ručno (vazduh, vidi `data/manual/README.md`).
Samo provera, bez preuzimanja i bez promene sajta: **Run workflow** uz kvačicu „Samo provera izvora“.

## Izvori podataka

| Podatak | Izvor | Skripta |
|---|---|---|
| Neto plata (prema opštini prebivališta, prosek 12 meseci) | RZS, otvoreni podaci | `fetch_rzs.py` |
| Stanovništvo (popisi 2011/2022, procena po starosti) | RZS | `fetch_rzs.py` |
| Registrovani nezaposleni | NSZ, mesečni statistički bilten | `fetch_nsz.py` |
| Cena kvadrata stana (medijana, stvarne kupoprodaje) | RGZ, „Statistika cena nepokretnosti“ | `fetch_rgz.py` |
| Kurs evra | NBS (preko kurs.resenje.org) | `fetch_eur.py` |
| Prosečna starost, prirodni priraštaj, vrtići, noćenja turista | RZS, otvoreni podaci | `fetch_rzs2.py` |
| Osuđeni za nasilna i imovinska krivična dela | RZS, „Opštine i regioni u Republici Srbiji“ (Excel) | `fetch_rzs2.py` |
| Ispravnost vode za piće | Institut „Batut“, godišnji izveštaj (PDF) | `fetch_batut.py` |
| Kvalitet vazduha | SEPA godišnji izveštaj — **ručno**, vidi `data/manual/README.md` | `data/manual/vazduh.csv` |
| Povezanost (vreme vožnje) | OpenStreetMap + OSRM, jednokratno | `prepare_connectivity.py` |
| Granice opština | geoBoundaries / OpenStreetMap (ODbL) | `prepare_geo.py` (jednokratno) |

## Lokalno pokretanje (opciono)

```bash
pip install jinja2
python3 scripts/build.py          # napravi sajt u dist/
python3 -m http.server -d dist    # otvori http://localhost:8000
```

## Domen

Domen se povezuje u Cloudflare-u: Workers & Pages → gdeziveti → Custom domains.
Za mapu sajta (sitemap) u Cloudflare podešavanjima dodaj promenljivu `SITE_URL = https://gdeziveti.rs`.
Sa `SITE_URL` svaka stranica dobija i `canonical` adresu i sliku za deljenje linka (`og:image`).

Da bi `www.gdeziveti.rs` i `gdeziveti.pages.dev` vodili na `gdeziveti.rs`, u Cloudflare-u: Bulk Redirects →
lista sa dva pravila (`www.gdeziveti.rs` i `gdeziveti.pages.dev` → `https://gdeziveti.rs`, 301, uključeno
„Preserve query string“, „Subpath matching“ i „Preserve path suffix“), pa Bulk Redirect pravilo koje koristi tu listu.

## Google i Bing (prijava sajta)

Ovo se radi jednom, sa tvojim nalozima:

1. **Google Search Console** (search.google.com/search-console) → Add property → „Domain“ → upiši `gdeziveti.rs`.
   Google daje TXT zapis; u Cloudflare-u: gdeziveti.rs → DNS → Records → Add record → Type `TXT`, Name `@`,
   Content = ceo tekst od Google-a → Save. Vrati se u Search Console i klikni „Verify“ (može da potraje nekoliko minuta).
2. U Search Console: Sitemaps → upiši `https://gdeziveti.rs/sitemap.xml` → Submit.
3. **Bing Webmaster Tools** (bing.com/webmasters) → „Import from Google Search Console“ — preuzme sajt i mapu sajta, bez nove provere.

## AI asistenti (ChatGPT i drugi)

ChatGPT, Copilot i slični asistenti odgovaraju iz pretrage, pa sajt pomaže na četiri načina:
- **Kratak pasus sa brojevima** na vrhu svake opštine (plata, kvadrat, nezaposlenost, sa rangom, izvorom i periodom).
- **Česta pitanja** (`/cesta-pitanja/`, pravi `scripts/cesta_pitanja.py`): kratki odgovori iz rang lista, menjaju se sami.
- **Strukturisani podaci (JSON-LD)** i datum provere (`dateModified`, `<time>`, `lastmod` u sitemap-u) da se vidi koliko su brojevi sveži.
- **IndexNow** (`scripts/indexnow.py`): posle mesečnog ažuriranja javlja Bing-u i drugima da su stranice nove.
  Ključ je javan (`/<ključ>.txt` na sajtu), nije tajna.

`robots.txt` sve dozvoljava; Cloudflare (AI Crawl Control) ne blokira OpenAI botove.

## Ćirilica

Svaka stranica postoji i na ćirilici, pod `/cir/` (npr. `/cir/opstina/bor/`). `scripts/build.py` ih pravi
iz istih šablona (`scripts/cirilica.py` menja pismo teksta), pa Google vidi obe verzije, a stranice su povezane
oznakama `hreflang`. Dugme Lat/Ћир vodi na istu stranicu na drugom pismu i pamti izbor.

## Slika za deljenje linka

`src/assets/og.png` (1200×630) se pravi ručno, samo kad želimo novu sliku:

```bash
pip install cairosvg
python3 scripts/make_og_image.py
```
