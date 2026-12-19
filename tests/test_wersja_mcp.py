"""Kontrola metadanych zapamiętywanych przez klientów MCP."""

import asyncio
import hashlib
import json
from pathlib import Path

import pytest
from mcp import Client

from scripts.asystent.katalog import (
    TYTULY,
    WERSJA_KATALOGU,
    WERSJA_MCP,
    wersja_katalogu,
)
from scripts.asystent.serwer import serwer

WZORZEC = Path(__file__).with_name("metadane_mcp.json")


def skrot(dane: object) -> str:
    """Pomija kolejność kluczy w JSON, zachowuje m.in. wartości domyślne."""
    return hashlib.sha256(json.dumps(dane, sort_keys=True).encode()).hexdigest()


async def metadane() -> dict[str, str]:
    """Pobiera rzeczywiste definicje po negocjacji z lokalnym klientem."""
    async with Client(serwer) as klient:
        return {
            "instrukcja": skrot(klient.instructions),
            **{
                t.name: skrot(
                    t.model_dump(mode="json", by_alias=True, exclude_none=True)
                )
                for t in (await klient.list_tools()).tools
            },
        }


def dodaj_wzorzec(plik: Path, wersja: str, definicje: dict[str, str]) -> None:
    """Dopisuje nowy katalog, nigdy nie nadpisuje już zapisanego wydania."""
    historia = json.loads(plik.read_text("utf-8")) if plik.exists() else {}
    if wersja in historia:
        if historia[wersja] != definicje:
            raise ValueError("Definicje zmienione. Podnieś MINOR lub MAJOR wersji MCP.")
        return
    historia[wersja] = definicje
    plik.write_text(json.dumps(historia, indent=2, sort_keys=True) + "\n", "utf-8")


def test_zmiana_definicji_wymaga_przegladu_wersji():
    """Zmiana widoczna dla czatu wymaga nowej wersji katalogu."""
    historia = json.loads(WZORZEC.read_text("utf-8"))
    assert asyncio.run(metadane()) == historia.get(
        WERSJA_KATALOGU
    ), "Sprawdź wersję i potrzebę odświeżenia połączenia. Zobacz docs/asystent.md."


def test_poprawka_nie_nadpisze_katalogu(tmp_path: Path) -> None:
    """PATCH zachowuje definicje, a nowe wydanie zachowuje poprzedni wzorzec."""
    plik = tmp_path / "wersje.json"
    stare, nowe = {"opis": "A"}, {"opis": "B"}
    dodaj_wzorzec(plik, wersja_katalogu("1.0.0"), stare)
    dodaj_wzorzec(plik, wersja_katalogu("1.0.1"), stare)
    with pytest.raises(ValueError, match="MINOR"):
        dodaj_wzorzec(plik, wersja_katalogu("1.0.2"), nowe)
    dodaj_wzorzec(plik, wersja_katalogu("1.1.0"), nowe)
    assert json.loads(plik.read_text("utf-8")) == {"1.0": stare, "1.1": nowe}


@pytest.mark.parametrize("wersja", ["1.1", "1.0.x", "01.2.3", "1.0.0.0"])
def test_wymagane_trzy_liczby(wersja: str) -> None:
    """Nie przyjmujemy skrótów ani niejednoznacznych numerów."""
    with pytest.raises(ValueError):
        wersja_katalogu(wersja)


def test_katalog_przy_bledzie_bez_danych_rodziny() -> None:
    """Także stary klient może sprawdzić dostęp przy błędzie schematu."""

    async def sprawdz() -> None:
        async with Client(serwer) as klient:
            assert "Porównaj [Katalog] z katalog_mcp.wersja" in klient.instructions
            assert "pokaż 2–3" in klient.instructions
            for nazwa, argumenty in [
                ("prywatne", {}),
                ("wyszukaj_klasy", {"prywatne": "prywatne"}),
                ("wyszukaj_klasy", {"filtry": {"prywatne": "prywatne"}}),
                ("sprawdz_progi", {"klasy": ["999999"]}),
                ("wyszukaj_klasy", {"rok": 2027}),
            ]:
                wynik = await klient.call_tool(nazwa, argumenty)
                assert wynik.is_error
                tekst = wynik.content[0].text
                assert "prywatne" not in tekst
                dane = json.loads(tekst)
                assert dane == wynik.structured_content
                assert dane["blad"] and dane["wersja_serwera"] == WERSJA_MCP
                assert dane["katalog_mcp"]["wersja"] == WERSJA_KATALOGU
                assert set(dane["katalog_mcp"]["narzedzia"]) == set(TYTULY)

    asyncio.run(sprawdz())


@pytest.mark.parametrize("rok", [2025, 2026])
def test_wersja_w_obu_kanalach_mcp(rok: int) -> None:
    """Numer serwera jest niezależny od rocznika oferty i wybranego narzędzia."""

    async def sprawdz() -> None:
        async with Client(serwer) as klient:
            assert klient.server_info.version == WERSJA_MCP
            lista = await klient.call_tool("wyszukaj_klasy", {"rok": rok, "limit": 1})
            wybor = [lista.structured_content["klasy"][0]["id_klasy"]]
            narzedzia = (await klient.list_tools()).tools
            for t in narzedzia:
                assert t.title == t.annotations.title == TYTULY[t.name]
                pola = t.input_schema["properties"]
                parametry = {"rok": rok}
                if "klasy" in pola:
                    parametry["klasy"] = wybor
                if "punkty" in pola:
                    parametry["punkty"] = 165
                for opcje in (
                    [{}, {"format": "compact"}] if "format" in pola else [{}]
                ):
                    wynik = await klient.call_tool(t.name, {**parametry, **opcje})
                    assert not wynik.is_error
                    dane = wynik.structured_content
                    assert dane["wersja_serwera"] == WERSJA_MCP
                    assert dane["rok_oferty"] == rok
                    katalog = dane["katalog_mcp"]
                    assert set(katalog["narzedzia"]) == {n.name for n in narzedzia}
                    assert katalog["wersja"] == WERSJA_MCP.rsplit(".", 1)[0]
                    assert t.description.startswith(f"[Katalog {katalog['wersja']}]")
                    assert "Refresh" in katalog["kontrola"]
                    assert "Connectors" in katalog["kontrola"]
                    assert json.loads(wynik.content[0].text) == dane

    asyncio.run(sprawdz())


if __name__ == "__main__":
    dodaj_wzorzec(WZORZEC, WERSJA_KATALOGU, asyncio.run(metadane()))
