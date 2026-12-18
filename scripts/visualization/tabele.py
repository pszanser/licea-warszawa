"""Obsługa tabel skoroszytu niezależna od sesji Streamlit."""

import io
from textwrap import wrap

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet


def klucz_szkoly(*ramki: pd.DataFrame) -> str:
    """Identyfikator źródłowy rozdziela także placówki pod wspólnym adresem."""
    if all(
        "source_school_id" in df and df["source_school_id"].notna().all()
        for df in ramki
    ):
        return "source_school_id"
    return "SzkolaIdentyfikator"


def etykiety_szkol(szkoly: pd.DataFrame, klucz: str) -> pd.Series:
    """Rozróżnia placówki o tej samej nazwie bez zmiany nazw źródłowych."""
    szkola = szkoly.drop_duplicates(klucz).set_index(klucz)
    nazwy = szkola["NazwaSzkoly"]
    adresy = szkola["AdresSzkoly"].fillna("")
    opisy = nazwy.where(~nazwy.duplicated(keep=False), nazwy + " · " + adresy)
    return opisy.where(
        ~opisy.duplicated(keep=False), opisy + " · " + opisy.index.astype(str)
    )


def punkty(wartosc: object) -> str:
    """Prezentuje obie cyfry po przecinku, zachowuje opis maksimum i braki."""
    if pd.isna(wartosc):
        return "—"
    if isinstance(wartosc, str):
        return wartosc
    return f"{wartosc:.2f}".replace(".", ",")


KOLUMNY_WYNIKOW = {
    "Minimum2026": "Min. 2026",
    "Mediana2026": "Mediana 2026",
    "Maksimum2026": "Maks. 2026",
    "Punktacja2026": "Zasady",
    "Lp": "Poz. miasta",
    "TypOddzialuZrodlo": "Typ wg miasta",
    "TypOddzialuPzo": "Typ wg PZO",
    "Dopasowanie": "Powiązanie z PZO",
}


def tabela_miasta(miasto: pd.DataFrame, *, do_excel: bool = False) -> pd.DataFrame:
    """Eksport zachowuje liczby w kolumnie, w której bywa też słowo Laureat."""
    kolumny = {
        "NazwaSzkoly": "Szkoła",
        "GrupaMiasto": "Grupa w raporcie",
        "Dzielnica": "Dzielnica",
        **KOLUMNY_WYNIKOW,
    }
    if do_excel:
        kolumny.update(
            {
                "source_class_id": "Id grupy PZO",
                "Etap2026": "Etap",
                "DataWynikow2026": "Data",
                "Zrodlo2026": "Źródło",
            }
        )
    wynik = miasto[list(kolumny)].rename(columns=kolumny)
    if not do_excel:
        wynik["Maks. 2026"] = wynik["Maks. 2026"].map(punkty)
    return wynik


def rok_oferty(metadane: pd.DataFrame, dostepne: list[int] | None = None) -> int | None:
    """Mapa i wykresy preferują oficjalną ofertę, potem pełny rocznik."""
    if "year" not in metadane:
        return max(dostepne or [], default=None)
    lata = pd.to_numeric(metadane["year"], errors="coerce").dropna().astype(int)
    if dostepne is not None:
        lata = lata[lata.isin(dostepne)]
    if "data_status" in metadane:
        for status in ("official_offer", "full"):
            wybrane = lata[metadane.loc[lata.index, "data_status"].eq(status)]
            if not wybrane.empty:
                return int(wybrane.max())
    return max(dostepne if dostepne is not None else lata.tolist(), default=None)


def opis_odniesienia(klasa: pd.Series) -> tuple[str, float | None]:
    """Podaje rok i poziom wartości używanej w dopasowaniu do klasy."""
    for poziom, prog, rok in (
        ("Próg klasy", "Prog_min_klasa", "threshold_year"),
        ("Minimum szkoły", "Prog_min_szkola", "Prog_szkola_threshold_year"),
    ):
        if pd.notna(klasa.get(prog)):
            etykieta = (
                f"{poziom} {int(klasa[rok])}" if pd.notna(klasa.get(rok)) else poziom
            )
            return etykieta, klasa[prog]
    return "Brak progu", None


def tabela_klas(klasy: pd.DataFrame) -> pd.DataFrame:
    """Pokazuje oddzielnie progi klasy i szkoły wraz z rokiem każdego źródła."""
    kolumny = {
        "NazwaSzkoly": "Szkoła",
        "OddzialNazwa": "Klasa",
        "Dzielnica": "Dzielnica",
        **(KOLUMNY_WYNIKOW if "Minimum2026" in klasy else {}),
        "Prog_min_klasa": "Próg klasy",
        "threshold_year": "Rok progu klasy",
        "ProgUsedLevel": "Źródło porównania",
        "Prog_min_szkola": "Minimum szkoły",
        "Prog_szkola_threshold_year": "Rok minimum szkoły",
        "PrzedmiotyRozszerzone": "Rozszerzenia",
        "Zawod": "Zawód",
        "JezykiObce": "Języki",
        "LiczbaMiejsc": "Miejsca",
    }
    wynik = klasy.loc[:, [k for k in kolumny if k in klasy]].rename(columns=kolumny)
    if "ProfilDoWyswietlenia" in klasy:
        wynik["Rozszerzenia"] = klasy["ProfilDoWyswietlenia"].fillna(
            wynik["Rozszerzenia"]
        )
    if "JezykiObceIkonyOpis" in klasy and "Języki" in wynik:
        opis = klasy["JezykiObceIkonyOpis"].fillna("").str.strip()
        wynik["Języki"] = opis.where(opis.ne(""), wynik["Języki"])
    if "Maks. 2026" in wynik:
        wynik["Maks. 2026"] = wynik["Maks. 2026"].map(punkty)
    for nazwa in ("Rok progu klasy", "Rok minimum szkoły", "Miejsca"):
        if nazwa in wynik:
            wynik[nazwa] = pd.to_numeric(wynik[nazwa], errors="coerce").astype("Int64")
    for prog, rok in (
        ("Próg klasy", "Rok progu klasy"),
        ("Minimum szkoły", "Rok minimum szkoły"),
    ):
        if prog in wynik and rok in wynik:
            wynik[rok] = wynik[rok].where(wynik[prog].notna())
    opcjonalne = ["Zawód", "Źródło porównania"]
    wynik = wynik.drop(
        columns=[k for k in opcjonalne if k in wynik and wynik[k].isna().all()]
    )
    if "Minimum2026" in klasy:
        wynik = wynik.rename(
            columns={
                "Próg klasy": "Próg odniesienia",
                "Źródło porównania": "Odniesienie z maja",
            }
        )
    return wynik


def tabela_szkol(szkoly: pd.DataFrame, liczebnosci: dict) -> pd.DataFrame:
    """Zlicza pasujące klasy, zachowując minimum całej szkoły pod właściwą nazwą."""
    wynik = szkoly.reindex(
        columns=[
            "NazwaSzkoly",
            "Dzielnica",
            "RankingPoz",
            "RankingRok",
            "Prog_min_szkola",
            "Prog_szkola_threshold_year",
        ]
    ).rename(
        columns={
            "NazwaSzkoly": "Nazwa szkoły",
            "RankingPoz": "Ranking",
            "RankingRok": "Rok rankingu",
            "Prog_min_szkola": "Minimum szkoły",
            "Prog_szkola_threshold_year": "Rok minimum",
        }
    )
    wynik.insert(
        4,
        "Liczba pasujących klas",
        szkoly[klucz_szkoly(szkoly)].map(liczebnosci).fillna(0).astype(int),
    )
    wynik["Rok rankingu"] = (
        pd.to_numeric(wynik["Rok rankingu"], errors="coerce")
        .astype("Int64")
        .where(wynik["Ranking"].notna())
    )
    wynik["Rok minimum"] = pd.to_numeric(wynik["Rok minimum"], errors="coerce").astype(
        "Int64"
    )
    wynik["Rok minimum"] = wynik["Rok minimum"].where(wynik["Minimum szkoły"].notna())
    return wynik


def _format_porownania(arkusz: Worksheet) -> None:
    """Zamraża nagłówki i dostosowuje wiersze do dłuższych ofert na wydruku."""
    arkusz.freeze_panes = "B2"
    arkusz.sheet_view.showGridLines = False
    arkusz.sheet_properties.pageSetUpPr.fitToPage = True
    arkusz.page_setup.orientation = "landscape"
    arkusz.page_setup.fitToWidth = 1
    arkusz.page_setup.fitToHeight = 0
    arkusz.print_title_rows = "1:1"
    arkusz.column_dimensions["A"].width = 28
    for nr in range(2, arkusz.max_column + 1):
        arkusz.column_dimensions[get_column_letter(nr)].width = 35
    for nr, wiersz in enumerate(arkusz.iter_rows(min_row=2), 2):
        pole = wiersz[0].value
        minimum = pole in ("Min. 2026", "Próg klasy")
        kolor = "CDEFE9" if minimum else ("F1F6F8" if nr % 2 == 0 else "FFFFFF")
        wysokosc = 1
        for komorka in wiersz:
            komorka.fill = PatternFill("solid", fgColor=kolor)
            komorka.font = Font(
                name="Calibri",
                size=11,
                color="16364B",
                bold=minimum or komorka.column == 1,
            )
            if pole == "Dojazd" and str(komorka.value).startswith(
                "https://www.google.com/maps/dir/?"
            ):
                komorka.hyperlink = komorka.value
                komorka.value = "Wyznacz trasę"
                komorka.style = "Hyperlink"
            if pole in {
                "Min. 2026",
                "Mediana 2026",
                "Maks. 2026",
                "Próg klasy",
                "Minimum szkoły",
            }:
                komorka.number_format = "0.00"
            komorka.alignment = Alignment(
                vertical="center", wrap_text=True, horizontal="left", indent=1
            )
            linie = str(komorka.value or "").splitlines()
            wysokosc = max(wysokosc, sum(len(wrap(linia, width=28)) for linia in linie))
        arkusz.row_dimensions[nr].height = min(405, 13 + 16 * wysokosc)


def eksport_excel(arkusze: dict[str, pd.DataFrame]) -> bytes:
    """Generuje plik dopiero po kliknięciu, z danych powiązanych z przyciskiem."""
    bufor = io.BytesIO()
    with pd.ExcelWriter(bufor, engine="openpyxl") as zapis:
        for nazwa, dane in arkusze.items():
            dane.to_excel(zapis, index=False, sheet_name=nazwa)
            arkusz = zapis.sheets[nazwa]
            arkusz.freeze_panes = "B2"
            arkusz.row_dimensions[1].height = 32
            for pole in arkusz[1]:
                pole.fill = PatternFill("solid", fgColor="185269")
                pole.font = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
                pole.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
                szerokosc = max(17, min(52, len(str(pole.value)) + 6))
                if pole.value in (
                    "Klasa",
                    "Szkoła",
                    "NazwaSzkoly",
                    "OddzialNazwa",
                    "Grupa w raporcie",
                    "Zasady",
                ):
                    szerokosc = 42
                arkusz.column_dimensions[pole.column_letter].width = szerokosc
            # Opisy z oferty to tekst, także jeśli zaczynają się znakiem =.
            for wiersz in arkusz.iter_rows():
                for komorka in wiersz:
                    if komorka.data_type == "f":
                        komorka.data_type = "s"
            if nazwa == "Porównanie":
                _format_porownania(arkusz)
            elif nazwa == "Źródła":
                arkusz.column_dimensions["A"].width = 30
                arkusz.column_dimensions["B"].width = 92
                for pole, wartosc in arkusz.iter_rows(min_row=2):
                    if pole.value == "Źródło":
                        wartosc.hyperlink = wartosc.value
                        wartosc.style = "Hyperlink"
            else:
                arkusz.auto_filter.ref = arkusz.dimensions
    return bufor.getvalue()
