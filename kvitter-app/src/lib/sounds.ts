import type { Bird } from "./birds";

// PLACEHOLDER: the website that will host the sounds isn't decided yet.
// Put the real address here, ending with "/". Files are named by card code
// (k7f3q.mp3), never by species, so nothing gives the answer away.
export const SOUND_BASE_URL = "https://example.com/kvitter/ljud/";

// The version is added to the address so a changed sound is fetched again
// instead of an old copy being reused.
export function soundUrlFor(bird: Bird): string {
  return `${SOUND_BASE_URL}${encodeURIComponent(bird.sound)}?v=${bird.soundVersion}`;
}

// How long to wait before telling the player the download failed.
export const LOAD_TIMEOUT_MS = 15000;
