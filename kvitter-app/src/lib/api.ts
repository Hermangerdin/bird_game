// The Kvitter server API v1 (the Cloudflare Worker in birdster-audio-server).
// Kept free of app imports so the tests can run it with plain Node.
//
//   GET /v1/bird/{id}/info?lang=sv|en   the bird behind a card
//   GET /v1/bird/{id}/audio             the sound (audio/mpeg, streamed)
//   GET /v1/bird/{id}/licence           who recorded it and under which licence
//   GET /v1/rules, /v1/game/info, /v1/contact
//
// {id} is the card's QR text: the Latin name in URL-safe base64 (see qr.ts).
// 404 means an unknown card; any other failure is treated as being offline.

export const API_BASE = "https://birdster-audio-server.damp-bar-f4e4.workers.dev/v1";

export type Lang = "sv" | "en";

export type BirdInfo = {
  id: string;
  name: string;
  latinName: string;
  wingspan: number | null; // cm
  wingspanMin: number | null;
  wingspanMax: number | null;
};

export type Licence = {
  recordedBy: string;
  source: string;
  sourceUrl: string;
  xcNumber: string;
  licence: string;
  licenceUrl: string;
  modified: string | null; // what was done to the recording, if anything
};

export type Ruleset = { id: string; ruleName: string; experimental: boolean; rules: string[] };
export type GameInfo = { header: string; description: string };
export type Contact = { email: string; webPageUrl: string };

export type Result<T> = { ok: true; data: T } | { ok: false; reason: "unknown" | "offline" };

export function birdUrl(id: string, part: "info" | "audio" | "licence", lang?: Lang): string {
  const url = `${API_BASE}/bird/${encodeURIComponent(id)}/${part}`;
  return lang ? `${url}?lang=${lang}` : url;
}

async function getJson<T>(url: string): Promise<Result<T>> {
  try {
    const res = await fetch(url, { headers: { Accept: "application/json" } });
    if (res.status === 404) return { ok: false, reason: "unknown" };
    if (!res.ok) return { ok: false, reason: "offline" };
    return { ok: true, data: (await res.json()) as T };
  } catch {
    return { ok: false, reason: "offline" };
  }
}

export const getBirdInfo = (id: string, lang: Lang) => getJson<BirdInfo>(birdUrl(id, "info", lang));
export const getLicence = (id: string) => getJson<Licence>(birdUrl(id, "licence"));
export const getRules = () => getJson<{ rulesets: Ruleset[] }>(`${API_BASE}/rules`);
export const getGameInfo = () => getJson<GameInfo>(`${API_BASE}/game/info`);
export const getContact = () => getJson<Contact>(`${API_BASE}/contact`);

// 17.5 -> "17,5" in Swedish, "17.5" in English.
function num(n: number, lang: Lang): string {
  const s = String(Math.round(n * 10) / 10);
  return lang === "sv" ? s.replace(".", ",") : s;
}

// "25 cm (24–26 cm)", "24–26 cm", "25 cm", or "" when nothing is known.
export function formatWingspan(b: Pick<BirdInfo, "wingspan" | "wingspanMin" | "wingspanMax">, lang: Lang): string {
  const range = b.wingspanMin != null && b.wingspanMax != null ? `${num(b.wingspanMin, lang)}–${num(b.wingspanMax, lang)} cm` : "";
  if (b.wingspan == null) return range;
  const main = `${num(b.wingspan, lang)} cm`;
  return range ? `${main} (${range})` : main;
}
