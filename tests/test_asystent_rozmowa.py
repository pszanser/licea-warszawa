"""Pierwszy kontakt z MCP i przejście od ogólnego pytania do wyboru klas."""

import asyncio
import json
from urllib.parse import parse_qs, urlsplit

import pytest
from mcp import Client

from scripts.asystent.oferta import Filtry
from scripts.asystent.serwer import (
    analizuj_rekrutacje,
    dopasuj_klasy,
    porownaj_klasy,
    serwer,
    sprawdz_progi,
    wyszukaj_klasy,
    znajdz_szkoly,
)


def test_pierwsza_rozmowa_bez_punktow_potem_punkty_i_porownanie():
    """Bez wcześniejszego wyszukania da się zacząć od skali wyboru, potem zawęzić listę."""

    async def rozmowa():
        async with Client(serwer) as klient:
            opis = klient.instructions
            assert "od czego zacząć" in opis.lower()
            assert "adres domowy" in opis and "bez wyniku" in opis
            narzedzia = {t.name: t for t in (await klient.list_tools()).tools}
            for n in narzedzia.values():
                assert n.input_schema["properties"]["rok"]["default"] == 2026
            assert "zainteresowania" in narzedzia["wyszukaj_klasy"].description
            filtry = {
                "typ_szkoly": "liceum",
                "dzielnica": "Mokotów",
                "rozszerzenia": ["matematyka"],
                "bez_rozszerzen": ["fizyka"],
            }
            wynik = await klient.call_tool("analizuj_rekrutacje", {"filtry": filtry})
            dane = wynik.structured_content
            assert (dane["liczba_klas"], dane["liczba_szkol"]) == (44, 13)
            assert "wskazowka" not in dane
            assert parse_qs(urlsplit(dane["mapa"]).query) == {
                "rok": ["2026"],
                "szukaj": ["1"],
                "typ_szkoly": ["liceum"],
                "dzielnica": ["Mokotów"],
                "rozszerzenia": ["matematyka"],
                "bez_rozszerzen": ["fizyka"],
            }
            wybor = await klient.call_tool(
                "dopasuj_klasy",
                {"filtry": filtry, "punkty": 165, "pasmo": "w_marginesie", "limit": 3},
            )
            grupy = wybor.structured_content
            assert (grupy["liczba_klas"], grupy["liczba_szkol"]) == (10, 5)
            assert grupy["liczba_porownywalnych_klas"] == 30
            ids = [g["id_klasy"] for g in grupy["klasy"]]
            assert ids == ["54493", "54490", "54248"]
            assert parse_qs(urlsplit(grupy["porownanie"]).query) == {
                "rok": ["2026"],
                "klasa": ids,
            }
            szczegoly = await klient.call_tool(
                "porownaj_klasy", {"klasy": ids, "format": "compact"}
            )
            assert szczegoly.structured_content["porownanie"] == grupy["porownanie"]
            for k in szczegoly.structured_content["klasy"]:
                assert k["dzielnica"] == "Mokotów" and 160 <= k["minimum_klasy"] <= 170

    asyncio.run(rozmowa())


@pytest.mark.parametrize(
    "narzedzie", [wyszukaj_klasy, znajdz_szkoly, analizuj_rekrutacje]
)
def test_pusty_wynik_podpowiada_zmiane_jednego_warunku(narzedzie):
    """Pominięcie rankingu nie może usunąć typu szkoły ani wykluczenia fizyki."""
    filtry = Filtry(
        typ_szkoly="liceum",
        dzielnica="Ursus",
        ranking_do=10,
        rozszerzenia=["mat"],
        bez_rozszerzen=["fiz"],
    )
    d = narzedzie(filtry=filtry)
    assert d["liczba_szkol"] == 0 and d["mapa"] is None
    assert d["warianty"] == [
        {"pominiety_filtr": "dzielnica", "liczba_klas": 37, "liczba_szkol": 10},
        {"pominiety_filtr": "ranking_do", "liczba_klas": 2, "liczba_szkol": 1},
    ]
    zostajemy = filtry.model_copy(update={"ranking_do": None})
    po_zmianie = wyszukaj_klasy(filtry=zostajemy)
    assert {k["id_klasy"] for k in po_zmianie["klasy"]} == {"54118", "54121"}
    assert "wskazowka" not in po_zmianie and "warianty" not in po_zmianie
    assert filtry.ranking_do == 10 and filtry.rozszerzenia == ["mat"]


def test_podpowiedz_po_zmianie_rankingu_zachowuje_pasmo_punktowe():
    """Dwie grupy w Ursusie nie oznaczają dwóch minimów od 160 do 170 pkt."""
    filtry = Filtry(
        typ_szkoly="liceum",
        dzielnica="Ursus",
        ranking_do=10,
        rozszerzenia=["mat"],
        bez_rozszerzen=["fiz"],
    )
    d = dopasuj_klasy(165, pasmo="w_marginesie", filtry=filtry)
    assert not d["klasy"] and len(d["warianty"]) == 2
    for wariant in d["warianty"]:
        zmiana = filtry.model_copy(update={wariant["pominiety_filtr"]: None})
        po_zmianie = dopasuj_klasy(165, pasmo="w_marginesie", filtry=zmiana)
        assert wariant["liczba_klas_w_pasmie"] == po_zmianie["liczba_klas"]
        assert wariant["liczba_szkol_w_pasmie"] == po_zmianie["liczba_szkol"]
        if wariant["pominiety_filtr"] == "ranking_do":
            assert wariant["liczba_klas"] == 2 and wariant["liczba_klas_w_pasmie"] == 0


def test_puste_pasmo_brak_progu_i_koniec_listy_to_rozne_sytuacje():
    """Nie sugeruj zmiany profilu rodzicowi, który doszedł do końca listy."""
    filtry = Filtry(szkola="37 LO", rozszerzenia=["mat", "fiz"])
    brak = dopasuj_klasy(165, filtry=filtry)
    assert brak["pominiete_bez_wyniku"] == 1 and not brak["klasy"]
    assert "porównywalnego minimum" in brak["wskazowka"]
    inne = dopasuj_klasy(
        0, margines=0, pasmo="w_marginesie", filtry=Filtry(szkola="37 LO")
    )
    assert inne["liczba_porownywalnych_klas"] and not inne["klasy"]
    assert "paśmie" in inne["wskazowka"]
    for wynik in (dopasuj_klasy(165, pomin=2000), wyszukaj_klasy(pomin=2000)):
        assert wynik["liczba_klas"] and not wynik["klasy"]
        assert "wskazowka" not in wynik and "warianty" not in wynik


def test_sprzeczne_wymagania_i_brak_rankingu_dla_technikum():
    """Nie sugeruj liceum uczniowi szukającemu technikum ani innego przedmiotu."""
    dwa = Filtry(rozszerzenia=["mat"], bez_rozszerzen=["matematyka"])
    wynik = dopasuj_klasy(165, filtry=dwa)
    assert "wymagany i wykluczony" in wynik["wskazowka"]
    assert not wynik["klasy"] and "warianty" not in wynik
    ranking = znajdz_szkoly(filtry=Filtry(typ_szkoly="technikum", ranking_do=50))
    assert "liceów" in ranking["wskazowka"] and not ranking["szkoly"]


@pytest.mark.parametrize(
    "rok,wszystkie,porownywalne,braki,do_170",
    [(2025, 127, 87, 24, 82), (2026, 130, 109, 5, 98)],
)
def test_pytanie_o_wos_nie_ukrywa_pominietych_grup(
    rok, wszystkie, porownywalne, braki, do_170
):
    """Licznik przedziału i jego mianownik są wyliczane dla tych samych wymagań."""
    kryteria = Filtry(rozszerzenia=["wos"], minimum_do=170)
    analiza = analizuj_rekrutacje(rok, kryteria, grupuj_po="dzielnica", limit=1)
    wyszukane = wyszukaj_klasy(rok, kryteria, limit=1)
    assert analiza["liczba_klas"] == wyszukane["liczba_klas"] == do_170
    przed = analiza["przed_filtrem_punktowym"]
    assert wyszukane["przed_filtrem_punktowym"] == przed
    assert przed["liczba_klas"] == wszystkie
    assert przed["klasy_w_skali_0_200"] == porownywalne
    assert przed["bez_wyniku_w_roku_oferty"] == braki
    assert przed["odrebne_zasady_lub_rozne_typy"] == 16
    assert przed["poza_zakresem_punktow"] == porownywalne - do_170
    assert "przed_filtrem_punktowym" not in analizuj_rekrutacje(
        rok, Filtry(rozszerzenia=["wos"])
    )


def test_jezyk_i_poziom_bez_rozszerzenia_na_mokotowie():
    """Język zapisany skrótem ma identyczną liczbę klas i ten sam link do mapy."""
    for jezyk in ["hiszpański", "hiszpanski", "j. hiszpański", "hiszp"]:
        kryteria = Filtry(
            typ_szkoly="liceum",
            dzielnica="Mokotów",
            drugi_jezyk=jezyk,
            poziom_drugiego="od podstaw",
        )
        wynik = analizuj_rekrutacje(filtry=kryteria)
        assert (wynik["liczba_klas"], wynik["liczba_szkol"]) == (22, 6)
        parametry = parse_qs(urlsplit(wynik["mapa"]).query)
        assert parametry["drugi_jezyk"] == ["hiszpański"]
        assert parametry["poziom_drugiego"] == ["od podstaw"]
        assert "rozszerzenia" not in parametry


def test_filtr_punktowy_rozroznia_brak_progu_i_zbyt_wysoki_prog():
    """Pusty wynik nie oznacza, że w badanej ofercie nie ma rozszerzeń."""
    filtry = Filtry(szkola="37 LO", rozszerzenia=["mat", "fiz"], minimum_do=170)
    wynik = wyszukaj_klasy(filtry=filtry)
    assert wynik["przed_filtrem_punktowym"]["bez_wyniku_w_roku_oferty"] == 1
    assert "porównywalnego minimum" in wynik["wskazowka"]
    bez = analizuj_rekrutacje(filtry=Filtry(szkola="Witkacy", minimum_do=165))
    assert bez["przed_filtrem_punktowym"]["poza_zakresem_punktow"] == 6
    assert "przedziale" in bez["wskazowka"]


def test_potwierdzenie_profilu_to_osobna_statystyka_od_liczby_rozszerzen():
    """Brak weryfikacji nie jest automatycznie stałym profilem."""
    kryteria = Filtry(rozszerzenia=["mat"], bez_rozszerzen=["fiz"], ranking_do=50)
    typy = analizuj_rekrutacje(filtry=kryteria, grupuj_po="model_wyboru")
    assert {g["grupa"]: g["liczba_klas"] for g in typy["grupy"]} == {
        "wybor_ucznia": 6,
        "nieustalony": 129,
    }
    stopnie = analizuj_rekrutacje(filtry=kryteria, grupuj_po="kompletnosc_danych")
    assert {g["grupa"]: g["liczba_klas"] for g in stopnie["grupy"]} == {
        "potwierdzone_w_opisie": 6,
        "do_sprawdzenia": 1,
        "niezweryfikowana": 128,
    }
    assert "uwaga_grupy" in typy and "uwaga_grupy" in stopnie


def test_podobne_symbole_w_jednym_liceum_zachowuja_rozne_typy_oddzialow():
    """Dwie grupy o tym samym symbolu mogą mieć odmienne zasady rekrutacji."""
    wynik = wyszukaj_klasy(filtry=Filtry(szkola="156 LO"), format="compact", limit=200)
    pary = [g for g in wynik["szkoly"][0]["klasy"] if g["klasa"] == "1D"]
    assert len(pary) == 2 and len({g["typ_oddzialu"] for g in pary}) == 2
    assert all("punktacja" in g for g in pary)
    assert all(g["minimum_klasy"] is None for g in pary)
    assert [
        g["wynik_odrebny"]["minimum_klasy"] for g in pary if "wynik_odrebny" in g
    ] == [134.1]


def test_wyniki_sportowe_poza_zwykla_skala_takze_ponizej_200():
    """Porównanie zachowuje wynik źródłowy bez mieszania go ze zwykłą punktacją."""
    filtry = Filtry(szkola="164 LO")
    wybor = {"54475": 250.0, "54478": 39.0, "54479": 25.0}
    lista = wyszukaj_klasy(filtry=filtry, format="compact", limit=200)
    klasy = [k for k in lista["szkoly"][0]["klasy"] if k["id_klasy"] in wybor]
    assert {k["id_klasy"] for k in klasy} == set(wybor)
    assert all(k["minimum_klasy"] is None for k in klasy)
    assert {k["id_klasy"]: k["wynik_odrebny"]["minimum_klasy"] for k in klasy} == wybor
    for narzedzie in (sprawdz_progi, porownaj_klasy):
        wynik = narzedzie(list(wybor), format="compact")
        for k in wynik["klasy"]:
            assert (
                k["minimum_klasy"] is k["mediana_klasy"] is k["maksimum_klasy"] is None
            )
            assert k["wynik_odrebny"]["minimum_klasy"] == wybor[k["id_klasy"]]
            assert k["wynik_odrebny"]["mediana_klasy"] is not None
            assert k["rok_progu"] == 2026
    pelny = wyszukaj_klasy(filtry=filtry, limit=20)["klasy"]
    assert {
        g["id_klasy"]: g["minimum_klasy"] for g in pelny if g["id_klasy"] in wybor
    } == wybor


def test_niedostepny_rocznik_i_zle_argumenty_bez_odeslania_danych():
    """Instrukcja poprawy zapytania nie może zawierać odrzuconych danych rodziny."""

    async def rozmowa():
        async with Client(serwer) as klient:
            for narzedzie, pola, wskazowka in [
                ("wyszukaj_klasy", {"rok": 2027}, "2025 i 2026"),
                ("porownaj_klasy", {"klasy": ["prywatne"]}, "id_klasy"),
                (
                    "sprawdz_progi",
                    {"klasy": ["54175", "vf9c66d16077c19c9"]},
                    "pozycji 2",
                ),
                ("dopasuj_klasy", {"punkty": "prywatne"}, "0 do 200"),
                ("wyszukaj_klasy", {"filtry": {"prywatne": "prywatne"}}, "parametry"),
                (
                    "wyszukaj_klasy",
                    {"filtry": {"drugi_jezyk": "hiszpański od podstaw"}},
                    "Poziom podaj osobno",
                ),
                ("wyszukaj_klasy", {"filtry": {"rozszerzenia": ["mat-fiz"]}}, "osobno"),
            ]:
                r = await klient.call_tool(narzedzie, pola)
                assert r.is_error and wskazowka in r.content[0].text
                assert "prywatne" not in r.content[0].text
            r = await klient.call_tool(
                "wyszukaj_klasy", {"filtry": {"szkola": "prywatne"}}
            )
            assert not r.is_error and not r.structured_content["klasy"]
            assert "prywatne" not in json.dumps(r.structured_content)

    asyncio.run(rozmowa())
