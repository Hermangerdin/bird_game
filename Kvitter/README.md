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
   För ett separerat spår visas **Före separering** och **Efter separering**
   bredvid varandra.
4. **Rensa ljudet (valfritt).** Slå på de rensningssteg du vill använda, se
   nedan. Varje påslaget steg har en **Före**- och en **Efter**-spelare.
5. Dra över vågformen för att markera en sammanhängande del. Använd verktygsfältet
   för att zooma och panorera, eller ange exakta start- och sluttider.
6. Spela upp samma del av originalet och av ditt ljud bredvid varandra och spara
   som WAV. Sparmappen och filnamnet kan ändras.

**Normalisering sker en gång, när du sparar.** Den markerade delen ställs då
till målnivån (standard -20 LUFS) med toppar på högst -1 dBTP, och appen säger
till om originalet verkar klippt eller om topparna behövde begränsas kraftigt.
Före det ändras aldrig ljudstyrkan i själva ljudet. Alla spelare jämför i
stället med en nivåjusterad kopia, så att före och efter alltid låter lika
starka. Att normalisera tidigare vore onödigt: brusreduceringen bryr sig inte
om nivån, och den sparade delen måste ändå mätas om eftersom en kort del har
en annan ljudstyrka än hela inspelningen.

Originalinspelningen ändras inte. Waveform-editorn arbetar på det valda
ljudspåret, antingen originalinspelningen eller ett Bird-MixIT-spår. Markeringen
begränsas till den tid som finns i både originalet och det valda spåret.

## Rensa ljudet

Efter separeringen finns fem rensningssteg. Alla är avstängda från början.
Varje steg har en ⓘ-knapp med en förklaring, och **ⓘ Så gör du** överst
förklarar hela kedjan.

Stegen körs alltid i den här ordningen, och varje steg arbetar på resultatet
från stegen ovanför. Före-spelaren i ett steg är alltså efter-ljudet från
steget innan. Det rensade ljudet används sedan för normalisering, markering
och sparande.

1. **Fullbandsåteruppbyggnad.** Det valda Bird-MixIT-spåret används som filter
   på originalinspelningen. Ljudet får originalets samplingsfrekvens
   (till exempel 44,1 eller 48 kHz) och kanaler i stället för modellens
   22 kHz mono, och fågeln behåller sin naturliga klang.
2. **Högpassfilter.** Tar bort muller under en gränsfrekvens. Förslaget följer
   fågeln: 150–400 Hz för fåglar med låg röst, annars 600 Hz.
3. **Biodenoising (neuralt).** Earth Species Projects brusfilter för djurljud
   (MIT-licens). Kräver en engångsinstallation, se nedan.
4. **Spektral gating (noisereduce).** Sänker jämnt sus. Styrkan är hur stor del
   av bruset som tas bort.
5. **Blanda in originalet.** Lägger tillbaka lite av originalet under det
   rensade ljudet, till exempel -18 dB, så att artefakter döljs.

Fullbandsåteruppbyggnad och blandning fungerar bara med ett separerat spår,
inte när originalinspelningen är vald.

**Samma inställningar för alla ljud.** De val du gör gäller för alla spår och
alla ljud tills du ändrar dem, så en hel mapp kan rensas på samma sätt.
Klarmarkeringen sparar vilka steg som användes.

**Arbetssätt.** Slå på ett steg i taget, jämför före och efter och behåll det
bara om fågeln låter bättre. En bra start är fullband, högpass, gating
50–70 % och blandning -20 dB. Låter fågeln metallisk, tunn eller "bubblig",
sänk eller stäng av det senaste steget.

### Installera Biodenoising

Biodenoising behöver PyTorch och körs därför i en egen miljö, precis som
Bird-MixIT. Dubbelklicka en gång på `setup_denoise.bat` i Kvitter-mappen
(cirka 1 GB). Ladda sedan om sidan i appen. Första gången steget används
hämtas modellen (cirka 72 MB) och sparas i PyTorch-cachen. Modellen arbetar
med 16 kHz; över 8 kHz används samma dämpning som i modellens övre band, så
höga toner finns kvar.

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
- `.venv/`, `.venv-separation/`, `.venv-denoise/` och `.models/bird_mixit/`:
  skapas lokalt vid behov och ignoreras av Git.

## Kör tester

Öppna PowerShell i mappen och kör:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
