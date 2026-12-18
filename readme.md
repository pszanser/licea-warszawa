[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/pszanser/licea-warszawa/pulls) ![CodeRabbit Pull Request Reviews](https://img.shields.io/coderabbit/prs/github/pszanser/licea-warszawa?utm_source=oss&utm_medium=github&utm_campaign=pszanser%2Flicea-warszawa&labelColor=171717&color=FF570A&link=https%3A%2F%2Fcoderabbit.ai&label=CodeRabbit+Reviews)
# Projekt: Wybór szkoły średniej w Warszawie i okolicach
Ten projekt pomaga rodzicom i uczniom porównywać licea, technika i szkoły branżowe
w Warszawie i okolicach. Łączy historyczne dane oferty 2025 z systemu Vulcan,
ofertę 2026/2027 z PZO/Omikron z 30 kwietnia 2026 r., progi z poprzednich
lat, ranking Perspektyw, języki obce, rozszerzenia oraz czasy dojazdu komunikacją
miejską z Google Maps. Wyniki są dostępne jako aplikacja Streamlit, plik Excel,
mapa i zestaw wizualizacji.

**Interaktywna mapa** i wizualizacje są dostępne na https://licea-warszawa.streamlit.app/

[Historia zmian](HISTORIA_ZMIAN.md) · [Porównanie z wynikami kwalifikacji z 20 lipca 2026](docs/rekrutacja-2026.md)

**Matematyka bez fizyki w TOP 50?** [Otwórz wyszukiwanie na mapie](https://licea-warszawa.streamlit.app/?rok=2026&szukaj=1&rozszerzenia=matematyka&bez_rozszerzen=fizyka&ranking_do=50)
albo [zapytaj o to w ChatGPT lub Claude](docs/asystent.md#pytania-dla-rodzica).
Wyniki uwzględniają klasy, w których taki zestaw można wybrać później.
Zobacz, [jak rozpoznajemy rozszerzenia i oznaczamy niepewne dane](docs/profile-klas.md).

**Które punkty widzę?** Przy 963 z 1018 grup oferty 2026 znajdziesz
minimum, medianę i maksimum punktów osób [zakwalifikowanych 20 lipca](https://edukacja.um.warszawa.pl/-/minimalna-liczba-punktow-1).
Wyniki poprzedzają potwierdzenie woli przyjęcia. Przy 55 grupach nie udało
się potwierdzić pary. **Wyniki miasta** obejmują wszystkie 966 pozycji,
w tym trzy grupy spoza dopasowania. [Jak połączyliśmy dane](docs/rekrutacja-2026.md)

**Jak zestawić klasy?** Na mapie wybierz szkołę, zaznacz klasę i kliknij
**Porównaj tę klasę**. Możesz też zacząć w zakładce **Porównaj** i wyszukać
do pięciu grup według nazwy szkoły, kodu lub dzielnicy. Po zmianie filtrów
zaznaczone klasy zostają na liście. Na telefonie przesuwaj tabelę w bok.
**Tylko różnice** ukrywa wspólne cechy w widoku, a Excel zachowuje pełny zestaw.
W pierwszym arkuszu zobaczysz klasy obok siebie, w drugim możesz filtrować
wiersze, a w trzecim sprawdzisz źródła i datę wyników.
Link w **Udostępnij** zawiera wyłącznie rok i identyfikatory klas.

[Karta klasy 1AH w Lelewelu](docs/obrazy/karta-lelewel.png) · [Porównanie na komputerze](docs/obrazy/porownanie-komputer.png) · [Widok na telefonie](docs/obrazy/porownanie-telefon.png)

Posty na LinkedIn o procesie tworzenia:  
[1 - Python -> Excel](https://www.linkedin.com/posts/pszanser_sgh-liceum-edukacja-activity-7323984277598040065-8DO0)  
[2 - Excel -> Asystent AI](https://www.linkedin.com/posts/pszanser_asystent-ai-do-wyboru-liceum-w-warszawie-activity-7328660490576990209-5mo8)  
[3 - Excel -> Aplikacja z mapą](https://www.linkedin.com/posts/pszanser_liceum-edukacja-warszawa-activity-7328808246729658368-sw5m)  
[4 - Otwarty projekt](https://www.linkedin.com/posts/pszanser_github-opensource-python-activity-7330834756634411009-2hCz)  
[5 - Aktualizacja danych 2025](https://www.linkedin.com/posts/pszanser_rok-temu-zrobi%C5%82em-narz%C4%99dzie-%C5%BCeby-pom%C3%B3c-synowi-activity-7453658959212666880-XR5I)  
[6 - Aktualizacja o ofertę 2026 i nowe funkcje](https://www.linkedin.com/posts/pszanser_edukacja-warszawa-liceum-activity-7455617098636070912-j3Gz)  

Zapytaj Devina o to repozytorium:  
[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/pszanser/licea-warszawa)

## Spis treści
- [Projekt: Wybór szkoły średniej w Warszawie i okolicach](#projekt-wybór-szkoły-średniej-w-warszawie-i-okolicach)
  - [Spis treści](#spis-treści)
  - [Struktura katalogów](#struktura-katalogów)
  - [Model danych wieloletnich](#model-danych-wieloletnich)
  - [Jak zacząć](#jak-zacząć)
  - [Główne funkcjonalności](#główne-funkcjonalności)
    - [Przetwarzanie danych](#przetwarzanie-danych)
    - [Wizualizacje i analizy](#wizualizacje-i-analizy)
    - [Interaktywna aplikacja Streamlit](#interaktywna-aplikacja-streamlit)
  - [Uwagi](#uwagi)
  - [Wykorzystywane biblioteki](#wykorzystywane-biblioteki)
    - [Analiza danych i obliczenia](#analiza-danych-i-obliczenia)
    - [Przetwarzanie plików](#przetwarzanie-plików)
    - [HTTP, API i web scraping](#http-api-i-web-scraping)
    - [Wizualizacja i mapowanie](#wizualizacja-i-mapowanie)
    - [Aplikacje webowe](#aplikacje-webowe)
  - [Współtworzenie](#współtworzenie)

## Struktura katalogów

```
.
├── data/                 # Katalog na pliki wejściowe
│   ├── raw/              # Surowe źródła według roku danych
│   │   ├── 2024/         # Historyczne progi punktowe
│   │   ├── 2025/         # Ranking i progi dla danych 2025
│   │   └── 2026/         # Ranking, progi lipcowe i lokalna kopia oferty PZO
│   └── reference/        # Słowniki pomocnicze niezależne od roku danych
│       └── waw_kod_dzielnica.csv
├── docs/                 # Metoda łączenia danych i przykładowe widoki aplikacji
├── gpts/                 # Pliki związane z GPTs 
│   └── dane_kolumny_opis.md  # Opis arkuszy i kolumn w pliku wynikowym Excel
├── results/              # Katalog na pliki wynikowe
│   ├── app/              # Stabilny plik danych aplikacji
│   └── processed/        # Dane pośrednie używane przez pipeline
├── scripts/              # Katalog ze skryptami Python
│   ├── __init__.py
│   ├── main.py               # Główny skrypt uruchamiający przetwarzanie danych
│   ├── api_clients/          # Skrypty do interakcji z zewnętrznymi API
│   │   ├── __init__.py
│   │   └── googlemaps_api.py
│   ├── analysis/             # Skrypty do analizy danych i scoringu
│   │   ├── __init__.py
│   │   ├── audyt_progow_2026.py   # Porównanie oferty z wynikami kwalifikacji
│   │   ├── rekrutacja_2026.html   # Szablon samodzielnego raportu
│   │   └── score.py
│   ├── config/               # Pliki konfiguracyjne i stałe
│   │   ├── __init__.py
│   │   ├── config.yml
│   │   └── constants.py
│   ├── data_processing/      # Skrypty do pobierania i przetwarzania danych
│   │   ├── __init__.py
│   │   ├── get_data_kod_dzielnica.py
│   │   ├── get_data_vulcan_async.py
│   │   ├── get_data_pzo_omikron.py
│   │   ├── load_minimum_points.py
│   │   ├── rozszerzenia.py
│   │   ├── wyniki_2026.py
│   │   └── parser_perspektywy.py
│   ├── tests/                # Starsze testy przy skryptach
│   └── visualization/        # Skrypty do generowania wizualizacji i map
│       ├── __init__.py
│       ├── generate_map.py
│       ├── generate_visuals.py
│       ├── lipiec.py
│       ├── plots.py
│       ├── porownanie.css
│       ├── porownanie.py
│       ├── porownywarka.py
│       ├── tabele.py
│       └── streamlit_mapa_licea.py
├── tests/                # Główna suita testów pytest
├── requirements.txt      # Lista zależności Python
└── readme.md             # Ten plik
```

## Model danych wieloletnich

Projekt buduje teraz jeden stabilny plik aplikacyjny:

```powershell
results/app/licea_warszawa.xlsx
```

Plik zawiera arkusze `metadata`, `quality`, `schools`, `classes`, `rankings`,
`thresholds`, `school_details`, `class_details` i `threshold_matches`.
Kluczowe kolumny roczne to:

*   `year` - rok danych prezentowanych w aplikacji, np. `2026`.
*   `admission_year` - rok rekrutacji/oferty, np. `2026`.
*   `school_year` - rok szkolny, np. `2026/2027`.
*   `source_school_id` - trwały identyfikator szkoły z konkretnego źródła danych.
*   `data_status` / `status_label` - informacja, czy dane są pełne, czy są oficjalną ofertą na kolejny rok.
*   `threshold_year` - rok źródłowy progu punktowego, np. `2025` albo `2024`.
*   `threshold_mode` / `threshold_label` - informacja, czy progi są faktyczne dla danego roku, czy referencyjne.
*   `Progi_historyczne_szkola` - lista znanych przedziałów progów szkoły według lat progów, pokazywana w szczegółach szkoły.
*   `RankingPoz` / `RankingRok` - najnowszy znany ranking Perspektyw używany przez filtry i wykresy.
*   `Ranking_historyczny_szkola` - lista znanych pozycji rankingowych szkoły według lat, pokazywana w szczegółach szkoły.
*   `source_class_id` - trwały identyfikator klasy/oddziału z konkretnego źródła danych.
*   `ProgUsedLevel` opisuje historyczne odniesienie z maja. Pole `ZrodloOceny` w eksporcie dopasowania wskazuje podstawę oceny.
*   `Minimum2026`, `Mediana2026`, `Maksimum2026`, `Punktacja2026` i `Lp` są dołączane podczas odczytu raportu miasta. Nie ma ich w majowej migawce.
*   `JezykiPierwszeNorm` / `JezykiDrugieNorm` - znormalizowane języki obce do filtrowania.
*   `JezykiPierwszePoziomy` / `JezykiDrugiePoziomy` - poziom języka, np. kontynuacja, od podstaw albo dwujęzyczny.

Źródła dla kolejnych lat są opisane w `scripts/config/data_sources.yml`. Obecnie:

*   `2025` używa oferty Vulcan i progów z 2025 r. Pozostałe wartości z 2024 r. są odniesieniami historycznymi. W obu rocznikach aplikacja pokazuje najnowszą dostępną pozycję szkoły w warszawskim rankingu liceów Perspektyw. Sprawdź pole `RankingRok`.
*   `2026` łączy ofertę PZO/Omikron 2026/2027 z [raportem miasta](data/raw/2026/minimalna_liczba_punktow_zakwalifikowani_2026.xlsx). Aplikacja potrzebuje obu plików do pokazania wyników. Odczyt weryfikuje sumę SHA-256 raportu. Przy braku pliku lub zmianie jego zawartości aplikacja ostrzega i pokazuje historyczne odniesienia z lat 2025/2024. Ranking Perspektyw ma własny rok.

Kopia PZO z 30 kwietnia jest w lokalnym katalogu
`data/raw/2026/pzo_omikron_2026_2027/`. Oferta Vulcan z 2025 r. znajduje się
w lokalnym pliku `results/szkoly_vulcan.xlsx`. Kopie te nie są częścią repozytorium.
Po zakończeniu rekrutacji historyczne API może już nie udostępniać danych.
Zachowaj kopie przed próbą kolejnego pobrania.

## Jak zacząć

Repozytorium zawiera skoroszyt ofert i osobny arkusz wyników. Mapę możesz
uruchomić bez ponownego pobierania danych. Projekt sprawdzono z Pythonem
3.11 i 3.13. W katalogu głównym na Windows wykonaj poniższe polecenia.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run scripts/visualization/streamlit_mapa_licea.py --server.address=127.0.0.1
```

W Codex App na Windows możesz też użyć `scripts\dev\run_full_app.cmd`.
Do testów zainstaluj `python -m pip install -r requirements-dev.txt`,
a następnie uruchom `python -m pytest`.

### Analizy na gotowym skoroszycie

```powershell
python -m scripts.analysis.audyt_progow_2026
python scripts/visualization/generate_map.py
python scripts/visualization/generate_visuals.py --year 2026
```

Pierwsze polecenie porównuje klasy z miejską tabelą zakwalifikowanych.
Drugie zapisuje mapę HTML dla domyślnego roku aplikacji. Trzecie generuje
wykresy w `results/`. Bez `--year` wykresy korzystają z tego samego rocznika
co mapa. Obecnie to oficjalna oferta 2026. Przy porównywaniu roczników
zachowaj kopie PNG, bo nazwy plików są wspólne.

Audyt wymaga pliku `data/raw/2026/minimalna_liczba_punktow_zakwalifikowani_2026.xlsx`.
Mapa i wykresy dla 2026 r. sprawdzają sumę SHA-256 tego raportu. Jeśli go brakuje
lub suma się różni, wypisują ostrzeżenie i korzystają ze starszych progów ze
skoroszytu. Wtedy filtr punktów na mapie dotyczy minimum szkoły. Z potwierdzonym
raportem dotyczy minimum zakwalifikowanych do klasy 20 lipca 2026 r.

Przy odczycie starszej migawki aplikacja i wykresy odtwarzają flagi przedmiotów
z opisów rozszerzeń. W maju kolumna `wos` pomijała pełną nazwę przedmiotu,
a `historia` obejmowała również samą historię sztuki. W ofercie PZO profil
do wykresów powstaje z rozszerzeń lub z nazwy zawodu. Plik źródłowy pozostaje
bez zmian. Eksport z aplikacji zawiera już poprawione pola.

### Przebudowa danych ze źródeł

Pracuj na kopii skoroszytu i lokalnych źródeł. Sprawdź najpierw
`scripts/config/data_sources.yml` i `scripts/config/config.yml`.
Brakujące pliki mogą spowodować próbę pobrania danych z sieci.
Pełna przebudowa zapisuje cały skoroszyt, a wariant z `--year` podmienia
wybrany rok w istniejącym pliku.

```powershell
python scripts/main.py
python scripts/main.py --year 2026
```

## Główne funkcjonalności

### Przetwarzanie danych
*   **Źródła ofert** obejmują archiwalne dane Vulcan 2025 i publiczną ofertę PZO/Omikron 2026.
*   **Parsowanie rankingu Perspektyw:** Ekstrakcja danych z HTML/JS rankingu, z fallbackiem do PDF
*   **Wczytywanie progów punktowych:** Integracja z historycznymi danymi o progach w różnych formatach Excela
*   **Oficjalna oferta 2026:** Wczytywanie publicznej oferty PZO/Omikron, w tym adresów, współrzędnych, kontaktów, opisów szkół i klas, języków, rozszerzeń oraz kryteriów punktowanych
*   **Obliczanie czasów dojazdu:** Precyzyjne geokodowanie i kalkulacja czasu podróży przez Google Maps API
*   **Scoring:** Opcjonalny złożony wskaźnik oceny szkół

### Wizualizacje i analizy
*   **Statyczne wykresy:** Histogramy, wykresy korelacji, analizy rozkładów
*   **Interaktywna mapa:** Mapa z klastrowaniem znaczników, trybem pełnoekranowym, lokalizacją użytkownika i opcjonalną warstwą gęstości
*   **Nawigacja:** Klikalne adresy szkół oraz linki dojazdu z wybranego punktu startowego otwierające trasę w Google Maps

### Interaktywna aplikacja Streamlit
Zaawansowana aplikacja webowa z:
*   **Przewodnikiem** otwieranym przy mapie przyciskiem „Jak korzystać z mapy?”
*   **Rozbudowanym panelem filtrów:** typ szkoły, ranking, nazwy, typy oddziałów, przedmioty rozszerzone, języki obce i progi punktowe
*   **Przyciskiem resetowania** wszystkich filtrów oraz stanu zakładki "Moje dopasowanie"
*   **Czterema zakładkami** „Mapa”, „Porównaj”, „Moje dopasowanie” i „Wizualizacje”.
*   **Zapytaj AI** w zakładce „Porównaj” przygotowuje pytanie z wybranymi klasami do wklejenia w czacie. **Połącz ze swoim AI** pokazuje, jak pozwolić czatowi samodzielnie wyszukać klasy. Zobacz [instrukcję dla rodziców korzystających z ChatGPT i Claude](docs/asystent.md) lub [przekaż instrukcję agentowi na komputerze](docs/polacz-ai.md).
*   **Personalizowanym dopasowaniem (FitScore)** według rankingu, różnicy względem minimum oraz odległości w linii prostej. W lipcowych wynikach 805 klas ma porównywalną punktację. Przy dodatniej wadze punktów grupy bez wyniku lub z innymi zasadami trafiają do sekcji „Warto sprawdzić”. Waga równa zero pozwala porównać wszystkie klasy według pozostałych kryteriów. Brak rankingu przy dodatniej wadze oznacza zero punktów w tej składowej.
*   **Punktem startowym do porównań:** klik na mapie zapamiętuje pinezkę, środek widoku pozwala szybko użyć aktualnego kadru mapy, a adres można zgeokodować przez Google Maps API
*   **Linkami do rzeczywistego dojazdu:** popupy szkół i wyniki dopasowania mogą otworzyć gotową trasę komunikacją miejską z wybranego punktu startowego
*   **Szczegółami oferty 2026:** po wyborze szkoły na mapie aplikacja pokazuje pod mapą panel z ofertą 2026, opisem placówki, klasami 2025 z progami oraz szczegółami wybranej klasy
*   **Licznikami** szkół i klas. Dla oferty 2026 pokazują też liczbę grup z lipcowym wynikiem i bez niego. W roczniku 2025 rozróżniają próg klasy i minimum szkoły.
*   **Eksportem do Excela** generowanym po kliknięciu przycisku. Plik dopasowania zawiera wybrany punkt startowy. Sprawdź arkusz parametrów przed udostępnieniem.
*   **Listą klas i szkół** z rokiem i rodzajem progu pod mapą.
*   **Interaktywnymi wykresami:** histogram progów, analiza dzielnic, korelacje rankingu, współwystępowanie rozszerzeń, wykresy bąbelkowe

## Uwagi
*   **Konfiguracja:** Kluczowe parametry działania znajdują się w `scripts/config/config.yml`
*   **Google Maps API** jest opcjonalne. Klucz w zmiennej środowiskowej `GOOGLE_MAPS_API_KEY` umożliwia wyszukiwanie adresów i pobieranie nowych czasów dojazdu. Odświeżanie czasów z włączonym `pobierz_nowe_czasy` może powodować opłaty. Nie zapisuj klucza ani domowego adresu w repozytorium.
*   Kliknięcie na mapie, wybór środka widoku i link do trasy w Google Maps działają bez klucza. Dopasowanie uwzględnia odległość w linii prostej. Zapisane historyczne czasy podróży nie opisują trasy z punktu zaznaczonego przez użytkownika.

## Wykorzystywane biblioteki

### Analiza danych i obliczenia
* **NumPy** – Podstawowa biblioteka do obliczeń numerycznych, wielowymiarowe tablice i szybkie operacje matematyczne
* **pandas** – Manipulacja i analiza danych tabelarycznych (DataFrame), wczytywanie i przetwarzanie dużych zbiorów danych

### Przetwarzanie plików
* **openpyxl** – Odczyt i zapis arkuszy Excel (.xlsx)
* **pdfplumber** – Ekstrakcja tekstu i tabel z dokumentów PDF
* **PyYAML** – Parsowanie plików konfiguracyjnych YAML

### HTTP, API i web scraping
* **requests** – Synchroniczne zapytania HTTP
* **aiohttp** – Asynchroniczne zapytania HTTP dla lepszej wydajności
* **BeautifulSoup4** – Parsowanie HTML/XML do web scrapingu
* **googlemaps** – Klient Google Maps API (geokodowanie, trasy, odległości)

### Wizualizacja i mapowanie
* **matplotlib** – Podstawowe wykresy 2D
* **seaborn** – Estetyczne wykresy statystyczne (nakładka na matplotlib)
* **folium** – Interaktywne mapy Leaflet
* **streamlit-folium** – Integracja map Folium ze Streamlit

### Aplikacje webowe
* **Streamlit** – Framework do szybkiego tworzenia interaktywnych aplikacji webowych

## Współtworzenie

Chętnie przyjmę sugestie i poprawki. Jeśli masz pomysł na usprawnienie skryptów
lub uzupełnienie dokumentacji, otwórz issue albo wyślij pull request.
Każda forma dzielenia się wiedzą jest mile widziana!
