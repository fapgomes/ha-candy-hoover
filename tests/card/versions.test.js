import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";

const www = new URL("../../custom_components/candy_hoover/www/", import.meta.url);
const manifest = JSON.parse(readFileSync(new URL("../manifest.json", www), "utf8"));
const card = readFileSync(new URL("ha-candy-hoover-card.js", www), "utf8");
const CARD_VERSION = card.match(/CARD_VERSION = "([^"]+)"/)[1];

test("the card has the version of the integration it comes with", () => {
  assert.equal(CARD_VERSION, manifest.version);
});

// The integration serves the card under its version, so each release has its own
// addresses and the browser cannot mix files of two releases. A version in an
// import would only fall behind.
test("the card's files import each other by plain relative paths", () => {
  for (const name of readdirSync(www).filter((file) => file.endsWith(".js"))) {
    const source = readFileSync(new URL(name, www), "utf8");
    for (const [, path] of source.matchAll(/from "(\.[^"]+)"/g)) {
      assert.match(path, /^\.\/[\w-]+\.js$/, `${name} imports ${path}`);
    }
  }
});
