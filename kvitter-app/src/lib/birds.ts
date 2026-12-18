import { birdUrl, formatWingspan, getBirdInfo, type Lang } from "./api";

// What the player needs to know about the bird behind one card.
export type Bird = {
  code: string; // the card's QR code: the Latin name in URL-safe base64
  name: string; // in the app's current language
  latin: string;
  wingspan: string; // ready to show, e.g. "19 cm (17,5–20 cm)"
  soundUrl: string; // streamed and looped, never saved on the phone
  soundAsset?: number; // a sound built into the app (only the demo card)
};

export type BirdResult = { ok: true; bird: Bird } | { ok: false; reason: "unknown" | "offline" };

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
  };
}

// Asks the server (GET /v1/bird/{id}/info) which bird a card belongs to.
export async function fetchBird(code: string, t: (key: string) => string, lang: string): Promise<BirdResult> {
  if (code === DEMO_CODE) return { ok: true, bird: demoBird(t) };
  const l: Lang = lang === "en" ? "en" : "sv";
  const r = await getBirdInfo(code, l);
  if (!r.ok) return r;
  const b = r.data;
  return {
    ok: true,
    bird: {
      code,
      name: b.name,
      latin: b.latinName,
      wingspan: formatWingspan(b, l),
      soundUrl: birdUrl(code, "audio"),
    },
  };
}
