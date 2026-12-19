"""Przejście przez interfejs na wersjonowanym skoroszycie, bez Google Maps."""

from collections import Counter
from io import BytesIO
from pathlib import Path
from shutil import copyfile
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

APLIKACJA = (
    Path(__file__).resolve().parents[1]
    / "scripts/visualization/streamlit_mapa_licea.py"
)


def _sprawdz_wynik(app: AppTest, oczekiwane: list[str]) -> None:
    """Kontroluje liczebności mapy i osobno podane rodzaje progów."""
    assert not app.exception
    assert not app.error
    assert [miara.value for miara in app.metric[:4]] == oczekiwane


def _sprawdz_ranking_szkol(app: AppTest, plik: bytes) -> None:
    """Porównuje ekran i eksport z ocenionymi klasami oraz sekcją Warto sprawdzić."""
    arkusze = pd.read_excel(BytesIO(plik), sheet_name=None)
    ranking = arkusze["Szkoly"].set_index("Szkoła")
    klasy = arkusze["Klasy"]
    ocenione = klasy["NazwaSzkoly"].value_counts()
    pozostale = arkusze["Warto sprawdzić"]["NazwaSzkoly"].value_counts()
    assert set(ranking.index) == set(ocenione.index)
    assert ranking["Ocenione klasy"].eq(ocenione).all()
    razem = ocenione.add(pozostale, fill_value=0)
    assert ranking["Pasujące klasy"].eq(razem.loc[ranking.index]).all()
    assert ranking["Pasujące klasy"].gt(ranking["Ocenione klasy"]).any()
    najlepsze = klasy.loc[klasy.groupby("NazwaSzkoly")["FitScore"].idxmax()]
    assert (
        ranking["Najlepsza klasa"]
        .eq(najlepsze.set_index("NazwaSzkoly")["OddzialNazwa"])
        .all()
    )
    ekran = next(t.value for t in app.dataframe if "Ocenione klasy" in t.value)
    pola = ["Pasujące klasy", "Ocenione klasy", "Najlepsza klasa"]
    pd.testing.assert_frame_equal(
        ekran.set_index("Szkoła")[pola], ranking.head(20)[pola], check_dtype=False
    )


def test_filtr_wos_nie_przenosi_zaznaczenia_na_inna_klase(monkeypatch):
    """Odtwarza kliknięcie drugiego wiersza przed zmianą filtra i po niej."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60).run()
    wybor = {"selection": {"rows": [1], "columns": [], "cells": []}}
    app.session_state[app.dataframe[0].key] = wybor
    app.run()
    assert app.button(key="dodaj_lista_2026_53984")

    app.multiselect(key="wanted_subjects").set_value(["wos"]).run()
    assert not app.exception
    assert len(app.dataframe[0].value) == 130  # także potwierdzony profil 1h w I LO
    assert not any(str(b.key).startswith("dodaj_lista_") for b in app.button)
    app.session_state[app.dataframe[0].key] = wybor
    app.run()
    app.button(key="dodaj_lista_2026_54088").click().run()
    assert not app.exception
    assert app.multiselect(key="wybor_klas_2026").value == ["54088"]


def test_archiwum_xxiii_lo_nie_przenosi_wyboru_z_1a_na_1d(monkeypatch, tmp_path):
    """W starym pliku obie klasy mają po dwa wpisy bez identyfikatora porównania."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    monkeypatch.syspath_prepend(str(APLIKACJA.parents[1]))
    from visualization import generate_map

    plik = APLIKACJA.parents[2] / "results/LO_Warszawa_2025_Warszawa_SL.xlsx"
    copyfile(plik, tmp_path / plik.name)
    monkeypatch.setattr(generate_map, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(generate_map, "APP_DATA_FILE", tmp_path / "brak.xlsx")
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60).run()
    app.multiselect(key="school_names").set_value(
        ["XXIII LO im. Marii Skłodowskiej-Curie"]
    )
    app.multiselect(key="wanted_subjects").set_value(["historia"]).run()
    assert not app.exception
    assert app.dataframe[0].value["Klasa"].str[:2].tolist() == ["1A", "1A"]
    app.session_state[app.dataframe[0].key] = {
        "selection": {"rows": [0], "columns": [], "cells": []}
    }
    app.run()
    assert any(" — 1A " in m.value for m in app.markdown)
    assert any("kilka wpisów" in c.value for c in app.caption)
    assert not any(str(b.key).startswith("dodaj_lista_") for b in app.button)

    app.multiselect(key="wanted_subjects").set_value(["chemia"]).run()
    assert not app.exception
    assert app.dataframe[0].value["Klasa"].str[:2].tolist() == ["1D", "1D"]
    assert app.session_state[app.dataframe[0].key]["selection"]["rows"] == []
    assert not any(" — 1D " in m.value for m in app.markdown)
    assert "klasa" not in app.query_params


def test_roczniki_filtry_i_dopasowanie_bez_klucza(monkeypatch):
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60).run()
    pelny_wynik = ["161", "1018", "963", "55"]
    _sprawdz_wynik(app, pelny_wynik)
    assert app.selectbox(key="selected_year").value == 2026

    rozszerzenia = app.multiselect(key="wanted_subjects")
    assert {"historia sztuki", "wos", "filozofia"} <= set(rozszerzenia.options)
    rozszerzenia.set_value(["wos"]).run()
    assert len(app.dataframe[0].value) == 130
    app.multiselect(key="wanted_subjects").set_value(["historia sztuki"]).run()
    assert len(app.dataframe[0].value) == 23
    app.multiselect(key="avoided_subjects").set_value(["historia"]).run()
    pasujace = app.dataframe[0].value
    assert len(pasujace) == 15
    # Sześć grup Witkacego umożliwia wybór historii sztuki bez historii.
    assert pasujace["Szkoła"].str.contains("Witkiewicza").sum() == 6
    assert pasujace["Rozszerzenia"].str.contains("Dwa przedmioty", na=False).sum() == 6
    app.button(key="reset_filters").click().run()
    app.multiselect(key="wanted_subjects").set_value(["matematyka", "fizyka"])
    app.multiselect(key="second_languages").set_value(["hiszpański"]).run()
    _sprawdz_wynik(app, ["35", "53", "53", "0"])
    klasy, szkoly = (tabela.value for tabela in app.dataframe)
    assert len(klasy) == szkoly["Liczba pasujących klas"].sum() == 53
    assert len(szkoly) == 35
    assert klasy["Próg odniesienia"].notna().sum() == 23
    assert klasy["Min. 2026"].notna().sum() == 53

    app.multiselect(key="avoided_subjects").set_value(["matematyka"]).run()
    _sprawdz_wynik(app, ["0", "0", "0", "0"])
    assert not app.dataframe
    assert any("Żadne klasy" in w.value for w in app.warning)
    app.button(key="reset_filters").click().run()
    _sprawdz_wynik(app, pelny_wynik)

    # Po wybraniu szkoły Folium zachowuje jej współrzędne także przy kliknięciu tła.
    app.session_state["schools_map"] = {
        "last_object_clicked": {"lat": 52.265252, "lng": 21.166975},
        "last_clicked": {"lat": 52.2297, "lng": 21.0122},
    }
    app.run()
    assert app.session_state["fit_start_point"]["lat"] == 52.2297
    with patch.object(st, "download_button", wraps=st.download_button) as pobrania:
        app.number_input(key="fit_points").set_value(160.05).run()
    assert not app.exception
    wyniki = next(t.value for t in app.dataframe if "Margines pkt" in t.value.columns)
    assert (wyniki["Próg"] + wyniki["Margines pkt"]).dropna().round(2).eq(160.05).all()
    assert wyniki["Źródło progu"].eq("Klasa · 20.07.2026").all()
    assert "Ryzyko progu" not in wyniki
    inne = next(
        t.value
        for t in app.dataframe
        if "Odległość km" in t.value and "Zasady" in t.value
    )
    assert not inne.empty and not inne["Zasady"].eq("Skala 0–200").any()
    pobierz = next(
        wywolanie.kwargs["data"]
        for wywolanie in pobrania.call_args_list
        if wywolanie.kwargs.get("key") == "download_fit_2026"
    )
    _sprawdz_ranking_szkol(app, pobierz())
    app.slider(key="fit_weight_admission").set_value(0).run()
    assert not app.exception
    assert not any(
        "Odległość km" in t.value and "Zasady" in t.value for t in app.dataframe
    )

    app.button(key="reset_filters").click().run()
    assert "fit_start_point" not in app.session_state
    app.selectbox(key="selected_year").set_value(2025).run()
    _sprawdz_wynik(app, ["228", "1088", "818", "47"])
    assert len(app.dataframe[0].value) == 1088
    assert "Min. 2026" not in app.dataframe[0].value
    app.multiselect(key="wanted_subjects").set_value(["wos"]).run()
    assert len(app.dataframe[0].value) == 127


def test_dopasowanie_z_mapy_zachowuje_zasady_wyboru_witkacego(monkeypatch):
    """Opis do tabeli nie może przesłonić pola PZO używanego na karcie dopasowania."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60)
    app.query_params.update({"rok": "2026", "szukaj": "1", "szkola": ["pzo:940"]})
    app.run()
    app.session_state["schools_map"] = {
        "last_clicked": {"lat": 52.2297, "lng": 21.0122}
    }
    app.run()
    assert not app.exception and not app.error
    tabele = [t.value for t in app.dataframe if "Margines pkt" in t.value.columns]
    assert len(tabele) == 2
    assert all(t["Rozszerzenia"].str.contains("Dwa przedmioty").all() for t in tabele)
    opisy = [c.value for c in app.caption]
    assert any("Do wyboru · Dwa przedmioty" in opis for opis in opisy)
    assert any("liceum64.pl" in opis for opis in opisy)
    assert all("Oferta nie wskazuje" not in opis for opis in opisy)


def test_link_porownania_filtry_roczniki_i_reset(monkeypatch):
    """Ładuje udostępniony wybór i nie wysyła dalej prywatnych parametrów."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60)
    app.query_params.update(
        {
            "rok": "2026",
            "klasa": ["53591", "54175", "53591", "nieznana", "53614"],
            "adres": "nie-udostepniaj",
            "punkty": "167",
        }
    )
    app.run()
    assert not app.exception
    assert app.warning
    assert app.session_state["active_view"] == "⚖️ Porównaj"
    assert app.multiselect(key="wybor_klas_2026").value == ["53591", "54175", "53614"]
    assert app.code[0].value == "?rok=2026&klasa=53591&klasa=54175&klasa=53614"
    pytanie = app.code[1].value
    assert app.code[0].value in pytanie and "20.07.2026" in pytanie
    assert "nie-udostepniaj" not in pytanie and "punkty=167" not in pytanie
    assert set(app.query_params) == {"rok", "klasa"}
    html = app.get("html")[0].proto.body
    for napis in (
        "Lelewela",
        "172,30",
        "174,40",
        "178,60",
        "Laureat",
        "Dwa przedmioty",
        "Jeden język obcy",
    ):
        assert napis in html
    app.multiselect(key="wybor_klas_2026").set_value(["54175", "53591"]).run()
    app.multiselect(key="wanted_subjects").set_value(["matematyka"]).run()
    app.multiselect(key="avoided_subjects").set_value(["matematyka"]).run()
    assert not app.exception
    assert not any(
        w.value.startswith(("Brak klas", "Żadne klasy")) for w in app.warning
    )
    assert app.multiselect(key="wybor_klas_2026").value == ["54175", "53591"]
    app.button(key="reset_filters").click().run()
    assert app.query_params["klasa"] == ["54175", "53591"]
    app.selectbox(key="selected_year").set_value(2025).run()
    assert not app.exception
    assert app.multiselect(key="wybor_klas_2025").value == []
    assert "klasa" not in app.query_params
    app.selectbox(key="selected_year").set_value(2026).run()
    assert app.multiselect(key="wybor_klas_2026").value == ["54175", "53591"]
    app.button(key="wyczysc_porownanie").click().run()
    assert not app.exception
    assert not app.query_params
    assert not app.multiselect(key="wybor_klas_2026").value


def test_bezposredni_link_archiwalny_otwiera_wlasciwy_rocznik(monkeypatch):
    """Udostępniony wybór z 2025 otwiera się bez domyślnych wyników z 2026."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60)
    app.query_params.update({"rok": "2025", "klasa": ["va213b4daad41799c"]})
    app.run()
    assert not app.exception and not app.error
    assert app.selectbox(key="selected_year").value == 2025
    assert app.session_state["active_view"] == "⚖️ Porównaj"
    assert app.multiselect(key="wybor_klas_2025").value == ["va213b4daad41799c"]
    pytanie = app.code[1].value
    assert "Vulcan 2025" in pytanie and "lipiec 2025" in pytanie
    assert "Min. 2026" not in pytanie and "Lelewela" in pytanie
    html = app.get("html")[0].proto.body
    assert "Lelewela" in html and "155,00" in html and "Min. 2026" not in html
    assert not app.warning


@pytest.mark.parametrize(
    ("rok", "kryteria"),
    [
        (2026, {"rozszerzenia": ["mat"], "bez_rozszerzen": ["fiz"], "ranking_do": 50}),
        (
            2026,
            {
                "typ_szkoly": "liceum",
                "dzielnica": "Srodmiescie",
                "minimum_od": 152.85,
                "minimum_do": 170,
                "drugi_jezyk": "hiszpański",
                "poziom_drugiego": "od podstaw",
            },
        ),
        (2025, {"rozszerzenia": ["wos"], "ranking_do": 63, "minimum_do": 170}),
        (2025, {"szkola": "vulcan:173"}),
        (
            2025,
            {
                "miejscowosc": "Piaseczno",
                "typ_szkoly": "liceum",
                "rozszerzenia": ["biol", "chem"],
            },
        ),
        (2025, {"dzielnica": "brak danych", "typ_szkoly": "liceum"}),
        (2025, {"typ_oddzialu": "integracyjny"}),
        (2026, {"typ_oddzialu": "dwujęzyczny", "rozszerzenia": ["biologia"]}),
    ],
)
def test_link_mcp_odtwarza_wszystkie_klasy_i_pozwala_resetowac(
    rok, kryteria, monkeypatch
):
    """Liczy się tożsamość wierszy, nie tylko rozmiar strony wysłanej do czatu."""
    from scripts.asystent.oferta import Filtry, filtruj
    from scripts.asystent.serwer import wyszukaj_klasy

    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    filtry = Filtry(**kryteria)
    wynik = wyszukaj_klasy(rok=rok, filtry=filtry, limit=1)
    oczekiwane = filtruj(rok, filtry)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60)
    app.query_params.update(parse_qs(urlsplit(wynik["mapa"]).query))
    for _ in range(2):
        app.run()
        assert not app.exception and not app.error
        assert not app.query_params
        assert int(app.metric[0].value) == wynik["liczba_szkol"]
        klasy = app.dataframe[0].value
        assert Counter(zip(klasy["Szkoła"], klasy["Klasa"])) == Counter(
            zip(oczekiwane["NazwaSzkoly"], oczekiwane["OddzialNazwa"])
        )
    if "bez_rozszerzen" in kryteria:
        assert any("Grupy z wyborem rozszerzeń · 6" in c.value for c in app.caption)
    app.button(key="reset_filters").click().run()
    assert not app.exception and not app.error
    assert len(app.dataframe[0].value) == {2026: 1018, 2025: 1088}[rok]
    assert app.selectbox(key="selected_year").value == rok


def test_link_archiwalny_przybliza_mape_i_nie_przenosi_miasta_na_2026(monkeypatch):
    """Mapa obejmuje szkoły poza Warszawą, a po zmianie roku nie zachowuje filtra."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60)
    app.query_params.update(
        {
            "rok": "2025",
            "szukaj": "1",
            "miejscowosc": "Piaseczno",
            "typ_szkoly": "liceum",
            "rozszerzenia": ["biologia", "chemia"],
        }
    )
    with patch("streamlit_folium.st_folium", return_value={}) as mapa:
        app.run()
        _sprawdz_wynik(app, ["3", "4", "0", "0"])
        assert app.multiselect(key="towns").value == ["Piaseczno"]
        assert any("dla części grup" in w.value for w in app.markdown)
        assert any("Grupy bez informacji o progach — 4" in w.value for w in app.caption)
        assert ".fitBounds(" in mapa.call_args.args[0].get_root().render()
        app.selectbox(key="selected_year").set_value(2026).run()
        assert not app.exception and not app.error
        assert all(w.key != "towns" for w in app.multiselect)
        assert any("tylko Warszawę" in w.value for w in app.info)
        assert set(app.multiselect(key="wanted_subjects").value) == {
            "biologia",
            "chemia",
        }
        assert len(app.dataframe[0].value) == 144
        assert ".fitBounds(" not in mapa.call_args.args[0].get_root().render()


@pytest.mark.parametrize(
    "rok, szkola, nazwa, warunek, przyczyna",
    [
        (2026, "pzo:940", "Witkacego", {"typ_szkoly": "technikum"}, "typ szkoły"),
        (2026, "pzo:940", "Witkacego", {"ranking_do": "1"}, "TOP 1"),
        (2025, "vulcan:173", "Technikum Nr 1", {"ranking_do": "10"}, "TOP 10"),
    ],
)
def test_link_z_wykluczona_szkola_zachowuje_wybor(
    rok, szkola, nazwa, warunek, przyczyna, monkeypatch
):
    """Sprzeczny link nie może pokazać innych szkół, nawet po odświeżeniu mapy."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60)
    app.query_params.update(
        {"rok": str(rok), "szukaj": "1", "szkola": [szkola], **warunek}
    )
    for _ in range(2):
        app.run()
        assert not app.exception and not app.error and not app.query_params
        assert [m.value for m in app.metric[:2]] == ["0", "0"]
        assert not app.dataframe
        (wybrana,) = app.multiselect(key="school_names").value
        assert nazwa in wybrana
        assert len(app.warning) == 1 and przyczyna in app.warning[0].value

    if "typ_szkoly" in warunek:
        app.multiselect(key="school_type").set_value([]).run()
    else:
        app.selectbox(key="ranking_top").set_value(None).run()
    assert not app.exception and not app.error and not app.warning
    assert app.multiselect(key="school_names").value == [wybrana]
    assert app.metric[0].value == "1"
    assert app.dataframe[0].value["Szkoła"].str.contains(nazwa).all()


def test_zmiana_filtra_zachowuje_takze_czesciowo_pasujacy_wybor(monkeypatch):
    """TOP 10 obejmuje Witkacego, a Żeromski ma wrócić po zdjęciu ograniczenia."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60)
    app.query_params.update(
        {"rok": "2026", "szukaj": "1", "szkola": ["pzo:940", "pzo:895"]}
    )
    app.run()
    wybrane = app.multiselect(key="school_names").value
    assert len(wybrane) == 2
    app.selectbox(key="ranking_top").set_value(10).run()
    assert app.multiselect(key="school_names").value == wybrane
    assert app.metric[0].value == "1"
    assert app.dataframe[0].value["Szkoła"].str.contains("Witkacego").all()
    assert len(app.warning) == 1 and "TOP 10" in app.warning[0].value
    assert "część" in app.warning[0].value

    app.selectbox(key="ranking_top").set_value(None).run()
    assert not app.warning and app.metric[0].value == "2"
    app.multiselect(key="school_type").set_value(["technikum"]).run()
    _sprawdz_wynik(app, ["0", "0", "0", "0"])
    assert app.multiselect(key="school_names").value == wybrane
    assert len(app.warning) == 1 and "typ szkoły" in app.warning[0].value
    assert "część" not in app.warning[0].value

    app.button(key="reset_filters").click().run()
    _sprawdz_wynik(app, ["161", "1018", "963", "55"])
    assert not app.multiselect(key="school_names").value and not app.warning


def test_odznaczenie_szkoly_usuwa_ja_takze_z_niedopasowanych_opcji(monkeypatch):
    """Zachowujemy tylko jawny wybór, a podpowiedzi nadal zależą od obu filtrów."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60)
    app.query_params.update(
        {
            "rok": "2026",
            "szukaj": "1",
            "szkola": ["pzo:940"],
            "typ_szkoly": "technikum",
            "ranking_do": "1",
        }
    )
    app.run()
    szkoly = app.multiselect(key="school_names")
    (wybrana,) = szkoly.value
    assert szkoly.options == [wybrana]
    assert len(app.warning) == 1
    assert "typ szkoły" in app.warning[0].value and "TOP 1" in app.warning[0].value

    app.selectbox(key="ranking_top").set_value(None).run()
    app.multiselect(key="school_names").set_value([]).run()
    assert not app.exception and not app.error and not app.warning
    szkoly = app.multiselect(key="school_names")
    assert not szkoly.value and wybrana not in szkoly.options
    assert [m.value for m in app.metric[:2]] == ["44", "206"]


def test_link_mcp_nie_stosuje_czesci_kryteriow_po_bledzie(monkeypatch):
    """Nieznany filtr nie może po cichu zawęzić lub poszerzyć rekomendacji."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60)
    app.query_params.update(
        {
            "rok": "2026",
            "szukaj": "1",
            "ranking_do": "50",
            "rozszerzenia": ["matematyka"],
            "adres": "nie-powtarzaj",
        }
    )
    app.run()
    _sprawdz_wynik(app, ["161", "1018", "963", "55"])
    assert any("niedostępne filtry" in w.value for w in app.warning)
    assert not app.query_params and not app.multiselect(key="wanted_subjects").value
    assert all("nie-powtarzaj" not in w.value for w in app.warning)


def test_polaczenie_ai_dziala_bez_wyboru_i_po_odswiezeniu_mapy(monkeypatch):
    """Publiczny adres nie zależy od hosta mapy ani prywatnych parametrów rodzica."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60)
    app.query_params.update({"adres": "nie-udostepniaj", "punkty": "167"})
    app.run()
    assert not app.get("dialog")
    app.button(key="polacz_ai").click().run()
    app.run()
    assert not app.exception and not app.error
    assert len(app.get("dialog")) == 1
    from scripts.asystent.porownanie import WERSJA_MCP

    assert any(e.label == "Kiedy odświeżyć połączenie?" for e in app.expander)
    assert any(f"MCP {WERSJA_MCP} · Liczba narzędzi: 6" in c.value for c in app.caption)
    assert any("Refresh" in m.value and "Connectors" in m.value for m in app.markdown)
    assert {"ChatGPT", "Claude", "Agent lokalny"} <= {t.label for t in app.tabs}
    teksty = [blok.value for blok in app.code]
    assert "2026" in next(t for t in teksty if "katalog_mcp" in t)
    assert teksty.count("https://licea-warszawa.streamlit.app/~/+/mcp") == 2
    polecenie = next(t for t in teksty if "raw.githubusercontent.com" in t)
    assert polecenie.count("https://") == 1
    assert polecenie.endswith("/pszanser/licea-warszawa/main/docs/polacz-ai.md")
    assert (APLIKACJA.parents[2] / "docs" / "polacz-ai.md").is_file()
    start = next(t for t in teksty if "od czego zacząć" in t)
    assert "Pomóż mi wybrać liceum" in start and "2026" in start
    assert "Zachowaj te kryteria" in next(t for t in teksty if "165 pkt" in t)
    assert any("WOS" in t and "2026" in t and "170 pkt" in t for t in teksty)
    assert any("matematyką bez fizyki" in t and "TOP 50" in t for t in teksty)
    assert any("przykładowych 165 pkt" in t and "2026" in t for t in teksty)
    assert all("nie-udostepniaj" not in t and "167" not in t for t in teksty)


def test_polaczenie_ai_w_porownaniu_zachowuje_rocznik_i_klasy(monkeypatch):
    """Próba z archiwum nie przenosi zaznaczenia ani aktualnego roku do czatu."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60)
    ident = "va213b4daad41799c"
    app.query_params.update({"rok": "2025", "klasa": [ident]})
    app.run()
    przed = [blok.value for blok in app.code]
    app.button(key="polacz_ai").click().run()
    assert not app.exception and not app.error
    assert app.multiselect(key="wybor_klas_2025").value == [ident]
    assert [blok.value for blok in app.code[:2]] == przed
    start = next(t.value for t in app.code if "od czego zacząć" in t.value)
    assert "2025" in next(t.value for t in app.code if "katalog_mcp" in t.value)
    assert "2025" in start and "2026" not in start and ident not in start
    proba = next(blok.value for blok in app.code if "WOS-em" in blok.value)
    assert "2025" in proba and "2026" not in proba and ident not in proba
    assert any(
        "przykładowych 165 pkt" in t.value and "2025" in t.value for t in app.code
    )


def test_raport_zachowuje_zakres_po_odswiezeniu_mapy(monkeypatch):
    """Zdarzenie z mapy tuż po starcie nie powinno zamknąć okna wyników."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60).run()
    app.button(key="wyniki_miasta").click().run()
    assert any("966 z 966" in opis.value for opis in app.caption)
    app.radio(key="zakres_wynikow").set_value("Bez pary w PZO").run()
    app.run()
    assert not app.exception and not app.error
    assert len(app.get("dialog")) == 1
    assert any("3 z 966" in opis.value for opis in app.caption)
    raport = next(t.value for t in app.dataframe if "Grupa w raporcie" in t.value)
    assert raport["Poz. miasta"].tolist() == [928, 953, 981]


def test_minima_lipcowe_widok_bez_wyniku_i_karta_z_mapy(monkeypatch):
    """Weryfikuje prawdziwy identyfikator 1AH i przejście z karty do porównania."""
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    app = AppTest.from_file(str(APLIKACJA), default_timeout=60).run()
    app.selectbox(key="punktacja_lipiec").set_value("Bez wyniku").run()
    assert not app.exception
    assert [m.value for m in app.metric[1:4]] == ["55", "0", "55"]
    assert app.dataframe[0].value["Min. 2026"].isna().all()
    app.button(key="reset_filters").click().run()
    app.selectbox(key="punktacja_lipiec").set_value("Skala 0–200").run()
    assert app.metric[1].value == "805"
    app.number_input(key="minimum_od").set_value(172.30)
    app.number_input(key="minimum_do").set_value(172.30).run()
    assert app.dataframe[0].value["Min. 2026"].eq(172.3).all()
    # AppTest nie wykonuje komponentu JS Folium. Podajemy wynik kliknięcia
    # znacznika Lelewela, a sam znacznik sprawdzamy w przeglądarce.
    app.session_state["pzo_map_selected_school_id"] = "pzo:612"
    app.run()
    assert not app.exception
    assert any("poz. 91" in m.value for m in app.markdown)
    assert ["172,30", "174,40", "178,60"] == [
        m.value for m in app.metric if m.label in ("Minimum", "Mediana", "Maksimum")
    ]
    app.button(key="dodaj_mapa_2026_53591").click().run()
    assert not app.exception
    assert app.multiselect(key="wybor_klas_2026").value == ["53591"]
    assert app.code[0].value == "?rok=2026&klasa=53591"
