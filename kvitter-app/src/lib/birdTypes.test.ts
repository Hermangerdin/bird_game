import { test } from "node:test";
import assert from "node:assert/strict";
import { changedSounds, listSource, type BirdList } from "./birdTypes.ts";

const list: BirdList = {
  listVersion: 2,
  birds: [
    { code: "k7f3q", name: "Backsvala", latin: "Riparia riparia", wingspan: "26–29 cm", soundUrl: "https://example.com/k7f3q.mp3", soundVersion: 2 },
    { code: "p2m8x", name: "Testfågel", latin: "Avis testis", wingspan: "10 cm", soundUrl: "https://example.com/p2m8x.mp3", soundVersion: 1 },
  ],
};

test("a list source finds a bird by code", async () => {
  const r = await listSource(list).lookup("K7F3Q");
  assert.equal(r.ok && r.bird.name, "Backsvala");
});

test("a list source rejects unknown codes", async () => {
  assert.deepEqual(await listSource(list).lookup("zzzzz"), { ok: false, reason: "unknown" });
});

test("changed sounds are the kept ones with a new version", () => {
  const changed = changedSounds(list, { k7f3q: 1, p2m8x: 1 });
  assert.deepEqual(changed.map((b) => b.code), ["k7f3q"]);
});
