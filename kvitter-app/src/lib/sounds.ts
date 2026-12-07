import type { AudioSource } from "expo-audio";
import type { Bird } from "./birds";

// Where to play a bird's sound from. The version is added to the address so
// a changed sound is fetched again instead of an old copy being reused.
export function soundSourceFor(bird: Bird): AudioSource {
  if (bird.soundAsset) return bird.soundAsset;
  const sep = bird.soundUrl.includes("?") ? "&" : "?";
  return { uri: `${bird.soundUrl}${sep}v=${bird.soundVersion}` };
}

// How long to wait before telling the player the download failed.
export const LOAD_TIMEOUT_MS = 15000;
