// Candy and Hoover washing machine card for the Home Assistant dashboard.
// Starts a program like the manufacturer's app and follows the wash to its end.
import { callService, repeatWash, startProgram, stepValue } from "./actions.js?v=0.4.0";
import { HISTORY_WASHES, historyDays, historyRequest, repeatTarget, washesFromHistory } from "./history.js?v=0.4.0";
import { cycleCounts, washStatistics } from "./stats.js?v=0.4.0";
import { findRoles, findWashingMachines, resolveDevice } from "./entities.js?v=0.4.0";
import { localeOf } from "./format.js?v=0.4.0";
import { t } from "./i18n.js?v=0.4.0";
import { STYLES, escapeHtml, renderCard } from "./render.js?v=0.4.0";
import { machineView, startSettings, temperatureUnit } from "./view.js?v=0.4.0";

export const CARD_VERSION = "0.4.0";

const LAYOUTS = ["list", "compact"];

const DIALOG_STYLES = `
  dialog { border: none; border-radius: 12px; padding: 20px; max-width: 360px;
    background: var(--card-background-color); color: var(--primary-text-color); }
  dialog::backdrop { background: rgba(0, 0, 0, 0.5); }
  .dialog-title { font-size: 1.1em; font-weight: 500; margin: 0 0 8px; }
  .dialog-text { margin: 0; color: var(--secondary-text-color); }
`;

/** The language the dashboard is shown in, where no hass object is at hand. */
function pageLanguage() {
  return globalThis.document?.documentElement?.lang;
}

class CandyHooverCard extends HTMLElement {
  _config = null;
  _hass = null;
  _roles = null;
  _view = null;
  _settings = null;
  _expanded = null;
  _message = null;
  _lastHtml = null;
  /** True from a press of Start until Home Assistant answers, which can take some seconds. */
  _starting = false;
  /** The open panel, or null: {kind: "history" | "statistics", status: "loading" | "ready" | "error", washes, days, message}. */
  _panel = null;

  setConfig(config) {
    const layout = config?.layout ?? "list";
    if (!LAYOUTS.includes(layout)) throw new Error(`layout must be one of: ${LAYOUTS.join(", ")}`);
    this._config = { ...config, layout };
    this._lastHtml = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return this._config?.layout === "compact" ? 4 : 6;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  static getConfigForm() {
    const language = pageLanguage();
    return {
      schema: [
        { name: "device_id", selector: { device: { filter: { integration: "candy_hoover" } } } },
        {
          name: "layout",
          selector: {
            select: {
              mode: "dropdown",
              options: LAYOUTS.map((value) => ({ value, label: t(language, `layout_${value}`) })),
            },
          },
        },
      ],
      computeLabel: (field) => t(language, field.name === "device_id" ? "device" : "layout"),
    };
  }

  static getStubConfig() {
    return {};
  }

  /** The shadow root, built on first use: the card's content and the confirmation dialog. */
  _root() {
    if (this.shadowRoot) return this.shadowRoot;
    const root = this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${STYLES}${DIALOG_STYLES}</style><ha-card><div id="content"></div></ha-card>
      <dialog><p class="dialog-title"></p><p class="dialog-text"></p>
      <div class="actions"><button data-dialog="cancel"></button><button class="primary" data-dialog="confirm"></button></div></dialog>`;
    root.addEventListener("click", (event) => this._onClick(event));
    root.addEventListener("change", (event) => this._onChange(event));
    // A redraw held back while a list was open is done once it closes.
    root.addEventListener("focusout", () => setTimeout(() => this._render(), 0));
    return root;
  }

  _render() {
    if (!this._config || !this._hass) return;
    const hass = this._hass;
    const language = hass.locale?.language;
    const resolved = resolveDevice(hass, this._config);
    let html;
    if (resolved.error) {
      this._roles = null;
      html = `<div class="notice info">${escapeHtml(t(language, resolved.error))}</div>`;
    } else {
      const now = new Date();
      this._roles = findRoles(hass, resolved.deviceId);
      this._view = machineView(hass, this._roles, now);
      this._settings = startSettings(hass, this._roles);
      const machine = findWashingMachines(hass).find((candidate) => candidate.deviceId === resolved.deviceId);
      html = renderCard({
        view: this._view,
        settings: this._settings,
        layout: this._config.layout,
        language,
        locale: localeOf(hass),
        title: this._config.title ?? machine?.name ?? t(language, "device"),
        expanded: this._expanded,
        message: this._message,
        now,
        history: this._historyView(),
        statistics: this._statisticsView(),
        starting: this._starting,
      });
    }
    if (html === this._lastHtml) return;
    // Replacing an open list would close it and, on phones, lose the choice being made.
    const root = this._root();
    if (root.activeElement?.tagName === "SELECT") return;
    this._lastHtml = html;
    root.getElementById("content").innerHTML = html;
  }

  /** The open history: its last washes, and which of them can be repeated right now. */
  _historyView() {
    if (this._panel?.kind !== "history") return null;
    const idle = this._view?.kind === "idle";
    const washes = (this._panel.washes ?? []).slice(0, HISTORY_WASHES);
    return {
      ...this._panel,
      washes,
      temperatureUnit: this._view?.temperatureUnit ?? "°C",
      repeatable: washes.map((wash) => idle && repeatTarget(wash, this._settings) !== null),
    };
  }

  /** The open statistics, worked out from every recorded wash. */
  _statisticsView() {
    if (this._panel?.kind !== "statistics") return null;
    const { status, days, message, washes } = this._panel;
    const cycles = cycleCounts(this._roles?.cycles ? this._hass.states[this._roles.cycles] : undefined);
    return { status, days, message, stats: washes ? washStatistics(washes) : null, cycles };
  }

  /** Opens a panel and reads the recorded washes for it, or closes it when it is open. */
  _togglePanel(kind) {
    if (this._panel?.kind === kind) {
      this._panel = null;
      this._render();
      return;
    }
    const roles = this._roles;
    if (!roles?.state) return;
    const now = new Date();
    const panel = { kind, status: "loading" };
    this._panel = panel;
    this._render();
    this._hass.callWS(historyRequest(roles, now)).then(
      (response) => {
        if (this._panel !== panel) return;
        this._panel = {
          kind,
          status: "ready",
          washes: washesFromHistory(response ?? {}, roles, now, Infinity, temperatureUnit(this._hass, roles)),
          days: historyDays(response ?? {}, roles, now),
        };
        this._render();
      },
      (error) => {
        if (this._panel !== panel) return;
        this._panel = { kind, status: "error", message: error?.message ?? String(error) };
        this._render();
      },
    );
  }

  _repeat(index) {
    const wash = this._historyView()?.washes[index];
    const target = wash && repeatTarget(wash, this._settings);
    if (!target) return;
    this._panel = null;
    this._run(repeatWash(this._hass, target, this._settings));
  }

  /** Runs a call to Home Assistant, and shows its error on the card if it fails. */
  _run(promise) {
    promise.then(
      () => this._setMessage(null),
      (error) => this._setMessage(error?.message ?? String(error)),
    );
  }

  _setMessage(message) {
    this._message = message;
    this._render();
  }

  _onClick(event) {
    const dialogButton = event.target.closest?.("[data-dialog]");
    if (dialogButton) {
      this._closeDialog(dialogButton.dataset.dialog === "confirm");
      return;
    }
    const target = event.target.closest?.("[data-action]");
    if (!target || target.disabled || target.tagName === "SELECT") return;
    const { action, entity, setting, dir, value, on } = target.dataset;
    const hass = this._hass;
    switch (action) {
      case "press":
        if (entity) this._run(callService(hass, "button", "press", entity));
        break;
      case "start":
        this._start();
        break;
      case "step": {
        const current = this._settings?.[setting];
        if (current) {
          this._run(callService(hass, "number", "set_value", current.entityId, { value: stepValue(current, Number(dir)) }));
        }
        break;
      }
      case "option":
        this._run(callService(hass, "select", "select_option", entity, { option: value }));
        break;
      case "toggle":
        this._run(callService(hass, "switch", on === "true" ? "turn_off" : "turn_on", entity));
        break;
      case "history":
      case "statistics":
        this._togglePanel(action);
        break;
      case "repeat":
        this._repeat(Number(target.dataset.index));
        break;
      case "expand":
        this._expanded = this._expanded === setting ? null : setting;
        this._render();
        break;
      default:
        break;
    }
  }

  _onChange(event) {
    const target = event.target;
    if (target?.dataset?.action !== "select") return;
    // Let go of the list once chosen, so that the card shows what the choice changes.
    target.blur?.();
    this._run(callService(this._hass, "select", "select_option", target.dataset.entity, { option: target.value }));
  }

  /** Starts the chosen program, asking first when a tank the machine doses from is empty. */
  _start() {
    if (!this._roles?.start || this._starting) return;
    if (this._view?.tankWarning) {
      this._openDialog(this._view.tankWarning);
      return;
    }
    this._sendStart(false);
  }

  /** Presses Start, keeping it busy until the integration says whether the machine took the program. */
  _sendStart(confirmed) {
    this._starting = true;
    this._render();
    startProgram(this._hass, this._roles.start, confirmed).then(
      (result) => {
        this._starting = false;
        if (result.status === "confirm") {
          this._render();
          this._openDialog(result.warning);
        } else {
          this._setMessage(null);
        }
      },
      (error) => {
        this._starting = false;
        this._setMessage(error?.message ?? String(error));
      },
    );
  }

  _openDialog(warning) {
    const language = this._hass.locale?.language;
    const dialog = this._root().querySelector("dialog");
    dialog.querySelector(".dialog-title").textContent = t(language, "confirm_title");
    dialog.querySelector(".dialog-text").textContent = t(language, warning);
    dialog.querySelector('[data-dialog="cancel"]').textContent = t(language, "cancel");
    dialog.querySelector('[data-dialog="confirm"]').textContent = t(language, "confirm_start");
    if (!dialog.open) dialog.showModal();
  }

  _closeDialog(confirmed) {
    this._root().querySelector("dialog").close();
    if (confirmed && this._roles?.start && !this._starting) this._sendStart(true);
  }
}

if (!customElements.get("candy-hoover-card")) {
  customElements.define("candy-hoover-card", CandyHooverCard);
}

window.customCards = window.customCards ?? [];
if (!window.customCards.some((card) => card.type === "candy-hoover-card")) {
  window.customCards.push({
    type: "candy-hoover-card",
    name: "Candy and Hoover washing machine",
    description: "Start a program and follow the wash, like the manufacturer's app.",
    documentationURL: "https://github.com/fapgomes/ha-candy-hoover-card",
  });
}

console.info(`%c candy-hoover-card %c ${CARD_VERSION} `, "background:#03a9f4;color:#fff", "");
