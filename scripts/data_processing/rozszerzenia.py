"""Jednakowe filtry i profile dla ofert Vulcan i PZO oraz starszych arkuszy."""

import re

import pandas as pd

from ..config.constants import SKROTY_PRZEDMIOTOW

_WZORCE = {
    "wos": r"(?:wos|wiedza o społeczeństwie)",
    "historia": r"historia(?! sztuki\b)",
}


def uzupelnij_rozszerzenia(klasy: pd.DataFrame) -> None:
    """Przelicza w miejscu pola pochodne bez zmian opisów i progów źródłowych.

    W PZO nawiasy kwadratowe mogą należeć do symbolu klasy. Rozszerzenia
    odczytujemy z właściwego pola, bez języków nauczanych w zwykłym zakresie.
    Przy braku opisu w starym skoroszycie zachowujemy zapisane flagi.
    """
    pusty = pd.Series("", index=klasy.index, dtype="str")
    opisy = (
        klasy.get("PrzedmiotyRozszerzone", pusty)
        .fillna("")
        .str.casefold()
        .str.split()
        .str.join(" ")
    )
    profil = pusty.copy()
    for nazwa, skrot in SKROTY_PRZEDMIOTOW.items():
        wzorzec = _WZORCE.get(nazwa, re.escape(nazwa))
        obecny = opisy.str.contains(rf"\b{wzorzec}\b", na=False)
        if nazwa in klasy:
            zapisany = pd.to_numeric(klasy[nazwa], errors="coerce").eq(1)
            obecny = obecny.where(opisy.ne(""), zapisany.fillna(False))
        klasy[nazwa] = obecny.astype(int)
        profil.loc[obecny] += skrot + "-"

    profil = profil.str.rstrip("-").replace("", pd.NA)
    if "Zawod" in klasy:
        # W technikum ten sam zestaw rozszerzeń może prowadzić do różnych zawodów.
        profil = klasy["Zawod"].replace("", pd.NA).fillna(profil)
    if "Profil" in klasy:
        # Opis Vulcana może zawierać także nazwę zawodu lub specjalności.
        pzo = klasy.get("OddzialNazwaPzo", pusty).fillna("").str.strip().ne("")
        poprzedni = klasy["Profil"].replace("", pd.NA)
        profil = profil.where(pzo | poprzedni.isna(), poprzedni)
    klasy["Profil"] = profil
