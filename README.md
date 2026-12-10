# Muzică pe CD

Aplicație Windows foarte simplă, în limba română. Descarcă melodii de pe YouTube ca MP3, le cântă și le scrie pe CD.
E făcută pentru oameni care nu se descurcă bine cu calculatorul: totul se face din câteva butoane mari, fără site-uri dubioase de descărcat muzică.

![Fereastra principală](docs/main.png)

## Ce face

- **Descărcare:** lipești linkul de YouTube, alegi folderul și apeși „Descarcă melodia”. Melodia se salvează ca MP3 în `Muzică\Melodii descărcate`.
- **Player:** foldere (ex. „Colinde”, „Cântări de Cina Domnului”) plus „Toate melodiile”, cu Play/Pauză, Înainte/Înapoi, Amestecă, Repetă toate și Repetă o melodie. Are și o iconiță separată, „Melodiile mele”.
- **Scriere pe CD:**
  - *CD normal* (audio), merge în orice CD player, ~80 de minute;
  - *CD cu MP3*, încap 100+ melodii.

  Poți alege un singur folder, de exemplu un CD numai cu colinde.
- **Se actualizează singură:** la fiecare pornire actualizează `yt-dlp`, ca descărcarea să meargă și după ce YouTube se schimbă.

![Scrie pe CD](docs/burn.png)

## Cum se folosește

Vezi [docs/ghid-utilizare.txt](docs/ghid-utilizare.txt).

## Construire (pentru dezvoltator)

Ai nevoie de Windows și Python 3.12+.

```powershell
.\build.ps1
```

Scriptul:
1. instalează `pyinstaller` și `comtypes`;
2. descarcă în `bin\` programele ajutătoare, din sursele lor oficiale:
   - [yt-dlp](https://github.com/yt-dlp/yt-dlp)
   - [FFmpeg](https://github.com/BtbN/FFmpeg-Builds)
   - [Deno](https://github.com/denoland/deno)
3. construiește aplicația în `dist\Muzica pe CD\`.

Pentru utilizator se copiază tot folderul `dist\Muzica pe CD`. La prima pornire, programul pune singur pe Desktop iconițele „Muzică pe CD” și „Melodiile mele”.

Pornire din cod, după ce `bin\` e populat:

```powershell
python muzica.py            # aplicația de descărcare / CD
python muzica.py --player   # doar player-ul
```

## Structură

| Fișier | Rol |
|---|---|
| `muzica.py` | ferestrele principale, descărcarea, fereastra de scris CD |
| `player.py` | player-ul (foldere, listă, butoane, redare prin Windows MCI) |
| `songs.py` | melodiile de pe disc: foldere, mutare, durate |
| `cd_burner.py` | scrierea CD-urilor prin Windows (IMAPI2), fără programe în plus |
| `ui.py` | culori, fonturi, butoane comune |
| `make_icons.py` | desenează iconițele (`icons\`) fără biblioteci externe |

## Limitări cunoscute

- Scrierea pe CD nu a fost încă testată pe o unitate CD reală.
- După Pauză, unele melodii pot sări câteva secunde înainte. Cauza probabilă: MP3-urile cu bitrate variabil și motorul de redare MCI din Windows. Reparația e în lucru.
- Respectați condițiile YouTube: descărcați doar pentru uz personal.

Autor: David Costinescu
