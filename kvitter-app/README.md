# Kvitter app

One shared project that builds both the Android and the iPhone app, made with
[Expo](https://expo.dev) (React Native + TypeScript).

Two looks, picked under Inställningar > Utseende and set in `src/lib/theme.ts`:

- **Fältdagbok** (default): the printed cards' style. Light beige paper, dark
  brown ink, Cormorant Garamond with "Kvitter" handwritten in Caveat, and soft
  blue and green watercolour blooms. The fonts in `assets/fonts/` are the same
  files as in `birdster_cards/fonts/`.
- **Nattsång**: night indigo, coral buttons, Outfit font. Bird info and sounds come from the Birdster server
(`birdster-audio-server`, a Cloudflare Worker). There is also a **demo card**
with a made-up sound: on the Skanna screen tap "Inget kort? Prova demoljudet",
or scan a QR code containing `kvitter://kort/demo`.

## Try it on your phone (Windows is fine)

1. Install [Node.js LTS](https://nodejs.org) and [VS Code](https://code.visualstudio.com).
2. Install the free **Expo Go** app on your phone (App Store / Google Play).
3. In a terminal:

   ```
   cd kvitter-app
   npm install
   npx expo start
   ```

4. Scan the QR code that appears with Expo Go (Android) or the Camera app (iPhone).
   Your phone and computer need to be on the same Wi-Fi.

## Where things are

| File | What it does |
| --- | --- |
| `src/app/_layout.tsx` | Hamburger menu (Hem, Skanna, Om Kvitter) |
| `src/app/index.tsx` | Hem: "Kvitter" and the Skanna button |
| `src/app/skanna.tsx` | QR scanner |
| `src/app/spela/[id].tsx` | Player: loops the sound, (i) credits, hidden info, "Skanna nytt kort" |
| `src/app/om.tsx` | About page |
| `src/app/installningar.tsx` | Settings: look, language, play time, offline |
| `src/i18n/sv.ts`, `en.ts` | Every text in Swedish and English |
| `src/lib/settings.tsx` | Saves the settings on the phone |
| `src/lib/qr.ts` | Reads a card's QR code: the Latin name in base64 (`VGV0cmFvIHVyb2dhbGx1cw==` = Tetrao urogallus) |
| `src/lib/sounds.ts` | Adds the sound version to the sound address from the server |
| `src/lib/theme.ts` | Both looks (Fältdagbok, Nattsång): colours, fonts and sizes, plus `useTheme()` and `makeStyles()` |
| `src/lib/birds.ts` | Asks the Birdster server about a card code (`BIRD_API_URL`) |
| `src/lib/birdTypes.ts` | The bird data model and a ready-made bird-list source, not used yet |
| `src/data/credits.ts` | Licences and credits (from `kvitter/licences.csv`) |

## Useful commands

```
npm run typecheck   # check the TypeScript
npm test            # test QR reading and the bird-list source
```

## Building real apps

When you want installable apps, use EAS Build (`npx eas-cli@latest build`).
It builds the iPhone app in the cloud, so no Mac is needed. Publishing needs an
Apple Developer account and a Google Play developer account. Before that,
change `bundleIdentifier` / `package` in `app.json` from `com.example.kvitter`
to your own.

Note: the folder is called `kvitter-app` because `Kvitter/` (the sound
clean-up tool) already exists, and Windows treats the two names as the same.

The app doesn't use the old web player, `sounds/`, `soundMap.js`, `herman_testing/` or
`python_scripts/`. See `../REPO_INVENTORY.md`.

## Web preview

`npx expo start --web` opens the app in a browser, handy for a quick look.
The camera and sound behave a little differently there than on a phone.
