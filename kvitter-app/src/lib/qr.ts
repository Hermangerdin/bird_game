// Turns the text inside a scanned QR code into a card code, or null if it
// isn't a Kvitter card. A card's QR code holds the bird's Latin name in
// base64, so a phone camera previewing it shows only letters and digits:
//   VGV0cmFvIHVyb2dhbGx1cw==        (= "Tetrao urogallus")
// kvitter://kort/<base64> is accepted too, and so is "demo" (the demo card).
//
// The code is returned as URL-safe base64 without "=" padding
// ("VGV0cmFvIHVyb2dhbGx1cw"), so it can go into an address as it is.
// The server decodes it and looks the bird up; the app never needs a list.

const BASE64 = /^[A-Za-z0-9+/_-]{4,200}={0,2}$/;
const LATIN_NAME = /^[A-Za-z][A-Za-z .-]{2,80}$/;

export function parseCardCode(raw: string): string | null {
  const text = raw.trim();
  if (text.toLowerCase() === "demo") return "demo";
  if (BASE64.test(text)) return normaliseCode(text);

  let url: URL;
  try {
    url = new URL(text);
  } catch {
    return null;
  }
  if (url.protocol !== "kvitter:") return null;

  // kvitter://kort/<code>  (host is "kort", path is "/<code>")
  const parts = `${url.host}${url.pathname}`.split("/").filter(Boolean);
  if (parts.length !== 2 || parts[0] !== "kort") return null;
  let code: string;
  try {
    code = decodeURIComponent(parts[1]);
  } catch {
    return null;
  }
  if (code.toLowerCase() === "demo") return "demo";
  return BASE64.test(code) ? normaliseCode(code) : null;
}

// Checks the base64 text really is a Latin name, so a random QR code that
// happens to use the same letters isn't sent to the server.
function normaliseCode(code: string): string | null {
  const urlSafe = code.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  const latin = decodeLatin(urlSafe);
  return latin !== null && LATIN_NAME.test(latin) ? urlSafe : null;
}

export function decodeLatin(code: string): string | null {
  let b64 = code.replace(/-/g, "+").replace(/_/g, "/");
  if (b64.length % 4 === 1) return null;
  b64 += "=".repeat((4 - (b64.length % 4)) % 4);
  try {
    return atob(b64);
  } catch {
    return null;
  }
}
