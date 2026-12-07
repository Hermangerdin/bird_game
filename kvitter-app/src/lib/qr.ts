// Turns the text inside a scanned QR code into a card code, or null if it
// isn't a Kvitter card. Each card holds a short secret code that says nothing
// about the bird, so a phone camera previewing the text reveals nothing:
//   kvitter://kort/k7f3q
// A bare code ("k7f3q") is also accepted, which is handy when testing.

const CODE_PATTERN = /^[a-z0-9]{3,16}$/i;

export function parseCardCode(raw: string): string | null {
  const text = raw.trim();
  if (CODE_PATTERN.test(text)) return text.toLowerCase();

  let url: URL;
  try {
    url = new URL(text);
  } catch {
    return null;
  }
  if (url.protocol !== "kvitter:") return null;

  // kvitter://kort/<code>  (host is "kort", path is "/<code>")
  const parts = `${url.host}${url.pathname}`.split("/").filter(Boolean);
  if (parts.length === 2 && parts[0] === "kort" && CODE_PATTERN.test(parts[1])) {
    return parts[1].toLowerCase();
  }
  return null;
}
