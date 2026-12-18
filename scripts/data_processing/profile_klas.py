"""Znaczenie rozszerzeń w ofercie. Nie zmieniamy nazw PZO ani klucza progów."""

from dataclasses import dataclass
from itertools import combinations_with_replacement

import pandas as pd

from scripts.config.constants import ALL_SUBJECTS, SKROTY_PRZEDMIOTOW


@dataclass(frozen=True)
class Plan:
    """Przedmioty wspólne i pula, z której trzeba wybrać dokładnie podaną liczbę."""

    stale: tuple[str, ...]
    opcje: tuple[str, ...] = ()
    ile: int = 0
    uwaga: str = ""
    zrodlo: str = ""

    def pasuje(self, szukane: set[str], unikane: set[str]) -> bool:
        """Sprawdza, czy istnieje choć jeden dopuszczalny zestaw, bez enumeracji."""
        pula = set(self.opcje)
        return (
            not szukane.intersection(unikane)
            and not unikane.intersection(self.stale)
            and szukane.issubset(pula.union(self.stale))
            and len(szukane & pula) <= self.ile <= len(pula - unikane)
        )


# Ręcznie sprawdzone rozbieżności między polem PZO a opisem lub publikacją
# szkoły. Kluczem jest rok, szkoła i grupa. Dodatkowo kontrolujemy treść pola.
# Nie przenosimy minimum z podobnie nazwanej grupy w raporcie lipcowym.
_KOREKTY = {
    (2026, "pzo:810", "pzo:54279"): (
        "fizyka, j. angielski",
        Plan(
            ("matematyka", "fizyka", "angielski"),
            uwaga="Karta profilu F w XV LO i raport miasta (poz. 928) wskazują też matematykę. Pole PZO ją pomija.",
            zrodlo="https://zmichowska.pl/a/rekrutacja?eqa=dGV4dD10ZXh0L3RleHQyNiZzdWJwYWdlPTEmc2tnZHllYXI9MjAyNg%3D%3D",
        ),
    ),
    (2026, "pzo:829", "pzo:54462"): (
        "matematyka",
        Plan(
            ("matematyka", "fizyka"),
            uwaga="Opis PZO i regulamin XXXVII LO (s. 2) wskazują też fizykę. Pole PZO podaje tylko matematykę.",
            zrodlo="https://dabrowski37lo.edu.pl/wp-content/uploads/2026/04/Regulamin-postepowania-rekrutacyjnego-na-rok-szkolny-2026-27-1.pdf#page=2",
        ),
    ),
    (2026, "pzo:934", "pzo:54620"): (
        "j. niemiecki",
        Plan(
            ("matematyka", "geografia", "wos"),
            uwaga="Opis PZO klasy 1h i profil w raporcie miasta (poz. 981) wskazują mat., geogr. i WOS. Pole PZO podaje niemiecki. Sprawdź wariant drugiego języka.",
            zrodlo="https://edukacja.um.warszawa.pl/-/minimalna-liczba-punktow-1",
        ),
    ),
}

_WITKACY = {
    "pzo:54175",
    "pzo:54178",
    "pzo:54181",
    "pzo:54182",
    "pzo:54183",
    "pzo:54185",
}
_CZARNIECKI = {"pzo:53614", "pzo:53615", "pzo:53618", "pzo:53622"}
_PULA = (
    "polski",
    "matematyka",
    "biologia",
    "biznes",
    "chemia",
    "fizyka",
    "geografia",
    "historia",
    "historia sztuki",
    "wos",
)
_JEZYKI = ("francuski", "hiszpański", "niemiecki", "rosyjski", "włoski")


def _tekst(wartosc: object) -> str:
    """Nie zamienia braków w napisy nan lub NA."""
    return str(wartosc).strip() if pd.notna(wartosc) else ""


def etykieta(nazwa: str) -> str:
    """Używa opisów języków zgodnych z kartą PZO."""
    if nazwa in (*_JEZYKI, "angielski", "polski"):
        return "j. " + nazwa
    return {"biznes": "biznes i zarządzanie", "wos": "wiedza o społeczeństwie"}.get(
        nazwa, nazwa
    )


def przedmioty(klasa: pd.Series) -> list[str]:
    """Pobiera znormalizowane nazwy z tych samych flag, których używa mapa."""
    return [p for p in ALL_SUBJECTS if pd.notna(klasa.get(p)) and klasa[p] == 1]


def plan_klasy(klasa: pd.Series) -> Plan | None:
    """Rozpoznaje wyłącznie warianty potwierdzone dla tej oferty i grupy."""
    if pd.isna(klasa.get("year")) or klasa["year"] != 2026:
        return None
    szkola = _tekst(klasa.get("source_school_id"))
    grupa = _tekst(klasa.get("source_class_id"))
    profil = _tekst(klasa.get("PrzedmiotyRozszerzone"))
    zmiana = _KOREKTY.get((2026, szkola, grupa))
    if zmiana and zmiana[0] == profil:
        return zmiana[1]
    if (szkola, grupa, profil) == (
        "pzo:704",
        "pzo:54226",
        "historia, wiedza o społeczeństwie, j. angielski, j. niemiecki",
    ):
        return Plan(
            ("historia", "wos", "angielski", "niemiecki"),
            zrodlo="https://lo49.edu.pl/klasa-dwujezyczna/",
        )
    if szkola == "pzo:940" and grupa in _WITKACY:
        pola = {p.strip() for p in profil.split(",")}
        jezyki = [p for p in (*_JEZYKI, "angielski") if etykieta(p) in pola]
        if len(jezyki) == 1 and pola == set(map(etykieta, (*_PULA, *jezyki))):
            return Plan(
                tuple(jezyki),
                _PULA,
                2,
                "Nabór 2026/27. Uczeń wybiera dwa przedmioty przed III trymestrem klasy II. Grupa powstanie przy odpowiedniej liczbie chętnych.",
                "https://liceum64.pl/rekrutacja-2020/",
            )
    if szkola == "pzo:845" and grupa in _CZARNIECKI:
        stale = {
            "pzo:53614": ("polski", "biologia"),
            "pzo:53615": ("biologia", "chemia"),
        }.get(grupa, ("polski", "historia"))
        if {p.strip() for p in profil.split(",")} == set(
            map(etykieta, (*stale, *_JEZYKI))
        ):
            return Plan(
                stale,
                _JEZYKI,
                1,
                "Jeden język obcy z pięciu podanych w regulaminie XLVI LO (s. 4).",
                "https://lo46targowek.eduwarszawa.pl/brepo/panel_repo/2026/04/15/zupi4j/regulamin-rekrutacja-nabor-2026-27-3.pdf#page=4",
            )
    return None


def opis_planu(plan: Plan) -> tuple[str, str]:
    """Oddziela część wspólną od opcji w widokach i eksporcie."""
    stale = ", ".join(map(etykieta, plan.stale))
    wybor = ", ".join(map(etykieta, plan.opcje))
    if plan.ile == 2:
        wybor = (
            "Dwa przedmioty od II klasy (III trymestr) · "
            + wybor
            + ". Grupa powstanie przy odpowiedniej liczbie chętnych."
        )
    elif plan.ile == 1:
        wybor = "Jeden język obcy · " + wybor
    return stale, wybor


def uzupelnij_profile(klasy: pd.DataFrame) -> None:
    """Uzupełnia tylko pochodne flagi i opisy grup, zachowuje migawkę źródła."""
    if not {
        "source_class_id",
        "source_school_id",
        "year",
        "PrzedmiotyRozszerzone",
    } <= set(klasy):
        return
    grupy = _WITKACY | _CZARNIECKI | {k[2] for k in _KOREKTY}
    klasy["UwagaProfilu"] = pd.Series(index=klasy.index, dtype="str")
    klasy["WariantRozszerzen"] = pd.Series(index=klasy.index, dtype="str")
    klasy["ProfilDoWyswietlenia"] = pd.Series(index=klasy.index, dtype="str")
    for i, klasa in klasy.loc[klasy["source_class_id"].isin(grupy)].iterrows():
        plan = plan_klasy(klasa)
        if plan is None:
            continue
        stale, wybor = opis_planu(plan)
        if plan.ile:
            klasy.at[i, "WariantRozszerzen"] = wybor
            skrot = "-".join(SKROTY_PRZEDMIOTOW[p] for p in plan.stale)
            klasy.at[i, "Profil"] = f"{skrot} + {plan.ile} z {len(plan.opcje)}"
        else:
            for p in ALL_SUBJECTS:
                klasy.at[i, p] = int(p in plan.stale)
            klasy.at[i, "Profil"] = "-".join(SKROTY_PRZEDMIOTOW[p] for p in plan.stale)
            klasy.at[i, "UwagaProfilu"] = plan.uwaga
        klasy.at[i, "ProfilDoWyswietlenia"] = stale + (
            " · " + wybor if wybor else " · rozbieżność w PZO"
        )
    wstepna = (
        klasy["year"].eq(2026)
        & klasy["source_school_id"].eq("pzo:936")
        & klasy["source_class_id"].eq("pzo:53772")
    )
    klasy.loc[wstepna, "UwagaProfilu"] = (
        "Klasa wstępna 0A z francuskim. Lista w PZO nie potwierdza jednoczesnej realizacji tych rozszerzeń. Sprawdź późniejszy wybór profilu."
    )
    klasy.loc[wstepna, "ProfilDoWyswietlenia"] = (
        "Klasa wstępna · sprawdź późniejszy profil"
    )


def dopasuj_warianty(
    klasy: pd.DataFrame, szukane: list[str], unikane: list[str]
) -> pd.Series:
    """Sprawdza dostępność całego zestawu również przy wyborze z puli."""
    maska = pd.Series(True, index=klasy.index)
    for p in szukane:
        maska &= klasy[p].eq(1)
    for p in unikane:
        maska &= klasy[p].ne(1)
    if "WariantRozszerzen" in klasy:
        for i, klasa in klasy.loc[klasy["WariantRozszerzen"].notna()].iterrows():
            plan = plan_klasy(klasa)
            if plan:
                maska.at[i] = plan.pasuje(set(szukane), set(unikane))
    return maska


def pary_rozszerzen(
    klasy: pd.DataFrame,
    szukane: list[str] | None = None,
    unikane: list[str] | None = None,
) -> pd.DataFrame:
    """Zlicza w już odfiltrowanych grupach tylko pary możliwe razem z kryteriami."""
    nazwy = [p for p in ALL_SUBJECTS if p in klasy]
    if not nazwy or klasy.empty:
        return pd.DataFrame(0, index=nazwy, columns=nazwy, dtype=int)
    wybor = (
        klasy["WariantRozszerzen"].notna()
        if "WariantRozszerzen" in klasy
        else pd.Series(False, index=klasy.index)
    )
    stale = klasy.loc[~wybor, nazwy].eq(1).fillna(False).astype(int)
    pary = stale.T.dot(stale)
    wymagane, wykluczone = set(szukane or []), set(unikane or [])
    for _, klasa in klasy.loc[wybor].iterrows():
        plan = plan_klasy(klasa)
        for a, b in combinations_with_replacement(przedmioty(klasa), 2):
            if plan and not plan.pasuje(wymagane | {a, b}, wykluczone):
                continue
            pary.at[a, b] += 1
            if a != b:
                pary.at[b, a] += 1
    return pary
