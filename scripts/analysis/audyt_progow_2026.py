"""Porównanie kwietniowej oferty PZO z wynikami kwalifikacji z 20 lipca 2026.

Uruchom z katalogu projektu: python -m scripts.analysis.audyt_progow_2026
Moduł czyta opublikowany skoroszyt aplikacji i nie zmienia danych ani FitScore.
"""

from pathlib import Path

import pandas as pd

from ..data_processing.load_minimum_points import load_min_points
from ..data_processing.wyniki_2026 import MIASTO, porownaj_grupy

APLIKACJA = Path("results/app/licea_warszawa.xlsx")
KATALOG = Path("results/audyt_2026")


def proba_liceow(pary: pd.DataFrame) -> pd.DataFrame:
    """Tylko licea ogólnodostępne wg obu źródeł i odniesienia z 2025 r."""
    return pary.loc[
        pary["TypSzkoly"].eq("liceum")
        & pary["TypOddzialuPzo"].eq("ogólnodostępny")
        & pary["TypOddzialuZrodlo"].eq("ogólnodostępny")
        & pary["RokOdniesienia"].eq(2025)
        & pary["RoznicaPkt"].notna()
    ].copy()


def podsumuj(proba: pd.DataFrame) -> pd.DataFrame:
    """Porównuje lipcowe minima z wartościami dostępnymi przed rekrutacją."""
    dane = proba.assign(
        BladBezwzgledny=proba["RoznicaPkt"].abs(),
        RoznicaOd10=proba["RoznicaPkt"].abs().ge(10),
        MinimumWyzsze=proba["RoznicaPkt"].gt(0),
    )
    return (
        dane.groupby("ProgMatchStatus", dropna=False)
        .agg(
            LiczbaGrup=("RoznicaPkt", "size"),
            RoznicaOd10=("RoznicaOd10", "sum"),
            MinimumWyzsze=("MinimumWyzsze", "sum"),
            MedianaRoznicyBezwzglednej=("BladBezwzgledny", "median"),
        )
        .reset_index()
        .round({"MedianaRoznicyBezwzglednej": 3})
    )


def raport_html(pary: pd.DataFrame) -> str:
    """Osadza publiczne dane w samodzielnym raporcie bez wysyłania zapytań."""
    szablon = (
        Path(__file__).with_name("rekrutacja_2026.html").read_text(encoding="utf-8")
    )
    dane = pary.assign(WProbie=pary.index.isin(proba_liceow(pary).index))
    # Nazwy grup i szkół wczytane z Excela nie mogą zamknąć elementu script.
    rekordy = dane.to_json(orient="records", force_ascii=False).replace("<", r"\u003c")
    return szablon.replace("__DANE_GRUP__", rekordy)


def do_csv(dane: pd.DataFrame) -> pd.DataFrame:
    """Zachowuje polski separator dziesiętny także przy tekście „Laureat”."""
    wynik = dane.copy()
    if "Maksimum2026" in wynik:
        wynik["Maksimum2026"] = (
            wynik["Maksimum2026"].astype("string").str.replace(".", ",", regex=False)
        )
    if "admission_year" in wynik:
        wynik["admission_year"] = wynik["admission_year"].astype("Int64")
    return wynik


def main() -> None:
    """Zapisuje interaktywny raport HTML, szczegóły kontroli i tabelę zbiorczą."""
    klasy = pd.read_excel(APLIKACJA, sheet_name="classes")
    oferta = klasy.loc[klasy["year"].eq(2026)]
    miasto = load_min_points(MIASTO, admission_year=2026)
    pary = porownaj_grupy(oferta, miasto)
    proba = proba_liceow(pary)
    tabela = podsumuj(proba)
    KATALOG.mkdir(exist_ok=True, parents=True)
    (KATALOG / "rekrutacja-2026.html").write_text(raport_html(pary), encoding="utf-8")
    for nazwa, dane in (("grupy", pary), ("licea", proba), ("zestawienie", tabela)):
        do_csv(dane).to_csv(
            KATALOG / f"{nazwa}.csv",
            index=False,
            sep=";",
            decimal=",",
            encoding="utf-8-sig",
        )
    print(pary["Dopasowanie"].value_counts().to_string())
    print(f"Rozbieżny typ oddziału: {pary['InnyTypOddzialu'].sum()}")
    print(f"Minima powyżej 200 pkt: {pary['Minimum2026'].gt(200).sum()}")
    print(f"Porównywalne grupy w liceach: {len(proba)}")
    print(tabela.to_string(index=False))


if __name__ == "__main__":
    main()
