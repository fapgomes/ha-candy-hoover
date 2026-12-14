import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";

const dist = new URL("../../custom_components/candy_hoover/www/", import.meta.url);
const version = readFileSync(new URL("ha-candy-hoover-card.js", dist), "utf8").match(/CARD_VERSION = "([^"]+)"/)[1];

// The dashboard loads the main file with a version in its address, but the browser
// may keep older copies of the files it imports. A version in each import keeps
// every file of the card on the same release after an update.
test("every import between the card's files names the card's version", () => {
  for (const name of readdirSync(dist).filter((file) => file.endsWith(".js"))) {
    const source = readFileSync(new URL(name, dist), "utf8");
    for (const [, path] of source.matchAll(/from "(\.\/[^"]+)"/g)) {
      assert.equal(path.endsWith(`.js?v=${version}`), true, `${name} imports ${path}`);
    }
  }
});
