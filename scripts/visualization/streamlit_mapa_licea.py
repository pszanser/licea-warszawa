import logging
import sys
import os
from functools import partial
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
import folium
from folium.plugins import Fullscreen, LocateControl, HeatMap
from folium.utilities import JsCode
import streamlit as st

logger = logging.getLogger(__name__)

# Wszystkie etykiety widżetów zapisane w jednym miejscu,
# co ułatwia ewentualne modyfikacje i umożliwia resetowanie
# stanu za pomocą wspólnej listy kluczy.

FILTER_LABELS = {
    "school_type": "Wybierz typ szkoły:",
    "ranking_filter": "Pozycja w rankingu liceów (Perspektywy)",
    "ranking_top": "Pokaż licea z TOP:",
    "school_names": "Wybierz szkoły do wyświetlenia:",
    "class_types": "Wybierz typy oddziałów:",
    "wanted_subjects": "Wybierz poszukiwane przedmioty:",
    "avoided_subjects": "Wybierz unikane przedmioty:",
    "first_languages": "Pierwszy język:",
    "first_language_levels": "Poziom pierwszego języka:",
    "second_languages": "Drugi język:",
    "second_language_levels": "Poziom drugiego języka:",
    "points_range": "Zakres minimów szkół:",
    "show_heatmap": "Pokaż mapę cieplną szkół",
}

FILTER_HELPS = {
    "school_type": "Ogranicz listę do wybranego typu, np. liceum",
    "ranking_filter": "Filtr używa najnowszego dostępnego rankingu",
    "ranking_top": "Wybierz 'Wszystkie' aby nie ograniczać po rankingu",
    "school_names": "Filtrowanie konkretnych szkół wg ich nazw",
    "class_types": "Np. ogólnodostępny [O], dwujęzyczny [D] lub klasa wstępna [DW] w archiwum.",
    "wanted_subjects": "Klasa musi oferować wszystkie wybrane rozszerzenia. WOS to wiedza o społeczeństwie. Historia i historia sztuki są osobnymi przedmiotami.",
    "avoided_subjects": "Pomijamy rozszerzenia obowiązkowe. Gdy opis potwierdza wybór, sprawdzamy, czy można ominąć te przedmioty.",
    "first_languages": "Klasa musi oferować wybrany pierwszy język",
    "first_language_levels": "Działa tylko dla roczników z informacją o poziomie",
    "second_languages": "Klasa musi oferować wybrany drugi język",
    "second_language_levels": "Działa tylko dla roczników z informacją o poziomie",
    "points_range": "Wybierz zakres minimum całej szkoły. Progi poszczególnych klas mogą być wyższe",
    "show_heatmap": "Zobacz zagęszczenie placówek",
}

FILTER_DEFAULTS = {
    "school_type": [],
    "towns": [],
    "districts": [],
    "school_names": [],
    "class_types": [],
    "wanted_subjects": [],
    "avoided_subjects": [],
    "first_languages": [],
    "first_language_levels": [],
    "second_languages": [],
    "second_language_levels": [],
    "show_heatmap": False,
    # Uwaga: ranking_top i points_range nie są tutaj — Streamlit nadaje im
    # początkową wartość z konstruktora widgetu (selectbox `index=0`,
    # slider `value=(min, max)`), a reset filtrów po prostu popuje wszystkie
    # klucze widgetów z session_state.
}

# Wykresy tabu Wizualizacje – etykiety i domyślny zestaw widocznych pozycji.
CHART_OPTIONS = {
    "histogram": "Progi klas ogólnodostępnych",
    "bar_district": "Liczba klas w dzielnicach",
    "scatter_rank": "Ranking vs próg punktowy",
    "cooccurrence": "Współwystępowanie rozszerzeń",
    "bubble_commute": "Czas dojazdu vs próg (bąbelkowy)",
}
CHART_DEFAULT_SELECTION = ["histogram", "bar_district", "scatter_rank"]


# Dodaj katalog 'scripts' do sys.path, aby umożliwić importy z generate_map.py i innych modułów
scripts_dir = Path(__file__).resolve().parent.parent
if str(scripts_dir) not in sys.path:
    sys.path.insert(0, str(scripts_dir))

# Import funkcji z generate_map.py
from visualization.generate_map import (
    RESULTS_DIR,
    WARSAW_CENTER_COORDS,
    get_app_or_latest_xls_file,
    get_available_years,
    get_default_year,
    load_metadata,
    load_quality,
    load_school_data,
    load_classes_data,
    dzielnice_szkol,
    miejscowosci_szkol,
    get_subjects_from_dataframe,
    get_language_filter_options_from_dataframe,
    apply_filters_to_classes,
    aggregate_filtered_class_data,
    add_school_markers_to_map,
    build_legacy_threshold_display_table,
    build_offer_2026_display_table,
    display_cell,
    find_school_by_map_point,
    format_points_display,
    posortuj_oferte,
    select_school_classes_for_year,
    threshold_certainty_display,
    threshold_range_display,
)
from visualization import plots
from visualization.release_notes import load_latest_release_notes
from scripts.asystent.linki import ustawienia_z_linku
from scripts.data_processing.profile_klas import plan_klasy
from scripts.data_processing.wyniki_2026 import (
    DATA_WYNIKOW,
    ETAP_WYNIKOW,
    PLIK_WYNIKOW,
    ZRODLO_WYNIKOW,
    ZWYKLA_SKALA,
)
from scripts.visualization.lipiec import (
    pokaz_wynik_klasy,
    przycisk_raportu,
    wyniki_lipcowe,
)
from scripts.visualization.polacz_ai import przycisk_polaczenia
from scripts.visualization.porownanie import (
    identyfikatory_klas,
    klucz_tabeli_klas,
    plan_rozszerzen,
    opis_jezykow,
)
from scripts.visualization.porownywarka import (
    ZAKLADKA,
    pokaz_porownanie,
    przygotuj_porownanie,
    przycisk_porownania,
    rok_z_linku,
)
from visualization.tabele import (
    etykiety_szkol,
    klucz_szkoly,
    punkty,
    eksport_excel,
    opis_odniesienia,
    tabela_klas,
    tabela_szkol,
)
from analysis.score import (
    add_distance_from_point,
    haversine_km,
    score_personalized_classes,
    select_start_point,
    shortlist_schools_by_distance,
)
from api_clients.googlemaps_api import build_gmaps_client, geocode_address

RELEASE_NOTES_URL = (
    "https://github.com/pszanser/licea-warszawa/blob/main/HISTORIA_ZMIAN.md"
)
PZO_URL = "https://rekrutacje-warszawa.pzo.edu.pl/omikron-public/"

FIT_DISPLAY_COLUMNS = {
    "FitScore": "Dopasowanie",
    "NazwaSzkoly": "Szkoła",
    "OddzialNazwa": "Klasa",
    "MinProg": "Próg",
    "ZrodloOceny": "Źródło progu",
    "AdmitMargin": "Margines pkt",
    "RyzykoProgu": "Ryzyko progu",
    "OdlegloscKm": "Odległość km",
    "RankingPoz": "Ranking",
    "RankingScore": "Ranking pkt",
    "AdmissionScore": "Próg pkt",
    "DistanceScore": "Bliskość pkt",
    "ProfileScore": "Profil pkt",
    "BrakiDanych": "Braki danych",
    "Dlaczego": "Dlaczego",
    "Dzielnica": "Dzielnica",
    "PrzedmiotyRozszerzone": "Rozszerzenia",
    "Zawod": "Zawód",
    "JezykiObce": "Języki",
    "LiczbaMiejsc": "Miejsca",
}


def render_release_notes_expander() -> None:
    """Pokazuje w sidebarze najnowszy wpis z historii zmian."""
    latest_release_notes = load_latest_release_notes()
    with st.expander("🆕 Co nowego?", expanded=False):
        if latest_release_notes:
            st.markdown(latest_release_notes)
        else:
            st.caption("Historia zmian będzie dostępna po opublikowaniu aktualizacji.")
        st.link_button("Pełna historia zmian", RELEASE_NOTES_URL)


FIT_START_POINT_KEY = "fit_start_point"
FIT_START_POINT_HINT_KEY = "fit_start_point_hint_shown"
FIT_LAST_MAP_CLICK_KEY = "fit_last_map_click"
FIT_START_POINT_FEEDBACK_KEY = "fit_start_point_feedback"
PZO_MAP_SELECTED_SCHOOL_KEY = "pzo_map_selected_school_id"
FIT_SCHOOL_SUMMARY_COLUMNS = [
    "FitScore",
    "NazwaSzkoly",
    "Liczba pasujących klas",
    "Liczba ocenionych klas",
    "Dzielnica",
    "OddzialNazwa",
    "OdlegloscKm",
    "RankingScore",
    "AdmissionScore",
    "DistanceScore",
    "ProfileScore",
    "RankingPoz",
    "MinProg",
    "ZrodloOceny",
    "AdmitMargin",
    "RyzykoProgu",
    "BrakiDanych",
    "PrzedmiotyRozszerzone",
    "Dlaczego",
    "SzkolaLat",
    "SzkolaLon",
]

# Centrum Warszawy używane do walidacji zgeokodowanych adresów.
WARSAW_VALIDATION_CENTER = (52.2297, 21.0122)
WARSAW_VALIDATION_RADIUS_KM = 40.0


def _remember_start_point(
    point: tuple[float, float], source: str, label: str | None = None
) -> None:
    """Zapisuje punkt startowy do session_state w jednej, ujednoliconej strukturze."""
    st.session_state[FIT_START_POINT_KEY] = {
        "lat": float(point[0]),
        "lon": float(point[1]),
        "source": source,
        "label": label,
    }


def _point_event_key(point: tuple[float, float] | None) -> tuple[float, float] | None:
    """Stabilny klucz zdarzenia kliknięcia, żeby nie obsługiwać starego kliku ponownie."""
    if point is None:
        return None
    try:
        return (round(float(point[0]), 6), round(float(point[1]), 6))
    except (TypeError, ValueError, IndexError):
        return None


def _get_last_map_click_key() -> tuple[float, float] | None:
    value = st.session_state.get(FIT_LAST_MAP_CLICK_KEY)
    if not isinstance(value, (tuple, list)) or len(value) != 2:
        return None
    try:
        return (float(value[0]), float(value[1]))
    except (TypeError, ValueError):
        return None


def _mark_map_click_as_handled(point: tuple[float, float] | None) -> None:
    point_key = _point_event_key(point)
    if point_key is not None:
        st.session_state[FIT_LAST_MAP_CLICK_KEY] = point_key


def _clear_start_point() -> None:
    """Czyści punkt bez odtwarzania ostatniego zapamiętanego kliku z mapy."""
    current_click = select_start_point(
        st.session_state.get("schools_map") or {}, allow_center=False
    )
    _mark_map_click_as_handled(current_click)
    st.session_state.pop(FIT_START_POINT_KEY, None)


def _push_start_point_feedback(kind: str, text: str) -> None:
    messages = st.session_state.get(FIT_START_POINT_FEEDBACK_KEY, [])
    if not isinstance(messages, list):
        messages = []
    messages.append({"kind": kind, "text": text})
    st.session_state[FIT_START_POINT_FEEDBACK_KEY] = messages


def _render_start_point_feedback() -> None:
    messages = st.session_state.pop(FIT_START_POINT_FEEDBACK_KEY, [])
    if not isinstance(messages, list):
        return
    for message in messages:
        kind = message.get("kind")
        text = message.get("text")
        if not text:
            continue
        if kind == "success":
            st.success(text)
        elif kind == "warning":
            st.warning(text)
        else:
            st.info(text)


def _get_remembered_start_point() -> dict | None:
    value = st.session_state.get(FIT_START_POINT_KEY)
    if not isinstance(value, dict):
        return None
    try:
        lat = float(value.get("lat"))  # type: ignore[arg-type]
        lon = float(value.get("lon"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return {
        "lat": lat,
        "lon": lon,
        "source": value.get("source") or "nieznane",
        "label": value.get("label"),
    }


def _format_start_point(lat: float, lon: float) -> str:
    return f"{lat:.5f}, {lon:.5f}"


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def _geocode_address_cached(address: str) -> tuple[float, float] | None:
    """Geokoduje adres przez Google Maps z cache 24h. Zwraca None gdy brak klucza/wyniku."""
    gmaps = build_gmaps_client()
    if gmaps is None:
        return None
    return geocode_address(
        gmaps,
        address,
        region="pl",
        components={"administrative_area": "mazowieckie"},
    )


def _normalize_address(address: str) -> str:
    """Dodaje ', Warszawa' jeśli adres nie wskazuje miasta – poprawia trafność geokodowania."""
    cleaned = " ".join(address.strip().split())
    if not cleaned:
        return cleaned
    lower = cleaned.lower()
    if "warszaw" in lower or "warsaw" in lower:
        return cleaned
    return f"{cleaned}, Warszawa"


def _profile_do_tabeli(klasy: pd.DataFrame) -> pd.DataFrame:
    """Podstawia opis do tabel i eksportu, zachowując pole źródłowe dla karty klasy."""
    if "ProfilDoWyswietlenia" not in klasy:
        return klasy
    return klasy.assign(
        PrzedmiotyRozszerzone=klasy["ProfilDoWyswietlenia"].fillna(
            klasy["PrzedmiotyRozszerzone"]
        )
    )


def _summarize_best_schools_for_display(fit_results: pd.DataFrame) -> pd.DataFrame:
    """Liczy wszystkie pasujące klasy, a szkoły porządkuje według najlepszej oceny."""
    if fit_results.empty:
        return fit_results.iloc[0:0].copy()

    klucz = klucz_szkoly(fit_results)
    required = {klucz, "FitScore"}
    missing = required.difference(fit_results.columns)
    if missing:
        missing_text = ", ".join(sorted(missing))
        raise ValueError(f"Brak kolumn do podsumowania szkół: {missing_text}")

    counts = (
        fit_results.groupby(klucz)["FitScore"]
        .agg(["size", "count"])
        .rename(
            columns={
                "size": "Liczba pasujących klas",
                "count": "Liczba ocenionych klas",
            }
        )
    )
    best_schools = (
        fit_results.dropna(subset=["FitScore"])
        .sort_values("FitScore", ascending=False, kind="stable")
        .drop_duplicates(klucz)
        .join(counts, on=klucz, validate="one_to_one")
    )
    summary_cols = [
        col for col in FIT_SCHOOL_SUMMARY_COLUMNS if col in best_schools.columns
    ]
    return best_schools[summary_cols].copy()


def create_schools_map_streamlit(
    df_schools_to_display: pd.DataFrame,
    class_count_per_school: dict,
    filtered_class_details_per_school: dict,
    school_summary_from_filtered: dict,
    show_heatmap: bool = False,
    start_point: tuple[float, float] | None = None,
    show_details_hint: bool = False,
    dopasuj_widok: bool = False,
):
    """
    Tworzy i zwraca mapę Folium z lokalizacjami szkół, korzystając z add_school_markers_to_map.

    Gdy podano start_point (lat, lon), rysuje na mapie dodatkową pinezkę reprezentującą
    punkt startowy użytkownika z zakładki "Moje dopasowanie" oraz dodaje do popupów
    szkół link „🚌 Sprawdź dojazd z Twojego punktu" kierujący do Google Maps transit.
    """
    m = folium.Map(location=WARSAW_CENTER_COORDS, zoom_start=11)
    # Gdy dół ramki wychodzi poza ekran, domyślne przejęcie fokusu przez
    # Leaflet przesuwa stronę między wciśnięciem i puszczeniem przycisku.
    # Zostawiamy obsługę klawiatury, ale zatrzymujemy mapę pod kursorem.
    m.on(
        mousedown=JsCode(
            "function () { this.getContainer().focus({preventScroll: true}); }"
        )
    )
    Fullscreen().add_to(m)
    LocateControl().add_to(m)

    origin_lat: float | None = None
    origin_lon: float | None = None
    if start_point is not None:
        try:
            origin_lat = float(start_point[0])
            origin_lon = float(start_point[1])
        except (TypeError, ValueError, IndexError):
            origin_lat = origin_lon = None

    if not df_schools_to_display.empty:
        add_school_markers_to_map(
            folium_map_object=m,
            df_schools_to_display=df_schools_to_display,
            class_count_per_school=class_count_per_school,
            filtered_class_details_per_school=filtered_class_details_per_school,
            school_summary_from_filtered=school_summary_from_filtered,
            origin_lat=origin_lat,
            origin_lon=origin_lon,
            show_details_hint=show_details_hint,
        )
        if dopasuj_widok:
            punkty = df_schools_to_display[["SzkolaLat", "SzkolaLon"]].dropna()
            if not punkty.empty:
                # Domyślny widok Warszawy może nie obejmować żadnej z wybranych szkół.
                m.fit_bounds(
                    punkty.agg(["min", "max"]).values.tolist(),
                    padding=(32, 32),
                    max_zoom=15,
                )

    if show_heatmap and not df_schools_to_display.empty:
        heat_data = df_schools_to_display[["SzkolaLat", "SzkolaLon"]].values.tolist()
        HeatMap(heat_data, name="HeatMap").add_to(m)

    if start_point is not None:
        if origin_lat is not None and origin_lon is not None:
            folium.Marker(
                location=[origin_lat, origin_lon],
                tooltip="Twój punkt startowy",
                popup="Punkt startowy do dopasowania",
                icon=folium.Icon(color="purple", icon="home", prefix="fa"),
            ).add_to(m)
    return m


def get_unique_school_names(
    df_schools: pd.DataFrame, etykiety: pd.Series | None = None
) -> list[str]:
    """Zwraca etykiety filtra. Przy powtórzonych nazwach uwzględnia adres szkoły."""
    nazwy = (
        df_schools["NazwaSzkoly"]
        if etykiety is None
        else df_schools[etykiety.index.name].map(etykiety)
    )
    return sorted(nazwy.dropna().unique())


def _opcje_filtra_szkol(
    szkoly: pd.DataFrame,
    etykiety: pd.Series,
    wybrane_nazwy: list[str],
    typy: list[str],
    top: int | None,
) -> tuple[list[str], str | None]:
    """Zawęża podpowiedzi, zachowując zaznaczone szkoły z bieżącego rocznika."""
    wybrane = szkoly[etykiety.index.name].map(etykiety).isin(wybrane_nazwy)
    pasuja = pd.Series(True, index=szkoly.index)
    wskazowki = []
    if typy:
        zgodny_typ = szkoly["TypSzkoly"].isin(typy)
        if (wybrane & ~zgodny_typ).any():
            wskazowki.append("Zmień typ szkoły lub wyczyść ten filtr.")
        pasuja &= zgodny_typ
    if top is not None and "RankingPoz" in szkoly:
        w_rankingu = szkoly["RankingPoz"].le(top).fillna(False)
        if (wybrane & ~w_rankingu).any():
            wskazowki.append(
                f"Aby wyłączyć limit TOP {top}, wybierz „Wszystkie” w rankingu."
            )
        pasuja &= w_rankingu

    # Streamlit usuwa z zaznaczenia wartości, których nie ma w opcjach widżetu.
    opcje = get_unique_school_names(szkoly.loc[pasuja | wybrane], etykiety)
    if not wskazowki:
        return opcje, None
    if (wybrane & pasuja).any():
        opis = "Filtry wykluczają część wybranych szkół."
    elif wybrane.sum() == 1:
        opis = "Wybrana szkoła nie spełnia kryteriów."
    else:
        opis = "Żadna z wybranych szkół nie spełnia kryteriów."
    return opcje, " ".join([opis, *wskazowki])


def get_filter_ranking_year(df_schools: pd.DataFrame, fallback_year: int) -> int:
    if "RankingRok" not in df_schools.columns:
        return int(fallback_year)
    years = pd.to_numeric(df_schools["RankingRok"], errors="coerce").dropna()
    return int(years.max()) if not years.empty else int(fallback_year)


@st.cache_data(ttl=60, show_spinner=False)
def get_app_or_latest_xls_file_cached(directory: Path) -> Path | None:
    return get_app_or_latest_xls_file(directory)


@st.cache_data(show_spinner=False)
def get_available_years_cached(excel_file: Path, data_version: int) -> list[int]:
    _ = data_version
    return get_available_years(excel_file)


@st.cache_data(show_spinner=False)
def get_default_year_cached(
    excel_file: Path, data_version: int, available_years: tuple[int, ...]
) -> int:
    _ = data_version
    return get_default_year(excel_file, list(available_years))


@st.cache_data(show_spinner=False)
def load_metadata_cached(
    excel_file: Path, selected_year: int | None, data_version: int
) -> pd.DataFrame:
    _ = data_version
    return load_metadata(excel_file, selected_year)


@st.cache_data(show_spinner=False)
def load_quality_cached(
    excel_file: Path, selected_year: int | None, data_version: int
) -> pd.DataFrame:
    _ = data_version
    return load_quality(excel_file, selected_year)


@st.cache_data(show_spinner=False)
def load_year_sheet_cached(
    excel_file: Path,
    sheet_name: str,
    selected_year: int | None,
    data_version: int,
) -> pd.DataFrame:
    _ = data_version
    try:
        df = pd.read_excel(excel_file, sheet_name=sheet_name)
    except (ValueError, KeyError, pd.errors.EmptyDataError):
        logger.info("Pomijam brak arkusza %s w %s", sheet_name, excel_file)
        return pd.DataFrame()
    except FileNotFoundError:
        logger.warning("Brak pliku danych %s", excel_file)
        return pd.DataFrame()
    except Exception:
        logger.exception(
            "Nie udało się wczytać arkusza %s z pliku %s", sheet_name, excel_file
        )
        raise
    if selected_year is not None and "year" in df.columns:
        df = df[df["year"] == selected_year].copy()
    return df


def wczytaj_szczegoly_pzo(plik: Path, rok: int, wersja: int) -> dict[str, pd.DataFrame]:
    """Odczytuje cięższe arkusze dopiero przy otwarciu szkoły lub dopasowania."""
    return {
        arkusz: load_year_sheet_cached(plik, arkusz, rok, wersja)
        for arkusz in ("class_details", "school_details", "threshold_matches")
    }


@st.cache_data(show_spinner=False)
def load_all_data(
    excel_file: Path, selected_year: int | None, data_version: int
) -> tuple[pd.DataFrame | None, pd.DataFrame | None]:
    """Wczytuje dane szkół i klas z pliku Excel tylko raz.

    Użycie dekoratora ``st.cache_data`` sprawia, że podczas kolejnych
    uruchomień skryptu Streamlit ponowne wczytywanie pliku z dysku nie
    będzie konieczne, dopóki ścieżka lub wersja pliku się nie zmieni.
    """
    _ = data_version
    df_schools = load_school_data(excel_file, year=selected_year)
    df_classes = load_classes_data(excel_file, year=selected_year)
    if df_classes is not None and selected_year is not None:
        if "year" not in df_classes:
            # Starszy jednoroczny plik Vulcan ma powtórzone nazwy grup i adresy URL.
            df_classes["year"] = selected_year
            for dane in (df_schools, df_classes):
                if dane is not None and "IdSzkoly" in dane:
                    dane["source_school_id"] = "vulcan:" + dane["IdSzkoly"].astype(str)
            klucz = klucz_szkoly(df_classes)
            jednoznaczne = df_classes.drop_duplicates(
                [klucz, "OddzialNazwa"], keep=False
            )
            df_classes["IdPorownania"] = identyfikatory_klas(
                jednoznaczne, selected_year
            )
        else:
            df_classes["IdPorownania"] = identyfikatory_klas(df_classes, selected_year)
    return df_schools, df_classes


def _build_fit_dataframe_column_config() -> dict:
    """Konfiguracja kolumn dla tabeli wyników dopasowania (FitScore jako pasek postępu,
    spójne formatowanie liczb)."""
    return {
        "Dopasowanie": st.column_config.ProgressColumn(
            "Dopasowanie",
            help="Łączna ocena dopasowania klasy do Twoich preferencji (0–100).",
            format="%.1f",
            min_value=0,
            max_value=100,
        ),
        "Ranking pkt": st.column_config.NumberColumn(
            "Ranking pkt",
            help="Składowa oceny: pozycja w rankingu Perspektyw (0–100).",
            format="%.1f",
        ),
        "Próg pkt": st.column_config.NumberColumn(
            "Próg pkt",
            help="Ocena zapasu punktów względem progu (0–100). Nie jest prawdopodobieństwem przyjęcia.",
            format="%.1f",
        ),
        "Bliskość pkt": st.column_config.NumberColumn(
            "Bliskość pkt",
            help="Składowa oceny: bliskość punktu startowego (0–100).",
            format="%.1f",
        ),
        "Odległość km": st.column_config.NumberColumn(
            "Odległość km",
            format="%.1f km",
        ),
        "Próg": st.column_config.NumberColumn(
            "Próg",
            help="Wynik użyty do obliczenia marginesu. Sprawdź rok i źródło w sąsiedniej kolumnie.",
            format="%.2f pkt",
        ),
        "Margines pkt": st.column_config.NumberColumn(
            "Margines pkt",
            help="Różnica między Twoimi punktami a wartością z kolumny Próg.",
            format="%+.2f",
        ),
        "Ranking": st.column_config.NumberColumn(
            "Ranking",
            help="Pozycja w rankingu warszawskich liceów Perspektyw. Sprawdź rok rankingu dla szkoły.",
            format="%.0f",
        ),
        "Dojazd": st.column_config.LinkColumn(
            "🚌 Dojazd",
            help="Otwiera trasę komunikacją miejską od Twojego punktu startowego w Google Maps.",
            display_text="Sprawdź",
        ),
        "Braki danych": st.column_config.TextColumn(
            "Braki danych",
            help=(
                "Które ważone składowe nie miały danych i dlatego liczyły się jako 0."
            ),
        ),
    }


def _display_value(value, fallback: str = "—") -> str:
    if value is None:
        return fallback
    try:
        if pd.isna(value):
            return fallback
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return text if text and text.lower() != "nan" else fallback


def _first_detail_row(df: pd.DataFrame, key: str, value) -> pd.Series | None:
    if df.empty or key not in df.columns:
        return None
    value_text = str(value)
    matches = df[df[key].astype(str).eq(value_text)]
    if matches.empty:
        return None
    return matches.iloc[0]


def _format_class_option(row: pd.Series) -> str:
    return f"{row.get('NazwaSzkoly', '')} — {row.get('OddzialNazwa', '')}"


def _rows_for_school_id(df: pd.DataFrame, school_id: str | None) -> pd.DataFrame:
    if df.empty or not school_id:
        return df.iloc[0:0].copy()
    for id_col in ["source_school_id", "SzkolaIdentyfikator"]:
        if id_col not in df.columns:
            continue
        matches = df[df[id_col].astype(str).eq(str(school_id))]
        if not matches.empty:
            return matches.copy()
    return df.iloc[0:0].copy()


def _school_id_from_map_state(
    map_state: dict | None, df_schools_to_display: pd.DataFrame
) -> str | None:
    if not isinstance(map_state, dict):
        return None
    return find_school_by_map_point(
        df_schools_to_display,
        map_state.get("last_object_clicked"),
        tooltip=map_state.get("last_object_clicked_tooltip"),
        popup=map_state.get("last_object_clicked_popup"),
    )


def _detail_metric_grid(items: list[tuple[str, object]]) -> None:
    rows = [
        {"Pole": label, "Wartość": _display_value(value)}
        for label, value in items
        if _display_value(value) != "—"
    ]
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st.caption("Brak szczegółów w danych źródłowych.")


def _render_text_block(preview: object, full_text: object, label: str) -> None:
    preview_text = _display_value(preview, "")
    full = _display_value(full_text, "")
    if preview_text:
        st.write(preview_text)
    if full and full != preview_text:
        with st.expander(label, expanded=False):
            st.markdown(full)
    elif not preview_text and full:
        st.markdown(full)
    elif not preview_text and not full:
        st.caption("Brak opisu w danych źródłowych.")


def _selected_dataframe_position(table_state, row_count: int) -> int | None:
    """Zwraca tylko poprawną pozycję. Starego zaznaczenia nie przenosi na ostatni wiersz."""
    selected_rows = []
    selection = getattr(table_state, "selection", None)
    if selection is not None:
        selected_rows = list(getattr(selection, "rows", []))
    elif isinstance(table_state, dict):
        selected_rows = table_state.get("selection", {}).get("rows", [])
    if not selected_rows:
        return None
    position = int(selected_rows[0])
    return position if 0 <= position < row_count else None


def _render_summary_value(label: str, value: object) -> None:
    st.caption(label)
    st.markdown(f"**{display_cell(value)}**")


def _render_pzo_class_summary(detail: pd.Series, class_row: pd.Series) -> None:
    profil, wybor = plan_rozszerzen(class_row)
    profile_value = profil or display_cell(detail.get("Zawod"), "")
    pierwszy = opis_jezykow(class_row.get("JezykiPierwszeOpcje"))
    drugi = opis_jezykow(class_row.get("JezykiDrugieOpcje"))
    language_value = " · ".join(
        tekst
        for tekst in (
            f"I — {pierwszy}" if pierwszy else "",
            f"II — {drugi}" if drugi else "",
        )
        if tekst
    ) or display_cell(detail.get("JezykiObce"))
    with st.grid(3, min_column_width=190):
        with st.container():
            _render_summary_value(
                "Miejsca", format_points_display(detail.get("LiczbaMiejsc"))
            )
        with st.container():
            _render_summary_value("Rozszerzenia / zawód", profile_value)
        with st.container():
            _render_summary_value("Języki", language_value)
    if wybor:
        st.caption(f"Do wyboru · {wybor}")
    if pd.notna(class_row.get("UwagaProfilu")):
        st.info(class_row["UwagaProfilu"])
    plan = plan_klasy(class_row)
    if plan and plan.zrodlo:
        st.caption(f"[Sprawdź źródło informacji o profilu ↗]({plan.zrodlo})")
    etykieta, wartosc = opis_odniesienia(class_row)
    if wartosc is not None:
        pewnosc = threshold_certainty_display(class_row.get("ProgUsedLevel"))
        okres = (
            "Skorygowane odniesienie"
            if class_row.get("PzoSchoolMatchStatus") == "verified_name_address"
            else "Odniesienie z maja"
        )
        st.caption(f"{okres} · {etykieta} · {punkty(wartosc)} pkt ({pewnosc}).")
    else:
        st.caption("W maju brakowało historycznego odniesienia do tej klasy.")


def _render_pzo_class_details(
    class_row: pd.Series,
    *,
    miejsce: str,
    class_details: pd.DataFrame,
    school_details: pd.DataFrame,
    threshold_matches: pd.DataFrame,
) -> None:
    class_id = class_row.get("source_class_id")
    school_id = class_row.get("source_school_id")
    detail = _first_detail_row(class_details, "source_class_id", class_id)
    school_detail = _first_detail_row(school_details, "source_school_id", school_id)
    if detail is None:
        detail = class_row

    st.markdown("**Szczegóły wybranej klasy 2026**")
    nazwa = display_cell(detail.get("OddzialNazwa"))
    if pd.notna(class_row.get("ProfilDoWyswietlenia")):
        # Pełna nazwa PZO bywa sprzeczna z opisem albo wylicza całą pulę.
        nazwa = "Klasa " + display_cell(class_row.get("OddzialKod"), nazwa)
    st.markdown(f"#### {nazwa}")
    przycisk_porownania(class_row, miejsce)
    if "Minimum2026" in class_row:
        pokaz_wynik_klasy(class_row)
    _render_pzo_class_summary(detail, class_row)

    tab_offer, tab_profile, tab_criteria, tab_thresholds, tab_school = st.tabs(
        [
            "Oferta klasy",
            "Opis profilu",
            "Kryteria punktowane",
            "Progi historyczne",
            "Szkoła",
        ]
    )

    with tab_offer:
        _detail_metric_grid(
            [
                ("Szkoła", detail.get("NazwaSzkoly")),
                ("Klasa", detail.get("OddzialNazwa")),
                ("Liczba miejsc", detail.get("LiczbaMiejsc")),
                ("Typ grupy", detail.get("TypOddzialu")),
                ("Identyfikator", detail.get("OddzialKod")),
                ("Liczba oddziałów", detail.get("LiczbaOddzialow")),
                ("Rozszerzenia w polu PZO", detail.get("PrzedmiotyRozszerzone")),
                ("Zawód", detail.get("Zawod")),
                ("Dyscyplina sportowa", detail.get("DyscyplinaSportowa")),
                (
                    "Języki",
                    display_cell(detail.get("JezykiObceIkonyOpis"), "")
                    or display_cell(detail.get("JezykiObce"), ""),
                ),
            ]
        )

    with tab_profile:
        _render_text_block(
            detail.get("OpisOddzialuPreview"),
            detail.get("OpisOddzialuMarkdown"),
            "Pełny opis profilu",
        )

    with tab_criteria:
        _detail_metric_grid(
            [
                ("Pierwszy punktowany przedmiot", detail.get("Punktowany1")),
                ("Drugi punktowany przedmiot", detail.get("Punktowany2")),
                ("Trzeci punktowany przedmiot", detail.get("Punktowany3")),
                ("Czwarty punktowany przedmiot", detail.get("Punktowany4")),
            ]
        )
        criteria_text = _display_value(detail.get("KryteriaPunktowane"), "")
        if criteria_text:
            with st.expander("Pełny tekst kryteriów", expanded=False):
                st.write(criteria_text)

    with tab_thresholds:
        etykieta, wartosc = opis_odniesienia(class_row)
        _detail_metric_grid(
            [
                (etykieta, format_points_display(wartosc)),
                (
                    "Status progu",
                    threshold_certainty_display(
                        detail.get("ProgUsedLevel", class_row.get("ProgUsedLevel"))
                    ),
                ),
                ("Dopasowana klasa 2025", detail.get("ProgMatchOldClass")),
            ]
        )
        technical_rows = [
            ("Metoda dopasowania", detail.get("ProgMatchMethod")),
            ("Wynik dopasowania", detail.get("ProgMatchScore")),
        ]
        if any(display_cell(value, "") for _, value in technical_rows):
            with st.expander("Szczegóły techniczne dopasowania", expanded=False):
                _detail_metric_grid(technical_rows)
        if (
            class_row.get("PzoSchoolMatchStatus") != "verified_name_address"
            and not threshold_matches.empty
            and "source_class_id" in threshold_matches.columns
        ):
            candidates = threshold_matches[
                threshold_matches["source_class_id"].astype(str).eq(str(class_id))
            ].copy()
            if not candidates.empty:
                display_cols = [
                    "candidate_rank",
                    "OldOddzialNazwa",
                    "Prog_min_klasa",
                    "match_status",
                    "match_score",
                ]
                candidate_display = candidates[
                    [col for col in display_cols if col in candidates.columns]
                ].rename(
                    columns={
                        "candidate_rank": "Kandydat",
                        "OldOddzialNazwa": "Klasa 2025",
                        "Prog_min_klasa": "Próg 2025",
                        "match_status": "Status",
                        "match_score": "Wynik",
                    }
                )
                if "Próg 2025" in candidate_display.columns:
                    candidate_display["Próg 2025"] = candidate_display[
                        "Próg 2025"
                    ].apply(format_points_display)
                if "Status" in candidate_display.columns:
                    candidate_display["Status"] = (
                        candidate_display["Status"]
                        .map(
                            {
                                "trusted": "dokładny",
                                "approximate": "przybliżony",
                                "candidate_only": "kandydat",
                            }
                        )
                        .fillna(candidate_display["Status"])
                    )
                with st.expander("Podobne klasy z 2025", expanded=False):
                    st.dataframe(
                        candidate_display.fillna("—"),
                        width="stretch",
                        hide_index=True,
                    )

    with tab_school:
        source = school_detail if school_detail is not None else detail
        _detail_metric_grid(
            [
                ("Nazwa", source.get("NazwaSzkoly")),
                ("Adres", source.get("AdresSzkoly")),
                ("Dzielnica", source.get("Dzielnica")),
                ("Telefon", source.get("Telefon")),
                ("E-mail", source.get("Email")),
            ]
        )
        www = _display_value(source.get("WWW"), "")
        link_col1, link_col2 = st.columns(2)
        if www:
            with link_col1:
                st.link_button("Strona szkoły", www, width="stretch")
        with link_col2:
            st.link_button("Informacje o rekrutacji", PZO_URL, width="stretch")
        _render_text_block(
            source.get("OpisSzkolyPreview"),
            source.get("OpisSzkolyMarkdown"),
            "Pełny opis placówki",
        )


def _render_pzo_map_school_details(
    school_row: pd.Series,
    *,
    df_filtered_classes: pd.DataFrame,
    legacy_classes: pd.DataFrame,
    class_details: pd.DataFrame,
    school_details: pd.DataFrame,
    threshold_matches: pd.DataFrame,
) -> None:
    school_id = school_row.get("source_school_id") or school_row.get(
        "SzkolaIdentyfikator"
    )
    legacy_school_id = school_row.get("SzkolaIdentyfikator")
    school_detail = _first_detail_row(school_details, "source_school_id", school_id)
    school_source = school_detail if school_detail is not None else school_row
    school_classes = posortuj_oferte(
        _rows_for_school_id(df_filtered_classes, str(school_id))
    )
    legacy_school_classes = select_school_classes_for_year(
        legacy_classes, legacy_school_id, 2025
    )

    st.markdown("**Szczegóły szkoły z mapy**")
    st.markdown(f"### {_display_value(school_source.get('NazwaSzkoly'))}")
    st.caption(
        f"{display_cell(school_source.get('Dzielnica'))} · "
        f"{display_cell(school_source.get('AdresSzkoly'))}"
    )

    ranking = school_row if pd.notna(school_row.get("RankingPoz")) else school_source
    ranking_display = format_points_display(ranking.get("RankingPoz"))
    rok_rankingu = ranking.get("RankingRok")
    etykieta_rankingu = "Ranking"
    if pd.notna(rok_rankingu) and pd.notna(ranking.get("RankingPoz")):
        etykieta_rankingu += f" · {int(rok_rankingu)}"
    with st.grid(4, min_column_width=160):
        st.metric("Pasujące klasy 2026", len(school_classes))
        if "Minimum2026" in school_classes:
            st.metric("Z wynikiem z lipca", int(school_classes["Minimum2026"].count()))
            zwykle = school_classes.loc[
                school_classes["Punktacja2026"].eq(ZWYKLA_SKALA), "Minimum2026"
            ]
            zakres = "—" if zwykle.empty else punkty(zwykle.min())
            if zwykle.nunique() > 1:
                zakres += f"–{punkty(zwykle.max())}"
            st.metric(
                "Minima w skali 0–200",
                zakres,
                help="Zakres minimów zakwalifikowanych do pasujących klas ogólnodostępnych.",
            )
        else:
            st.metric(
                "Klasy z progiem 2025",
                int(
                    legacy_school_classes.get(
                        "Prog_min_klasa", pd.Series(dtype=float)
                    ).count()
                ),
            )
            st.metric(
                "Zakres progów 2025", threshold_range_display(legacy_school_classes)
            )
        st.metric(
            etykieta_rankingu,
            ranking_display,
            help="Ranking warszawskich liceów Perspektyw.",
        )
    info_col, links_col = st.columns([2, 1], vertical_alignment="top")
    with info_col:
        _detail_metric_grid(
            [
                ("Adres", school_source.get("AdresSzkoly")),
                ("Dzielnica", school_source.get("Dzielnica")),
                ("Telefon", school_source.get("Telefon")),
                ("E-mail", school_source.get("Email")),
            ]
        )
    with links_col:
        www = _display_value(school_source.get("WWW"), "")
        if www:
            st.link_button("Strona szkoły", www, width="stretch")
        st.link_button("Informacje o rekrutacji", PZO_URL, width="stretch")

    _render_text_block(
        school_source.get("OpisSzkolyPreview"),
        school_source.get("OpisSzkolyMarkdown"),
        "Pełny opis placówki",
    )

    selected_class_row = None
    st.markdown("**Oferta 2026**")
    st.caption(
        "Zaznacz wiersz, aby otworzyć kartę klasy. Oferta PZO z 30 kwietnia po uwzględnieniu filtrów."
    )
    if school_classes.empty:
        st.info("Ta szkoła nie ma klas spełniających aktualne filtry.")
    else:
        offer_display = build_offer_2026_display_table(school_classes)
        offer_state = st.dataframe(
            offer_display,
            width="stretch",
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            key=klucz_tabeli_klas(f"pzo_school_offer_2026_{school_id}", school_classes),
        )
        selected_position = _selected_dataframe_position(
            offer_state, len(school_classes)
        )
        selected_class_row = school_classes.iloc[selected_position or 0]

    if selected_class_row is not None:
        _render_pzo_class_details(
            selected_class_row,
            class_details=class_details,
            miejsce="mapa",
            school_details=school_details,
            threshold_matches=threshold_matches,
        )

    with st.expander("Klasy 2025 z progami"):
        st.caption(
            "Pełna historia klas tej szkoły z poprzedniego naboru, bez filtrów 2026."
        )
        if legacy_school_classes.empty:
            st.info("Brak klas 2025 dla tej szkoły w danych historycznych.")
        else:
            st.dataframe(
                build_legacy_threshold_display_table(legacy_school_classes),
                width="stretch",
                hide_index=True,
            )


@st.fragment
def _render_fit_results(
    *,
    remembered: dict,
    df_filtered_classes: pd.DataFrame,
    df_schools_to_display: pd.DataFrame,
    wanted_subjects_filter: list,
    selected_year,
    export_filter_entries: list,
    ranking_max_reference: float | None = None,
    class_details: pd.DataFrame | None = None,
    school_details: pd.DataFrame | None = None,
    threshold_matches: pd.DataFrame | None = None,
    enable_pzo_details: bool = False,
) -> None:
    """Renderuje sekcję obliczeń FitScore wewnątrz fragmentu Streamlit.

    Dzięki ``@st.fragment`` zmiany suwaków wag/punktów/odległości przeliczają
    tylko ten blok – nie powodują ponownego budowania mapy ani filtrów w sidebarze.
    """
    start_lat = remembered["lat"]
    start_lon = remembered["lon"]
    source_label = remembered["source"]
    label_text = remembered.get("label")
    coords_str = _format_start_point(start_lat, start_lon)
    if label_text:
        chip = f"📍 {label_text} — {coords_str} (źródło: {source_label})"
    else:
        chip = f"📍 {coords_str} (źródło: {source_label})"
    st.caption(chip)

    settings_col, weights_col = st.columns([1, 2], divider=True)
    with settings_col:
        predicted_points = st.number_input(
            "Twoje przewidywane punkty",
            min_value=0.0,
            max_value=200.0,
            value=170.0,
            step=0.1,
            key="fit_points",
            persist_state="page",
            help=(
                "W podstawowej skali można zdobyć do 100 pkt za egzamin i do 100 pkt "
                "za świadectwo i osiągnięcia. Przy dodatkowych sprawdzianach "
                "sprawdź zasady wybranej klasy."
            ),
        )
        max_distance_km = st.slider(
            "Maks. odległość od domu (km)",
            min_value=3,
            max_value=25,
            value=8,
            step=1,
            key="fit_distance",
            persist_state="page",
            help=(
                "Szkoły położone dalej niż ten promień (w linii prostej) "
                "nie będą brane pod uwagę."
            ),
        )
        shortlist_limit = st.slider(
            "Maks. szkół do oceny",
            min_value=10,
            max_value=100,
            value=40,
            step=5,
            key="fit_school_limit",
            persist_state="page",
            help=(
                "Spośród szkół w zadanym promieniu weźmiemy aż tyle "
                "najbliższych. Więcej = wolniej, ale szerszy wybór."
            ),
        )
        top_classes_to_show = st.number_input(
            "Ile klas pokazać w tabeli",
            min_value=10,
            max_value=200,
            value=50,
            step=10,
            key="fit_class_limit",
            persist_state="page",
            help="Ograniczenie tabeli wyników — same najlepiej pasujące.",
        )

    with weights_col:
        st.markdown("**Co jest dla Ciebie najważniejsze?**")
        st.caption("Przesuń suwaki: 0 = mało ważne, 10 = bardzo ważne.")
        w_col1, w_col2, w_col3 = st.columns(3)
        with w_col1:
            weight_ranking = st.slider(
                "Renoma szkoły",
                0,
                10,
                6,
                key="fit_weight_ranking",
                persist_state="page",
                help="Im wyżej, tym ważniejsza pozycja w rankingu Perspektyw.",
            )
        with w_col2:
            weight_admission = st.slider(
                "Zapas punktów",
                0,
                10,
                8,
                key="fit_weight_admission",
                persist_state="page",
                help="Im wyżej, tym ważniejsza różnica między Twoimi punktami a progiem.",
            )
        with w_col3:
            weight_distance = st.slider(
                "Bliskość",
                0,
                10,
                7,
                key="fit_weight_distance",
                persist_state="page",
                help="Im wyżej, tym ważniejsza mała odległość od Twojego punktu startowego. Odległość liczona w linii prostej (nie czas dojazdu).",
            )
        st.caption(
            "Wybrane rozszerzenia (z lewego paska) działają jako filtr "
            "— nie mają osobnej wagi."
        )

    lipiec = "Minimum2026" in df_filtered_classes
    with st.expander("ℹ️ Jak liczymy dopasowanie?", expanded=False):
        st.markdown("""
Dopasowanie od 0 do 100 uwzględnia wybrane wagi. **Nie określa prawdopodobieństwa przyjęcia.**

- **Renoma szkoły** zależy od miejsca w rankingu Perspektyw.
- **Zapas punktów** to różnica pomiędzy Twoimi punktami i wynikiem z naboru.
- **Bliskość** zależy od odległości w linii prostej. Dojazd komunikacją sprawdzisz przez link do Google Maps.

Wybrane rozszerzenia są filtrem. Brak rankingu daje zero w tej składowej.
        """)
        if lipiec:
            st.write(
                "Punkty porównujemy wyłącznie z minimum zakwalifikowanych do tej grupy "
                "20 lipca 2026 r. w oddziałach ogólnodostępnych według obu źródeł. "
                "Ustaw wagę punktów na zero, aby porównać wszystkie klasy według pozostałych kryteriów."
            )
        else:
            st.write(
                "Przy braku progu klasy używamy minimum szkoły. Może ono zawyżać zapas. "
                "Brak obu wartości daje zero w tej składowej."
            )
    weights = {
        "ranking": weight_ranking,
        "admission": weight_admission,
        "distance": weight_distance,
        "profile": 0,
    }
    weight_labels = {
        "ranking": "ranking",
        "admission": "próg",
        "distance": "bliskość",
    }
    active_weights = {
        key: value for key, value in weights.items() if value > 0 and key != "profile"
    }
    active_weight_sum = sum(active_weights.values())
    if active_weight_sum <= 0:
        st.warning("Ustaw co najmniej jedną wagę większą od zera.")
        return

    weight_parts = [
        f"{weight_labels[key]} {value / active_weight_sum:.0%}"
        for key, value in active_weights.items()
    ]
    st.caption("Aktywne wagi: " + ", ".join(weight_parts))
    if wanted_subjects_filter:
        st.caption("Profil traktowany jako filtr: " + ", ".join(wanted_subjects_filter))
    schools_with_distance = add_distance_from_point(
        df_schools_to_display, start_lat, start_lon
    )
    shortlisted_schools = shortlist_schools_by_distance(
        schools_with_distance,
        limit=shortlist_limit,
        max_distance_km=max_distance_km,
    )

    if shortlisted_schools.empty:
        st.warning(
            "Brak szkół ze współrzędnymi w aktualnym zestawie filtrów "
            f"i promieniu do {max_distance_km} km."
        )
        return

    klucz = klucz_szkoly(shortlisted_schools, df_filtered_classes)
    odleglosci = shortlisted_schools[[klucz, "OdlegloscKm"]].drop_duplicates(klucz)
    classes_for_fit = df_filtered_classes.drop(
        columns=["OdlegloscKm"], errors="ignore"
    ).merge(
        odleglosci,
        on=klucz,
        how="inner",
        validate="many_to_one",
    )
    fit_results = score_personalized_classes(
        classes_for_fit,
        points=predicted_points,
        weights=weights,
        profile_subjects=wanted_subjects_filter,
        ranking_max_reference=ranking_max_reference,
    )

    st.metric(
        "Szkoły w okolicy",
        f"{len(shortlisted_schools)} / {len(df_schools_to_display)}",
    )
    st.caption(
        f"Uwzględniono szkoły do {max_distance_km} km od punktu "
        f"startowego, maksymalnie {shortlist_limit} najbliższych."
    )

    school_summary = _summarize_best_schools_for_display(
        _profile_do_tabeli(fit_results)
    )
    do_sprawdzenia = fit_results[fit_results["FitScore"].isna()].copy()
    fit_results = fit_results[fit_results["FitScore"].notna()].copy()
    if not do_sprawdzenia.empty:
        with st.expander(
            f"Warto sprawdzić ({len(do_sprawdzenia)})", expanded=fit_results.empty
        ):
            st.caption(
                "Te klasy są w pobliżu. Bez porównywalnego minimum nie wyliczamy im oceny. "
                "Ustaw wagę punktów na zero, żeby uwzględnić je w zestawieniu."
            )
            inne = tabela_klas(do_sprawdzenia)
            inne.insert(2, "Odległość km", do_sprawdzenia["OdlegloscKm"].round(1))
            st.dataframe(inne, width="stretch", hide_index=True, key="warto_sprawdzic")
    total_matches = len(fit_results)
    top_n = min(int(top_classes_to_show), total_matches)
    top_results = fit_results.head(top_n).copy()
    display_cols = [col for col in FIT_DISPLAY_COLUMNS if col in top_results.columns]
    display_df = _profile_do_tabeli(top_results)[display_cols].rename(
        columns=FIT_DISPLAY_COLUMNS
    )
    for col in ["Ranking", "Próg", "Margines pkt"]:
        if col in display_df.columns:
            display_df[col] = pd.to_numeric(display_df[col], errors="coerce").round(2)
    score_cols = [
        "Odległość km",
        "Dopasowanie",
        "Ranking pkt",
        "Próg pkt",
        "Bliskość pkt",
        "Profil pkt",
    ]
    for col in score_cols:
        if col in display_df.columns:
            display_df[col] = pd.to_numeric(display_df[col], errors="coerce").round(1)

    # Kolumna z linkiem do Google Maps transit od punktu startowego użytkownika.
    # Nie wymaga klucza API – użytkownik otwiera trasę bezpośrednio w Google Maps.
    if "SzkolaLat" in top_results.columns and "SzkolaLon" in top_results.columns:
        display_df["Dojazd"] = (
            "https://www.google.com/maps/dir/?api=1"
            f"&origin={start_lat},{start_lon}"
            "&destination="
            + top_results["SzkolaLat"].astype(str)
            + ","
            + top_results["SzkolaLon"].astype(str)
            + "&travelmode=transit"
        )
    else:
        display_df["Dojazd"] = None

    column_config = _build_fit_dataframe_column_config()

    details_enabled = (
        enable_pzo_details and class_details is not None and not class_details.empty
    )
    if not top_results.empty:
        st.markdown("**Najlepsze klasy dla mnie**")
        st.caption(f"Pokazano {top_n} z {total_matches} dopasowanych klas.")
        table_state = st.dataframe(
            display_df,
            width="stretch",
            hide_index=True,
            column_config=column_config,
            on_select="rerun" if details_enabled else "ignore",
            selection_mode="single-row",
            key=klucz_tabeli_klas(f"fit_results_{selected_year}", top_results),
        )
        st.caption(
            "Margines pokazuje różnicę względem minimum zakwalifikowanych z 20.07.2026. Wynik nie gwarantuje przyjęcia."
            if lipiec
            else "Zapas liczony od minimum szkoły może być zawyżony. Ocena nie gwarantuje przyjęcia."
        )
    if details_enabled and not top_results.empty:
        selected_position = _selected_dataframe_position(table_state, len(top_results))
        _render_pzo_class_details(
            top_results.iloc[selected_position or 0],
            miejsce="dopasowanie",
            class_details=(
                class_details if class_details is not None else pd.DataFrame()
            ),
            school_details=(
                school_details if school_details is not None else pd.DataFrame()
            ),
            threshold_matches=(
                threshold_matches if threshold_matches is not None else pd.DataFrame()
            ),
        )

    if not school_summary.empty:
        school_summary = school_summary.rename(
            columns={
                "FitScore": "Dopasowanie",
                "NazwaSzkoly": "Szkoła",
                "Dzielnica": "Dzielnica",
                "OddzialNazwa": "Najlepsza klasa",
                "Liczba pasujących klas": "Pasujące klasy",
                "Liczba ocenionych klas": "Ocenione klasy",
                "OdlegloscKm": "Odległość km",
                "RankingScore": "Ranking pkt",
                "AdmissionScore": "Próg pkt",
                "DistanceScore": "Bliskość pkt",
                "ProfileScore": "Profil pkt",
                "RankingPoz": "Ranking",
                "MinProg": "Próg",
                "ZrodloOceny": "Źródło progu",
                "AdmitMargin": "Margines pkt",
                "RyzykoProgu": "Ryzyko progu",
                "BrakiDanych": "Braki danych",
                "PrzedmiotyRozszerzone": "Rozszerzenia",
                "Dlaczego": "Dlaczego",
            }
        )
        for col in ["Ranking", "Próg", "Margines pkt"]:
            if col in school_summary.columns:
                school_summary[col] = pd.to_numeric(
                    school_summary[col], errors="coerce"
                ).round(2)
        for col in score_cols:
            if col in school_summary.columns:
                school_summary[col] = pd.to_numeric(
                    school_summary[col], errors="coerce"
                ).round(1)

        if (
            "SzkolaLat" in school_summary.columns
            and "SzkolaLon" in school_summary.columns
        ):
            school_summary["Dojazd"] = (
                "https://www.google.com/maps/dir/?api=1"
                f"&origin={start_lat},{start_lon}"
                "&destination="
                + school_summary["SzkolaLat"].astype(str)
                + ","
                + school_summary["SzkolaLon"].astype(str)
                + "&travelmode=transit"
            )
        school_summary = school_summary.drop(
            columns=[
                c for c in ["SzkolaLat", "SzkolaLon"] if c in school_summary.columns
            ]
        )

        with st.expander("Najlepsze szkoły", expanded=False):
            st.caption(
                "Liczymy wszystkie klasy spełniające filtry, także te bez oceny. "
                "O miejscu szkoły decyduje jej najlepiej oceniona klasa."
            )
            st.dataframe(
                school_summary.head(20),
                width="stretch",
                hide_index=True,
                column_config={
                    **column_config,
                    "Szkoła": st.column_config.TextColumn(width=320),
                },
            )

    export_params = export_filter_entries + [
        ("Punkt startowy", f"{start_lat:.6f}, {start_lon:.6f}"),
        ("Źródło punktu", source_label),
        ("Etykieta punktu", label_text or "—"),
        ("Przewidywane punkty", predicted_points),
        ("Maksymalna odległość km", max_distance_km),
        ("Limit shortlisty szkół", shortlist_limit),
        ("Top N klas (UI)", top_n),
        ("Waga ranking", weight_ranking),
        ("Waga próg", weight_admission),
        ("Waga bliskość", weight_distance),
        (
            "Rozszerzenia dla profilu",
            ", ".join(wanted_subjects_filter) or "brak",
        ),
    ]
    arkusze = {"Klasy": _profile_do_tabeli(fit_results)}
    if not do_sprawdzenia.empty:
        arkusze["Warto sprawdzić"] = _profile_do_tabeli(do_sprawdzenia)
    if not school_summary.empty:
        arkusze["Szkoly"] = school_summary
    arkusze["Szkoly_shortlista"] = shortlisted_schools
    arkusze["Parametry"] = pd.DataFrame(export_params, columns=["Parametr", "Wartość"])
    st.download_button(
        label="📥 Pobierz moje dopasowanie (Excel)",
        data=partial(eksport_excel, arkusze),
        file_name=f"moje_dopasowanie_{selected_year}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"download_fit_{selected_year}",
        on_click="ignore",
    )


def pokaz_wykres(fig: Figure) -> None:
    """Zwalnia figurę po wysłaniu wykresu do przeglądarki."""
    try:
        st.pyplot(fig)
    finally:
        plt.close(fig)


@st.dialog("Jak znaleźć klasę?", position="right")
def pokaz_przewodnik() -> None:
    """Wyjaśnia kroki wyboru szkoły bez odsuwania mapy w dół ekranu."""
    st.markdown("""
**1. Wybierz profil i języki**

W panelu po lewej ustaw rok i filtry. Na telefonie otwórz panel strzałką
w lewym górnym rogu. Zaznacz wszystkie rozszerzenia, których szukasz.
Język obcy możesz wybrać niezależnie od rozszerzeń.
Gdy szkoła pozwala wybrać przedmioty z puli, szukamy możliwego zestawu.
Na przykład w Witkacym możesz wybrać matematykę bez fizyki.
Uruchomienie grupy zależy od liczby chętnych.

**2. Sprawdź klasy**

Pod mapą rozwiń listę pasujących klas. Porównaj lata i rodzaj progów.
Minimum szkoły może pochodzić z zupełnie innej klasy.
W ofercie 2026 kliknij znacznik szkoły, aby zobaczyć szczegóły.

**3. Porównaj dojazd i punkty**

Kliknij puste miejsce na mapie, np. pobliski przystanek. W zakładce
**Moje dopasowanie** podaj swoje punkty i wybierz, co jest ważne.
Odległość mierzymy w linii prostej. Link **Dojazd** otwiera trasę
komunikacją miejską w Google Maps.

**4. Porównaj klasy**

W zakładce **Porównaj** wpisz nazwę szkoły lub kod klasy. Możesz też wybrać
klasę pod mapą. Dodaj do pięciu grup. Filtry zmieniają listę podpowiedzi,
a zaznaczone klasy zostają do czasu wyczyszczenia porównania.
Przycisk **Udostępnij** tworzy link zawierający tylko rok i wybrane klasy.
**Zapytaj AI** przygotowuje pytanie z danymi tych klas do wklejenia w Twoim czacie.
Nie musisz zakładać konta w GitHubie ani podłączać dodatkowych usług.
Jeśli chcesz, żeby czat sam znalazł klasy, otwórz **Połącz ze swoim AI**.

**5. Zachowaj wyniki**

Pobierz Excel z klasami lub dopasowaniem. Ten drugi plik zawiera również
Twój punkt startowy. Przed udostępnieniem sprawdź arkusz z parametrami.
Przycisk **Resetuj filtry** czyści filtry i zapamiętany punkt. Porównanie ma osobny przycisk **Wyczyść**.
    """)


def resetuj_filtry() -> None:
    """Czyści filtry i prywatne ustawienia, zachowuje zakładkę i zestawienie."""
    for klucz in [
        *FILTER_DEFAULTS,
        "ranking_top",
        "points_range",
        "punktacja_lipiec",
        "minimum_od",
        "minimum_do",
        "minimum_od_2025",
        "minimum_do_2025",
        "viz_selected_charts",
        "fit_start_source",
        "fit_address_input",
        "fit_weight_ranking",
        "fit_weight_admission",
        "fit_weight_distance",
        "fit_points",
        "fit_distance",
        "fit_school_limit",
        "fit_class_limit",
        FIT_START_POINT_KEY,
        FIT_START_POINT_HINT_KEY,
        FIT_LAST_MAP_CLICK_KEY,
        FIT_START_POINT_FEEDBACK_KEY,
        PZO_MAP_SELECTED_SCHOOL_KEY,
        "schools_map",
    ]:
        st.session_state.pop(klucz, None)
    st.session_state["ranking_top"] = None


def main():
    """Wyświetla szkoły i klasy dla wybranego naboru."""
    st.set_page_config(
        page_title="Mapa szkół średnich - Warszawa i okolice",
        page_icon="🏫",
        layout="wide",
    )
    # Zarejestruj komponent po uruchomieniu sesji Streamlit.
    from streamlit_folium import st_folium

    # Streamlit 1.68 podczas przeliczania zostawia poprzedni przycisk aktywny.
    # Udostępniamy go dopiero z aktualną funkcją generującą plik.
    st.html("""
        <style>
        [data-stale="true"] [data-testid="stDownloadButton"] {
            visibility: hidden;
        }
        /* Na telefonie kopiowanie nie może wymagać najechania myszą. */
        :is(.st-key-pytanie_dla_ai, .st-key-polaczenie_ai) .stCode > div:has([data-testid="stElementToolbarButton"]) {
            visibility: visible;
            opacity: 1;
        }
        :is(.st-key-pytanie_dla_ai, .st-key-polaczenie_ai) .stCode pre { padding-right: 2.8rem; }
        :is(.st-key-adres_mcp_chatgpt, .st-key-adres_mcp_claude) .stCode code {
            word-break: break-all;
        }
        </style>
        """)
    # Initialize session state for filters if not already set
    # Używamy globalnego FILTER_DEFAULTS
    for key, value in FILTER_DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value

    latest_excel_file = get_app_or_latest_xls_file_cached(RESULTS_DIR)
    if not latest_excel_file:
        st.error("Nie można wygenerować mapy bez pliku danych.")
        return

    data_version = latest_excel_file.stat().st_mtime_ns
    available_years = get_available_years_cached(latest_excel_file, data_version)
    default_year = get_default_year_cached(
        latest_excel_file, data_version, tuple(available_years)
    )
    link_filtrow = (
        "szukaj" in st.query_params
        and "klasa" not in st.query_params
        and not st.session_state.get("link_odczytany")
    )
    selected_year_state = rok_z_linku(available_years) or st.session_state.get(
        "selected_year"
    )
    if link_filtrow and st.query_params.get("rok") in {str(r) for r in available_years}:
        selected_year_state = int(st.query_params["rok"])
    if selected_year_state not in available_years:
        st.session_state.pop("selected_year", None)
        selected_year_state = default_year
    default_index = available_years.index(selected_year_state)
    with st.sidebar:
        st.header("Dane")
        selected_year = st.selectbox(
            "Rok danych:",
            available_years,
            index=default_index,
            key="selected_year",
            help="Wybierz rok naboru. Rok progu i rok rankingu mogą być inne.",
        )
        render_release_notes_expander()

    metadata = load_metadata_cached(latest_excel_file, selected_year, data_version)
    quality = load_quality_cached(latest_excel_file, selected_year, data_version)
    meta_row = metadata.iloc[0].to_dict() if not metadata.empty else {}
    status_label = meta_row.get("status_label") or "dane historyczne"
    if selected_year == 2025:
        status_label = "Archiwum Vulcan · wyniki z lipca 2025 dostępne dla części grup"
    threshold_label = meta_row.get("threshold_label")

    # Dane wczytujemy z cache'em zależnym od czasu modyfikacji pliku.
    df_schools_raw, df_classes_raw = load_all_data(
        latest_excel_file, selected_year, data_version
    )

    if df_schools_raw is None or df_classes_raw is None:
        st.error(
            "Nie udało się wczytać danych szkół lub klas. Mapa nie zostanie wygenerowana."
        )
        return
    enable_pzo_details = (
        selected_year == 2026 and meta_row.get("data_status") == "official_offer"
    )
    miasto = pd.DataFrame()
    if enable_pzo_details:
        try:
            df_classes_raw, miasto = wyniki_lipcowe(
                df_classes_raw, PLIK_WYNIKOW.stat().st_mtime_ns
            )
        except (OSError, ValueError, KeyError) as blad:
            logger.warning("Nie udało się potwierdzić raportu miasta: %s", blad)
            st.warning(
                "Wyniki lipcowe są niedostępne. Pokazujemy wyłącznie stan z maja i starsze progi."
            )
    lipiec = not miasto.empty
    wybor = przygotuj_porownanie(selected_year, df_classes_raw)
    ranking_year = get_filter_ranking_year(df_schools_raw, selected_year)
    ranking_max_reference = None
    if "RankingPoz" in df_classes_raw.columns:
        ranking_values = pd.to_numeric(df_classes_raw["RankingPoz"], errors="coerce")
        if not ranking_values.dropna().empty:
            ranking_max_reference = float(ranking_values.max())

    w_porownaniu = st.session_state.get("active_view") == ZAKLADKA
    if not w_porownaniu:
        st.title(
            "Szkoły średnie w Warszawie"
            if selected_year == 2026
            else "Szkoły średnie w Warszawie i okolicach"
        )
        if lipiec:
            status_label = f"Oferta PZO z 30.04.2026 · {ETAP_WYNIKOW} · {DATA_WYNIKOW}"
            st.markdown(
                f"**Nabór 2026/27** · [Zakwalifikowani, 20 lipca 2026]({ZRODLO_WYNIKOW}) "
                "· Wyniki sprzed potwierdzenia woli przyjęcia."
            )
        elif selected_year == 2026 and meta_row.get("threshold_mode") == "reference":
            st.markdown(
                "**Oferta 2026/27** z 30 kwietnia. Odniesienia z lat 2025 i 2024."
            )
        else:
            st.markdown(f"**Nabór {selected_year}** · {status_label}")

        if selected_year == 2026 and (
            st.session_state.get("towns")
            or "brak danych" in st.session_state.get("districts", [])
        ):
            st.info(
                "Oferta 2026 obejmuje tylko Warszawę. Filtr miejscowości lub brakującej "
                "dzielnicy z archiwum 2025 nie obowiązuje w tym roczniku."
            )

        with st.container(horizontal=True, gap="xsmall"):
            if st.button(
                "Jak korzystać z mapy?",
                icon=":material/help_outline:",
                key="show_guide",
            ):
                pokaz_przewodnik()
            with st.popover("O danych", icon=":material/info:"):
                st.write(f"Rok naboru **{selected_year}**")
                if lipiec:
                    st.markdown(
                        f"Oferta PZO z 30 kwietnia ma **{len(df_classes_raw)} grup**. "
                        f"Do **{int(miasto['source_class_id'].count())}** z nich przypisaliśmy wyniki z 20 lipca "
                        "po dzielnicy, szkole i pełnym opisie grupy. "
                        "W tabeli miasta możesz sprawdzić również grupy bez pary oraz różnice typu oddziału."
                    )
                    st.caption(
                        "Historyczne progi z 2025 i 2024 r. to punkt odniesienia dostępny w maju."
                    )
                elif pd.notna(threshold_label) and threshold_label:
                    st.write(f"Porównanie punktów wykorzystuje {threshold_label}.")
                st.write(f"Ranking Perspektyw do {ranking_year} r.")
                if not quality.empty and not lipiec:
                    q = quality.iloc[0]
                    st.caption(
                        f"W całym zbiorze jest {int(q.get('schools_count', 0))} szkół "
                        f"i {int(q.get('classes_count', 0))} klas. "
                        f"Próg klasy jest dostępny dla {int(q.get('classes_with_threshold', 0))} z nich."
                    )
                st.write(
                    "Wynik z poprzedniego naboru nie gwarantuje przyjęcia. "
                    "Klasy z dodatkowymi sprawdzianami mogą stosować inną skalę punktów."
                )
                st.markdown(f"[Komunikaty systemu rekrutacji]({PZO_URL})")
                if "_SL" not in latest_excel_file.name:
                    st.caption(f"Plik danych: {latest_excel_file.name}")
            if lipiec:
                przycisk_raportu(miasto)
            przycisk_polaczenia(selected_year)
    available_subjects = get_subjects_from_dataframe(df_classes_raw)
    available_languages = get_language_filter_options_from_dataframe(df_classes_raw)
    id_szkoly = klucz_szkoly(df_schools_raw, df_classes_raw)
    etykiety = etykiety_szkol(df_schools_raw, id_szkoly)
    if link_filtrow:
        try:
            ustawienia = ustawienia_z_linku(
                {p: st.query_params.get_all(p) for p in st.query_params},
                df_classes_raw,
                available_subjects,
                available_languages,
                etykiety,
            )
        except ValueError:
            st.warning(
                "Link do wyszukiwania zawiera niedostępne filtry. Nie zastosowaliśmy ich. Wybierz kryteria w panelu."
            )
        else:
            st.session_state.update(ustawienia)
        # Dalsze ręczne zmiany i reset nie mogą przywracać starego zestawu.
        st.query_params.clear()
    available_class_types = (
        sorted(df_classes_raw["TypOddzialu"].dropna().unique())
        if "TypOddzialu" in df_classes_raw.columns
        else []
    )

    with st.sidebar:
        st.header("Filtry")

        st.button("Resetuj filtry", key="reset_filters", on_click=resetuj_filtry)
        st.subheader("Typ szkoły")
        school_type_options = ["liceum", "technikum", "branżowa"]
        selected_school_types = st.multiselect(
            FILTER_LABELS["school_type"],
            school_type_options,
            placeholder="Wybierz...",
            key="school_type",
            help=FILTER_HELPS["school_type"],
        )

        miejscowosci = []
        if selected_year == 2025:
            miejscowosci = st.multiselect(
                "Miejscowość szkoły",
                sorted(miejscowosci_szkol(df_classes_raw).dropna().unique()),
                key="towns",
                placeholder="Wszystkie miejscowości",
                help="Archiwum 2025 obejmuje także wybrane miejscowości poza Warszawą. Oferta 2026 obejmuje Warszawę.",
            )
        dzielnice = st.multiselect(
            "Dzielnica",
            sorted(dzielnice_szkol(df_classes_raw).unique()),
            key="districts",
            placeholder="Wszystkie dzielnice",
            help="Brak danych oznacza brak przypisanej dzielnicy. Dotyczy też części szkół w Warszawie.",
        )
        st.subheader("Ranking Perspektyw")
        st.caption(
            f"Licea warszawskie · ostatnia dostępna pozycja każdej szkoły do {int(ranking_year)} r."
        )
        ranking_options = [None, 10, 20, 30, 40, 50, 75, 100]
        top = st.session_state.get("ranking_top")
        if top is not None and top not in ranking_options:
            ranking_options.append(top)

        def _format_ranking_option(value):
            return "Wszystkie" if value is None else f"TOP {value}"

        max_ranking_poz_filter = st.selectbox(
            FILTER_LABELS["ranking_filter"],
            ranking_options,
            index=0,
            format_func=_format_ranking_option,
            key="ranking_top",
            help=FILTER_HELPS["ranking_top"],
        )

        st.subheader("Nazwa szkoły")
        school_names, uwaga_o_szkolach = _opcje_filtra_szkol(
            df_schools_raw,
            etykiety,
            st.session_state["school_names"],
            selected_school_types,
            max_ranking_poz_filter,
        )
        selected_school_names = st.multiselect(
            FILTER_LABELS["school_names"],
            school_names,
            placeholder="Wybierz...",
            key="school_names",
            help=FILTER_HELPS["school_names"],
        )

        st.subheader("Typ oddziału")
        selected_class_types = st.multiselect(
            FILTER_LABELS["class_types"],
            available_class_types,
            placeholder="Wybierz...",
            key="class_types",
            help=FILTER_HELPS["class_types"],
        )

        st.subheader("Filtr przedmiotów rozszerzonych")
        st.markdown("**Poszukiwane rozszerzenia**")
        wanted_subjects_filter = st.multiselect(
            FILTER_LABELS["wanted_subjects"],
            available_subjects,
            placeholder="Wybierz...",
            key="wanted_subjects",
            help=FILTER_HELPS["wanted_subjects"],
        )

        st.markdown("**Unikane rozszerzenia**")
        avoided_subjects_filter = st.multiselect(
            FILTER_LABELS["avoided_subjects"],
            available_subjects,
            placeholder="Wybierz...",
            key="avoided_subjects",
            help=FILTER_HELPS["avoided_subjects"],
        )

        st.subheader("Języki obce")
        selected_first_languages = st.multiselect(
            FILTER_LABELS["first_languages"],
            available_languages.get("first_languages", []),
            placeholder="Wybierz...",
            key="first_languages",
            help=FILTER_HELPS["first_languages"],
        )
        if available_languages.get("first_levels"):
            selected_first_language_levels = st.multiselect(
                FILTER_LABELS["first_language_levels"],
                available_languages.get("first_levels", []),
                placeholder="Wybierz...",
                key="first_language_levels",
                help=FILTER_HELPS["first_language_levels"],
            )
        else:
            selected_first_language_levels = []

        selected_second_languages = st.multiselect(
            FILTER_LABELS["second_languages"],
            available_languages.get("second_languages", []),
            placeholder="Wybierz...",
            key="second_languages",
            help=FILTER_HELPS["second_languages"],
        )
        if available_languages.get("second_levels"):
            selected_second_language_levels = st.multiselect(
                FILTER_LABELS["second_language_levels"],
                available_languages.get("second_levels", []),
                placeholder="Wybierz...",
                key="second_language_levels",
                help=FILTER_HELPS["second_language_levels"],
            )
        else:
            selected_second_language_levels = []

        zasady = "Wszystkie"
        od_2025 = do_2025 = None
        if lipiec:
            st.subheader("Wyniki klas · lipiec 2026")
            zasady = st.selectbox(
                "Punktacja",
                ["Wszystkie", "Skala 0–200", "Sprawdź zasady", "Bez wyniku"],
                key="punktacja_lipiec",
            )
            od, do = st.columns(2)
            limit = float(np.ceil(df_classes_raw["Minimum2026"].max()))
            min_class_points_filter = od.number_input(
                "Minimum od",
                value=None,
                min_value=0.0,
                max_value=limit,
                step=0.05,
                placeholder="np. 140",
                key="minimum_od",
                disabled=zasady == "Bez wyniku",
            )
            max_class_points_filter = do.number_input(
                "Minimum do",
                value=None,
                min_value=0.0,
                max_value=limit,
                step=0.05,
                placeholder="np. 170",
                key="minimum_do",
                disabled=zasady == "Bez wyniku",
            )
            if zasady == "Bez wyniku":
                min_class_points_filter = max_class_points_filter = None
            if (
                min_class_points_filter is not None
                and max_class_points_filter is not None
                and min_class_points_filter > max_class_points_filter
            ):
                st.warning("Dolna granica jest większa od górnej.")
            st.caption(
                "Wpisz zakres minimum zakwalifikowanych. Puste pola pozostawiają także klasy bez wyniku. Niektóre oddziały stosują inną skalę."
            )
        else:
            if selected_year == 2025:
                with st.expander(
                    "Minimum klasy · 2025",
                    expanded=any(
                        st.session_state.get(k) is not None
                        for k in ("minimum_od_2025", "minimum_do_2025")
                    ),
                ):
                    st.caption(
                        "Tylko klasy ogólnodostępne z wynikiem z 2025 r. w skali 0–200. Filtr minimum szkoły jest osobno."
                    )
                    od, do = st.columns(2)
                    od_2025 = od.number_input(
                        "Od",
                        value=None,
                        min_value=0.0,
                        max_value=200.0,
                        step=0.05,
                        key="minimum_od_2025",
                    )
                    do_2025 = do.number_input(
                        "Do",
                        value=None,
                        min_value=0.0,
                        max_value=200.0,
                        step=0.05,
                        key="minimum_do_2025",
                    )
                    if (
                        od_2025 is not None
                        and do_2025 is not None
                        and od_2025 > do_2025
                    ):
                        st.warning("Dolna granica jest większa od górnej.")
            progi_label = "Progi punktowe szkoły"
            if pd.notna(threshold_label) and str(threshold_label).strip():
                progi_label = f"{progi_label} ({threshold_label})"
            st.subheader(progi_label)

            progi_series = (
                pd.to_numeric(df_classes_raw.get("Prog_min_szkola"), errors="coerce")
                if "Prog_min_szkola" in df_classes_raw.columns
                else pd.Series(dtype=float)
            )
            progi_valid = progi_series.dropna()
            if not progi_valid.empty:
                min_pts = float(np.floor(progi_valid.min()))
                max_pts = float(np.ceil(progi_valid.max()))
            else:
                min_pts, max_pts = 100.0, 200.0
            if max_pts <= min_pts:
                max_pts = min_pts + 1.0

            points_range = st.slider(
                FILTER_LABELS["points_range"],
                min_value=min_pts,
                max_value=max_pts,
                value=(min_pts, max_pts),
                step=1.0,
                key="points_range",
                help=(
                    f"{FILTER_HELPS['points_range']} "
                    f"(pełny zakres {int(min_pts)}–{int(max_pts)} pkt = brak filtra)."
                ),
            )
            # Filtr aktywny tylko gdy zakres został zawężony (porównujemy z marginesem na float).
            if points_range[0] > min_pts + 0.5:
                min_class_points_filter = points_range[0]
            else:
                min_class_points_filter = None
            if points_range[1] < max_pts - 0.5:
                max_class_points_filter = points_range[1]
            else:
                max_class_points_filter = None
        st.divider()

        show_heatmap = st.checkbox(
            FILTER_LABELS["show_heatmap"],
            key="show_heatmap",
            help=FILTER_HELPS["show_heatmap"],
        )

    # Filtrowanie po typie szkoły; brak wyboru oznacza wszystkie typy
    if selected_school_types:
        df_classes_by_type = df_classes_raw[
            df_classes_raw["TypSzkoly"].isin(selected_school_types)
        ]
        df_schools_by_type = df_schools_raw[
            df_schools_raw["TypSzkoly"].isin(selected_school_types)
        ]
    else:
        df_classes_by_type = df_classes_raw
        df_schools_by_type = df_schools_raw

    if selected_school_names:
        wybrane_id = etykiety[etykiety.isin(selected_school_names)].index
        df_classes_by_type = df_classes_by_type[
            df_classes_by_type[id_szkoly].isin(wybrane_id)
        ]
        df_schools_by_type = df_schools_by_type[
            df_schools_by_type[id_szkoly].isin(wybrane_id)
        ]

    if miejscowosci:
        df_classes_by_type = df_classes_by_type.loc[
            miejscowosci_szkol(df_classes_by_type).isin(miejscowosci)
        ]
    if dzielnice:
        df_classes_by_type = df_classes_by_type.loc[
            dzielnice_szkol(df_classes_by_type).isin(dzielnice)
        ]
    if od_2025 is not None or do_2025 is not None:
        df_classes_by_type = df_classes_by_type.loc[
            df_classes_by_type["TypOddzialu"].eq("O")
            & df_classes_by_type["threshold_year"].eq(2025)
            & df_classes_by_type["Prog_min_klasa"].between(
                od_2025 if od_2025 is not None else 0,
                do_2025 if do_2025 is not None else 200,
            )
        ]
    if zasady != "Wszystkie":
        ma_wynik = df_classes_by_type["Minimum2026"].notna()
        zwykle = df_classes_by_type["Punktacja2026"].eq(ZWYKLA_SKALA)
        maski = {
            "Skala 0–200": zwykle,
            "Sprawdź zasady": ma_wynik & ~zwykle,
            "Bez wyniku": ~ma_wynik,
        }
        df_classes_by_type = df_classes_by_type.loc[maski[zasady]]
    df_filtered_classes = apply_filters_to_classes(
        df_classes_by_type,
        wanted_subjects=wanted_subjects_filter,
        avoided_subjects=avoided_subjects_filter,
        max_ranking_poz=max_ranking_poz_filter,
        min_class_points=min_class_points_filter,
        max_class_points=max_class_points_filter,
        allowed_class_types=selected_class_types,
        first_languages=selected_first_languages,
        first_language_levels=selected_first_language_levels,
        second_languages=selected_second_languages,
        second_language_levels=selected_second_language_levels,
        report_warning_callback=st.warning,
    )

    any_filters_active = any(
        [
            wanted_subjects_filter,
            avoided_subjects_filter,
            max_ranking_poz_filter is not None,
            min_class_points_filter is not None,
            max_class_points_filter is not None,
            zasady != "Wszystkie",
            bool(selected_school_types),
            bool(miejscowosci),
            bool(dzielnice),
            od_2025 is not None,
            do_2025 is not None,
            bool(selected_class_types),
            bool(selected_school_names),
            bool(selected_first_languages),
            bool(selected_first_language_levels),
            bool(selected_second_languages),
            bool(selected_second_language_levels),
        ]
    )

    (
        df_schools_to_display,
        count_filtered_classes,
        detailed_filtered_classes_info,
        school_summary_from_filtered,
    ) = aggregate_filtered_class_data(
        df_filtered_classes, df_schools_by_type, any_filters_active
    )

    if not w_porownaniu:
        if uwaga_o_szkolach:
            st.warning(uwaga_o_szkolach)
        elif df_filtered_classes.empty and any_filters_active:
            st.warning("Żadne klasy nie spełniają podanych kryteriów filtrowania.")
        elif df_schools_to_display.empty:
            st.warning("Brak szkół do wyświetlenia na mapie.")

    filter_entries = []
    if miejscowosci:
        filter_entries.append(("Miejscowość szkoły", ", ".join(miejscowosci)))
    if dzielnice:
        filter_entries.append(("Dzielnica", ", ".join(dzielnice)))
    if od_2025 is not None:
        filter_entries.append(("Minimum klasy 2025 od (skala 0–200)", od_2025))
    if do_2025 is not None:
        filter_entries.append(("Minimum klasy 2025 do (skala 0–200)", do_2025))
    if selected_school_types:
        filter_entries.append(("Typ szkoły", ", ".join(selected_school_types)))
    if selected_class_types:
        filter_entries.append(("Typ oddziału", ", ".join(selected_class_types)))
    if selected_school_names:
        filter_entries.append(("Wybrane szkoły", ", ".join(selected_school_names)))
    if wanted_subjects_filter:
        filter_entries.append(
            ("Rozszerzenia - poszukiwane", ", ".join(wanted_subjects_filter))
        )
    if avoided_subjects_filter:
        filter_entries.append(
            ("Rozszerzenia - unikane", ", ".join(avoided_subjects_filter))
        )
    if selected_first_languages:
        filter_entries.append(("Pierwszy język", ", ".join(selected_first_languages)))
    if selected_first_language_levels:
        filter_entries.append(
            ("Poziom pierwszego języka", ", ".join(selected_first_language_levels))
        )
    if selected_second_languages:
        filter_entries.append(("Drugi język", ", ".join(selected_second_languages)))
    if selected_second_language_levels:
        filter_entries.append(
            ("Poziom drugiego języka", ", ".join(selected_second_language_levels))
        )
    if max_ranking_poz_filter is not None:
        filter_entries.append(
            ("Perspektywy · licea warszawskie TOP", max_ranking_poz_filter)
        )
    if zasady != "Wszystkie":
        filter_entries.append(("Punktacja", zasady))
    poziom = "klasy w lipcu 2026" if lipiec else "szkoły"
    if min_class_points_filter is not None:
        filter_entries.append(
            (f"Dolna granica minimum {poziom}", min_class_points_filter)
        )
    if max_class_points_filter is not None:
        filter_entries.append(
            (f"Górna granica minimum {poziom}", max_class_points_filter)
        )
    export_filter_entries = [
        ("Rok danych", selected_year),
        ("Status danych", status_label),
    ] + filter_entries
    if lipiec:
        export_filter_entries.extend(
            [
                ("Źródło wyników", ZRODLO_WYNIKOW),
                (
                    "Minimum2026, Mediana2026, Maksimum2026",
                    "Zakwalifikowani do grupy 20.07.2026, przed potwierdzeniem woli przyjęcia",
                ),
                (
                    "Prog_min_klasa, Prog_min_szkola",
                    "Historyczne odniesienia z maja, patrz kolumny roku progu",
                ),
            ]
        )
    if filter_entries and not w_porownaniu:
        with st.expander(f"🔎 Aktywne filtry ({len(filter_entries)})", expanded=True):
            for label, value in filter_entries:
                st.markdown(f"- **{label}:** {value}")
            if (
                wanted_subjects_filter or avoided_subjects_filter
            ) and "WariantRozszerzen" in df_filtered_classes:
                wybor_profilu = int(
                    df_filtered_classes["WariantRozszerzen"].notna().sum()
                )
                uwagi_profilu = int(df_filtered_classes["UwagaProfilu"].notna().sum())
                if wybor_profilu:
                    st.caption(
                        f"Grupy z wyborem rozszerzeń · {wybor_profilu}. Można ułożyć pasujący zestaw. Sprawdź warunki utworzenia grupy w szkole."
                    )
                if uwagi_profilu:
                    st.caption(
                        f"Grupy wymagające sprawdzenia profilu · {uwagi_profilu}. Szczegóły znajdziesz na karcie klasy i w porównaniu."
                    )

    # Najpierw odczytujemy klik z poprzedniego renderu zapisany przez st_folium
    # w session_state["schools_map"]. Dzięki temu możemy zaktualizować punkt startowy
    # ZANIM zbudujemy nowy obiekt mapy (jeden render zamiast dwóch).
    prev_map_state = st.session_state.get("schools_map") or {}
    # Folium pamięta ostatni znacznik (last_object_clicked) także po kliknięciu
    # tła. Nowy last_clicked niezależnie od znacznika ustawia początek trasy.
    pre_clicked_point = select_start_point(prev_map_state, allow_center=False)
    pre_clicked_key = _point_event_key(pre_clicked_point)
    active_start_source = st.session_state.get("fit_start_source") or "Klik na mapie"
    if pre_clicked_point is not None and pre_clicked_key != _get_last_map_click_key():
        if active_start_source == "Klik na mapie":
            _remember_start_point(pre_clicked_point, source="klik na mapie")
            if not st.session_state.get(FIT_START_POINT_HINT_KEY):
                st.toast(
                    "Punkt startowy zapamiętany. Sprawdź zakładkę 🎯 Moje dopasowanie.",
                    icon="📍",
                )
                st.session_state[FIT_START_POINT_HINT_KEY] = True
        _mark_map_click_as_handled(pre_clicked_point)

    # Punkt startowy z poprzedniego renderu (potrzebny do narysowania pinezki na mapie).
    remembered_start = _get_remembered_start_point()
    start_point_for_map = (
        (remembered_start["lat"], remembered_start["lon"])
        if remembered_start is not None
        else None
    )

    if not w_porownaniu:
        total_schools = len(df_schools_raw)
        total_classes = len(df_classes_raw)
        matching_schools = len(df_schools_to_display)
        matching_classes = (
            sum(count_filtered_classes.values()) if count_filtered_classes else 0
        )

        progi_klas = plots.progi_klasowe(df_filtered_classes)
        with st.grid(4, min_column_width=134, gap="small"):
            st.metric(
                f"Szkoły (z {total_schools})" if any_filters_active else "Szkoły",
                matching_schools,
            )
            st.metric(
                (
                    f"Grupy (z {total_classes})"
                    if any_filters_active
                    else "Grupy rekrutacyjne"
                ),
                matching_classes,
                help="Jeden oddział może mieć kilka grup rekrutacyjnych, np. z różnymi językami.",
            )
            if lipiec:
                st.metric(
                    "Z wynikiem",
                    len(progi_klas),
                    help="Grupy z wynikiem kwalifikacji z 20 lipca, także z innymi zasadami punktacji.",
                )
                st.metric(
                    "Bez wyniku",
                    matching_classes - len(progi_klas),
                    help="Grupy PZO bez jednoznacznego powiązania z tabelą miasta.",
                )
            else:
                tylko_szkola = int(
                    (
                        df_filtered_classes["Prog_min_klasa"].isna()
                        & df_filtered_classes["Prog_min_szkola"].notna()
                    ).sum()
                )
                st.metric("Z progiem klasy", len(progi_klas))
                st.metric(
                    "Tylko próg szkoły",
                    tylko_szkola,
                    help="Znamy jedynie najniższy próg z całej szkoły.",
                )
        if not lipiec:
            bez_progu = matching_classes - len(progi_klas) - tylko_szkola
            if bez_progu:
                st.caption(f"Grupy bez informacji o progach — {bez_progu}.")
    # Po przejściu z przycisku w karcie karta przeglądarki mogła przy kolejnym
    # zdarzeniu odesłać poprzednią zakładkę. Uzgadniamy też domyślny widok.
    tab_map, tab_compare, tab_fit, tab_viz = st.tabs(
        ["🗺️ Mapa", ZAKLADKA, "🎯 Moje dopasowanie", "📊 Wizualizacje"],
        default=st.session_state.get("active_view", "🗺️ Mapa"),
        key="active_view",
        on_change="rerun",
    )

    if tab_compare.open:
        with tab_compare:
            szczegoly = (
                load_year_sheet_cached(
                    latest_excel_file, "class_details", selected_year, data_version
                )
                if wybor and enable_pzo_details
                else pd.DataFrame()
            )
            pokaz_porownanie(
                selected_year, df_classes_raw, df_filtered_classes, wybor, szczegoly
            )
        return
    with tab_map:
        map_object = create_schools_map_streamlit(
            df_schools_to_display=df_schools_to_display,
            class_count_per_school=count_filtered_classes,
            filtered_class_details_per_school=detailed_filtered_classes_info,
            school_summary_from_filtered=school_summary_from_filtered,
            show_heatmap=show_heatmap,
            start_point=start_point_for_map,
            show_details_hint=enable_pzo_details,
            dopasuj_widok=selected_year == 2025
            and bool(
                miejscowosci or selected_school_names or "brak danych" in dzielnice
            ),
        )

        map_state = st_folium(
            map_object,
            width=None,
            height=600,
            returned_objects=[
                "last_clicked",
                "last_object_clicked",
                "last_object_clicked_tooltip",
                "last_object_clicked_popup",
                "center",
                "zoom",
            ],
            key="schools_map",
        )
        if enable_pzo_details and not df_schools_to_display.empty:
            clicked_school_id = _school_id_from_map_state(
                map_state, df_schools_to_display
            )
            if clicked_school_id:
                st.session_state[PZO_MAP_SELECTED_SCHOOL_KEY] = clicked_school_id

            selected_school_id = st.session_state.get(PZO_MAP_SELECTED_SCHOOL_KEY)
            selected_school_rows = _rows_for_school_id(
                df_schools_to_display, selected_school_id
            )
            if selected_school_rows.empty:
                st.info(
                    "Kliknij znacznik szkoły na mapie, żeby zobaczyć jej ofertę i klasy."
                )
                st.session_state.pop(PZO_MAP_SELECTED_SCHOOL_KEY, None)
            else:
                _render_pzo_map_school_details(
                    selected_school_rows.iloc[0],
                    df_filtered_classes=df_filtered_classes,
                    legacy_classes=load_year_sheet_cached(
                        latest_excel_file, "classes", 2025, data_version
                    ),
                    **wczytaj_szczegoly_pzo(
                        latest_excel_file, selected_year, data_version
                    ),
                )

        if not df_filtered_classes.empty:
            with st.expander("Pokaż listę pasujących klas"):
                st.caption(
                    "Wyniki zakwalifikowanych z 20 lipca 2026. Puste pole oznacza brak wyniku. Odniesienie z maja dotyczy starszego naboru."
                    if lipiec
                    else "Sprawdź rok progu. Puste pole oznacza brak danych. Minimum szkoły może dotyczyć innej klasy."
                )
                zaznaczenie = st.dataframe(
                    tabela_klas(df_filtered_classes),
                    key=klucz_tabeli_klas(
                        f"matching_classes_{selected_year}", df_filtered_classes
                    ),
                    width="stretch",
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                )
                indeks = _selected_dataframe_position(
                    zaznaczenie, len(df_filtered_classes)
                )
                if indeks is not None:
                    wybrana = df_filtered_classes.iloc[indeks]
                    st.write(_format_class_option(wybrana))
                    przycisk_porownania(wybrana, "lista")
                else:
                    st.caption("Zaznacz wiersz, aby dodać klasę do porównania.")
            arkusze = {
                "Klasy": df_filtered_classes,
                "Parametry": pd.DataFrame(
                    export_filter_entries, columns=["Filtr", "Wartość"]
                ),
            }
            st.download_button(
                label="📥 Pobierz dane klas (Excel)",
                data=partial(eksport_excel, arkusze),
                file_name=f"moje_klasy_{selected_year}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key=f"download_classes_{selected_year}",
                on_click="ignore",
            )

        if not df_schools_to_display.empty:
            with st.expander("Pokaż listę pasujących szkół", expanded=False):
                st.dataframe(
                    tabela_szkol(df_schools_to_display, count_filtered_classes),
                    key="matching_schools",
                    width="stretch",
                    hide_index=True,
                )
    with tab_fit:
        st.subheader("Moje dopasowanie")
        st.caption(
            "Porównujemy ranking, odległość w linii prostej i minimum zakwalifikowanych do klasy 20 lipca 2026. "
            "Przy włączonej wadze punktów osobno pokazujemy klasy bez porównywalnego wyniku."
            if lipiec
            else "Porównujemy ranking, zapas punktów i odległość w linii prostej. Gdy brakuje progu klasy, używamy minimum szkoły. Klasy z dodatkowymi sprawdzianami mogą mieć inną skalę punktów."
        )
        if df_filtered_classes.empty or df_schools_to_display.empty:
            st.info("Najpierw dobierz filtry tak, aby zostały pasujące klasy.")
        else:
            current_map_state = st.session_state.get("schools_map") or {}
            current_center_point = select_start_point(
                {"center": current_map_state.get("center")},
                allow_center=True,
            )

            geocoding_available = bool(os.environ.get("GOOGLE_MAPS_API_KEY"))
            center_source_label = "Moja lokalizacja / środek mapy"
            source_options = ["Klik na mapie", center_source_label, "Adres"]
            start_source = st.segmented_control(
                "Skąd brać punkt startowy?",
                options=source_options,
                default="Klik na mapie",
                key="fit_start_source",
                persist_state="page",
                help=(
                    "Klik na mapie zapamiętuje pinezkę z zakładki Mapa. "
                    "Moja lokalizacja używa środka aktualnego widoku - "
                    "najpierw możesz kliknąć ikonę lokalizacji na mapie. "
                    "Adres pozwala wpisać punkt startowy ręcznie."
                ),
            )
            # segmented_control zwraca None gdy nic nie wybrane – traktujemy jak domyślny wybór.
            if start_source is None:
                start_source = "Klik na mapie"
            _render_start_point_feedback()

            if start_source == center_source_label:
                col_use, col_clear = st.columns([3, 2], vertical_alignment="bottom")
                with col_use:
                    if st.button(
                        "Użyj aktualnego środka mapy",
                        key="fit_use_center",
                        disabled=current_center_point is None,
                        width="stretch",
                        help=(
                            None
                            if current_center_point is not None
                            else "Otwórz zakładkę Mapa i przesuń widok."
                        ),
                    ):
                        if current_center_point is not None:
                            _remember_start_point(
                                current_center_point,
                                source="moja lokalizacja / środek mapy",
                            )
                            _push_start_point_feedback(
                                "success",
                                "Ustawiono punkt startowy z aktualnego środka mapy.",
                            )
                            st.rerun()
                with col_clear:
                    if st.button(
                        "Wyczyść punkt",
                        key="fit_clear_center",
                        width="stretch",
                    ):
                        _clear_start_point()
                        st.rerun()
            elif start_source == "Adres":
                if not geocoding_available:
                    st.warning(
                        "Wyszukiwanie adresu jest chwilowo niedostępne. "
                        "Użyj kliku na mapie albo środka aktualnego widoku."
                    )
                # Form sprawia, że Enter w polu adresu od razu uruchamia szukanie
                # (bez dodatkowego kroku „Press Enter to apply" + klik „Znajdź").
                with st.form("fit_address_form", clear_on_submit=False, border=False):
                    col_addr, col_btn, col_clear = st.columns(
                        [5, 2, 2], vertical_alignment="bottom"
                    )
                    with col_addr:
                        address_input = st.text_input(
                            "Adres",
                            key="fit_address_input",
                            persist_state="page",
                            placeholder="np. ul. Marszałkowska 1, Warszawa",
                            disabled=not geocoding_available,
                        )
                    with col_btn:
                        geocode_clicked = st.form_submit_button(
                            "Znajdź",
                            type="primary",
                            width="stretch",
                            disabled=not geocoding_available,
                        )
                    with col_clear:
                        clear_clicked = st.form_submit_button(
                            "Wyczyść punkt",
                            width="stretch",
                        )
                if clear_clicked:
                    _clear_start_point()
                    st.rerun()
                if geocode_clicked and address_input.strip():
                    normalized = _normalize_address(address_input)
                    with st.spinner("Szukam adresu…"):
                        coords = _geocode_address_cached(normalized)
                    if coords is None:
                        st.error(
                            "Nie udało się znaleźć adresu. Sprawdź pisownię "
                            "lub kliknij punkt na mapie."
                        )
                    else:
                        distance_to_center = float(
                            haversine_km(
                                WARSAW_VALIDATION_CENTER[0],
                                WARSAW_VALIDATION_CENTER[1],
                                coords[0],
                                coords[1],
                            )
                        )
                        if distance_to_center > WARSAW_VALIDATION_RADIUS_KM:
                            _push_start_point_feedback(
                                "warning",
                                "Adres wygląda na spoza obszaru Warszawy "
                                f"(~{distance_to_center:.0f} km od centrum). "
                                "Sprawdź pisownię lub potwierdź wynik.",
                            )
                        _remember_start_point(
                            coords,
                            source="adres",
                            label=address_input.strip(),
                        )
                        _push_start_point_feedback(
                            "success",
                            f"Znaleziono: {_format_start_point(coords[0], coords[1])}",
                        )
                        st.rerun()
            else:  # Klik na mapie
                col_clear, _ = st.columns([2, 5])
                with col_clear:
                    if st.button(
                        "Wyczyść punkt",
                        key="fit_clear_clicked",
                        width="stretch",
                    ):
                        _clear_start_point()
                        st.rerun()

            remembered = _get_remembered_start_point()
            if remembered is None:
                if start_source == center_source_label:
                    st.info(
                        "Otwórz zakładkę 🗺️ Mapa, kliknij ikonę lokalizacji albo ustaw "
                        "widok ręcznie, wróć tutaj i kliknij „Użyj aktualnego środka mapy”."
                    )
                elif start_source == "Adres":
                    if geocoding_available:
                        st.info("Wpisz adres i naciśnij Enter (lub kliknij „Znajdź”).")
                else:
                    st.info("Otwórz zakładkę 🗺️ Mapa i kliknij punkt startowy.")
            else:
                _render_fit_results(
                    remembered=remembered,
                    df_filtered_classes=df_filtered_classes,
                    df_schools_to_display=df_schools_to_display,
                    wanted_subjects_filter=wanted_subjects_filter,
                    selected_year=selected_year,
                    export_filter_entries=export_filter_entries,
                    ranking_max_reference=ranking_max_reference,
                    enable_pzo_details=enable_pzo_details,
                    **(
                        wczytaj_szczegoly_pzo(
                            latest_excel_file, selected_year, data_version
                        )
                        if enable_pzo_details
                        else {}
                    ),
                )

    with tab_viz:
        st.subheader("Wizualizacje")
        selected_charts = st.multiselect(
            "Wykresy do pokazania",
            options=list(CHART_OPTIONS.keys()),
            default=CHART_DEFAULT_SELECTION,
            format_func=lambda key: CHART_OPTIONS[key],
            key="viz_selected_charts",
            persist_state="page",
            help="Wybierz wykresy do wygenerowania na podstawie aktualnych filtrów.",
        )

        # Widżet pozostaje w drzewie, by pamiętał wybór po zmianie zakładki.
        if not tab_viz.open:
            return
        if df_filtered_classes.empty:
            st.info(
                "Zmień filtry, żeby zobaczyć wykresy. Żadna klasa nie spełnia wszystkich warunków."
            )
            return
        if not selected_charts:
            st.info("Wybierz przynajmniej jeden wykres z listy powyżej.")

        if "histogram" in selected_charts:
            fig = plots.histogram_threshold_distribution(df_filtered_classes)
            if fig:
                pokaz_wykres(fig)
                st.caption(
                    "Przerywana linia pokazuje średnią z progów klas ogólnodostępnych "
                    "w skali 0–200 pkt. Pomijamy minima całych szkół i pozostałe typy oddziałów."
                )
            else:
                st.info(
                    "Brak progów klas ogólnodostępnych w skali 0–200 pkt w tym wyborze."
                )

        if "bar_district" in selected_charts:
            fig = plots.bar_classes_per_district(
                df_filtered_classes, df_schools_to_display
            )
            if fig:
                pokaz_wykres(fig)
                st.caption("Liczba pasujących klas w poszczególnych dzielnicach.")

        if "scatter_rank" in selected_charts:
            fig = plots.scatter_rank_vs_threshold(df_schools_to_display)
            if fig:
                pokaz_wykres(fig)
                st.caption(
                    "Pozycja w rankingu i historyczne minimum całej szkoły z lat 2025 lub 2024."
                    if lipiec
                    else "Pozycja w rankingu i minimum całej szkoły."
                )
            else:
                st.info(
                    "W tym wyborze żadna szkoła nie ma jednocześnie pozycji w rankingu i minimum punktowego."
                )

        if "cooccurrence" in selected_charts:
            fig = plots.heatmap_subject_cooccurrence(
                df_filtered_classes,
                szukane=wanted_subjects_filter,
                unikane=avoided_subjects_filter,
            )
            if fig:
                pokaz_wykres(fig)
                st.caption(
                    "Kolor pokazuje, ile grup oferuje daną parę. W klasach z wyborem liczymy tylko pary możliwe przy ustawionych filtrach."
                )
            else:
                st.info("Brak danych o rozszerzeniach w wybranych klasach.")

        if "bubble_commute" in selected_charts:
            fig = plots.bubble_prog_vs_dojazd(df_schools_to_display)
            if fig:
                pokaz_wykres(fig)
                st.caption(
                    "Minima dotyczą całych szkół. Czasy dojazdu pochodzą z archiwalnego zestawienia. "
                    "Zmiana punktu na mapie ich nie przelicza. "
                    "Wielkość koła zależy od miejsca w rankingu, kolor od dzielnicy."
                )
            else:
                st.info(
                    "Brak danych do porównania dojazdów z minimami wybranych szkół."
                )


if __name__ == "__main__":
    main()
    st.markdown(
        """
    <div style='text-align: right; margin-top: 40px; font-size: 15px;'>
        Trzymam kciuki za wszystkich uczniów klas 8 i ich rodziców. Pozdrawiam, Piotr Szanser
        <a href="https://www.linkedin.com/in/pszanser/" target="_blank" style="text-decoration: none;">
            <img src="https://cdn.jsdelivr.net/gh/devicons/devicon/icons/linkedin/linkedin-original.svg" alt="LinkedIn" style="height: 20px; vertical-align: middle; margin-bottom: 2px;" />
        </a>
    </div>
    """,
        unsafe_allow_html=True,
    )
else:
    # CLI importuje aplikację ASGI raz. Dla każdej sesji wykonuje widok jako __main__.
    from scripts.asystent.serwer import cykl_zycia, transport

    app = st.App(Path(__file__).resolve(), routes=transport.routes, lifespan=cykl_zycia)
