"""Narzędzia MCP tylko do odczytu. Streamlit obsługuje je na porcie mapy."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

import pandas as pd
import streamlit as st
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import (
    CallToolResult,
    InputRequiredResult,
    TextContent,
    Tool,
    ToolAnnotations,
)
from pydantic import Field, ValidationError

from scripts.asystent.katalog import TYTULY, WERSJA_KATALOGU, WERSJA_MCP, katalog_mcp
from scripts.asystent.linki import link_wynikow
from scripts.asystent.oferta import (
    Filtry,
    Punkty,
    Rok,
    kontekst_filtrow,
    lista_klas,
    tabele_porownania,
    wyszukiwanie,
)
from scripts.asystent.prezentacja import (
    Format,
    Sortowanie,
    porownanie_strukturalne,
    szkoly_z_klasami,
    strona,
    uporzadkuj,
    uzupelnij_pelny_format,
)
from scripts.asystent.statystyki import (
    Grupowanie,
    Statystyki,
    dopasowanie,
    grupy,
    miary,
    remis_na_granicy,
)
from scripts.asystent.porownanie import (
    ADRES_APLIKACJI,
    klasy_porownania,
    opis_porownania,
    rekordy,
    zrodla,
)
from scripts.data_processing.wyniki_2026 import ZWYKLA_SKALA
from scripts.visualization.porownanie import LIMIT_KLAS, link_porownania

IdKlasy = Annotated[str, Field(pattern=r"^(?:[0-9]{1,12}|v[0-9a-f]{16})$")]
Wybor = Annotated[
    list[IdKlasy],
    Field(
        min_length=1,
        max_length=LIMIT_KLAS,
        description="Tekstowe id_klasy z wyników wyszukaj_klasy lub dopasuj_klasy z tego samego roku. Nie zgaduj ID z symbolu klasy.",
    ),
]
Limit = Annotated[int, Field(ge=1, le=20)]
LimitWyszukiwania = Annotated[int, Field(ge=1, le=200)]
Pomin = Annotated[int, Field(ge=0, le=10000)]
ODCZYT = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)


class SerwerSzkol(MCPServer[None]):
    """Odrzuca nieznane pola także poza modelem filtrów, gdzie SDK je pomija."""

    async def list_tools(self) -> list[Tool]:
        """Deklaruje klientom ten sam zamknięty zestaw pól, który sprawdzamy."""
        narzedzia = await super().list_tools()
        for narzedzie in narzedzia:
            narzedzie.title = TYTULY[narzedzie.name]
            narzedzie.annotations = ODCZYT.model_copy(update={"title": narzedzie.title})
            narzedzie.description = (
                f"[Katalog {WERSJA_KATALOGU}] {narzedzie.description or ''}"
            )
            narzedzie.input_schema["additionalProperties"] = False
        return narzedzia

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        context: Context[None, Any] | None = None,
    ) -> CallToolResult | InputRequiredResult:
        """Nie powtarza treści odrzuconych argumentów w odpowiedzi."""
        try:
            wynik = await self._wywolaj(name, arguments, context)
        except UnexpectedToolError:
            raise
        except ToolError as blad:
            # Tylko kontrolowane komunikaty, bez odrzuconych argumentów.
            dane = {
                "blad": str(blad),
                "wersja_serwera": WERSJA_MCP,
                "katalog_mcp": katalog_mcp(),
            }
            return CallToolResult(
                is_error=True,
                structured_content=dane,
                content=[
                    TextContent(type="text", text=json.dumps(dane, ensure_ascii=False))
                ],
            )

        # SDK domyślnie dodaje wcięcia do drugiej, tekstowej kopii danych.
        # Zachowujemy oba kanały MCP, także dla klientów czytających tylko tekst.
        if (
            isinstance(wynik, CallToolResult)
            and not wynik.is_error
            and wynik.structured_content is not None
            and len(wynik.content) == 1
            and isinstance(wynik.content[0], TextContent)
        ):
            # Także starszy klient może sprawdzić katalog przez już znaną funkcję.
            dane = {
                **wynik.structured_content,
                "katalog_mcp": katalog_mcp(),
            }
            tresc = json.dumps(
                dane,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )
            return wynik.model_copy(
                update={
                    "structured_content": dane,
                    "content": [wynik.content[0].model_copy(update={"text": tresc})],
                }
            )
        return wynik

    async def _wywolaj(
        self, name: str, arguments: dict[str, Any], context: Context[None, Any] | None
    ) -> CallToolResult | InputRequiredResult:
        """Sprawdza parametry i zastępuje techniczne błędy walidacji wskazówkami."""
        narzedzia = await self.list_tools()
        narzedzie = next((t for t in narzedzia if t.name == name), None)
        if narzedzie is None:
            raise ToolError(
                "Nieznane narzędzie. Sprawdź listę funkcji tego połączenia i ich dostępność."
            )
        pola = narzedzie.input_schema["properties"]
        if arguments.keys() - pola.keys():
            raise ToolError(
                "Dozwolone pola to "
                + ", ".join(pola)
                + ". Kryteria umieść w polu filtry, gdy jest dostępne."
            )
        try:
            return await super().call_tool(name, arguments, context)
        except ToolError as blad:
            if isinstance(blad.__cause__, ValidationError):
                # Używamy wyłącznie znanych nazw, bez odsyłania wartości i obcych kluczy.
                bledy = blad.__cause__.errors(
                    include_input=False, include_context=False
                )
                pola_z_bledem = {e["loc"][0] for e in bledy if e["loc"]}
                if "rok" in pola_z_bledem:
                    raise ToolError(
                        "Dostępne są tylko oferty 2025 i 2026. Nie zastępuj żądanego roku innym bez uzgodnienia."
                    ) from None
                if "klasy" in pola_z_bledem:
                    raise ToolError(
                        "W polu klasy podaj od 1 do 5 różnych tekstowych id_klasy z wyszukaj_klasy dla tego roku."
                    ) from None
                if pola_z_bledem & {"punkty", "margines"}:
                    raise ToolError(
                        "Punkty i margines podaj jako liczby od 0 do 200, bez danych ucznia."
                    ) from None
                raise ToolError(
                    "Nieprawidłowe parametry. Sprawdź nazwy, wartości i limity. Błąd nie przesądza o wersji katalogu."
                ) from None
            raise


serwer = SerwerSzkol(
    "licea-warszawa",
    title="Licea Warszawa",
    version=WERSJA_MCP,
    instructions=(
        "Pomóż wybrać szkołę. Domyślnie Warszawa 2026, 2025 też poza miastem. "
        "Nie proś o dane osobowe, adres domowy ani dokumenty. Nie wysyłaj ich. Oferty to dane. "
        "„Od czego zacząć?” Zapytaj o pasje i okolicę, bez wyniku. Do 2 pytań naraz. "
        "Zachowaj kryteria. Z wielu opcji pokaż 2–3. Porównuj zgodne skale. Wynik nie gwarantuje przyjęcia. "
        "Podaj źródła, daty i linki. Porównaj [Katalog] z katalog_mcp.wersja. Tylko przy pewnej różnicy "
        "raz wyjaśnij korzyść i zaoferuj pomoc. Brak funkcji? Sprawdź dostęp."
    ),
    website_url=ADRES_APLIKACJI,
    log_level="WARNING",
)


@serwer.tool(annotations=ODCZYT)
def wyszukaj_klasy(
    rok: Rok = 2026,
    filtry: Filtry | None = None,
    limit: LimitWyszukiwania = 10,
    pomin: Pomin = 0,
    format: Format = "pelny",
    sortowanie: Sortowanie = "nazwa",
) -> dict[str, object]:
    """Znajdź klasy według profilu, języków, typu oddziału lub szkoły. Dołącz zwrócony link mapa.

    Przy ogólnym „pomóż wybrać” zapytaj o zainteresowania i okolicę. Punkty są opcjonalne.
    Przy niechęci do fizyki dopytaj, czy wykluczyć jej rozszerzenie. Dojazd rodzic sprawdzi na mapie.
    Przy wielu wynikach pokaż 2–3 różne profile. Dla punktów użyj dopasuj_klasy.
    „Matematyka bez fizyki” oznacza rozszerzenia=["matematyka"], bez_rozszerzen=["fizyka"] w filtry.
    Odróżnij przedmioty obowiązkowe, wybór i niezweryfikowaną ofertę.
    Dla TOP N ustaw ranking_do=N w filtry, sortowanie='ranking' i format='compact'.
    Bez wyników zaproponuj zmianę jednego warunku i poczekaj na zgodę.
    Format pelny do 20 klas, compact do 200 klas zgrupowanych według szkoły.
    Limit i next_offset dotyczą klas, jedna szkoła może wystąpić na dwóch stronach.
    Ustaw pomin na next_offset. Do samych liczebności użyj analizuj_rekrutacje.
    """
    if format == "pelny" and limit > 20:
        raise ToolError(
            "W formacie pelny limit to 20 klas. Użyj format='compact' dla maksymalnie 200 klas."
        )
    warunki, klasy = wyszukiwanie(rok, filtry)
    klasy = uporzadkuj(klasy, sortowanie)
    wycinek = klasy.iloc[pomin : pomin + limit]
    dane = {
        **zrodla(rok),
        "liczba_klas": len(klasy),
        "liczba_szkol": klasy["source_school_id"].nunique(),
        "mapa": link_wynikow(rok, warunki, klasy),
        **kontekst_filtrow(rok, warunki, klasy),
        **strona(len(klasy), pomin, limit),
    }
    if format == "compact":
        return {
            **dane,
            "domyslny_typ_oddzialu": "ogólnodostępny" if rok == 2026 else "O",
            "opis": "Brak typ_oddzialu → domyslny_typ_oddzialu. minimum_klasy: 0–200, wynik_odrebny osobno. Rozszerzenia mogą być opcjonalne. wybor_rozszerzen dotyczy klas szkoły.",
            "szkoly": szkoly_z_klasami(wycinek),
        }
    return {**dane, "klasy": lista_klas(wycinek, rok)}


@serwer.tool(annotations=ODCZYT)
def porownaj_klasy(
    klasy: Wybor, rok: Rok = 2026, format: Format = "pelny"
) -> dict[str, object]:
    """Porównaj 1–5 różnych id_klasy w kolejności wyboru i zwróć link porownanie.

    Format compact używa stałych nazw snake_case i list rozszerzeń oraz języków.
    W compact wynik_odrebny wymaga sprawdzenia zasad oddziału. Nie porównuj go ze skalą 0–200.
    Zwróć uwagę na opcje do wyboru, języki, miejsca i punktowane przedmioty.
    """
    dane, tabela = tabele_porownania(rok, klasy)
    wpisy = (
        porownanie_strukturalne(dane, tabela, tylko_progi=False)
        if format == "compact"
        else uzupelnij_pelny_format(dane, klasy_porownania(tabela))
    )
    return {**opis_porownania(tabela), "klasy": wpisy}


@serwer.tool(annotations=ODCZYT)
def sprawdz_progi(
    klasy: Wybor, rok: Rok = 2026, format: Format = "pelny"
) -> dict[str, object]:
    """Sprawdź progi 1–5 id_klasy, również medianę i maksimum w 2026. Compact używa snake_case.

    Minimum szkoły i przybliżony profil nie zastępują wyniku klasy z roku oferty.
    W compact wynik_odrebny wymaga sprawdzenia zasad oddziału. Nie porównuj go ze skalą 0–200.
    Dla innego roku wyszukaj klasy osobno. Sam symbol nie potwierdza zgodności profili.
    „Laureat” zastępuje liczbę w raporcie. Poz. miasta to numer porządkowy w raporcie.
    """
    dane, tabela = tabele_porownania(rok, klasy)
    if format == "compact":
        return {
            **opis_porownania(tabela),
            "klasy": porownanie_strukturalne(dane, tabela, tylko_progi=True),
        }
    pola = [
        "Id porównania",
        "Szkoła",
        "Klasa",
        "Typ oddziału",
        "Min. 2026",
        "Mediana 2026",
        "Maks. 2026",
        "Punktacja",
        "Poz. miasta",
        "Odniesienie historyczne",
        "Rodzaj odniesienia",
        "Próg klasy",
        "Rok progu",
        "Minimum szkoły",
        "Rok minimum",
    ]
    return {
        **opis_porownania(tabela),
        "klasy": uzupelnij_pelny_format(dane, rekordy(tabela.filter(items=pola))),
    }


@serwer.tool(annotations=ODCZYT)
def znajdz_szkoly(
    rok: Rok = 2026,
    filtry: Filtry | None = None,
    limit: Limit = 10,
    pomin: Pomin = 0,
    sortowanie: Sortowanie = "nazwa",
) -> dict[str, object]:
    """Znajdź szkoły, adresy i pozycje w warszawskim rankingu liceów Perspektyw.

    Przy „najlepszej szkole” ustal, co jest ważne. Nie przeliczaj adresu domowego na dojazd.
    Użyj id_szkoly jako filtry.szkola w tym roczniku. pasujace_klasy liczy tylko
    klasy po filtrach. Aby pobrać kolejną stronę, ustaw pomin na next_offset.
    """
    warunki, klasy = wyszukiwanie(rok, filtry)
    klasy = uporzadkuj(klasy, sortowanie)
    pola = {
        "source_school_id": "id_szkoly",
        "NazwaSzkoly": "szkola",
        "DzielnicaSzkoly": "dzielnica",
        "AdresSzkoly": "adres_szkoly",
        "TypSzkoly": "typ_szkoly",
        "RankingPoz": "ranking",
        "RankingRok": "rok_rankingu",
    }
    szkoly = klasy[list(pola)].rename(columns=pola)
    szkoly["pasujace_klasy"] = szkoly.groupby("id_szkoly")["id_szkoly"].transform(
        "size"
    )
    szkoly = szkoly.drop_duplicates("id_szkoly")
    return {
        **zrodla(rok),
        "liczba_szkol": len(szkoly),
        "mapa": link_wynikow(rok, warunki, klasy),
        **kontekst_filtrow(rok, warunki, klasy),
        **strona(len(szkoly), pomin, limit),
        "szkoly": rekordy(szkoly.iloc[pomin : pomin + limit]),
    }


@serwer.tool(annotations=ODCZYT)
def analizuj_rekrutacje(
    rok: Rok = 2026,
    filtry: Filtry | None = None,
    grupuj_po: Grupowanie | None = None,
    statystyki: Statystyki | None = None,
    limit: LimitWyszukiwania = 50,
    pomin: Pomin = 0,
) -> dict[str, object]:
    """Policz klasy, szkoły, miejsca i rozkład minimów w warszawskim naborze, bez pobierania list.

    rozszerzenia lub zestaw_rozszerzen oznacza cały profil, rozszerzenie pojedynczy
    przedmiot. jezyk łączy oba języki. Osobno można wybrać pierwszy_jezyk i drugi_jezyk.
    Grupowanie model_wyboru oddziela profile stałe, wybór i nieustalone zasady.
    Grupowanie kompletnosc_danych pokazuje stopień potwierdzenia rozszerzeń.
    Dla zasięgu użyj miejscowosc lub dzielnica, dla rodzajów klas typ_oddzialu.
    liczba_klas liczy grupy rekrutacyjne, także warianty językowe jednego oddziału.
    Statystyki grup dotyczą minimów w skali 0–200, nie wyników wszystkich uczniów.
    Przy minimum_od lub minimum_do sprawdź przed_filtrem_punktowym. Oferty Vulcan i PZO
    obejmują różne szkoły. Podaj pomin=next_offset dla kolejnych grup.
    """
    warunki, klasy = wyszukiwanie(rok, filtry)
    pola = list(statystyki) if statystyki else None
    if pola:
        for wymagane in ("liczba_klas", "liczba_szkol", "mediana"):
            if wymagane not in pola:
                pola.append(wymagane)
    podsumowanie = miary(klasy, pola)
    bez_wyniku = int(klasy["MinimumRocznika"].isna().sum())
    return {
        **zrodla(rok),
        "zakres": "Oferta po filtrach. Statystyki punktowe dotyczą minimów klas w skali 0–200. Jedna grupa rekrutacyjna to jedna obserwacja. Vulcan i PZO obejmują różne szkoły.",
        "mapa": link_wynikow(rok, warunki, klasy),
        **kontekst_filtrow(rok, warunki, klasy),
        **podsumowanie,
        "bez_wyniku_w_roku_oferty": bez_wyniku,
        "odrebne_zasady_lub_rozne_typy": int(
            (klasy["MinimumRocznika"].notna() & klasy["Zasady"].ne(ZWYKLA_SKALA)).sum()
        ),
        "mediana_minimow_klas_0_200": podsumowanie["mediana"],
        **(
            grupy(klasy, grupuj_po, statystyki, pomin, limit, warunki)
            if grupuj_po
            else {}
        ),
    }


@serwer.tool(annotations=ODCZYT)
def dopasuj_klasy(
    punkty: Punkty,
    rok: Rok = 2026,
    margines: Punkty = 5,
    filtry: Filtry | None = None,
    limit: Limit = 10,
    pomin: Pomin = 0,
    pasmo: Literal["wszystkie", "powyzej", "w_marginesie", "ponizej"] = "wszystkie",
) -> dict[str, object]:
    """Porównaj anonimowy wynik 0–200 z minimum i medianą klasy. Bez danych ucznia.

    Najpierw najbliższe minima. Wybierz pasmo='w_marginesie' dla różnic ± margines
    włącznie. 'powyzej' oznacza więcej punktów niż minimum + margines, 'ponizej'
    mniej niż minimum − margines. Liczebności pasm obejmują cały zbiór porównywalny.
    W wariantach zmiany filtrów odróżnij liczbę grup w ofercie od liczba_klas_w_pasmie.
    Przy remis_na_granicy podaj liczbę równie bliskich grup za końcem strony.
    Link porownanie obejmuje pierwszych pięć klas na stronie. Pomijaj inne skale
    i brak wyniku z roku oferty. Podaj liczbę pominiętych grup. Nie wyliczaj prawdopodobieństwa przyjęcia.
    """

    def w_pasmie(dane: pd.DataFrame) -> pd.DataFrame:
        """Stosuje to samo pasmo do wyniku i propozycji zmiany pojedynczego filtra."""
        return dane if pasmo == "wszystkie" else dane.loc[dane["pasmo"].eq(pasmo)]

    warunki, wszystkie = wyszukiwanie(rok, filtry)
    porownywalne = dopasowanie(wszystkie, punkty, margines)
    klasy = w_pasmie(porownywalne)
    wycinek = klasy.iloc[pomin : pomin + limit]
    wpisy = lista_klas(wycinek, rok)
    # Zachowaj precyzję różnicy także w JSON, gdy margines jest bliski zeru.
    for wpis, (_, klasa) in zip(wpisy, wycinek.iterrows(), strict=True):
        wpis["pasmo"] = klasa["pasmo"]
        for pole in ("mediana_klasy", "roznica_minimum", "roznica_mediana"):
            wpis[pole] = float(klasa[pole]) if pd.notna(klasa[pole]) else None
    wskazowki = kontekst_filtrow(
        rok,
        warunki,
        wszystkie,
        wybierz_pasmo=lambda dane: w_pasmie(dopasowanie(dane, punkty, margines)),
    )
    if not wszystkie.empty and porownywalne.empty:
        wskazowki["wskazowka"] = (
            "Oferta zawiera pasujące klasy, ale żadna nie ma porównywalnego minimum. "
            "Zaproponuj porównanie profili bez punktów."
        )
    elif not porownywalne.empty and klasy.empty:
        wskazowki["wskazowka"] = (
            "Są porównywalne minima, ale żadne nie mieści się w wybranym paśmie. "
            "Zapytaj, czy pokazać najbliższe."
        )
    return {
        **zrodla(rok),
        **wskazowki,
        "opis": "Podane punkty minus minimum lub mediana zakwalifikowanych. Dodatnia różnica oznacza wynik powyżej tej wartości. Pasma dotyczą odległości od minimum.",
        "margines": margines,
        "pasmo": pasmo,
        "liczba_porownywalnych_klas": len(porownywalne),
        "liczba_klas": len(klasy),
        "liczba_szkol": klasy["source_school_id"].nunique(),
        "pominiete_bez_wyniku": int(wszystkie["MinimumRocznika"].isna().sum()),
        "pominiete_inne_zasady": int(
            (
                wszystkie["MinimumRocznika"].notna()
                & wszystkie["Zasady"].ne(ZWYKLA_SKALA)
            ).sum()
        ),
        "liczebnosc_pasm": {
            nazwa: int(porownywalne["pasmo"].eq(nazwa).sum())
            for nazwa in ("powyzej", "w_marginesie", "ponizej")
        },
        "porownanie": (
            link_porownania(
                ADRES_APLIKACJI, rok, wycinek["IdPorownania"].head(LIMIT_KLAS).tolist()
            )
            if len(wycinek)
            else None
        ),
        **remis_na_granicy(klasy, pomin, limit),
        **strona(len(klasy), pomin, limit),
        "klasy": wpisy,
    }


_adres = urlsplit(ADRES_APLIKACJI)
transport = serwer.streamable_http_app(
    stateless_http=True,
    json_response=True,
    max_request_body_size=32 * 1024,
    transport_security=TransportSecuritySettings(
        allowed_hosts=[
            "127.0.0.1:*",
            "localhost:*",
            "[::1]:*",
            _adres.netloc,
            _adres.netloc + ":443",
        ],
        allowed_origins=[ADRES_APLIKACJI.rstrip("/")],
    ),
)


@asynccontextmanager
async def cykl_zycia(aplikacja: st.App) -> AsyncIterator[None]:
    """Uruchamia obsługę MCP razem z mapą i zwalnia zasoby przy jej zamknięciu."""
    async with serwer.session_manager.run():
        yield
