"""Instrukcje podłączenia własnego czatu do publicznej oferty szkół."""

import streamlit as st

from scripts.asystent.katalog import TYTULY, WERSJA_MCP
from scripts.asystent.porownanie import ADRES_APLIKACJI

# Publiczny adres Community Cloud jest inny niż lokalna trasa /mcp.
ADRES_MCP = f"{ADRES_APLIKACJI}~/+/mcp"
INSTRUKCJA_AGENTA = (
    "https://raw.githubusercontent.com/pszanser/licea-warszawa/main/docs/polacz-ai.md"
)


def _zamknij_instrukcje() -> None:
    """Kończy przywracanie okna po odświeżeniu mapy."""
    st.session_state.pop("polaczenie_ai_otwarte", None)


def przycisk_polaczenia(rok: int) -> None:
    """Udostępnia instrukcję również osobom bez wybranych klas."""
    if st.button("Połącz ze swoim AI", icon=":material/extension:", key="polacz_ai"):
        st.session_state["polaczenie_ai_otwarte"] = True
    if st.session_state.get("polaczenie_ai_otwarte"):
        _pokaz_instrukcje(rok)


@st.dialog("Połącz ze swoim AI", width="medium", on_dismiss=_zamknij_instrukcje)
def _pokaz_instrukcje(rok: int) -> None:
    """Pokazuje kroki dla wybranego czatu i próbę bez prywatnych danych sesji."""
    st.write("Twój czat może znaleźć klasy, porównać progi i otworzyć wyniki na mapie.")
    with st.container(key="polaczenie_ai"):
        chatgpt, claude, agent = st.tabs(["ChatGPT", "Claude", "Agent lokalny"])
        with chatgpt:
            st.markdown(
                "1. W przeglądarce otwórz [Plugins w ChatGPT](https://chatgpt.com/plugins) "
                "i wybierz **+ → Add custom MCP server**.\n"
                "2. Wpisz nazwę **Licea Warszawa**. W **Connection → Server URL** wklej adres."
            )
            with st.container(key="adres_mcp_chatgpt"):
                st.code(ADRES_MCP, language=None, wrap_lines=True)
            st.markdown(
                "3. Wybierz **No authentication**. Przeczytaj ostrzeżenie. Jeśli ufasz "
                "serwerowi, potwierdź i wybierz **Create as a plugin**.\n"
                "4. Sprawdź listę funkcji tylko do odczytu i zainstaluj wtyczkę przyciskiem **+**. "
                "W nowej rozmowie wpisz **@** i wybierz **Licea Warszawa**."
            )
            st.caption(
                "W aplikacji na komputerze sprawdź listę pod **@**. Jeśli wtyczki "
                "tam nie ma lub Twój plan nie pozwala dodać serwera, użyj **Porównaj → Zapytaj AI**."
            )
        with claude:
            st.markdown(
                "1. W [Claude](https://claude.ai/customize/connectors) lub Claude Desktop "
                "otwórz **Connectors → + Add → Add custom connector**.\n"
                "2. Wklej cały adres i wybierz **Continue**."
            )
            with st.container(key="adres_mcp_claude"):
                st.code(ADRES_MCP, language=None, wrap_lines=True)
            st.markdown(
                "3. Sprawdź nazwę połączenia. W **Sign-in method** wybierz "
                "**No sign-in** i kliknij **Add**.\n"
                "4. W nowej rozmowie wybierz **+ → Connectors** i włącz dodane połączenie."
            )
        with agent:
            st.write(
                "Jeśli używasz Claude Code lub innego agenta na komputerze, "
                "skopiuj do niego całe polecenie wraz z linkiem."
            )
            st.code(
                "Pomóż mi połączyć się z Licea Warszawa. Przed zmianą ustawień "
                "zapytaj mnie o zgodę. Skorzystaj z instrukcji i sprawdź połączenie.\n"
                f"{INSTRUKCJA_AGENTA}",
                language=None,
                wrap_lines=True,
            )
            st.caption(
                "W Claude Code możesz sprawdzić stan połączenia poleceniem /mcp."
            )

        st.markdown(f"**Zacznij rozmowę · oferta {rok}**")
        st.code(
            f"Użyj Licea Warszawa. Pomóż mi wybrać liceum na podstawie oferty z {rok} r. "
            "Nie wiem, od czego zacząć.",
            language=None,
            wrap_lines=True,
        )
        st.caption(
            "Na początek wystarczą ulubione przedmioty lub dzielnica. "
            "Nie musisz jeszcze znać liczby punktów."
        )
        with st.expander("Kiedy odświeżyć połączenie?"):
            st.write(
                "Po aktualizacji danych wystarczy poprosić czat, żeby ponownie sprawdził ofertę. "
                "Jeśli brakuje dopasowania klas do punktów, wklej do czatu poniższe pytanie."
            )
            st.markdown(
                "- **ChatGPT** · Otwórz [Plugins](https://chatgpt.com/plugins) → "
                "Licea Warszawa → **Refresh** i zacznij nową rozmowę.\n"
                "- **Claude** · W [Connectors](https://claude.ai/customize/connectors) "
                "sprawdź, czy połączenie i potrzebna funkcja są włączone. W razie potrzeby "
                "połącz się ponownie."
            )
            st.code(
                f"Sprawdź moje połączenie z Licea Warszawa. Użyj wyszukaj_klasy dla roku {rok} z limitem 1. Porównaj katalog_mcp "
                "z narzędziami Licea Warszawa dostępnymi w tym czacie i wersją w ich opisach. "
                "Jeśli brakuje funkcji, pomóż mi sprawdzić, czy jest włączona. "
                "Jeśli potwierdzisz starszą wersję katalogu, poprowadź mnie krok po kroku. Nie zgaduj, gdy nie widzisz listy lub wersji.",
                language=None,
                wrap_lines=True,
            )
            st.caption(
                f"Wersja serwera MCP {WERSJA_MCP} · Liczba narzędzi: {len(TYTULY)}"
            )
        with st.expander("Jak zawęzić wybór w tej samej rozmowie?"):
            st.write("Dopisz swoje wymagania. Możesz zmienić te przykłady.")
            st.code(
                f"Znajdź w ofercie {rok} klasy z rozszerzoną matematyką bez fizyki "
                "w TOP 50 warszawskich liceów. Oddziel opcje do wyboru od stałych "
                "profili. Zaznacz, co warto potwierdzić w szkole. Podaj link do mapy.",
                language=None,
                wrap_lines=True,
            )
            st.code(
                f"Zachowaj te kryteria. Dla przykładowych 165 pkt pokaż klasy z {rok} r., "
                "w których minimum różniło się o najwyżej 5 pkt. Ile jest takich grup? "
                "Pomiń inne skale punktowe. Daj link do porównania trzech najbliższych wyników.",
                language=None,
                wrap_lines=True,
            )
        with st.expander("Sprawdź połączenie na przykładzie z WOS-em"):
            st.code(
                f"Użyj Licea Warszawa. Ile klas z rozszerzonym WOS-em w {rok} r. "
                "miało minimum do 170 pkt w skali 0–200? Podaj liczbę szkół, "
                "źródło, datę i link do porównania trzech przykładów.",
                language=None,
                wrap_lines=True,
            )
            st.caption(
                "Wklej pytanie w nowej rozmowie. Sprawdź, czy czat użył Licea Warszawa "
                f"i czy link otwiera trzy klasy z {rok} r."
            )
    st.markdown(
        "**Bez konfiguracji** · W zakładce **Porównaj** wybierz od 1 do 5 klas. "
        "Otwórz **Zapytaj AI** i wklej gotowe pytanie do dowolnego czatu."
    )
    st.caption(
        "Czat nie widzi Twoich filtrów ani punktu na mapie. Pomiń nazwisko, adres "
        "i dokumenty dziecka. Próg klasy nie gwarantuje przyjęcia."
    )
