import pandas as pd
import pytest

from scripts.data_processing.load_minimum_points import load_min_points


def test_load_min_points(monkeypatch):
    # Przygotowanie przykładowych danych Excel
    mock_excel_data = pd.DataFrame(
        {
            "Minimalna": [150, 160, 170],
            "Nazwa szkoły": ["LO nr 1", "LO nr 2", "LO nr 3"],
            "Nazwa krótka oddziału": ["1A mat-fiz", "1B biol-chem", "1C humanistyczna"],
        }
    )

    # Mockowanie funkcji pd.read_excel
    def mock_read_excel(*args, **kwargs):
        """
        Symuluje funkcję pandas.read_excel dla testów, zwracając przygotowany DataFrame.

        Funkcja sprawdza, czy ścieżka pliku to "test_path.xlsx" oraz czy nagłówek ustawiony jest na 2, po czym zwraca wcześniej zdefiniowany obiekt mock_excel_data.
        """
        assert args[0] == "test_path.xlsx"
        if kwargs.get("header") is None:
            return pd.DataFrame([["opis"] * 3] * 2 + [list(mock_excel_data.columns)])
        assert kwargs.get("header") == 2
        return mock_excel_data

    monkeypatch.setattr(pd, "read_excel", mock_read_excel)

    # Wywołanie testowanej funkcji
    result = load_min_points("test_path.xlsx")

    # Sprawdzenie rezultatów
    assert list(result.columns) == ["Prog_min_klasa", "NazwaSzkoly", "OddzialNazwa"]
    assert result["Prog_min_klasa"].tolist() == [150, 160, 170]
    assert result["NazwaSzkoly"].tolist() == ["LO nr 1", "LO nr 2", "LO nr 3"]
    assert result["OddzialNazwa"].tolist() == [
        "1A mat-fiz",
        "1B biol-chem",
        "1C humanistyczna",
    ]


def test_load_min_points_new_2025_layout(monkeypatch):
    mock_excel_data = pd.DataFrame(
        {
            "Dzielnica": ["Bemowo"],
            "Nazwa szkoły": ["LO nr 1"],
            "Symbol oddziału": ["1A"],
            "Nazwa krótka oddziału": ["1A [O] mat-fiz"],
            "Najmniejsza liczba punktów kandydatów zakwalifikowanych": [151.25],
        }
    )

    def mock_read_excel(*args, **kwargs):
        assert args[0] == "test_2025.xlsx"
        if kwargs.get("header") is None:
            return pd.DataFrame([list(mock_excel_data.columns)])
        assert kwargs.get("header") == 0
        return mock_excel_data

    monkeypatch.setattr(pd, "read_excel", mock_read_excel)

    result = load_min_points("test_2025.xlsx", admission_year=2025)

    assert result["NazwaSzkoly"].tolist() == ["LO nr 1"]
    assert result["OddzialNazwa"].tolist() == ["1A [O] mat-fiz"]
    assert result["Prog_min_klasa"].tolist() == [151.25]
    assert result["SymbolOddzialu"].tolist() == ["1A"]
    assert result["admission_year"].tolist() == [2025]


def test_arkusz_2026_z_dodatkowym_opisem_i_laureatem(tmp_path):
    plik = tmp_path / "wyniki.xlsx"
    dane = pd.DataFrame(
        {
            "Lp": [12],
            "Nazwa szkoły": ["LO"],
            "Nazwa oddziału / grupy rekrutacyjnej": ["1A"],
            "Typ oddziału": ["sportowy"],
            "Min. liczba punktów\n": [212.45],
            "Max. liczba punktów\n": ["Laureat"],
            "Mediana punktów\n": [218.2],
        }
    )
    dane.to_excel(plik, index=False, startrow=3, engine="openpyxl")
    wynik = load_min_points(plik, 2026).iloc[0]
    assert wynik["Lp"] == 12
    assert wynik["TypOddzialuZrodlo"] == "sportowy"
    assert wynik["Prog_min_klasa"] == 212.45
    assert wynik["Prog_max_klasa"] == "Laureat"
    assert wynik["Mediana_klasa"] == 218.2
    assert wynik["admission_year"] == 2026


@pytest.mark.parametrize("kolumna", ["Nazwa szkoły", "Inne dane"])
def test_bledny_arkusz_nie_daje_pustej_tabeli(tmp_path, kolumna):
    plik = tmp_path / "inne.xlsx"
    pd.DataFrame({kolumna: ["LO"]}).to_excel(plik, index=False, engine="openpyxl")
    with pytest.raises(ValueError, match="progów"):
        load_min_points(plik, 2026)
