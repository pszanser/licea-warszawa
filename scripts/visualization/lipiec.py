"""Widok wyników kwalifikacji. Filtry szkoły nie ukrywają pełnego raportu."""

from functools import partial

import pandas as pd
import streamlit as st

from scripts.data_processing.wyniki_2026 import (
    BRAK_WYNIKU,
    DATA_WYNIKOW,
    INNY_TYP,
    ZRODLO_WYNIKOW,
    ZWYKLA_SKALA,
    dolacz_wyniki,
    wczytaj_wyniki,
)
from scripts.visualization.tabele import eksport_excel, punkty, tabela_miasta


@st.cache_data(show_spinner=False)
def wyniki_lipcowe(
    klasy: pd.DataFrame, wersja: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Uwzględnia zmiany w obu plikach, także podmianę raportu bez zmiany oferty."""
    return dolacz_wyniki(klasy, wczytaj_wyniki())


def wyszukaj_wyniki(miasto: pd.DataFrame, tekst: str, zakres: str) -> pd.DataFrame:
    """Szuka dosłownie w oznaczeniu, nazwie szkoły, dzielnicy lub po numerze."""
    wynik = miasto
    if zakres == "Bez pary w PZO":
        wynik = wynik[wynik["source_class_id"].isna()]
    elif zakres == "Różne typy oddziału":
        wynik = wynik[wynik["InnyTypOddzialu"]]
    szukane = tekst.strip().casefold()
    if szukane.isdecimal():
        return wynik[wynik["Lp"].astype(str).eq(szukane)]
    if szukane:
        opis = (
            wynik[["NazwaSzkoly", "GrupaMiasto", "Dzielnica"]]
            .agg(" ".join, axis=1)
            .str.casefold()
        )
        for slowo in szukane.split():
            wynik = wynik.loc[opis.loc[wynik.index].str.contains(slowo, regex=False)]
    return wynik


def _zamknij_raport() -> None:
    """Wyłącza przywracanie okna po odświeżeniu mapy."""
    st.session_state.pop("raport_miasta_otwarty", None)


def przycisk_raportu(miasto: pd.DataFrame) -> None:
    """Utrzymuje otwarte okno przy automatycznym odświeżeniu mapy Folium."""
    if st.button(
        f"Wyniki miasta ({len(miasto)})",
        icon=":material/table_view:",
        key="wyniki_miasta",
    ):
        st.session_state["raport_miasta_otwarty"] = True
    if st.session_state.get("raport_miasta_otwarty"):
        pokaz_raport(miasto)


@st.dialog("Wyniki kwalifikacji w Warszawie", width="large", on_dismiss=_zamknij_raport)
def pokaz_raport(miasto: pd.DataFrame) -> None:
    """Udostępnia także wyniki bez pary w kwietniowej ofercie."""
    st.markdown(
        f"[Raport miasta z {DATA_WYNIKOW}]({ZRODLO_WYNIKOW}) dotyczy **zakwalifikowanych** "
        "przed potwierdzeniem woli przyjęcia. Filtry mapy tutaj nie działają."
    )
    st.caption(
        "Wyniki powyżej 200 pkt i wpisy „Laureat” zachowujemy zgodnie z raportem. "
        "Przy innych zasadach oddziału sprawdź wymagania w szkole."
    )
    tekst = st.text_input(
        "Szkoła, klasa, dzielnica lub numer pozycji miasta",
        key="szukaj_wyniku",
        placeholder="np. Lelewela 1AH lub 91",
    )
    zakres = st.radio(
        "Powiązanie z ofertą",
        ["Wszystkie", "Bez pary w PZO", "Różne typy oddziału"],
        horizontal=True,
        key="zakres_wynikow",
    )
    wynik = wyszukaj_wyniki(miasto, tekst, zakres)
    st.caption(f"Liczba wyników · {len(wynik)} z {len(miasto)}")
    if wynik.empty:
        st.info("Nie ma takiej pozycji. Zmień zakres lub wpisz fragment nazwy.")
    else:
        st.dataframe(
            tabela_miasta(wynik),
            width="stretch",
            hide_index=True,
            key="tabela_wynikow",
            column_config={"Poz. miasta": st.column_config.NumberColumn(pinned=True)},
        )
    st.download_button(
        f"Pobierz wszystkie wyniki miasta ({len(miasto)})",
        data=partial(
            eksport_excel, {"Zakwalifikowani": tabela_miasta(miasto, do_excel=True)}
        ),
        file_name="warszawa_zakwalifikowani_2026-07-20.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="pobierz_miasto",
        on_click="ignore",
        icon=":material/download:",
    )


def pokaz_wynik_klasy(klasa: pd.Series) -> None:
    """Wskazuje pochodzenie wyniku oraz ewentualne inne kryteria punktacji."""
    if pd.isna(klasa.get("Minimum2026")):
        st.info(
            f"{BRAK_WYNIKU}. Nie udało się potwierdzić pary dla tej grupy. "
            "Nie oznacza to zera punktów ani wolnych miejsc."
        )
        return
    with st.container(border=True):
        st.markdown(
            f"**Zakwalifikowani · {DATA_WYNIKOW}** · "
            f"[poz. {int(klasa['Lp'])} w tabeli miasta]({ZRODLO_WYNIKOW})"
        )
        with st.grid(3, min_column_width=130, gap="small"):
            for nazwa in ("Minimum", "Mediana", "Maksimum"):
                st.metric(nazwa, punkty(klasa[nazwa + "2026"]))
        if klasa["Punktacja2026"] == INNY_TYP:
            st.warning(
                f"{INNY_TYP}. PZO podaje „{klasa['TypOddzialuPzo']}”, "
                f"a miasto „{klasa['TypOddzialuZrodlo']}”. Sprawdź kryteria w szkole."
            )
        elif klasa["Punktacja2026"] != ZWYKLA_SKALA:
            st.warning(
                "W tym oddziale mogą obowiązywać dodatkowe kryteria lub inna skala punktów."
            )
        st.caption(
            "Wynik przed potwierdzeniem woli przyjęcia. "
            f"Powiązanie z ofertą PZO · {klasa['Dopasowanie']}."
        )
