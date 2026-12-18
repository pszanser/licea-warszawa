# Co pokazały wyniki kwalifikacji w Warszawie w 2026 r.

**W połowie przypadków, w których mieliśmy tylko minimum szkoły, lipcowy
próg klasy różnił się od tego odniesienia o co najmniej 10 pkt.** To 126 z 252
ogólnodostępnych grup licealnych w tej części porównania.

Przykład z Bielan pokazuje, co to znaczy dla rodziny. Dla grupy 1AH w XLI LO
im. Joachima Lelewela aplikacja znała minimum całej szkoły z poprzedniego
naboru, czyli 155 pkt. W lipcu 2026 r. minimum zakwalifikowanych do tej grupy
wyniosło 172,30 pkt, a mediana 174,40 pkt (poz. 91 w tabeli miasta).
Uczeń z wynikiem 160 pkt miałby 5 pkt powyżej starego minimum szkoły
i 12,30 pkt poniżej lipcowego wyniku grupy.

## Źródła i daty

- Oferta [PZO/Omikron](https://rekrutacje-warszawa.pzo.edu.pl/omikron-public/)
  została pobrana 30.04.2026. [Skoroszyt aplikacji](../results/app/licea_warszawa.xlsx)
  pochodzi z 01.05.2026. Dla naboru 2026 zawiera 1018 grup w 161 szkołach.
  Podstawą porównań były progi 2025 i pomocniczo 2024.
- [Biuro Edukacji m.st. Warszawy](https://edukacja.um.warszawa.pl/-/minimalna-liczba-punktow-1)
  opublikowało [arkusz XLSX](https://cdn.um.warszawa.pl/documents/66399/153518577/Minimalna+liczba+punkt%C3%B3w++2026+.xlsx/eab31a17-5466-dba5-2539-3b9d514e1f67?t=1788336992882)
  z datą 20.07.2026. Arkusz `Punktacja` zawiera 966 wierszy danych z 18 dzielnic.
  Liczymy wiersze z danymi, bo numeracja w kolumnie `Lp` ma przerwy.
- Chodzi o [zakwalifikowanie przed potwierdzeniem woli przyjęcia](https://edukacja.um.warszawa.pl/-/publikacja-list-kandydatow-zakwalifikowanych-i-niezakwalifikowanych-do-szkol-ponadpodstawowych).
  Z tej tabeli nie da się ustalić końcowego składu klasy ani wyniku naboru
  uzupełniającego. Ostatnia kolumna to mediana. W 123 wierszach maksimum
  ma tekst „Laureat”. W 19 wierszach minimum przekracza 200 pkt.
- [Kopia danych źródłowych](../data/raw/2026/minimalna_liczba_punktow_zakwalifikowani_2026.xlsx)
  ma SHA-256 `916f2322f375a73a38b1b32750169c70baefe4250ff3938360f16b67c94c639e`.
  Odczyt i porównanie wykonano 18.12.2026. Majowy skoroszyt pozostaje bez zmian.

## Jak sprawdzić wynik w aplikacji

1. Wybierz rok 2026 i kliknij **Wyniki miasta**. Numer `91` prowadzi do 1AH
   w Lelewelu. Wpisz `928`, aby zobaczyć grupę bez potwierdzonej pary w PZO.
   Wyszukiwanie działa niezależnie od filtrów mapy. Excel zawiera cały raport.
2. Na mapie wybierz szkołę i klasę. Karta pokazuje lipcowe minimum, medianę,
   maksimum i pozycję z tabeli miasta. Historyczne odniesienie z maja jest
   oddzielne. Filtr punktów dotyczy minimum grupy z lipca. Przy pustych
   granicach widzisz też klasy bez wyniku.
3. Wybierz **Porównaj tę klasę** i dodaj kolejne, maksymalnie pięć w jednym
   roczniku. Na telefonie przewijaj tabelę w bok. Nazwy pól i nagłówki
   pozostają widoczne. W **Udostępnij** skopiujesz link zawierający tylko rok
   i identyfikatory. Przykład lokalny z trzema klasami ma końcówkę
   `?rok=2026&klasa=53591&klasa=54175&klasa=53614`. W roczniku 2025
   identyfikator powstaje ze skrótu pary szkoła i pełna nazwa grupy.
4. W **Moim dopasowaniu** dodatnia waga punktów wykorzystuje wyłącznie minimum
   klasy ogólnodostępnej według obu źródeł w skali 0–200. Takich grup jest 805.
   Pozostałe klasy w wybranym promieniu i limicie szkół są w **Warto sprawdzić**.
   Ustaw wagę punktów na zero, aby zestawić je według pozostałych kryteriów.
   Plik dopasowania zawiera punkt początkowy. Do udostępniania służy osobny
   eksport z **Porównaj**, bez prywatnych parametrów.

Dołączanie wyników odbywa się w pamięci, po sprawdzeniu sumy kontrolnej.
Pole `Prog_min_klasa` z migawki nie jest uzupełniane późniejszymi wynikami.
Program [audytu](../scripts/analysis/audyt_progow_2026.py) czyta pierwotny
plik bez korekt widoku. W aplikacji i przy przebudowie danych usuwamy także
kolizję dwóch szkół przy Szczęśliwickiej 56. Historyczne minimum Technikum
nr 7 w 2025 r. to 28,15 pkt. W migawce pięć jego grup miało wpisane
77,50 pkt Technikum Samochodowego nr 1. Korekta nie dotyczy próby liceów.

## Jak odtworzyć porównanie

W katalogu głównym, po instalacji zależności, uruchom poniższe polecenie.

```powershell
python -m scripts.analysis.audyt_progow_2026
```

W `results/audyt_2026/` powstanie samodzielny raport `rekrutacja-2026.html`.
Można go otworzyć bez serwera, wpisać własny wynik i wyszukać szkołę.
Obok niego w `grupy.csv` są oba zbiory
wraz z wierszami bez pary, w `licea.csv` próba użyta w porównaniu, a w
`zestawienie.csv` podsumowanie. Kod używa [czytnika progów](../scripts/data_processing/load_minimum_points.py)
i [reguł łączenia używanych też w aplikacji](../scripts/data_processing/wyniki_2026.py).

Do połączenia wymagamy zgodności dzielnicy, nazwy szkoły i pełnej nazwy
grupy, łącznie z profilem i językami. Pomijamy wielkość liter, różnice
odstępów, łączniki w nazwach dzielnic i końcówkę „w Warszawie”.
W 922 przypadkach wystarcza taki zapis. Dalsze 41 par wynika z ujednolicenia
skrótów `fra/fr`, `wło/wł` i położenia nazwy zawodu w technikach.
Każdy wiersz może mieć najwyżej jedną parę. Duplikat klucza przerywa analizę.

**963 dopasowania** obejmują 99,7% z 966 wyników miasta oraz 94,6% z 1018
grup PZO. To zgodność nazw w dwóch publikacjach. Miasto nie podaje
wspólnego identyfikatora grupy. Przy 5 parach opis typu jest rozbieżny
(poz. 274, 324, 854, 855 i 856). PZO wskazuje tam dodatkowe postępowanie.
Przed włączeniem do porównań punktowych trzeba sprawdzić zasady tych klas.

| Poz. miasta | Szkoła i grupa | Oferta kwietniowa | Arkusz lipcowy |
|---|---|---|---|
| 928 | XV LO im. Żmichowskiej, F | fiz, ang | mat, fiz, ang |
| 953 | XXXVII LO im. Dąbrowskiego, c | mat | mat, fiz |
| 981 | I LO im. Limanowskiego, 1h | niem, drugi język hisz | mat, geo, wos, drugi język hisz lub niem |

Tych trzech pozycji nie połączono po samym symbolu. Po stronie PZO są
łącznie 55 grup bez pary, w tym 49 części integracyjnych przeznaczonych
dla kandydatów z orzeczeniem, 2 grupy mistrzostwa sportowego, jedna
ogólnodostępna część integracyjna i 3 grupy o zmienionym opisie.
Brak pary nie oznacza likwidacji klasy ani progu równego zero.

## Jak czytać wynik

W obu źródłach wybrano wyłącznie grupy ogólnodostępne w liceach z liczbowym
odniesieniem z 2025 r. Pozostały 592 grupy w 92 liceach. Każda grupa
liczy się raz, bez ważenia liczbą miejsc. Porównujemy minimum
zakwalifikowanych z 2026 r. z tym, co aplikacja wykorzystywała w maju.
To próg dopasowanej klasy, a przy jego braku minimum szkoły.
Różnicę w punktach zaokrąglamy do dwóch miejsc przed sprawdzeniem granicy 10.

| Rodzaj odniesienia z 2025 r. | Grupy | Wynik wyższy w 2026 r. | Różnica co najmniej 10 pkt w dowolną stronę |
|---|---:|---:|---:|
| Dokładne dopasowanie klasy | 157 | 127 | 18 (11,5%) |
| Przybliżone dopasowanie klasy | 183 | 125 | 22 (12,0%) |
| Tylko minimum szkoły | 252 | 222 | 126 (50,0%) |

„Dokładne” i „przybliżone” to etykiety majowej aplikacji. [Reguły dopasowania](../scripts/pipeline.py)
porównują m.in. kod klasy, profil, typ i języki. Nawet przy mocnym dopasowaniu
(`trusted`) skład języków może się różnić. To osobny etap od łączenia dwóch
publikacji z 2026 r. po pełnej nazwie grupy.

Spośród 126 grup z różnicą co najmniej 10 pkt względem minimum szkoły
121 miało próg wyższy, a 5 niższy. Przy granicy 15 pkt takich różnic było
80 z 252, przy 20 pkt nadal 45 z 252.

Dla przykładowych 160 pkt w maju 409 grup miało odniesienie do 160 pkt
włącznie. W 78 z nich lipcowe minimum przekroczyło tę wartość.
Wśród tych 78 grup w 52 przypadkach aplikacja znała tylko minimum szkoły.
W 7 innych grupach wynik przesunął się w drugą stronę. W lipcu warunek
spełniało więc 338 grup (409 − 78 + 7).

To zestawienie nie mierzy szans przyjęcia ucznia. Grupy mogą się różnić
profilem, liczbą miejsc i popularnością. Samo przekroczenie minimum
nie uwzględnia m.in. remisów i dodatkowych warunków rekrutacji.
Nie można z tych liczb wnioskować, że konkretna metoda dopasowania
spowodowała zmianę progu.
