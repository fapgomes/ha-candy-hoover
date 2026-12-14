import { test } from "node:test";
import assert from "node:assert/strict";

// Node has no DOM: just enough of one for the module to register itself.
const registry = new Map();
// A shadow root that records what the card puts in it and which listeners it adds.
class FakeRoot {
  content = { innerHTML: "" };
  listeners = {};
  activeElement = null;
  innerHTML = "";
  getElementById() {
    return this.content;
  }
  addEventListener(type, listener) {
    this.listeners[type] = listener;
  }
}
globalThis.HTMLElement = class {
  attachShadow() {
    this.shadowRoot = new FakeRoot();
    return this.shadowRoot;
  }
};
globalThis.customElements = {
  define: (name, constructor) => registry.set(name, constructor),
  get: (name) => registry.get(name),
};
globalThis.window = globalThis;
globalThis.document = { documentElement: { lang: "pt" } };

const { CARD_VERSION } = await import("../../custom_components/candy_hoover/www/ha-candy-hoover-card.js");
const { NO_TANKS, makeHass, washingMachine } = await import("./fake-hass.js");
const Card = customElements.get("candy-hoover-card");

test("the card registers its element and its entry in the card picker", () => {
  assert.ok(Card);
  assert.equal(CARD_VERSION, "0.4.0");
  const entry = window.customCards.find((card) => card.type === "candy-hoover-card");
  assert.ok(entry);
  assert.equal(entry.documentationURL, "https://github.com/fapgomes/ha-candy-hoover-card");
});

test("the settings form picks a candy_hoover device and a layout", () => {
  const form = Card.getConfigForm();
  const device = form.schema.find((field) => field.name === "device_id");
  assert.equal(device.selector.device.filter.integration, "candy_hoover");
  const layout = form.schema.find((field) => field.name === "layout");
  assert.deepEqual(layout.selector.select.options.map((option) => option.value), ["list", "compact"]);
  assert.equal(form.computeLabel({ name: "layout" }), "Arrumação");
  assert.deepEqual(layout.selector.select.options.map((option) => option.label), ["Lista", "Compacto"]);
});

test("an unknown layout is refused", () => {
  assert.throws(() => new Card().setConfig({ layout: "grid" }));
});

test("a new card needs no settings when there is one machine", () => {
  assert.deepEqual(Card.getStubConfig(), {});
});

test("the card does not redraw under an open list, and catches up when it closes", async () => {
  const card = new Card();
  card.setConfig({});
  card.hass = makeHass({ ...washingMachine(), language: "pt" });
  const root = card.shadowRoot;
  assert.match(root.content.innerHTML, /30 °C/);
  root.activeElement = { tagName: "SELECT" };
  card.hass = makeHass({ ...washingMachine({ set: { temperature: { state: "40" } } }), language: "pt" });
  assert.match(root.content.innerHTML, /30 °C/);
  root.activeElement = null;
  root.listeners.focusout({});
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.match(root.content.innerHTML, /40 °C/);
});

/** A clicked element, as the card's click listener sees it. */
function clicked(dataset) {
  const element = { dataset, disabled: false, tagName: "BUTTON" };
  element.closest = (selector) => (selector === "[data-action]" ? element : null);
  return { target: element };
}

const tick = () => new Promise((resolve) => setTimeout(resolve, 0));

test("the history opens from the card, and Repeat fills in the start screen", async () => {
  // The card counts the days from its own clock, so the wash is put a few hours before now.
  const start = Date.now() / 1000 - 3 * 3600;
  const seconds = (minutes) => start + minutes * 60;
  const recorded = {
    "sensor.maquina_estado": [{ s: "running", lu: seconds(0) }, { s: "finished", lu: seconds(56) }, { s: "idle", lu: seconds(90) }],
    "sensor.maquina_nome_do_programa": [{ s: "Delicados", lu: seconds(0) }],
    "sensor.maquina_temperatura": [{ s: "30", lu: seconds(0) }],
    "sensor.maquina_centrifugacao": [{ s: "400", lu: seconds(0) }],
  };
  const hass = makeHass({ ...washingMachine(), language: "pt", responses: [{ result: recorded }] });
  const card = new Card();
  card.setConfig({});
  card.hass = hass;
  const root = card.shadowRoot;
  root.listeners.click(clicked({ action: "history" }));
  await tick();
  assert.equal(hass.calls[0].type, "history/history_during_period");
  assert.match(root.content.innerHTML, /Últimas lavagens · 1 dia/);
  assert.match(root.content.innerHTML, /Delicados · 30 °C · 400 rpm · 0h56/);
  root.listeners.click(clicked({ action: "repeat", index: "0" }));
  await tick();
  assert.deepEqual(
    hass.calls.slice(1).map((call) => [call.service, call.service_data]),
    [["select_option", { option: "Delicados" }], ["set_value", { value: 30 }], ["set_value", { value: 400 }]],
  );
  assert.doesNotMatch(root.content.innerHTML, /Últimas lavagens/);
});

test("the card shows times in the server's time zone when the profile asks for it", () => {
  // The machine finished at 10:00 UTC, which is 19:00 in Tokyo.
  const hass = makeHass({ ...washingMachine({ set: { state: { state: "finished" } } }), language: "pt" });
  hass.locale = { language: "pt", time_format: "24", time_zone: "server" };
  hass.config = { time_zone: "Asia/Tokyo" };
  const card = new Card();
  card.setConfig({});
  card.hass = hass;
  assert.match(card.shadowRoot.content.innerHTML, /Terminou [^<]*às 19:00/);
});

test("a wash recorded in Fahrenheit is shown so, and repeated in the unit of the temperature setting", async () => {
  const start = Date.now() / 1000 - 3 * 3600;
  const recorded = {
    "sensor.maquina_estado": [{ s: "running", lu: start }, { s: "finished", lu: start + 3360 }],
    "sensor.maquina_nome_do_programa": [{ s: "Delicados", lu: start }],
    "sensor.maquina_temperatura": [{ s: "104", lu: start }],
  };
  const fahrenheit = { runTemperature: { state: "unknown", attributes: { unit_of_measurement: "°F" } } };
  const hass = makeHass({ ...washingMachine({ set: fahrenheit }), language: "pt", responses: [{ result: recorded }] });
  const card = new Card();
  card.setConfig({});
  card.hass = hass;
  const root = card.shadowRoot;
  root.listeners.click(clicked({ action: "history" }));
  await tick();
  assert.match(root.content.innerHTML, /Delicados · 104 °F/);
  root.listeners.click(clicked({ action: "repeat", index: "0" }));
  await tick();
  // The temperature setting of the fake machine is in Celsius.
  assert.deepEqual(hass.calls[2].service_data, { value: 40 });
});

test("the card takes a whole section of the dashboard, and at least half of one", () => {
  assert.deepEqual(new Card().getGridOptions(), { columns: 12, min_columns: 6 });
});

test("Start waits for the machine to take the program, and a second press sends nothing", async () => {
  const hass = makeHass({ ...washingMachine(NO_TANKS), language: "pt" });
  let answer;
  hass.callWS = (message) => {
    hass.calls.push(message);
    return new Promise((resolve, reject) => { answer = { resolve, reject }; });
  };
  const card = new Card();
  card.setConfig({});
  card.hass = hass;
  const root = card.shadowRoot;
  root.listeners.click(clicked({ action: "start" }));
  await tick();
  assert.match(root.content.innerHTML, /data-action="start" disabled>A iniciar…</);
  root.listeners.click(clicked({ action: "start" }));
  await tick();
  assert.equal(hass.calls.length, 1);
  answer.reject({ code: "home_assistant_error", message: "A máquina não confirmou o programa; o arranque foi cancelado." });
  await tick();
  assert.match(root.content.innerHTML, /data-action="start">Iniciar</);
  assert.match(root.content.innerHTML, /A máquina não confirmou o programa; o arranque foi cancelado\./);
});

test("the statistics open from the card and count every recorded wash", async () => {
  const seconds = (day, hours, minutes) => new Date(2026, 11, day, hours, minutes).getTime() / 1000;
  const states = [];
  for (let day = 1; day <= 7; day += 1) states.push({ s: "running", lu: seconds(day, 9, 0) }, { s: "finished", lu: seconds(day, 9, 40) });
  const recorded = {
    "sensor.maquina_estado": states,
    "sensor.maquina_nome_do_programa": [{ s: "Delicados", lu: seconds(1, 9, 0) }],
    "sensor.maquina_temperatura": [{ s: "30", lu: seconds(1, 9, 0) }],
  };
  const hass = makeHass({ ...washingMachine(), language: "pt", responses: [{ result: recorded }] });
  const card = new Card();
  card.setConfig({});
  card.hass = hass;
  const root = card.shadowRoot;
  root.listeners.click(clicked({ action: "statistics" }));
  await tick();
  assert.equal(hass.calls[0].type, "history/history_during_period");
  assert.match(root.content.innerHTML, /Desde 10\/12\/2026<\/div><div class="row"><span class="label">Lavagens terminadas<\/span><span>3</);
  assert.match(root.content.innerHTML, /Lavagens terminadas<\/span><span>7</);
  assert.match(root.content.innerHTML, /Delicados<\/span><span>7</);
  root.listeners.click(clicked({ action: "statistics" }));
  assert.match(root.content.innerHTML, /data-action="start"/);
});
