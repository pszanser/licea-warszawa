"""Link do mapy z publicznymi kryteriami. Bez stanu sesji i wyniku ucznia."""

from urllib.parse import urlencode

import pandas as pd

from scripts.asystent.oferta import Filtry, Rok
from scripts.asystent.porownanie import ADRES_APLIKACJI
from scripts.visualization.generate_map import dzielnice_szkol, miejscowosci_szkol

_JEZYKI = {
    "pierwszy_jezyk": ("first_languages", "first_languages"),
    "drugi_jezyk": ("second_languages", "second_languages"),
    "poziom_pierwszego": ("first_language_levels", "first_levels"),
    "poziom_drugiego": ("second_language_levels", "second_levels"),
}


def link_wynikow(rok: Rok, filtry: Filtry, klasy: pd.DataFrame) -> str | None:
    """Przekazuje cały filtr przed paginacją. Swobodny tekst zastępuje wartościami z oferty."""
    if klasy.empty:
        return None
    parametry: dict[str, object] = {"rok": rok, "szukaj": 1}
    for pole in ("rozszerzenia", "bez_rozszerzen"):
        nazwy = getattr(filtry, pole)
        if nazwy:
            parametry[pole] = nazwy
    if filtry.szkola:
        parametry["szkola"] = sorted(klasy["source_school_id"].unique())
    if filtry.typ_oddzialu:
        parametry["typ_oddzialu"] = sorted(klasy["TypOddzialu"].dropna().unique())
    if filtry.miejscowosc and rok == 2025:
        parametry["miejscowosc"] = sorted(miejscowosci_szkol(klasy).dropna().unique())
    if filtry.dzielnica:
        parametry["dzielnica"] = sorted(dzielnice_szkol(klasy).unique())
    for pole in ("typ_szkoly", "ranking_do", "minimum_od", "minimum_do", *_JEZYKI):
        wartosc = getattr(filtry, pole)
        if wartosc is not None:
            parametry[pole] = (
                wartosc.casefold() if isinstance(wartosc, str) else wartosc
            )
    return ADRES_APLIKACJI + "?" + urlencode(parametry, doseq=True)


def ustawienia_z_linku(
    parametry: dict[str, list[str]],
    klasy: pd.DataFrame,
    przedmioty: list[str],
    jezyki: dict[str, list[str]],
    etykiety: pd.Series,
) -> dict[str, object]:
    """Sprawdza wszystkie wartości przed ustawieniem któregokolwiek widżetu."""
    if parametry.get("szukaj") != ["1"] or len(parametry.get("rok", [])) != 1:
        raise ValueError("Niepełny link")
    rok = int(parametry["rok"][0])
    if rok not in (2025, 2026) or not klasy["year"].eq(rok).all():
        raise ValueError("Niepoprawny rok")
    opcje = {
        "rozszerzenia": ("wanted_subjects", przedmioty),
        "bez_rozszerzen": ("avoided_subjects", przedmioty),
        "typ_szkoly": ("school_type", ["liceum", "technikum", "branżowa"]),
        "typ_oddzialu": (
            "class_types",
            klasy["TypOddzialu"].dropna().unique().tolist(),
        ),
        "dzielnica": ("districts", dzielnice_szkol(klasy).unique().tolist()),
        **{
            pole: (widzet, jezyki.get(klucz, []))
            for pole, (widzet, klucz) in _JEZYKI.items()
        },
    }
    if rok == 2025:
        opcje["miejscowosc"] = (
            "towns",
            miejscowosci_szkol(klasy).dropna().unique().tolist(),
        )
    dozwolone = {
        "rok",
        "szukaj",
        "szkola",
        "ranking_do",
        "minimum_od",
        "minimum_do",
        *opcje,
    }
    if set(parametry) - dozwolone:
        raise ValueError("Nieznany filtr")
    ustawienia: dict[str, object] = {}
    for pole, (widzet, wartosci) in opcje.items():
        if pole in parametry:
            wybor = list(dict.fromkeys(parametry[pole]))
            if not wybor or not set(wybor).issubset(wartosci):
                raise ValueError("Nieznana wartość")
            ustawienia[widzet] = wybor
    if "szkola" in parametry:
        ids = set(parametry["szkola"])
        if not ids or not ids.issubset(etykiety.index):
            raise ValueError("Nieznana szkoła")
        ustawienia["school_names"] = sorted(etykiety.loc[list(ids)])
    if "ranking_do" in parametry:
        (miejsce,) = parametry["ranking_do"]
        if not 1 <= int(miejsce) <= 1000:
            raise ValueError("Ranking poza zakresem")
        ustawienia["ranking_top"] = int(miejsce)
    progi = {}
    for pole in ("minimum_od", "minimum_do"):
        if pole in parametry:
            (tekst,) = parametry[pole]
            wartosc = float(tekst)
            if not 0 <= wartosc <= 200:
                raise ValueError("Wynik poza skalą")
            progi[pole] = wartosc
    if progi.get("minimum_od", 0) > progi.get("minimum_do", 200):
        raise ValueError("Odwrócony zakres")
    if progi and rok == 2026:
        if "Minimum2026" not in klasy:
            raise ValueError("Brak wyników 2026")
        ustawienia["punktacja_lipiec"] = "Skala 0–200"
        ustawienia.update(progi)
    if progi and rok == 2025:
        ustawienia.update({pole + "_2025": liczba for pole, liczba in progi.items()})
    return ustawienia
