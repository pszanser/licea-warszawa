"""Wyniki zakwalifikowanych z 20 lipca. Migawka oferty zachowuje majowe odniesienia."""

from hashlib import sha256
import logging
from pathlib import Path
import re
import unicodedata

import pandas as pd

from .load_minimum_points import load_min_points

MIASTO = Path("data/raw/2026/minimalna_liczba_punktow_zakwalifikowani_2026.xlsx")
PLIK_WYNIKOW = Path(__file__).resolve().parents[2] / MIASTO
ZRODLO_WYNIKOW = "https://edukacja.um.warszawa.pl/-/minimalna-liczba-punktow-1"
DATA_WYNIKOW = "20.07.2026"
ETAP_WYNIKOW = "Zakwalifikowani do przyjęcia"
SUMA_WYNIKOW = "916f2322f375a73a38b1b32750169c70baefe4250ff3938360f16b67c94c639e"
ZWYKLA_SKALA = "Skala 0–200"
BRAK_WYNIKU = "Brak wyniku przypisanego do klasy w roku oferty"
INNY_TYP = "Różne typy oddziału w PZO i w tabeli miasta"
OSOBNE_ZASADY = "Sprawdź zasady oddziału"
BEZ_OFERTY = "Brak pary w ofercie PZO"
KLUCZ = ["_dzielnica", "_szkola", "_grupa"]


def _tekst(wartosc: str) -> str:
    """Ujednolica wielkość liter, kodowanie i odstępy w nazwach."""
    return " ".join(unicodedata.normalize("NFKC", wartosc).casefold().split())


def _opis_grupy(nazwa: str) -> str:
    """Zachowuje kod, profil i języki, poprawia dwie różnice zapisu źródeł."""
    opis = re.sub(r"\bfra\b", "fr", _tekst(nazwa))
    opis = re.sub(r"\bwło\b", "wł", opis)
    # Miasto umieszcza niektóre zawody w nawiasie przed językami.
    return re.sub(
        r"^(.*? - \([^()]+\) - )([^()]+?) \((technik [^()]+?) - (.*)\)$",
        r"\1\3 - \2 (\4)",
        opis,
    )


def _z_kluczem(dane: pd.DataFrame, grupa: str) -> pd.DataFrame:
    """Odrzuca niepełny klucz, by dwa braki nie utworzyły pary w merge."""
    for kolumna in ("Dzielnica", "NazwaSzkoly", grupa):
        if dane[kolumna].fillna("").str.strip().eq("").any():
            raise ValueError(f"Brak wartości w kluczu dopasowania: {kolumna}")
    return dane.assign(
        _dzielnica=dane["Dzielnica"].str.replace("-", " ", regex=False).map(_tekst),
        _szkola=dane["NazwaSzkoly"].map(_tekst).str.removesuffix(" w warszawie"),
        _grupa=dane[grupa].map(_opis_grupy),
    )


def uzupelnij_kolumny_progow(klasy: pd.DataFrame) -> pd.DataFrame:
    """Przywraca puste kolumny historyczne pomijane przy eksporcie jednego rocznika."""
    pola = (
        "Prog_min_klasa",
        "Prog_min_szkola",
        "threshold_year",
        "Prog_szkola_threshold_year",
    )
    braki = {pole: float("nan") for pole in pola if pole not in klasy}
    return klasy.assign(**braki) if braki else klasy


def porownaj_grupy(oferta: pd.DataFrame, miasto: pd.DataFrame) -> pd.DataFrame:
    """Łączy 1:1, pozostawiając wszystkie wiersze bez pary po obu stronach."""
    if miasto["Prog_min_klasa"].isna().any() or miasto["Lp"].duplicated().any():
        raise ValueError("Brak minimum lub powtórzona pozycja w wynikach miasta.")
    pzo = _z_kluczem(uzupelnij_kolumny_progow(oferta), "OddzialNazwaPzo")
    pzo["Odniesienie"] = pzo["Prog_min_klasa"].fillna(pzo["Prog_min_szkola"])
    pzo["RokOdniesienia"] = pzo["threshold_year"].where(
        pzo["Prog_min_klasa"].notna(), pzo["Prog_szkola_threshold_year"]
    )
    if pzo["RokOdniesienia"].ge(2026).any():
        raise ValueError("Do porównania potrzebna jest oferta z progami sprzed 2026 r.")
    pzo = pzo[
        KLUCZ
        + [
            "NazwaSzkoly",
            "Dzielnica",
            "source_class_id",
            "TypSzkoly",
            "OddzialNazwaPzo",
            "TypOddzialuPzo",
            "ProgMatchStatus",
            "ProgUsedLevel",
            "Odniesienie",
            "RokOdniesienia",
        ]
    ]
    wyniki = _z_kluczem(miasto, "OddzialNazwa").rename(
        columns={
            "Prog_min_klasa": "Minimum2026",
            "Prog_max_klasa": "Maksimum2026",
            "Mediana_klasa": "Mediana2026",
            "OddzialNazwa": "GrupaMiasto",
        }
    )
    pary = wyniki.merge(
        pzo,
        on=KLUCZ,
        how="outer",
        suffixes=("", "Pzo"),
        validate="one_to_one",
        indicator=True,
    ).drop(columns=KLUCZ)
    for kolumna in ("NazwaSzkoly", "Dzielnica"):
        pary[kolumna] = pary[kolumna].fillna(pary.pop(kolumna + "Pzo"))
    for kolumna in ("Lp", "RokOdniesienia"):
        pary[kolumna] = pary[kolumna].astype("Int64")
    zgodna_nazwa = (
        pary["GrupaMiasto"]
        .fillna("")
        .map(_tekst)
        .eq(pary["OddzialNazwaPzo"].fillna("").map(_tekst))
    )
    para = pary["_merge"].eq("both")
    pary["Dopasowanie"] = (
        pary.pop("_merge")
        .map(
            {
                "left_only": "tylko miasto",
                "right_only": "tylko PZO",
                "both": "pełna nazwa",
            }
        )
        .astype("str")
    )
    pary.loc[para & ~zgodna_nazwa, "Dopasowanie"] = "ujednolicony zapis"
    pary["InnyTypOddzialu"] = para & pary["TypOddzialuPzo"].ne(
        pary["TypOddzialuZrodlo"]
    )
    pary["RoznicaPkt"] = (pary["Minimum2026"] - pary["Odniesienie"]).round(2)
    return pary.sort_values(["Lp", "NazwaSzkoly", "OddzialNazwaPzo"], ignore_index=True)


def wczytaj_wyniki(plik: Path = PLIK_WYNIKOW) -> pd.DataFrame:
    """Przypisuje datę i etap tylko zweryfikowanemu wydaniu raportu miasta."""
    if sha256(plik.read_bytes()).hexdigest() != SUMA_WYNIKOW:
        raise ValueError("Plik nie jest zweryfikowanym raportem miasta z 20.07.2026.")
    return load_min_points(plik, admission_year=2026)


def dolacz_wyniki(
    oferta: pd.DataFrame, miasto: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Zwraca wszystkie grupy PZO i niezależnie wszystkie pozycje miasta.

    Pole Prog_min_klasa pozostaje odniesieniem sprzed naboru. Nigdy nie
    uzupełniamy nim Minimum2026, nawet gdy profil wygląda bardzo podobnie.
    """
    for dane, pole in ((oferta, "year"), (miasto, "admission_year")):
        if (
            dane.empty
            or pole not in dane
            or not dane[pole].eq(2026).fillna(False).all()
        ):
            raise ValueError("Do połączenia wymagany jest jeden rocznik 2026.")
    identyfikatory = oferta["source_class_id"]
    if (
        identyfikatory.fillna("").str.strip().eq("").any()
        or not identyfikatory.is_unique
    ):
        raise ValueError("Brak lub powtórzenie identyfikatora grupy PZO.")
    if miasto["Lp"].isna().any():
        raise ValueError("Brak pozycji w wynikach miasta.")

    pary = porownaj_grupy(oferta, miasto)
    zwykle = (
        pary["TypOddzialuPzo"].eq("ogólnodostępny")
        & pary["TypOddzialuZrodlo"].eq("ogólnodostępny")
        & pary["Minimum2026"].between(0, 200)
    )
    pary["Punktacja2026"] = OSOBNE_ZASADY
    pary.loc[zwykle, "Punktacja2026"] = ZWYKLA_SKALA
    pary.loc[pary["InnyTypOddzialu"], "Punktacja2026"] = INNY_TYP
    pary.loc[pary["Lp"].isna(), "Punktacja2026"] = BRAK_WYNIKU
    pary.loc[pary["source_class_id"].isna(), "Punktacja2026"] = BEZ_OFERTY
    pary["DataWynikow2026"] = DATA_WYNIKOW
    pary["Etap2026"] = ETAP_WYNIKOW
    pary["Zrodlo2026"] = ZRODLO_WYNIKOW

    pola = [
        "source_class_id",
        "Lp",
        "GrupaMiasto",
        "TypOddzialuZrodlo",
        "Minimum2026",
        "Mediana2026",
        "Maksimum2026",
        "Punktacja2026",
        "Dopasowanie",
        "InnyTypOddzialu",
        "DataWynikow2026",
        "Etap2026",
        "Zrodlo2026",
    ]
    katalog = pary.loc[
        pary["Lp"].notna(), ["NazwaSzkoly", "Dzielnica", "TypOddzialuPzo", *pola]
    ].copy()
    dopasowane = pary.loc[pary["source_class_id"].notna(), pola].set_index(
        "source_class_id"
    )
    klasy = oferta.join(dopasowane, on="source_class_id", validate="one_to_one")
    return klasy, katalog


def z_wynikami(klasy: pd.DataFrame, rok: int | None) -> pd.DataFrame:
    """Dodaje wyniki do mapy i wykresów tylko dla wybranej oferty PZO."""
    if rok == 2026 and "OddzialNazwaPzo" in klasy:
        try:
            wyniki = wczytaj_wyniki()
        except (OSError, ValueError) as blad:
            logging.getLogger(__name__).warning(
                "Raport miasta z %s jest niedostępny lub nie przeszedł weryfikacji. "
                "Korzystam z danych historycznych bez wyników lipcowych. %s",
                DATA_WYNIKOW,
                blad,
            )
            return klasy
        return dolacz_wyniki(klasy, wyniki)[0]
    return klasy
