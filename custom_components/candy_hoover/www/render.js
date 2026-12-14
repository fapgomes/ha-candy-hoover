// The markup of the card, in its list and compact layouts.
import { daysBefore, formatDate, formatDay, formatDayTime, formatDuration, formatHours, formatNumber, formatTime } from "./format.js?v=0.4.0";
import { t } from "./i18n.js?v=0.4.0";
import { fromCelsius, toCelsius } from "./units.js?v=0.4.0";

const MINUTE = 60_000;

export const STYLES = `
  :host { display: block; }
  ha-card { padding: 16px; }
  .header { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
  .title { font-size: 1.25em; font-weight: 500; }
  .links { display: flex; gap: 12px; }
  .link { background: none; border: none; color: var(--primary-color); font: inherit; cursor: pointer; padding: 2px 0; }
  .wash { padding: 10px 0; border-bottom: 1px solid var(--divider-color); }
  .wash:last-child { border-bottom: none; }
  .wash .when { display: flex; justify-content: space-between; gap: 8px; }
  .wash .result { color: var(--secondary-text-color); }
  .wash .line { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 4px; }
  .wash button { border-radius: 16px; padding: 4px 12px; font: inherit; cursor: pointer;
    border: 1px solid var(--primary-color); background: none; color: var(--primary-color); }
  .state { color: var(--secondary-text-color); margin-top: 2px; }
  .row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 12px;
    padding: 8px 0; border-bottom: 1px solid var(--divider-color); }
  .row > * { min-width: 0; }
  .row > :last-child { margin-left: auto; }
  .row:last-child { border-bottom: none; }
  .label { color: var(--secondary-text-color); flex: 1 1 7em; }
  .section { color: var(--secondary-text-color); font-size: 0.8em; text-transform: uppercase;
    letter-spacing: 0.05em; margin: 16px 0 2px; }
  .description, .sub { color: var(--secondary-text-color); font-size: 0.9em; margin: 4px 0; }
  .stepper { display: flex; align-items: center; gap: 8px; }
  .stepper .value { min-width: 5.5em; text-align: center; white-space: nowrap; }
  .stepper button { flex: none; width: 32px; height: 32px; border-radius: 50%; border: 1px solid var(--divider-color);
    background: none; color: var(--primary-color); font-size: 1.1em; cursor: pointer; }
  select { max-width: 100%; background: var(--card-background-color); color: var(--primary-text-color);
    border: 1px solid var(--divider-color); border-radius: 6px; padding: 6px 8px; font: inherit; }
  .switch { width: 40px; height: 22px; border-radius: 11px; border: none; position: relative; cursor: pointer;
    background: var(--disabled-color, #888); }
  .switch.on { background: var(--primary-color); }
  .switch::after { content: ""; position: absolute; top: 3px; left: 3px; width: 16px; height: 16px;
    border-radius: 50%; background: #fff; transition: left 0.15s; }
  .switch.on::after { left: 21px; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 12px 0 4px; }
  .chip { border: 1px solid var(--divider-color); border-radius: 16px; padding: 6px 12px; background: none;
    color: var(--primary-text-color); font: inherit; cursor: pointer; }
  .chip.selected { background: var(--primary-color); border-color: var(--primary-color);
    color: var(--text-primary-color, #fff); }
  .big { font-size: 2.2em; margin-top: 12px; }
  .progress { height: 6px; border-radius: 3px; background: var(--divider-color); overflow: hidden; margin: 8px 0 4px; }
  .progress div { height: 100%; background: var(--primary-color); }
  .facts { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
  .facts span { background: var(--secondary-background-color); border-radius: 6px; padding: 4px 8px; font-size: 0.9em; }
  .notice { border-radius: 8px; padding: 8px 10px; margin-top: 12px; font-size: 0.9em; }
  .notice.warning { background: rgba(var(--rgb-warning-color, 255, 152, 0), 0.15); color: var(--warning-color); }
  .notice.error { background: rgba(var(--rgb-error-color, 219, 68, 55), 0.15); color: var(--error-color); }
  .notice.ok { background: rgba(var(--rgb-success-color, 67, 160, 71), 0.15); color: var(--success-color); }
  .notice.info { color: var(--secondary-text-color); }
  .actions { display: flex; gap: 8px; margin-top: 14px; }
  .actions button { flex: 1; border-radius: 20px; padding: 9px; font: inherit; font-weight: 500; cursor: pointer;
    border: 1px solid var(--primary-color); background: none; color: var(--primary-color); }
  .actions button.primary {
    background: var(--primary-color); color: var(--text-primary-color, #fff); }
  button:disabled, select:disabled { opacity: 0.4; cursor: default; }
`;

/** Text made safe to put in markup and in attribute values. */
export function escapeHtml(text) {
  return String(text ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const disabled = (off) => (off ? " disabled" : "");

/** A temperature in the unit it is given in; 0 °C, the machine's cold wash, is written as such. */
function temperatureText(value, unit, language) {
  return toCelsius(value, unit) === 0 ? t(language, "cold") : `${value} ${unit || "°C"}`;
}

/** A temperature the card keeps in Celsius, in the unit Home Assistant shows. */
function celsiusText(celsius, unit, language) {
  return temperatureText(Math.round(fromCelsius(celsius, unit)), unit, language);
}

function spinText(value, language) {
  return value === 0 ? t(language, "no_spin") : `${value} rpm`;
}

/** The text of one start setting, as the card shows its value. */
function settingText(name, settings, language, locale) {
  const setting = settings[name];
  if (name === "temperature") return temperatureText(setting.value, setting.unit, language);
  if (name === "spinSpeed") return spinText(setting.value, language);
  if (name === "startDelay") return setting.value === 0 ? t(language, "no_delay") : formatHours(setting.value, locale);
  return setting.options.find((option) => option.value === setting.value)?.label ?? setting.value;
}

const LABELS = { temperature: "temperature", spinSpeed: "spin_speed", startDelay: "start_delay", soilLevel: "soil_level" };

function stepper(name, settings, language, locale, off) {
  const value = escapeHtml(settingText(name, settings, language, locale));
  const step = (dir, sign) =>
    `<button data-action="step" data-setting="${name}" data-dir="${dir}" aria-label="${sign}"${disabled(off)}>${sign}</button>`;
  return `<span class="stepper">${step(-1, "−")}<span class="value">${value}</span>${step(1, "+")}</span>`;
}

function selectControl(entityId, value, options, off) {
  const items = options
    .map((option) => {
      const { value: v, label } = typeof option === "string" ? { value: option, label: option } : option;
      return `<option value="${escapeHtml(v)}"${v === value ? " selected" : ""}>${escapeHtml(label)}</option>`;
    })
    .join("");
  // Without a choice the browser would show the first option as chosen, and choosing it would send nothing.
  const empty = value === null ? `<option value="" disabled selected hidden></option>` : "";
  return `<select data-action="select" data-entity="${escapeHtml(entityId)}"${disabled(off)}>${empty}${items}</select>`;
}

function optionChips(entityId, value, options, off) {
  return options
    .map((option) => {
      const { value: v, label } = typeof option === "string" ? { value: option, label: option } : option;
      const selected = v === value ? " selected" : "";
      return `<button data-action="option" data-entity="${escapeHtml(entityId)}" data-value="${escapeHtml(v)}" class="chip${selected}"${disabled(off)}>${escapeHtml(label)}</button>`;
    })
    .join("");
}

function row(label, control) {
  return `<div class="row"><span class="label">${escapeHtml(label)}</span>${control}</div>`;
}

function switchRow(label, setting, off) {
  const control = `<button data-action="toggle" data-entity="${escapeHtml(setting.entityId)}" data-on="${setting.on}" role="switch" aria-checked="${setting.on}" aria-label="${escapeHtml(label)}" class="switch${setting.on ? " on" : ""}"${disabled(off)}></button>`;
  return row(label, control);
}

function kilograms(value, language, locale) {
  return t(language, "up_to_kg", { kg: formatNumber(value, locale) });
}

/** "ends at 11:42" for the chosen program started now, with its delay; null when its duration is not known. */
function endText(input) {
  const { settings, language, locale, now } = input;
  if (settings.durationMinutes === null) return null;
  const delay = settings.startDelay?.value ?? 0;
  const end = new Date(now.getTime() + (delay * 60 + settings.durationMinutes) * MINUTE);
  return t(language, "ends_at", { time: formatTime(end, locale) });
}

/** "0h30 · ends at 11:42", or null when the duration is not known. */
function durationText(input) {
  const end = endText(input);
  return end && `${formatDuration(input.settings.durationMinutes)} · ${end}`;
}

function dosingRows(settings, language, off) {
  return [
    settings.detergentDosing && switchRow(t(language, "detergent_dosing"), settings.detergentDosing, off),
    settings.softenerDosing && switchRow(t(language, "softener_dosing"), settings.softenerDosing, off),
  ]
    .filter(Boolean)
    .join("");
}

function programFacts(settings, language, locale) {
  const parts = [];
  if (settings.loadCapacity !== null) parts.push(`<div class="sub">${escapeHtml(kilograms(settings.loadCapacity, language, locale))}</div>`);
  if (settings.description) parts.push(`<div class="description">${escapeHtml(settings.description)}</div>`);
  return parts.join("");
}

/** Start, which waits once pressed until Home Assistant says the machine took the program or not. */
function startButton(view, language, starting) {
  const start = view.actions.find((action) => action.action === "start");
  const off = !start?.enabled || view.remoteOff || starting;
  const label = t(language, starting ? "starting" : "start");
  return `<div class="actions"><button class="primary" data-action="start"${disabled(off)}>${escapeHtml(label)}</button></div>`;
}

function idleList(input) {
  const { view, settings, language, locale } = input;
  const off = view.remoteOff;
  const parts = [];
  if (settings.program) {
    parts.push(row(t(language, "program"), selectControl(settings.program.entityId, settings.program.value, settings.program.options, off)));
    parts.push(programFacts(settings, language, locale));
  }
  for (const name of ["temperature", "spinSpeed"]) {
    if (settings[name]) parts.push(row(t(language, LABELS[name]), stepper(name, settings, language, locale, off)));
  }
  if (settings.soilLevel) {
    parts.push(row(t(language, "soil_level"), selectControl(settings.soilLevel.entityId, settings.soilLevel.value, settings.soilLevel.options, off)));
  }
  if (settings.startDelay) parts.push(row(t(language, "start_delay"), stepper("startDelay", settings, language, locale, off)));
  const dosing = dosingRows(settings, language, off);
  const duration = durationText(input);
  if (dosing || duration) {
    parts.push(`<div class="section">${escapeHtml(t(language, "program_data"))}</div>`);
    parts.push(dosing);
    if (duration) parts.push(row(t(language, "duration"), `<span>${escapeHtml(duration)}</span>`));
  }
  return parts.join("");
}

function idleCompact(input) {
  const { view, settings, language, locale, expanded } = input;
  const off = view.remoteOff;
  const parts = [];
  if (settings.program) {
    parts.push(`<div class="chips">${optionChips(settings.program.entityId, settings.program.value, settings.program.options, off)}</div>`);
  }
  const names = ["temperature", "spinSpeed", "soilLevel", "startDelay"].filter((name) => settings[name]);
  const summary = names
    .map((name) => {
      const selected = name === expanded ? " selected" : "";
      return `<button data-action="expand" data-setting="${name}" class="chip${selected}" aria-label="${escapeHtml(t(language, LABELS[name]))}">${escapeHtml(settingText(name, settings, language, locale))}</button>`;
    })
    .join("");
  parts.push(`<div class="chips">${summary}</div>`);
  if (expanded && settings[expanded]) {
    const control =
      expanded === "soilLevel"
        ? `<span class="chips">${optionChips(settings.soilLevel.entityId, settings.soilLevel.value, settings.soilLevel.options, off)}</span>`
        : stepper(expanded, settings, language, locale, off);
    parts.push(row(t(language, LABELS[expanded]), control));
  }
  parts.push(dosingRows(settings, language, off));
  if (settings.durationMinutes !== null) {
    parts.push(`<div class="big">${formatDuration(settings.durationMinutes)}</div>`);
    parts.push(`<div class="sub">${escapeHtml(endText(input))}</div>`);
  }
  parts.push(programFacts(settings, language, locale));
  return parts.join("");
}

function actionButtons(view, language) {
  if (view.actions.length === 0) return "";
  const buttons = view.actions
    .map(({ action, entityId, enabled }) => {
      const off = !enabled || view.remoteOff;
      return `<button data-action="press" data-entity="${escapeHtml(entityId ?? "")}"${disabled(off)}>${escapeHtml(t(language, action))}</button>`;
    })
    .join("");
  return `<div class="actions">${buttons}</div>`;
}

function runFacts(view, language) {
  const facts = [];
  if (view.appRecipe) facts.push(t(language, "app_recipe"));
  else if (view.programName) facts.push(view.programName);
  if (view.runTemperature !== null) facts.push(celsiusText(view.runTemperature, view.temperatureUnit, language));
  if (view.runSpin !== null) facts.push(spinText(view.runSpin, language));
  if (facts.length === 0) return "";
  return `<div class="facts">${facts.map((fact) => `<span>${escapeHtml(fact)}</span>`).join("")}</div>`;
}

function working(input) {
  const { view, language, locale } = input;
  const parts = [];
  if (view.remainingMinutes !== null) parts.push(`<div class="big">${formatDuration(view.remainingMinutes)}</div>`);
  if (view.progress !== null) {
    parts.push(`<div class="progress"><div style="width:${(view.progress * 100).toFixed(1)}%"></div></div>`);
  }
  if (view.kind === "paused") parts.push(`<div class="sub">${escapeHtml(t(language, "countdown_paused"))}</div>`);
  else if (view.endsAt) parts.push(`<div class="sub">${escapeHtml(t(language, "ends_at", { time: formatTime(view.endsAt, locale) }))}</div>`);
  parts.push(runFacts(view, language));
  return parts.join("");
}

function delayed(input) {
  const { view, language, locale, now } = input;
  const minutes = Math.max(0, Math.round((view.startsAt.getTime() - now.getTime()) / MINUTE));
  const parts = [
    `<div class="big">${escapeHtml(t(language, "starts_at", { time: formatTime(view.startsAt, locale) }))}</div>`,
    `<div class="sub">${escapeHtml(t(language, "starts_in", { duration: formatDuration(minutes) }))}`,
  ];
  if (view.endsAt) parts.push(` · ${escapeHtml(t(language, "ends_at", { time: formatTime(view.endsAt, locale) }))}`);
  parts.push("</div>", runFacts(view, language));
  return parts.join("");
}

function body(input) {
  const { view, language, locale, layout, now } = input;
  // "at 08:05" today, "yesterday at 22:10", or the day before that.
  const when = (date, key) => {
    const days = daysBefore(date, now, locale);
    const time = formatTime(date, locale);
    if (days <= 0) return t(language, key, { time });
    if (days === 1) return t(language, `${key}_yesterday`, { time });
    return t(language, `${key}_day`, { day: formatDay(date, locale), time });
  };
  switch (view.kind) {
    case "idle":
      return layout === "compact" ? idleCompact(input) : idleList(input);
    case "running":
    case "paused":
      return working(input);
    case "delayed":
      return delayed(input);
    case "finished": {
      const keepFresh = view.actions[0];
      const note = keepFresh && !keepFresh.enabled ? `<div class="notice info">${escapeHtml(t(language, "keep_fresh_unavailable"))}</div>` : "";
      return `<div class="big">${escapeHtml(when(view.since, "finished_at"))}</div><div class="notice ok">${escapeHtml(t(language, "laundry_ready"))}</div>${note}`;
    }
    case "keep_fresh":
      return `<div class="sub">${escapeHtml(when(view.since, "keep_fresh_since"))}</div><div class="notice ok">${escapeHtml(t(language, "keeping_fresh"))}</div>`;
    case "error":
      return `<div class="notice error">${escapeHtml(t(language, "error_code", { code: view.errorCode ?? "?" }))}</div>`;
    default:
      return "";
  }
}

function notices(input) {
  const { view, language, message } = input;
  const parts = [];
  if (view.remoteOff) parts.push(`<div class="notice warning">${escapeHtml(t(language, "remote_off"))}</div>`);
  if (view.tankWarning) parts.push(`<div class="notice warning">${escapeHtml(t(language, view.tankWarning))}</div>`);
  if (message) parts.push(`<div class="notice error">${escapeHtml(t(language, "command_failed", { message }))}</div>`);
  return parts.join("");
}

const RESULTS = { finished: "wash_finished", stopped: "wash_stopped", running: "wash_running" };

function historyTitle(days, language) {
  if (days === null || days === undefined) return t(language, "history_title_none");
  return days === 1 ? t(language, "history_title_one") : t(language, "history_title", { days });
}

/** The last washes, in place of the rest of the card while the history is open. */
function historyPanel(input) {
  const { history, language, locale } = input;
  if (history.status === "loading") return `<div class="sub">${escapeHtml(t(language, "history_loading"))}</div>`;
  if (history.status === "error") {
    return `<div class="notice error">${escapeHtml(t(language, "history_error", { message: history.message }))}</div>`;
  }
  const parts = [`<div class="section">${escapeHtml(historyTitle(history.days, language))}</div>`];
  if (history.washes.length === 0) {
    parts.push(`<div class="sub">${escapeHtml(t(language, "history_empty"))}</div>`);
    return parts.join("");
  }
  history.washes.forEach((wash, index) => {
    const facts = [wash.appRecipe ? t(language, "app_recipe") : wash.programName, wash.temperature !== null && celsiusText(wash.temperature, history.temperatureUnit, language),
      wash.spinSpeed !== null && spinText(wash.spinSpeed, language), formatDuration(wash.minutes)]
      .filter((fact) => fact !== null && fact !== false)
      .join(" · ");
    const repeat = `<button data-action="repeat" data-index="${index}"${disabled(!history.repeatable[index])}>${escapeHtml(t(language, "repeat"))}</button>`;
    parts.push(
      `<div class="wash"><div class="when"><span>${escapeHtml(formatDayTime(wash.start, locale))}</span>` +
        `<span class="result">${escapeHtml(t(language, RESULTS[wash.result]))}</span></div>` +
        `<div class="line"><span>${escapeHtml(facts)}</span>${repeat}</div></div>`,
    );
  });
  if (history.repeatable.some(Boolean)) parts.push(`<div class="sub">${escapeHtml(t(language, "repeat_hint"))}</div>`);
  return parts.join("");
}

const BANDS = [["cold", "cold"], ["up_to_30", "band_up_to_30"], ["up_to_50", "band_up_to_50"], ["from_60", "band_from_60"]];

function statisticsTitle(days, language) {
  if (days === null || days === undefined) return t(language, "statistics");
  return days === 1 ? t(language, "stats_title_one") : t(language, "stats_title", { days });
}

/** Figures of the recorded washes, in place of the rest of the card while open. */
const statRow = (label, value) =>
  `<div class="row"><span class="label">${escapeHtml(label)}</span><span>${escapeHtml(String(value))}</span></div>`;

/** The name of a counted program: its name, the app's recipe, or its number on the machine. */
function programLabel(program, language) {
  if (program.appRecipe) return t(language, "app_recipe");
  if (program.name) return program.name;
  return program.program === null ? "—" : t(language, "stats_program_number", { number: program.program });
}

/** The cycles the integration counted, kept from the day its sensor was added. */
function cyclesPart(cycles, language, locale) {
  if (!cycles) return "";
  const title = cycles.since ? t(language, "stats_since", { day: formatDate(cycles.since, locale) }) : t(language, "stats_counted");
  const parts = [`<div class="section">${escapeHtml(title)}</div>`, statRow(t(language, "stats_finished"), cycles.total)];
  for (const program of cycles.programs) parts.push(statRow(programLabel(program, language), program.count));
  parts.push(`<div class="sub">${escapeHtml(t(language, "stats_cycles_source"))}</div>`);
  return parts.join("");
}

function statisticsPanel(input) {
  const { statistics, language, locale } = input;
  return cyclesPart(statistics.cycles, language, locale) + recordedPart(statistics, language);
}

/** The figures of the washes Home Assistant recorded. */
function recordedPart(statistics, language) {
  if (statistics.status === "loading") return `<div class="sub">${escapeHtml(t(language, "history_loading"))}</div>`;
  if (statistics.status === "error") {
    return `<div class="notice error">${escapeHtml(t(language, "history_error", { message: statistics.message }))}</div>`;
  }
  const { stats } = statistics;
  const parts = [`<div class="section">${escapeHtml(statisticsTitle(statistics.days, language))}</div>`];
  if (stats.finished + stats.stopped === 0) {
    parts.push(`<div class="sub">${escapeHtml(t(language, "history_empty"))}</div>`);
    return parts.join("");
  }
  const section = (key) => `<div class="section">${escapeHtml(t(language, key))}</div>`;
  parts.push(
    statRow(t(language, "stats_finished"), stats.finished),
    statRow(t(language, "stats_stopped"), stats.stopped),
    statRow(t(language, "stats_average"), stats.averageMinutes === null ? "—" : formatDuration(stats.averageMinutes)),
    statRow(t(language, "stats_total"), formatDuration(stats.totalMinutes)),
  );
  if (stats.programs.length > 0) {
    parts.push(section("stats_programs"));
    for (const program of stats.programs) {
      parts.push(statRow(program.appRecipe ? t(language, "app_recipe") : program.name, program.count));
    }
  }
  if (stats.finished > 0) {
    parts.push(section("stats_temperatures"));
    for (const [key, label] of BANDS) parts.push(statRow(t(language, label), stats.temperatures[key]));
  }
  parts.push(`<div class="sub">${escapeHtml(t(language, "stats_source"))}</div>`);
  return parts.join("");
}

/** The links at the top: History and Statistics, or Back to the panel that is open. */
function panelLinks(input) {
  const { history, statistics, language } = input;
  const link = (action, key) => `<button class="link" data-action="${action}">${escapeHtml(t(language, key))}</button>`;
  if (history) return link("history", "back");
  if (statistics) return link("statistics", "back");
  return `<div class="links">${link("history", "history")}${link("statistics", "statistics")}</div>`;
}

/** The inside of the card's ha-card for one moment of the machine. */
export function renderCard(input) {
  const { view, language, title, history, statistics } = input;
  const heading = `<div class="header"><div class="title">${escapeHtml(title)}</div>${panelLinks(input)}</div>`;
  if (history) return `${heading}${historyPanel(input)}`;
  if (statistics) return `${heading}${statisticsPanel(input)}`;
  if (view.kind === "off") {
    return `${heading}<div class="notice info">${escapeHtml(t(language, "off"))}</div>`;
  }
  const state = [view.stateText, view.phaseText].filter(Boolean).join(" · ");
  const actions = view.kind === "idle" ? startButton(view, language, input.starting) : actionButtons(view, language);
  return `${heading}<div class="state">${escapeHtml(state)}</div>${body(input)}${notices(input)}${actions}`;
}
