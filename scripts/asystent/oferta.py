"""Wyszukiwanie na migawce używanej przez mapę, niezależne od sesji Streamlit."""

import re
from collections.abc import Callable
from functools import lru_cache
from threading import Lock
from typing import Annotated, Literal

import pandas as pd
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from scripts.asystent.porownanie import ADRES_APLIKACJI, rekordy
from scripts.asystent.prezentacja import objasnienie_punktacji, opis_profilu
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
from scripts.pipeline import (
    LANGUAGE_DISPLAY_BY_TOKEN,
    LANGUAGE_MATCH_ALIASES,
    ascii_key,
)
from scripts.visualization.generate_map import (
    APP_DATA_FILE,
    apply_filters_to_classes,
    dzielnice_szkol,
    get_subjects_from_dataframe,
    load_classes_data,
    miejscowosci_szkol,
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
    typ_szkoly: Literal["liceum", "technikum", "branżowa"] | None = Field(
        default=None,
        description="Dla samych liceów podaj liceum. Bez tego filtra uwzględniamy wszystkie typy szkół.",
    )
    typ_oddzialu: Tekst | None = Field(
        default=None,
        description="Np. ogólnodostępny, dwujęzyczny, międzynarodowy, integracyjny, sportowy, mistrzostwa sportowego. Typ oddziału i poziom języka są osobnymi filtrami. Dostępne nazwy zwraca grupuj_po='typ_oddzialu'.",
    )
    miejscowosc: Tekst | None = Field(
        default=None,
        description="Miejscowość szkoły. W 2026 tylko Warszawa. W 2025 również wybrane inne miejscowości, np. Piaseczno. Nie wpisuj adresu.",
    )
    dzielnica: Tekst | None = Field(
        default=None,
        description="Dzielnica Warszawy, np. Mokotów. W 2025 możesz wybrać 'brak danych'. Dla innych miast użyj miejscowosc.",
    )
    szkola: Tekst | None = Field(
        default=None,
        description="Fragment nazwy, numer liceum (np. 37 LO, XXXVII LO), Witkacy lub id_szkoly z tego rocznika.",
    )
    rozszerzenia: list[Tekst] = Field(
        default_factory=list,
        max_length=6,
        description='Wszystkie razem. Dla mat-fiz podaj ["matematyka", "fizyka"]. W puli muszą zmieścić się w dozwolonym wyborze.',
    )
    bez_rozszerzen: list[Tekst] = Field(
        default_factory=list,
        max_length=6,
        description="Pomiń te przedmioty. Dopuszczaj klasę z wyborem, jeżeli da się ich uniknąć.",
    )
    pierwszy_jezyk: Tekst | None = Field(
        default=None,
        description="I język obcy, np. angielski. Rozszerzenie podaj osobno.",
    )
    poziom_pierwszego: Poziom | None = None
    drugi_jezyk: Tekst | None = Field(
        default=None,
        description="II język obcy, np. hiszpański. Poziomy są dostępne tylko w 2026 r.",
    )
    poziom_drugiego: Poziom | None = None
    ranking_do: int | None = Field(
        default=None,
        ge=1,
        le=1000,
        description="TOP N warszawskich liceów według Perspektyw. Najnowsza dostępna pozycja szkoły, rok_rankingu może się różnić od roku oferty.",
    )
    minimum_od: Punkty | None = Field(
        default=None,
        description="Dolna granica minimum klasy w roku oferty, wyłącznie skala 0–200.",
    )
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


_JEZYKI = {
    _klucz(nazwa): LANGUAGE_DISPLAY_BY_TOKEN[kod]
    for nazwa, kod in LANGUAGE_MATCH_ALIASES.items()
}


def _jezyk(nazwa: str | None) -> str | None:
    """Rozpoznaje cały skrót lub nazwę bez utraty poziomu dopisanego w złym polu."""
    if not nazwa:
        return None
    klucz = _klucz(nazwa).removeprefix("j ")
    if klucz not in _JEZYKI:
        raise ToolError(
            "Wpisz jeden język w każdym polu. Poziom podaj osobno w poziom_pierwszego "
            "lub poziom_drugiego dla oferty 2026. Znane języki to "
            + ", ".join(sorted(LANGUAGE_DISPLAY_BY_TOKEN.values()))
        )
    return _JEZYKI[klucz]


def _typy_oddzialow(klasy: pd.DataFrame, nazwa: str | None) -> list[str] | None:
    """Rozpoznaje nazwy typów i oznaczenia Vulcan, zachowując obie części integracji."""
    if not nazwa:
        return None
    klucz = _klucz(nazwa)
    kody = {
        "ogolnodostepny": "o",
        "dwujezyczny": "d",
        "wstepna": "dw",
        "miedzynarodowy": "m",
        "sportowy": "s",
        "mistrzostwa sportowego": "ms",
        "przygotowania wojskowego": "pw",
        "mundurowy": "mu",
    }
    if klucz == "ib":
        raise ToolError(
            "Typ międzynarodowy nie gwarantuje programu IB. Wyszukaj typ "
            "międzynarodowy i sprawdź opis oraz zasady konkretnej szkoły."
        )
    if klucz == "wstepny":
        klucz = "wstepna"
    dostepne = sorted(klasy["TypOddzialu"].dropna().unique())
    wybrane = []
    for typ in dostepne:
        zapis = _klucz(typ)
        if zapis in {klucz, kody.get(klucz)} or (
            klucz == "integracyjny"
            and (zapis.startswith("integracyjny ") or zapis in {"i i", "i o"})
        ):
            wybrane.append(typ)
    if not wybrane:
        raise ToolError(
            "Nieznany typ oddziału dla tego roku. Dostępne wartości to "
            + ", ".join(dostepne)
        )
    return wybrane


def _numer_liceum(tekst: str) -> tuple[str, str] | None:
    """Rozpoznaje numer przy LO oraz ewentualny fragment nazwy po numerze."""
    wzor = r"([0-9]{1,3}|[ivxlcdm]+)"
    typ = r"(?:lo|liceum(?: ogolnoksztalcace)?)"
    trafienie = re.fullmatch(rf"{wzor} *{typ}(?: (.+))?", tekst) or re.fullmatch(
        rf"{typ} *(?:nr *)?{wzor}(?: (.+))?", tekst
    )
    if not trafienie:
        return None
    numer = trafienie[1]
    fragment = (trafienie[2] or "").removeprefix("im ")
    if not numer.isdigit():
        return numer, fragment
    # Dla numerów od 1 do 999 wystarczają trzy pozycje dziesiętne.
    setki, dziesiatki, jednosci = map(int, numer.zfill(3))
    rzymski = (
        ("", "c", "cc", "ccc", "cd", "d", "dc", "dcc", "dccc", "cm")[setki]
        + ("", "x", "xx", "xxx", "xl", "l", "lx", "lxx", "lxxx", "xc")[dziesiatki]
        + ("", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix")[jednosci]
    )
    return rzymski, fragment


def _szkola(klasy: pd.DataFrame, tekst: str) -> pd.Series:
    """Szuka po ID, numerze lub fragmencie nazwy. Numer pasuje tylko w całości."""
    if tekst.startswith(("vulcan:", "pzo:")):
        return klasy["source_school_id"].eq(tekst)
    klucz = _klucz(tekst)
    nazwy = klasy["KluczSzkoly"]
    liceum = _numer_liceum(klucz)
    if liceum is not None:
        numer, klucz = liceum
        pasujace = nazwy.str.startswith((f"{numer} liceum ", f"{numer} lo "))
        if not klucz:
            return pasujace
    maska = nazwy.str.contains(klucz, regex=False)
    patroni = {
        "witkacy": "witkacego",
        "batory": "batorego",
        "hoffmanowa": "hoffmanowej",
    }
    if klucz in patroni:
        maska |= nazwy.str.contains(patroni[klucz], regex=False)
    elif klucz.endswith(("ska", "cka")):
        maska |= nazwy.str.contains(klucz[:-1] + "iej", regex=False)
    return maska & pasujace if liceum is not None else maska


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
    for kolumna in ("RankingPoz", "RankingRok"):
        klasy[kolumna] = klasy[kolumna].astype("Int64")
    klasy["KluczDzielnicy"] = dzielnice_szkol(klasy).map(_klucz)
    klasy["MiejscowoscSzkoly"] = miejscowosci_szkol(klasy)
    klasy["KluczMiejscowosci"] = klasy["MiejscowoscSzkoly"].map(
        _klucz, na_action="ignore"
    )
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
    znane = set(dane["IdPorownania"])
    bledne = [str(i) for i, ident in enumerate(klasy, 1) if ident not in znane]
    if bledne:
        raise ToolError(
            f"Brak klasy dla rocznika {rok} na pozycji {', '.join(bledne)} listy. "
            "Pobierz id_klasy przez wyszukaj_klasy dla tego roku. Porównuj roczniki osobno."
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
            'Podaj każdy przedmiot osobno, np. ["matematyka", "fizyka"]. '
            "Wybierz rozszerzenia z listy " + ", ".join(przedmioty)
        ) from None


def filtruj(rok: Rok, filtry: Filtry) -> pd.DataFrame:
    """Używa filtrów mapy. Zakres punktów zawsze dotyczy klasy z tego rocznika."""
    return wyszukiwanie(rok, filtry)[1]


def _zakres_oferty(rok: Rok, warunki: Filtry) -> dict[str, object]:
    """Odróżnia miejscowość spoza zbioru od braku klas pasujących do profilu."""
    if not warunki.dzielnica and not warunki.miejscowosc:
        return {}
    klasy, _ = oferta(rok)
    zakres = (
        "Oferta 2026 obejmuje tylko Warszawę. Inne miejscowości można sprawdzić w archiwum 2025 po uzgodnieniu roku."
        if rok == 2026
        else "Archiwum 2025 obejmuje Warszawę i wybrane inne miejscowości."
    )
    if (
        warunki.dzielnica
        and not klasy["KluczDzielnicy"].eq(_klucz(warunki.dzielnica)).any()
    ):
        return {
            "wskazowka": zakres
            + " Wybierz dzielnicę z listy albo użyj filtra miejscowosc. Nie wnioskuj o braku szkół poza zakresem oferty.",
            "dostepne_dzielnice": sorted(dzielnice_szkol(klasy).unique()),
        }
    if warunki.miejscowosc:
        miasto = _klucz(warunki.miejscowosc)
        if not klasy["KluczMiejscowosci"].eq(miasto).any():
            return {
                "wskazowka": zakres
                + " Brak tej miejscowości w danych nie oznacza braku szkół.",
                "dostepne_miejscowosci": sorted(
                    klasy["MiejscowoscSzkoly"].dropna().unique()
                ),
            }
    return {}


def wskazowki_przy_braku(
    rok: Rok,
    warunki: Filtry,
    klasy: pd.DataFrame,
    wybierz_pasmo: Callable[[pd.DataFrame], pd.DataFrame] | None = None,
) -> dict[str, object]:
    """Wyjaśnia pusty zbiór przed podziałem na strony. Nie zastępuje wyników innymi."""
    if not klasy.empty:
        return {}
    zakres = _zakres_oferty(rok, warunki)
    if zakres:
        return zakres
    if set(warunki.rozszerzenia) & set(warunki.bez_rozszerzen):
        return {
            "wskazowka": "Ten sam przedmiot jest wymagany i wykluczony. Ustal, czy ma być rozszerzeniem."
        }
    if warunki.typ_szkoly in {"technikum", "branżowa"} and warunki.ranking_do:
        return {
            "wskazowka": "Ranking dotyczy wyłącznie liceów warszawskich. Zapytaj, czy pominąć ranking."
        }
    # Każdą zmianę sprawdzamy osobno. Nie znosimy wykluczeń ani wymogów profilu.
    warianty = []
    for pole in ("dzielnica", "ranking_do", "poziom_drugiego", "poziom_pierwszego"):
        if getattr(warunki, pole) is None:
            continue
        szersze = filtruj(rok, warunki.model_copy(update={pole: None}))
        if szersze.empty:
            continue
        wariant = {
            "pominiety_filtr": pole,
            "liczba_klas": len(szersze),
            "liczba_szkol": szersze["source_school_id"].nunique(),
        }
        if wybierz_pasmo:
            w_pasmie = wybierz_pasmo(szersze)
            wariant["liczba_klas_w_pasmie"] = len(w_pasmie)
            wariant["liczba_szkol_w_pasmie"] = w_pasmie["source_school_id"].nunique()
        warianty.append(wariant)
    if warianty:
        return {
            "wskazowka": "Brak dokładnych dopasowań. Każdy wariant pomija jeden filtr. Zapytaj, który warunek można zmienić.",
            "warianty": warianty,
        }
    return {
        "wskazowka": "Brak dopasowań w tej ofercie. Sprawdź pisownię i zapytaj, który warunek można zmienić."
    }


def kontekst_filtrow(
    rok: Rok,
    warunki: Filtry,
    klasy: pd.DataFrame,
    wybierz_pasmo: Callable[[pd.DataFrame], pd.DataFrame] | None = None,
) -> dict[str, object]:
    """Zachowuje mianownik dla pytań o próg, niezależnie od strony wyników."""
    kontekst = wskazowki_przy_braku(rok, warunki, klasy, wybierz_pasmo)
    if warunki.minimum_od is None and warunki.minimum_do is None:
        return kontekst
    przed = filtruj(
        rok, warunki.model_copy(update={"minimum_od": None, "minimum_do": None})
    )
    braki = int(przed["MinimumRocznika"].isna().sum())
    porownywalne = int(przed["Zasady"].eq(ZWYKLA_SKALA).sum())
    kontekst["przed_filtrem_punktowym"] = {
        "liczba_klas": len(przed),
        "liczba_szkol": przed["source_school_id"].nunique(),
        "klasy_w_skali_0_200": porownywalne,
        "bez_wyniku_w_roku_oferty": braki,
        "odrebne_zasady_lub_rozne_typy": len(przed) - porownywalne - braki,
        "poza_zakresem_punktow": porownywalne - len(klasy),
    }
    if przed.empty or not klasy.empty:
        return kontekst
    kontekst["wskazowka"] = (
        "Są klasy zgodne z pozostałymi warunkami, ale żadna nie ma porównywalnego minimum. "
        "Zaproponuj sprawdzenie profili bez punktów."
        if not porownywalne
        else "Żadne z porównywalnych minimów nie mieści się w podanym przedziale. Zapytaj, czy zmienić zakres punktowy."
    )
    return kontekst


def wyszukiwanie(rok: Rok, filtry: Filtry | None) -> tuple[Filtry, pd.DataFrame]:
    """Udostępnia te same nazwy przedmiotów filtrowi, statystykom i linkowi."""
    filtry = filtry or Filtry()
    klasy, _ = oferta(rok)
    if rok == 2025 and (filtry.poziom_pierwszego or filtry.poziom_drugiego):
        raise ToolError(
            "Oferta 2025 nie rozróżnia poziomów języków. "
            "Możesz sprawdzić sam język, ale nie potwierdzisz jego poziomu."
        )
    szukane = nazwy_przedmiotow(klasy, filtry.rozszerzenia)
    unikane = nazwy_przedmiotow(klasy, filtry.bez_rozszerzen)
    typy = _typy_oddzialow(klasy, filtry.typ_oddzialu)

    if filtry.typ_szkoly:
        klasy = klasy.loc[klasy["TypSzkoly"].eq(filtry.typ_szkoly)]
    if filtry.miejscowosc:
        klasy = klasy.loc[klasy["KluczMiejscowosci"].eq(_klucz(filtry.miejscowosc))]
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
    pierwszy = _jezyk(filtry.pierwszy_jezyk)
    drugi = _jezyk(filtry.drugi_jezyk)
    warunki = filtry.model_copy(
        update={
            "rozszerzenia": szukane,
            "bez_rozszerzen": unikane,
            "pierwszy_jezyk": pierwszy,
            "drugi_jezyk": drugi,
        }
    )
    return warunki, apply_filters_to_classes(
        klasy,
        wanted_subjects=szukane,
        avoided_subjects=unikane,
        max_ranking_poz=filtry.ranking_do,
        min_class_points=None,
        max_class_points=None,
        allowed_class_types=typy,
        first_languages=[pierwszy] if pierwszy else None,
        first_language_levels=(
            [filtry.poziom_pierwszego] if filtry.poziom_pierwszego else None
        ),
        second_languages=[drugi] if drugi else None,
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
        "TypOddzialu": "typ_oddzialu",
        "PrzedmiotyRozszerzone": "rozszerzenia_w_ofercie",
        "MinimumRocznika": "minimum_klasy",
        "Zasady": "punktacja",
    }
    dane = klasy[list(pola)].rename(columns=pola)
    dane["link"] = [
        link_porownania(ADRES_APLIKACJI, rok, [ident]) for ident in dane["id_klasy"]
    ]
    return [
        {**wpis, **opis_profilu(klasa), **objasnienie_punktacji(klasa)}
        for wpis, (_, klasa) in zip(rekordy(dane), klasy.iterrows(), strict=True)
    ]
