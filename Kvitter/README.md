# Kvitter

Fristående Windows-mapp för att separera fågelljud med Bird-MixIT och redigera
ett sammanhängande ljudurval.

## Krav

- Windows 10 eller 11.
- Python 3.10 installerat, inklusive Python Launcher (`py`).
- Internetanslutning första gången programmet startas för att installera Python-paketen.

## Starta programmet

Dubbelklicka på `start.bat` i projektroten. Skriptet förbereder både appens
Python-miljö och Bird-MixIT-miljön och startar sedan tjänsten på
`http://127.0.0.1:8501`. Första gången behöver internetanslutning för att
installera paketen.

Låt konsolfönstret vara öppet medan programmet används. Stäng fönstret för att
avsluta servern. Nästa start använder samma miljö och går snabbare.

## Arbetsflöde

1. Välj medföljande testinspelning, ladda upp en egen ljudfil eller välj
   **Välj från mapp** och klistra in sökvägen till en mapp med ljudfiler.
2. Spela upp originalet och kör **Separera inspelningen**. Första gången behöver
   du hämta Bird-MixIT-modellen.
3. Välj originalinspelningen eller ett av de fyra uppskattade modellspåren.
4. Välj **Normalisera** för att ställa den upplevda ljudstyrkan till målnivån
   (standard -20 LUFS) och begränsa topparna till -1 dBTP. Appen varnar om
   originalet verkar klippt eller om topparna behövde begränsas kraftigt.
5. Dra över vågformen för att markera en sammanhängande del. Använd verktygsfältet
   för att zooma och panorera, eller ange exakta start- och sluttider.
6. Spela upp originalet och det valda modellspåret bredvid varandra. Båda
   förhandsvisningarna använder samma tidsgränser. Spara det redigerade ljudet
   som WAV. Den markerade delen normaliseras till målnivån när den sparas, så att
   alla sparade ljud låter lika starka. Sparmappen och filnamnet kan ändras.

Originalinspelningen ändras inte. Waveform-editorn arbetar på det valda
ljudspåret, antingen originalinspelningen eller ett Bird-MixIT-spår. Markeringen
begränsas till den tid som finns i både originalet och det valda spåret.

## Samma ljudstyrka för alla ljud

Toppnormalisering ger inte samma upplevda ljudstyrka, eftersom fågelläten har
korta, starka toppar. Kvitter mäter därför ljudstyrkan i LUFS (ITU-R BS.1770),
förstärker eller sänker ljudet till målnivån och begränsar sedan topparna
mjukt till högst -1 dBTP. Begränsningen är som mest 6 dB; ett mycket toppigt
ljud blir hellre något tystare än sönderpressat och markeras då i rapporten.
Målnivån ändras i sidopanelen.

## Mappläge

Med **Välj från mapp** visas mappen som ett träd i sidopanelen: mappnamnet
överst, alla ljudfiler direkt i mappen under det och sist undermappen `out`
med de ljud som sparats där. Filnamn som `XC705883 - knölsvan - Cygnus olor.mp3`
ger XC-nummer, svenskt namn och latinskt namn; tillägg som `(1)` ignoreras.
Andra filnamn fungerar också.

Filerna i den valda mappen ändras aldrig. Allt som sparas i mappläge hamnar i
undermappen `out`, och appen vägrar spara någon annanstans.

**Klara ljud.** När du sparar det markerade ljudet kan du kryssa i
**Markera … som klar**. Då får ljudfilen en grön bock (✅) i trädet. Det sparas
i `out/kvitter_status.json` tillsammans med en kontrollsumma (SHA-256) av
originalfilen och namnet på den sparade filen. Nästa gång samma mapp öppnas
visas bockarna igen. En bock försvinner om originalfilen byts ut eller om den
sparade filen tas bort från `out`. Klarmarkeringen kan tas bort med
**Ta bort klarmarkering**. Att normalisera hela mappen markerar aldrig något
som klart.

Under **Normalisera hela mappen** sparas alla filer som WAV med samma
ljudstyrka i `out`. Där skrivs också:

- `loudness_report.csv`: ljudstyrka och toppnivå före och efter, förstärkning,
  begränsning och status. Status **Kontrollera** betyder att ljudet är kortare
  än 10 sekunder, verkar klippt, behövde kraftig begränsning eller inte når
  målnivån.
- `credits.csv`: en rad per ljud med fågel, XC-nummer, länk, inspelare, licens och
  vilka ändringar som gjorts. Inspelare och licens läses från en fil
  `licences.csv` i ljudmappen med kolumnerna `xc`, `recordist` och `licence`
  (komma eller semikolon). Saknas uppgifterna står det **OKÄND, kontrollera**.

Kontrollera licensen på varje inspelnings sida på xeno-canto. Inspelningar med
NC (icke-kommersiell) får inte användas i en app som säljs eller har reklam, och
ND (inga bearbetningar) får inte redigeras alls.

## Bird-MixIT-separering

Separeringen kör i en separat Python-miljö för att hålla TensorFlow:s
versionskrav åtskilda från Streamlit-appen.

1. Starta appen med `start.bat` i projektroten och välj testinspelning eller
   ladda upp ett ljud.
2. Välj **Hämta Bird-MixIT-modellen**. Appen hämtar de officiella vikterna
   (cirka 108 MiB), kontrollerar dem och sparar dem i
   `.models/bird_mixit/output_sources4/`.
3. Välj **Separera inspelningen**. Separeringen kan ta en stund på CPU.

Modellvikterna ingår inte i projektmappen och ignoreras av Git via `.gitignore`.
Du behöver bara ladda ner dem en gång per projektkopia.

Bird-MixIT-modellen använder mono och 22,05 kHz. De fyra spåren är uppskattningar,
inte säkert ett spår per fågel. En källa kan innehålla flera fåglar,
bakgrundsljud eller artefakter.

Modellen och vikterna tillhandahålls av
[Google Research Sound Separation](https://github.com/google-research/sound-separation/tree/master/models/bird_mixit)
under Apache-2.0-licensen. Modellen hämtas inte med programfilerna.

## Filer och resultat

- `XC1047941 - nötskrika - Garrulus glandarius.wav`: medföljande testinspelning.
- `output/bird_mixit/`: separerade modellspår.
- `.venv/`, `.venv-separation/` och `.models/bird_mixit/`: skapas lokalt vid behov
  och ignoreras av Git.

## Kör tester

Öppna PowerShell i mappen och kör:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
