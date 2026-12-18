"""Spójność filtrów po odczycie starszej migawki i po przebudowie."""

import pandas as pd

from scripts.data_processing.rozszerzenia import uzupelnij_rozszerzenia
from scripts.pipeline import add_common_class_columns
from scripts.visualization.generate_map import get_subjects_from_dataframe
from scripts.visualization.generate_visuals import add_profile_column
from scripts.visualization.plots import get_top_subjects


def test_przedmioty_nie_wynikaja_z_samej_nazwy_ani_jezykow_obcych():
    klasy = pd.DataFrame(
        {
            "OddzialNazwa": [
                "1A [O] hist-pol-wos (ang-wł)",
                "1C[D]h - (D) - hist.szt. (ang)",
                "1D",
                "1E",
            ],
            "OddzialNazwaPzo": [None, "1C[D]h - (D) - hist.szt. (ang)", "1D", "1E"],
            "PrzedmiotyRozszerzone": [
                "historia język polski wiedza o społeczeństwie",
                "historia sztuki, j. polski",
                "historia, historia sztuki, WOS",
                "filozofia, j. włoski, j. łaciński i kultura antyczna",
            ],
            "JezykiObce": ["angielski włoski", "angielski", "angielski", "francuski"],
        },
        index=[1, 4, 9, 21],
    )
    wynik = add_common_class_columns(klasy)
    assert wynik["wos"].tolist() == [1, 0, 1, 0]
    assert wynik["historia"].tolist() == [1, 0, 1, 0]
    assert wynik["historia sztuki"].tolist() == [0, 1, 1, 0]
    assert wynik["włoski"].tolist() == [0, 0, 0, 1]
    assert wynik["łaciński i kultura antyczna"].tolist() == [0, 0, 0, 1]
    assert not wynik["angielski"].any()
    assert wynik.at[1, "Profil"] == "hist-pol-wos"
    assert wynik.at[4, "Profil"] == "pol-hist.szt."
    assert wynik.at[21, "filozofia"] == 1
    assert "wos" in get_subjects_from_dataframe(wynik)
    assert "angielski" not in get_top_subjects(wynik, 10)
    assert "Profil" not in klasy


def test_odczyt_migawki_naprawia_puste_profile_i_bledne_flagi():
    klasy = pd.DataFrame(
        {
            "OddzialNazwaPzo": ["1AH", "1PT", "1A", "1B"],
            "Profil": [None, None, "n -", None],
            "wos": [0, 0, 0, 0],
            "historia": [0, 0, 1, 0],
            "Zawod": [None, "Technik informatyk", None, None],
            "PrzedmiotyRozszerzone": [
                "matematyka, wiedza  o społeczeństwie",
                "j. angielski",
                "historia sztuki",
                None,
            ],
        }
    )
    wynik = klasy.copy()
    add_profile_column(wynik)
    assert wynik["Profil"].iloc[:3].tolist() == [
        "mat-wos",
        "Technik informatyk",
        "hist.szt.",
    ]
    assert pd.isna(wynik.at[3, "Profil"])
    assert wynik.at[0, "wos"] == 1
    assert wynik.at[1, "angielski"] == 1
    assert wynik.at[2, "historia"] == 0
    assert wynik.at[2, "historia sztuki"] == 1
    pd.testing.assert_series_equal(
        wynik["PrzedmiotyRozszerzone"], klasy["PrzedmiotyRozszerzone"]
    )
    ponownie = wynik.copy()
    uzupelnij_rozszerzenia(ponownie)
    pd.testing.assert_frame_equal(ponownie, wynik)


def test_bez_tekstu_zachowaj_dotychczasowe_flagi_i_pomin_brakujace():
    klasy = pd.DataFrame({"fizyka": [1, None], "historia": [0, 0]})
    uzupelnij_rozszerzenia(klasy)
    assert klasy["fizyka"].tolist() == [1, 0]
    assert klasy.at[0, "Profil"] == "fiz"
    assert pd.isna(klasy.at[1, "Profil"])
    assert get_top_subjects(klasy, 10) == ["fizyka"]
