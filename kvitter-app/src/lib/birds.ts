import builtIn from "../data/birds.json";
import { parseCardCode } from "./qr";

// The bird list links each card's secret code to a bird and its sound.
// src/data/birds.json is the copy built into the app (works offline and on
// first start). The one entry in it is a SAMPLE: replace it with your new
// bird list.
//
// Planned next step: fetch the newest list from BIRD_LIST_URL when the app
// starts, keep it on the phone, and fall back to this built-in copy.
export const BIRD_LIST_URL = "https://example.com/kvitter/birds.json"; // PLACEHOLDER

export type Bird = {
  code: string;
  name_sv: string;
  name_en: string;
  latin: string;
  wingspan: string;
  sound: string; // file name on the sound server, named by code, never by species
  soundVersion: number; // raise this when the sound changes, so phones fetch it again
  xc: string; // xeno-canto number, for the credits
};

type BirdList = { listVersion: number; birds: Bird[] };

const list = builtIn as BirdList;
const byCode = new Map(list.birds.map((b) => [b.code, b]));

// "The right QR code" = a code we can read AND that is in the bird list.
export function birdFromQr(raw: string): Bird | null {
  const code = parseCardCode(raw);
  return (code && byCode.get(code)) || null;
}

export function getBird(code: string): Bird | undefined {
  return byCode.get(code);
}
