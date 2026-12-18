import { test } from "node:test";
import assert from "node:assert/strict";
import { birdUrl, formatWingspan } from "./api.ts";

test("bird addresses use the card code and language", () => {
  assert.equal(
    birdUrl("VGV0cmFvIHVyb2dhbGx1cw", "info", "en"),
    "https://birdster-audio-server.damp-bar-f4e4.workers.dev/v1/bird/VGV0cmFvIHVyb2dhbGx1cw/info?lang=en",
  );
  assert.ok(birdUrl("abc", "audio").endsWith("/v1/bird/abc/audio"));
});

test("wingspan is written with the range and a Swedish decimal comma", () => {
  assert.equal(formatWingspan({ wingspan: 19, wingspanMin: 17.5, wingspanMax: 20 }, "sv"), "19 cm (17,5–20 cm)");
  assert.equal(formatWingspan({ wingspan: 19, wingspanMin: 17.5, wingspanMax: 20 }, "en"), "19 cm (17.5–20 cm)");
  assert.equal(formatWingspan({ wingspan: null, wingspanMin: 24, wingspanMax: 26 }, "sv"), "24–26 cm");
  assert.equal(formatWingspan({ wingspan: 88, wingspanMin: null, wingspanMax: null }, "sv"), "88 cm");
  assert.equal(formatWingspan({ wingspan: null, wingspanMin: null, wingspanMax: null }, "sv"), "");
});
