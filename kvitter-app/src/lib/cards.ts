import { CARDS, type CardInfo } from "../data/cards";
import { parseCardId } from "./qr";

// "The right QR code" = a code we can read AND whose id is in the card list.
export function cardFromQr(raw: string): string | null {
  const id = parseCardId(raw);
  return id && CARDS[id] ? id : null;
}

export function getCard(id: string): CardInfo | undefined {
  return CARDS[id];
}
