# Jak zapytać o szkoły i klasy

## Bez konfiguracji

1. Wybierz rok w aplikacji. W zakładce **Porównaj** dodaj od jednej do pięciu klas.
2. Otwórz **Zapytaj AI**. Sprawdź treść, skopiuj ją ikoną w rogu i wklej do swojego czatu.
3. Dopisz, na czym Ci zależy, np. „Chcę uczyć się historii i zacząć francuski od podstaw. O co zapytać na dniu otwartym?”

Tekst zawiera publiczne dane klas, datę i źródło wyników oraz link do porównania.
Czat poradzi sobie także wtedy, gdy nie może otworzyć strony. Wystarczy wkleić tekst.
Nie potrzebujesz konta w GitHubie. Aplikacja nie wysyła pytania do żadnego modelu.
Gdy wkleisz treść do czatu, zobaczy ją jego dostawca. Pomiń nazwisko, adres,
PESEL i dokumenty dziecka. W wynikach sprawdź rok, typ oddziału oraz zasady
punktacji. Próg zakwalifikowanych nie gwarantuje przyjęcia.

<img src="obrazy/zapytaj-ai-telefon.png" width="300" alt="Porównanie trzech klas na telefonie. W otwartym oknie Zapytaj AI widać pytanie i ikonę kopiowania." />

## Gdy czat obsługuje MCP

MCP pozwala asystentowi samodzielnie wyszukać klasy, zanim zdecydujesz, co porównać.
Po jednorazowym dodaniu adresu serwera w kliencie MCP możesz napisać np.

> Znajdź w ofercie 2026 klasy z WOS-em, w których lipcowe minimum nie przekroczyło
> 170 pkt w zwykłej skali. Pokaż trzy przykłady ze Śródmieścia. Porównaj języki
> i rozszerzenia. Podaj źródło, datę i jeden link do wybranych klas.

**Stan wdrożenia** — potwierdzone lokalnie. Poniższe adresy lokalne działają na komputerze,
na którym uruchomiono aplikację. Zdalny czat potrzebuje dostępnego z internetu adresu HTTPS.
Nie podawaj mu `localhost`, linku do repozytorium ani linku do widoku mapy jako serwera MCP.
Publiczny adres MCP wymaga osobnego sprawdzenia po wdrożeniu.

Po ogłoszeniu adresu HTTPS dodaj go tylko wtedy, gdy Twoje konto obsługuje
własne połączenia. Wybierz nazwę „Licea Warszawa” i połączenie bez logowania.

- W [ChatGPT w przeglądarce](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)
  otwórz **Plugins → + → Add custom MCP server**. Wklej adres w sekcji **Connection**
  i sprawdź listę funkcji oraz uprawnienia przed zatwierdzeniem.
- W [Claude](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp)
  otwórz **Connectors → + Add → Add custom connector**. Podaj pełny adres z końcówką
  ścieżki. Jako metodę logowania wybierz **No sign-in**.

Jeśli tych opcji nie ma w Twoim planie albo administrator je wyłączył, możesz
skorzystać z **Zapytaj AI**. Wklejenie pytania nie dodaje stałego połączenia.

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
   Dla powyższych kryteriów w wersji z grudnia 2026 r. pasuje 98 klas w 51 szkołach.
   Pierwsza strona zawiera trzy klasy. Parametr `pomin` pozwala przejść do następnej strony.
4. Klient może przekazać identyfikatory do `porownaj_klasy`. Wynikiem jest m.in.
   [link otwierający trzy przykładowe klasy z WOS-em](https://licea-warszawa.streamlit.app/?rok=2026&klasa=53971&klasa=54277&klasa=53727).
   Link zawiera tylko rok i identyfikatory klas. Nie przenosi sesji ani filtrów.

| Funkcja | Wynik |
|---|---|
| `wyszukaj_klasy` | Klasy z wybranymi rozszerzeniami, językami, szkołą lub zakresem punktów. Od 1 do 20 na stronę. |
| `znajdz_szkoly` | Szkoły z liczbą pasujących klas, adresem szkoły i rokiem rankingu Perspektyw. |
| `porownaj_klasy` | Szczegóły 1–5 klas z jednego rocznika, w podanej kolejności, z linkiem. |
| `sprawdz_progi` | Wynik klasy i osobno starsze odniesienia. W 2026 r. także mediana i maksimum, gdy dostępne. |
| `analizuj_rekrutacje` | Liczebność próby, braki, odrębne zasady i mediana minimów klas w skali 0–200. |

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

## Uruchomienie lokalne i weryfikacja

W katalogu projektu, po instalacji `requirements.txt`, uruchom jedno polecenie.
Do prób używaj środowiska bez `GOOGLE_MAPS_API_KEY`.

```powershell
python -m streamlit run scripts/visualization/streamlit_mapa_licea.py --server.address=127.0.0.1 --server.headless=true --server.port=8501
```

Mapa jest dostępna pod `http://127.0.0.1:8501/`. W lokalnym kliencie MCP wybierz
transport Streamable HTTP, adres `http://127.0.0.1:8501/mcp` i brak uwierzytelniania.
Sprawdź, czy widzisz pięć funkcji. Otwarcie samego adresu MCP w przeglądarce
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

Przed udostępnieniem adresu rodzicom trzeba sprawdzić, czy hosting przepuszcza
anonimowe wywołania klienta bez ciasteczek i po uśpieniu aplikacji. Community Cloud
może pośredniczyć przez [ścieżkę `/~/+/`](https://github.com/streamlit/streamlit/blob/develop/specs/2026-08-28-agent-app-interface/product-spec.md).
Sam kod HTTP 200 na stronie głównej nie wystarcza. Potrzebne są prawidłowe odpowiedzi
MCP na inicjalizację, listę narzędzi i wyszukiwanie oraz działający link do porównania.
Jeżeli hosting wymaga interaktywnego logowania, pozostaje ścieżka **Zapytaj AI**.
