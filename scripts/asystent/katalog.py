"""Wspólne metadane połączenia dla czatu i okna Streamlit."""

import re

WERSJA_MCP = "1.0.0"
TYTULY = {
    "wyszukaj_klasy": "Wyszukiwanie klas",
    "porownaj_klasy": "Porównanie wybranych klas",
    "sprawdz_progi": "Sprawdzanie wyników rekrutacji",
    "znajdz_szkoly": "Wyszukiwanie szkół",
    "analizuj_rekrutacje": "Analiza oferty szkół",
    "dopasuj_klasy": "Dopasowanie klas do liczby punktów",
}


def wersja_katalogu(wersja: str) -> str:
    """Wymaga stabilnego wydania X.Y.Z. Poprawki Z nie zmieniają katalogu."""
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:[.](?:0|[1-9][0-9]*)){2}", wersja):
        raise ValueError("Wersja MCP musi mieć format X.Y.Z")
    return wersja.rsplit(".", 1)[0]


WERSJA_KATALOGU = wersja_katalogu(WERSJA_MCP)


def katalog_mcp() -> dict[str, object]:
    """Podaje możliwości serwera bez zgadywania, co widzi lub włączył użytkownik."""
    return {
        "wersja": WERSJA_KATALOGU,
        "narzedzia": list(TYTULY),
        "kontrola": (
            "Nazwy bez prefiksów. ChatGPT: Plugins → Refresh. "
            "Claude: Connectors → sprawdź dostęp."
        ),
        "dopasuj_klasy": TYTULY["dopasuj_klasy"],
    }
