"""Scenariusze rozmowy rodzica z klientem MCP na migawkach obu roczników."""

import asyncio
import json
from urllib.parse import parse_qs, urlsplit

import pandas as pd
import pytest
from mcp import Client

from scripts.asystent.oferta import Filtry, filtruj, oferta
from scripts.asystent.serwer import (
    analizuj_rekrutacje,
    dopasuj_klasy,
    porownaj_klasy,
    serwer,
    sprawdz_progi,
    wyszukaj_klasy,
    znajdz_szkoly,
)
from scripts.asystent.statystyki import dopasowanie, miary
from scripts.data_processing.wyniki_2026 import BRAK_WYNIKU, OSOBNE_ZASADY, ZWYKLA_SKALA

MAT_BEZ_FIZ = Filtry(
    rozszerzenia=["matematyka"], bez_rozszerzen=["fizyka"], ranking_do=50
)


def _identyfikatory(wynik):
    return [k["id_klasy"] for s in wynik["szkoly"] for k in s["klasy"]]


@pytest.mark.parametrize(
    "rok, witkacy, dabrowski, zmichowska",
    [
        (2025, "vulcan:101", "vulcan:22", "vulcan:106"),
        (2026, "pzo:940", "pzo:829", "pzo:810"),
    ],
)
def test_szkola_po_numerze_skrocie_i_nazwisku(rok, witkacy, dabrowski, zmichowska):
    """W zapytaniu rodzica nie trzeba odmieniać patrona ani znać rzymskich cyfr."""
    for tekst, ident in [
        ("Witkacy", witkacy),
        ("LXIV LO", witkacy),
        ("64 LO", witkacy),
        ("64 LO Witkacy", witkacy),
        ("37 LO", dabrowski),
        ("LO nr 37", dabrowski),
        ("37 LO Dąbrowskiego", dabrowski),
        ("XXXVII LO im. Dąbrowskiego", dabrowski),
        ("XXXVII LO", dabrowski),
        ("Żmichowska", zmichowska),
        ("15 LO Żmichowska", zmichowska),
        ("XV LO", zmichowska),
    ]:
        trafienia = znajdz_szkoly(rok=rok, filtry=Filtry(szkola=tekst))
        assert [s["id_szkoly"] for s in trafienia["szkoly"]] == [ident]
        assert parse_qs(urlsplit(trafienia["mapa"]).query)["szkola"] == [ident]
    bledny = znajdz_szkoly(rok=rok, filtry=Filtry(szkola="37 LO Witkacy"))
    assert not bledny["szkoly"] and bledny["mapa"] is None
    for patron in ("Batory", "Hoffmanowa"):
        wynik = znajdz_szkoly(rok=rok, filtry=Filtry(szkola=patron))
        assert wynik["liczba_szkol"] == 1


def test_top_50_w_jednym_wywolaniu_i_lekki_tekst():
    """Przykład z czatu. Warunek dotyczy możliwości wyboru zgodnego zestawu."""

    async def rozmowa():
        async with Client(serwer) as klient:
            odpowiedz = await klient.call_tool(
                "wyszukaj_klasy",
                {
                    "filtry": MAT_BEZ_FIZ.model_dump(exclude_defaults=True),
                    "format": "compact",
                    "limit": 200,
                    "sortowanie": "ranking",
                },
            )
            assert not odpowiedz.is_error
            dane = odpowiedz.structured_content
            tekst = odpowiedz.content[0].text
            assert json.loads(tekst) == dane
            assert len(tekst.encode()) < 25000
            return dane

    dane = asyncio.run(rozmowa())
    assert dane["liczba_klas"] == len(set(_identyfikatory(dane))) == 135
    assert dane["liczba_szkol"] == len(dane["szkoly"]) == 36
    assert not dane["has_more"] and dane["next_offset"] is None
    ranking = [s["ranking"] for s in dane["szkoly"]]
    assert ranking == sorted(ranking) and max(ranking) <= 50
    assert all(s["rok_rankingu"] in {2025, 2026} for s in dane["szkoly"])
    assert "warszawskie" in dane["zakres_rankingu"]
    assert "54462" not in _identyfikatory(dane)
    witkacy = next(s for s in dane["szkoly"] if s["id_szkoly"] == "pzo:940")
    assert len(witkacy["klasy"]) == 6
    wybor = witkacy["wybor_rozszerzen"]
    assert (
        wybor["liczba_do_wyboru"] == 2 and len(wybor["rozszerzenia_opcjonalne"]) == 10
    )
    assert "chętnych" in wybor["uwaga"]
    assert witkacy["klasy"][0]["rozszerzenia_obowiazkowe"] == ["angielski"]
    assert parse_qs(urlsplit(dane["mapa"]).query) == {
        "rok": ["2026"],
        "szukaj": ["1"],
        "rozszerzenia": ["matematyka"],
        "bez_rozszerzen": ["fizyka"],
        "ranking_do": ["50"],
    }


@pytest.mark.parametrize("rok", [2025, 2026])
def test_strony_dotycza_klas_i_odtwarzaja_pelny_zbior(rok):
    """Przecięcie szkoły w środku nie pomija klas ani nie duplikuje ich identyfikatorów."""
    parametry = dict(rok=rok, sortowanie="ranking")
    pierwsza = wyszukaj_klasy(**parametry, limit=1)
    druga = wyszukaj_klasy(**parametry, limit=1, pomin=pierwsza["next_offset"])
    klasy = [strona["klasy"][0] for strona in (pierwsza, druga)]
    assert klasy[0]["ranking"] == 1
    assert klasy[0]["rok_rankingu"] == 2026
    assert isinstance(klasy[0]["rozszerzenia"], list)
    szkoly = znajdz_szkoly(**parametry, limit=1)
    assert szkoly["has_more"] and szkoly["next_offset"] == 1
    assert szkoly["szkoly"][0]["id_szkoly"] == klasy[0]["id_szkoly"]
    ids = []
    while True:
        wynik = wyszukaj_klasy(**parametry, limit=200, pomin=len(ids), format="compact")
        ids.extend(_identyfikatory(wynik))
        assert wynik["mapa"] == pierwsza["mapa"]
        if not wynik["has_more"]:
            assert wynik["next_offset"] is None
            break
        assert wynik["next_offset"] == len(ids)
    assert ids[:2] == [k["id_klasy"] for k in klasy]
    assert len(ids) == len(set(ids)) == pierwsza["liczba_klas"]
    assert set(ids) == set(oferta(rok)[0]["IdPorownania"])


def test_porownanie_i_progi_uzywaja_stalych_pol_takze_przy_braku():
    """To samo ID, skala i rocznik w obu narzędziach. Minimum szkoły pozostaje osobne."""
    wybor = ["54462", "54175"]
    porownanie = porownaj_klasy(wybor, format="compact")
    progi = sprawdz_progi(wybor, format="compact")
    assert progi["porownanie"] == porownanie["porownanie"]
    for p, k in zip(progi["klasy"], porownanie["klasy"], strict=True):
        assert all(k[key] == v for key, v in p.items())
        assert not any(" " in key for key in k)
        assert k["pierwszy_jezyk"][0]["jezyk"]
        assert isinstance(k["rozszerzenia"], list)
        assert "Dojazd" not in k
    brak, pelny = progi["klasy"]
    assert brak["minimum_klasy"] is brak["rok_progu"] is None
    assert brak["odniesienie_historyczne"]["poziom"] == "szkola"
    assert brak["rok_minimum_szkoly"] == 2025 and brak["minimum_szkoly"] == 160.95
    assert pelny["minimum_klasy"] == 175.5 and pelny["rok_progu"] == 2026
    assert pelny["maksimum_klasy"] is None and pelny["opis_maksimum"] == "Laureat"
    liczbowe = sprawdz_progi(["54468"], format="compact")["klasy"][0]
    assert isinstance(liczbowe["maksimum_klasy"], (int, float))
    assert liczbowe["opis_maksimum"] is None
    archiwum = oferta(2025)[0]
    ident = archiwum.loc[archiwum["threshold_year"].eq(2024), "IdPorownania"].item()
    starszy = sprawdz_progi([ident], rok=2025, format="compact")["klasy"][0]
    assert starszy["minimum_klasy"] is starszy["mediana_klasy"] is None
    assert starszy["odniesienie_historyczne"]["rok"] == 2024
    assert starszy["odniesienie_historyczne"]["poziom"] == "klasa"


def test_miary_uwzgledniaja_kazda_grupe_raz_oraz_jakosc_danych():
    """Nie zastępuj pustych minimów zerem, nie wliczaj innych skal do percentyli."""
    klasy = pd.DataFrame(
        {
            "MinimumRocznika": [100.0, 120, 160, 180, None, 230],
            "Zasady": [ZWYKLA_SKALA] * 4 + [BRAK_WYNIKU, OSOBNE_ZASADY],
            "source_school_id": ["a", "a", "a", "b", "b", "c"],
            "LiczbaMiejsc": [10, 10, "angielski", None, 0, 20],
        }
    )
    wynik = miary(klasy)
    assert wynik == {
        "liczba_klas": 6,
        "liczba_szkol": 3,
        "klasy_w_skali_0_200": 4,
        "liczba_miejsc": None,
        "klasy_bez_liczby_miejsc": 2,
        "znane_miejsca": 40,
        "minimum": 100,
        "percentyl_25": 115,
        "mediana": 140,
        "percentyl_75": 165,
        "maksimum": 180,
    }
    assert miary(klasy.tail(2))["mediana"] is None
    assert miary(klasy.iloc[:0])["minimum"] is None
    archiwum = analizuj_rekrutacje(rok=2025)
    assert archiwum["liczba_miejsc"] is None
    assert archiwum["klasy_bez_liczby_miejsc"] == 276
    assert archiwum["znane_miejsca"] == 18235


@pytest.mark.parametrize(
    "pole",
    [
        "szkola",
        "dzielnica",
        "rozszerzenia",
        "zestaw_rozszerzen",
        "przedzial_rankingowy",
    ],
)
def test_rozlaczne_grupy_sumowanie_i_strony(pole):
    """Wybór statystyk dotyczy grup. Liczebność próby jest zawsze widoczna."""
    parametry = dict(
        filtry=MAT_BEZ_FIZ,
        grupuj_po=pole,
        statystyki=["liczba_klas", "liczba_miejsc", "percentyl_25"],
    )
    poczatek = analizuj_rekrutacje(**parametry, limit=1)
    assert poczatek["has_more"] and poczatek["next_offset"] == 1
    koniec = analizuj_rekrutacje(**parametry, pomin=poczatek["next_offset"], limit=200)
    assert koniec["mapa"] == poczatek["mapa"]
    assert koniec["next_offset"] is None
    wpisy = poczatek["grupy"] + koniec["grupy"]
    assert len(wpisy) == koniec["liczba_grup"]
    assert sum(g["liczba_klas"] for g in wpisy) == 135
    assert sum(g["klasy_w_skali_0_200"] for g in wpisy) == 118
    assert sum(g["liczba_miejsc"] for g in wpisy) == poczatek["liczba_miejsc"]
    assert all("percentyl_25" in g and "mediana" not in g for g in wpisy)
    if pole == "szkola":
        assert len({g["id_szkoly"] for g in wpisy}) == 36


@pytest.mark.parametrize(
    "pole", ["rozszerzenie", "jezyk", "pierwszy_jezyk", "drugi_jezyk"]
)
def test_grupy_nakladajace_sie_licza_tylko_mozliwe_rozszerzenia(pole):
    """Przy dwóch wybranych rozszerzeniach z puli nie ma już miejsca na trzecie."""
    wynik = analizuj_rekrutacje(
        filtry=Filtry(
            szkola="pzo:940", rozszerzenia=["mat", "chem"], bez_rozszerzen=["fiz"]
        ),
        grupuj_po=pole,
    )
    grupy = {g["grupa"]: g["liczba_klas"] for g in wynik["grupy"]}
    assert "Nie sumuj" in wynik["uwaga_grupy"]
    assert all(n <= 6 for n in grupy.values())
    if pole == "rozszerzenie":
        assert grupy["matematyka"] == grupy["chemia"] == 6
        assert "fizyka" not in grupy and "biologia" not in grupy
    else:
        assert "angielski" in grupy
        assert grupy["angielski"] == (6 if pole == "jezyk" else 3)


def test_punkty_margines_znak_roznicy_i_braki():
    """Wartości graniczne należą do pasma. Remis porządkuje ranking."""
    dane = pd.DataFrame(
        {
            "MinimumRocznika": [170.0, 160, 165, 170.1, 159.9, None, 175],
            "Mediana2026": [174.0, 166, 168, None, 165, None, 180],
            "Zasady": [ZWYKLA_SKALA] * 5 + [BRAK_WYNIKU, OSOBNE_ZASADY],
            "IdPorownania": list("abcdefg"),
            "RankingPoz": [10, 5, 20, 3, 7, 8, 2],
        }
    )
    wynik = dopasowanie(dane, 165, 5)
    assert wynik["IdPorownania"].tolist() == list("cbade")
    assert wynik["pasmo"].tolist() == ["w_marginesie"] * 3 + ["ponizej", "powyzej"]
    assert wynik["roznica_minimum"].tolist() == [0, 5, -5, -5.1, 5.1]
    assert wynik["roznica_mediana"].iloc[1] == -1
    assert pd.isna(wynik["roznica_mediana"].iloc[3])
    assert "pasmo" not in dane


@pytest.mark.parametrize(
    "punkty,margines,pasmo,roznica",
    [
        (164.9500001, 0, "powyzej", 0.0000001),
        (164.95000000001, 0, "powyzej", 0.00000000001),
        (164.9499999, 0, "ponizej", -0.0000001),
        (165, 0.05, "w_marginesie", 0.05),
        (164.90, 0.05, "w_marginesie", -0.05),
    ],
)
def test_punkty_tuz_przy_granicy_pasma(punkty, margines, pasmo, roznica):
    """Granica należy do pasma, a bliska, lecz różna liczba pozostaje różna."""
    wynik = dopasuj_klasy(punkty, filtry=Filtry(szkola="37 LO"), margines=margines)
    grupa = next(k for k in wynik["klasy"] if k["id_klasy"] == "54468")
    assert grupa["pasmo"] == pasmo
    assert grupa["roznica_minimum"] == roznica


def test_remis_na_granicy_strony_uwzglednia_odleglosc_w_obie_strony():
    """164,85 i 165,15 są równie daleko od 165. Remis nie zmienia paginacji."""
    kryteria = dict(punkty=165, filtry=MAT_BEZ_FIZ, pasmo="w_marginesie")
    pierwsza = dopasuj_klasy(**kryteria, limit=3)
    druga = dopasuj_klasy(**kryteria, limit=3, pomin=pierwsza["next_offset"])
    assert pierwsza["remis_na_granicy"]
    assert pierwsza["remis"]["odleglosc_od_minimum"] == 0.15
    assert pierwsza["remis"]["liczba_grup"] == 4
    assert pierwsza["remis"]["na_kolejnych_stronach"] == 3
    assert {k["roznica_minimum"] for k in druga["klasy"]} == {0.15, -0.15}
    assert not druga["remis_na_granicy"] and "remis" not in druga
    assert (
        pierwsza["klasy"] + druga["klasy"]
        == dopasuj_klasy(**kryteria, limit=6)["klasy"]
    )
    assert not dopasuj_klasy(**kryteria, pomin=1000)["remis_na_granicy"]


def test_dopasuj_klasy_wynik_bez_danych_prywatnych_i_pusta_strona():
    """Na mapę idą wyłącznie ID. Liczebności i wyłączenia dotyczą pełnego wyniku."""
    wynik = dopasuj_klasy(165, filtry=MAT_BEZ_FIZ)
    assert wynik["liczba_klas"] == sum(wynik["liczebnosc_pasm"].values()) == 118
    assert wynik["liczebnosc_pasm"] == {"powyzej": 9, "w_marginesie": 46, "ponizej": 63}
    assert wynik["pominiete_inne_zasady"] == 17 and wynik["pominiete_bez_wyniku"] == 0
    assert wynik["klasy"][0]["roznica_minimum"] == 0.05
    assert wynik["klasy"][0]["roznica_mediana"] == -3.55
    assert wynik["next_offset"] == 10
    assert parse_qs(urlsplit(wynik["porownanie"]).query) == {
        "rok": ["2026"],
        "klasa": [k["id_klasy"] for k in wynik["klasy"][:5]],
    }
    blisko = dopasuj_klasy(165, filtry=MAT_BEZ_FIZ, pasmo="w_marginesie", limit=3)
    assert blisko["liczba_klas"] == 46 and blisko["liczba_porownywalnych_klas"] == 118
    assert blisko["liczebnosc_pasm"] == wynik["liczebnosc_pasm"]
    assert len(blisko["klasy"]) == 3 and blisko["next_offset"] == 3
    assert all(abs(k["roznica_minimum"]) <= 5 for k in blisko["klasy"])
    stare = dopasuj_klasy(170, rok=2025, margines=0)
    assert stare["pominiete_bez_wyniku"] == 271
    assert all(
        k["mediana_klasy"] is k["roznica_mediana"] is None for k in stare["klasy"]
    )
    assert stare["klasy"][0]["pasmo"] == "w_marginesie"
    brak = Filtry(szkola="tu nie ma szkoły")
    pusty = dopasuj_klasy(170, filtry=brak)
    assert pusty["porownanie"] is None and not pusty["klasy"] and not pusty["has_more"]
    assert not analizuj_rekrutacje(filtry=brak, grupuj_po="rozszerzenia")["grupy"]
    assert wyszukaj_klasy(filtry=brak, format="compact")["mapa"] is None


def test_link_przenosi_tylko_znane_wartosci_i_dziala_takze_przy_stronicowaniu():
    """Swobodne kryterium nazwy szkoły nie trafia do adresu wyników."""
    kryteria = Filtry(
        szkola="Zmichowskiej", dzielnica="Srodmiescie", rozszerzenia=["MAT"]
    )
    klasy = filtruj(2026, kryteria)
    assert len(klasy) > 1
    adres = wyszukaj_klasy(filtry=kryteria, limit=1, pomin=1)["mapa"]
    assert "Zmichowskiej" not in adres
    assert parse_qs(urlsplit(adres).query) == {
        "rok": ["2026"],
        "szukaj": ["1"],
        "szkola": ["pzo:810"],
        "dzielnica": ["Śródmieście"],
        "rozszerzenia": ["matematyka"],
    }
