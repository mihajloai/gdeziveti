"""Rang liste: posebne stranice za pretrage tipa „najveće plate po opštinama“ ili „najzagađeniji gradovi“.

Svaka lista se pravi iz istih podataka kao ostatak sajta (build.py), pa se menja sama posle mesečnog ažuriranja.
Mesta bez podatka se ne rangiraju; na stranici piše koliko ih je i zašto.

Polja:
  slug     adresa: /rang-liste/<slug>/
  metric   pokazatelj iz metrics.py po kome se rangira
  order    "desc" (najveće prvo) ili "asc" (najmanje prvo)
  title    naslov za Google ({year} = godina podataka)
  h1       naslov na stranici
  card     kratak naziv na spisku rang lista
  intro    uvodni pasus (Google ga često prikazuje ispod naslova)
  top/bottom  natpisi za prvo i poslednje mesto
  value_label  naslov kolone sa vrednošću (ako nije zadat: kratak naziv pokazatelja)
  cols     dodatne kolone: (naslov, ključ) – ključ je pokazatelj iz u.v ili posebna vrednost iz build.py (rank_cell)
  notes    pasusi „Kako čitati ovu listu“
"""

RANKINGS = [
    {
        "slug": "prosecne-plate-po-opstinama",
        "value_label": "Prosečna neto plata",
        "metric": "neto",
        "order": "desc",
        "title": "Prosečna plata po opštinama u Srbiji {year}: najveće i najmanje plate | Gde živeti",
        "h1": "Prosečna plata po opštinama u Srbiji",
        "card": "Prosečne plate po opštinama",
        "desc": "Rang lista svih {mesta} u Srbiji po prosečnoj neto plati ({period}). Gde su najveće, a gde najmanje plate – zvanični podaci RZS.",
        "intro": "Prosečna mesečna neto plata zaposlenih po opštini u kojoj žive, za svih {mesta} u Srbiji (gradovi i opštine, Beograd po gradskim opštinama). Da bi lista bila stabilnija, uzimamo prosek poslednjih 12 meseci, a ne jedan mesec.",
        "top": "Najveća prosečna plata",
        "bottom": "Najmanja prosečna plata",
        "cols": [("Razlika od medijane Srbije", "vs_median")],
        "notes": [
            "Plata se računa prema mestu gde zaposleni žive, a ne gde rade. Zato opštine u kojima živi mnogo ljudi sa visokim primanjima mogu biti više na listi nego opštine u kojima su velike firme.",
            "Medijana Srbije je plata „srednje“ opštine: polovina opština ima veću, a polovina manju prosečnu platu. Ona nije isto što i republički prosek, koji RZS objavljuje svakog meseca.",
        ],
    },
    {
        "slug": "cene-stanova-po-gradovima",
        "metric": "cena_m2",
        "order": "asc",
        "title": "Cene stanova po gradovima u Srbiji {year}: gde je kvadrat najjeftiniji | Gde živeti",
        "h1": "Cene stanova po gradovima u Srbiji",
        "card": "Cene stanova po gradovima",
        "desc": "Gde su najjeftiniji, a gde najskuplji stanovi u Srbiji: cena kvadrata iz stvarnih kupoprodaja ({period}), podaci RGZ za sve gradove i beogradske opštine za koje se cena objavljuje.",
        "intro": "Srednja cena kvadrata stana iz stvarnih kupoprodajnih ugovora (ne iz oglasa), za sve gradove i beogradske opštine za koje Republički geodetski zavod objavljuje cenu. Lista ide od najjeftinijeg ka najskupljem kvadratu.",
        "top": "Najjeftiniji kvadrat",
        "bottom": "Najskuplji kvadrat",
        "cols": [("Stan od 50 m²", "stan50"), ("Broj prodaja", "prodaje")],
        "notes": [
            "Cena je medijana: polovina stanova je prodata skuplje, a polovina jeftinije. Tako nekoliko luksuznih stanova ne podiže cenu celog grada.",
            "RGZ objavljuje cenu samo za mesta sa dovoljno prodaja stanova, pa na listi nema {missing_mesta}. To ne znači da su tamo stanovi skupi ili jeftini, nego da zvanične cene nema.",
        ],
    },
    {
        "slug": "koliko-plata-za-stan",
        "value_label": "Godina rada",
        "metric": "godine_stan",
        "order": "asc",
        "title": "Koliko plata za stan od 50 m²: pristupačnost stanova po gradovima {year} | Gde živeti",
        "h1": "Koliko godina rada za stan od 50 m²",
        "card": "Koliko plata za stan",
        "desc": "U kom gradu u Srbiji je stan najpristupačniji u odnosu na platu: koliko godina prosečne neto plate košta stan od 50 m² ({period}).",
        "intro": "Koliko godina bi trebalo odvajati celu prosečnu neto platu iz te opštine da bi se kupio stan od 50 m² po srednjoj ceni kvadrata u istom mestu. Što je broj manji, stan je pristupačniji za ljude koji tu žive i rade.",
        "top": "Najpristupačniji stan",
        "bottom": "Najmanje pristupačan stan",
        "cols": [("Prosečna plata", "neto"), ("Cena kvadrata", "cena_m2")],
        "notes": [
            "Računica: 50 m² × cena kvadrata ÷ (12 × prosečna neto plata), uz srednji kurs evra NBS. Ne uključuje kamatu na kredit, troškove kupovine ni to što od plate treba i živeti.",
            "Lista postoji samo za mesta za koja RGZ objavljuje cenu kvadrata, pa na njoj nema {missing_mesta}.",
        ],
    },
    {
        "slug": "kvalitet-vazduha-po-gradovima",
        "metric": "vazduh",
        "order": "desc",
        "title": "Najzagađeniji gradovi u Srbiji: kvalitet vazduha {year} po opštinama | Gde živeti",
        "h1": "Kvalitet vazduha po gradovima u Srbiji",
        "card": "Kvalitet vazduha",
        "desc": "Gde je vazduh u Srbiji najzagađeniji, a gde najčistiji: zvanična ocena SEPA za {year}. i godišnji prosek čestica PM2.5 za sva mesta sa merenjem ({mesta}).",
        "intro": "Zvanična ocena kvaliteta vazduha iz godišnjeg izveštaja Agencije za zaštitu životne sredine (SEPA) za {year}. godinu, za sve gradove i opštine u kojima postoji merenje ({mesta}). Mesta su poređana po godišnjem proseku sitnih čestica PM2.5 na najgorem mernom mestu, jer one najviše štete zdravlju.",
        "top": "Najviše PM2.5 čestica",
        "bottom": "Najmanje PM2.5 čestica",
        "cols": [("Ocena", "vazduh_ocena"), ("Dana sa previše PM10", "pm10")],
        "notes": [
            "Granica za PM2.5 je 25 µg/m³ kao prosek za godinu, a za krupnije čestice PM10 zakon dozvoljava najviše 35 dana godišnje sa previše čestica.",
            "„Zagađen vazduh“ je zvanična ocena SEPA (druga kategorija). Za aglomeracije (Beograd, Novi Sad, Niš, Pančevo, Smederevo, Bor, Kosjerić, Užice) ocena važi za celu teritoriju, pa su sve beogradske gradske opštine ocenjene isto, iako se njihova merna mesta razlikuju.",
            "Većina manjih opština nema mernu stanicu, pa na listi nema {missing_mesta}. To ne znači da je tamo vazduh čist, nego da se ne meri.",
        ],
    },
    {
        "slug": "nezaposlenost-po-opstinama",
        "value_label": "Stopa nezaposlenosti",
        "metric": "nezaposlenost",
        "order": "asc",
        "title": "Nezaposlenost po opštinama u Srbiji {year}: gde je najlakše do posla | Gde živeti",
        "h1": "Nezaposlenost po opštinama u Srbiji",
        "card": "Nezaposlenost po opštinama",
        "desc": "Stopa registrovane nezaposlenosti za svih {mesta} u Srbiji ({period}): gde je nezaposlenih najmanje, a gde najviše. Podaci NSZ.",
        "intro": "Broj ljudi na evidenciji Nacionalne službe za zapošljavanje u odnosu na stanovnike radnog uzrasta (15–64 godine), za svih {mesta} u Srbiji. Lista ide od najniže ka najvišoj nezaposlenosti.",
        "top": "Najniža nezaposlenost",
        "bottom": "Najviša nezaposlenost",
        "cols": [("Nezaposlenih na evidenciji", "broj_nezaposlenih")],
        "notes": [
            "Ovo nije anketna stopa nezaposlenosti koju RZS objavljuje za celu Srbiju, nego odnos broja prijavljenih na NSZ i broja stanovnika od 15 do 64 godine. Dobro pokazuje razlike između opština, ali nije isti broj.",
        ],
    },
    {
        "slug": "prosecna-starost-po-opstinama",
        "metric": "starost",
        "order": "asc",
        "title": "Najmlađe i najstarije opštine u Srbiji {year}: prosečna starost stanovnika | Gde živeti",
        "h1": "Prosečna starost stanovnika po opštinama",
        "card": "Najmlađe i najstarije opštine",
        "desc": "Koje su najmlađe, a koje najstarije opštine u Srbiji: prosečna starost stanovnika za svih {mesta} (procena RZS za {year}.).",
        "intro": "Prosečna starost svih stanovnika opštine, prema proceni Republičkog zavoda za statistiku za {year}. godinu, za svih {mesta} u Srbiji. Lista ide od najmlađe ka najstarijoj opštini.",
        "top": "Najmlađa opština",
        "bottom": "Najstarija opština",
        "cols": [("Prirodni priraštaj", "prirastaj"), ("Broj stanovnika", "population")],
        "notes": [
            "Prirodni priraštaj je broj rođenih minus broj umrlih na 1.000 stanovnika u toku godine. Negativan broj znači da je više umrlih nego rođenih.",
        ],
    },
]
