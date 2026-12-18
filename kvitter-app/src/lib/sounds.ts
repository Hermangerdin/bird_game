import type { AudioSource } from "expo-audio";
import type { Bird } from "./birds";

// Where to play a bird's sound from: streamed from GET /v1/bird/{id}/audio
// (or built into the app for the demo card).
export function soundSourceFor(bird: Bird): AudioSource {
  return bird.soundAsset ?? { uri: bird.soundUrl };
}

// How long to wait before telling the player the download failed.
export const LOAD_TIMEOUT_MS = 15000;
