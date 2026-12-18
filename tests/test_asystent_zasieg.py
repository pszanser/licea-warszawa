"""Zasięg ofert, typy oddziałów i interpretacja progów z perspektywy rodzica."""

import json
from urllib.parse import parse_qs, urlsplit

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from scripts.asystent.oferta import Filtry, filtruj, oferta
from scripts.asystent.serwer import (
    analizuj_rekrutacje,
    dopasuj_klasy,
    porownaj_klasy,
    sprawdz_progi,
    wyszukaj_klasy,
    znajdz_szkoly,
)


def test_piaseczno_ma_oferte_w_archiwum_bez_minimow():
    """Brak miejscowości w danym roku nie oznacza braku szkół w tej miejscowości."""
    filtry = Filtry(
        typ_szkoly="liceum", miejscowosc="Piaseczno", rozszerzenia=["biol", "chem"]
    )
    teraz = wyszukaj_klasy(2026, filtry)
    assert teraz["liczba_klas"] == 0 and teraz["mapa"] is None
    assert teraz["dostepne_miejscowosci"] == ["Warszawa"]
    assert "tylko Warszawę" in teraz["wskazowka"] and "warianty" not in teraz
    stare = wyszukaj_klasy(2025, filtry)
    assert (stare["liczba_klas"], stare["liczba_szkol"]) == (4, 3)
    assert {g["id_szkoly"] for g in stare["klasy"]} == {
        "vulcan:161",
        "vulcan:167",
        "vulcan:170",
    }
    assert all(g["minimum_klasy"] is None for g in stare["klasy"])
    assert parse_qs(urlsplit(stare["mapa"]).query)["miejscowosc"] == ["Piaseczno"]
    assert dopasuj_klasy(165, rok=2025, filtry=filtry)["pominiete_bez_wyniku"] == 4


def test_nieznana_dzielnica_nie_powtarza_wejscia_i_nie_rozszerza_zasiegu():
    """Wskazówka korzysta tylko z wartości publicznych."""
    for rok in (2025, 2026):
        wynik = znajdz_szkoly(rok, Filtry(dzielnica="mój prywatny adres"))
        assert wynik["mapa"] is None and wynik["szkoly"] == []
        assert "miejscowosc" in wynik["wskazowka"]
        assert "Mokotów" in wynik["dostepne_dzielnice"]
        assert "prywatny" not in json.dumps(wynik, ensure_ascii=False)
        assert "warianty" not in wynik
    brak = analizuj_rekrutacje(2026, Filtry(dzielnica="Piaseczno", minimum_do=170))
    assert (
        len(brak["dostepne_dzielnice"]) == 18 and "tylko Warszawę" in brak["wskazowka"]
    )


def test_brak_dzielnicy_nie_jest_synonimem_terenu_poza_warszawa():
    """Archiwum zawiera też szkoły warszawskie bez przypisanej dzielnicy."""
    wynik = analizuj_rekrutacje(
        2025, Filtry(typ_szkoly="liceum"), grupuj_po="dzielnica"
    )
    bez = next(g for g in wynik["grupy"] if g["grupa"] == "brak danych")
    filtry = Filtry(typ_szkoly="liceum", dzielnica="brak danych")
    lista = wyszukaj_klasy(2025, filtry)
    assert bez["liczba_klas"] == lista["liczba_klas"] == 103
    assert bez["liczba_szkol"] == lista["liczba_szkol"] == 34
    assert parse_qs(urlsplit(lista["mapa"]).query)["dzielnica"] == ["brak danych"]
    assert (
        len(filtruj(2025, Filtry(miejscowosc="Warszawa", dzielnica="brak danych"))) == 7
    )


@pytest.mark.parametrize("rok,liczba", [(2025, 24), (2026, 1)])
def test_adresy_szkol_daja_spojne_miejscowosci(rok, liczba):
    """Każdy identyfikator szkoły należy do jednej grupy w danym roczniku."""
    dane, _ = oferta(rok)
    assert dane["MiejscowoscSzkoly"].notna().all()
    assert dane.groupby("source_school_id")["MiejscowoscSzkoly"].nunique().eq(1).all()
    wynik = analizuj_rekrutacje(rok, grupuj_po="miejscowosc")
    assert len(wynik["grupy"]) == liczba
    assert sum(g["liczba_klas"] for g in wynik["grupy"]) == len(dane)
    for g in wynik["grupy"]:
        assert len(filtruj(rok, Filtry(miejscowosc=g["grupa"]))) == g["liczba_klas"]
    if rok == 2025:
        assert znajdz_szkoly(rok, Filtry(miejscowosc="Wolomin"))["liczba_szkol"] == 7


@pytest.mark.parametrize(
    "rok,dwujezyczne,integracyjne", [(2025, 41, 94), (2026, 45, 104)]
)
def test_wszystkie_typy_oddzialow_mozna_odtworzyc_z_grupowania(
    rok, dwujezyczne, integracyjne
):
    """Łączny filtr integracyjny zachowuje obie grupy i ich oryginalne etykiety."""
    wynik = analizuj_rekrutacje(rok, grupuj_po="typ_oddzialu")
    for g in wynik["grupy"]:
        trafienia = filtruj(rok, Filtry(typ_oddzialu=g["grupa"]))
        assert len(trafienia) == g["liczba_klas"]
        assert set(trafienia["TypOddzialu"]) == {g["grupa"]}
    assert len(filtruj(rok, Filtry(typ_oddzialu="dwujezyczny"))) == dwujezyczne
    obie = wyszukaj_klasy(rok, Filtry(typ_oddzialu="integracyjny"))
    assert obie["liczba_klas"] == integracyjne
    assert len(parse_qs(urlsplit(obie["mapa"]).query)["typ_oddzialu"]) == 2
    with pytest.raises(ToolError, match="międzynarodowy"):
        wyszukaj_klasy(rok, Filtry(typ_oddzialu="IB"))
    with pytest.raises(ToolError, match="Nieznany typ"):
        wyszukaj_klasy(rok, Filtry(typ_oddzialu="nieznany"))


def test_dwujezyczna_biologia_nie_daje_podstaw_do_porownania_ze_175():
    """Filtr typu nie zastępuje wymagań dotyczących poziomu i kolejności języka."""
    warunki = Filtry(
        typ_szkoly="liceum",
        typ_oddzialu="dwujęzyczny",
        rozszerzenia=["biologia"],
        pierwszy_jezyk="angielski",
        poziom_pierwszego="dwujęzyczny",
    )
    klasy = wyszukaj_klasy(filtry=warunki, format="compact")
    assert (klasy["liczba_klas"], klasy["liczba_szkol"]) == (6, 4)
    for szkola in klasy["szkoly"]:
        for grupa in szkola["klasy"]:
            assert grupa["typ_oddzialu"] == "dwujęzyczny"
            assert grupa["minimum_klasy"] is None and "wynik_odrebny" in grupa
    dopasowane = dopasuj_klasy(175, filtry=warunki)
    assert (
        dopasowane["pominiete_inne_zasady"] == 6
        and dopasowane["liczba_porownywalnych_klas"] == 0
    )


@pytest.mark.parametrize("narzedzie", [sprawdz_progi, porownaj_klasy])
def test_zrodlo_profilu_i_ostrzezenie_o_skali_sa_w_obu_formatach(narzedzie):
    """Zachowujemy dawne nagłówki i źródłowe wartości, razem z interpretacją."""
    ids = ["54052", "54175", "54462", "54475"]
    pelne = narzedzie(ids)["klasy"]
    krotkie = narzedzie(ids, format="compact")["klasy"]
    assert (
        pelne[0]["Min. 2026"] == krotkie[0]["wynik_odrebny"]["minimum_klasy"] == 170.19
    )
    assert (
        krotkie[0]["minimum_szkoly"] == 125 and krotkie[0]["rok_minimum_szkoly"] == 2025
    )
    for lista in (pelne, krotkie):
        assert "sprawdzian językowy" in lista[0]["uwaga_o_punktach"]
        assert "minimum całej szkoły" in lista[0]["uwaga_o_punktach"]
        assert (
            lista[1]["model_wyboru"] == "wybor_ucznia"
            and "liceum64.pl" in lista[1]["zrodlo_profilu"]
        )
        assert (
            lista[2]["kompletnosc_danych"] == "rozbieznosc_z_polem_pzo"
            and ".pdf" in lista[2]["zrodlo_profilu"]
        )
        assert "próby sprawności" in lista[3]["uwaga_o_punktach"]
