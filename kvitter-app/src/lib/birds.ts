import type { BirdResult, BirdSource } from "./birdTypes";

export type { Bird, BirdList, BirdResult, BirdSource } from "./birdTypes";
export { changedSounds, listSource } from "./birdTypes";

// Bird data comes from the server. How it is organised there isn't decided
// yet, so this is a PLACEHOLDER: it asks BIRD_API_URL about one card code and
// expects one Bird as JSON (404 = unknown card).
export const BIRD_API_URL = "https://example.com/kvitter/kort/"; // PLACEHOLDER

export const serverLookupSource: BirdSource = {
  async lookup(code): Promise<BirdResult> {
    try {
      const res = await fetch(`${BIRD_API_URL}${encodeURIComponent(code)}`);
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

export function fetchBird(code: string): Promise<BirdResult> {
  return activeSource.lookup(code);
}
