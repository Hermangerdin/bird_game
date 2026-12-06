# Kvitter app

One shared project that builds both the Android and the iPhone app, made with
[Expo](https://expo.dev) (React Native + TypeScript).

This is a **starter scaffold**: the screens, menu, scanner and player are wired
up, but the look is a neutral placeholder and the sound website isn't chosen yet.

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
| `src/lib/qr.ts` | Reads a QR code into a card id (old printed cards still work) |
| `src/lib/sounds.ts` | **Placeholder** sound address: change `SOUND_BASE_URL` |
| `src/lib/theme.ts` | Colours and sizes: swap in the style you choose |
| `src/data/cards.ts` | Which card ids exist (from `../soundMap.js`) |
| `src/data/credits.ts` | Licences and credits (from `kvitter/licences.csv`) |

## Useful commands

```
npm run typecheck   # check the TypeScript
npm test            # test the QR reading
```

## Building real apps

When you want installable apps, use EAS Build (`npx eas-cli@latest build`).
It builds the iPhone app in the cloud, so no Mac is needed. Publishing needs an
Apple Developer account and a Google Play developer account. Before that,
change `bundleIdentifier` / `package` in `app.json` from `com.example.kvitter`
to your own.

Note: the folder is called `kvitter-app` because `Kvitter/` (the sound
clean-up tool) already exists, and Windows treats the two names as the same.
