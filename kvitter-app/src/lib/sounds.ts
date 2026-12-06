// PLACEHOLDER: the website that will host the sounds isn't decided yet.
// Put the real address here, ending with "/". Name the files by card id
// (bird12.mp3), never by species, so nothing gives the answer away.
//
// While testing you could point this at the existing GitHub Pages folder:
//   "https://hermangerdin.github.io/bird_game/sounds/"
export const SOUND_BASE_URL = "https://example.com/kvitter/ljud/";

export function soundUrlFor(cardId: string): string {
  return `${SOUND_BASE_URL}${encodeURIComponent(cardId)}.mp3`;
}

// How long to wait before telling the player the download failed.
export const LOAD_TIMEOUT_MS = 15000;
