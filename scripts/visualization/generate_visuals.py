"""Skrypt zapisujący wykresy do plików w katalogu `results`."""

import argparse
from pathlib import Path
import os
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.config.constants import ALL_SUBJECTS as SUBJECTS
from scripts.data_processing.profile_klas import uzupelnij_profile
from scripts.data_processing.rozszerzenia import uzupelnij_rozszerzenia
from scripts.data_processing.wyniki_2026 import z_wynikami
from scripts.visualization.generate_map import wybierz_rocznik_z_historia
from scripts.visualization.tabele import rok_oferty
from scripts.visualization.plots import (
    heat_pairs,
    lollipop_diff_top30,
    heatmap_profiles_by_district,
    heatmap_subjects_by_district,
    bubble_prog_vs_dojazd,
    heatmap_rank_commute,
    stripplot_commute_district,
    histogram_threshold_distribution,
    bar_classes_per_district,
    heatmap_subject_cooccurrence,
    scatter_rank_vs_threshold,
    scatter_rank_vs_distance,
    scatter_density_vs_rank,
    scatter_hidden_gems,
)

RESULTS = ROOT / "results"
APP_DATA_FILE = RESULTS / "app" / "licea_warszawa.xlsx"
LEGACY_PATTERN = "LO_Warszawa_2025_*.xlsx"
OUT_DIR = RESULTS


def save_fig(fig, filename, dpi: int = 150):
    """Zapisuje wykres do OUT_DIR i zamyka go."""
    out = OUT_DIR / filename
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=dpi)
    plt.close(fig)
    print(f"Zapisano {out.name}")


def get_latest_xls(results_dir: Path, pattern: str) -> Path:
    files = list(results_dir.glob(pattern))
    if not files:
        raise FileNotFoundError(
            f"Nie znaleziono plików pasujących do wzorca {pattern} w katalogu {results_dir}"
        )
    return max(files, key=os.path.getmtime)


def get_input_xls() -> Path:
    if APP_DATA_FILE.exists():
        return APP_DATA_FILE
    return get_latest_xls(RESULTS, LEGACY_PATTERN)


def select_default_year(excel_file_handle: pd.ExcelFile) -> int | None:
    """Wybiera rocznik zgodnie z mapą, bez wymogu metadanych w starszych plikach."""
    if "metadata" not in excel_file_handle.sheet_names:
        return None
    return rok_oferty(pd.read_excel(excel_file_handle, "metadata"))


def load_excel_data(xls_path: Path, year: int | None = None):
    excel_file_handle = pd.ExcelFile(xls_path)
    selected_year = year if year is not None else select_default_year(excel_file_handle)
    classes_sheet = "classes" if "classes" in excel_file_handle.sheet_names else "klasy"
    schools_sheet = (
        "schools" if "schools" in excel_file_handle.sheet_names else "szkoly"
    )

    df_klasy = wybierz_rocznik_z_historia(
        pd.read_excel(excel_file_handle, classes_sheet), selected_year
    )
    df_klasy["RankingPoz"] = pd.to_numeric(df_klasy["RankingPoz"], errors="coerce")
    try:
        df_szkoly = wybierz_rocznik_z_historia(
            pd.read_excel(excel_file_handle, schools_sheet), selected_year
        )
    except Exception as e:
        print(
            f"Ostrzeżenie: Nie udało się wczytać arkusza szkół z pliku {xls_path}. {e}"
        )
        print("Heatmapy zależne od danych szkół mogą nie zostać wygenerowane.")
        df_szkoly = None
    return z_wynikami(df_klasy, selected_year), df_szkoly, selected_year


def ensure_subject_columns(df: pd.DataFrame):
    for subj_col in SUBJECTS:
        if subj_col not in df.columns:
            print(
                f"Ostrzeżenie: Brak kolumny '{subj_col}' w danych klas. Może to wpłynąć na generowanie profili."
            )


def add_profile_column(df: pd.DataFrame):
    """Odtwarza profil PZO również dla starszej wersji arkusza klas."""
    uzupelnij_rozszerzenia(df)
    uzupelnij_profile(df)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generuje wykresy PNG dla danych szkol."
    )
    parser.add_argument(
        "--year", type=int, default=None, help="Rok danych do wizualizacji."
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None):
    args = parse_args(argv)
    try:
        xls_path = get_input_xls()
        print(f"Używam pliku: {xls_path}")
        df_klasy, df_szkoly, selected_year = load_excel_data(xls_path, args.year)
        if selected_year is not None:
            print(f"Rok danych wizualizacji: {selected_year}")

        add_profile_column(df_klasy)
        ensure_subject_columns(df_klasy)

        for tag, filt in [
            ("all", None),
            ("top30", df_klasy["RankingPoz"] <= 30),
            ("top10", df_klasy["RankingPoz"] <= 10),
        ]:
            data = df_klasy if filt is None else df_klasy[filt]
            fig = heat_pairs(data, tag)
            if fig:
                save_fig(fig, f"heatmap_pairs_{tag.lower()}.png")

        fig = lollipop_diff_top30(df_klasy)
        if fig:
            save_fig(fig, "lollipop_diff_top30_vs_all.png")

        fig = histogram_threshold_distribution(df_klasy)
        if fig:
            save_fig(fig, "hist_threshold_distribution.png")

        fig = bar_classes_per_district(df_klasy, df_szkoly)
        if fig:
            save_fig(fig, "bar_classes_per_district.png")

        fig = heatmap_subject_cooccurrence(df_klasy)
        if fig:
            save_fig(fig, "heatmap_subject_cooccurrence.png")

        fig = scatter_rank_vs_threshold(df_szkoly)
        if fig:
            save_fig(fig, "scatter_rank_vs_threshold.png")

        profile_figs = heatmap_profiles_by_district(df_klasy, df_szkoly)
        for name, fig in (profile_figs or {}).items():
            save_fig(fig, f"heatmap_profiles_{name.lower()}.png")

        fig = heatmap_subjects_by_district(df_klasy, df_szkoly)
        if fig:
            save_fig(fig, "heatmap_subjects_by_district.png")

        fig = bubble_prog_vs_dojazd(df_szkoly)
        if fig:
            save_fig(fig, "bubble_prog_vs_dojazd.png")

        fig = heatmap_rank_commute(df_szkoly)
        if fig:
            save_fig(fig, "heat_rank_vs_commute.png")

        fig = stripplot_commute_district(df_szkoly)
        if fig:
            save_fig(fig, "strip_commute_district.png")

        fig = scatter_rank_vs_distance(df_szkoly)
        if fig:
            save_fig(fig, "scatter_rank_vs_distance.png")

        fig = scatter_density_vs_rank(df_szkoly)
        if fig:
            save_fig(fig, "scatter_density_vs_rank.png")

        fig = scatter_hidden_gems(df_szkoly)
        if fig:
            save_fig(fig, "scatter_hidden_gems.png")

        print("Gotowe - PNG-i w katalogu results/")
    except Exception as e:
        print(f"Błąd podczas generowania wizualizacji: {e}")


if __name__ == "__main__":
    main()
