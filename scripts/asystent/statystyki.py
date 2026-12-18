"""Statystyki oferty i porównanie punktów bez nadawania szans przyjęcia."""

from collections import defaultdict
from decimal import Decimal
from typing import Annotated, Literal

import pandas as pd
from pydantic import Field

from scripts.asystent.oferta import Filtry
from scripts.asystent.prezentacja import opis_profilu, strona
from scripts.data_processing.profile_klas import plan_klasy, przedmioty
from scripts.data_processing.wyniki_2026 import ZWYKLA_SKALA
from scripts.visualization.generate_map import split_semicolon_values

Grupowanie = Literal[
    "szkola",
    "dzielnica",
    "miejscowosc",
    "typ_oddzialu",
    "rozszerzenia",
    "zestaw_rozszerzen",
    "rozszerzenie",
    "model_wyboru",
    "kompletnosc_danych",
    "jezyk",
    "pierwszy_jezyk",
    "drugi_jezyk",
    "przedzial_rankingowy",
]
Statystyka = Literal[
    "liczba_klas",
    "liczba_szkol",
    "liczba_miejsc",
    "minimum",
    "mediana",
    "percentyl_25",
    "percentyl_75",
    "maksimum",
]
Statystyki = Annotated[list[Statystyka], Field(min_length=1, max_length=8)]
KWANTYLE = {
    "minimum": 0.0,
    "percentyl_25": 0.25,
    "mediana": 0.5,
    "percentyl_75": 0.75,
    "maksimum": 1.0,
}


def miary(klasy: pd.DataFrame, pola: Statystyki | None = None) -> dict[str, object]:
    """Liczy statystyki minimum na klasę, z brakami i jawnym mianownikiem."""
    wyniki = klasy.loc[klasy["Zasady"].eq(ZWYKLA_SKALA), "MinimumRocznika"].dropna()
    dane: dict[str, object] = {"klasy_w_skali_0_200": len(wyniki)}
    if not pola or "liczba_klas" in pola:
        dane["liczba_klas"] = len(klasy)
    if not pola or "liczba_szkol" in pola:
        dane["liczba_szkol"] = klasy["source_school_id"].nunique()
    if not pola or "liczba_miejsc" in pola:
        miejsca = pd.to_numeric(klasy["LiczbaMiejsc"], errors="coerce")
        miejsca = miejsca.where(miejsca.ge(0) & miejsca.mod(1).eq(0))
        braki = int(miejsca.isna().sum())
        dane["liczba_miejsc"] = None if braki else int(miejsca.sum())
        dane["klasy_bez_liczby_miejsc"] = braki
        if braki:
            dane["znane_miejsca"] = (
                int(miejsca.sum()) if miejsca.notna().any() else None
            )
    wybrane = {k: q for k, q in KWANTYLE.items() if not pola or k in pola}
    if wybrane:
        wartosci = wyniki.quantile(list(wybrane.values())) if not wyniki.empty else None
        for nazwa, q in wybrane.items():
            dane[nazwa] = None if wartosci is None else round(float(wartosci.loc[q]), 6)
    return dane


def _etykiety(k: pd.Series, pole: Grupowanie, filtry: Filtry) -> list[str]:
    """Grupuje po ID szkoły, a język policzy raz nawet przy kilku poziomach."""
    if pole == "szkola":
        return [k["source_school_id"]]
    if pole in {"dzielnica", "miejscowosc", "typ_oddzialu"}:
        kolumna = {
            "dzielnica": "Dzielnica",
            "miejscowosc": "MiejscowoscSzkoly",
            "typ_oddzialu": "TypOddzialu",
        }[pole]
        return [k[kolumna]] if pd.notna(k[kolumna]) else []
    if pole in {"model_wyboru", "kompletnosc_danych"}:
        return [str(opis_profilu(k)[pole])]
    if pole == "przedzial_rankingowy":
        if pd.isna(k["RankingPoz"]) or pd.isna(k["RankingRok"]):
            return ["bez rankingu"]
        miejsce = int(k["RankingPoz"])
        pasmo = next(
            (
                etykieta
                for g, etykieta in [
                    (10, "1–10"),
                    (25, "11–25"),
                    (50, "26–50"),
                    (100, "51–100"),
                ]
                if miejsce <= g
            ),
            "powyżej 100",
        )
        return [f"{int(k['RankingRok'])} · {pasmo}"]
    if pole in {"jezyk", "pierwszy_jezyk", "drugi_jezyk"}:
        kolumna = {
            "jezyk": "JezykiWszystkieNorm",
            "pierwszy_jezyk": "JezykiPierwszeNorm",
            "drugi_jezyk": "JezykiDrugieNorm",
        }[pole]
        return sorted(split_semicolon_values(k[kolumna]))
    plan = plan_klasy(k)
    if pole == "rozszerzenie":
        if not plan or not plan.ile:
            return przedmioty(k)
        szukane, unikane = set(filtry.rozszerzenia), set(filtry.bez_rozszerzen)
        return [
            p for p in (*plan.stale, *plan.opcje) if plan.pasuje(szukane | {p}, unikane)
        ]
    if plan and plan.ile:
        return [
            f"{', '.join(plan.stale)} + {plan.ile} z puli ({', '.join(plan.opcje)})"
        ]
    lista = przedmioty(k)
    return [", ".join(lista)] if lista else []


def grupy(
    klasy: pd.DataFrame,
    pole: Grupowanie,
    pola: Statystyki | None,
    pomin: int,
    limit: int,
    filtry: Filtry,
) -> dict[str, object]:
    """Stronicuje gotowe grupy, nigdy wejściowe wiersze ani pojedyncze szkoły."""
    indeksy: dict[str, list[int]] = defaultdict(list)
    for i, (_, k) in enumerate(klasy.iterrows()):
        for nazwa in _etykiety(k, pole, filtry) or ["brak danych"]:
            indeksy[nazwa].append(i)
    kolejnosc = sorted(indeksy, key=lambda n: (-len(indeksy[n]), n))
    rekordy = []
    for nazwa in kolejnosc[pomin : pomin + limit]:
        grupa = klasy.iloc[indeksy[nazwa]]
        wpis = {"grupa": nazwa, **miary(grupa, pola)}
        if pole == "szkola":
            wpis.update(id_szkoly=nazwa, grupa=grupa["NazwaSzkoly"].iloc[0])
        rekordy.append(wpis)
    wynik: dict[str, object] = {
        "grupuj_po": pole,
        "liczba_grup": len(indeksy),
        "grupy": rekordy,
        **strona(len(indeksy), pomin, limit),
    }
    if pole in {"rozszerzenie", "jezyk", "pierwszy_jezyk", "drugi_jezyk"}:
        wynik["uwaga_grupy"] = (
            "Klasa może oferować kilka wariantów. Liczymy raz w każdej grupie, także opcje do wyboru. Nie sumuj grup."
        )
    if pole in {"model_wyboru", "kompletnosc_danych"}:
        wynik["uwaga_grupy"] = (
            "Liczymy zasady potwierdzone w opisach lub źródłach szkół. "
            "Sama lista przedmiotów nie przesądza, czy są obowiązkowe."
        )
    return wynik


def remis_na_granicy(klasy: pd.DataFrame, pomin: int, limit: int) -> dict[str, object]:
    """Sygnalizuje równą odległość od minimum po obu stronach końca strony."""
    koniec = pomin + limit
    odleglosci = klasy["_odleglosc"]
    if koniec >= len(klasy) or odleglosci.iloc[koniec - 1] != odleglosci.iloc[koniec]:
        return {"remis_na_granicy": False}
    odleglosc = odleglosci.iloc[koniec]
    rowne = odleglosci.eq(odleglosc)
    return {
        "remis_na_granicy": True,
        "remis": {
            "odleglosc_od_minimum": float(odleglosc),
            "liczba_grup": int(rowne.sum()),
            "na_kolejnych_stronach": int(rowne.iloc[koniec:].sum()),
            "kolejnosc": "Przy tej samej odległości decyduje ranking, potem id_klasy. Podaj też liczbę równie bliskich grup poza stroną.",
        },
    }


def dopasowanie(klasy: pd.DataFrame, punkty: float, margines: float) -> pd.DataFrame:
    """Porządkuje według odległości od minimum klasy z tego samego roku."""
    dane = klasy.loc[
        klasy["Zasady"].eq(ZWYKLA_SKALA) & klasy["MinimumRocznika"].notna()
    ].copy()
    # Odejmij zapis dziesiętny, aby np. 165 − 164,95 było dokładnie na granicy 0,05.
    wynik = Decimal(str(punkty))

    def roznice(kolumna: str) -> pd.Series:
        """Zachowuje również różnicę mniejszą niż milionowa część punktu."""
        return (
            dane[kolumna]
            .map(lambda x: float(wynik - Decimal(str(x))), na_action="ignore")
            .astype(float)
        )

    dane["roznica_minimum"] = roznice("MinimumRocznika")
    dane["mediana_klasy"] = dane["Mediana2026"] if "Mediana2026" in dane else None
    dane["roznica_mediana"] = roznice("Mediana2026") if "Mediana2026" in dane else None
    dane["pasmo"] = "w_marginesie"
    dane.loc[dane["roznica_minimum"] > margines, "pasmo"] = "powyzej"
    dane.loc[dane["roznica_minimum"] < -margines, "pasmo"] = "ponizej"
    dane["_odleglosc"] = dane["roznica_minimum"].abs()
    return dane.sort_values(["_odleglosc", "RankingPoz", "IdPorownania"])
