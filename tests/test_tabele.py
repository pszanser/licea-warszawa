"""Umowa między filtrami, tabelami w aplikacji a eksportem."""

from io import BytesIO

import pandas as pd
import pytest
from matplotlib import pyplot as plt
from openpyxl import load_workbook

from scripts.visualization.generate_visuals import (
    APP_DATA_FILE,
    load_excel_data,
    select_default_year,
)

from scripts.visualization.plots import (
    bubble_prog_vs_dojazd,
    heatmap_rank_commute,
    histogram_threshold_distribution,
    progi_klasowe,
    scatter_hidden_gems,
    scatter_rank_vs_threshold,
    stripplot_commute_district,
)
from scripts.visualization.tabele import (
    eksport_excel,
    opis_odniesienia,
    rok_oferty,
    tabela_klas,
    tabela_szkol,
)


@pytest.fixture
def klasy():
    return pd.DataFrame(
        {
            "NazwaSzkoly": ["I LO", "I LO", "II LO", "III LO"],
            "OddzialNazwa": ["1A", "1B", "1C", "1D"],
            "TypOddzialu": ["ogólnodostępny", "O", "sportowy", "O"],
            "Prog_min_klasa": [164.25, None, 250, None],
            "threshold_year": [2025, 2025, 2025, None],
            "Prog_min_szkola": [120, 120, 115, None],
            "Prog_szkola_threshold_year": [2025, 2024, 2025, None],
            "LiczbaMiejsc": [32, 24, None, 28],
        },
        index=[1, 3, 5, 12],
    )


def test_wykresy_rozrozniaja_historie_dwoch_technikow_pod_tym_samym_adresem():
    klasy, szkoly, rok = load_excel_data(APP_DATA_FILE)
    assert rok == 2026 and klasy["Minimum2026"].count() == 963
    progi = szkoly.set_index("source_school_id")["Prog_min_szkola"]
    assert progi["pzo:744"] == 28.15
    assert progi["pzo:752"] == 77.5
    technikum = klasy.loc[klasy["source_school_id"].eq("pzo:744")]
    assert technikum["Prog_min_szkola"].tolist() == [28.15] * 5

    stare_klasy, stare_szkoly, rok = load_excel_data(APP_DATA_FILE, 2025)
    assert (rok, len(stare_klasy), len(stare_szkoly)) == (2025, 1088, 228)
    assert "Minimum2026" not in stare_klasy


def test_wykresy_i_mapa_wybieraja_oferte_przed_pelnym_i_planowanym_rocznikiem():
    metadane = pd.DataFrame(
        {
            "year": [2025, 2026, 2027, None],
            "data_status": [
                "full",
                "official_offer",
                "planned_offer",
                "official_offer",
            ],
        }
    )
    with pd.ExcelFile(BytesIO(eksport_excel({"metadata": metadane}))) as plik:
        assert select_default_year(plik) == rok_oferty(metadane) == 2026
    assert rok_oferty(metadane, [2025, 2027]) == 2025
    assert rok_oferty(metadane[["year"]]) == 2027
    assert rok_oferty(pd.DataFrame()) is None
    with pd.ExcelFile(BytesIO(eksport_excel({"info": metadane}))) as plik:
        assert select_default_year(plik) is None


def test_osobne_minima_i_lata_nawet_gdy_brakuje_wszystkich_progow_klas(klasy):
    tabela = tabela_klas(klasy.loc[[3, 12]])
    assert tabela["Próg klasy"].isna().all()
    assert tabela["Rok progu klasy"].isna().all()
    assert tabela.at[3, "Rok minimum szkoły"] == 2024
    assert tabela.at[3, "Minimum szkoły"] == 120
    assert opis_odniesienia(klasy.loc[3]) == ("Minimum szkoły 2024", 120)
    assert opis_odniesienia(klasy.loc[1]) == ("Próg klasy 2025", 164.25)
    assert opis_odniesienia(klasy.loc[12]) == ("Brak progu", None)


def test_tabela_szkol_nie_przypisuje_minimum_do_wybranych_klas():
    szkoly = pd.DataFrame(
        {
            "SzkolaIdentyfikator": ["s1", "s2"],
            "NazwaSzkoly": ["I LO", "II LO"],
            "Prog_min_szkola": [131.1, None],
            "Prog_szkola_threshold_year": [2024, 2025],
        },
        index=[3, 8],
    )
    wynik = tabela_szkol(szkoly, {"s1": 2})
    assert wynik["Liczba pasujących klas"].tolist() == [2, 0]
    assert wynik.at[3, "Minimum szkoły"] == 131.1
    assert pd.isna(wynik.at[8, "Minimum szkoły"])
    assert wynik.at[3, "Rok minimum"] == 2024
    assert pd.isna(wynik.at[8, "Rok minimum"])


def test_histogram_pomija_minima_szkol_i_inne_skale(klasy):
    assert progi_klasowe(klasy).tolist() == [164.25, 250]
    assert progi_klasowe(klasy, ogolnodostepne=True).tolist() == [164.25]
    assert histogram_threshold_distribution(klasy.iloc[1:]) is None
    fig = histogram_threshold_distribution(klasy)
    try:
        assert sum(p.get_height() for p in fig.axes[0].patches) == 1
        assert fig.axes[0].lines[-1].get_xdata()[0] == 164.25
    finally:
        plt.close(fig)


@pytest.mark.parametrize(
    "wykres",
    [
        bubble_prog_vs_dojazd,
        heatmap_rank_commute,
        scatter_hidden_gems,
        stripplot_commute_district,
    ],
)
def test_brak_dojazdow_pomija_wykres(wykres):
    szkoly = pd.DataFrame(
        {
            "NazwaSzkoly": ["I LO"],
            "Dzielnica": ["Wola"],
            "RankingPoz": [8],
            "Prog_min_szkola": [127],
        }
    )
    assert wykres(szkoly) is None
    assert wykres(szkoly.assign(CzasDojazdu=None)) is None


def test_dojazdy_uwzgledniaja_szkoly_po_osiemdziesiatym_miejscu():
    szkoly = pd.DataFrame(
        {
            "RankingPoz": [1, 80, 81, 101, None, 25],
            "CzasDojazdu": [0, 27, 35, 75, 38, None],
        }
    )
    assert heatmap_rank_commute(szkoly.iloc[4:]) is None
    fig = heatmap_rank_commute(szkoly)
    try:
        os = fig.axes[0]
        assert os.images[0].get_array().sum() == 4
        assert os.get_yticklabels()[-1].get_text() == "81+"
        assert os.images[0].get_array()[-1].sum() == 2
    finally:
        plt.close(fig)


def test_jedna_szkola_bez_linii_trendu():
    szkoly = pd.DataFrame({"RankingPoz": [17], "Prog_min_szkola": [142]})
    assert scatter_rank_vs_threshold(szkoly.assign(RankingPoz=None)) is None
    fig = scatter_rank_vs_threshold(szkoly)
    try:
        assert not fig.axes[0].lines
        assert len(fig.axes[0].collections[0].get_offsets()) == 1
    finally:
        plt.close(fig)


def test_eksport_excel_zachowuje_arkusze_liczby_i_braki(klasy):
    dane = tabela_klas(klasy)
    plik = eksport_excel({"Klasy": dane, "Parametry": pd.DataFrame({"Rok": [2026]})})
    skoroszyt = load_workbook(BytesIO(plik))
    assert skoroszyt.sheetnames == ["Klasy", "Parametry"]
    assert skoroszyt["Parametry"]["A2"].value == 2026
    wynik = pd.read_excel(BytesIO(plik), sheet_name="Klasy")
    pd.testing.assert_frame_equal(wynik, dane.reset_index(drop=True), check_dtype=False)
