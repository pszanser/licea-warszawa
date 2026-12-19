"""Kontrola metadanych zapamiętywanych przez klientów MCP."""

import asyncio
import hashlib
import json
from pathlib import Path

import pytest
from mcp import Client

from scripts.asystent.porownanie import WERSJA_MCP
from scripts.asystent.serwer import serwer

WZORZEC = Path(__file__).with_name("metadane_mcp.json")


def skrot(dane: object) -> str:
    """Pomija kolejność kluczy w JSON, zachowuje m.in. wartości domyślne."""
    return hashlib.sha256(json.dumps(dane, sort_keys=True).encode()).hexdigest()


async def metadane() -> dict[str, str]:
    """Pobiera rzeczywiste definicje po negocjacji z lokalnym klientem."""
    async with Client(serwer) as klient:
        return {
            "wersja": klient.server_info.version,
            "instrukcja": skrot(klient.instructions),
            **{
                t.name: skrot(
                    t.model_dump(mode="json", by_alias=True, exclude_none=True)
                )
                for t in (await klient.list_tools()).tools
            },
        }


def test_zmiana_definicji_wymaga_przegladu_wersji():
    """Zmiana widoczna dla czatu wymaga świadomej aktualizacji wzorca."""
    assert asyncio.run(metadane()) == json.loads(
        WZORZEC.read_text("utf-8")
    ), "Sprawdź wersję i potrzebę odświeżenia połączenia. Zobacz docs/asystent.md."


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
    WZORZEC.write_text(
        json.dumps(asyncio.run(metadane()), indent=2, sort_keys=True) + "\n", "utf-8"
    )
