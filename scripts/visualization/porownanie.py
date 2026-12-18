"""Dane porównywarki klas. Link i eksport powstają wyłącznie z pól publicznych."""

from hashlib import sha256
from html import escape
from math import isfinite
import re
from urllib.parse import urlencode, urlsplit, urlunsplit

import pandas as pd

from scripts.data_processing.wyniki_2026 import DATA_WYNIKOW, ZRODLO_WYNIKOW
from scripts.visualization.tabele import opis_odniesienia, punkty

LIMIT_KLAS = 5


def _tekst(wartosc: object) -> str:
    """Pomija braki Excela bez zamiany na zero lub napis nan."""
    return str(wartosc).strip() if pd.notna(wartosc) else ""


def identyfikatory_klas(klasy: pd.DataFrame, rok: int) -> pd.Series:
    """Używa numeru PZO lub skrótu pary szkoła–grupa w starszym Vulcanie.

    Część klas z 2025 r. nie ma własnego URL. Kolejność wierszy i pozycja
    w przefiltrowanej tabeli nie mogą wpływać na to, dokąd prowadzi link.
    """
    if not klasy["year"].eq(rok).fillna(False).all():
        raise ValueError("Identyfikatory porównania wymagają jednego rocznika.")
    if rok == 2026:
        ident = klasy["source_class_id"].str.extract(r"^pzo:([0-9]+)$", expand=False)
    else:
        szkola = (
            klasy["source_school_id"]
            if "source_school_id" in klasy
            else klasy["SzkolaIdentyfikator"]
        )
        klucze = szkola.str.strip() + "\n" + klasy["OddzialNazwa"].str.strip()
        ident = klucze.map(
            lambda s: "v" + sha256(s.encode("utf-8")).hexdigest()[:16],
            na_action="ignore",
        )
    if ident.isna().any() or not ident.is_unique:
        raise ValueError("Klasy mają niepełne lub powtórzone identyfikatory.")
    return ident


def klucz_tabeli_klas(widok: str, klasy: pd.DataFrame) -> str:
    """Unieważnia zaznaczenie pozycyjne, gdy zmieni się skład lub kolejność klas."""
    identyfikatory = klasy["IdPorownania"].astype("string")
    braki = identyfikatory.isna()
    if braki.any():
        # W archiwum nawet URL grupy bywa powtórzony. Indeks rozróżnia takie
        # wiersze tylko w tabeli, bez nadawania im identyfikatorów do linków.
        pola = [
            "source_school_id",
            "SzkolaIdentyfikator",
            "OddzialNazwa",
            "UrlGrupy",
            "Dzielnica",
        ]
        dane = klasy.loc[braki].reindex(columns=pola)
        wiersze = pd.util.hash_pandas_object(dane, index=True)
        identyfikatory = identyfikatory.fillna("wiersz:" + wiersze.astype(str))
    skrot = sha256(identyfikatory.str.cat(sep="\n").encode("utf-8")).hexdigest()[:16]
    return f"{widok}_{skrot}"


def sprawdz_wybor(wybor: list[str], dostepne: set[str]) -> list[str]:
    """Odrzuca obce identyfikatory oraz duplikaty z zachowaniem kolejności."""
    return list(dict.fromkeys(k for k in wybor if k in dostepne))[:LIMIT_KLAS]


def link_porownania(adres: str | None, rok: int, wybor: list[str]) -> str:
    """Zachowuje ścieżkę aplikacji, usuwa wszystkie wcześniejsze parametry."""
    url = urlsplit(adres or "")
    parametry = urlencode({"rok": rok, "klasa": wybor}, doseq=True)
    return urlunsplit((url.scheme, url.netloc, url.path, parametry, ""))


def opis_jezykow(opcje: object) -> str:
    """Łączy poziomy w obrębie tego samego języka i miejsca w kolejności."""
    lista: dict[str, list[str]] = {}
    for opcja in _tekst(opcje).split(";"):
        jezyk, _, poziom = opcja.strip().partition("|")
        if jezyk:
            opis = (
                "brak poziomu w ofercie" if poziom in {"", "bez oznaczenia"} else poziom
            )
            lista.setdefault(jezyk, []).append(opis)
    return "\n".join(
        f"{jezyk} · {' lub '.join(poziomy)}" for jezyk, poziomy in lista.items()
    )


def plan_rozszerzen(klasa: pd.Series) -> tuple[str, str]:
    """Rozdziela potwierdzone warianty, bez odgadywania wyboru po liczbie pól."""
    profil = _tekst(klasa.get("PrzedmiotyRozszerzone"))
    opis = _tekst(klasa.get("OpisOddzialuMarkdown")).casefold()
    pola = [p.strip() for p in profil.split(",") if p.strip()]
    inne_jezyki = [p for p in pola if p.startswith("j. ") and p != "j. polski"]
    pozostale = [p for p in pola if p not in inne_jezyki]
    if (
        "wybierają dwa przedmioty" in opis
        and len(inne_jezyki) == 1
        and len(pozostale) == 10
    ):
        return inne_jezyki[0], (
            "Dwa przedmioty od II klasy · "
            + ", ".join(pozostale)
            + ". Grupa powstanie przy odpowiedniej liczbie chętnych."
        )
    if "język obcy" in opis and "łącznie 18 godz" in opis and len(inne_jezyki) == 5:
        return ", ".join(pozostale), "Jeden język obcy · " + ", ".join(inne_jezyki)
    if len(pola) > 3:
        return (
            profil,
            "Oferta nie wskazuje, które przedmioty są do wyboru. Sprawdź w szkole.",
        )
    return profil, ""


def _trasa(klasa: pd.Series) -> str:
    """Odsyła do szkoły bez przekazywania punktu początkowego podróży."""
    try:
        lat = float(klasa["SzkolaLat"])
        lon = float(klasa["SzkolaLon"])
    except (TypeError, KeyError, ValueError):
        return ""
    if not (isfinite(lat) and isfinite(lon) and abs(lat) <= 90 and abs(lon) <= 180):
        return ""
    return f"https://www.google.com/maps/dir/?api=1&destination={lat},{lon}&travelmode=transit"


def _rekord(klasa: pd.Series) -> dict[str, object]:
    """Ogranicza eksport do publicznych informacji o klasie i źródłach."""
    profil, wybor = plan_rozszerzen(klasa)
    symbol = (
        _tekst(klasa.get("OddzialKod")) or _tekst(klasa["OddzialNazwa"]).split(" [")[0]
    )
    dane: dict[str, object] = {
        "Klasa": symbol,
        "Szkoła": _tekst(klasa["NazwaSzkoly"]).removesuffix(" w Warszawie"),
        "Dzielnica": _tekst(klasa.get("Dzielnica")),
    }
    if "Minimum2026" in klasa:
        dane.update(
            {
                "Min. 2026": klasa["Minimum2026"],
                "Mediana 2026": klasa["Mediana2026"],
                "Maks. 2026": klasa["Maksimum2026"],
                "Punktacja": klasa["Punktacja2026"],
            }
        )
    else:
        dane["Próg klasy"] = klasa.get("Prog_min_klasa")
        dane["Rok progu"] = (
            klasa.get("threshold_year")
            if pd.notna(klasa.get("Prog_min_klasa"))
            else None
        )
    dane.update(
        {
            "Rozszerzenia": profil,
            "Do wyboru": wybor,
            "Zawód": _tekst(klasa.get("Zawod")),
            "Dyscyplina": _tekst(klasa.get("DyscyplinaSportowa")),
            "I język": opis_jezykow(klasa.get("JezykiPierwszeOpcje"))
            or _tekst(klasa.get("PierwszyJezykObcy")),
            "II język": opis_jezykow(klasa.get("JezykiDrugieOpcje"))
            or _tekst(klasa.get("DrugiJezykObcy")),
            "Miejsca": klasa.get("LiczbaMiejsc"),
            "Punktowane przedmioty": _tekst(klasa.get("PrzedmiotyPunktowane")),
            "Typ oddziału": _tekst(klasa.get("TypOddzialu")),
            "Adres szkoły": _tekst(klasa.get("AdresSzkoly")),
            "Dojazd": _trasa(klasa),
            "Ranking": klasa.get("RankingPoz"),
            "Rok rankingu": klasa.get("RankingRok"),
        }
    )
    if not (dane["I język"] or dane["II język"]):
        dane["Języki w ofercie"] = _tekst(klasa.get("JezykiObce"))
    if klasa["year"] == 2026:
        etykieta, wartosc = opis_odniesienia(klasa)
        dane.update(
            {
                "Odniesienie historyczne": (
                    f"{etykieta} · {punkty(wartosc)} pkt"
                    if wartosc is not None
                    else "Brak odniesienia"
                ),
                "Rodzaj odniesienia": _tekst(klasa.get("ProgUsedLevel")),
            }
        )
    else:
        dane["Minimum szkoły"] = klasa.get("Prog_min_szkola")
        dane["Rok minimum"] = (
            klasa.get("Prog_szkola_threshold_year")
            if pd.notna(klasa.get("Prog_min_szkola"))
            else None
        )
    if "Minimum2026" in klasa:
        dane.update(
            {
                "Poz. miasta": klasa["Lp"],
                "Typ wg miasta": _tekst(klasa["TypOddzialuZrodlo"]),
                "Powiązanie z PZO": _tekst(klasa["Dopasowanie"]),
            }
        )
    dane["Pełna nazwa grupy"] = _tekst(klasa["OddzialNazwa"])
    dane["Rok oferty"] = int(klasa["year"])
    dane["Id porównania"] = klasa["IdPorownania"]
    return dane


def zestawienie_klas(
    klasy: pd.DataFrame, wybor: list[str], szczegoly: pd.DataFrame
) -> pd.DataFrame:
    """Wybiera publiczne pola w kolejności z linku, łączy opis po grupie i roku."""
    if not 1 <= len(wybor) <= LIMIT_KLAS or len(set(wybor)) != len(wybor):
        raise ValueError("Wybierz od jednej do pięciu różnych klas.")
    if not klasy["IdPorownania"].is_unique:
        raise ValueError("Identyfikatory klas w roczniku muszą być unikalne.")
    wybrane = klasy.set_index("IdPorownania", drop=False).loc[wybor]
    if wybrane["year"].nunique() != 1:
        raise ValueError("Porównanie nie może łączyć roczników.")
    if not szczegoly.empty:
        klucz = ["year", "source_class_id"]
        pola = ["PrzedmiotyPunktowane", "OpisOddzialuMarkdown"]
        wybrane = wybrane.join(
            szczegoly.set_index(klucz)[pola], on=klucz, validate="one_to_one"
        )
    return pd.DataFrame([_rekord(klasa) for _, klasa in wybrane.iterrows()])


def _skrot_szkoly(nazwa: str) -> str:
    """Rozróżnia takie same symbole klas, gdy przewijamy porównanie."""
    skrot = re.sub(r"^([IVXLCDM]+) Liceum Ogólnokształcące.*", r"\1 LO", nazwa)
    return re.split(r" (?:im\.|w Zespole) ", skrot)[0]


def arkusze_porownania(tabela: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Dodaje metrykę źródła poza tabelą, bez parametrów sesji i lokalizacji ucznia."""
    rok = int(tabela["Rok oferty"].iloc[0])
    opis = [
        ("Rok oferty", rok),
        ("Oferta", "PZO z 30.04.2026" if rok == 2026 else "Vulcan 2025"),
    ]
    if "Min. 2026" in tabela:
        opis.extend(
            [
                ("Etap", "Zakwalifikowani przed potwierdzeniem woli przyjęcia"),
                ("Data raportu", DATA_WYNIKOW),
                ("Źródło", ZRODLO_WYNIKOW),
                (
                    "Punktacja",
                    "Tylko oddziały ogólnodostępne w obu wykazach porównujemy w skali 0–200.",
                ),
                (
                    "Odniesienie historyczne",
                    "Historyczny próg klasy lub minimum szkoły. Sprawdź rok odniesienia.",
                ),
            ]
        )
    opis.append(
        ("Brak danych", "Puste pole nie oznacza zera. Wyniki nie gwarantują przyjęcia.")
    )
    # Pierwszy arkusz służy do czytania, drugi do sortowania i filtrowania.
    obok = tabela.drop(columns=["Klasa", "Id porównania"]).T
    obok = obok.loc[obok.fillna("").ne("").any(axis=1)].reset_index()
    obok.columns = ["Klasa"] + [
        f"{kod} · {_skrot_szkoly(nazwa)}"
        for kod, nazwa in zip(tabela["Klasa"], tabela["Szkoła"])
    ]
    return {
        "Porównanie": obok,
        "Klasy": tabela,
        "Źródła": pd.DataFrame(opis, columns=["Pole", "Opis"]),
    }


def _komorka(pole: str, wartosc: object) -> str:
    """Koduje tekst oferty. Jedyny link tworzymy z liczbowych współrzędnych."""
    if not _tekst(wartosc):
        return "—"
    if pole == "Dojazd" and str(wartosc).startswith(
        "https://www.google.com/maps/dir/?"
    ):
        return f'<a href="{escape(str(wartosc))}" target="_blank" rel="noopener noreferrer">Wyznacz trasę ↗</a>'
    if pole in {
        "Min. 2026",
        "Mediana 2026",
        "Maks. 2026",
        "Próg klasy",
        "Minimum szkoły",
    }:
        return escape(punkty(wartosc))
    if isinstance(wartosc, float) and wartosc.is_integer():
        return str(int(wartosc))
    return escape(_tekst(wartosc)).replace("\n", "<br>")


def tabela_html(tabela: pd.DataFrame, roznice: bool = False) -> str:
    """Tabela ze stałymi nagłówkami i poziomym przewijaniem na telefonie."""
    liczba = len(tabela)
    naglowki = ""
    for kod, nazwa in zip(tabela["Klasa"], tabela["Szkoła"]):
        skrot = _skrot_szkoly(nazwa)
        naglowki += f'<th scope="col">{escape(kod)}<small>{escape(skrot)}</small></th>'
    wiersze = []
    for pole in tabela.columns:
        if pole in {"Klasa", "Rok oferty", "Id porównania"}:
            continue
        wartosci = [_komorka(pole, wartosc) for wartosc in tabela[pole]]
        if all(w == "—" for w in wartosci):
            continue
        if roznice and pole != "Szkoła" and len(set(wartosci)) == 1:
            continue
        styl = ' class="minimum"' if pole in {"Min. 2026", "Próg klasy"} else ""
        komorki = "".join(f"<td>{w}</td>" for w in wartosci)
        wiersze.append(f'<tr{styl}><th scope="row">{escape(pole)}</th>{komorki}</tr>')
    return (
        '<div class="porownanie" role="region" aria-label="Porównanie klas" tabindex="0">'
        f'<table style="--liczba:{liczba}"><thead><tr><th scope="col">Klasa</th>{naglowki}</tr></thead>'
        f'<tbody>{"".join(wiersze)}</tbody></table></div>'
    )
