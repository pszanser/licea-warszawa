"""Wybór klas z mapy, listy i dopasowania oraz odtwarzanie porównania z URL."""

from functools import partial
from pathlib import Path

import pandas as pd
import streamlit as st

from scripts.asystent.porownanie import pytanie_do_asystenta
from scripts.data_processing.wyniki_2026 import ZRODLO_WYNIKOW
from scripts.visualization.polacz_ai import przycisk_polaczenia
from scripts.visualization.porownanie import (
    LIMIT_KLAS,
    arkusze_porownania,
    link_porownania,
    sprawdz_wybor,
    tabela_html,
    zestawienie_klas,
)
from scripts.visualization.tabele import eksport_excel

ZAKLADKA = "⚖️ Porównaj"
STYLE = Path(__file__).with_name("porownanie.css")


def _klucz(rok: int) -> str:
    """Przechowuje osobną listę dla każdego rocznika, niezależną od widżetu."""
    return f"porownanie_{rok}"


def rok_z_linku(lata: list[int]) -> int | None:
    """Odczytuje link raz, przed utworzeniem widżetów roku i zakładek."""
    if st.session_state.get("link_odczytany"):
        return None
    st.session_state["link_odczytany"] = True
    identyfikatory = st.query_params.get_all("klasa")
    if not identyfikatory:
        return None
    roczniki = st.query_params.get_all("rok")
    if len(roczniki) != 1 or roczniki[0] not in {str(rok) for rok in lata}:
        st.warning(
            "Link do porównania nie zawiera jednego dostępnego roku. Wybierz klasy ponownie."
        )
        return None
    rok = int(roczniki[0])
    st.session_state[_klucz(rok)] = identyfikatory
    st.session_state["otworz_porownanie"] = True
    return rok


def przygotuj_porownanie(rok: int, klasy: pd.DataFrame) -> list[str]:
    """Sprawdza identyfikatory przed użyciem i synchronizuje adres bez pól prywatnych."""
    klucz = _klucz(rok)
    poprzednie = st.session_state.get(klucz, [])
    wybrane = sprawdz_wybor(poprzednie, set(klasy["IdPorownania"].dropna()))
    if poprzednie != wybrane:
        st.warning(
            "Pominęliśmy nieznane lub powtórzone klasy albo pozycje powyżej limitu pięciu. Sprawdź zestawienie."
        )
    st.session_state[klucz] = wybrane
    if st.session_state.pop("otworz_porownanie", False):
        st.session_state["active_view"] = ZAKLADKA
    if wybrane:
        if (
            st.query_params.get_all("rok") != [str(rok)]
            or st.query_params.get_all("klasa") != wybrane
            or set(st.query_params) != {"rok", "klasa"}
        ):
            st.query_params.from_dict({"rok": str(rok), "klasa": wybrane})
    elif "klasa" in st.query_params:
        st.query_params.clear()
    return wybrane


def przycisk_porownania(klasa: pd.Series, miejsce: str) -> None:
    """Dodaje wybraną grupę i otwiera tę samą listę z mapy lub dopasowania."""
    rok = int(klasa["year"])
    klucz = _klucz(rok)
    wybor = st.session_state.get(klucz, [])
    ident = klasa["IdPorownania"]
    if pd.isna(ident):
        st.caption(
            "W tym archiwalnym pliku grupa ma kilka wpisów. Nie można jej jednoznacznie wskazać w linku."
        )
        return
    dodana = ident in wybor
    pelna = len(wybor) >= LIMIT_KLAS
    etykieta = "Otwórz porównanie" if dodana or pelna else "Porównaj tę klasę"
    if st.button(
        etykieta, icon=":material/compare_arrows:", key=f"dodaj_{miejsce}_{rok}_{ident}"
    ):
        if not dodana and not pelna:
            st.session_state[klucz] = [*wybor, ident]
        st.session_state["otworz_porownanie"] = True
        st.rerun()
    if pelna and not dodana:
        st.caption(
            "Zestawienie ma już pięć klas. Usuń jedną w zakładce Porównaj, aby dodać tę klasę."
        )


def _zmien_wybor(rok: int, widzet: str | None = None) -> None:
    """Aktualizuje listę przed przebudowaniem zakładek."""
    st.session_state[_klucz(rok)] = list(st.session_state[widzet]) if widzet else []


@st.cache_data(show_spinner=False)
def etykiety_klas(klasy: pd.DataFrame) -> dict[str, str]:
    """Pozwala szukać szkoły, profilu i kodu, w tym równobrzmiących grup."""
    nazwy = (
        klasy["NazwaSzkoly"]
        .str.removesuffix(" w Warszawie")
        .str.replace("Liceum Ogólnokształcące", "LO", regex=False)
        .str.replace(" z Oddziałami Dwujęzycznymi", " dwujęzyczne", regex=False)
    )
    kod = klasy["OddzialNazwa"].str.split(" - ", n=1).str[0]
    opis = kod + " · " + nazwy + " · " + klasy["Dzielnica"].fillna("")
    opis = opis.where(
        ~opis.duplicated(keep=False), opis + " · " + klasy["IdPorownania"]
    )
    return dict(zip(klasy["IdPorownania"], opis))


def pokaz_porownanie(
    rok: int,
    klasy: pd.DataFrame,
    pasujace: pd.DataFrame,
    wybor: list[str],
    szczegoly: pd.DataFrame,
) -> None:
    """Pokazuje zestawienie w kolejności dodania, niezależnie od filtrów mapy."""
    with st.container(horizontal=True, vertical_alignment="center"):
        st.subheader(f"Porównanie klas · {rok}", width="content")
        przycisk_polaczenia(rok)
    if klasy["IdPorownania"].isna().any():
        st.warning(
            "W tym archiwalnym pliku niektóre grupy powtarzają się. Do porównania możesz dodać tylko jednoznaczne wpisy."
        )
        klasy = klasy.dropna(subset=["IdPorownania"])
        pasujace = pasujace.dropna(subset=["IdPorownania"])
    etykiety = etykiety_klas(
        klasy[["IdPorownania", "NazwaSzkoly", "OddzialNazwa", "Dzielnica"]]
    )
    opcje = list(etykiety)
    if len(pasujace) < len(klasy):
        ogranicz = st.toggle(
            f"Szukaj tylko w wynikach filtrów ({len(pasujace)})",
            value=True,
            key=f"wewnatrz_filtrow_{rok}",
        )
        if ogranicz:
            opcje = list(dict.fromkeys([*wybor, *pasujace["IdPorownania"]]))
        st.caption("Wybrane klasy zostają w porównaniu także po zmianie filtrów.")
    widzet = f"wybor_klas_{rok}"
    st.session_state[widzet] = wybor
    st.multiselect(
        f"Dodaj klasy do porównania ({len(wybor)} z {LIMIT_KLAS})",
        opcje,
        format_func=etykiety.__getitem__,
        key=widzet,
        max_selections=LIMIT_KLAS,
        placeholder="Wpisz nazwę szkoły, dzielnicę lub kod klasy",
        on_change=_zmien_wybor,
        args=(rok, widzet),
        select_all=False,
        wrap=False,
    )
    if not wybor:
        st.info(
            "Wybierz do pięciu klas powyżej. Możesz też zacząć od przycisku „Porównaj tę klasę” pod mapą."
        )
        return
    tabela = zestawienie_klas(klasy, wybor, szczegoly)
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        with st.popover("Udostępnij", icon=":material/link:"):
            st.write(
                "Skopiuj link do tego zestawienia. Zawiera tylko rok i identyfikatory klas."
            )
            st.code(
                link_porownania(st.context.url, rok, wybor),
                language=None,
                wrap_lines=True,
            )
        with st.popover("Zapytaj AI", icon=":material/chat:"):
            st.write(
                "Skopiuj pytanie ikoną w prawym górnym rogu tekstu. "
                "Wklej je do swojego czatu, np. ChatGPT lub Claude."
            )
            st.caption(
                "Pytanie zawiera publiczne dane klas i link. Aplikacja sama niczego "
                "nie wysyła do AI. Pomiń nazwisko, adres i dokumenty ucznia."
            )
            with st.container(key="pytanie_dla_ai"):
                st.code(
                    pytanie_do_asystenta(tabela),
                    language=None,
                    wrap_lines=True,
                    height=250,
                )
        st.download_button(
            "Pobierz Excel",
            data=partial(eksport_excel, arkusze_porownania(tabela)),
            file_name=f"porownanie_klas_{rok}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            on_click="ignore",
            key=f"pobierz_porownanie_{rok}",
            icon=":material/download:",
        )
        st.button(
            "Wyczyść",
            key="wyczysc_porownanie",
            icon=":material/delete_outline:",
            on_click=_zmien_wybor,
            args=(rok,),
        )
        roznice = len(wybor) > 1 and st.toggle("Tylko różnice", key="tylko_roznice")
    if len(wybor) == 1:
        st.caption("Dodaj drugą klasę, aby sprawdzić różnice.")
    if "Min. 2026" in tabela:
        st.caption(
            f"[Warszawa · zakwalifikowani 20.07.2026]({ZRODLO_WYNIKOW}) przed potwierdzeniem woli przyjęcia. Porównuj punkty w tej samej skali."
        )
    else:
        st.caption(
            "Minimum szkoły może pochodzić z innej klasy. Sprawdź rok progu i rok rankingu."
        )
    st.html(STYLE)
    st.html(tabela_html(tabela, roznice))
    st.caption(
        "Przesuwaj tabelę w bok, by zobaczyć kolejne klasy. Kreska oznacza brak danych. Wyniki nie gwarantują przyjęcia."
    )
    st.caption(
        "Rozszerzenia według oferty szkoły. Warianty wyboru rozdzielamy tam, gdzie szkoła opisała zasady. "
        "Link do trasy otwiera Google Maps bez wpisanego punktu startowego."
    )
