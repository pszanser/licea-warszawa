"""Odczyt miejskich arkuszy progów zakwalifikowanych z lat 2024–2026."""

from pathlib import Path

import pandas as pd

MIN_POINTS_COLUMN_ALIASES = {
    "Minimalna": "Prog_min_klasa",
    "Najmniejsza liczba punktów kandydatów zakwalifikowanych": "Prog_min_klasa",
    "Nazwa szkoły": "NazwaSzkoly",
    "Nazwa krótka oddziału": "OddzialNazwa",
    "Symbol oddziału": "SymbolOddzialu",
    "Typ szkoły": "TypSzkolyZrodlo",
    "Nazwa oddziału / grupy rekrutacyjnej": "OddzialNazwa",
    "Typ oddziału": "TypOddzialuZrodlo",
    "Min. liczba punktów": "Prog_min_klasa",
    "Max. liczba punktów": "Prog_max_klasa",
    "Mediana punktów": "Mediana_klasa",
}


def _read_min_points_sheet(excel_path: str | Path) -> pd.DataFrame:
    """Znajduje nagłówek pod tytułem raportu lub w pierwszym wierszu."""
    raw = pd.read_excel(excel_path, header=None, nrows=5)
    for numer, wiersz in enumerate(raw.itertuples(index=False, name=None)):
        if "Nazwa szkoły" in {str(wartosc).strip() for wartosc in wiersz}:
            dane = pd.read_excel(excel_path, header=numer)
            dane.columns = [" ".join(str(nazwa).split()) for nazwa in dane.columns]
            return dane
    raise ValueError("Nie znaleziono nagłówka miejskiego arkusza progów punktowych.")


def load_min_points(
    excel_path: str | Path, admission_year: int | None = None
) -> pd.DataFrame:
    """Normalizuje minima, zachowując m.in. tekst „Laureat” w kolumnie maksimum."""
    df_punkty = _read_min_points_sheet(excel_path)
    df_punkty = df_punkty.rename(columns=MIN_POINTS_COLUMN_ALIASES)

    required_columns = ["NazwaSzkoly", "OddzialNazwa", "Prog_min_klasa"]
    missing = [col for col in required_columns if col not in df_punkty.columns]
    if missing:
        raise ValueError(
            f"Brak wymaganych kolumn progów punktowych: {', '.join(missing)}"
        )

    keep_columns = [
        col
        for col in [
            "Prog_min_klasa",
            "NazwaSzkoly",
            "OddzialNazwa",
            "Dzielnica",
            "TypSzkolyZrodlo",
            "SymbolOddzialu",
            "Lp",
            "TypOddzialuZrodlo",
            "Prog_max_klasa",
            "Mediana_klasa",
        ]
        if col in df_punkty.columns
    ]
    df_punkty = df_punkty[keep_columns].copy()
    df_punkty["Prog_min_klasa"] = pd.to_numeric(
        df_punkty["Prog_min_klasa"], errors="coerce"
    )
    df_punkty = df_punkty.dropna(subset=["NazwaSzkoly", "OddzialNazwa"])

    if admission_year is not None:
        df_punkty["admission_year"] = admission_year
    return df_punkty


def main():
    df = load_min_points("data/raw/2024/minimalna_liczba_punktow_2024.xlsx")
    print(df.head())


if __name__ == "__main__":
    main()
