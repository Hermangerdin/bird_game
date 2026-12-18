import type { Bird, BirdResult, BirdSource } from "./birdTypes";

export type { Bird, BirdList, BirdResult, BirdSource } from "./birdTypes";
export { changedSounds, listSource } from "./birdTypes";

// Bird data comes from the Birdster server (a Cloudflare Worker, repo
// birdster-audio-server). The app asks BIRD_API_URL about one card code and
// gets one Bird as JSON (404 = unknown card). The code is the bird's Latin
// name in base64; the server decodes it and returns the info and a sound URL.
export const BIRD_API_URL = "https://birdster-audio-server.damp-bar-f4e4.workers.dev/kort/";

export const serverLookupSource: BirdSource = {
  async lookup(code, lang): Promise<BirdResult> {
    try {
      const res = await fetch(`${BIRD_API_URL}${encodeURIComponent(code)}?lang=${lang}`);
      if (res.status === 404) return { ok: false, reason: "unknown" };
      if (!res.ok) return { ok: false, reason: "offline" };
      return { ok: true, bird: await res.json() };
    } catch {
      return { ok: false, reason: "offline" };
    }
  },
};

// The one place that decides where bird data comes from. When the server
// offers a whole bird list, fetch and keep it, then switch this to
// listSource(theList). No screen needs to change.
export const activeSource: BirdSource = serverLookupSource;

// A demo card that works without a server, for testing. Its sound is a
// made-up chirp built into the app, so there is no licence to worry about.
// Scan a QR code with the text kvitter://kort/demo, or use the demo link on
// the scanner in development builds.
export const DEMO_CODE = "demo";

export function demoBird(t: (key: string) => string): Bird {
  return {
    code: DEMO_CODE,
    name: t("demo.name"),
    latin: t("demo.latin"),
    wingspan: t("demo.wingspan"),
    soundUrl: "",
    soundAsset: require("../../assets/demo/demo-sang.mp3"),
    soundVersion: 1,
  };
}

export function fetchBird(code: string, t: (key: string) => string, lang: string): Promise<BirdResult> {
  if (code === DEMO_CODE) return Promise.resolve({ ok: true, bird: demoBird(t) });
  return activeSource.lookup(code, lang === "en" ? "en" : "sv");
}
