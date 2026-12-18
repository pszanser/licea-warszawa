"""Regresje dopasowania wyników lipcowych do migawki oferty PZO."""

import json

from bs4 import BeautifulSoup
import pandas as pd
import pytest

from scripts.analysis.audyt_progow_2026 import (
    APLIKACJA,
    MIASTO,
    do_csv,
    podsumuj,
    porownaj_grupy,
    proba_liceow,
    raport_html,
)
from scripts.data_processing.load_minimum_points import load_min_points


@pytest.fixture
def para():
    oferta = pd.DataFrame(
        {
            "Dzielnica": ["Praga-Północ"],
            "NazwaSzkoly": ["I LO w Warszawie"],
            "OddzialNazwaPzo": ["1A - (O) - mat, fiz (ang - fra)"],
            "source_class_id": ["pzo:1"],
            "TypSzkoly": ["liceum"],
            "TypOddzialuPzo": ["ogólnodostępny"],
            "ProgMatchStatus": ["school_only"],
            "ProgUsedLevel": ["szkolny 2025 - brak dopasowania klasy"],
            "Prog_min_klasa": [float("nan")],
            "Prog_min_szkola": [132.25],
            "threshold_year": [None],
            "Prog_szkola_threshold_year": [2025],
        }
    )
    miasto = pd.DataFrame(
        {
            "Lp": [11],
            "Dzielnica": ["Praga Północ"],
            "NazwaSzkoly": ["I  LO"],
            "OddzialNazwa": ["1A - (O) - mat, fiz (ang - fr)"],
            "TypOddzialuZrodlo": ["ogólnodostępny"],
            "Prog_min_klasa": [142.25],
            "Prog_max_klasa": ["Laureat"],
            "Mediana_klasa": [152.45],
        }
    )
    return oferta, miasto


def test_puste_kolumny_pominiete_w_eksporcie_nie_blokuja_wyniku_miasta(para):
    oferta, miasto = para
    oferta = oferta.drop(columns=["Prog_min_klasa", "threshold_year"])
    wynik = porownaj_grupy(oferta, miasto)
    assert wynik.at[0, "Odniesienie"] == 132.25
    assert wynik.at[0, "RokOdniesienia"] == 2025
    assert wynik.at[0, "RoznicaPkt"] == 10

    oferta = oferta.drop(columns=["Prog_min_szkola", "Prog_szkola_threshold_year"])
    wynik = porownaj_grupy(oferta, miasto)
    assert wynik.at[0, "Minimum2026"] == 142.25
    assert wynik[["Odniesienie", "RokOdniesienia", "RoznicaPkt"]].isna().all().all()


def test_polski_zapis_maksimum_i_roku_tylko_w_eksporcie_csv():
    dane = pd.DataFrame(
        {
            "Maksimum2026": [171.25, "Laureat", None],
            "admission_year": [2026, 2026, None],
        }
    )
    wynik = do_csv(dane).to_csv(index=False, sep=";", decimal=",")
    assert wynik.splitlines()[1:] == ["171,25;2026", "Laureat;2026", ";"]
    assert dane.at[0, "Maksimum2026"] == 171.25


def test_porownanie_pokazuje_jednoznaczna_pare_i_dokladnie_10_pkt(para):
    wynik = porownaj_grupy(*para)
    assert wynik["Dopasowanie"].tolist() == ["ujednolicony zapis"]
    assert wynik.at[0, "Maksimum2026"] == "Laureat"
    assert wynik.at[0, "RoznicaPkt"] == 10
    assert podsumuj(proba_liceow(wynik)).at[0, "RoznicaOd10"] == 1


@pytest.mark.parametrize(
    "pole, wartosc",
    [
        ("OddzialNazwa", "1A - (O) - mat, geo (ang - fr)"),
        ("OddzialNazwa", "1A - (O) - mat, fiz (ang - niem)"),
        ("Dzielnica", "Praga Południe"),
        ("NazwaSzkoly", "II LO"),
    ],
)
def test_sam_symbol_klasy_nie_wystarcza(para, pole, wartosc):
    oferta, miasto = para
    miasto[pole] = wartosc
    wynik = porownaj_grupy(oferta, miasto)
    assert set(wynik["Dopasowanie"]) == {"tylko miasto", "tylko PZO"}
    assert wynik["RoznicaPkt"].isna().all()
    assert proba_liceow(wynik).empty


def test_bledne_i_niejednoznaczne_dane_nie_wchodza_do_analizy(para):
    oferta, miasto = para
    with pytest.raises(pd.errors.MergeError):
        porownaj_grupy(pd.concat([oferta, oferta]), miasto)
    with pytest.raises(ValueError, match="kluczu"):
        porownaj_grupy(oferta, miasto.assign(Dzielnica=" "))
    with pytest.raises(ValueError, match="Brak minimum"):
        porownaj_grupy(oferta, miasto.assign(Prog_min_klasa=None))
    with pytest.raises(ValueError, match="sprzed 2026"):
        porownaj_grupy(oferta.assign(Prog_szkola_threshold_year=2026), miasto)


def test_dodatkowa_punktacja_i_inny_rok_odniesienia_nie_wchodza_do_proby(para):
    oferta, miasto = para
    typ = "ogólnodostępny z dodatkowym postępowaniem"
    wynik = porownaj_grupy(oferta.assign(TypOddzialuPzo=typ), miasto)
    assert wynik["InnyTypOddzialu"].all()
    assert proba_liceow(wynik).empty
    wynik = porownaj_grupy(oferta.assign(Prog_szkola_threshold_year=2024), miasto)
    assert proba_liceow(wynik).empty


def test_raport_nie_interpretuje_nazwy_z_arkusza_jako_html(para):
    oferta, miasto = para
    nazwa = "LO </script><script>1</script>"
    pary = porownaj_grupy(
        oferta.assign(NazwaSzkoly=nazwa), miasto.assign(NazwaSzkoly=nazwa)
    )
    strona = BeautifulSoup(raport_html(pary), "html.parser")
    assert len(strona.find_all("script")) == 2
    dane = json.loads(strona.find(id="dane").string)
    assert dane[0]["NazwaSzkoly"] == nazwa
    assert dane[0]["WProbie"] is True


def test_kontrola_zrodel_warszawskich_z_2026():
    """Przy zmianie migawki trzeba ponownie sprawdzić wnioski z porównania."""
    oferta = pd.read_excel(APLIKACJA, sheet_name="classes")
    miasto = load_min_points(MIASTO, 2026)
    assert len(miasto) == 966
    assert miasto["Prog_max_klasa"].eq("Laureat").sum() == 123
    assert miasto["Prog_min_klasa"].gt(200).sum() == 19
    pary = porownaj_grupy(oferta.loc[oferta["year"].eq(2026)], miasto)
    assert pary["Dopasowanie"].value_counts().to_dict() == {
        "pełna nazwa": 922,
        "ujednolicony zapis": 41,
        "tylko miasto": 3,
        "tylko PZO": 55,
    }
    assert pary.loc[pary["Dopasowanie"].eq("tylko miasto"), "Lp"].tolist() == [
        928,
        953,
        981,
    ]
    assert pary["InnyTypOddzialu"].sum() == 5
    proba = proba_liceow(pary)
    assert len(proba) == 592
    assert proba["NazwaSzkoly"].str.strip().nunique() == 92
    lelewel = proba.loc[proba["Lp"].eq(91)].iloc[0]
    assert lelewel["source_class_id"] == "pzo:53591"
    assert (lelewel["Odniesienie"], lelewel["Minimum2026"]) == (155, 172.3)
    assert proba["Odniesienie"].le(160).sum() == 409
    assert proba["Minimum2026"].le(160).sum() == 338
    assert (proba["Odniesienie"].le(160) & proba["Minimum2026"].gt(160)).sum() == 78
    podzial = podsumuj(proba).set_index("ProgMatchStatus")
    assert podzial["LiczbaGrup"].to_dict() == {
        "trusted": 157,
        "approximate": 183,
        "school_only": 252,
    }
    assert podzial["RoznicaOd10"].to_dict() == {
        "trusted": 18,
        "approximate": 22,
        "school_only": 126,
    }
    assert podzial.at["school_only", "MinimumWyzsze"] == 222
    assert podzial.at["school_only", "MedianaRoznicyBezwzglednej"] == 10.025
