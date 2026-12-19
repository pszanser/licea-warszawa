"""Sprawdza kontrakt MCP i zgodność wyników z porównywarką na danych aplikacji."""

import asyncio
import json

import pytest
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError

from scripts.asystent import oferta
from scripts.asystent.oferta import Filtry
from scripts.asystent.porownanie import pytanie_do_asystenta
from scripts.asystent.serwer import (
    analizuj_rekrutacje,
    porownaj_klasy,
    serwer,
    sprawdz_progi,
    wyszukaj_klasy,
    znajdz_szkoly,
)
from scripts.data_processing.wyniki_2026 import ZWYKLA_SKALA
from scripts.visualization.porownanie import zestawienie_klas


def test_klient_mcp_odkrywa_tylko_odczyt_i_przechodzi_od_wos_do_porownania(monkeypatch):
    """Oficjalny klient nie potrzebuje sesji przeglądarki, mapy ani klucza Google."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)

    async def rozmowa():
        async with Client(serwer) as klient:
            narzedzia = (await klient.list_tools()).tools
            assert "Zacznij od" not in klient.instructions
            assert len(klient.instructions) <= 500
            assert "dane osobowe" in klient.instructions
            assert "nie gwarantuje przyjęcia" in klient.instructions
            assert all(n.description for n in narzedzia)
            assert "2025" in klient.instructions and "2026" in klient.instructions
            assert {n.name for n in narzedzia} == {
                "wyszukaj_klasy",
                "porownaj_klasy",
                "sprawdz_progi",
                "znajdz_szkoly",
                "analizuj_rekrutacje",
                "dopasuj_klasy",
            }
            for n in narzedzia:
                assert n.annotations.read_only_hint
                assert n.annotations.destructive_hint is False
                assert n.annotations.open_world_hint is False
                assert n.input_schema["additionalProperties"] is False
            warunki = {"rozszerzenia": ["WOS"], "minimum_do": 170}
            odpowiedz = await klient.call_tool(
                "wyszukaj_klasy", {"filtry": warunki, "limit": 3}
            )
            assert not odpowiedz.is_error
            wynik = odpowiedz.structured_content
            assert (wynik["liczba_klas"], wynik["liczba_szkol"]) == (98, 51)
            assert len(wynik["klasy"]) == 3
            wybor = [k["id_klasy"] for k in wynik["klasy"]]
            for nazwa in ("porownaj_klasy", "sprawdz_progi"):
                dane = (
                    await klient.call_tool(nazwa, {"klasy": wybor})
                ).structured_content
                assert [k["Id porównania"] for k in dane["klasy"]] == wybor
                assert all(
                    k["Punktacja"] == ZWYKLA_SKALA and k["Min. 2026"] <= 170
                    for k in dane["klasy"]
                )
                assert dane["porownanie"].endswith(
                    "?rok=2026&klasa=" + "&klasa=".join(wybor)
                )
            for nazwa in ("znajdz_szkoly", "analizuj_rekrutacje"):
                dane = (
                    await klient.call_tool(nazwa, {"filtry": warunki})
                ).structured_content
                assert dane["liczba_szkol"] == 51

    asyncio.run(rozmowa())


def test_mcp_odrzuca_nadmiarowe_i_nieprawidlowe_parametry():
    """Literówka, zbyt duża strona i nieznane ID nie mogą rozszerzyć wyszukiwania."""

    async def rozmowa():
        async with Client(serwer) as klient:
            for argumenty in (
                {"rok": 2024},
                {"limit": 21},
                {"format": "compact", "limit": 201},
                {"format": "nie-odsyłaj"},
                {"sortowanie": "nie-odsyłaj"},
                {"pomin": -1},
                {"filtry": {"minimum_do": 201}},
                {"filtry": {"minimum_od": 172, "minimum_do": 170}},
                {"filtry": {"rozszerzenia": ["nieznany"]}},
                {"minimum_do": 150},
                {"filtry": {"minimum_do": "nie-odsyłaj"}},
                {"adres": "nie-odsyłaj"},
                {"filtry": {"adres": "nie-odsyłaj"}},
            ):
                wynik = await klient.call_tool("wyszukaj_klasy", argumenty)
                assert wynik.is_error
                assert "nie-odsyłaj" not in wynik.content[0].text
            for nazwa, parametry in [
                ("dopasuj_klasy", {"punkty": True}),
                ("dopasuj_klasy", {"punkty": -0.5}),
                ("dopasuj_klasy", {"punkty": 200.01}),
                ("dopasuj_klasy", {"punkty": 165, "margines": -1}),
                ("dopasuj_klasy", {"punkty": 165, "imie": "nie-odsyłaj"}),
                ("analizuj_rekrutacje", {"grupuj_po": "nie-odsyłaj"}),
                ("analizuj_rekrutacje", {"statystyki": ["nie-odsyłaj"]}),
                ("analizuj_rekrutacje", {"statystyki": []}),
            ]:
                wynik = await klient.call_tool(nazwa, parametry)
                assert wynik.is_error and "nie-odsyłaj" not in wynik.content[0].text
            for wybor in (
                [],
                ["53971"] * 2,
                ["53971", "999999"],
                ["nie-odsyłaj"],
                list("123456"),
            ):
                wynik = await klient.call_tool("porownaj_klasy", {"klasy": wybor})
                assert wynik.is_error
                assert "nie-odsyłaj" not in wynik.content[0].text

    asyncio.run(rozmowa())


def test_szkola_i_jezyk_z_poziomem_stabilna_kolejnosc_i_puste_wyniki():
    """Poziom dotyczy wskazanego języka, a obce szkoły nie uzupełniają strony."""
    wynik = znajdz_szkoly(filtry=Filtry(szkola="Zmichowskiej", dzielnica="Srodmiescie"))
    assert wynik["liczba_szkol"] == 1
    ident = wynik["szkoly"][0]["id_szkoly"]
    warunki = Filtry(
        szkola=ident, drugi_jezyk="francuski", poziom_drugiego="od podstaw"
    )
    klasy = wyszukaj_klasy(filtry=warunki)["klasy"]
    assert {"53971", "54277"}.issubset({k["id_klasy"] for k in klasy})
    assert all(k["id_szkoly"] == ident for k in klasy)
    assert wyszukaj_klasy(filtry=warunki, limit=1, pomin=1)["klasy"] == klasy[1:2]
    brak = Filtry(rozszerzenia=["historia"], bez_rozszerzen=["historia"])
    assert wyszukaj_klasy(filtry=brak)["klasy"] == []
    assert znajdz_szkoly(filtry=brak)["szkoly"] == []
    assert analizuj_rekrutacje(filtry=brak)["mediana_minimow_klas_0_200"] is None


def test_minima_klas_rocznikow_i_brak_wyniku(oferta_z_wynikami):
    """Wyniki 2026 nie zawierają zastępczych minimów z roku wcześniejszego."""
    klasy, _, _ = oferta_z_wynikami
    brak = klasy.loc[
        klasy["Minimum2026"].isna() & klasy["Prog_min_szkola"].notna()
    ].iloc[0]
    assert sprawdz_progi([brak["IdPorownania"]])["klasy"][0]["Min. 2026"] is None
    wynik = analizuj_rekrutacje()
    assert wynik["liczba_klas"] == 1018
    assert wynik["bez_wyniku_w_roku_oferty"] == 55
    assert wynik["odrebne_zasady_lub_rozne_typy"] == 158
    assert wynik["klasy_w_skali_0_200"] == 805
    assert wynik["mediana_minimow_klas_0_200"] == 150
    assert wynik["raport_miasta"] == "20.07.2026"
    assert "gwarantuje" in wynik["interpretacja"]


def test_rocznik_2025_odroznia_starszy_prog_i_rok_rankingu():
    """Jedna klasa ma odniesienie z 2024 r. Filtr minimum 2025 jej nie zalicza."""
    dane, _ = oferta.oferta(2025)
    ident = dane.loc[dane["threshold_year"].eq(2024), "IdPorownania"].item()
    szczegoly = porownaj_klasy([ident], rok=2025)
    assert szczegoly["klasy"][0]["Rok progu"] == 2024
    assert "Min. 2026" not in szczegoly["klasy"][0]
    assert ident not in set(
        oferta.filtruj(2025, Filtry(minimum_do=200))["IdPorownania"]
    )
    assert analizuj_rekrutacje(rok=2025)["bez_wyniku_w_roku_oferty"] == 271
    with pytest.raises(ToolError, match="rocznika"):
        porownaj_klasy([ident], rok=2026)
    with pytest.raises(ToolError, match="poziom"):
        wyszukaj_klasy(rok=2025, filtry=Filtry(poziom_drugiego="od podstaw"))


def test_przyklad_z_instrukcji_dla_rodzica_w_archiwum():
    """Liczby dla 2025 obejmują całą ofertę spełniającą filtr, nie tylko trzy przykłady."""
    wynik = wyszukaj_klasy(
        rok=2025, filtry=Filtry(rozszerzenia=["wos"], minimum_do=170), limit=3
    )
    assert (wynik["liczba_klas"], wynik["liczba_szkol"]) == (82, 50)
    wybor = [klasa["id_klasy"] for klasa in wynik["klasy"]]
    assert len(wybor) == 3
    assert porownaj_klasy(wybor, rok=2025)["porownanie"].endswith(
        "?rok=2025&klasa=" + "&klasa=".join(wybor)
    )


def test_uszkodzony_raport_nie_ma_historycznego_zastepstwa(monkeypatch, tmp_path):
    """Weryfikacja wydania działa również po wcześniejszym wypełnieniu pamięci."""
    oferta.oferta(2026)
    podmiana = tmp_path / "podmiana.xlsx"
    podmiana.write_bytes(b"nie jest raportem")
    monkeypatch.setattr(oferta, "PLIK_WYNIKOW", podmiana)
    with pytest.raises(ToolError, match="zweryfikować"):
        analizuj_rekrutacje()
    assert analizuj_rekrutacje(rok=2025)["liczba_klas"] == 1088


def test_tekst_dla_rodzica_tylko_z_danych_porownania(oferta_z_wynikami):
    """Bez danych sesji, niekontrolowanego opisu, lokalnych ścieżek i tras ucznia."""
    klasy, _, szczegoly = oferta_z_wynikami
    wybor = ["53971", "54277", "53727"]
    tabela = zestawienie_klas(
        klasy.assign(AdresDomowy="NIE_PRZEKAZUJ"),
        wybor,
        szczegoly.assign(OpisOddzialuMarkdown="NIE_PRZEKAZUJ"),
    )
    tekst = pytanie_do_asystenta(tabela)
    assert "NIE_PRZEKAZUJ" not in tekst and "google.com/maps" not in tekst
    assert "20.07.2026" in tekst and "Wynik nie gwarantuje" in tekst
    assert "?rok=2026&klasa=53971&klasa=54277&klasa=53727" in tekst
    assert "160.95" in tekst and "NaN" not in tekst
    assert "NIE_PRZEKAZUJ" not in json.dumps(porownaj_klasy(wybor))
