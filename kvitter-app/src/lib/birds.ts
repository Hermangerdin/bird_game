// Bird data comes from the server. How it is organised there isn't decided
// yet, so this file is a PLACEHOLDER: it asks BIRD_API_URL about one card
// code and expects a small JSON answer. Change fetchBird() once the server
// side exists.
export const BIRD_API_URL = "https://example.com/kvitter/kort/"; // PLACEHOLDER

// What the app needs to know about the bird behind a card.
export type Bird = {
  code: string;
  name: string;
  latin: string;
  wingspan: string;
  soundUrl: string;
  soundVersion: number; // raised on the server when the sound changes
  xc?: string; // xeno-canto number, for the credits
};

export type BirdResult =
  | { ok: true; bird: Bird }
  | { ok: false; reason: "unknown" | "offline" };

export async function fetchBird(code: string): Promise<BirdResult> {
  try {
    const res = await fetch(`${BIRD_API_URL}${encodeURIComponent(code)}`);
    if (res.status === 404) return { ok: false, reason: "unknown" };
    if (!res.ok) return { ok: false, reason: "offline" };
    return { ok: true, bird: (await res.json()) as Bird };
  } catch {
    return { ok: false, reason: "offline" };
  }
}
