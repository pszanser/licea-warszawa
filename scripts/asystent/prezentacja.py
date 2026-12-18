"""Formaty publicznych odpowiedzi. Każdy odczyt ma zamkniętą listę pól."""

from typing import Literal

import pandas as pd

from scripts.asystent.porownanie import rekordy
from scripts.data_processing.profile_klas import plan_klasy, przedmioty
from scripts.data_processing.wyniki_2026 import BRAK_WYNIKU, INNY_TYP, ZWYKLA_SKALA
from scripts.pipeline import language_options_for_row

Format = Literal["pelny", "compact"]
Sortowanie = Literal["nazwa", "ranking"]


def strona(liczba: int, pomin: int, limit: int) -> dict[str, object]:
    """Offset dotyczy rekordów narzędzia przed grupowaniem klas w szkoły."""
    dalej = pomin + limit < liczba
    return {"has_more": dalej, "next_offset": pomin + limit if dalej else None}


def uporzadkuj(klasy: pd.DataFrame, sortowanie: Sortowanie) -> pd.DataFrame:
    """Utrzymuje szkołę w jednym bloku, rozstrzyga remisy i przesuwa braki na koniec."""
    pola = ["NazwaSzkoly", "source_school_id", "OddzialNazwa", "IdPorownania"]
    if sortowanie == "ranking":
        pola.insert(0, "RankingPoz")
    return klasy.sort_values(pola, na_position="last")


def opis_profilu(klasa: pd.Series, *, krotki: bool = False) -> dict[str, object]:
    """Nie uznaje samej listy w ofercie za dowód obowiązkowego zestawu."""
    plan = plan_klasy(klasa)
    lista = przedmioty(klasa)
    if plan:
        dane: dict[str, object] = {
            "model_wyboru": "wybor_ucznia" if plan.ile else "staly",
            "rozszerzenia_obowiazkowe": list(plan.stale),
            "rozszerzenia_opcjonalne": list(plan.opcje),
            "liczba_do_wyboru": plan.ile,
            "kompletnosc_danych": (
                "rozbieznosc_z_polem_pzo"
                if plan.uwaga and not plan.ile
                else "potwierdzone_w_opisie"
            ),
        }
        if plan.uwaga:
            dane["uwaga"] = plan.uwaga
        if plan.zrodlo:
            dane["zrodlo_profilu"] = plan.zrodlo
        if not krotki:
            dane["rozszerzenia"] = lista
        return dane
    dane = {"rozszerzenia": lista}
    if not krotki:
        dane.update(
            model_wyboru="nieustalony",
            rozszerzenia_obowiazkowe=None,
            rozszerzenia_opcjonalne=None,
            kompletnosc_danych="niezweryfikowana" if lista else "brak_danych",
        )
    if pd.notna(klasa.get("UwagaProfilu")):
        dane["uwaga"] = klasa["UwagaProfilu"]
        dane["kompletnosc_danych"] = "do_sprawdzenia"
    elif len(lista) > 3:
        dane["uwaga"] = "Sprawdź w szkole, które rozszerzenia można łączyć."
    return dane


def objasnienie_punktacji(klasa: pd.Series) -> dict[str, str]:
    """Wyjaśnia pominięcie wyniku bez zakładania sposobu liczenia w danej szkole."""
    zasady = klasa["Zasady"]
    if zasady == ZWYKLA_SKALA:
        return {}
    if zasady == BRAK_WYNIKU:
        return {
            "uwaga_o_punktach": "Brak minimum tej grupy w roku oferty. Nie zastępuj go starszym wynikiem ani minimum szkoły."
        }
    typ = klasa["TypOddzialu"]
    if zasady == INNY_TYP:
        powod = "Oferta i raport miasta podają różne typy oddziału."
    elif typ in {"dwujęzyczny", "D"}:
        powod = "Oddział dwujęzyczny. Sprawdź w zasadach szkoły, jak uwzględnia sprawdzian językowy."
    elif typ in {"sportowy", "mistrzostwa sportowego", "S", "MS"}:
        powod = "Sprawdź w zasadach szkoły, jak uwzględnia próby sprawności."
    else:
        powod = "Sprawdź zasady rekrutacji dla tego typu oddziału."
    return {
        "uwaga_o_punktach": powod
        + " Nie porównuj wyniku ze skalą 0–200 ani z minimum całej szkoły. Nie potwierdzono zgodności skal."
    }


def _dane_profilu(klasa: pd.Series) -> dict[str, object]:
    """Zwraca źródło i poziom weryfikacji bez powtarzania listy przedmiotów."""
    profil = opis_profilu(klasa)
    pola = ("model_wyboru", "kompletnosc_danych", "zrodlo_profilu", "uwaga")
    return {p: profil[p] for p in pola if p in profil}


def uzupelnij_pelny_format(
    klasy: pd.DataFrame, wpisy: list[dict[str, object]]
) -> list[dict[str, object]]:
    """Zachowuje nagłówki porównywarki i dodaje metadane dostępne przez MCP."""
    po_id = klasy.set_index("IdPorownania", drop=False)
    for wpis in wpisy:
        klasa = po_id.loc[str(wpis["Id porównania"])]
        wpis.update(_dane_profilu(klasa))
        wpis.update(objasnienie_punktacji(klasa))
    return wpisy


def _liczba(wartosc: object) -> int | None:
    """Odrzuca opisy języków znajdujące się w części pól liczbowych Vulcana."""
    liczba = pd.to_numeric(wartosc, errors="coerce")
    return (
        int(liczba)
        if pd.notna(liczba) and liczba >= 0 and float(liczba).is_integer()
        else None
    )


def _symbol(klasa: pd.Series) -> str:
    """Zachowuje wariant językowy i symbol grupy z PZO albo opis archiwalny."""
    if pd.notna(klasa.get("OddzialKod")):
        return str(klasa["OddzialKod"])
    return str(klasa["OddzialNazwa"])


def _wspolny_wybor(wpisy: list[dict[str, object]]) -> dict[str, object]:
    """Podaje regułę raz, tylko jeśli dotyczy wszystkich zwracanych klas szkoły."""
    if not wpisy or wpisy[0].get("model_wyboru") != "wybor_ucznia":
        return {}
    pola = (
        "model_wyboru",
        "rozszerzenia_opcjonalne",
        "liczba_do_wyboru",
        "kompletnosc_danych",
        "uwaga",
        "zrodlo_profilu",
    )
    if any(w.get(p) != wpisy[0].get(p) for w in wpisy[1:] for p in pola):
        return {}
    wybor = {p: wpisy[0][p] for p in pola if p in wpisy[0]}
    for w in wpisy:
        for p in wybor:
            del w[p]
    return {"wybor_rozszerzen": wybor}


def _wydziel_wynik_odrebny(wpis: dict[str, object]) -> None:
    """W compact zachowuje wynik źródłowy poza polami porównywanymi w skali 0–200."""
    if wpis["punktacja"] == ZWYKLA_SKALA:
        return
    pola = ("minimum_klasy", "mediana_klasy", "maksimum_klasy", "opis_maksimum")
    odrebny = {p: wpis[p] for p in pola if wpis.get(p) is not None}
    if odrebny:
        wpis["wynik_odrebny"] = odrebny
        for pole in odrebny:
            wpis[pole] = None


def szkoly_z_klasami(klasy: pd.DataFrame) -> list[dict[str, object]]:
    """Grupuje tylko bieżącą stronę, bez powtarzania adresów i nazw dla każdej klasy."""
    wynik = []
    for ident, grupa in klasy.groupby("source_school_id", sort=False):
        pierwsza = grupa.iloc[0]
        wpisy = []
        for _, k in grupa.iterrows():
            wpis: dict[str, object] = {
                "id_klasy": k["IdPorownania"],
                "klasa": _symbol(k),
                **opis_profilu(k, krotki=True),
                "minimum_klasy": (
                    None
                    if pd.isna(k["MinimumRocznika"])
                    else float(k["MinimumRocznika"])
                ),
            }
            if k["Zasady"] != ZWYKLA_SKALA:
                wpis["punktacja"] = k["Zasady"]
                if pd.notna(k["TypOddzialu"]):
                    wpis["typ_oddzialu"] = k["TypOddzialu"]
                _wydziel_wynik_odrebny(wpis)
            wpisy.append(wpis)
        wynik.append(
            {
                "id_szkoly": ident,
                "szkola": pierwsza["NazwaSzkoly"],
                "dzielnica": (
                    pierwsza["DzielnicaSzkoly"]
                    if pd.notna(pierwsza["DzielnicaSzkoly"])
                    else None
                ),
                "ranking": _liczba(pierwsza["RankingPoz"]),
                "rok_rankingu": _liczba(pierwsza["RankingRok"]),
                **_wspolny_wybor(wpisy),
                "klasy": wpisy,
            }
        )
    return wynik


def _odniesienie(klasa: pd.Series) -> dict[str, object] | None:
    """Uwzględnia wyłącznie starszą wartość. Określa, czego dotyczy."""
    for poziom, pole, data in (
        ("klasa", "Prog_min_klasa", "threshold_year"),
        ("szkola", "Prog_min_szkola", "Prog_szkola_threshold_year"),
    ):
        if (
            pd.notna(klasa.get(pole))
            and pd.notna(klasa.get(data))
            and klasa[data] < klasa["year"]
        ):
            return {
                "poziom": poziom,
                "rok": int(klasa[data]),
                "minimum": float(klasa[pole]),
            }
    return None


def porownanie_strukturalne(
    klasy: pd.DataFrame, tabela: pd.DataFrame, *, tylko_progi: bool
) -> list[dict[str, object]]:
    """Udostępnia stałe nazwy pól również przy zmianie roku i brakach wyników."""
    wybrane = klasy.set_index("IdPorownania", drop=False).loc[tabela["Id porównania"]]
    wynik = []
    for (_, klasa), t in zip(wybrane.iterrows(), rekordy(tabela), strict=True):
        maksimum = t.get("Maks. 2026")
        # Miasto wpisuje też „Laureat”. Nie przeliczamy tej informacji na punkty.
        minimum_szkoly = klasa.get("Prog_min_szkola")
        dane: dict[str, object] = {
            "id_klasy": t["Id porównania"],
            "id_szkoly": klasa["source_school_id"],
            "szkola": t["Szkoła"],
            "klasa": t["Klasa"],
            "typ_oddzialu": t["Typ oddziału"],
            "minimum_klasy": (
                None
                if pd.isna(klasa["MinimumRocznika"])
                else float(klasa["MinimumRocznika"])
            ),
            "rok_progu": (
                None if pd.isna(klasa["MinimumRocznika"]) else int(klasa["year"])
            ),
            "mediana_klasy": t.get("Mediana 2026"),
            "maksimum_klasy": None if isinstance(maksimum, str) else maksimum,
            "opis_maksimum": maksimum if isinstance(maksimum, str) else None,
            "punktacja": klasa["Zasady"],
            "pozycja_w_raporcie": t.get("Poz. miasta"),
            "odniesienie_historyczne": _odniesienie(klasa),
            "rodzaj_odniesienia": t.get("Rodzaj odniesienia"),
            "minimum_szkoly": (
                float(minimum_szkoly) if pd.notna(minimum_szkoly) else None
            ),
            "rok_minimum_szkoly": (
                _liczba(klasa.get("Prog_szkola_threshold_year"))
                if pd.notna(minimum_szkoly)
                else None
            ),
        }
        _wydziel_wynik_odrebny(dane)
        dane.update(objasnienie_punktacji(klasa))
        if tylko_progi:
            dane.update(_dane_profilu(klasa))
        else:
            jezyki = language_options_for_row(klasa)
            dane.update(opis_profilu(klasa))
            dane.update(
                {
                    "dzielnica": t["Dzielnica"],
                    "adres_szkoly": t["Adres szkoły"],
                    "ranking": t["Ranking"],
                    "rok_rankingu": t["Rok rankingu"],
                    "liczba_miejsc": _liczba(t["Miejsca"]),
                    "przedmioty_punktowane": t["Punktowane przedmioty"] or None,
                    "zawod": t["Zawód"] or None,
                    "dyscyplina": t["Dyscyplina"] or None,
                }
            )
            for pole, slot in (("pierwszy_jezyk", "first"), ("drugi_jezyk", "second")):
                dane[pole] = [
                    {"jezyk": j, "poziom": None if p == "bez oznaczenia" else p}
                    for j, p in jezyki[slot]
                ]
        wynik.append(dane)
    return wynik
