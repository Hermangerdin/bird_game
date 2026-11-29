# Kvitter

Fristående Windows-mapp för att separera fågelljud med Bird-MixIT, hitta rätt
fågel i spåren, rensa bort bakgrundsljud och klippa ihop minst 10 sekunder av
fågeln med samma ljudstyrka som alla andra ljud.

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
   du hämta Bird-MixIT-modellen. Spåren sparas och återanvänds nästa gång samma
   fil öppnas.
3. **Hitta fågeln i spåren.** Artmodellen lyssnar efter fågeln i vart och ett av
   de fyra spåren och sorterar dem: tydligast målfågel och minst av andra fåglar
   samtidigt kommer först och väljs automatiskt. Fågeln läses från filnamnet;
   annars skriver du det latinska namnet. Första gången hämtar du artmodellen
   med **Hämta artmodellen**. Utan artmodellen väljer du spår själv.
4. **Rensa bort bakgrundsljud.** Ett högpassfilter tar bort lågt muller (vind,
   trafik). Gränsen föreslås efter fågeln: lägre för fåglar med låg röst som
   uggla, svan och duva. Brusreduceringen dämpar jämnt brus och mäter bruset där
   ingen fågel hörs. Lyssna på spåret före och efter rensningen; båda spelas med
   samma ljudstyrka.
5. **Automatiskt klipp.** Appen väljer de delar där fågeln hörs tydligast, helst
   utan andra fåglar, tills klippet är minst 10 sekunder (högst 20). Skarvarna
   läggs i pauser mellan fraserna och får mjuka övergångar.
6. **Eget klipp.** Dra över vågformen för att markera en del och välj
   **Lägg till markerad del**. Lägg till fler delar, ändra ordningen med ↑ och ↓
   eller ta bort med ✕. **Börja från det automatiska klippet** kopierar de
   automatiska delarna så att du kan justera dem. På vågformen visas dina delar
   i orange och de automatiska i blått. Utan tillagda delar är ditt klipp den
   markerade delen.
7. **Jämför och spara.** Det automatiska klippet och ditt klipp spelas bredvid
   varandra med samma rensning och samma ljudstyrka. Välj att spara det
   automatiska, ditt eget eller båda. Ljuden normaliseras till målnivån när de
   sparas.

**Kvalitetskontroll.** Efter rensningen jämför artmodellen hur tydligt den hör
fågeln före och efter. Blir fågeln klart svårare att höra (mer än 20 % sämre)
används ljudet utan rensning, och appen säger till.

Originalinspelningen ändras aldrig.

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
**Ta bort klarmarkering**. Att normalisera hela mappen eller göra automatiska
klipp för hela mappen markerar aldrig något som klart.

Under **Automatiska klipp för hela mappen** separeras, rensas och klipps alla
ljud som inte är klara, med samma inställningar som det automatiska klippet.
Klippen sparas som `…_auto.wav` i `out` tillsammans med:

- `auto_review.csv`: granskningslista med valt spår, modellens säkerhet,
  längd, ljudstyrka och status. **Kontrollera** betyder till exempel att
  klippet är kortare än 10 sekunder, att modellen är osäker, att andra fåglar
  hörs i spåret eller att rensningen togs bort.
- `auto_credits.csv`: som `credits.csv`, med ändringarna för klippen.

Lyssna sedan igenom ljuden ett i taget och spara de du godkänner med
klarmarkering.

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

## Artmodellen (Perch v2)

Kvitter använder Googles fågelmodell
[Perch v2](https://www.kaggle.com/models/google/bird-vocalization-classifier)
under Apache-2.0-licensen, som tillåter kommersiellt bruk. Appen använder en
ONNX-version av modellens västpalearktiska del (alla europeiska fåglar, cirka
90 MB) från
[tphakala/Perch-v2-Models](https://huggingface.co/tphakala/Perch-v2-Models).
Den hämtas bara när du väljer **Hämta artmodellen**, kontrolleras med SHA-256
och sparas i `.models/perch_v2/`. Modellen lyssnar på 5 sekunder i taget och
kör på vanlig processor.

BirdNET används inte eftersom dess modellvikter har en icke-kommersiell licens
(CC BY-NC-SA 4.0).

## Filer och resultat

- `XC1047941 - nötskrika - Garrulus glandarius.wav`: medföljande testinspelning.
- `output/bird_mixit/`: separerade modellspår.
- `.venv/`, `.venv-separation/`, `.models/bird_mixit/` och `.models/perch_v2/`:
  skapas lokalt vid behov och ignoreras av Git.

## Kör tester

Öppna PowerShell i mappen och kör:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
