"""Zgodność wyników kwalifikacji z raportem i rozdzielenie roczników."""

from io import BytesIO

import pandas as pd
import pytest
from openpyxl import load_workbook

from scripts.analysis.score import score_personalized_classes
from scripts.data_processing import wyniki_2026
from scripts.data_processing.wyniki_2026 import (
    BRAK_WYNIKU,
    INNY_TYP,
    PLIK_WYNIKOW,
    ZWYKLA_SKALA,
    dolacz_wyniki,
    wczytaj_wyniki,
    z_wynikami,
)
from scripts.visualization.generate_map import (
    aggregate_filtered_class_data,
    apply_filters_to_classes,
    build_offer_2026_display_table,
    get_subjects_from_dataframe,
    posortuj_oferte,
)
from scripts.visualization.lipiec import wyszukaj_wyniki
from scripts.visualization.plots import progi_klasowe
from scripts.visualization.tabele import (
    eksport_excel,
    tabela_klas,
    tabela_miasta,
    tabela_szkol,
)


def test_pelny_raport_po_wyszukiwaniu_i_odczycie_z_excela(oferta_z_wynikami):
    klasy, miasto, _ = oferta_z_wynikami
    assert klasy["source_class_id"].nunique() == len(klasy) == 1018
    assert klasy["Lp"].dropna().nunique() == klasy["Minimum2026"].count() == 963
    assert klasy["Punktacja2026"].eq(BRAK_WYNIKU).sum() == 55
    assert klasy["Prog_min_klasa"].count() == 411
    assert klasy["threshold_year"].dropna().lt(2026).all()
    assert "InnyTypOddzialu" not in get_subjects_from_dataframe(klasy)
    assert wyszukaj_wyniki(miasto, "", "Bez pary w PZO")["Lp"].tolist() == [
        928,
        953,
        981,
    ]
    assert wyszukaj_wyniki(miasto, "", "Różne typy oddziału")["Lp"].tolist() == [
        274,
        324,
        854,
        855,
        856,
    ]
    assert wyszukaj_wyniki(miasto, "Lelewela 1ah", "Wszystkie")["Lp"].tolist() == [91]
    assert (
        wyszukaj_wyniki(miasto, "928", "Bez pary w PZO")["Minimum2026"].item() == 154.3
    )
    assert wyszukaj_wyniki(miasto, "[.*", "Wszystkie").empty
    assert tabela_miasta(miasto)["Maks. 2026"].eq("Laureat").sum() == 123
    assert miasto["Minimum2026"].gt(200).sum() == 19
    plik = eksport_excel({"Wyniki": tabela_miasta(miasto, do_excel=True)})
    with BytesIO(plik) as dane:
        arkusz = load_workbook(dane, read_only=True).active
        wynik = {r[7]: r[3:6] for r in arkusz.iter_rows(min_row=2, values_only=True)}
    miejski = load_workbook(PLIK_WYNIKOW, read_only=True)["Punktacja"]
    zrodlo = {
        r[0]: (r[5], r[7], r[6]) for r in miejski.iter_rows(min_row=5, values_only=True)
    }
    assert len(wynik) == 966
    assert wynik == zrodlo


@pytest.mark.parametrize("zmieniony", [False, True])
def test_mapa_i_wykresy_bez_zweryfikowanego_raportu(
    tmp_path, monkeypatch, caplog, zmieniony
):
    plik = tmp_path / "wyniki.xlsx"
    if zmieniony:
        plik.write_bytes(b"inna wersja raportu")
    monkeypatch.setattr(wyniki_2026, "wczytaj_wyniki", lambda: wczytaj_wyniki(plik))
    klasy = pd.DataFrame({"OddzialNazwaPzo": ["1A"], "Prog_min_szkola": [155.0]})
    assert z_wynikami(klasy, 2025) is klasy
    assert not caplog.records
    wynik = z_wynikami(klasy, 2026)
    assert "bez wyników lipcowych" in caplog.text
    assert "Minimum2026" not in wynik
    assert wynik.at[0, "Prog_min_szkola"] == 155


def test_bledy_laczenia_z_poprawnym_raportem_pozostaja_widoczne(oferta_z_wynikami):
    klasy, _, _ = oferta_z_wynikami
    with pytest.raises(ValueError, match="identyfikatora"):
        z_wynikami(klasy.assign(source_class_id="pzo:1"), 2026)


def test_weryfikacja_wydania_rocznika_i_kluczy(oferta_z_wynikami, tmp_path):
    klasy, _, _ = oferta_z_wynikami
    inny = tmp_path / "inny.xlsx"
    inny.write_bytes(b"inna wersja pliku")
    with pytest.raises(ValueError, match="raportem miasta"):
        wczytaj_wyniki(inny)
    miasto = wczytaj_wyniki()
    with pytest.raises(ValueError, match="rocznik"):
        dolacz_wyniki(klasy.assign(year=2025), miasto)
    with pytest.raises(ValueError, match="rocznik"):
        dolacz_wyniki(klasy, miasto.assign(admission_year=2025))
    with pytest.raises(ValueError, match="identyfikatora"):
        dolacz_wyniki(klasy.assign(source_class_id="pzo:1"), miasto)
    with pytest.raises(ValueError, match="pozycji"):
        dolacz_wyniki(klasy, miasto.assign(Lp=None))


def test_histogram_i_dopasowanie_pomijaja_odrebne_skale_i_braki(oferta_z_wynikami):
    klasy, _, _ = oferta_z_wynikami
    assert len(progi_klasowe(klasy)) == 963
    zwykle = progi_klasowe(klasy, ogolnodostepne=True)
    assert len(zwykle) == 805 and zwykle.between(0, 200).all()
    grupy = klasy[
        klasy["Lp"].isin([91, 45, 854]) | klasy["source_class_id"].eq("pzo:54361")
    ]
    assert len(grupy) == 4
    assert grupy.loc[grupy.Lp.eq(854), "Punktacja2026"].item() == INNY_TYP
    wynik = score_personalized_classes(grupy, 170, {"admission": 1})
    zwykla = wynik[wynik.Punktacja2026.eq(ZWYKLA_SKALA)].iloc[0]
    assert zwykla["Prog_min_szkola"] == 155
    assert zwykla["MinProg"] == 172.3
    assert zwykla["AdmitMargin"] == pytest.approx(-2.3)
    inne = wynik[wynik.Punktacja2026.ne(ZWYKLA_SKALA)]
    assert (
        inne[["MinProg", "FitScore", "AdmitMargin", "AdmissionScore"]]
        .isna()
        .all()
        .all()
    )
    bez_punktow = score_personalized_classes(
        grupy.assign(OdlegloscKm=2.0), 170, {"distance": 1}
    )
    assert bez_punktow["FitScore"].notna().all()
    po_filtrze = apply_filters_to_classes(grupy, None, None, None, 172.3, 172.3)
    assert po_filtrze["Lp"].tolist() == [91]


def test_wlasciwe_grupy_w_tabeli_i_na_mapie_mimo_wspolnego_adresu(oferta_z_wynikami):
    klasy, _, _ = oferta_z_wynikami
    szkoly = klasy.drop_duplicates("source_school_id").copy()
    assert (
        szkoly.set_index("source_school_id").at["pzo:744", "Prog_min_szkola"] == 28.15
    )
    assert szkoly.set_index("source_school_id").at["pzo:752", "Prog_min_szkola"] == 77.5
    szkola = klasy[klasy.source_school_id.eq("pzo:744")].assign(
        SzkolaIdentyfikator="wspolny"
    )
    assert szkola.ProgCandidatesCount.eq(0).all()
    assert szkola.ProgCandidatesSummary.eq("").all()
    widoczne, liczby, szczegoly, _ = aggregate_filtered_class_data(
        szkola, szkoly.assign(SzkolaIdentyfikator="wspolny"), True
    )
    assert widoczne.source_school_id.tolist() == ["pzo:744"]
    assert liczby == {"pzo:744": 5}
    assert tabela_szkol(widoczne, liczby)["Liczba pasujących klas"].item() == 5
    assert [
        r["min_pkt_klasy"] for r in szczegoly["pzo:744"]
    ] == szkola.Minimum2026.tolist()
    lelewel = klasy[klasy.source_school_id.eq("pzo:612")]
    oferta = build_offer_2026_display_table(lelewel)
    assert oferta["Klasa"].tolist() == posortuj_oferte(lelewel)["OddzialNazwa"].tolist()
    karta = oferta[oferta["Poz. miasta"].eq(91)].iloc[0]
    assert karta[["Min. 2026", "Mediana 2026", "Maks. 2026"]].tolist() == [
        "172,30",
        "174,40",
        "178,60",
    ]
    assert "dwujęzyczny" in oferta[oferta["Poz. miasta"].eq(93)]["Języki"].item()
    assert "dwujęzyczny" in tabela_klas(lelewel[lelewel.Lp.eq(93)])["Języki"].item()
