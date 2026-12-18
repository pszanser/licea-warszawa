# Czy da się wybrać matematykę bez fizyki?

W [ofercie na 2026/27](https://rekrutacje-warszawa.pzo.edu.pl/omikron-public/offer/search)
pole z rozszerzeniami czasem łączy wszystkie możliwości. W innych klasach
pomija przedmiot, który szkoła wymienia w opisie. Dlatego na mapie, w porównaniu
i przy pytaniu do asystenta rozdzielamy trzy sytuacje.

- **Stałe rozszerzenia** określają profil klasy, jeśli potwierdza je opis.
- **Do wyboru** oznacza, że istnieje dopuszczalny zestaw przedmiotów. Szkoła
  może uzależnić uruchomienie grupy od liczby chętnych.
- **Brak potwierdzenia** oznacza, że opieramy się na liście w ofercie. Brak
  fizyki w takim polu nie daje pewności, że uczeń nie będzie jej rozszerzał.
  Warto zapytać szkołę, co jest obowiązkowe, kiedy następuje wybór i czy
  wszystkie kombinacje mogą się odbyć.

## Przykład z mapy

[Matematyka bez fizyki w TOP 50 warszawskich liceów](https://licea-warszawa.streamlit.app/?rok=2026&szukaj=1&rozszerzenia=matematyka&bez_rozszerzen=fizyka&ranking_do=50)
daje **135 grup w 36 szkołach**. Grupy mogą różnić się tylko językiem.
Sześć grup pasuje dzięki możliwości wyboru w Witkacym. Jedna grupa to
klasa wstępna 0A, w której trzeba potwierdzić późniejszy profil.
Pozostałe 128 wynika z list przedmiotów w ofercie. Nie sprawdziliśmy
każdego z tych profili w regulaminie szkoły.

W zakładce **Wizualizacje** wybierz **Współwystępowanie rozszerzeń**.
Przy aktywnym filtrze matematyki w Witkacym zostaje miejsce na jeden przedmiot
z puli. Biologia i chemia są dostępne osobno, ale nie będą liczone jako para,
bo razem z matematyką wymagałyby wyboru trzech przedmiotów.

**Witkacy** pozwala wybrać dwa przedmioty z puli dziesięciu. Wariant
„matematyka i chemia bez fizyki” jest możliwy. Trzech przedmiotów z tej
puli równocześnie wybrać nie można. Język rozszerzony jest już określony
dla każdej z sześciu grup. Z kolei w **Dąbrowskim** w klasie C fizyka jest
częścią profilu, chociaż w polu rozszerzeń w PZO widnieje sama matematyka.
[Porównaj obie klasy](https://licea-warszawa.streamlit.app/?rok=2026&klasa=54175&klasa=54462).

![Witkacy i Dąbrowski. Porównanie wskazuje język i dwa przedmioty do wyboru w pierwszej grupie oraz stały zestaw z fizyką w drugiej.](obrazy/rozszerzenia-witkacy-dabrowski.png)

## Co potwierdziliśmy dla 2026/27

Podstawą jest oferta PZO pobrana 30 kwietnia 2026 r., w tym szczegółowe
opisy oddziałów. Poniżej podajemy dodatkowe źródła sprawdzone 18 grudnia
2026 r. oraz identyfikatory grup PZO z tej konkretnej oferty.

| Szkoła i grupa | Ustalenie | Źródło |
|---|---|---|
| LXIV LO Witkacego, 1A–1F (`54175`, `54178`, `54181`, `54182`, `54183`, `54185`) | Jeden ustalony język rozszerzony i dwa przedmioty do wyboru. Uczeń wybiera je przed III trymestrem klasy II. Zajęcia ruszają przy odpowiedniej liczbie chętnych. | Opisy sześciu grup PZO i [plan naboru szkoły na 2026/27](https://liceum64.pl/rekrutacja-2020/). Rok 2020 widnieje w adresie strony, a jej treść dotyczy naboru 2026/27. |
| XLVI LO Czarnieckiego, 1B, 1BM, 1C, 1F (`53614`, `53615`, `53618`, `53622`) | Dwa stałe przedmioty i jeden język z pięciu. | [Regulamin szkoły, s. 4](https://lo46targowek.eduwarszawa.pl/brepo/panel_repo/2026/04/15/zupi4j/regulamin-rekrutacja-nabor-2026-27-3.pdf#page=4) |
| XXXVII LO Dąbrowskiego, C (`54462`) | Matematyka i fizyka. Pole PZO pomija fizykę. | Opis PZO i [regulamin szkoły, s. 2](https://dabrowski37lo.edu.pl/wp-content/uploads/2026/04/Regulamin-postepowania-rekrutacyjnego-na-rok-szkolny-2026-27-1.pdf#page=2) |
| XV LO Żmichowskiej, F (`54279`) | Matematyka, fizyka i angielski. Pole PZO pomija matematykę. | [Karta profilu F](https://zmichowska.pl/a/rekrutacja?eqa=dGV4dD10ZXh0L3RleHQyNiZzdWJwYWdlPTEmc2tnZHllYXI9MjAyNg%3D%3D) i poz. 928 raportu miasta |
| I LO Limanowskiego, 1h (`54620`) | Matematyka, geografia i WOS. Pole PZO podaje niemiecki. Wariant drugiego języka warto potwierdzić w szkole. | Opis PZO i poz. 981 [raportu miasta](https://edukacja.um.warszawa.pl/-/minimalna-liczba-punktow-1) |
| XLIX LO Goethego, 1E (`54226`) | Cztery przedmioty w profilu dwujęzycznym. Sama długość listy nie oznacza wyboru. | [Opis klasy dwujęzycznej](https://lo49.edu.pl/klasa-dwujezyczna/) |
| XVI LO Sempołowskiej, 0A (`53772`) | Klasa wstępna. Nie potwierdzamy możliwości jednoczesnej realizacji całej listy z PZO. | [Zasady rekrutacji szkoły](https://www.sempolowska.eu/index.php/ct-menu1-item17/zasady-rekrutacji) |

## Dlaczego przy niektórych profilach brakuje punktów?

Rozbieżność między źródłami sygnalizujemy na karcie klasy i w porównaniu.
W Dąbrowskim, Żmichowskiej i Limanowskim pozostawiamy oryginalną nazwę
grupy PZO i **nie przypisujemy** do niej minimum na podstawie litery klasy.
Trzy osobne wiersze z lipca można sprawdzić w **Wynikach miasta**.
[Opis dopasowania 963 grup i trzech rozbieżności](rekrutacja-2026.md).

[Reguły wyboru](../scripts/data_processing/profile_klas.py) działają przy
odczycie konkretnego roku, szkoły i grupy. Dla skorygowanych profili
sprawdzają też zawartość pola PZO. Nie zmieniają skoroszytu, historycznych
progów ani oferty 2025. Wraz z kolejnym naborem trzeba ponownie sprawdzić zasady.
