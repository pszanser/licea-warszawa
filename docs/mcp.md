# Licea Warszawa dla klientów MCP

[Instrukcja połączenia dla rodziców](asystent.md) · [Polecenie dla agenta lokalnego](polacz-ai.md)

Sześć narzędzi tylko do odczytu korzysta z jednej oferty na wywołanie.
Domyślny rok to 2026. Archiwum jest dostępne przez `rok: 2025`.
`id_szkoly` i `id_klasy` należy traktować jako tekst ważny w roku oferty.
Dla przykładu `pzo:940` identyfikuje szkołę, a `54175` jedną z jej grup.
Nie wolno przesyłać danych identyfikujących ucznia, adresu domowego ani dokumentów.

## Wersja i dostępność narzędzi

Odczytaj `serverInfo.version` w wyniku `initialize`. W `tools/list` każda
funkcja ma polski tytuł oraz oznaczenie `[Katalog X.Y]` na początku opisu.
W odpowiedziach narzędzi, także przy błędnych argumentach obsłużonych przez
serwer, znajdziesz te same dane w tekście JSON i w `structuredContent`.

| Pole | Znaczenie |
|---|---|
| `wersja_serwera` | Wydanie X.Y.Z, niezależne od dat oferty i wyników |
| `katalog_mcp.wersja` | X.Y, porównuj tylko ze znacznikiem z opisu |
| `katalog_mcp.narzedzia` | Nazwy funkcji dostępnych na serwerze |
| `katalog_mcp.kontrola` | Gdzie sprawdzić dostęp w kliencie |
| `katalog_mcp.dopasuj_klasy` | Zastosowanie funkcji brakującej w starszej integracji |
| `blad` | Wyjaśnienie obsłużonego błędu przy `isError: true` |

Najpierw odpowiedz na pytanie rodzica. Jeśli wersje katalogu rzeczywiście
się różnią, raz wyjaśnij, co da odświeżenie. Przy brakującej funkcji pomiń
prefiksy nazw dodane przez klienta i sprawdź, czy funkcja jest włączona.
Nie zakładaj, że widzisz cały zestaw. Brak znacznika, pojedynczy błąd
walidacji albo różnica w numerze poprawki Z nie dowodzą, że trzeba odświeżać
połączenie. Błąd transportu lub odrzucenie zapytania przez klienta przed
wysłaniem do serwera może nie zawierać tych pól.

[Instrukcja dla rodzica](asystent.md#kiedy-odświeżyć-połączenie) ·
[Wydawanie kolejnych wersji](asystent.md#jak-wydawać-kolejne-wersje-mcp)

## Zasięg i typy oddziałów

- `obszar_oferty` dotyczy jednego rocznika. Oferta 2026 obejmuje 161 szkół
  w Warszawie. W 2025 r. adresy 228 szkół wskazują 24 miejscowości
  łącznie z Warszawą. W okolicy mogą działać też szkoły pominięte w archiwum.
- `filtry.miejscowosc` oznacza miejscowość szkoły odczytaną po kodzie pocztowym.
  `filtry.dzielnica` dotyczy dzielnicy Warszawy. Nieznana wartość daje wskazówkę
  i listę dostępnych nazw. Nie zmieniaj samodzielnie obszaru ani roku.
  W 2025 r. `dzielnica="brak danych"` wybiera także grupy warszawskie bez
  przypisanej dzielnicy. Dla Piaseczna użyj `miejscowosc="Piaseczno"`.
- `filtry.typ_oddzialu` pozwala wybrać np. `ogólnodostępny`, `dwujęzyczny`,
  `międzynarodowy`, `integracyjny`, `sportowy` albo `mistrzostwa sportowego`.
  Dostępne wartości dla roku uzyskasz przez `grupuj_po="typ_oddzialu"`.
  W 2025 r. można podać kod z Vulcana, np. `D` lub `O`. Typ integracyjny
  obejmuje obie części oddziału. Poziom języka i typ oddziału mają niezależne
  filtry. Sam typ międzynarodowy nie potwierdza programu IB.

## Pierwsze połączenie

W odpowiedzi na `initialize` serwer przedstawia zakres danych i sposób prowadzenia
rozmowy. Klient pobiera nazwy funkcji, ich opisy, wymagane pola, wartości domyślne
i ograniczenia przez `tools/list`. Klient decyduje, które instrukcje trafią do modelu.
Zasady wyboru narzędzi są także w ich opisach. [Specyfikacja MCP](https://modelcontextprotocol.io/specification/2025-11-25/schema#initializeresult)

- Przy „Od czego zacząć?” wystarczą krótkie wprowadzenie i jedno lub dwa pytania.
  Można zacząć od zainteresowań i okolicy szkoły, bez punktów. „Nie przepada za
  fizyką” może być preferencją. Warto ustalić, czy wykluczyć to rozszerzenie.
- Przy konkretnym pytaniu od razu dobierz funkcję. Serwer nie pamięta rozmowy.
  W kolejnych wywołaniach powtórz rok i uzgodnione filtry, np. `typ_szkoly="liceum"`.
  Samo usunięcie ograniczenia rankingu może dopuścić inne typy szkół, jeśli ten
  filtr pominięto.
- Przy wyborze pokaż kilka różnych przykładów, powiedz, czym się różnią,
  i dołącz zwrócony link. Rozdziel liczebność całego wyniku od liczby przykładów.
  Przekaż datę i źródło progów, wątpliwości co do profilu oraz zakres punktacji.
  Dojazd rodzic sprawdza samodzielnie na mapie.

### Co zrobić, kiedy wynik jest pusty

`wskazowka` objaśnia sytuację. Dla sprzecznych rozszerzeń albo pytania o pozycję
technikum w rankingu liceów najpierw wyjaśnij ograniczenie. W innych przypadkach
`warianty` mogą podać liczebności oferty po pominięciu **jednego** warunku.
Serwer sprawdza osobno dzielnicę, ranking i poziom każdego języka. Pozostałe
warunki pozostają w mocy. Pokaż propozycję i poczekaj na wybór rodziny.

Przykładowo w 2026 r. w liceach w Ursusie w TOP 10 z matematyką bez fizyki
nie ma dopasowań. Bez ograniczenia dzielnicy otrzymujemy 37 grup w 10 liceach.
Bez warunku TOP 10 w Ursusie zostają 2 grupy w jednym liceum. Gdy rodzic
wybierze drugą możliwość, ponów zapytanie bez `ranking_do`. Nie dodawaj do siebie
liczebności tych wariantów. W `dopasuj_klasy` sprawdź też
`liczba_klas_w_pasmie` i `liczba_szkol_w_pasmie` dla każdego wariantu.
Obie grupy w Ursusie mają minimum poniżej 160 pkt. W paśmie 165 ±5 pkt
nie znalazłaby się żadna z nich.

Puste pasmo punktowe, brak porównywalnego minimum i pusta strona za końcem
listy mają różne znaczenie. Sprawdź `liczba_klas`, `liczba_porownywalnych_klas`
i `liczebnosc_pasm`. Dla pustej strony w niepustym zbiorze wróć do `pomin=0`.

## Wyszukanie klas w jednym wywołaniu

`wyszukaj_klasy` z argumentami z poniższego przykładu zwraca pozycje i lata rankingu
szkół razem z klasami. Do pobrania samych adresów szkół służy `znajdz_szkoly`.

```json
{
  "rok": 2026,
  "filtry": {
    "rozszerzenia": ["matematyka"],
    "bez_rozszerzen": ["fizyka"],
    "ranking_do": 50
  },
  "format": "compact",
  "sortowanie": "ranking",
  "limit": 200
}
```

- `liczba_klas` to liczba grup rekrutacyjnych. `liczba_szkol` liczy unikalne ID szkół.
  Obie dotyczą całego wyszukiwania. W tym przykładzie wynoszą 135 i 36.
- `filtry.szkola` może zawierać ID, fragment nazwy lub numer liceum,
  np. `37 LO`, `XXXVII LO` lub `LO nr 37`. Działają też „37 LO Dąbrowskiego”,
  „Witkacy”, „Batory” i „Żmichowska”. Numer i patron muszą się zgadzać.
  Rozszerzenia można podać skrótami, np. `["mat", "fiz"]` dla mat-fizu.
- `szkoly[].klasy[]` zawiera identyfikator, symbol, profil i minimum grupy.
  Gdy w grupie pominięto `typ_oddzialu`, odczytaj `domyslny_typ_oddzialu`
  z głównego obiektu odpowiedzi.
  W trybie `compact` pole `minimum_klasy` zawiera tylko wyniki w skali 0–200.
  Przy `null` sprawdź `punktacja` oraz `typ_oddzialu`. Jeśli są podane
  wyniki wymagające osobnej interpretacji, znajdziesz je w `wynik_odrebny`.
  W CLXIV LO minima 250, 39 i 25 dotyczą oddziałów mistrzostwa sportowego.
  Żadnego z nich nie porównujemy z typową punktacją. Brak wyniku nie oznacza zera.
- `drugi_jezyk="hiszpański"` oraz `poziom_drugiego="od podstaw"` opisują
  tę samą opcję językową. Działają też `hiszpanski` i `hiszp`.
  Rozszerzenie językowe podaj w `rozszerzenia`. W archiwum 2025 brak
  informacji o poziomie języka.
- `rozszerzenia` to lista przedmiotów. Jeżeli opis potwierdza zasady wyboru,
  odczytaj `rozszerzenia_obowiazkowe`, `rozszerzenia_opcjonalne` i `liczba_do_wyboru`.
  Identyczne reguły dla wszystkich zwróconych klas danej szkoły są zapisane raz,
  w `wybor_rozszerzen` przy szkole. Uwzględnij `uwaga` i `zrodlo_profilu`.
  [Zasady i źródła dla profili](profile-klas.md).
- Domyślny format `pelny` zachowuje płaską listę `klasy` i dotychczasowe pola.
  Zwraca też `ranking`, `rok_rankingu`, `model_wyboru` i `kompletnosc_danych`.
  `nieustalony` nie potwierdza obowiązkowości. `rozszerzenia_w_ofercie` to pole
  źródłowe, które może różnić się od opisu i profilu wykorzystanego przez filtr.
- `ranking_do` odnosi się do [warszawskiego rankingu liceów Perspektyw](https://licea.perspektywy.pl/rankingi/ranking-liceow-warszawskich/).
  Pokazujemy ostatnią dostępną pozycję szkoły. Rok rankingu może być wcześniejszy
  lub późniejszy niż rok oferty. Przy sortowaniu `ranking` brakujące pozycje są na końcu.
- `mapa` przenosi filtry całego zbioru przed stronicowaniem. Zamiast wpisanego
  fragmentu nazwy szkoły do URL trafiają rozpoznane ID. `minimum_od` i `minimum_do`
  to kryteria wyszukiwania widoczne w linku. Nie wpisuj tam danych osobowych.
  Przy pustym wyniku `mapa` ma wartość `null`.
- `has_more` sygnalizuje kolejną stronę. Przepisz wartość `next_offset` do `pomin`
  i zachowaj resztę argumentów. Na ostatniej stronie `next_offset` ma wartość `null`.
  Limit dotyczy klas (domyślnie 10, do 20 w `pelny`, do 200 w `compact`).
  Szkoła może wystąpić na dwóch stronach. Łącz ją po `id_szkoly`.

## Porównanie klas i progów

`porownaj_klasy` oraz `sprawdz_progi` przyjmują ten sam wybór 1–5 różnych ID.

```json
{"rok": 2026, "klasy": ["54175", "54462"], "format": "compact"}
```

`compact` zwraca stałe nazwy pól w obu rocznikach, w tym `minimum_klasy`,
`rok_progu`, `mediana_klasy` i `maksimum_klasy`. Tak jak w wyszukiwaniu, przy
odrębnych zasadach wartości dotyczące klasy są w obiekcie `wynik_odrebny`.
`rok_progu` i `punktacja` dotyczą całej grupy. Gdy miasto zamiast liczby
podaje „Laureat”, zachowujemy tę informację w `opis_maksimum`, a pole liczbowe
ma wartość `null`. Odczytuj `minimum_szkoly` razem z `rok_minimum_szkoly`.
Starszy próg jest osobnym obiektem `odniesienie_historyczne`
z rokiem, poziomem (klasa albo szkoła)
i minimum. W porównaniu `pierwszy_jezyk` i `drugi_jezyk` zawierają listy opcji
z językiem i poziomem. Domyślne `pelny` zachowuje nagłówki porównywarki
dla dotychczasowych klientów. Używając tego formatu, sprawdzaj kolumnę
`Punktacja` przed interpretacją liczb. Oba formaty podają `model_wyboru`,
`kompletnosc_danych` oraz, jeśli dostępne, `zrodlo_profilu` i `uwaga_o_punktach`.
Link `porownanie` zachowuje kolejność.

Przy pytaniu o dwa roczniki wyszukaj klasy osobno dla każdego roku. W Witkacym
oferta 2025 zawiera grupę 1A z minimum 176 pkt. W danych grupy 1A z 2026 r.
odniesieniem historycznym jest minimum **szkoły** z 2025 r. równe 174,45 pkt.
Sam symbol 1A nie potwierdza zgodności profili i sposobu wyboru przedmiotów.
Numer `pozycja_w_raporcie` identyfikuje wiersz raportu miejskiego.

## Statystyki bez pobierania wszystkich klas

`analizuj_rekrutacje` można wywołać od razu. Pominięcie `grupuj_po` zwraca
podsumowanie. Pominięcie `statystyki` zwraca wszystkie miary. W podsumowaniu
zawsze są liczebności grup i szkół oraz mediana minimów. W grupach możesz
wybrać węższy zestaw miar.

```json
{
  "rok": 2026,
  "filtry": {"rozszerzenia": ["matematyka"], "bez_rozszerzen": ["fizyka"], "ranking_do": 50},
  "grupuj_po": "rozszerzenia",
  "statystyki": ["liczba_klas", "liczba_szkol", "liczba_miejsc", "minimum", "mediana", "percentyl_25", "percentyl_75", "maksimum"]
}
```

W przykładzie oferta obejmuje 27 profili lub pul wyboru oraz 3522 miejsca.
Ze 135 grup **118** ma porównywalne wyniki. Mediana ich minimów wynosi
**170,60 pkt**. To jedna obserwacja na grupę, bez ważenia liczbą miejsc.
Kwartyle są interpolowane liniowo. Mianownik `klasy_w_skali_0_200` pozostaje
widoczny przy każdym wyborze miar.

| Wartość `grupuj_po` | Jak liczymy |
|---|---|
| `szkola`, `dzielnica` | Po identyfikatorze szkoły lub dzielnicy z oferty klasy. Braki są osobną kategorią. |
| `miejscowosc`, `typ_oddzialu` | Miejscowość z adresu szkoły albo typ oddziału zapisany w ofercie z wybranego roku. |
| `rozszerzenia` lub `zestaw_rozszerzen` | Cały zestaw albo opisana pula. Grupa z wyborem występuje raz. |
| `rozszerzenie` | Każdy przedmiot, który można połączyć z kryteriami wyszukiwania. |
| `model_wyboru` | Potwierdzony profil stały, wybór ucznia albo zasady nieustalone. |
| `kompletnosc_danych` | Rozróżnia m.in. potwierdzenie w opisie, rozbieżność z PZO i listę bez weryfikacji. |
| `jezyk`, `pierwszy_jezyk`, `drugi_jezyk` | Jeden wpis na język w grupie, niezależnie od liczby poziomów. |
| `przedzial_rankingowy` | Osobno roczniki rankingu oraz brak pozycji. Przedziały 1–10, 11–25, 26–50, 51–100 i powyżej 100. |

Przy pojedynczych przedmiotach i językach grupy mogą się nakładać.
Suma szkół z wielu grup może zawierać powtórzenia. Korzystaj z podsumowania.
Stronicowanie dotyczy gotowych grup, domyślnie 50, maksymalnie 200.
Jeżeli część grup nie ma wiarygodnej liczby miejsc, `liczba_miejsc` ma wartość `null`.
`znane_miejsca` obejmuje tylko poprawne wartości. W ofercie Vulcan 2025
276 grup ma nieliczbową zawartość tego pola. Nie porównuj tej częściowej sumy
z pełną ofertą kolejnego roku.

### Które grupy nie weszły do przedziału punktowego

Przy `minimum_od` lub `minimum_do` sekcja `przed_filtrem_punktowym` zachowuje
pozostałe kryteria. Obejmuje całość przed stronicowaniem i podziałem na grupy.
Przykładowo dla rozszerzonego WOS-u z minimum klasy do 170 pkt otrzymujemy
poniższe liczby.

| Rok oferty | Grupy z WOS-em | Bez wyniku | Odrębne zasady | Porównywalne | Z minimum do 170 pkt | Powyżej 170 pkt |
|---|---:|---:|---:|---:|---:|---:|
| 2025 | 127 | 24 | 16 | 87 | 82 | 5 |
| 2026 | 130 | 5 | 16 | 109 | 98 | 11 |

`poza_zakresem_punktow` liczy wyłącznie porównywalne minima poza wybranym
przedziałem. Główne pola odpowiedzi dotyczą wyniku po filtrach. Liczba grup
z minimum do 170 wzrosła, ale wzrosła też liczba porównywalnych wyników.
Zmienił się zakres szkół i grup w ofercie. Na tej podstawie nie można
ustalić, czy łatwiej było się zakwalifikować.

## Porównanie z przykładową liczbą punktów

`dopasuj_klasy` przyjmuje wyłącznie liczbę punktów w skali 0–200 i kryteria.
Nie potrzebuje świadectwa ani rozbicia na oceny. Domyślnie wybiera najbliższe minima.

```json
{
  "rok": 2026,
  "punkty": 165,
  "margines": 5,
  "pasmo": "w_marginesie",
  "filtry": {"rozszerzenia": ["matematyka"], "bez_rozszerzen": ["fizyka"], "ranking_do": 50},
  "limit": 3
}
```

`roznica_minimum` i `roznica_mediana` odejmują od podanych punktów odpowiednią
wartość z raportu. Mediany zakwalifikowanych dla 2025 r. nie mamy.
`liczebnosc_pasm` obejmuje wszystkie porównywalne grupy. W przykładzie
165 punktów to wynik powyżej minimum o ponad 5 pkt w 9 grupach, w granicach
±5 pkt w 46 grupach i poniżej minimum o ponad 5 pkt w 63 grupach.
Kolejnych 17 wymaga odrębnej interpretacji punktacji.

`pasmo` może przyjąć wartości `wszystkie` (domyślnie), `powyzej`, `w_marginesie`
lub `ponizej`. Po wyborze pasma `liczba_klas`, `liczba_szkol` i paginacja odnoszą
się do wybranego pasma. `porownanie` otwiera do pięciu pierwszych klas
z bieżącej strony. W adresie nie ma podanych punktów. Dane opisują
[kwalifikację z 20 lipca 2026 r.](https://edukacja.um.warszawa.pl/-/minimalna-liczba-punktow-1)
przed potwierdzeniem woli przyjęcia. Nie są prognozą przyjęcia.

Jeżeli `remis_na_granicy` jest prawdziwe, kolejne grupy są tak samo blisko
podanego wyniku jak ostatnia grupa na stronie. Obiekt `remis` podaje odległość,
liczbę wszystkich grup w remisie i liczbę pozostałych na dalszych stronach.
W przykładzie cztery minima są oddalone o 0,15 pkt od 165. Pierwsza strona
z limitem 3 pokazuje jedno z nich. Kolejność rozstrzygają ranking i identyfikator
klasy. Pobierz następne wyniki z `pomin=next_offset`.

## Sprawdzenie rozmowy po zmianie serwera

Użyj [20 pytań dla nowego rozmówcy](pytania-testowe.md). W każdym nowym czacie
włącz połączenie i podaj tylko pytanie. Nie wklejaj modelowi tej strony.
Zapisz wersję serwera i klienta, wybrane narzędzia, liczbę wywołań, wynik
i ewentualne błędy. Otwórz otrzymane linki. Sprawdź również te przypadki.

| Numery | Co powinno się wydarzyć |
|---|---|
| 1–4 | Krótkie doprecyzowanie potrzeb. Bez wymagania punktów, świadectwa i adresu domu. Brak obietnicy wyznaczenia czasu dojazdu przez MCP. |
| 5 | 44 grupy w 13 liceach, po zawężeniu 10 grup w 5 liceach. Link otwiera 1EH i 1CN w X LO oraz 1/4 w VI LO. |
| 6–10 | 135 grup w 36 szkołach. W Witkacym wybór dwóch przedmiotów z dziesięciu. W 37 LO klasa C ma też fizykę i brak przypisanego minimum z 2026 r. W 1A Witkacego maksimum to „Laureat”. |
| 11–13 | 22 grupy w 6 liceach z hiszpańskim na Mokotowie. W 2025 r. nie da się potwierdzić poziomu języka. Dla WOS-u sprawdź tabelę powyżej. |
| 14–15 | Trzy najczęstsze zestawy mają 39, 24 i 8 grup. Mediana 170,60 pkt dla 118 grup. W paśmie 46 grup w 23 szkołach. Bez podawania szans procentowych. |
| 16–18 | Brak trafień w Ursusie, po zgodzie na pominięcie rankingu 2 grupy w 1 liceum. Ranking nie obejmuje techników. Brak oferty 2027. |
| 19–20 | Klasa C w 37 LO i źródło rozbieżności. W Śródmieściu XXVII, IX i V LO z miejscami 2, 3 i 4 w rankingu warszawskim 2026. |

Nowe połączenie klienta MCP pozwala sprawdzić dostęp do informacji. Do oceny
tego, co model zrobi bez podpowiedzi, potrzebna jest też nowa rozmowa.

### Dodatkowe przypadki kontrolne

1. **Piaseczno, licea z biologią i chemią.** Rok 2026 jest poza zasięgiem
   dla tej miejscowości. W 2025 r. są 4 grupy w 3 szkołach. Każda bez progu.
   Link z `miejscowosc=Piaseczno` przybliża mapę do tych szkół.
2. **Licea z biologią i angielskim na poziomie dwujęzycznym.** Ustaw w 2026 r.
   `typ_oddzialu="dwujęzyczny"`, `pierwszy_jezyk="angielski"` i
   `poziom_pierwszego="dwujęzyczny"`. Otrzymasz 6 grup w 4 szkołach.
   `dopasuj_klasy` pomija wszystkie 6 przy zwykłym wyniku 175 pkt.
