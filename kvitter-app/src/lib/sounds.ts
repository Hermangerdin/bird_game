import type { Bird } from "./birds";

// The sound address comes from the server together with the bird data.
// The version is added so a changed sound is fetched again instead of an
// old copy being reused.
export function soundUrlFor(bird: Bird): string {
  const sep = bird.soundUrl.includes("?") ? "&" : "?";
  return `${bird.soundUrl}${sep}v=${bird.soundVersion}`;
}

// How long to wait before telling the player the download failed.
export const LOAD_TIMEOUT_MS = 15000;
