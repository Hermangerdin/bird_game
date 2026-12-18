// The data model for birds. Kept in its own file with no app imports so it
// can be shared by the app, tests and (later) tools that build the list.

// What the app needs to know about the bird behind one card.
export type Bird = {
  code: string; // the card's QR code: the Latin name in base64
  name: string; // in the app's current language
  latin: string;
  wingspan: string;
  soundUrl: string;
  soundAsset?: number; // a sound built into the app (only the demo card)
  soundVersion: number; // raised on the server when the sound changes
  xc?: string; // xeno-canto number, for the credits
};

// A whole bird list, as the server could send it later.
export type BirdList = {
  listVersion: number; // raised whenever anything in the list changes
  birds: Bird[];
};

export type BirdResult =
  | { ok: true; bird: Bird }
  | { ok: false; reason: "unknown" | "offline" };

// Anything that can answer "which bird belongs to this code?".
// The rest of the app only talks to this, so the way bird data is fetched
// can change without touching the screens.
export interface BirdSource {
  lookup(code: string, lang: "sv" | "en"): Promise<BirdResult>;
}

// A BirdSource backed by a full bird list. Not used yet: plug it in once
// the server offers a list (see activeSource in birds.ts).
export function listSource(list: BirdList): BirdSource {
  const byCode = new Map(list.birds.map((b) => [b.code.toLowerCase(), b]));
  return {
    async lookup(code) {
      const bird = byCode.get(code.toLowerCase());
      return bird ? { ok: true, bird } : { ok: false, reason: "unknown" };
    },
  };
}

// Which sounds need fetching again after a new list arrives: every bird
// whose sound version differs from the one the phone has kept.
export function changedSounds(list: BirdList, kept: Record<string, number>): Bird[] {
  return list.birds.filter((b) => kept[b.code] !== undefined && kept[b.code] !== b.soundVersion);
}
