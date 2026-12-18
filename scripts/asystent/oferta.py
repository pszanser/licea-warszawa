"""Wyszukiwanie na migawce używanej przez mapę, niezależne od sesji Streamlit."""

import re
from functools import lru_cache
from threading import Lock
from typing import Annotated, Literal

import pandas as pd
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from scripts.asystent.porownanie import ADRES_APLIKACJI, rekordy
from scripts.asystent.prezentacja import opis_profilu
from scripts.config.constants import SKROTY_PRZEDMIOTOW
from scripts.data_processing.profile_klas import etykieta
from scripts.data_processing.wyniki_2026 import (
    BRAK_WYNIKU,
    OSOBNE_ZASADY,
    PLIK_WYNIKOW,
    ZWYKLA_SKALA,
    dolacz_wyniki,
    wczytaj_wyniki,
)
from scripts.pipeline import ascii_key
from scripts.visualization.generate_map import (
    APP_DATA_FILE,
    apply_filters_to_classes,
    get_subjects_from_dataframe,
    load_classes_data,
)
from scripts.visualization.porownanie import (
    identyfikatory_klas,
    link_porownania,
    zestawienie_klas,
)

Rok = Literal[2025, 2026]
Tekst = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Poziom = Literal["kontynuacja", "od podstaw", "dwujęzyczny"]
Punkty = Annotated[float, Field(ge=0, le=200, allow_inf_nan=False, strict=True)]
_odczyt = Lock()


class Filtry(BaseModel):
    """Warunki dla jednej klasy. Pomiń pola bez preferencji."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    typ_szkoly: Literal["liceum", "technikum", "branżowa"] | None = None
    dzielnica: Tekst | None = None
    szkola: Tekst | None = Field(
        default=None,
        description="Fragment nazwy, numer liceum (np. 37 LO, XXXVII LO), Witkacy lub id_szkoly z tego rocznika.",
    )
    rozszerzenia: list[Tekst] = Field(
        default_factory=list,
        max_length=6,
        description="Wszystkie razem, np. matematyka, wos, historia sztuki. W potwierdzonej puli muszą zmieścić się w dozwolonym wyborze.",
    )
    bez_rozszerzen: list[Tekst] = Field(
        default_factory=list,
        max_length=6,
        description="Pomiń te przedmioty. Dopuszczaj klasę z wyborem, jeżeli da się ich uniknąć.",
    )
    pierwszy_jezyk: Tekst | None = None
    poziom_pierwszego: Poziom | None = None
    drugi_jezyk: Tekst | None = None
    poziom_drugiego: Poziom | None = None
    ranking_do: int | None = Field(
        default=None,
        ge=1,
        le=1000,
        description="TOP N warszawskich liceów według Perspektyw. Najnowsza dostępna pozycja szkoły, rok_rankingu może się różnić od roku oferty.",
    )
    minimum_od: Punkty | None = None
    minimum_do: Punkty | None = Field(
        default=None,
        description="Górna granica minimum klasy w roku oferty, wyłącznie skala 0–200.",
    )


def _klucz(tekst: str) -> str:
    """Pozwala wpisać m.in. Żoliborz i Śródmieście bez polskich znaków."""
    wynik = ascii_key(tekst.casefold().replace("ł", "l"))
    if not wynik:
        raise ToolError("Wpisz nazwę zawierającą litery lub cyfry.")
    return wynik


def _numer_liceum(tekst: str) -> str | None:
    """Rozpoznaje numer podany przy LO. Nie zamienia dowolnych cyfr z nazwy."""
    wzor = r"([0-9]{1,3}|[ivxlcdm]+)"
    typ = r"(?:lo|liceum(?: ogolnoksztalcace)?)"
    trafienie = re.fullmatch(rf"{wzor} *{typ}", tekst) or re.fullmatch(
        rf"{typ} *(?:nr *)?{wzor}", tekst
    )
    if not trafienie:
        return None
    numer = trafienie[1]
    if not numer.isdigit():
        return numer
    # Dla numerów od 1 do 999 wystarczają trzy pozycje dziesiętne.
    setki, dziesiatki, jednosci = map(int, numer.zfill(3))
    return (
        ("", "c", "cc", "ccc", "cd", "d", "dc", "dcc", "dccc", "cm")[setki]
        + ("", "x", "xx", "xxx", "xl", "l", "lx", "lxx", "lxxx", "xc")[dziesiatki]
        + ("", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix")[jednosci]
    )


def _szkola(klasy: pd.DataFrame, tekst: str) -> pd.Series:
    """Szuka po ID, numerze lub fragmencie nazwy. Numer pasuje tylko w całości."""
    if tekst.startswith(("vulcan:", "pzo:")):
        return klasy["source_school_id"].eq(tekst)
    klucz = _klucz(tekst)
    nazwy = klasy["KluczSzkoly"]
    numer = _numer_liceum(klucz)
    if numer is not None:
        return nazwy.str.startswith((f"{numer} liceum ", f"{numer} lo "))
    maska = nazwy.str.contains(klucz, regex=False)
    if klucz == "witkacy":
        maska |= nazwy.str.contains("witkacego", regex=False)
    elif klucz.endswith(("ska", "cka")):
        maska |= nazwy.str.contains(klucz[:-1] + "iej", regex=False)
    return maska


@lru_cache(maxsize=2)
def _wczytaj(
    rok: Rok, wersja: int, wersja_miasta: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Pamięta najwyżej dwa roczniki. Zmiana któregokolwiek pliku odświeża wynik."""
    klasy = load_classes_data(APP_DATA_FILE, year=rok)
    if klasy is None or klasy.empty or klasy["source_school_id"].isna().any():
        raise ValueError("Brak pełnej oferty dla podanego roku.")
    klasy["IdPorownania"] = identyfikatory_klas(klasy, rok)
    szczegoly = pd.DataFrame()
    if rok == 2026:
        klasy, _ = dolacz_wyniki(klasy, wczytaj_wyniki(PLIK_WYNIKOW))
        klasy["MinimumRocznika"] = klasy["Minimum2026"]
        klasy["Zasady"] = klasy["Punktacja2026"]
        szczegoly = pd.read_excel(
            APP_DATA_FILE,
            sheet_name="class_details",
            usecols=[
                "year",
                "source_class_id",
                "PrzedmiotyPunktowane",
                "OpisOddzialuMarkdown",
            ],
        )
        szczegoly = szczegoly.loc[szczegoly["year"].eq(rok)]
    else:
        # Jeden z progów widocznych w ofercie 2025 jest odniesieniem z 2024 r.
        wynik = klasy["Prog_min_klasa"].where(klasy["threshold_year"].eq(rok))
        klasy["MinimumRocznika"] = wynik
        klasy["Zasady"] = OSOBNE_ZASADY
        klasy.loc[klasy["TypOddzialu"].eq("O") & wynik.between(0, 200), "Zasady"] = (
            ZWYKLA_SKALA
        )
        klasy.loc[wynik.isna(), "Zasady"] = BRAK_WYNIKU
    klasy["KluczSzkoly"] = klasy["NazwaSzkoly"].map(_klucz)
    klasy["KluczDzielnicy"] = klasy["Dzielnica"].map(_klucz, na_action="ignore")
    # W archiwum sześć szkół ma różne dzielnice w ofertach klas. Wartość
    # szkoły nie może zależeć od pierwszej klasy na stronie wyszukiwania.
    dzielnice = klasy.groupby("source_school_id")["Dzielnica"]
    klasy["DzielnicaSzkoly"] = dzielnice.transform("first").where(
        dzielnice.transform("nunique").eq(1)
    )
    return klasy, szczegoly


def oferta(rok: Rok) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Zapobiega równoczesnemu parsowaniu Excela i nie ujawnia ścieżek serwera."""
    with _odczyt:
        try:
            return _wczytaj(
                rok,
                APP_DATA_FILE.stat().st_mtime_ns,
                PLIK_WYNIKOW.stat().st_mtime_ns if rok == 2026 else 0,
            )
        except (OSError, KeyError, ValueError) as blad:
            raise ToolError(
                f"Nie udało się odczytać i zweryfikować danych za {rok}."
            ) from blad


def porownanie(rok: Rok, klasy: list[str]) -> pd.DataFrame:
    """Udostępnia tabelę z nagłówkami porównywarki."""
    return tabele_porownania(rok, klasy)[1]


def tabele_porownania(rok: Rok, klasy: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sprawdza cały wybór przed zbudowaniem tabeli, bez cichego pomijania klas."""
    if len(klasy) != len(set(klasy)):
        raise ToolError("Wybierz różne klasy.")
    dane, szczegoly = oferta(rok)
    if not set(klasy).issubset(dane["IdPorownania"]):
        raise ToolError(
            "Nieznany identyfikator klasy dla tego rocznika. Użyj wyszukaj_klasy."
        )
    return dane, zestawienie_klas(dane, klasy, szczegoly)


def nazwy_przedmiotow(klasy: pd.DataFrame, nazwy: list[str]) -> list[str]:
    """Zwraca wyłącznie nazwy z publicznego słownika mapy, również do linków."""
    if not nazwy:
        return []
    przedmioty = get_subjects_from_dataframe(klasy)
    dostepne = {
        _klucz(wariant): p
        for p in przedmioty
        for wariant in (
            p,
            SKROTY_PRZEDMIOTOW[p],
            etykieta(p),
            etykieta(p).replace("j. ", "język "),
        )
    }
    try:
        return list(dict.fromkeys(dostepne[_klucz(nazwa)] for nazwa in nazwy))
    except KeyError:
        raise ToolError(
            "Wybierz rozszerzenia z listy " + ", ".join(przedmioty)
        ) from None


def filtruj(rok: Rok, filtry: Filtry) -> pd.DataFrame:
    """Używa filtrów mapy. Zakres punktów zawsze dotyczy klasy z tego rocznika."""
    return wyszukiwanie(rok, filtry)[1]


def wyszukiwanie(rok: Rok, filtry: Filtry | None) -> tuple[Filtry, pd.DataFrame]:
    """Udostępnia te same nazwy przedmiotów filtrowi, statystykom i linkowi."""
    filtry = filtry or Filtry()
    klasy, _ = oferta(rok)
    if rok == 2025 and (filtry.poziom_pierwszego or filtry.poziom_drugiego):
        raise ToolError("Oferta 2025 nie rozróżnia poziomów języków. Pomiń poziom.")
    szukane = nazwy_przedmiotow(klasy, filtry.rozszerzenia)
    unikane = nazwy_przedmiotow(klasy, filtry.bez_rozszerzen)

    if filtry.typ_szkoly:
        klasy = klasy.loc[klasy["TypSzkoly"].eq(filtry.typ_szkoly)]
    if filtry.dzielnica:
        klasy = klasy.loc[klasy["KluczDzielnicy"].eq(_klucz(filtry.dzielnica))]
    if filtry.szkola:
        klasy = klasy.loc[_szkola(klasy, filtry.szkola)]
    if filtry.minimum_od is not None or filtry.minimum_do is not None:
        dol = filtry.minimum_od if filtry.minimum_od is not None else 0
        gora = filtry.minimum_do if filtry.minimum_do is not None else 200
        if dol > gora:
            raise ToolError("Dolna granica punktów przekracza górną.")
        klasy = klasy.loc[
            klasy["Zasady"].eq(ZWYKLA_SKALA)
            & klasy["MinimumRocznika"].between(dol, gora)
        ]
    warunki = filtry.model_copy(
        update={"rozszerzenia": szukane, "bez_rozszerzen": unikane}
    )
    return warunki, apply_filters_to_classes(
        klasy,
        wanted_subjects=szukane,
        avoided_subjects=unikane,
        max_ranking_poz=filtry.ranking_do,
        min_class_points=None,
        max_class_points=None,
        first_languages=(
            [filtry.pierwszy_jezyk.casefold()] if filtry.pierwszy_jezyk else None
        ),
        first_language_levels=(
            [filtry.poziom_pierwszego] if filtry.poziom_pierwszego else None
        ),
        second_languages=(
            [filtry.drugi_jezyk.casefold()] if filtry.drugi_jezyk else None
        ),
        second_language_levels=(
            [filtry.poziom_drugiego] if filtry.poziom_drugiego else None
        ),
    )


def lista_klas(klasy: pd.DataFrame, rok: Rok) -> list[dict[str, object]]:
    """Ogranicza wynik wyszukiwarki do pól potrzebnych przy wyborze klasy."""
    pola = {
        "IdPorownania": "id_klasy",
        "source_school_id": "id_szkoly",
        "NazwaSzkoly": "szkola",
        "Dzielnica": "dzielnica",
        "RankingPoz": "ranking",
        "RankingRok": "rok_rankingu",
        "OddzialNazwa": "klasa",
        "PrzedmiotyRozszerzone": "rozszerzenia_w_ofercie",
        "MinimumRocznika": "minimum_klasy",
        "Zasady": "punktacja",
    }
    dane = klasy[list(pola)].rename(columns=pola)
    dane["link"] = [
        link_porownania(ADRES_APLIKACJI, rok, [ident]) for ident in dane["id_klasy"]
    ]
    return [
        {**wpis, **opis_profilu(klasa)}
        for wpis, (_, klasa) in zip(rekordy(dane), klasy.iterrows(), strict=True)
    ]
