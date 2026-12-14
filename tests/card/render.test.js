import { test } from "node:test";
import assert from "node:assert/strict";
import { findRoles } from "../../custom_components/candy_hoover/www/entities.js";
import { escapeHtml, renderCard } from "../../custom_components/candy_hoover/www/render.js";
import { machineView, startSettings } from "../../custom_components/candy_hoover/www/view.js";
import { NO_TANKS, makeHass, washingMachine } from "./fake-hass.js";

const NOW = new Date(2026, 11, 9, 11, 12);
const DESCRIPTION = "Ciclo curto para pouca roupa.";

function html(options = {}, card = {}) {
  const hass = makeHass({ ...washingMachine(options), language: "pt", translations: { rapid_30: DESCRIPTION } });
  const roles = findRoles(hass, "machine1");
  return renderCard({
    view: machineView(hass, roles, NOW),
    settings: startSettings(hass, roles),
    layout: "list",
    language: "pt",
    locale: hass.locale,
    title: "Máquina",
    expanded: null,
    message: null,
    now: NOW,
    ...card,
  });
}

const running = {
  state: { state: "running" },
  phase: { state: "rinse" },
  remaining: { state: "30", attributes: { total_minutes: 60 } },
  pause: { state: "unknown" },
};

test("the list layout shows the whole start screen", () => {
  const out = html();
  assert.match(out, /Programa/);
  assert.match(out, /<select data-action="select" data-entity="select.maquina_programa"/);
  assert.match(out, /<option value="Rápido 30 min" selected>Rápido 30 min<\/option>/);
  assert.match(out, /<option value="Total Care">Total Care<\/option>/);
  assert.match(out, /30 °C/);
  assert.match(out, /1000 rpm/);
  assert.match(out, /Sem atraso/);
  assert.match(out, /até 2,5 kg/);
  assert.match(out, new RegExp(DESCRIPTION));
  assert.match(out, /0h30/);
  assert.match(out, /termina às 11:42/);
  assert.match(out, /data-action="start"/);
});

test("special values are written out, and missing parts are left out", () => {
  const out = html({ set: { temperature: { state: "0" } }, omit: NO_TANKS });
  assert.match(out, /Frio/);
  assert.doesNotMatch(out, /Nível de sujidade/);
  assert.doesNotMatch(out, /Auto dosagem/);
});

test("the compact layout has a button per program and opens one value at a time", () => {
  const closed = html({}, { layout: "compact" });
  assert.equal(closed.match(/data-action="option" data-entity="select.maquina_programa"/g).length, 3);
  assert.doesNotMatch(closed, /data-setting="temperature" data-dir="1"/);
  const open = html({}, { layout: "compact", expanded: "temperature" });
  assert.match(open, /data-action="step" data-setting="temperature" data-dir="1"/);
});

test("a running program shows the bar only when its length is known", () => {
  const out = html({ set: running });
  assert.match(out, /class="progress"/);
  assert.match(out, /0h30/);
  assert.match(out, /termina às 11:42/);
  const noTotal = html({ set: { ...running, remaining: { state: "30", attributes: { total_minutes: null } } } });
  assert.doesNotMatch(noTotal, /class="progress"/);
});

test("finished offers Keep Fresh disabled until the integration can turn it on", () => {
  const out = html({ set: { state: { state: "finished" } } });
  assert.match(out, /<button data-action="press" data-entity="" disabled>[^<]*Ativar Keep Fresh/);
  assert.match(out, /O Home Assistant ainda não consegue ativar o Keep Fresh\./);
});

test("with remote control off every control is disabled and the card says why", () => {
  const out = html({ set: { remoteControl: { state: "off" } } });
  for (const control of out.match(/<(button|select)[^>]*data-action="(press|start|step|select|toggle)"[^>]*>/g)) {
    assert.match(control, / disabled/, control);
  }
  assert.match(out, /O controlo remoto está desligado/);
});

test("an empty tank warning is shown", () => {
  const out = html({ set: { detergentEmpty: { state: "on" }, softenerEmpty: { state: "on" } } });
  assert.match(out, /Os depósitos de detergente e de amaciador estão vazios/);
});

test("program names are text, never markup", () => {
  const name = '<b>Quente & "forte"</b>';
  const out = html({ set: { program: { state: name, attributes: { options: [name] } } } });
  assert.match(out, /&lt;b&gt;Quente &amp; &quot;forte&quot;&lt;\/b&gt;/);
  assert.doesNotMatch(out, /<b>/);
  assert.equal(escapeHtml("<a href='x'>"), "&lt;a href=&#39;x&#39;&gt;");
});

test("an unavailable machine says it is off, and its history and statistics can still be opened", () => {
  const out = html({ set: { state: { state: "unavailable" } } });
  assert.match(out, /A máquina sai da rede quando é desligada/);
  assert.deepEqual(out.match(/data-action="[a-z_]+"/g), ['data-action="history"', 'data-action="statistics"']);
});

test("a failed command is reported", () => {
  assert.match(html({}, { message: "not answering" }), /O comando falhou: not answering/);
});

test("with no program chosen the list shows an empty choice, not the first program", () => {
  const out = html({ set: { program: { state: "unknown" } } });
  assert.match(out, /<option value="" disabled selected hidden><\/option>/);
  assert.doesNotMatch(out, /<option value="[^"]+" selected>/);
});

const washes = [
  { start: new Date(2026, 11, 9, 9, 0), end: null, minutes: 23, result: "running", programName: "Eco 20 °C", temperature: 20, spinSpeed: 1000 },
  { start: new Date(2026, 11, 8, 7, 0), end: new Date(2026, 11, 8, 7, 14), minutes: 14, result: "stopped", programName: null, temperature: 0, spinSpeed: 400 },
];

test("the history lists the last washes, with the days it covers in its title", () => {
  const out = html({}, { history: { status: "ready", washes, days: 3, repeatable: [true, false] } });
  assert.match(out, /Últimas lavagens · 3 dias/);
  assert.match(out, /Eco 20 °C/);
  assert.match(out, /20 °C/);
  assert.match(out, /0h23/);
  assert.match(out, /A decorrer/);
  assert.match(out, /Interrompida/);
  assert.match(out, /Frio/);
  assert.match(out, /<button data-action="repeat" data-index="0">Repetir<\/button>/);
  assert.match(out, /<button data-action="repeat" data-index="1" disabled>Repetir<\/button>/);
  assert.match(out, /data-action="history"[^>]*>Voltar</);
  assert.doesNotMatch(out, /data-action="start"/);
});

test("one day of history is written in the singular", () => {
  assert.match(html({}, { history: { status: "ready", washes, days: 1, repeatable: [false, false] } }), /Últimas lavagens · 1 dia</);
});

test("the history says when it is loading, empty or could not be read", () => {
  assert.match(html({}, { history: { status: "loading" } }), /A carregar…/);
  assert.match(html({}, { history: { status: "ready", washes: [], days: null, repeatable: [] } }), /Não há lavagens neste período\./);
  assert.match(html({}, { history: { status: "error", message: "no recorder" } }), /Não foi possível ler o histórico: no recorder/);
});

test("while a start is on its way the button waits and cannot be pressed again", () => {
  assert.match(html({}, { starting: true }), /<button class="primary" data-action="start" disabled>A iniciar…<\/button>/);
  assert.match(html({}, { starting: true, layout: "compact" }), /<button class="primary" data-action="start" disabled>A iniciar…<\/button>/);
  assert.match(html(), /<button class="primary" data-action="start">Iniciar<\/button>/);
});

test("a running recipe of the app says where it came from", () => {
  const out = html({ set: { ...running, recipe: { state: "D_4" }, programName: { state: "unknown" } } });
  assert.match(out, /<span>Programa enviado pela app<\/span>/);
  assert.doesNotMatch(out, /Rápido 30 min/);
});

test("a wash of a recipe of the app says so in the history", () => {
  const wash = { start: NOW, end: NOW, minutes: 40, result: "finished", programName: null, appRecipe: true, temperature: null, spinSpeed: null };
  const out = html({}, { history: { status: "ready", washes: [wash], days: 2, repeatable: [false] } });
  assert.match(out, /Programa enviado pela app · 0h40/);
  assert.match(out, /data-action="repeat" data-index="0" disabled/);
});

const stats = {
  finished: 6,
  stopped: 2,
  averageMinutes: 52,
  totalMinutes: 312,
  programs: [{ name: "Delicados", appRecipe: false, count: 3 }, { name: null, appRecipe: true, count: 1 }],
  temperatures: { cold: 1, up_to_30: 4, up_to_50: 1, from_60: 0 },
};

test("the card offers its statistics next to the history", () => {
  assert.match(html(), /<button class="link" data-action="history">Histórico<\/button><button class="link" data-action="statistics">Estatísticas<\/button>/);
});

test("the statistics show the washes of the recorded days", () => {
  const out = html({}, { statistics: { status: "ready", days: 9, stats } });
  assert.match(out, /Últimos 9 dias</);
  const row = (label, value) => new RegExp(`<div class="row"><span class="label">${label}</span><span>${value}</span></div>`);
  assert.match(out, row("Lavagens terminadas", "6"));
  assert.match(out, row("Lavagens interrompidas", "2"));
  assert.match(out, row("Tempo médio", "0h52"));
  assert.match(out, row("Tempo a lavar", "5h12"));
  assert.match(out, /Mais usados<\/div><div class="row"><span class="label">Delicados<\/span><span>3<\/span><\/div><div class="row"><span class="label">Programa enviado pela app<\/span><span>1<\/span><\/div>/);
  assert.match(out, /Temperatura<\/div>.*Frio<\/span><span>1<.*Até 30 °C<\/span><span>4<.*40–50 °C<\/span><span>1<.*60–90 °C<\/span><span>0</);
  assert.match(out, /data-action="statistics"[^>]*>Voltar</);
  assert.doesNotMatch(out, /data-action="history"/);
  assert.doesNotMatch(out, /data-action="start"/);
});

test("the statistics of one day, with nothing finished, and while loading or failing", () => {
  const empty = { ...stats, finished: 0, stopped: 1, averageMinutes: null, totalMinutes: 3, programs: [] };
  const out = html({}, { statistics: { status: "ready", days: 1, stats: empty } });
  assert.match(out, /Último dia</);
  assert.match(out, /Tempo médio<\/span><span>—</);
  assert.doesNotMatch(out, /Mais usados/);
  assert.match(html({}, { statistics: { status: "ready", days: null, stats: { ...empty, stopped: 0, totalMinutes: 0 } } }), /Não há lavagens neste período\./);
  assert.match(html({}, { statistics: { status: "loading" } }), /A carregar…/);
  assert.match(html({}, { statistics: { status: "error", message: "no recorder" } }), /Não foi possível ler o histórico: no recorder/);
});

test("temperatures are written in the unit Home Assistant shows", () => {
  const out = html({ set: { ...running, runTemperature: { state: "104", attributes: { unit_of_measurement: "°F" } } } });
  assert.match(out, /104 °F/);
  const settingsOut = html({ set: { temperature: { state: "32", attributes: { min: 32, max: 194, step: 9, unit_of_measurement: "°F" } } } });
  assert.match(settingsOut, /Frio/);
  const history = html({}, { history: { status: "ready", washes, days: 3, repeatable: [true, false], temperatureUnit: "°F" } });
  assert.match(history, /68 °F/);
  assert.match(history, /Frio/);
});

const finishedAt = (date) => ({ set: { state: { state: "finished", last_changed: date.toISOString() } } });
const keepFreshAt = (date) => ({ set: { state: { state: "keep_fresh", last_changed: date.toISOString() } } });

test("an end that was not today says which day it was", () => {
  assert.match(html(finishedAt(new Date(2026, 11, 9, 8, 5))), /Terminou às 08:05/);
  assert.match(html(finishedAt(new Date(2026, 11, 8, 22, 10))), /Terminou ontem às 22:10/);
  assert.match(html(finishedAt(new Date(2026, 11, 7, 22, 10))), /Terminou a 07\/12 às 22:10/);
  assert.match(html(keepFreshAt(new Date(2026, 11, 8, 22, 10))), /Keep Fresh desde ontem às 22:10/);
  assert.match(html(keepFreshAt(new Date(2026, 11, 7, 22, 10))), /Keep Fresh desde 07\/12 às 22:10/);
});

test("the delay is written as the profile writes numbers", () => {
  const dot = html({ set: { startDelay: { state: "2.5" } } }, { locale: { language: "pt", time_format: "24", number_format: "comma_decimal" } });
  assert.match(dot, /2\.5 h/);
  const comma = html({ set: { startDelay: { state: "2.5" } } }, { locale: { language: "pt", time_format: "24", number_format: "language" } });
  assert.match(comma, /2,5 h/);
  const kilograms = html({ set: { program: { attributes: { load_capacity: 2.5 } } } }, { locale: { language: "pt", time_format: "24", number_format: "comma_decimal" } });
  assert.match(kilograms, /até 2\.5 kg/);
});

const cycles = {
  total: 9,
  since: new Date(2026, 11, 10, 9, 0),
  programs: [
    { name: "Delicados", appRecipe: false, program: 2, count: 4 },
    { name: null, appRecipe: true, program: null, count: 2 },
    { name: null, appRecipe: false, program: 9, count: 2 },
  ],
};

test("the cycles the integration counted come first in the statistics, with their programs", () => {
  const out = html({}, { statistics: { status: "ready", days: 9, stats, cycles } });
  assert.match(
    out,
    new RegExp(
      '<div class="section">Desde 10/12/2026</div><div class="row"><span class="label">Lavagens terminadas</span><span>9</span></div>' +
        '<div class="row"><span class="label">Delicados</span><span>4</span></div>' +
        '<div class="row"><span class="label">Programa enviado pela app</span><span>2</span></div>' +
        '<div class="row"><span class="label">Programa 9</span><span>2</span></div>' +
        '<div class="sub">Contadas pela integração: só os programas que chegaram ao fim\\.</div>' +
        '<div class="section">Últimos 9 dias</div>',
    ),
  );
});

test("the cycles show while the recorded washes load, fail or are none", () => {
  assert.match(html({}, { statistics: { status: "loading", cycles } }), /Desde 10\/12\/2026<\/div>.*A carregar…/);
  assert.match(html({}, { statistics: { status: "error", message: "no recorder", cycles } }), /Desde 10\/12\/2026<\/div>.*Não foi possível ler o histórico/);
  const none = { ...cycles, total: 0, since: null, programs: [] };
  const out = html({}, { statistics: { status: "loading", cycles: none } });
  assert.match(out, /<div class="section">Contadas pela integração<\/div><div class="row"><span class="label">Lavagens terminadas<\/span><span>0<\/span><\/div>/);
  assert.doesNotMatch(html({}, { statistics: { status: "loading", cycles: null } }), /Contadas pela integração/);
});
