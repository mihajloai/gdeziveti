# Ručno održavani podaci

## vazduh.csv — kvalitet vazduha (ažurira se jednom godišnje, ručno)

Sajt Agencije za zaštitu životne sredine (sepa.gov.rs) nije dostupan automatskim alatima
(problem sa sertifikatom sajta), pa se ovaj fajl ažurira ručno kada SEPA objavi godišnji izveštaj.

- Izvor: **SEPA, „Godišnji izveštaj o stanju kvaliteta vazduha u Republici Srbiji 2025. godine“** (objavljen 24. 11. 2026),
  poglavlje „Категорије квалитета ваздуха у 2025. години“ i tabele 4, 5, 11, 16, 17 i 18.
- `kategorija`: od 2025. SEPA koristi dve kategorije: I (čist ili neznatno zagađen) i II (zagađen, bar jedna materija
  iznad granične ili ciljne vrednosti).
  `zagadjen` = vazduh II kategorije po zvaničnoj oceni. Aglomeracije (Beograd, Novi Sad, Niš, Bor, Užice, Kosjerić, Smederevo, Pančevo)
  obuhvataju celu teritoriju grada/opštine, pa su npr. svih 17 beogradskih opština `zagadjen`.
  `meri_se` = u opštini postoji merno mesto (automatsko, manuelno ili indikativno), a vazduh je I kategorije.
  Opštine kojih nema u fajlu nemaju merenja. Pozadinske stanice (Kamenički vis, Kopaonik) se ne pripisuju opštini.
- `pm10_dani`: broj dana sa PM10 > 50 µg/m³ (dozvoljeno 35 dana godišnje) na najgorem automatskom mernom mestu u opštini
  sa bar 90% podataka (Tabela 4; Kula je izuzetak, uz napomenu). Indikativna merenja (Tabela 5) imaju premalo uzoraka,
  pa se ne koriste za broj dana.
- `merno_mesto`: stanica sa tim brojem dana.
- `pm25`: najveći godišnji prosek PM2.5 (µg/m³, granica 25) u opštini, iz Tabele 16 (automatske stanice); gde nema
  automatske stanice, iz Tabele 11 (indikativna merenja), i tada `pm25_mesto` to navodi.
- `napomena`: zbog čega je vazduh ocenjen kao zagađen.
- Na sajtu: `meri_se` sa više od 35 dana PM10 ili PM2.5 iznad 25 prikazuje se kao „Merenja iznad granice“.
- Godina podataka: **2025.** (promeni i `AIR_YEAR` u scripts/build.py kad ažuriraš fajl)

## izuzeci.csv — podaci koji se namerno ne prikazuju

Kada je broj iz zvaničnog izvora očigledno pogrešan (npr. nepotpun unos), opština se ovde upisuje
i sajt za taj pokazatelj prikazuje „nema podataka“ i izostavlja je iz rang-liste.

- `naziv`: naziv opštine tačno kao u fajlovima u data/clean.
- `pokazatelj`: ključ pokazatelja (npr. `kriminal`).
- `godina`: godina podataka na koju se izuzetak odnosi. Kada mesečno ažuriranje donese podatke za noviju
  godinu, izuzetak prestaje da važi sam od sebe, pa treba proveriti da li je novi broj ispravan.
- `razlog`: kratko objašnjenje.
