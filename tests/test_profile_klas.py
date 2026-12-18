"""Spójność opisów PZO, filtrów mapy, porównywarki i danych dla asystenta."""

import pandas as pd
import pytest

from scripts.asystent.oferta import Filtry, filtruj, oferta
from scripts.asystent.serwer import porownaj_klasy
from scripts.data_processing.profile_klas import (
    Plan,
    pary_rozszerzen,
    plan_klasy,
    przedmioty,
)
from scripts.visualization.porownanie import tabela_html, zestawienie_klas
from scripts.visualization.tabele import tabela_klas


def test_pula_wymaga_dostatecznej_liczby_wolnych_miejsc_i_zgodnego_profilu():
    """Samo występowanie przedmiotu w ofercie nie rozstrzyga o możliwości wyboru."""
    plan = Plan(("angielski",), ("matematyka", "fizyka", "chemia"), 2)
    assert plan.pasuje({"matematyka", "angielski"}, {"fizyka"})
    assert not plan.pasuje({"matematyka"}, {"fizyka", "chemia"})
    assert not plan.pasuje({"matematyka"}, {"matematyka"})
    assert not plan.pasuje(set(), {"angielski"})
    assert not plan.pasuje({"informatyka"}, set())
    assert not plan.pasuje(set(plan.opcje), set())


@pytest.mark.parametrize(
    ("ident", "pole", "profil"),
    [
        ("54462", "matematyka", {"matematyka", "fizyka"}),
        ("54279", "fizyka, j. angielski", {"matematyka", "fizyka", "angielski"}),
        ("54620", "j. niemiecki", {"matematyka", "geografia", "wos"}),
    ],
)
def test_rozbieznosc_ma_zrodlo_nie_zmienia_klucza_ani_progu(ident, pole, profil):
    """Trzy rozbieżności nie wystarczą do połączenia minimum według samej litery."""
    klasy, _ = oferta(2026)
    klasa = klasy.set_index("IdPorownania").loc[ident]
    assert klasa["PrzedmiotyRozszerzone"] == pole
    assert set(przedmioty(klasa)) == profil
    assert pd.isna(klasa["MinimumRocznika"])
    wynik = porownaj_klasy([ident], format="compact")["klasy"][0]
    assert set(wynik["rozszerzenia_obowiazkowe"]) == profil
    assert wynik["rozszerzenia_opcjonalne"] == []
    assert wynik["kompletnosc_danych"] == "rozbieznosc_z_polem_pzo"
    assert wynik["zrodlo_profilu"].startswith("https://")
    assert wynik["minimum_klasy"] is wynik["rok_progu"] is None
    for pole, zmiana in [
        ("year", 2025),
        ("source_school_id", "pzo:0"),
        ("source_class_id", "pzo:0"),
        ("PrzedmiotyRozszerzone", "zmieniony profil"),
    ]:
        obca = klasa.copy()
        obca[pole] = zmiana
        assert plan_klasy(obca) is None


def test_witkacy_i_czarniecki_sprawdzaja_cala_kombinacje():
    """Witkacy wymaga dwóch przedmiotów, a Czarniecki jednego języka z puli."""

    def pasujace(szkola, z, bez=()):
        return set(
            filtruj(2026, Filtry(szkola=szkola, rozszerzenia=z, bez_rozszerzen=bez))[
                "IdPorownania"
            ]
        )

    witkacy = "pzo:940"
    wszystkie = {"54175", "54178", "54181", "54182", "54183", "54185"}
    assert pasujace(witkacy, ["mat"], ["fiz"]) == wszystkie
    assert pasujace(witkacy, ["mat", "fiz"]) == wszystkie
    assert not pasujace(witkacy, ["mat", "fiz", "chem"])
    assert pasujace(witkacy, ["mat", "j. angielski"], ["fiz"]) == {
        "54175",
        "54183",
        "54185",
    }
    assert pasujace(witkacy, ["hist.szt."], ["historia"]) == wszystkie
    assert pasujace("pzo:845", ["niemiecki", "biologia"], ["francuski"]) == {
        "53614",
        "53615",
    }
    assert not pasujace("pzo:845", ["niemiecki", "francuski", "biologia"])
    assert "54462" not in pasujace("pzo:829", ["mat"], ["fiz"])
    assert "54462" in pasujace("pzo:829", ["mat", "fiz"])
    assert "54620" in pasujace("pzo:934", ["wiedza o społeczeństwie"], ["niem"])


def test_prezentacja_wyboru_uwagi_i_braku_pewnosci(oferta_z_wynikami):
    """Rodzina widzi zastrzeżenie w tabeli i porównaniu w obu kolejnościach."""
    klasy, _, szczegoly = oferta_z_wynikami
    wybor = ["54175", "54462", "53772", "54226"]
    tabela = zestawienie_klas(klasy, wybor, szczegoly)
    assert tabela["Rozszerzenia"].iloc[1] == "matematyka, fizyka"
    assert "Dwa przedmioty" in tabela["Do wyboru"].iloc[0]
    assert not tabela["Do wyboru"].iloc[-1]
    assert "regulamin" in tabela["Uwaga do profilu"].iloc[1]
    assert "wstępna" in tabela["Uwaga do profilu"].iloc[2]
    assert tabela["Uwaga do profilu"].iloc[0] == ""
    odwrotnie = zestawienie_klas(klasy, wybor[::-1], szczegoly)
    assert tabela.columns.equals(odwrotnie.columns)
    assert "<td>nan</td>" not in tabela_html(tabela).lower()
    opis = tabela_klas(klasy.set_index("IdPorownania").loc[wybor])["Rozszerzenia"]
    assert "rozbieżność" in opis.loc["54462"] and "wstępna" in opis.loc["53772"]
    wstepna = porownaj_klasy(["53772"], format="compact")["klasy"][0]
    assert wstepna["kompletnosc_danych"] == "do_sprawdzenia"
    assert wstepna["rozszerzenia_obowiazkowe"] is None


def test_wykres_par_pomija_wykluczone_i_niemozliwe_zestawy():
    """Witkacy nie pozwala dodać dwóch kolejnych przedmiotów do matematyki."""
    kryteria = Filtry(
        rozszerzenia=["matematyka"], bez_rozszerzen=["fizyka"], szkola="pzo:940"
    )
    klasy = filtruj(2026, kryteria)
    pary = pary_rozszerzen(klasy, kryteria.rozszerzenia, kryteria.bez_rozszerzen)
    assert pary["fizyka"].sum() == 0
    assert pary.at["matematyka", "matematyka"] == pary.at["matematyka", "chemia"] == 6
    assert pary.at["historia", "chemia"] == 0
    assert pary.at["angielski", "chemia"] == 3
    assert pary.equals(pary.T)
    wybrane = filtruj(2026, Filtry(szkola="pzo:845"))
    czarniecki = pary_rozszerzen(wybrane.loc[wybrane["WariantRozszerzen"].notna()])
    assert czarniecki.at["francuski", "niemiecki"] == 0
    assert czarniecki.at["francuski", "biologia"] == 2
    assert pary_rozszerzen(pd.DataFrame()).empty
