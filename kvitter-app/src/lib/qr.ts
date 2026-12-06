// Turns the text inside a scanned QR code into a card id, or null if it
// isn't a Kvitter card. Accepts three forms:
//   1. The address on the cards you've already printed:
//      https://hermangerdin.github.io/bird_game/?token=...&sound=bird12
//   2. A shorter code for new cards:  kvitter://kort/bird12
//   3. Just the id:                    bird12

const ID_PATTERN = /^[a-z0-9_-]{1,40}$/i;

export function parseCardId(raw: string): string | null {
  const text = raw.trim();
  if (ID_PATTERN.test(text)) return text.toLowerCase();

  let url: URL;
  try {
    url = new URL(text);
  } catch {
    return null;
  }

  // Form 2: kvitter://kort/<id>  (host is "kort", path is "/<id>")
  if (url.protocol === "kvitter:") {
    const parts = `${url.host}${url.pathname}`.split("/").filter(Boolean);
    if (parts[0] === "kort" && parts[1] && ID_PATTERN.test(parts[1])) {
      return parts[1].toLowerCase();
    }
    return null;
  }

  // Form 1: any http(s) address with ?sound=<id>
  if (url.protocol === "https:" || url.protocol === "http:") {
    const sound = url.searchParams.get("sound");
    if (sound) {
      const id = sound.replace(/\.mp3$/i, "");
      if (ID_PATTERN.test(id)) return id.toLowerCase();
    }
  }
  return null;
}
