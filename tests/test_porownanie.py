"""Porównanie po identyfikatorach, niezależne od filtrów i danych ucznia."""

from io import BytesIO
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup
from openpyxl import load_workbook
import pandas as pd
import pytest

from scripts.visualization.porownanie import (
    arkusze_porownania,
    identyfikatory_klas,
    klucz_tabeli_klas,
    link_porownania,
    opis_jezykow,
    plan_rozszerzen,
    sprawdz_wybor,
    tabela_html,
    zestawienie_klas,
)
from scripts.visualization.tabele import eksport_excel


def test_zaznaczenie_zalezy_od_widoku_i_kolejnosci_klas():
    klasy = pd.DataFrame({"IdPorownania": ["53984", "54088", "53591"]})
    klucz = klucz_tabeli_klas("lista_2026", klasy)
    assert klucz == klucz_tabeli_klas("lista_2026", klasy.assign(FitScore=80))
    assert klucz != klucz_tabeli_klas("lista_2026", klasy.iloc[::-1])
    assert klucz != klucz_tabeli_klas("lista_2026", klasy.iloc[1:])
    assert klucz != klucz_tabeli_klas("dopasowanie_2026", klasy)


def test_klucz_tabeli_rozroznia_wiersze_archiwum_bez_nadawania_id():
    klasy = pd.DataFrame(
        {
            "IdPorownania": [None, None, "v123"],
            "source_school_id": ["vulcan:15"] * 3,
            "OddzialNazwa": ["1A", "1A", "1B"],
            "UrlGrupy": ["url-a", "url-a", "url-b"],
        },
        index=[80, 81, 82],
    )
    klucz = klucz_tabeli_klas("lista_2025", klasy)
    assert klucz == klucz_tabeli_klas("lista_2025", klasy.assign(FitScore=80))
    assert klucz != klucz_tabeli_klas("lista_2025", klasy.iloc[[1, 0, 2]])
    assert klucz != klucz_tabeli_klas(
        "lista_2025", klasy.assign(OddzialNazwa=["1D", "1D", "1B"])
    )
    assert klasy["IdPorownania"].isna().tolist() == [True, True, False]


def test_tekst_oferty_z_poczatkowym_znakiem_rownosci_pozostaje_tekstem():
    plik = eksport_excel({"Klasy": pd.DataFrame({"Szkoła": ["=1+1"]})})
    pole = load_workbook(BytesIO(plik))["Klasy"]["A2"]
    assert pole.data_type == "s" and pole.value == "=1+1"


def test_link_zachowuje_kolejnosc_bez_parametrow_ucznia():
    dane = ["53591", "54175", "x", "53591", "53614", "54361", "54056", "53998"]
    poprawne = sprawdz_wybor(dane, set(dane) - {"x"})
    assert poprawne == ["53591", "54175", "53614", "54361", "54056"]
    url = link_porownania(
        "https://szkoly.example/mapa/?adres=dom&punkty=170&lat=52#abc", 2026, poprawne
    )
    assert url.startswith("https://szkoly.example/mapa/?")
    assert urlsplit(url).fragment == ""
    assert parse_qs(urlsplit(url).query) == {"rok": ["2026"], "klasa": poprawne}


def test_klasy_vulcan_bez_url_maja_wlasne_stabilne_klucze():
    klasy = pd.DataFrame(
        {
            "year": [2025] * 3,
            "source_school_id": ["vulcan:1", "vulcan:2", "vulcan:2"],
            "NazwaSzkoly": ["Technikum Nr 1"] * 3,
            "OddzialNazwa": ["1A [O]", "1A [O]", "1B [O]"],
            "Prog_min_klasa": [None, 151.0, 142.0],
            "threshold_year": [None, 2025, 2025],
            "Prog_min_szkola": [127.0, 133.0, 133.0],
        }
    )
    ident = identyfikatory_klas(klasy, 2025)
    assert ident.nunique() == 3
    assert identyfikatory_klas(klasy.iloc[::-1], 2025).tolist() == ident[::-1].tolist()
    with pytest.raises(ValueError):
        identyfikatory_klas(klasy, 2026)
    with pytest.raises(ValueError):
        identyfikatory_klas(pd.concat([klasy, klasy]), 2025)
    tab = zestawienie_klas(
        klasy.assign(IdPorownania=ident), [ident[1], ident[0]], pd.DataFrame()
    )
    assert tab.iloc[0]["Próg klasy"] == 151.0
    assert pd.isna(tab.iloc[1]["Próg klasy"]) and tab.iloc[1]["Minimum szkoły"] == 127.0
    assert "2026" not in tabela_html(tab)


def test_piec_klas_w_tabeli_i_excelu_bez_danych_prywatnych(oferta_z_wynikami):
    klasy, _, szczegoly = oferta_z_wynikami
    klasy = klasy.assign(AdresStartowy="NIE_WYSYŁAJ", OdlegloscKm=2.54, fit_points=163)
    ids = ["53591", "54175", "53614", "53998", "54361"]
    tabela = zestawienie_klas(klasy, ids, szczegoly)
    assert tabela["Id porównania"].tolist() == ids
    assert tabela["Klasa"].iloc[0] == "1AH"
    assert tabela.loc[0, "II język"] == "hiszpański · od podstaw"
    assert (
        tabela.loc[0, "Punktowane przedmioty"]
        == "język polski, matematyka, fizyka, chemia"
    )
    assert "Minimum szkoły 2025 · 155,00" in tabela.loc[0, "Odniesienie historyczne"]
    assert tabela.loc[1, "Rozszerzenia"] == "j. angielski"
    assert tabela.loc[1, "Do wyboru"].startswith("Dwa przedmioty")
    assert tabela.loc[2, "Do wyboru"].startswith("Jeden język")
    assert tabela.loc[3, "Min. 2026"] == 590
    assert pd.isna(tabela.loc[4, "Min. 2026"])
    assert "Brak wyniku" in tabela.loc[4, "Punktacja"]
    tekst = tabela_html(tabela)
    assert "NIE_WYSYŁAJ" not in tekst and "origin=" not in tekst
    strona = BeautifulSoup(tekst, "html.parser")
    assert len(strona.select("thead th")) == 6
    assert len(strona.select("a")) == 5
    assert [td.get_text() for td in strona.select(".minimum td")] == [
        "172,30",
        "175,50",
        "141,70",
        "590,00",
        "—",
    ]
    excel = load_workbook(BytesIO(eksport_excel(arkusze_porownania(tabela))))
    assert excel.sheetnames == ["Porównanie", "Klasy", "Źródła"]
    obok = excel["Porównanie"]
    assert obok.freeze_panes == "B2"
    assert obok["B1"].value == "1AH · XLI LO"
    pola = {wiersz[0].value: wiersz[1:] for wiersz in obok}
    assert pola["Min. 2026"][0].value == 172.3
    assert pola["Min. 2026"][0].number_format == "0.00"
    assert pola["Maks. 2026"][1].value == "Laureat"
    assert "origin=" not in pola["Dojazd"][0].hyperlink.target
    dane = list(excel["Klasy"].values)
    assert len(dane) == 6
    assert (
        "NIE_WYSYŁAJ" not in str(dane)
        and "fit_points" not in dane[0]
        and "OdlegloscKm" not in dane[0]
    )
    assert dane[1][3:6] == (172.3, 174.4, 178.6)
    assert dane[2][5] == "Laureat" and dane[-1][3] is None
    assert "20.07.2026" in str(list(excel["Źródła"].values))
    with pytest.raises(ValueError):
        zestawienie_klas(klasy, ids + ["54056"], szczegoly)
    with pytest.raises(ValueError):
        zestawienie_klas(klasy, ["53591", "53591"], szczegoly)


def test_rozne_skale_jezyki_i_tekst_szkoly(oferta_z_wynikami):
    klasy, _, szczegoly = oferta_z_wynikami
    tabela = zestawienie_klas(klasy, ["54387", "53768"], szczegoly)
    assert tabela.loc[0, "I język"] == "angielski · dwujęzyczny"
    assert "Różne typy" in tabela.loc[1, "Punktacja"]
    tabela.loc[0, "Szkoła"] = '<img src="nie-otwieraj">'
    tabela.loc[1, "Klasa"] = "</th><script>1</script>"
    html = tabela_html(tabela, roznice=True)
    assert "<img" not in html and "<script" not in html
    assert "Rok oferty" not in html and "Punktacja" in html
    assert (
        opis_jezykow("angielski|kontynuacja; niemiecki|od podstaw")
        == "angielski · kontynuacja\nniemiecki · od podstaw"
    )
    profil, wybor = plan_rozszerzen(
        pd.Series({"PrzedmiotyRozszerzone": "fizyka, chemia, matematyka, biologia"})
    )
    assert "biologia" in profil and "nie wskazuje" in wybor
