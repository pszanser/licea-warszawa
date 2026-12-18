# Licea Warszawa dla klientów MCP

[Instrukcja połączenia dla rodziców](asystent.md) · [Polecenie dla agenta lokalnego](polacz-ai.md)

Sześć narzędzi tylko do odczytu korzysta z jednej oferty na wywołanie.
Domyślny rok to 2026. Archiwum jest dostępne przez `rok: 2025`.
`id_szkoly` i `id_klasy` należy traktować jako tekst ważny w roku oferty.
Dla przykładu `pzo:940` identyfikuje szkołę, a `54175` jedną z jej grup.
Nie wolno przesyłać danych identyfikujących ucznia, adresu domowego ani dokumentów.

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
  np. `37 LO`, `XXXVII LO` lub `LO nr 37`. Działają też „Witkacy”
  i „Żmichowska”. Rozszerzenia można podać skrótami, np. `mat`, `fiz` czy `wos`.
- `szkoly[].klasy[]` zawiera identyfikator, symbol, profil i minimum grupy.
  W trybie `compact` brak pola `punktacja` oznacza skalę 0–200.
  Inne zasady i braki mają jawny opis. `null` nie oznacza zera.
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
`rok_progu`, `mediana_klasy` i `maksimum_klasy`. Gdy miasto zamiast liczby
podaje „Laureat”, zachowujemy tę informację w `opis_maksimum`, a pole liczbowe
ma wartość `null`. Odczytuj `minimum_szkoly` razem z `rok_minimum_szkoly`.
Starszy próg jest osobnym
obiektem `odniesienie_historyczne` z rokiem, poziomem (klasa albo szkoła)
i minimum. W porównaniu `pierwszy_jezyk` i `drugi_jezyk` zawierają listy opcji
z językiem i poziomem. Domyślne `pelny` zachowuje nagłówki porównywarki
dla dotychczasowych klientów. Link `porownanie` zachowuje kolejność.

## Statystyki bez pobierania wszystkich klas

`analizuj_rekrutacje` można wywołać od razu. Pominięcie `grupuj_po` zwraca
podsumowanie. Pominięcie `statystyki` zwraca wszystkie miary.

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
| `rozszerzenia` lub `zestaw_rozszerzen` | Cały zestaw albo opisana pula. Grupa z wyborem występuje raz. |
| `rozszerzenie` | Każdy przedmiot, który można połączyć z kryteriami wyszukiwania. |
| `jezyk`, `pierwszy_jezyk`, `drugi_jezyk` | Jeden wpis na język w grupie, niezależnie od liczby poziomów. |
| `przedzial_rankingowy` | Osobno roczniki rankingu oraz brak pozycji. Przedziały 1–10, 11–25, 26–50, 51–100 i powyżej 100. |

Przy pojedynczych przedmiotach i językach grupy mogą się nakładać.
Suma szkół z wielu grup może zawierać powtórzenia. Korzystaj z podsumowania.
Stronicowanie dotyczy gotowych grup, domyślnie 50, maksymalnie 200.
Jeżeli część grup nie ma wiarygodnej liczby miejsc, `liczba_miejsc` ma wartość `null`.
`znane_miejsca` obejmuje tylko poprawne wartości. W ofercie Vulcan 2025
276 grup ma nieliczbową zawartość tego pola. Nie porównuj tej częściowej sumy
z pełną ofertą kolejnego roku.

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
