# Jak zapytać o szkoły i klasy

**Dopiero zaczynasz?** [Zobacz, jak może wyglądać pierwsza rozmowa](#od-czego-zacząć).
**Masz już wybrane klasy?** Skopiuj pytanie z porównywarki.
**Chcesz, żeby czat sam je znalazł?** Przejdź do
[instrukcji połączenia](#połącz-ze-swoim-ai) lub
[przekaż link agentowi na komputerze](#agent-na-komputerze-np-claude-code).

## Od czego zacząć

Po [podłączeniu Licea Warszawa](#połącz-ze-swoim-ai) otwórz nową rozmowę.
Możesz zacząć bez listy szkół i bez punktów. Wystarczy jedno zdanie.

> Użyj Licea Warszawa. Pomóż mi wybrać liceum na podstawie oferty z 2026 r.
> Nie wiem, od czego zacząć.

Oferta 2026 obejmuje 18 dzielnic Warszawy. W archiwum 2025 znajdziesz też
wybrane miejscowości podwarszawskie. Dla szkoły poza Warszawą podaj nazwę
miejscowości, w której szukasz szkoły. Adres domowy nie jest potrzebny.

Czat może najpierw zapytać o zainteresowania i okolicę. Odpowiadaj własnymi
słowami. Jeśli wiesz, czego szukasz, przejdź od razu do konkretów.

> Szukamy liceum na Mokotowie. Matematyka ma być rozszerzona, fizyka nie.
> Ile mamy opcji? Daj mapę.

W ofercie 2026 są **44 grupy w 13 liceach** z takim zestawem filtrów.
[Zobacz je na mapie](https://licea-warszawa.streamlit.app/?rok=2026&szukaj=1&rozszerzenia=matematyka&bez_rozszerzen=fizyka&dzielnica=Mokot%C3%B3w&typ_szkoly=liceum).
Warianty językowe jednego oddziału mogą występować osobno. Jeśli brak fizyki
jest warunkiem wyboru, poproś o odróżnienie [potwierdzonych zasad od samej listy w ofercie](profile-klas.md).

Gdy masz już orientacyjny wynik, w tej samej rozmowie możesz dopisać kolejne zdanie.

> A w ilu z tych grup minimum było w granicach pięciu punktów od 165?
> Pokaż trzy najbliższe i daj link do porównania.

W [wynikach kwalifikacji z 20 lipca 2026 r.](https://edukacja.um.warszawa.pl/-/minimalna-liczba-punktow-1)
porównywalne minima miało 30 z 44 grup. Dla **10 grup w 5 liceach** wyniosły
od 160 do 170 pkt włącznie. [Porównaj trzy najbliższe](https://licea-warszawa.streamlit.app/?rok=2026&klasa=54493&klasa=54490&klasa=54248).
To wyniki przed potwierdzeniem woli przyjęcia. Nie mówią, ile punktów wystarczy
w kolejnym naborze.

**Co zrobić, jeśli lista jest pusta?** Powiedz, co musi zostać. Na przykład
„Zostajemy w Ursusie. Zrezygnuj tylko z rankingu”. Możesz też poprosić czat,
żeby pokazał, jak zmieni się liczba grup po zmianie jednego warunku.

Nie podawaj imienia, adresu domowego i danych ze świadectwa. Dojazd
sprawdź samodzielnie na mapie. Wyszukiwarka nie wylicza czasu podróży w czacie.

## Bez konfiguracji

1. Wybierz rok w [aplikacji](https://licea-warszawa.streamlit.app/). W zakładce **Porównaj** dodaj od jednej do pięciu klas.
2. Otwórz **Zapytaj AI**. Sprawdź treść, skopiuj ją ikoną w rogu i wklej do swojego czatu.
3. Dopisz, na czym Ci zależy, np. „Chcę uczyć się historii i zacząć francuski od podstaw. O co zapytać na dniu otwartym?”

Tekst zawiera publiczne dane klas, datę i źródło wyników oraz link do porównania.
Czat poradzi sobie także wtedy, gdy nie może otworzyć strony. Wystarczy wkleić tekst.
Nie potrzebujesz konta w GitHubie. Aplikacja nie wysyła pytania do żadnego modelu.
Gdy wkleisz treść do czatu, zobaczy ją jego dostawca. Pomiń nazwisko, adres,
PESEL i dokumenty dziecka. W wynikach sprawdź rok, typ oddziału oraz zasady
punktacji. Próg zakwalifikowanych nie gwarantuje przyjęcia.

<img src="obrazy/zapytaj-ai-telefon.png" width="300" alt="Porównanie trzech klas na telefonie. W otwartym oknie Zapytaj AI widać pytanie i ikonę kopiowania." />

## Połącz ze swoim AI

Jeśli chcesz, żeby czat sam wyszukiwał klasy, dodaj **Licea Warszawa** jako
źródło danych. W [aplikacji](https://licea-warszawa.streamlit.app/) otwórz
**Połącz ze swoim AI** nad mapą lub obok tytułu porównania. Znajdziesz tam
adres i przykładowe pytanie z wybranym rokiem. Możesz też zacząć tutaj.

**Adres serwera MCP do skopiowania**

```text
https://licea-warszawa.streamlit.app/~/+/mcp
```

Skopiuj także znaki `~/+/`. Wklej adres w ustawieniach połączenia. Nie musisz
logować się do serwera szkół, mieć konta GitHub ani instalować aplikacji.
Czat sam wybiera jedną z sześciu funkcji odczytujących publiczne dane.
Nie zna Twoich filtrów, zaznaczeń ani punktu na mapie. Wystarczą kryteria
takie jak rok, rozszerzenie i dzielnica. Pomiń dane osobowe dziecka.

### ChatGPT w przeglądarce

1. Otwórz [Plugins](https://chatgpt.com/plugins). Wybierz **+ → Add custom MCP server**.
2. Wpisz nazwę **Licea Warszawa**. W sekcji **Connection → Server URL** wklej adres
   z ramki powyżej. Wybierz **No authentication** (bez logowania).
3. Przeczytaj ostrzeżenie. Jeśli ufasz serwerowi, potwierdź i wybierz
   **Create as a plugin**. Sprawdź listę sześciu funkcji tylko do odczytu.
4. Otwórz utworzoną wtyczkę i kliknij **+**, żeby ją zainstalować. W nowej rozmowie
   wpisz **@**, wybierz **Licea Warszawa** i [zacznij rozmowę](#od-czego-zacząć).

Nie widzisz opcji dodania serwera? Zależy ona od planu i uprawnień.
Na koncie Business może to zrobić właściciel lub administrator.
W aplikacji **ChatGPT na komputerze** sprawdź, czy w nowej rozmowie po wpisaniu
**@** widzisz dodaną wtyczkę. Jeśli jej nie ma, skorzystaj z przeglądarki
lub wklej do aplikacji tekst z **Porównaj → Zapytaj AI**.
[Instrukcja OpenAI](https://developers.openai.com/api/docs/guides/custom-mcp-server)
i [dostęp do własnych serwerów](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt).

<img src="obrazy/polacz-ai-komputer.png" width="760" alt="Instrukcja dla ChatGPT w porównywarce. Dla archiwalnego roku 2025 pytanie próbne również dotyczy 2025 r." />

### Claude w przeglądarce i Claude Desktop

1. Otwórz [Connectors](https://claude.ai/customize/connectors). Wybierz
   **+ Add → Add custom connector**.
2. Wklej pełny adres z ramki i kliknij **Continue**.
3. Sprawdź nazwę połączenia. W polu **Sign-in method** wybierz **No sign-in**
   (bez logowania) i kliknij **Add**.
4. W nowej rozmowie kliknij **+ → Connectors**, włącz dodane połączenie
   i [zacznij rozmowę](#od-czego-zacząć).

Na tym samym koncie połączenie jest dostępne także w Claude Desktop.
W planie Free można mieć jedno własne połączenie. Jeśli jest już zajęte,
możesz skorzystać z **Zapytaj AI** bez usuwania go.
[Instrukcja Anthropic](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp).

<img src="obrazy/polacz-ai-telefon.png" width="300" alt="Instrukcja dla Claude na telefonie. Adres serwera i pytanie o klasy z WOS-em mają osobne przyciski kopiowania." />

### Sprawdź połączenie

Samo powitanie nie wymaga jeszcze sięgnięcia do danych. Żeby sprawdzić
połączenie, w nowej rozmowie z włączonym Licea Warszawa wklej pytanie z okna
**Połącz ze swoim AI → Sprawdź połączenie na przykładzie z WOS-em**.

> Użyj Licea Warszawa. Ile klas z rozszerzonym WOS-em w 2026 r. miało minimum do
> 170 pkt w skali 0–200? Podaj liczbę szkół, źródło, datę i link do porównania
> trzech przykładów.

Sprawdź, czy czat skorzystał z połączenia **Licea Warszawa** i czy
link otwiera trzy klasy z odpowiedniego roku. W próbie z 18 grudnia 2026 r.
otrzymaliśmy **98 grup w 51 szkołach** dla oferty PZO i wyników zakwalifikowanych
z [20 lipca 2026 r.](https://edukacja.um.warszawa.pl/-/minimalna-liczba-punktow-1).
[Zobacz przykładowe porównanie](https://licea-warszawa.streamlit.app/?rok=2026&klasa=53637&klasa=53638&klasa=54433).
Po zmianie roku na 2025 wynik to **82 grupy w 50 szkołach** (oferta Vulcan,
wyniki z lipca 2025 r.). Zakres szkół w obu ofertach się różni. W obu latach
liczymy minima klas na etapie kwalifikacji, przed potwierdzeniem woli przyjęcia.

Jeśli czat nie może nawiązać połączenia, otwórz
[mapę](https://licea-warszawa.streamlit.app/), poczekaj na załadowanie danych
i spróbuj ponownie. Sprawdź końcówkę adresu oraz włączenie połączenia w tej rozmowie.

### Kiedy odświeżyć połączenie?

Po aktualizacji danych poproś o ponowne sprawdzenie oferty. Jeśli brakuje
nowej funkcji, otwórz **Połącz ze swoim AI → Kiedy odświeżyć połączenie?**
i skopiuj pytanie dla wybranego roku. Możesz też zapytać wprost.

> Użyj wyszukaj_klasy z limitem 1. Porównaj katalog_mcp z nazwami narzędzi
> Licea Warszawa i wersją katalogu w ich opisach w tym czacie. Jeśli czegoś
> brakuje, pomóż sprawdzić dostęp. Gdy potwierdzisz starszą wersję katalogu,
> poprowadź mnie krok po kroku. Powiedz, czego nie możesz sprawdzić.

Jeśli czat nie potrafi dopasować klas do punktów, sprawdź najpierw, czy
funkcja **Dopasowanie klas do liczby punktów** jest włączona. Jeżeli jest
dostępna i działa, nie musisz nic zmieniać. Gdy czat potwierdzi, że ma
starszą listę funkcji, odśwież ją w swojej aplikacji.

- **ChatGPT** — w [Plugins](https://chatgpt.com/plugins) wybierz Licea Warszawa
  → **Refresh**, a następnie powtórz próbę w nowej rozmowie.
- **Claude** — w [Connectors](https://claude.ai/customize/connectors) sprawdź,
  czy połączenie jest włączone. Jeśli funkcji nadal brakuje, połącz się ponownie.

Nie każdy czat pokazuje agentowi pełną listę narzędzi i ich opisy. Brak
tej informacji sam w sobie nie oznacza, że trzeba odświeżyć połączenie.

[Zobacz pytanie na komputerze (2026)](obrazy/odswiez-ai-komputer.png) ·
[Zobacz pytanie na telefonie (2025)](obrazy/odswiez-ai-telefon.png)

### Pytania dla rodzica

**Czy fizyka jest obowiązkowa?**

> Użyj Licea Warszawa. Znajdź w ofercie 2026 klasy z rozszerzoną matematyką
> bez fizyki w TOP 50 warszawskich liceów. Podaj pozycję szkoły i rok
> rankingu. Wskaż, gdzie muszę później wybrać przedmioty i co trzeba
> potwierdzić w szkole. Podaj link do mapy z tymi filtrami.

[Otwórz taką mapę](https://licea-warszawa.streamlit.app/?rok=2026&szukaj=1&rozszerzenia=matematyka&bez_rozszerzen=fizyka&ranking_do=50).
W danych z grudnia 2026 r. pasuje **135 grup w 36 szkołach**. Jedna szkoła
może mieć kilka wariantów językowych tej samej klasy. W sześciu grupach
Witkacego wybór następuje w drugiej klasie. Przy klasie wstępnej 0A
Sempołowskiej trzeba sprawdzić późniejszy profil. [Jak czytać rozszerzenia](profile-klas.md).

**Jak daleko jest do lipcowego minimum?**

> Dla tych samych filtrów porównaj przykładowe 165 pkt z wynikami z lipca
> 2026 r. Ile grup miało minimum oddalone o najwyżej 5 pkt? Pokaż trzy
> najbliższe, różnice względem minimum i mediany oraz link do porównania.
> Ile klas pominąłeś i dlaczego?

W zwykłej skali można porównać 118 grup. **46 grup w 23 szkołach** ma minimum
od 160 do 170 pkt włącznie. Dla 17 ze 135 grup trzeba osobno sprawdzić zasady
punktacji. [Zobacz trzy najbliższe przykłady](https://licea-warszawa.streamlit.app/?rok=2026&klasa=54468&klasa=54493&klasa=54400).
Na trzecim miejscu jest remis. Cztery grupy miały minimum 164,85 lub 165,15 pkt,
czyli dokładnie 0,15 pkt od podanego wyniku.
[Porównaj wszystkie cztery](https://licea-warszawa.streamlit.app/?rok=2026&klasa=54400&klasa=53947&klasa=54490&klasa=54268).

W klasie F Dąbrowskiego 165 pkt przy minimum 164,95 pkt daje **+0,05 pkt**.
Mediana wyniosła 168,55 pkt, więc różnica względem niej to **−3,55 pkt**.
To porównanie z wynikami
zakwalifikowanych, przed potwierdzeniem woli przyjęcia. Nie określa szans
w kolejnym naborze. Samą liczbę dostają czat i serwer. Możesz podać
zaokrąglony przykład. Link do porównania zawiera tylko rok i identyfikatory klas.

**Jak sprawdzić klasy dwujęzyczne?**

> Pokaż licea z oddziałami dwujęzycznymi, w których angielski jest pierwszym
> językiem na poziomie dwujęzycznym, a biologia jest rozszerzona. Czy mogę
> porównać ich progi ze 175 punktami ze zwykłej rekrutacji?

W ofercie 2026 [pasuje sześć grup w czterech liceach](https://licea-warszawa.streamlit.app/?rok=2026&szukaj=1&rozszerzenia=biologia&typ_oddzialu=dwuj%C4%99zyczny&typ_szkoly=liceum&pierwszy_jezyk=angielski&poziom_pierwszego=dwuj%C4%99zyczny).
Dla każdej trzeba sprawdzić zasady szkoły. Przykładowo 170,19 pkt w klasie 1B
liceum Schumana i 175 pkt ze zwykłej rekrutacji mogą być liczone inaczej.
Nie da się na tej podstawie wyliczyć zapasu punktów.

**A jeśli interesuje nas Piaseczno?**

> Czy w Piasecznie są licea z rozszerzoną biologią i chemią? Sprawdź ofertę
> 2026 i osobno archiwum 2025. Podaj link do mapy.

Z oferty 2026 nie dowiemy się, które szkoły w Piasecznie prowadziły nabór.
[W archiwum 2025 znajdziesz cztery grupy w trzech liceach](https://licea-warszawa.streamlit.app/?rok=2025&szukaj=1&rozszerzenia=biologia&rozszerzenia=chemia&miejscowosc=Piaseczno&typ_szkoly=liceum).
Dla żadnej z nich nie mamy progu. Na mapie wybierz rok 2025 i skorzystaj
z filtra **Miejscowość szkoły**. [Zobacz przykład na ekranie](obrazy/piaseczno-2025.png).

**Gdzie mam największy wybór?**

> Pogrupuj klasy z rozszerzonym WOS-em w ofercie 2026 według dzielnicy.
> Podaj liczbę szkół, grup i miejsc. Dla każdej dzielnicy podaj medianę
> minimów klas w skali 0–200 oraz liczbę grup, z których ją policzyłeś.

Mediana minimów opisuje typowy próg klasy. Mediana dla jednej klasy
opisuje środkowy wynik zakwalifikowanych do tej klasy.

### Agent na komputerze, np. Claude Code

Jeśli Twój agent potrafi otwierać linki i dodawać połączenia MCP, skopiuj
całe polecenie. [Instrukcję dla agenta](polacz-ai.md) możesz najpierw przeczytać.

```text
Pomóż mi połączyć się z Licea Warszawa. Przed zmianą ustawień zapytaj mnie o zgodę. Skorzystaj z instrukcji i sprawdź połączenie.
https://raw.githubusercontent.com/pszanser/licea-warszawa/main/docs/polacz-ai.md
```

W **Claude Code** sprawdź najpierw `/mcp`. Jeżeli masz już połączenie przez
konto Claude, użyj go. Gdy wolisz dodać je ręcznie we wszystkich swoich projektach
na tym komputerze, uruchom w terminalu poniższe polecenia.

```text
claude mcp add --transport http --scope user licea-warszawa https://licea-warszawa.streamlit.app/~/+/mcp
claude mcp get licea-warszawa
```

Po wyświetleniu `Connected` sprawdź połączenie w nowej rozmowie.
Ten lokalny wpis można usunąć poleceniem `claude mcp remove --scope user licea-warszawa`.
[Dokumentacja Claude Code](https://code.claude.com/docs/en/mcp).

## Jak to działa technicznie

```text
Przeglądarka rodzica ── GET / i WebSocket ──┐
                                           ├── Streamlit, jeden proces i port ── pliki XLSX
Klient MCP ──────────── POST /mcp ─────────┘
```

GitHub dostarcza wersjonowane pliki przy wdrożeniu. [Streamlit `st.App`](https://docs.streamlit.io/develop/concepts/architecture/asgi-and-fastapi)
obsługuje mapę oraz trasę `/mcp` z [oficjalnego SDK MCP](https://py.sdk.modelcontextprotocol.io/run/asgi/).
Podczas startu serwera uruchamia się obsługa protokołu. Żądania MCP są bezstanowe.
Model pracuje po stronie wybranego asystenta. Nie trzeba uruchamiać modelu, bazy
danych ani drugiego serwera sieciowego na potrzeby aplikacji.

1. Klient nawiązuje połączenie przez Streamable HTTP i odczytuje opis funkcji
   (`initialize`, `tools/list`).
2. Po wybraniu funkcji wysyła do `tools/call` jej nazwę i argumenty. Przykładowe
   argumenty funkcji `wyszukaj_klasy` wyglądają tak.

   ```json
   {
     "rok": 2026,
     "filtry": {"rozszerzenia": ["wos"], "minimum_do": 170},
     "limit": 3
   }
   ```

3. Python czyta te same pliki co mapa i korzysta z jej filtrów oraz identyfikatorów.
   Pierwszy odczyt ładuje rocznik do pamięci. Zmiana pliku odświeża pamięć.
   Dla powyższych kryteriów w wersji z grudnia 2026 r. pasuje 98 grup w 51 szkołach.
   Pierwsza strona zawiera trzy grupy. Parametr `pomin` pozwala przejść do następnej strony.
4. Klient może przekazać identyfikatory do `porownaj_klasy`. Wynikiem jest m.in.
   [link otwierający trzy klasy z pierwszej strony](https://licea-warszawa.streamlit.app/?rok=2026&klasa=53637&klasa=53638&klasa=54433).
   Link zawiera tylko rok i identyfikatory klas. Nie przenosi sesji ani filtrów.

| Funkcja | Wynik |
|---|---|
| `wyszukaj_klasy` | Klasy, rankingi, reguły wyboru i link do wszystkich wyników. Do 20 klas na stronę, w formacie `compact` do 200. |
| `znajdz_szkoly` | Szkoły z liczbą pasujących klas, adresem szkoły i rokiem rankingu Perspektyw. |
| `porownaj_klasy` | Szczegóły 1–5 klas z jednego rocznika, w podanej kolejności, z linkiem. |
| `sprawdz_progi` | Wynik klasy i osobno starsze odniesienia. W 2026 r. także mediana i maksimum, gdy dostępne. |
| `analizuj_rekrutacje` | Liczby klas, szkół i miejsc, braki, kwartyle oraz zakres minimów w skali 0–200. Można pytać od razu o grupy. |
| `dopasuj_klasy` | Odległość od minimum oraz mediany dla przykładowej liczby punktów. Podsumowanie grup poniżej, w granicach i powyżej marginesu. |

[Przykłady wywołań, formaty i znaczenie pól](mcp.md)

W obu rocznikach filtr punktowy dotyczy **minimum klasy w roku oferty**.
W 2025 r. mapa ma również osobny filtr minimum szkoły. W MCP do zwykłej skali
zaliczamy grupy typu O z wynikiem z 2025 r. od 0 do 200. W 2026 r. wymagamy
zgodnego typu ogólnodostępnego w ofercie i raporcie miasta. Roczniki Vulcan i PZO
różnią się zakresem szkół. Statystyki obejmują ofertę, więc trzy pozycje miasta
bez dopasowania do PZO pozostają w widoku **Wyniki miasta**.

Narzędzia nie odczytują sesji rodzica, nie przeliczają dojazdu i nie przyjmują
plików, poleceń, ścieżek ani adresu domowego. Nie udostępniają surowych opisów HTML.
Eksperymentalne [Agent API Streamlit](https://docs.streamlit.io/develop/concepts/ai-agents/agent-access)
sterujące widżetami pozostaje wyłączone. Własne narzędzia działają niezależnie od tej opcji.

### Jak wydawać kolejne wersje MCP

Numer `WERSJA_MCP` z `scripts/asystent/katalog.py` trafia do `serverInfo.version`
w wyniku `initialize` i do pola `wersja_serwera` w odpowiedziach, także przy
obsłużonych błędach parametrów. Daty danych pozostają w `oferta`
i `raport_miasta`. Zmiana samych danych nie wymaga zmiany wersji serwera.

- PATCH (1.0.1) obejmuje poprawkę implementacji bez zmiany definicji.
- MINOR (1.1.0) obejmuje zgodne rozszerzenia, nowe roczniki w schemacie
  i aktualizacje instrukcji lub opisów wymagające odświeżenia.
- MAJOR (2.0.0) oznacza zmianę niezgodną. Przed nią zaplanuj migrację klientów.

Katalog używa dwóch pierwszych części wersji. Agent porównuje znacznik
`[Katalog 1.0]` z opisów widocznych w czacie z polem `katalog_mcp.wersja`
i listą `katalog_mcp.narzedzia` z nowego wywołania. Serwer nie widzi pamięci
klienta i nie wymusza jej aktualizacji. Zgodność listy i znacznika nie dowodzi,
że klient udostępnia każdy parametr.

Test w `tests/test_wersja_mcp.py` porównuje skróty instrukcji i definicji
z `tools/list` (w tym schematów i adnotacji), po jednym na narzędzie.
Po przejrzeniu zmian i dobraniu wersji uruchom `python -m tests.test_wersja_mcp`
z katalogu repozytorium i dołącz zaktualizowany `tests/metadane_mcp.json`.
Generator dopisuje wzorzec pod kluczem X.Y i odmawia nadpisania istniejących
definicji. Przy zmianie katalogu zwiększ MINOR lub MAJOR. Przy samej zmianie
PATCH wzorzec pozostaje bez zmian. W historii zmian podaj, czy warto
odświeżyć połączenie.

## Uruchomienie lokalne i weryfikacja

W katalogu projektu, po instalacji `requirements.txt`, uruchom jedno polecenie.
Do prób używaj środowiska bez `GOOGLE_MAPS_API_KEY`.

```powershell
python -m streamlit run scripts/visualization/streamlit_mapa_licea.py --server.address=127.0.0.1 --server.headless=true --server.port=8501
```

Mapa jest dostępna pod `http://127.0.0.1:8501/`. W lokalnym kliencie MCP wybierz
transport Streamable HTTP, adres `http://127.0.0.1:8501/mcp` i brak uwierzytelniania.
Sprawdź, czy widzisz sześć funkcji. Otwarcie samego adresu MCP w przeglądarce
nie sprawdza działania protokołu.

Poniższy przykład jest jednorazową próbą w Pythonie, bez konta AI i bez zewnętrznych
usług. Klient łączy się z działającą już mapą i po odebraniu odpowiedzi kończy pracę.

```python
import asyncio

from mcp import Client


async def sprawdz():
    async with Client("http://127.0.0.1:8501/mcp") as klient:
        print([t.name for t in (await klient.list_tools()).tools])
        odpowiedz = await klient.call_tool(
            "wyszukaj_klasy",
            {"rok": 2026, "filtry": {"rozszerzenia": ["wos"], "minimum_do": 170}, "limit": 3},
        )
        if odpowiedz.is_error:
            raise RuntimeError(odpowiedz.content[0].text)
        dane = odpowiedz.structured_content
        print(dane["liczba_klas"], dane["liczba_szkol"])
        klasy = [k["id_klasy"] for k in dane["klasy"]]
        wynik = await klient.call_tool("porownaj_klasy", {"rok": 2026, "klasy": klasy})
        if wynik.is_error:
            raise RuntimeError(wynik.content[0].text)
        print(wynik.structured_content["porownanie"])


asyncio.run(sprawdz())
```

Na Streamlit Community Cloud przed trasą `/mcp` dochodzi prefiks `/~/+`.
W próbie z 18 grudnia 2026 r. na poprzedniej wersji serwera klient bez logowania
ani ciasteczek przeglądarki odczytał pięć narzędzi, wyszukał klasy i otrzymał linki
do porównań obu roczników. Wersję z sześcioma funkcjami sprawdzono lokalnie
przez Streamable HTTP. Po publikacji powtórz próbę na publicznym adresie.
Sam publiczny adres kończący się na `.app/mcp` przekierował do logowania.
Sprawdzono także status `Connected` w tymczasowym profilu Claude Code.
To próba działającego serwera. Dostęp po uśpieniu aplikacji i połączenia
w konkretnych kontach ChatGPT oraz Claude wymagają osobnego sprawdzenia.
