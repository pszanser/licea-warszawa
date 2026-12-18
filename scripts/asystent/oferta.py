"""Wyszukiwanie na migawce używanej przez mapę, niezależne od sesji Streamlit."""

from functools import lru_cache
from threading import Lock
from typing import Annotated, Literal

import pandas as pd
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from scripts.asystent.porownanie import ADRES_APLIKACJI, rekordy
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
Punkty = Annotated[float, Field(ge=0, le=200, allow_inf_nan=False)]
_odczyt = Lock()


class Filtry(BaseModel):
    """Warunki dla jednej klasy. Pomiń pola bez preferencji."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    typ_szkoly: Literal["liceum", "technikum", "branżowa"] | None = None
    dzielnica: Tekst | None = None
    szkola: Tekst | None = Field(
        default=None, description="Fragment nazwy lub id_szkoly z tego rocznika."
    )
    rozszerzenia: list[Tekst] = Field(
        default_factory=list,
        max_length=6,
        description="Wszystkie wymagane, np. wos, historia.",
    )
    bez_rozszerzen: list[Tekst] = Field(default_factory=list, max_length=6)
    pierwszy_jezyk: Tekst | None = None
    poziom_pierwszego: Poziom | None = None
    drugi_jezyk: Tekst | None = None
    poziom_drugiego: Poziom | None = None
    ranking_do: int | None = Field(
        default=None,
        ge=1,
        le=1000,
        description="Najwyższy numer miejsca w rankingu Perspektyw.",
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
    """Sprawdza cały wybór przed zbudowaniem tabeli, bez cichego pomijania klas."""
    if len(klasy) != len(set(klasy)):
        raise ToolError("Wybierz różne klasy.")
    dane, szczegoly = oferta(rok)
    if not set(klasy).issubset(dane["IdPorownania"]):
        raise ToolError(
            "Nieznany identyfikator klasy dla tego rocznika. Użyj wyszukaj_klasy."
        )
    return zestawienie_klas(dane, klasy, szczegoly)


def filtruj(rok: Rok, filtry: Filtry) -> pd.DataFrame:
    """Używa filtrów mapy. Zakres punktów zawsze dotyczy klasy z tego rocznika."""
    klasy, _ = oferta(rok)
    if rok == 2025 and (filtry.poziom_pierwszego or filtry.poziom_drugiego):
        raise ToolError("Oferta 2025 nie rozróżnia poziomów języków. Pomiń poziom.")
    dostepne = {_klucz(p): p for p in get_subjects_from_dataframe(klasy)}

    def przedmioty(nazwy: list[str]) -> list[str]:
        """Nigdy nie pomijaj nierozpoznanego filtra."""
        try:
            return [dostepne[_klucz(nazwa)] for nazwa in nazwy]
        except KeyError:
            raise ToolError(
                f"W {rok} r. wybierz rozszerzenia z listy "
                + ", ".join(dostepne.values())
            ) from None

    if filtry.typ_szkoly:
        klasy = klasy.loc[klasy["TypSzkoly"].eq(filtry.typ_szkoly)]
    if filtry.dzielnica:
        klasy = klasy.loc[klasy["KluczDzielnicy"].eq(_klucz(filtry.dzielnica))]
    if filtry.szkola:
        if filtry.szkola.startswith(("vulcan:", "pzo:")):
            klasy = klasy.loc[klasy["source_school_id"].eq(filtry.szkola)]
        else:
            klasy = klasy.loc[
                klasy["KluczSzkoly"].str.contains(_klucz(filtry.szkola), regex=False)
            ]
    if filtry.minimum_od is not None or filtry.minimum_do is not None:
        dol = filtry.minimum_od if filtry.minimum_od is not None else 0
        gora = filtry.minimum_do if filtry.minimum_do is not None else 200
        if dol > gora:
            raise ToolError("Dolna granica punktów przekracza górną.")
        klasy = klasy.loc[
            klasy["Zasady"].eq(ZWYKLA_SKALA)
            & klasy["MinimumRocznika"].between(dol, gora)
        ]
    return apply_filters_to_classes(
        klasy,
        wanted_subjects=przedmioty(filtry.rozszerzenia),
        avoided_subjects=przedmioty(filtry.bez_rozszerzen),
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
        "OddzialNazwa": "klasa",
        "PrzedmiotyRozszerzone": "rozszerzenia_w_ofercie",
        "MinimumRocznika": "minimum_klasy",
        "Zasady": "punktacja",
    }
    dane = klasy[list(pola)].rename(columns=pola)
    dane["link"] = [
        link_porownania(ADRES_APLIKACJI, rok, [ident]) for ident in dane["id_klasy"]
    ]
    return rekordy(dane)
