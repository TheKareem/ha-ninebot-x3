/** Dashboard card for ha-ninebot-x3. Plain JavaScript, served by the integration itself. */

const CARD = "ninebot-x3-card";
const EDITOR = `${CARD}-editor`;
const PLATFORM = "ha_ninebot_x3";
const STORAGE = `${CARD}-device`;
const DEFAULT_VALUES = 4;
const VERSION = new URL(import.meta.url).searchParams.get("v");
const DOCS = "https://github.com/TheKareem/ha-ninebot-x3#dashboard-card";

// Drawings by device model. Every drawing uses the same proportions, so the labels fit all of them.
const DRAWINGS = {
  "Segway GT3 D": "gt3.svg",
  "Segway GT3": "gt3.svg",
  "Segway GT3 Pro": "gt3.svg",
  "Ninebot MAX G3 / G3 Plus": "max_g3.svg",
  "Ninebot F3 / F3 Pro": "f3.svg",
  "Segway ZT3 Pro": "zt3_pro.svg",
};

// The external battery by drawing. Drawn over the scooter while it is connected.
const BATTERIES = {
  "gt3.svg": "gt3_battery.svg",
  "max_g3.svg": "max_g3_battery.svg",
  "f3.svg": "f3_battery.svg",
};

// Shown below the scooter in this order until values are chosen in the settings, as far as the
// scooter provides them. The numbers are their decimals.
const VALUES = {
  vcu_rleftmileage: 0,
  vcu_rmileage: 0,
  vcu_rridetime: 1,
  bms1_rbmsvolt: 1,
  bms1_rbmsrb: 1,
  cell_delta: 0,
  bms1_rbmscyclecountlt: 0,
  temp_min: 0,
  bms1_power: 0,
  bms1_rbmscur: 1,
  cell_min: 3,
  cell_max: 3,
};

const TEXTS = {
  en: {
    choose: "Choose a scooter",
    none: "No scooter set up yet",
    connected: "Connected",
    disconnected: "Not connected",
    updated: "updated {time}",
    controller: "Controller",
    motor: "Motor",
    external: "External battery",
    fault: "Fault",
    outdated: "New version of this card",
    reload: "Reload",
    device: "Scooter",
    device_help: "Leave empty to choose on the card. A single scooter is selected automatically.",
    values: "Values below the scooter",
    values_help: "The card shows exactly these values in this order. Drag a value to move it.",
  },
  de: {
    choose: "Scooter auswählen",
    none: "Noch kein Scooter eingerichtet",
    connected: "Verbunden",
    disconnected: "Nicht verbunden",
    updated: "aktualisiert {time}",
    controller: "Steuergerät",
    motor: "Motor",
    external: "Zusatzakku",
    fault: "Fehler",
    outdated: "Neue Version dieser Karte",
    reload: "Neu laden",
    device: "Scooter",
    device_help:
      "Leer lassen, um auf der Karte auszuwählen. Ein einzelner Scooter wird automatisch angezeigt.",
    values: "Werte unter dem Scooter",
    values_help:
      "Die Karte zeigt genau diese Werte in dieser Reihenfolge. Zum Verschieben einen Wert ziehen.",
  },
};

const language = (hass) => hass?.locale?.language ?? document.documentElement.lang ?? "en";
const texts = (lang) => TEXTS[lang.startsWith("de") ? "de" : "en"];
const count = (values) => (Array.isArray(values) ? values.length : values);
const available = (state) => state && !["unavailable", "unknown"].includes(state.state);

const STYLE = `
  ha-card { padding: 16px; overflow: hidden; }
  [hidden] { display: none !important; }
  button, select { font: inherit; color: inherit; background: none; border: 0; padding: 0; margin: 0; }
  button { cursor: pointer; text-align: inherit; }
  button:focus-visible, select:focus-visible {
    outline: 2px solid var(--primary-color); outline-offset: 3px; border-radius: 6px;
  }
  header { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
  .title { min-width: 0; }
  .name { font-size: 18px; font-weight: 500; line-height: 24px; overflow: hidden;
    text-overflow: ellipsis; white-space: nowrap; }
  .switch { display: inline-flex; align-items: center; max-width: 100%; position: relative; }
  .switch select { appearance: none; field-sizing: content; cursor: pointer; padding-right: 24px; max-width: 100%;
    font-size: 18px; font-weight: 500; line-height: 24px; text-overflow: ellipsis; }
  .switch ha-icon { position: absolute; right: 0; pointer-events: none;
    --mdc-icon-size: 20px; color: var(--secondary-text-color); }
  option { color: var(--primary-text-color); background: var(--card-background-color); }
  .status { font-size: 13px; line-height: 18px; color: var(--secondary-text-color); }
  .fault { color: var(--error-color); font-weight: 500; }
  .signal { flex: none; width: 28px; height: 28px; color: var(--primary-text-color); }
  .signal svg { display: block; width: 100%; height: 100%; }
  .signal path { fill: none; stroke: currentColor; stroke-width: 2.2; stroke-linecap: round;
    opacity: .2; transition: opacity .3s; }
  .signal circle { fill: currentColor; }
  .signal[data-bars="1"] .b1, .signal[data-bars="2"] :is(.b1, .b2),
  .signal[data-bars="3"] :is(.b1, .b2, .b3) { opacity: 1; }
  .signal[data-bars="1"] { color: var(--warning-color); }
  .signal .off { display: none; }
  .signal[data-bars="0"] { color: var(--secondary-text-color); }
  .signal[data-bars="0"] .off { display: block; opacity: 1; }

  .stage { position: relative; width: min(100%, 340px); aspect-ratio: 98 / 100; margin: 4px auto 0;
    container-type: inline-size; }
  .stage > img { position: absolute; inset: 0; width: 100%; height: 100%; transition: opacity .4s, filter .4s; }
  .away .stage > img { opacity: .65; filter: grayscale(.8); }
  .lines { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
  .lines path { fill: none; stroke: var(--secondary-text-color); stroke-width: 3; opacity: .55; }
  .lines circle { fill: var(--card-background-color); stroke: var(--primary-text-color); stroke-width: 5; }
  .label { position: absolute; line-height: 1.2; }
  .label button { display: block; }
  .soc { width: 100%; }
  .label b { font-weight: 500; font-size: 16px; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .label small { display: block; font-size: 12px; color: var(--secondary-text-color); }
  .battery { left: 41%; bottom: 36%; width: 29%; }
  .battery .level { font-size: 12cqw; line-height: 13cqw; font-weight: 400; letter-spacing: -.02em;
    font-variant-numeric: tabular-nums; white-space: nowrap; }
  .battery .level ha-icon { --mdc-icon-size: 7cqw; color: var(--success-color); }
  .bar { height: 4px; border-radius: 2px; margin: 4px 0 6px;
    background: color-mix(in srgb, var(--primary-text-color) 14%, transparent); }
  .bar i { display: block; height: 100%; border-radius: 2px; transition: width .4s; }
  .external { left: 33%; bottom: 62.5%; min-width: 20%; }
  .external b { display: block; font-size: 6.5cqw; line-height: 7.5cqw; font-weight: 400; }
  .external .bar { margin-bottom: 0; }
  .controller { left: 76%; bottom: 36%; }
  .motor { left: 82%; bottom: 36%; }

  .values { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
    gap: 14px 16px; margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--divider-color); }
  .values button { min-width: 0; }
  .values b { display: block; font-size: 16px; font-weight: 500; line-height: 22px;
    font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
  .values small { display: block; font-size: 12px; line-height: 16px;
    color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  .outdated { display: flex; justify-content: space-between; gap: 12px; margin-top: 16px;
    font-size: 13px; line-height: 18px; color: var(--secondary-text-color); }
  .outdated button { flex: none; font-weight: 500; color: var(--primary-color); }

  .picker { display: flex; align-items: center; gap: 16px; }
  .picker > ha-icon { --mdc-icon-size: 32px; color: var(--secondary-text-color); }
  .picker label { flex: 1; min-width: 0; font-size: 13px; color: var(--secondary-text-color); }
  .picker .field { display: flex; align-items: center; position: relative; margin-top: 6px; }
  .picker select { appearance: none; width: 100%; box-sizing: border-box; cursor: pointer;
    padding: 10px 36px 10px 12px; font-size: 16px; color: var(--primary-text-color);
    border: 1px solid var(--divider-color); border-radius: 10px; text-overflow: ellipsis; }
  .picker .field ha-icon { position: absolute; right: 10px; pointer-events: none; --mdc-icon-size: 20px; }
`;

const SCOOTER = `
  <header>
    <div class="title">
      <div class="name"></div>
      <div class="switch" hidden><select></select><ha-icon icon="mdi:chevron-down"></ha-icon></div>
      <div class="status"><span class="fault" hidden></span><span class="state"></span></div>
    </div>
    <button class="signal">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path class="b3" d="M2.5 9.2a13.6 13.6 0 0 1 19 0"/>
        <path class="b2" d="M5.8 12.8a8.9 8.9 0 0 1 12.4 0"/>
        <path class="b1" d="M9 16.2a4.4 4.4 0 0 1 6 0"/>
        <circle cx="12" cy="19.4" r="1.7"/>
        <path class="off" d="M4 4 20 20"/>
      </svg>
    </button>
  </header>
  <div class="stage">
    <img class="scooter" alt=""><img class="pack" alt="" hidden>
    <svg class="lines" viewBox="90 0 980 1000" aria-hidden="true">
      <g data-for="battery"><path d="M510 838V654"/><circle cx="510" cy="847" r="9"/></g>
      <g data-for="external"><path d="M415 696V385"/><circle cx="415" cy="705" r="9"/></g>
      <g data-for="controller"><path d="M852 778V654"/><circle cx="852" cy="787" r="9"/></g>
      <g data-for="motor"><path d="M914 879V654"/><circle cx="914" cy="888" r="9"/></g>
    </svg>
    <div class="label battery">
      <button class="soc"><span class="level"><span></span><ha-icon icon="mdi:lightning-bolt" hidden></ha-icon></span>
        <div class="bar"><i></i></div></button>
      <button class="temperature"><b></b></button>
    </div>
    <div class="label external"><button><small></small><b></b><div class="bar"><i></i></div></button></div>
    <div class="label controller"><button><b></b><small></small></button></div>
    <div class="label motor"><button><b></b><small></small></button></div>
  </div>
  <div class="values"></div>
`;

const PICKER = `
  <div class="picker"><ha-icon icon="mdi:scooter-electric"></ha-icon>
    <label><span></span><div class="field"><select></select><ha-icon icon="mdi:chevron-down"></ha-icon></div></label>
  </div>
`;

const OUTDATED = `<div class="outdated"><span></span><button></button></div>`;

/** Also without the copies of the service worker, which could bring the old card back. */
async function reload() {
  try {
    for (const name of await caches.keys()) await caches.delete(name);
  } catch {
    // Only secure connections have these copies.
  }
  location.reload();
}

function remembered() {
  try {
    return localStorage.getItem(STORAGE);
  } catch {
    return null;
  }
}

function remember(device) {
  try {
    localStorage.setItem(STORAGE, device);
  } catch {
    // Without storage, the choice lasts until the page is reloaded.
  }
}

function relativeTime(date, lang) {
  const seconds = Math.min(0, (date - Date.now()) / 1000);
  const [unit, size] =
    seconds > -3600 ? ["minute", 60] : seconds > -86400 ? ["hour", 3600] : ["day", 86400];
  return new Intl.RelativeTimeFormat(lang, { numeric: "auto" }).format(
    Math.round(seconds / size),
    unit,
  );
}

function fill(bar, state) {
  const percent = Number(state.state);
  const color = percent > 50 ? "success" : percent > 20 ? "warning" : "error";
  bar.style.cssText = `width:${percent}%;background:var(--${color}-color)`;
}

/** The integration's scooters by device ID, each with its entity IDs by translation key. */
function findScooters(hass) {
  // Translation keys identify the readings independently of language and entity IDs.
  const scooters = new Map();
  for (const entity of Object.values(hass.entities)) {
    if (entity.platform !== PLATFORM || !entity.device_id) continue;
    const device = hass.devices[entity.device_id];
    if (!device) continue;
    if (!scooters.has(device.id)) {
      scooters.set(device.id, { device, name: device.name_by_user || device.name, entities: {} });
    }
    scooters.get(device.id).entities[entity.translation_key] = entity.entity_id;
  }
  return scooters;
}

/** The chosen readings, or as many of the usual ones as a number asks for. */
function chosenKeys(values, entities) {
  return Array.isArray(values)
    ? [...new Set(values)]
    : Object.keys(VALUES)
        .filter((key) => entities[key])
        .slice(0, values);
}

/** Fewer decimals than on the entity page, in the unit chosen in Home Assistant. */
function reading(state, decimals, lang) {
  let value = Number(state.state);
  let unit = state.attributes.unit_of_measurement ?? "";
  if (unit === "s") {
    [value, unit, decimals] = value < 3600 ? [value / 60, "min", 0] : [value / 3600, "h", 1];
  }
  const number = new Intl.NumberFormat(lang, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
  return `${number} ${unit}`.trim();
}

class NinebotX3Card extends HTMLElement {
  static getStubConfig() {
    return { values: DEFAULT_VALUES };
  }

  static getConfigElement() {
    return document.createElement(EDITOR);
  }

  setConfig(config) {
    const values = config.values ?? DEFAULT_VALUES;
    if (!Array.isArray(values) && !(Number.isInteger(values) && values >= 0)) {
      throw new Error("values must be a list of values or a whole number of 0 or more");
    }
    this._config = { ...config, values };
    this._layout = null;
    if (this._hass) this._update();
  }

  set hass(hass) {
    this._hass = hass;
    const running = hass.connected && hass.config.state === "RUNNING";
    if (running && !this._running) this._checkVersion();
    this._running = running;
    if (this._config) this._update();
  }

  /** An open page keeps its card while Home Assistant restarts with a newer one. */
  async _checkVersion() {
    const current = await this._hass.callWS({ type: `${PLATFORM}/card` }).catch(() => null);
    this._outdated = Boolean(current && current.version !== VERSION);
    if (this._config) this._update();
  }

  connectedCallback() {
    // The age of the readings also grows while no state changes.
    this._timer = setInterval(() => this._hass && this._config && this._update(), 60000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
  }

  getCardSize() {
    return 7 + Math.ceil(count(this._config.values) / 2);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  _update() {
    const hass = this._hass;
    const scooters = findScooters(hass);
    // A scooter from the settings that no longer exists is treated as not set.
    const fixed = scooters.has(this._config.device);
    const id = fixed
      ? this._config.device
      : scooters.size === 1
        ? [...scooters.keys()][0]
        : (this._chosen ?? remembered());
    const scooter = scooters.get(id);
    const lang = language(hass);
    const choices = fixed
      ? []
      : [...scooters].map(([value, { name }]) => [value, name]);
    const layout = JSON.stringify([scooter, choices, lang, this._outdated]);
    if (layout !== this._layout) {
      this._layout = layout;
      this._build(scooter, choices, texts(lang));
    }
    if (scooter) this._refresh(scooter.entities, texts(lang), lang);
  }

  _build(scooter, choices, t) {
    const root = this.shadowRoot ?? this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${STYLE}</style><ha-card>${scooter ? SCOOTER : PICKER}${this._outdated ? OUTDATED : ""}</ha-card>`;
    const find = (selector) => root.querySelector(selector);
    if (this._outdated) {
      find(".outdated span").textContent = t.outdated;
      find(".outdated button").textContent = t.reload;
      find(".outdated button").addEventListener("click", reload);
    }
    const select = find("select");
    if (!scooter) {
      const empty = choices.length === 0;
      find("label > span").textContent = empty ? t.none : t.choose;
      find(".field").hidden = empty;
      select.add(new Option("–", "", true, true));
      select.options[0].disabled = true;
    }
    for (const [value, name] of choices) {
      select.add(new Option(name, value, false, value === scooter?.device.id));
    }
    select.setAttribute("aria-label", t.choose);
    select.addEventListener("change", () => {
      this._chosen = select.value;
      remember(select.value);
      this._update();
    });
    if (!scooter) return;

    find(".name").textContent = scooter.name;
    find(".name").hidden = choices.length > 1;
    find(".switch").hidden = choices.length < 2;
    const address = (name) => {
      const url = new URL(name, import.meta.url);
      url.search = new URL(import.meta.url).search;
      return url.href;
    };
    const drawing = DRAWINGS[scooter.device.model] ?? "generic.svg";
    find(".scooter").src = address(drawing);
    this._pack = drawing in BATTERIES;
    if (this._pack) find(".pack").src = address(BATTERIES[drawing]);
    find(".fault").textContent = `${t.fault} · `;
    find(".controller small").textContent = t.controller;
    find(".motor small").textContent = t.motor;
    find(".external small").textContent = t.external;

    const { entities } = scooter;
    this._link(find(".signal"), entities.rssi ?? entities.in_range);
    this._link(find(".soc"), entities.bms1_rbmssoc);
    this._link(find(".temperature"), entities.temp_max);
    this._link(find(".external button"), entities.bms2_rbmssoc);
    this._link(find(".controller button"), entities.vcu_rbodytemp);
    this._link(find(".motor button"), entities.shfw_motor_temperature);
    const list = find(".values");
    for (const key of chosenKeys(this._config.values, entities)) {
      if (!entities[key]) continue;
      const button = document.createElement("button");
      button.dataset.key = key;
      button.append(document.createElement("b"), document.createElement("small"));
      button.lastChild.textContent = this._hass.entities[entities[key]].name ?? key;
      this._link(button, entities[key]);
      list.append(button);
    }
    list.hidden = !list.childElementCount;
  }

  _link(button, entityId) {
    button.addEventListener("click", () => {
      this.dispatchEvent(
        new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }),
      );
    });
  }

  _refresh(entities, t, lang) {
    const hass = this._hass;
    const root = this.shadowRoot;
    const find = (selector) => root.querySelector(selector);
    const state = (key) => hass.states[entities[key]];
    const show = (key) => (available(state(key)) ? hass.formatEntityState(state(key)) : null);
    const measure = (key, decimals = 0) =>
      available(state(key)) ? reading(state(key), decimals, lang) : null;

    // In range means that Home Assistant hears the scooter. It only logs in to read values.
    const connected = state("in_range")?.state === "on";
    const rssi = available(state("rssi")) ? Number(state("rssi").state) : null;
    const bars = !connected ? 0 : rssi === null || rssi >= -65 ? 3 : rssi >= -80 ? 2 : 1;
    const problem = connected && ["busy", "failed", "invalid_auth"].includes(state("status")?.state);
    const parts = [!connected ? t.disconnected : problem ? show("status") : t.connected];
    if ((!connected || problem) && available(state("last_success"))) {
      const age = relativeTime(new Date(state("last_success").state), lang);
      parts.push(t.updated.replace("{time}", age));
    }
    find(".state").textContent = parts.join(" · ");
    find(".fault").hidden = state("fault")?.state !== "on";
    find("ha-card").classList.toggle("away", !connected);
    const signal = find(".signal");
    signal.dataset.bars = bars;
    signal.title = [connected ? t.connected : t.disconnected, show("rssi")]
      .filter(Boolean)
      .join(" · ");
    signal.setAttribute("aria-label", signal.title);

    const label = (name, value) => {
      find(`.label.${name}`).hidden = !value;
      find(`[data-for="${name}"]`).toggleAttribute("hidden", !value);
    };
    // Only scooters with SHFW measure the motor. Both labels share the space above the rear wheel.
    const motor = measure("shfw_motor_temperature");
    find(".motor b").textContent = motor;
    label("motor", motor);
    const controller = motor ? null : measure("vcu_rbodytemp");
    find(".controller b").textContent = controller;
    label("controller", controller);
    const level = show("bms1_rbmssoc");
    const temperature = measure("temp_max");
    find(".soc").hidden = !level;
    find(".level span").textContent = level;
    find(".level ha-icon").hidden = (state("battery_charging") ?? state("charging"))?.state !== "on";
    find(".temperature").hidden = !temperature;
    find(".temperature b").textContent = temperature;
    label("battery", level || temperature);
    if (level) fill(find(".battery .bar i"), state("bms1_rbmssoc"));
    // Its readings are only available while the scooter reports the external battery.
    const external = this._pack ? show("bms2_rbmssoc") : null;
    find(".pack").hidden = !external;
    find(".external b").textContent = external;
    label("external", external);
    if (external) fill(find(".external .bar i"), state("bms2_rbmssoc"));
    const text = (key) => {
      if (!available(state(key))) return "–";
      const { device_class: kind, unit_of_measurement: unit } = state(key).attributes;
      if (key in VALUES || unit === "s") return measure(key, VALUES[key]);
      return kind === "timestamp" ? relativeTime(new Date(state(key).state), lang) : show(key);
    };
    for (const button of root.querySelectorAll(".values button")) {
      button.firstChild.textContent = text(button.dataset.key);
    }
  }
}

class NinebotX3CardEditor extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _render() {
    const hass = this._hass;
    if (!hass || !this._config) return;
    const t = texts(language(hass));
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.addEventListener("value-changed", (event) => this._changed(event));
      this.append(this._form);
    }
    const scooters = findScooters(hass);
    const all = Object.assign({}, ...[...scooters.values()].map(({ entities }) => entities));
    const entities = scooters.get(this._config.device)?.entities ?? all;
    this._shown = chosenKeys(this._config.values ?? DEFAULT_VALUES, entities);

    const name = (key) => hass.entities[entities[key] ?? all[key]]?.name ?? key;
    const usual = Object.keys(VALUES).filter((key) => entities[key]);
    const others = Object.keys(entities)
      .filter((key) => !(key in VALUES) && /^(binary_)?sensor\./.test(entities[key]))
      .sort((a, b) => name(a).localeCompare(name(b), language(hass)));
    // A chosen value that this scooter lacks stays in the list, so that it can be removed.
    const options = [...new Set([...usual, ...others, ...this._shown])].map((key) => ({
      value: key,
      label: name(key),
    }));
    const schema = [
      { name: "device", selector: { device: { filter: { integration: PLATFORM } } } },
      {
        name: "values",
        selector: { select: { multiple: true, reorder: true, mode: "dropdown", options } },
      },
    ];
    // Home Assistant sets hass with every state change. A new schema would close an open list.
    const current = JSON.stringify(schema);
    if (current !== this._schema) {
      this._schema = current;
      this._form.schema = schema;
    }
    this._form.hass = hass;
    this._form.data = { ...this._config, values: this._shown };
    this._form.computeLabel = (field) => t[field.name];
    this._form.computeHelper = (field) => t[`${field.name}_help`];
  }

  _changed(event) {
    event.stopPropagation();
    const config = { ...event.detail.value };
    // Until values are chosen, a number keeps showing the usual ones of each scooter.
    if (JSON.stringify(config.values) === JSON.stringify(this._shown)) {
      config.values = this._config.values ?? DEFAULT_VALUES;
    }
    this._config = config;
    this.dispatchEvent(
      new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }),
    );
    this._render();
  }
}

if (!customElements.get(CARD)) {
  customElements.define(EDITOR, NinebotX3CardEditor);
  customElements.define(CARD, NinebotX3Card);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: "Ninebot X3 scooter",
    description: "Your scooter with its battery, temperatures and connection.",
    preview: true,
    documentationURL: DOCS,
  });
}
