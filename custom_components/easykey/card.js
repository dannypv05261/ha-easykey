/* Dashboard cards for the EasyKey integration, which loads them by itself. */

const PLATFORM = "easykey";
const TAG = "easykey-card";

// `label` matches how the "Last unlocked by" sensor writes the key.
const GROUPS = [
  {
    sensor: "fingerprints",
    type: "fingerprint",
    title: "Fingerprints",
    one: "Fingerprint",
    icon: "mdi:fingerprint",
  },
  {
    sensor: "access_keys",
    type: "card",
    title: "Access keys",
    one: "Access key",
    icon: "mdi:card-account-details-outline",
  },
  {
    sensor: "pin_codes",
    type: "pin",
    title: "PIN codes",
    one: "PIN code",
    icon: "mdi:dialpad",
  },
];
const MODES = [
  ["auto_lock", "Auto-lock", "mdi:lock-clock"],
  ["defence_mode", "Defence Mode", "mdi:shield-home"],
  ["inside_deadlock", "Inside Deadlock", "mdi:lock-plus"],
  ["security_mode", "Security mode", "mdi:shield-key"],
];
const SWITCHES = [
  [
    "push_notifications",
    "Official app notifications",
    "mdi:bell-ring-outline",
    null,
    "This lock only",
  ],
  ["coercion_alert", "Coercion alert", "mdi:alarm-light-outline"],
];

const NOTIFICATIONS = [
  [
    "Door and lock",
    [
      ["alert_left_unlocked", "Door left unlocked", "mdi:lock-clock"],
      ["alert_came_in", "Someone came in", "mdi:home-import-outline"],
      ["alert_went_out", "Someone went out", "mdi:home-export-outline"],
      ["alert_doorbell", "Doorbell", "mdi:doorbell"],
      ["alert_offline", "Lock offline and back online", "mdi:cloud-off-outline"],
      ["alert_battery", "Battery low", "mdi:battery-alert"],
      ["alert_signed_out", "Signed out of EasyKey", "mdi:account-off"],
    ],
  ],
  [
    "Security alarms",
    [
      ["alert_tamper", "Tamper alarm", "mdi:alert-octagon"],
      ["alert_away_mode_alarm", "Defence Mode alarm", "mdi:shield-alert"],
      ["alert_duress", "Duress alarm", "mdi:alarm-light"],
      ["alert_mechanical_key", "Mechanical key used", "mdi:key-alert"],
      ["alert_lockout", "Lock-in warning", "mdi:lock-alert"],
      ["alert_wrong_code", "Wrong code entered", "mdi:dialpad"],
      ["alert_vibration", "Vibration alarm", "mdi:vibrate"],
      ["alert_malfunction", "Malfunction", "mdi:alert-circle"],
    ],
  ],
  [
    "Changes made at the lock",
    [
      ["alert_admin_mode_on", "Lock's settings menu opened", "mdi:cog"],
      ["alert_admin_code_changed", "Admin code changed", "mdi:shield-key"],
      ["alert_key_added", "Key added", "mdi:key-plus"],
      ["alert_key_changed", "Key changed", "mdi:key-change"],
      ["alert_key_deleted", "Key deleted", "mdi:key-remove"],
      ["alert_factory_reset", "Factory reset", "mdi:restore"],
      ["alert_auto_lock_off", "Auto-lock turned off", "mdi:lock-off"],
      ["alert_infrared_off", "Infrared sensor turned off", "mdi:motion-sensor-off"],
      ["alert_vibration_off", "Vibration alarm turned off", "mdi:vibrate-off"],
    ],
  ],
];
// The choices offered next to an alert, and how to show them.
const LIMITS = {
  alert_left_unlocked: [
    "alert_unlocked_minutes",
    [1, 2, 3, 5, 10, 15, 20, 30, 45, 60, 120, 240],
    (value) => `${value} min`,
  ],
  alert_battery: [
    "alert_battery_level",
    [10, 15, 20, 25, 30, 40, 50],
    (value) => `Below ${value}%`,
  ],
};

const DIRECTIONS = {
  in: "mdi:home-import-outline",
  out: "mdi:home-export-outline",
};
const DIRECTION_TIMES = [10, 15, 30, 60, 90, 120, 300];

const INFO = [
  ["owner", "Lock owner", "mdi:crown"],
  ["access", "Home Assistant's access", "mdi:account-key"],
  ["network", "Wi-Fi network", "mdi:router-wireless"],
  ["signal", "Wi-Fi signal", "mdi:wifi"],
  ["ip_address", "IP address", "mdi:ip-network"],
  ["mac_address", "MAC address", "mdi:network-outline"],
  ["voice", "Voice", "mdi:volume-high"],
  ["language", "Language", "mdi:translate"],
];

const WIFI_STEPS = [
  "If the new router can use the same Wi-Fi name, password and security type, " +
    "do that: the lock should reconnect by itself.",
  "Otherwise, stand at the lock with your phone and the lock's admin password. " +
    "The network must be 2.4 GHz.",
  "Sign in to the EasyKey app. This signs Home Assistant out.",
  "Open the lock's settings, choose Change Wi-Fi and follow the steps.",
  "Sign Home Assistant in again.",
];

const ROLES = {
  owner: ["Owner", "mdi:account-key"],
  guest: ["Guest", "mdi:account-arrow-left"],
  unknown: ["Unknown", "mdi:account-question"],
};
const SHARE_STATUS = {
  waiting: "Waiting for them to accept in the EasyKey app",
  accepted: "Has access",
  expired: "Invitation expired",
  left: "Left the lock",
  unknown: "Status unknown",
};

const STYLE = `
  :host {
    --accent: var(--primary-color, #03a9f4);
    --ok: var(--success-color, #43a047);
    --bad: var(--error-color, #db4437);
    --text: var(--primary-text-color, #212121);
    --soft: var(--secondary-text-color, #727272);
    --tile: color-mix(in srgb, var(--text) 5%, transparent);
    --line: color-mix(in srgb, var(--text) 10%, transparent);
  }
  ha-card { overflow: hidden; container-type: inline-size; }
  .content { padding: 16px; display: grid; gap: 20px; color: var(--text); }
  .grow { flex: 1; min-width: 0; overflow-wrap: anywhere; }
  .sub { color: var(--soft); font-size: 0.85em; line-height: 1.4; }

  .hero { --tone: var(--soft); display: flex; flex-wrap: wrap; align-items: center;
    gap: 12px 16px;
    margin: -16px -16px 0; padding: 20px 16px;
    background: linear-gradient(135deg,
      color-mix(in srgb, var(--tone) 22%, transparent),
      color-mix(in srgb, var(--tone) 5%, transparent)); }
  .hero.locked { --tone: var(--ok); }
  .hero.open { --tone: var(--bad); }
  .hero .disc { width: 60px; height: 60px; --mdc-icon-size: 32px;
    background: var(--tone); color: #fff; }
  .hero .state { font-size: 1.5em; font-weight: 600; line-height: 1.2; }
  .title { font-size: 1.25em; font-weight: 600; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; flex-basis: 100%; }
  .chip { display: inline-flex; align-items: center; gap: 4px; padding: 3px 10px;
    border-radius: 999px; font-size: 0.8em; font-weight: 500;
    background: color-mix(in srgb, var(--text) 8%, transparent);
    --mdc-icon-size: 16px; }
  .chip.accent { background: color-mix(in srgb, var(--accent) 20%, transparent); }

  .disc { width: 40px; height: 40px; border-radius: 50%; flex: none;
    display: grid; place-items: center; font-weight: 600; --mdc-icon-size: 22px;
    background: color-mix(in srgb, var(--accent) 16%, transparent);
    color: var(--accent); }
  .disc.bad { background: color-mix(in srgb, var(--bad) 18%, transparent);
    color: var(--bad); }
  .disc.off { background: color-mix(in srgb, var(--text) 8%, transparent);
    color: var(--soft); }

  h3, summary { margin: 0 0 8px; font-size: 0.95em; font-weight: 600; }
  summary { display: flex; align-items: center; gap: 8px; cursor: pointer;
    min-height: 32px; border-radius: 8px; list-style: none; }
  summary::-webkit-details-marker { display: none; }
  summary ha-icon { margin-inline-start: auto; color: var(--soft);
    transition: transform 0.2s; }
  details[open] summary ha-icon { transform: rotate(180deg); }

  .group { background: var(--tile); border-radius: 16px; padding: 4px 12px;
    list-style: none; margin: 0; }
  .row { display: flex; align-items: center; gap: 12px; min-height: 56px; }
  .group > * + * { border-top: 1px solid var(--line); }
  .group .latest { margin: 0 -12px; padding: 0 12px;
    background: color-mix(in srgb, var(--accent) 9%, transparent); }

  .tiles { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .tile { display: flex; align-items: center; gap: 10px; padding: 10px;
    border-radius: 16px; background: var(--tile); min-width: 0; }
  @container (min-width: 640px) {
    .tiles { grid-template-columns: repeat(4, 1fr); }
  }

  button { font: inherit; font-weight: 500; cursor: pointer; min-height: 40px;
    padding: 0 18px; border-radius: 999px; border: none; color: var(--text);
    background: color-mix(in srgb, var(--text) 9%, transparent);
    display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    transition: filter 0.15s, background 0.15s; --mdc-icon-size: 20px; }
  button.primary { background: var(--accent); color: var(--text-primary-color, #fff); }
  button.small { min-height: 34px; padding: 0 14px; font-size: 0.85em; }
  button.icon { width: 40px; padding: 0; flex: none; background: none;
    color: var(--soft); }
  button.wide { width: 100%; min-height: 48px;
    background: color-mix(in srgb, var(--accent) 16%, transparent); }
  button:hover:not(:disabled) { filter: brightness(1.08); }
  button.icon:hover:not(:disabled) {
    background: color-mix(in srgb, var(--text) 9%, transparent); }
  button:disabled { opacity: 0.45; cursor: default; }
  :is(button, input, select, summary):focus-visible {
    outline: 2px solid var(--accent); outline-offset: 2px; }

  form, .panel { display: grid; gap: 14px; padding: 14px 0; }
  .panel { padding: 16px; border-radius: 16px; background: var(--tile); }
  .hero form { flex: 1; padding: 0; }
  label.field { display: grid; gap: 6px; font-size: 0.85em; color: var(--soft); }
  input:not([type="checkbox"]) { font: inherit; font-size: 16px; padding: 12px 14px;
    border-radius: 12px; border: 1px solid var(--soft); color: var(--text);
    background: var(--card-background-color, #fff);
    width: 100%; box-sizing: border-box; }
  input[type="checkbox"] { appearance: none; -webkit-appearance: none; margin: 0;
    width: 46px; height: 26px; border-radius: 999px; flex: none; cursor: pointer;
    position: relative; transition: background 0.2s;
    background: color-mix(in srgb, var(--text) 38%, transparent); }
  input[type="checkbox"]::after { content: ""; position: absolute; top: 3px;
    inset-inline-start: 3px; width: 20px; height: 20px; border-radius: 50%;
    background: #fff; box-shadow: 0 1px 3px #0005; transition: transform 0.2s; }
  input[type="checkbox"]:checked { background: var(--accent); }
  input[type="checkbox"]:checked::after { transform: translateX(20px); }
  input[type="checkbox"]:dir(rtl):checked::after { transform: translateX(-20px); }
  input:disabled { opacity: 0.5; cursor: default; }
  select { font: inherit; font-size: 0.85em; min-height: 34px; padding: 0 8px;
    border-radius: 10px; border: 1px solid var(--line); color: var(--text);
    background: var(--card-background-color, #fff); }
  .count { font-size: 1.25em; font-weight: 600; }
  .group > .row { box-sizing: border-box; padding-top: 8px; padding-bottom: 8px; }
  .group li > .row { padding-top: 8px; padding-bottom: 8px; }
  .stack { display: grid; gap: 16px; }
  h4 { margin: 0 0 8px; font-size: 0.85em; font-weight: 500; color: var(--soft); }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; }
  .error { color: var(--bad); font-size: 0.9em; }
  .notice { display: flex; gap: 12px; align-items: center; padding: 12px;
    border-radius: 16px;
    background: color-mix(in srgb, var(--warning-color, #ffa600) 18%, transparent); }
  .pin { font-size: 2.2em; letter-spacing: 0.14em; font-weight: 600;
    text-align: center; font-variant-numeric: tabular-nums; }
  .steps { margin: 0; padding-inline-start: 20px; display: grid; gap: 8px; }
  .center { text-align: center; justify-content: center; }

  .tabs { display: flex; gap: 4px; margin: 12px 16px; padding: 4px;
    border-radius: 999px; background: var(--tile); }
  [hidden] { display: none !important; }
  .tabs button { flex: 1; padding: 0 10px; background: none; color: var(--soft); }
  .tabs button[aria-selected="true"] { background: var(--accent);
    color: var(--text-primary-color, #fff); }
  @container (max-width: 480px) {
    .tabs button { flex-direction: column; gap: 2px; min-height: 52px; padding: 0 2px;
      font-size: 0.8em; border-radius: 16px; }
    .tabs { border-radius: 20px; }
  }
  /* A card inside a tab gives up its own frame and title. */
  [role="tabpanel"]:not([hidden]) { display: block; --ha-card-border-width: 0;
    --ha-card-border-radius: 0; --ha-card-box-shadow: none;
    --ha-card-background: transparent; }
  :host([role="tabpanel"]) .title { display: none; }
  @media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
`;

/* Text always goes in as text nodes, so names cannot inject HTML. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined));
  return node;
}

function icon(name) {
  const node = document.createElement("ha-icon");
  node.icon = name;
  node.setAttribute("aria-hidden", "true");
  return node;
}

function disc(content, className = "") {
  return el("div", { className: `disc ${className}` }, content);
}

function schedule(key) {
  if (key.schedule === "always") return null;
  const show = (value) => {
    if (!value) return "?";
    return key.schedule === "period"
      ? value.slice(0, 16).replace("T", " ")
      : String(value);
  };
  const prefix = key.schedule === "weekly" ? "Weekly" : "Limited";
  return `${prefix}: ${show(key.start)} to ${show(key.end)}`;
}

/* When a key last opened the door, on the lock's clock like the history. */
function lastUsed(key) {
  if (!key.last_used) return "No use seen yet";
  const day = key.last_used.slice(0, 10);
  const time = key.last_used.slice(11, 16);
  if (day === dayOf(key.last_used)) return `Last used today at ${time}`;
  if (day === dayOf(key.last_used, 1)) return `Last used yesterday at ${time}`;
  const date = new Date(`${day}T00:00:00Z`).toLocaleDateString([], {
    day: "numeric",
    month: "short",
    year: day.slice(0, 4) === dayOf(key.last_used).slice(0, 4) ? undefined : "numeric",
    timeZone: "UTC",
  });
  return `Last used ${date} at ${time}`;
}

/* What the cards share: finding the lock, drawing and calling actions. */
const FORM = "form, .confirm";

const asking = new Map();

/* What a user who is not an administrator may do; the tabs share one request. */
function askPermissions(hass, device) {
  if (!asking.has(device)) {
    asking.set(
      device,
      hass
        .callWS({ type: `${PLATFORM}/permissions`, device_id: device })
        .catch(() => null)
        .finally(() => asking.delete(device))
    );
  }
  return asking.get(device);
}

class EasyKeyCard extends HTMLElement {
  constructor() {
    super();
    this._allowed = null; // { pin, manage }
    this._askedFor = null;
    // The frame stays: a new ha-card cannot hold focus until it has drawn itself.
    this._content = el("div", { className: "content" });
    this.attachShadow({ mode: "open" }).append(
      el("style", {}, STYLE),
      el("ha-card", {}, this._content)
    );
  }

  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    return {
      schema: [
        {
          name: "device_id",
          selector: {
            device: {
              integration: PLATFORM,
              entity: [{ domain: "binary_sensor" }],
            },
          },
        },
      ],
      computeLabel: () => "Lock (empty for the first one)",
    };
  }

  setConfig(config) {
    this._config = config;
    this._seen = null;
    if (this._hass) this.hass = this._hass;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._config) return;
    this._find();
    this._ask();
    const seen = [
      hass.user?.is_admin,
      this._allowed,
      hass.devices?.[this._device],
      ...this._watched.map((id) => hass.states[id]),
    ];
    const same =
      this._seen?.length === seen.length &&
      seen.every((value, i) => value === this._seen[i]);
    if (same) return;
    this._seen = seen;
    // Redrawing would throw away what is being typed.
    if (!this._form) this._render();
  }

  connectedCallback() {
    // An administrator may have changed this since the card was last shown.
    this._askedFor = null;
    if (this._hass) this.hass = this._hass;
  }

  async _ask() {
    const device = this._device;
    if (this._isAdmin || !this.isConnected || !device || device === this._askedFor) return;
    this._askedFor = device;
    const allowed = await askPermissions(this._hass, device);
    if (device !== this._device) return;
    this._allowed = allowed;
    this.hass = this._hass;
  }

  get _isAdmin() {
    return Boolean(this._hass?.user?.is_admin);
  }

  /* Only decides what is shown; the integration checks every change itself. */
  _may(permission) {
    return this._isAdmin || Boolean(this._allowed?.[permission]);
  }

  _find() {
    const { entities = {}, devices = {}, states } = this._hass;
    const own = Object.values(entities).filter((e) => e.platform === PLATFORM);
    const chosen =
      this._config.device_id ||
      own.find((e) => e.translation_key === "last_activity")?.device_id;
    // The alerts are a device under the lock.
    const lockOf = (id) => devices[id]?.parent_device_id ?? id;
    const device = lockOf(chosen);
    if (device !== this._device) {
      this._allowed = null;
      this._askedFor = null;
    }
    this._device = device;
    const entries = devices[this._device]?.config_entries ?? [];
    const account = (e) =>
      devices[e.device_id]?.config_entries?.some((id) => entries.includes(id));
    const byKey = (list) =>
      Object.fromEntries(
        list
          .filter((e) => e.translation_key)
          .map((e) => [e.translation_key, e.entity_id])
      );
    const mine = own.filter((e) => lockOf(e.device_id) === this._device);
    const battery = mine.find(
      (e) => states[e.entity_id]?.attributes.device_class === "battery"
    );
    const shared = byKey(own.filter(account));
    this._ids = {
      ...byKey(mine),
      signed_in_on: shared.signed_in_on,
      sign_out: shared.sign_out,
      account_notifications: shared.account_notifications,
      own_devices: shared.own_devices,
      guest_devices: shared.guest_devices,
      battery: battery?.entity_id,
    };
    this._watched = Object.values(this._ids).filter(Boolean);
  }

  _state(key) {
    return this._hass.states[this._ids[key]];
  }

  _value(key) {
    const state = this._state(key);
    return state && !["unknown", "unavailable"].includes(state.state)
      ? state.state
      : null;
  }

  _text(key) {
    return this._value(key) === null
      ? null
      : this._hass.formatEntityState(this._state(key));
  }

  async _call(service, data = {}, response = false) {
    const result = await this._hass.callWS({
      type: "call_service",
      domain: PLATFORM,
      service,
      service_data: { device_id: this._device, ...data },
      return_response: response,
    });
    return result.response;
  }

  _render() {
    if (!this._hass || !this._config) return;
    const focused = this.shadowRoot.activeElement?.dataset.focus;
    let parts = this._draw();
    const hasForm = (part) =>
      part instanceof Element &&
      (part.matches(FORM) || Boolean(part.querySelector(FORM)));
    // Nothing redraws while a form is open, so one that is not shown would freeze the card.
    if (this._form && !parts.some(hasForm)) {
      const { error } = this._form;
      this._form = null;
      parts = this._draw();
      if (error) parts.unshift(el("div", { className: "error", role: "alert" }, error));
    }
    this._content.replaceChildren(...parts);
    if (focused) this._focus(`[data-focus="${focused}"]`);
  }

  _draw() {
    return this._hass.devices?.[this._device]
      ? this._parts().filter(Boolean)
      : ["No EasyKey lock found."];
  }

  _focus(selector) {
    this.shadowRoot.querySelector(selector)?.focus();
  }

  _notReady() {
    // Without a value the integration did not start, which is not a sign-out.
    const away = !["home_assistant", null].includes(this._value("signed_in_on"));
    return el(
      "div",
      { className: "notice", role: "status" },
      icon("mdi:cloud-off-outline"),
      el(
        "div",
        { className: "grow" },
        away
          ? "Home Assistant is signed out of EasyKey."
          : "The lock is unavailable right now."
      ),
      away && this._isAdmin
        ? el(
            "button",
            { className: "primary", type: "button", onclick: () => this._openIntegration() },
            "Sign in"
          )
        : null
    );
  }

  /* Passwords are entered in Home Assistant's own forms, not in a card. */
  _openIntegration() {
    history.pushState(null, "", `/config/integrations/integration/${PLATFORM}`);
    window.dispatchEvent(
      new CustomEvent("location-changed", { detail: { replace: false } })
    );
  }
}

/* A card with switches, and with forms that stay open while the lock reports news. */
class EasyKeyFormCard extends EasyKeyCard {
  constructor() {
    super();
    this._form = null; // { id, kind, group, key, error, busy, values }
  }

  _open(form) {
    this._form = { values: {}, ...form };
    this._render();
    this._focus("form input, .confirm .cancel");
  }

  _close() {
    const { id } = this._form;
    this._form = null;
    this._render();
    this._focus(`[data-focus="${id}"]`);
  }

  /* Runs a call for the open form, and closes the form if it worked. */
  async _submit(action) {
    const form = this._form;
    if (!form || form.busy) return;
    form.busy = true;
    form.error = null;
    this._render();
    try {
      await action();
      if (this._form === form) this._close();
    } catch (err) {
      form.busy = false;
      form.error = err?.message || "Something went wrong";
      if (this._form !== form) return;
      this._render();
      this._focus("form input, .confirm .cancel");
    }
  }

  async _toggle(key, on, box) {
    box.disabled = true;
    try {
      await this._hass.callService("switch", on ? "turn_on" : "turn_off", {
        entity_id: this._ids[key],
      });
    } catch {
      // Home Assistant shows the error itself.
    }
    if (!this._form) this._render();
    else {
      box.disabled = false;
      box.checked = this._value(key) === "on";
    }
  }

  _switch(key, name, symbol, extra = null, note = null, action = null) {
    const on = this._value(key) === "on";
    return el(
      "div",
      { className: "row" },
      disc(icon(symbol), on ? "" : "off"),
      el(
        "div",
        { className: "grow" },
        el("div", {}, name),
        note ? el("div", { className: "sub" }, note) : null
      ),
      on ? extra : null,
      action,
      el("input", {
        type: "checkbox",
        role: "switch",
        "aria-label": name,
        "data-focus": key,
        checked: on,
        disabled: !this._canEdit || this._state(key).state === "unavailable",
        onchange: (event) => this._toggle(key, event.target.checked, event.target),
      })
    );
  }

  _confirm(question, label, action) {
    const { busy, error } = this._form;
    return el(
      "div",
      { className: "panel confirm" },
      el("div", {}, question),
      error ? el("div", { className: "error", role: "alert" }, error) : null,
      el(
        "div",
        { className: "actions" },
        el(
          "button",
          {
            className: "primary",
            type: "button",
            disabled: Boolean(busy),
            onclick: () => this._submit(action),
          },
          busy ? "Working…" : label
        ),
        el(
          "button",
          {
            className: "cancel",
            type: "button",
            disabled: Boolean(busy),
            onclick: () => this._close(),
          },
          "Cancel"
        )
      )
    );
  }
}

class EasyKeyLockCard extends EasyKeyFormCard {
  constructor() {
    super();
    this._pin = null;
    this._opened = new Set();
    this._sharing = null; // { role, owner, people } or { error }
    this._sharingRun = 0;
    this._mine = null; // { muted, phones, pending, error }, of the user who looks at it
    this._mineRun = 0;
  }

  getCardSize() {
    return 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  disconnectedCallback() {
    clearTimeout(this._pinTimer);
    this._pin = null;
    this._form = null;
    this._seen = null;
    this._sharingRun += 1;
    this._sharing = null;
    this._opened.delete("sharing");
    this._forgetMine();
  }

  setConfig(config) {
    // Another lock has other people.
    this._sharingRun += 1;
    this._sharing = null;
    this._opened?.delete("sharing");
    this._forgetMine();
    super.setConfig(config);
  }

  /* ---- drawing ---- */

  _parts() {
    const ready = this._state("lock")?.state !== "unavailable";
    this._canEdit = ready && this._may("manage");
    return [
      this._header(),
      ready ? null : this._notReady(),
      ready && this._may("pin") ? this._temporaryPin() : null,
      ready ? this._switches() : null,
      ready ? this._notifications() : null,
      ready ? this._myAlerts() : null,
      ...(ready ? GROUPS.map((group) => this._keys(group)) : []),
      this._canEdit ? this._sharingSection() : null,
      ready ? this._modes() : null,
      ready ? this._about() : null,
      ready ? this._wifiHelp() : null,
      ready && !this._canEdit
        ? el(
            "div",
            { className: "sub" },
            "An administrator can allow you to change settings and names."
          )
        : null,
    ];
  }

  _header() {
    const device = this._hass.devices[this._device];
    const name = device.name_by_user || device.name || "EasyKey lock";
    const lock = this._value("lock");
    const tone = { on: "open", off: "locked" }[lock] ?? "";
    const mark = disc(icon(lock === "on" ? "mdi:lock-open-variant" : "mdi:lock"));
    if (this._form?.id === "lock") {
      return el(
        "div",
        { className: `hero ${tone}` },
        this._nameForm("Lock name", (value) =>
          this._call("rename_lock", { name: value })
        )
      );
    }
    const battery = this._text("battery");
    const who =
      this._value("last_unlocked_name") ?? this._value("last_unlocked_by");
    return el(
      "div",
      { className: `hero ${tone}` },
      mark,
      el(
        "div",
        { className: "grow" },
        el("div", { className: "state" }, this._text("lock") ?? "State unknown"),
        el("div", { className: "sub" }, name)
      ),
      this._editButton("lock", "Rename lock", () =>
        this._open({ id: "lock", values: { name: device.name ?? "" } })
      ),
      el(
        "div",
        { className: "chips" },
        battery
          ? el(
              "span",
              { className: "chip" },
              icon("mdi:battery"),
              `Battery ${battery}`
            )
          : null,
        who
          ? el(
              "span",
              { className: "chip" },
              icon("mdi:account-check"),
              `Last unlocked by ${who}`
            )
          : null
      )
    );
  }

  _editButton(id, label, onclick) {
    if (!this._canEdit) return null;
    return el(
      "button",
      {
        className: "icon",
        type: "button",
        title: label,
        "aria-label": label,
        "data-focus": id,
        disabled: Boolean(this._form),
        onclick,
      },
      icon("mdi:pencil")
    );
  }

  _keys(group) {
    const keys = this._state(group.sensor)?.attributes.keys;
    if (!keys) return null;
    return this._fold(
      group.sensor,
      [group.title, el("span", { className: "chip" }, String(keys.length))],
      keys.length
        ? el(
            "ul",
            { className: "group" },
            keys.map((key) => el("li", {}, this._key(group, key)))
          )
        : el("div", { className: "sub" }, "None yet. They are added at the lock.")
    );
  }

  /* A section that starts closed, and stays as it is when the card redraws. */
  _fold(id, title, content, onopen = null) {
    return el(
      "details",
      {
        open: this._opened.has(id),
        ontoggle: (event) => {
          // A redraw makes a new element, which reports being open again.
          const opened = event.target.open && !this._opened.has(id);
          this._opened[event.target.open ? "add" : "delete"](id);
          if (opened) onopen?.();
        },
      },
      el("summary", { "data-focus": id }, title, icon("mdi:chevron-down")),
      content
    );
  }

  _key(group, key) {
    const id = `${group.type}-${key.number}`;
    const label = `${group.one} ${key.number}`;
    if (this._form?.id === id) {
      return this._form.kind === "coercion"
        ? this._coercionForm(group, key, label)
        : this._keyForm(group, key, label);
    }
    const latest =
      this._value("last_unlocked_by") === `${group.one} ${key.number}`;
    const details = [key.name ? label : "No name yet", schedule(key)];
    return el(
      "div",
      { className: `row ${latest ? "latest" : ""}` },
      disc(icon(group.icon), key.name ? "" : "off"),
      el(
        "div",
        { className: "grow" },
        el("div", {}, key.name || label),
        el("div", { className: "sub" }, details.filter(Boolean).join(" · ")),
        el("div", { className: "sub" }, lastUsed(key))
      ),
      latest ? el("span", { className: "chip accent" }, "Latest") : null,
      this._editButton(id, `Edit ${key.name || label}`, () =>
        this._open({ id, kind: "name", values: { name: key.name ?? "" } })
      )
    );
  }

  _field(name, label, props = {}) {
    const form = this._form;
    return el(
      "label",
      { className: "field" },
      label,
      el("input", {
        value: form.values[name] ?? "",
        disabled: Boolean(form.busy),
        autocomplete: "off",
        "data-focus": `field-${name}`,
        oninput: (event) => {
          form.values[name] = event.target.value;
        },
        ...props,
      })
    );
  }

  _formBase(save, fields, extra = []) {
    const { busy, error } = this._form;
    return el(
      "form",
      {
        onsubmit: (event) => {
          event.preventDefault();
          this._submit(save);
        },
      },
      fields,
      error ? el("div", { className: "error", role: "alert" }, error) : null,
      el(
        "div",
        { className: "actions" },
        el(
          "button",
          { className: "primary", type: "submit", disabled: Boolean(busy) },
          busy ? "Working…" : (this._form.submit ?? "Save")
        ),
        el(
          "button",
          { type: "button", disabled: Boolean(busy), onclick: () => this._close() },
          "Cancel"
        ),
        extra
      )
    );
  }

  _nameForm(label, save, extra) {
    const form = this._form;
    return this._formBase(
      () => {
        const name = (form.values.name ?? "").trim();
        if (!name) throw new Error("Enter a name first.");
        return save(name);
      },
      [this._field("name", label, { required: true, maxLength: 64 })],
      extra
    );
  }

  _keyForm(group, key, label) {
    return this._nameForm(
      `Name for ${label}`,
      (name) =>
        this._call("rename_key", {
          key_type: group.type,
          number: key.number,
          name,
        }),
      [
        el(
          "button",
          {
            type: "button",
            disabled: Boolean(this._form.busy),
            onclick: () => this._openCoercion(group, key),
          },
          "Coercion alert…"
        ),
      ]
    );
  }

  async _openCoercion(group, key) {
    const form = this._form;
    form.busy = true;
    form.error = null;
    this._render();
    try {
      const { alerts } = await this._call("get_coercion_alerts", {}, true);
      if (this._form !== form) return;
      const alert = alerts.find(
        (a) => a.key_type === group.type && a.number === key.number
      );
      this._open({
        id: form.id,
        kind: "coercion",
        exists: Boolean(alert),
        values: {
          by: alert?.country_code == null ? "email" : "phone",
          email: alert?.country_code == null ? alert?.account : "",
          phone: alert?.country_code == null ? "" : alert.account,
          country_code: alert?.country_code ?? "",
          name: alert?.name,
          address: alert?.address,
        },
      });
    } catch (err) {
      form.busy = false;
      form.error = err?.message || "Something went wrong";
      if (this._form === form) this._render();
    }
  }

  _coercionForm(group, key, label) {
    const form = this._form;
    const target = { key_type: group.type, number: key.number };
    const byPhone = form.values.by === "phone";
    const choice = (by, text) =>
      el(
        "button",
        {
          className: `small ${form.values.by === by ? "primary" : ""}`,
          type: "button",
          "aria-pressed": String(form.values.by === by),
          "data-focus": `by-${by}`,
          disabled: Boolean(form.busy),
          onclick: () => {
            form.values.by = by;
            this._render();
          },
        },
        text
      );
    const save = () => {
      const data = { ...target };
      const contact = byPhone ? ["country_code", "phone"] : ["email"];
      for (const name of [...contact, "name", "address"]) {
        const value = (form.values[name] ?? "").trim();
        if (value) data[name] = value;
      }
      return this._call("set_coercion_alert", data);
    };
    return this._formBase(
      save,
      [
        el("div", {}, `Coercion alert for ${key.name || label}`),
        el(
          "div",
          { className: "sub" },
          "Opening the door with this key alerts someone else in their EasyKey " +
            "app. Use a key you don't normally use, and an EasyKey account other " +
            "than this one. The Coercion alert switch must be on."
        ),
        el(
          "div",
          { className: "actions", role: "group", "aria-label": "Their EasyKey account" },
          choice("email", "Email"),
          choice("phone", "Phone number")
        ),
        ...(byPhone
          ? [
              this._field("country_code", "Country code, such as 65", {
                type: "tel",
                required: true,
                maxLength: 5,
              }),
              this._field("phone", "Their EasyKey phone number", {
                type: "tel",
                required: true,
                maxLength: 24,
              }),
            ]
          : [
              this._field("email", "Their EasyKey email", {
                type: "email",
                required: true,
              }),
            ]),
        this._field("name", "Your name (optional)"),
        this._field("address", "Your address (optional)"),
      ],
      form.exists
        ? [
            el(
              "button",
              {
                type: "button",
                disabled: Boolean(form.busy),
                onclick: () =>
                  this._submit(() => this._call("remove_coercion_alert", target)),
              },
              "Remove alert"
            ),
          ]
        : []
    );
  }

  _modes() {
    const shown = MODES.filter(([key]) => this._value(key) !== null);
    if (!shown.length) return null;
    return el(
      "section",
      {},
      el("h3", {}, "Modes"),
      el(
        "div",
        { className: "tiles" },
        shown.map(([key, name, symbol]) =>
          el(
            "div",
            { className: "tile" },
            disc(icon(symbol), this._value(key) === "on" ? "" : "off"),
            el(
              "div",
              { className: "grow" },
              el("div", {}, name),
              el("div", { className: "sub" }, this._text(key))
            )
          )
        )
      ),
      el(
        "div",
        { className: "sub", style: "margin-top: 8px" },
        "Modes can only be changed at the lock."
      )
    );
  }

  _switches() {
    const shown = SWITCHES.filter(([key]) => this._state(key));
    return el(
      "section",
      {},
      el("h3", {}, "Settings"),
      el(
        "div",
        { className: "group" },
        this._direction(),
        shown.map((row) => this._switch(...row))
      )
    );
  }

  _direction() {
    const now = this._value("direction");
    if (now === null) return null;
    const { user } = this._state("direction").attributes;
    const who = user ?? this._value("last_unlocked_by");
    const details = DIRECTIONS[now]
      ? [this._text("direction"), who]
      : ["Nobody just now"];
    return el(
      "div",
      { className: "row" },
      disc(icon(DIRECTIONS[now] ?? "mdi:door"), DIRECTIONS[now] ? "" : "off"),
      el(
        "div",
        { className: "grow" },
        el("div", {}, "In or out"),
        el("div", { className: "sub" }, details.filter(Boolean).join(" · "))
      ),
      this._number(
        "direction_timeout",
        DIRECTION_TIMES,
        (seconds) => `${seconds} s`,
        "Show in or out for"
      )
    );
  }

  _allOff() {
    return el(
      "button",
      {
        className: "small",
        type: "button",
        "data-focus": "alerts-off",
        onclick: (event) => this._toggle("alert_all", false, event.currentTarget),
      },
      "Turn all off"
    );
  }

  _notifications() {
    const groups = NOTIFICATIONS.map(([title, rows]) => [
      title,
      rows.filter(([key]) => this._state(key)),
    ]).filter(([, rows]) => rows.length);
    if (!this._state("ha_alerts")) return null;
    const inUse = this._value("ha_alerts") === "on";
    const rows = groups.flatMap(([, list]) => list);
    const on = rows.filter(([key]) => this._value(key) === "on").length;
    return this._fold(
      "notifications",
      [
        "Home Assistant notifications",
        el("span", { className: "chip" }, inUse ? `${on} on` : "Off"),
      ],
      el(
        "div",
        { className: "stack" },
        el(
          "div",
          { className: "group" },
          this._switch(
            "ha_alerts",
            "HA Alerts",
            "mdi:bell-cog",
            null,
            inUse
              ? "Turning this off removes all alerts and their settings below"
              : "Turn on to get every alert your lock supports"
          )
        ),
        inUse ? this._phones(this._state("ha_alerts").attributes.phones) : null,
        inUse && this._state("alert_all")
          ? el(
              "div",
              { className: "group" },
              this._switch(
                "alert_all",
                "All alerts",
                "mdi:bell-ring",
                null,
                `${on} of ${rows.length} on`,
                // The switch is off until all are on, so it cannot do this at once.
                this._canEdit && on && on < rows.length ? this._allOff() : null
              )
            )
          : null,
        inUse ? this._quiet() : null,
        (inUse ? groups : []).map(([title, list]) =>
          el(
            "div",
            {},
            el("h4", {}, title),
            el(
              "div",
              { className: "group" },
              list.flatMap((row) =>
                row[0] === "alert_came_in"
                  ? this._cameIn(row)
                  : this._switch(...row, this._limit(row[0]))
              )
            )
          )
        )
      )
    );
  }

  _forgetMine() {
    this._mineRun += 1;
    this._mine = null;
    this._opened?.delete("mine");
  }

  _askMine(change = {}) {
    const type = `${PLATFORM}/my_alerts`;
    return this._hass.callWS({ type, device_id: this._device, ...change });
  }

  /* Reads what this user turned off for themselves. */
  async _loadMine() {
    const run = ++this._mineRun;
    let mine;
    try {
      const { muted, phones } = await this._askMine();
      mine = { muted: new Set(muted), phones };
    } catch (err) {
      mine = { ...this._mine, error: err?.message || "Something went wrong" };
    }
    if (run !== this._mineRun) return;
    this._mine = { ...mine, pending: new Map() };
    this._drawMine();
  }

  /* Several can be on their way at once, and each can fail on its own. */
  async _changeMine(alert, on) {
    const run = this._mineRun;
    const mine = this._mine;
    mine.pending.set(alert, on);
    mine.error = null;
    try {
      const { muted, phones } = await this._askMine({ change: { [alert]: on } });
      mine.muted = new Set(muted);
      mine.phones = phones;
    } catch (err) {
      mine.error = err?.message || "Something went wrong";
    }
    mine.pending.delete(alert);
    if (run === this._mineRun) this._drawMine();
  }

  _drawMine() {
    if (!this._form) {
      this._render();
      return;
    }
    // Only this list, as a redraw would disturb the open form.
    const focused = this.shadowRoot.activeElement?.dataset.focus;
    this.shadowRoot.querySelector("[data-mine]")?.replaceWith(this._mineList());
    if (focused) this._focus(`[data-focus="${focused}"]`);
  }

  _myAlerts() {
    if (this._value("ha_alerts") !== "on") return null;
    return this._fold("mine", "My alerts", this._mineList(), () => this._loadMine());
  }

  _mineList() {
    const sent = NOTIFICATIONS.flatMap(([, rows]) => rows).filter(
      ([key]) => this._value(key) === "on"
    );
    const { muted, phones, pending, error } = this._mine ?? {};
    const problem = error
      ? el("div", { className: "error", role: "alert" }, error)
      : null;
    if (!muted) {
      const waiting = problem ?? el("div", { className: "sub" }, "Loading…");
      return el("div", { "data-mine": "" }, waiting);
    }
    const none = this._isAdmin
      ? "None of your own devices gets alerts yet. Choose them under Home Assistant " +
        "notifications."
      : "None of your own devices gets alerts yet. An administrator can choose them.";
    return el(
      "div",
      { className: "stack", "data-mine": "" },
      problem,
      phones ? null : el("div", { className: "notice" }, none),
      el(
        "div",
        { className: "sub" },
        "Turn off what you do not want on your own devices. Others still get it."
      ),
      sent.length
        ? el(
            "div",
            { className: "group" },
            sent.map(([key, name, symbol]) => {
              const alert = key.replace("alert_", "");
              const on = pending.get(alert) ?? !muted.has(alert);
              return el(
                "label",
                { className: "row" },
                disc(icon(symbol), on ? "" : "off"),
                el("span", { className: "grow" }, name),
                el("input", {
                  type: "checkbox",
                  role: "switch",
                  "aria-label": `${name}, for me`,
                  "data-focus": `mine-${alert}`,
                  checked: on,
                  disabled: pending.has(alert),
                  onchange: (event) => {
                    event.target.disabled = true;
                    this._changeMine(alert, event.target.checked);
                  },
                })
              );
            })
          )
        : el("div", { className: "sub" }, "No alert is turned on for this home.")
    );
  }

  _quiet() {
    if (!this._state("alert_quiet_hours")) return null;
    const on = this._value("alert_quiet_hours") === "on";
    return el(
      "div",
      { className: "group" },
      this._switch(
        "alert_quiet_hours",
        "Quiet hours",
        "mdi:bell-sleep",
        null,
        "Alerts arrive without a sound"
      ),
      on
        ? el(
            "div",
            { className: "row" },
            disc(icon("mdi:clock-outline")),
            el("span", { className: "grow" }, "From"),
            this._time("alert_quiet_start", "Quiet from"),
            "to",
            this._time("alert_quiet_end", "Quiet until")
          )
        : null,
      on
        ? this._switch(
            "alert_alarms_ring",
            "Security alarms still ring",
            "mdi:alarm-light"
          )
        : null
    );
  }

  _time(key, label) {
    const current = (this._value(key) ?? "").slice(0, 5);
    const halfHours = [...Array(48)].map(
      (_, i) => `${String(i >> 1).padStart(2, "0")}:${i % 2 ? "30" : "00"}`
    );
    return el(
      "select",
      {
        "aria-label": label,
        disabled: !this._canEdit,
        "data-focus": key,
        onchange: async (event) => {
          try {
            await this._hass.callService("time", "set_value", {
              entity_id: this._ids[key],
              time: `${event.target.value}:00`,
            });
          } catch {
            // Home Assistant shows the error itself.
          }
          // A failed change must not leave the choice it did not save.
          if (!this._form) this._render();
        },
      },
      [...new Set([...halfHours, current])]
        .sort()
        .map((value) => el("option", { value, selected: value === current }, value))
    );
  }

  /* The integration's settings, which Home Assistant opens to administrators only. */
  async _settings(phones) {
    const path = "config/config_entries/options/flow";
    const device = this._hass.devices[this._device];
    const flow = await this._hass.callApi("POST", path, {
      handler: device.primary_config_entry ?? device.config_entries[0],
    });
    if (phones) {
      // The same form also holds the permissions, which a missing field would reset.
      const current = flow.data_schema
        .filter(({ description }) => description?.suggested_value !== undefined)
        .map(({ name, description }) => [name, description.suggested_value]);
      await this._hass.callApi("POST", `${path}/${flow.flow_id}`, {
        ...Object.fromEntries(current),
        phones,
      });
      return null;
    }
    await this._hass.callApi("DELETE", `${path}/${flow.flow_id}`);
    const field = flow.data_schema.find(({ name }) => name === "phones");
    return field?.description?.suggested_value ?? [];
  }

  async _choosePhones(button) {
    button.disabled = true;
    const form = { id: "phones", values: { phones: null } };
    try {
      form.values.phones = new Set(await this._settings());
    } catch (err) {
      form.error = err?.body?.message || err?.message || "Something went wrong";
    }
    if (this.isConnected && !this._form) this._open(form);
    else button.disabled = false;
  }

  _phonesForm() {
    const { busy, error, values } = this._form;
    if (!values.phones) {
      // Saving without knowing the current choice would clear it.
      return el(
        "div",
        { className: "panel confirm" },
        el("div", { className: "error", role: "alert" }, error),
        el(
          "div",
          { className: "actions" },
          el(
            "button",
            { className: "cancel", type: "button", onclick: () => this._close() },
            "Close"
          )
        )
      );
    }
    const phones = Object.values(this._hass.devices)
      .filter((device) => device.identifiers?.some(([domain]) => domain === "mobile_app"))
      .map((device) => [device.id, device.name_by_user || device.name || "Device"])
      .sort(([, a], [, b]) => a.localeCompare(b));
    const save = () =>
      this._settings(phones.map(([id]) => id).filter((id) => values.phones.has(id)));
    return el(
      "div",
      { className: "panel" },
      this._formBase(save, [
        el("div", {}, "Send alerts to"),
        phones.length
          ? el(
              "div",
              { className: "group" },
              phones.map(([id, name]) =>
                el(
                  "label",
                  { className: "row" },
                  disc(icon("mdi:devices"), ""),
                  el("span", { className: "grow" }, name),
                  el("input", {
                    type: "checkbox",
                    role: "switch",
                    "aria-label": name,
                    "data-focus": `phone-${id}`,
                    checked: values.phones.has(id),
                    disabled: Boolean(busy),
                    onchange: (event) =>
                      values.phones[event.target.checked ? "add" : "delete"](id),
                  })
                )
              )
            )
          : el(
              "div",
              { className: "sub" },
              "No device found. Install the Home Assistant app on the device and sign in " +
                "there, then open this again."
            ),
      ])
    );
  }

  /* The keys left out are saved, so that a key added later gives an alert. */
  _cameIn(row) {
    if (this._form?.id === "people") return [this._switch(...row), this._peopleForm()];
    const ignored = this._state(row[0]).attributes.ignored_keys;
    if (!ignored) return this._switch(...row);
    const choose = el(
      "button",
      {
        className: "small",
        type: "button",
        disabled: Boolean(this._form),
        "data-focus": "people",
        onclick: () =>
          this._open({
            id: "people",
            values: { before: new Set(ignored), ignored: new Set(ignored) },
          }),
      },
      "Choose people"
    );
    const people = this._keyHolders().filter(([ids]) =>
      ids.some((id) => ignored.includes(id))
    ).length;
    const note = people ? `Everyone except ${people}` : "Everyone";
    const on = this._value(row[0]) === "on";
    return this._switch(...row, this._canEdit ? choose : null, on ? note : null);
  }

  /* Only what was switched here counts, as a key can be added while this is open. */
  _chosen({ before, ignored }) {
    const now = this._state("alert_came_in")?.attributes.ignored_keys ?? [...before];
    const chosen = new Set(now);
    for (const id of ignored) if (!before.has(id)) chosen.add(id);
    for (const id of before) if (!ignored.has(id)) chosen.delete(id);
    return [...chosen];
  }

  /* Keys with the same name are one person: [ids, name, note, symbol]. */
  _keyHolders() {
    const people = new Map();
    for (const group of GROUPS) {
      for (const key of this._state(group.sensor)?.attributes.keys ?? []) {
        const label = `${group.one} ${key.number}`;
        const name = key.name?.trim();
        const id = name ? `name ${name}` : label;
        const person = people.get(id) ?? { ids: [], name: name || label, label, groups: [] };
        person.ids.push(`${group.type}_${key.number}`);
        person.groups.push(group);
        people.set(id, person);
      }
    }
    const kinds = (groups) =>
      [...new Set(groups)]
        .map((group) =>
          groups.filter((other) => other === group).length > 1 ? group.title : group.one
        )
        .join(" · ");
    const others = "Temporary PINs, the administrator PIN and other ways in";
    return [
      ...[...people.values()].map(({ ids, name, label, groups }) => [
        ids,
        name,
        ids.length > 1 ? kinds(groups) : name === label ? null : label,
        groups[0].icon,
      ]),
      [["other"], "Anyone else", others, "mdi:account-question"],
    ];
  }

  _peopleForm() {
    const { busy, values } = this._form;
    const rows = [
      ...this._keyHolders(),
      [["new"], "New keys", "Whether a key added later starts on", "mdi:key-plus"],
    ];
    return el(
      "div",
      { className: "panel" },
      this._formBase(
        () => this._call("choose_people", { ignored_keys: this._chosen(values) }),
        [
          el("div", {}, "Tell me when these come in"),
          el(
            "div",
            { className: "group" },
            rows.map(([ids, name, note, symbol]) => {
              const off = ids.filter((id) => values.ignored.has(id)).length;
              const some = off > 0 && off < ids.length;
              const sub = el("div", { className: "sub" }, some ? "Only some are on" : note);
              return el(
                "label",
                { className: "row" },
                disc(icon(symbol), ""),
                el("span", { className: "grow" }, el("div", {}, name), note ? sub : null),
                el("input", {
                  type: "checkbox",
                  role: "switch",
                  "aria-label": name,
                  "data-focus": `person-${ids[0]}`,
                  checked: !off,
                  disabled: Boolean(busy),
                  onchange: (event) => {
                    sub.textContent = note;
                    const change = event.target.checked ? "delete" : "add";
                    for (const id of ids) values.ignored[change](id);
                  },
                })
              );
            })
          ),
        ]
      )
    );
  }

  _phones(count) {
    if (this._form?.id === "phones") return this._phonesForm();
    const text = count
      ? `Sent to ${count} ${count === 1 ? "device" : "devices"}.`
      : "No device chosen yet, so nothing is sent.";
    return el(
      "div",
      { className: count ? "row" : "notice" },
      el("div", { className: "grow" }, text),
      this._isAdmin
        ? el(
            "button",
            {
              className: count ? "small" : "small primary",
              type: "button",
              disabled: Boolean(this._form),
              "data-focus": "phones",
              onclick: (event) => this._choosePhones(event.currentTarget),
            },
            "Choose devices"
          )
        : null
    );
  }

  _limit(alert) {
    const [key, choices, show] = LIMITS[alert] ?? [];
    const label = alert === "alert_battery" ? "Battery level" : "Time unlocked";
    return key ? this._number(key, choices, show, label) : null;
  }

  _number(key, choices, show, label) {
    if (this._value(key) === null) return null;
    const current = Number(this._value(key));
    const values = [...new Set([...choices, current])].sort((a, b) => a - b);
    return el(
      "select",
      {
        "aria-label": label,
        disabled: !this._canEdit,
        "data-focus": key,
        onchange: async (event) => {
          try {
            await this._hass.callService("number", "set_value", {
              entity_id: this._ids[key],
              value: Number(event.target.value),
            });
          } catch {
            // Home Assistant shows the error itself.
          }
          if (!this._form) this._render();
        },
      },
      values.map((value) =>
        el("option", { value: String(value), selected: value === current }, show(value))
      )
    );
  }

  _about() {
    const update = this._state("firmware");
    const { installed_version: installed, latest_version: latest } =
      update?.attributes ?? {};
    const busy = Boolean(update?.attributes.in_progress);
    const offered = update?.state === "on";
    const shown = INFO.filter(([key]) => this._value(key) !== null);
    if (!shown.length && !installed) return null;
    const status = busy
      ? `Updating to ${latest}…`
      : offered
        ? `${latest} is available`
        : this._value("firmware") === "off"
          ? `${installed} · Up to date`
          : installed;
    return el(
      "section",
      {},
      el("h3", {}, "Lock information"),
      el(
        "div",
        { className: "group" },
        shown.map(([key, name, symbol]) =>
          el(
            "div",
            { className: "row" },
            disc(icon(symbol), "off"),
            el("span", { className: "grow" }, name),
            el("span", { className: "sub" }, this._text(key))
          )
        ),
        installed
          ? el(
              "div",
              { className: "row" },
              disc(icon("mdi:chip"), offered ? "" : "off"),
              el(
                "div",
                { className: "grow" },
                el("div", {}, "Firmware"),
                el("div", { className: "sub" }, status)
              ),
              offered && !busy && this._canEdit
                ? el(
                    "button",
                    {
                      className: "small",
                      type: "button",
                      onclick: () => this._moreInfo("firmware"),
                    },
                    "View update"
                  )
                : null
            )
          : null
      )
    );
  }

  /* Only the app can do it: it joins a hotspot that is started at the lock. */
  _wifiHelp() {
    return this._fold(
      "wifi-help",
      "Change the lock's Wi-Fi",
      el(
        "div",
        { className: "panel" },
        el("div", {}, "This can't be done from Home Assistant."),
        el(
          "ol",
          { className: "steps" },
          WIFI_STEPS.map((step) => el("li", {}, step))
        )
      )
    );
  }

  /* The update button stays in Home Assistant's own dialog, next to the notes. */
  _moreInfo(key) {
    this.dispatchEvent(
      new CustomEvent("hass-more-info", {
        bubbles: true,
        composed: true,
        detail: { entityId: this._ids[key] },
      })
    );
  }

  async _loadSharing() {
    this._sharingRun += 1;
    const run = this._sharingRun;
    let sharing;
    try {
      sharing = await this._call("get_sharing", {}, true);
    } catch (err) {
      sharing = { error: err?.message || "Could not load who has access" };
    }
    if (run !== this._sharingRun) return;
    this._sharing = sharing;
    // The result of a form that is still open is drawn when it closes.
    if (!this._form || this._form.kind === "sharing") this._render();
  }

  /* A change can stop halfway, so the list is read again even after an error. */
  async _changeSharing(service, data) {
    try {
      await this._call(service, data);
    } finally {
      await this._loadSharing();
    }
  }

  _sharingSection() {
    const { role, owner, people, error } = this._sharing ?? {};
    let content;
    if (error) {
      content = [
        el("div", { className: "error", role: "alert" }, error),
        el(
          "button",
          {
            type: "button",
            "data-focus": "sharing-retry",
            disabled: Boolean(this._form),
            onclick: (event) => {
              event.currentTarget.disabled = true;
              this._loadSharing();
            },
          },
          "Try again"
        ),
      ];
    } else if (!role) {
      content = el("div", { className: "sub", role: "status" }, "Loading…");
    } else {
      const [name, symbol] = ROLES[role];
      const fact = (mark, label, value) =>
        el(
          "div",
          { className: "row" },
          disc(icon(mark), "off"),
          el(
            "div",
            { className: "grow" },
            el("div", {}, label),
            el("div", { className: "sub" }, value)
          )
        );
      content = [
        el(
          "div",
          { className: "group" },
          fact(symbol, "Home Assistant's access", name),
          fact("mdi:crown", "Lock owner", owner ?? "Unknown")
        ),
        ...(role === "owner"
          ? this._people(people)
          : [
              el("div", { className: "sub" }, "Only the lock's owner can share it."),
              role === "guest" ? this._leave() : null,
            ]
        ).filter(Boolean),
      ];
    }
    const active = people?.filter((p) => ["waiting", "accepted"].includes(p.status));
    return this._fold(
      "sharing",
      [
        "Sharing",
        role === "owner"
          ? el("span", { className: "chip" }, String(active.length))
          : null,
      ],
      el("div", { className: "stack" }, content),
      () => this._loadSharing()
    );
  }

  _leave() {
    if (this._form?.id === "leave") {
      return this._confirm(
        "Leave this lock? Home Assistant can no longer read it, and its alerts stop. " +
          "Nobody else loses access. Only the owner can invite this account again.",
        "Leave",
        () => this._call("leave_lock")
      );
    }
    return el(
      "button",
      {
        className: "wide",
        type: "button",
        disabled: Boolean(this._form),
        "data-focus": "leave",
        onclick: () => this._open({ id: "leave", kind: "sharing" }),
      },
      icon("mdi:exit-run"),
      "Leave shared lock…"
    );
  }

  _people(people) {
    return [
      people.length
        ? el(
            "ul",
            { className: "group" },
            people.map((person) => el("li", {}, this._person(person)))
          )
        : el("div", { className: "sub" }, "Not shared with anyone."),
      this._form?.id === "invite"
        ? el("div", { className: "panel" }, this._inviteForm())
        : el(
            "button",
            {
              className: "wide",
              type: "button",
              disabled: Boolean(this._form),
              "data-focus": "invite",
              onclick: () =>
                this._open({ id: "invite", kind: "sharing", submit: "Invite" }),
            },
            icon("mdi:account-plus"),
            "Share with someone…"
          ),
    ];
  }

  _person({ name, account, status, complete }) {
    const id = `person-${account}-${status}`;
    if (this._form?.id === id) {
      return this._confirm(
        `Stop sharing with ${name ?? account} (${account})? They lose access in the EasyKey app. A temporary PIN they already created still works until it ends.`,
        "Remove",
        () => this._changeSharing("unshare_lock", { account })
      );
    }
    const active = ["waiting", "accepted"].includes(status);
    const unfinished = active && !complete;
    return el(
      "div",
      { className: "row" },
      disc(icon("mdi:account"), status === "accepted" && complete ? "" : "off"),
      el(
        "div",
        { className: "grow" },
        el("div", {}, name ?? account),
        name ? el("div", { className: "sub" }, account) : null,
        el(
          "div",
          { className: "sub" },
          unfinished ? "Not finished: the app cannot open the lock" : SHARE_STATUS[status]
        )
      ),
      unfinished && account.includes("@")
        ? el(
            "button",
            {
              className: "small",
              type: "button",
              disabled: Boolean(this._form),
              "data-focus": `finish-${account}`,
              onclick: () =>
                this._open({
                  id: "invite",
                  kind: "sharing",
                  submit: "Finish",
                  values: { email: account, name: name ?? account },
                }),
            },
            "Finish"
          )
        : null,
      el(
        "button",
        {
          className: "icon",
          type: "button",
          title: `Remove ${name ?? account}`,
          "aria-label": `Remove ${name ?? account}`,
          "data-focus": id,
          disabled: Boolean(this._form),
          onclick: () => this._open({ id, kind: "sharing" }),
        },
        icon("mdi:account-remove")
      )
    );
  }

  _inviteForm() {
    const { values } = this._form;
    return this._formBase(
      () => {
        const email = (values.email ?? "").trim();
        const name = (values.name ?? "").trim();
        if (!email || !name) throw new Error("Enter an email and a name first.");
        return this._changeSharing("share_lock", { email, name });
      },
      [
        el(
          "div",
          { className: "sub" },
          "Only invite someone you trust with a key. Until you remove them, their own EasyKey " +
            "app shows the lock and its history, with names, and offers temporary PINs. " +
            "They need an EasyKey account first."
        ),
        this._field("email", "Their EasyKey email", { type: "email", required: true }),
        this._field("name", "Name", { required: true, maxLength: 64 }),
      ]
    );
  }

  _temporaryPin() {
    if (this._pin) {
      return el(
        "div",
        { className: "panel", role: "status" },
        el("h3", {}, "Temporary PIN"),
        el("div", { className: "pin" }, this._pin.code),
        el("div", { className: "center" }, "At the lock, press * then the PIN, then #."),
        el("div", { className: "sub center" }, `Opens the door until ${this._pin.until}.`),
        el(
          "div",
          { className: "actions center" },
          el(
            "button",
            {
              type: "button",
              onclick: () => {
                this._pin = null;
                this._render();
              },
            },
            "Hide"
          )
        )
      );
    }
    if (this._form?.id === "pin") {
      return this._confirm(
        "Create a PIN that opens the door for 30 minutes? It can't be cancelled here.",
        "Create PIN",
        () => this._createPin()
      );
    }
    return el(
      "button",
      {
        className: "wide",
        type: "button",
        disabled: Boolean(this._form),
        "data-focus": "pin",
        onclick: () => this._open({ id: "pin" }),
      },
      icon("mdi:dialpad"),
      "Temporary PIN…"
    );
  }

  async _createPin() {
    const { pin, valid_minutes: minutes } = await this._call(
      "create_temporary_pin",
      {},
      true
    );
    if (!this.isConnected) return;
    const until = new Date(Date.now() + minutes * 60000);
    this._pin = {
      code: pin,
      until: until.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };
    clearTimeout(this._pinTimer);
    this._pinTimer = setTimeout(() => {
      this._pin = null;
      if (!this._form) this._render();
    }, minutes * 60000);
  }
}

const HISTORY_TAG = "easykey-history-card";
const ALERTS = {
  low_battery: "mdi:battery-alert",
  lockout: "mdi:lock-alert",
  tamper: "mdi:alert-octagon",
  away_mode_alarm: "mdi:shield-alert",
  duress: "mdi:alarm-light",
  mechanical_key: "mdi:key-alert",
  malfunction: "mdi:alert-circle",
  wrong_code: "mdi:lock-alert",
  vibration: "mdi:vibrate",
};
const EVENT_ICONS = {
  locked: "mdi:lock",
  doorbell: "mdi:doorbell",
  key_added: "mdi:key-plus",
  key_changed: "mdi:key-change",
  key_deleted: "mdi:key-remove",
};
const METHODS = {
  manual: ["Unlocked manually", "mdi:key-variant"],
  handle: ["Unlocked by door handle", "mdi:door-open"],
  inside_button: ["Unlocked by inside button", "mdi:gesture-tap-button"],
  temporary_pin: ["Unlocked by temporary PIN", "mdi:dialpad"],
  app: ["Unlocked by app", "mdi:cellphone-key"],
  one_touch: ["Unlocked by One Touch Unlock", "mdi:gesture-tap"],
  remote: ["Unlocked remotely", "mdi:access-point"],
};
const FILTERS = [
  ["all", "All", () => true],
  ["unlocks", "Unlocks", (entry) => entry.event === "unlocked"],
  ["alerts", "Alerts", (entry) => entry.event in ALERTS],
];
const PIN_NUMBERS = {
  250: "Temporary PIN",
  252: "One-time PIN",
  254: "Administrator PIN",
};

function keyLabel(entry) {
  if (!entry.key_type || entry.key_number === null) return null;
  const group = GROUPS.find((g) => g.type === entry.key_type);
  if (entry.key_number === 255) return `All ${(group?.title ?? "faces").toLowerCase()}`;
  if (entry.key_type === "pin" && PIN_NUMBERS[entry.key_number]) {
    return PIN_NUMBERS[entry.key_number];
  }
  return `${group?.one ?? "Face"} ${entry.key_number}`;
}

/* Days follow the lock's clock, like the app, wherever the browser is. */
function dayOf(iso, daysAgo = 0) {
  const [, sign, hours, minutes] = iso.match(/([+-])(\d\d):(\d\d)$/) ?? [0, "+", 0, 0];
  const offset = (sign === "-" ? -1 : 1) * (hours * 60 + Number(minutes));
  const now = Date.now() + offset * 60000 - daysAgo * 86400000;
  return new Date(now).toISOString().slice(0, 10);
}

function dayName(day, time, hass) {
  if (!day) return "Unknown date";
  if (day === dayOf(time)) return "Today";
  if (day === dayOf(time, 1)) return "Yesterday";
  return new Date(`${day}T00:00:00Z`).toLocaleDateString(hass.locale?.language, {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
}

class EasyKeyHistoryCard extends EasyKeyCard {
  constructor() {
    super();
    this._reset();
    this._filter = "all";
  }

  _reset() {
    this._entries = [];
    this._pages = 0;
    this._more = false;
    this._loading = false;
    this._error = null;
    this._shown = null;
  }

  getCardSize() {
    return 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  setConfig(config) {
    this._reset();
    super.setConfig(config);
  }

  /* Loads the first page, and again whenever the lock reports something new. */
  _refresh() {
    const latest = this._state("last_activity_time")?.state;
    if (!this._device || !latest || latest === "unavailable") return;
    if (latest === this._shown || this._loading) return;
    this._shown = latest;
    this._load(1);
  }

  async _load(page) {
    const device = this._device;
    this._loading = true;
    this._error = null;
    this._render();
    try {
      const { entries, more } = await this._call("get_history", { page }, true);
      if (device !== this._device) return;
      this._merge(entries, page);
      if (page > this._pages) {
        this._pages = page;
        this._more = more;
      }
    } catch (err) {
      this._error = err?.message || "Could not load the history";
      this._failed = page;
    } finally {
      this._loading = false;
    }
    this._render();
  }

  /* Pages shift when something new happens, so the same entry can come twice. */
  _merge(entries, page) {
    const id = (e) => [e.time, e.event, e.method, e.key_type, e.key_number].join();
    const known = new Set(this._entries.map(id));
    const added = entries.filter((entry) => !known.has(id(entry)));
    if (page > 1) {
      this._entries.push(...added);
    } else if (added.length === entries.length) {
      // Nothing in common: there may be a gap, so start over.
      this._entries = entries;
      this._pages = 0;
    } else {
      this._entries.unshift(...added);
    }
  }

  /* The current name of the key, so a rename shows at once. */
  _nameOf(entry) {
    const group = GROUPS.find((g) => g.type === entry.key_type);
    const keys = (group && this._state(group.sensor)?.attributes.keys) ?? [];
    return keys.find((key) => key.number === entry.key_number)?.name ?? entry.user;
  }

  _render() {
    super._render();
    this._refresh();
  }

  _parts() {
    if (this._state("lock")?.state === "unavailable") return [this._notReady()];
    const [, , match] = FILTERS.find(([id]) => id === this._filter);
    const days = new Map();
    for (const entry of this._entries.filter(match)) {
      const day = entry.time?.slice(0, 10) ?? "";
      days.set(day, [...(days.get(day) ?? []), entry]);
    }
    return [
      el(
        "div",
        { className: "row", style: "min-height: 0; flex-wrap: wrap" },
        el("div", { className: "grow title" }, "Lock history"),
        el("div", { className: "actions", role: "group", "aria-label": "Show" }, this._filters())
      ),
      ...[...days].map(([day, entries]) =>
        el(
          "section",
          {},
          el("h3", {}, dayName(day, entries[0].time, this._hass)),
          el(
            "ul",
            { className: "group" },
            entries.map((entry) => this._entry(entry))
          )
        )
      ),
      days.size || this._loading || this._error
        ? null
        : el("div", { className: "sub center" }, "Nothing here yet."),
      this._error
        ? el("div", { className: "error", role: "alert" }, this._error)
        : null,
      this._loadButton(),
    ];
  }

  _filters() {
    return FILTERS.map(([id, name]) =>
      el(
        "button",
        {
          className: `small ${id === this._filter ? "primary" : ""}`,
          type: "button",
          "aria-pressed": String(id === this._filter),
          "data-focus": `filter-${id}`,
          onclick: () => {
            this._filter = id;
            this._render();
          },
        },
        name
      )
    );
  }

  _loadButton() {
    if (!this._loading && !this._more && !this._error) return null;
    return el(
      "button",
      {
        className: "wide",
        type: "button",
        disabled: this._loading,
        "data-focus": "more",
        onclick: () => this._load(this._error ? this._failed : this._pages + 1),
      },
      this._loading ? "Loading…" : this._error ? "Try again" : "Show older"
    );
  }

  _entry(entry) {
    const key = keyLabel(entry);
    const user = this._nameOf(entry);
    let title = this._hass.formatEntityState(this._state("last_activity"), entry.event);
    let symbol = ALERTS[entry.event] ?? EVENT_ICONS[entry.event] ?? "mdi:cog-outline";
    let detail = [user, key].filter(Boolean).join(" · ");
    if (entry.event === "unlocked") {
      const who = user ?? key;
      const method = METHODS[entry.method];
      title = who ? `Unlocked by ${who}` : (method?.[0] ?? title);
      detail = user ? (key ?? "") : "";
      symbol =
        GROUPS.find((g) => g.type === entry.key_type)?.icon ??
        method?.[1] ??
        "mdi:lock-open-variant";
    }
    const tone =
      entry.event in ALERTS ? "bad" : entry.event === "unlocked" ? "" : "off";
    return el(
      "li",
      { className: "row" },
      disc(icon(symbol), tone),
      el(
        "div",
        { className: "grow" },
        el("div", {}, title),
        detail ? el("div", { className: "sub" }, detail) : null
      ),
      el("time", { className: "sub", dateTime: entry.time ?? "" }, entry.time?.slice(11, 16) ?? "")
    );
  }
}

const INBOX_TAG = "easykey-inbox-card";
const SOURCES = [
  ["lock", "Lock"],
  ["account", "Account"],
];
const MESSAGE_ICONS = {
  ...ALERTS,
  doorbell: "mdi:doorbell",
  firmware: "mdi:chip",
  sharing: "mdi:account-multiple",
  signed_in: "mdi:cellphone-key",
  unlocked: "mdi:lock-open-variant",
};

/* What EasyKey sent to its own app. Loaded only when somebody looks. */
class EasyKeyInboxCard extends EasyKeyCard {
  constructor() {
    super();
    this._source = "lock";
    this._run = 0;
    this._reset();
  }

  _reset() {
    this._run += 1;
    this._messages = [];
    this._before = null;
    this._loading = false;
    this._error = null;
  }

  getCardSize() {
    return 8;
  }

  setConfig(config) {
    this._reset();
    super.setConfig(config);
  }

  open() {
    if (this._hass && this._device && this._state("lock")?.state !== "unavailable") {
      this._load();
    }
  }

  async _load(older = false) {
    this._run += 1;
    const run = this._run;
    this._loading = true;
    this._error = null;
    this._render();
    try {
      const data = { source: this._source };
      if (older) data.before = this._before;
      const { messages, before } = await this._call("get_messages", data, true);
      if (run !== this._run) return;
      const id = (m) => [m.time, m.type, m.title, m.text].join();
      const known = new Set(older ? this._messages.map(id) : []);
      const added = messages.filter((message) => !known.has(id(message)));
      this._messages = older ? [...this._messages, ...added] : messages;
      // A page without anything new would be offered forever.
      this._before = added.length ? before : null;
    } catch (err) {
      if (run !== this._run) return;
      this._error = err?.message || "Could not load the inbox";
      this._failed = older;
    }
    this._loading = false;
    this._render();
  }

  _parts() {
    if (this._state("lock")?.state === "unavailable") return [this._notReady()];
    const days = new Map();
    for (const message of this._messages) {
      const day = message.time?.slice(0, 10) ?? "";
      days.set(day, [...(days.get(day) ?? []), message]);
    }
    return [
      el(
        "div",
        { className: "row", style: "min-height: 0; flex-wrap: wrap" },
        el("div", { className: "actions grow", role: "group", "aria-label": "Inbox" }, this._sources()),
        el(
          "button",
          {
            className: "icon",
            type: "button",
            title: "Refresh",
            "aria-label": "Refresh",
            "data-focus": "refresh",
            disabled: this._loading,
            onclick: () => this._load(),
          },
          icon("mdi:refresh")
        )
      ),
      el(
        "div",
        { className: "sub" },
        "Messages EasyKey keeps for its own app. Home Assistant's alerts are not listed here."
      ),
      ...[...days].map(([day, messages]) =>
        el(
          "section",
          {},
          el("h3", {}, dayName(day, messages[0].time, this._hass)),
          el(
            "ul",
            { className: "group" },
            messages.map((message) => this._message(message))
          )
        )
      ),
      days.size || this._loading || this._error
        ? null
        : el("div", { className: "sub center" }, "No messages."),
      this._error ? el("div", { className: "error", role: "alert" }, this._error) : null,
      this._moreButton(),
    ];
  }

  _sources() {
    return SOURCES.map(([id, name]) =>
      el(
        "button",
        {
          className: `small ${id === this._source ? "primary" : ""}`,
          type: "button",
          "aria-pressed": String(id === this._source),
          "data-focus": `source-${id}`,
          onclick: () => {
            if (id === this._source) return;
            this._source = id;
            this._reset();
            this._load();
          },
        },
        name
      )
    );
  }

  _moreButton() {
    if (!this._loading && !this._before && !this._error) return null;
    return el(
      "button",
      {
        className: "wide",
        type: "button",
        disabled: this._loading,
        "data-focus": "more",
        onclick: () => this._load(this._error ? this._failed : true),
      },
      this._loading ? "Loading…" : this._error ? "Try again" : "Show older"
    );
  }

  _message({ type, time, title, text }) {
    const tone = type in ALERTS || type === "signed_in" ? "bad" : type === "unlocked" ? "" : "off";
    return el(
      "li",
      { className: "row" },
      disc(icon(MESSAGE_ICONS[type] ?? "mdi:email-outline"), tone),
      el(
        "div",
        { className: "grow" },
        el("div", {}, title ?? text ?? "Message"),
        title && text ? el("div", { className: "sub" }, text) : null
      ),
      el("time", { className: "sub", dateTime: time ?? "" }, time?.slice(11, 16) ?? "")
    );
  }
}

const ACCOUNT_TAG = "easykey-account-card";

/* The EasyKey account Home Assistant uses, which can have more than this lock. */
class EasyKeyAccountCard extends EasyKeyFormCard {
  constructor() {
    super();
    this._account = null;
  }

  getCardSize() {
    return 4;
  }

  disconnectedCallback() {
    this._form = null;
    this._seen = null;
  }

  setConfig(config) {
    this._account = null;
    super.setConfig(config);
  }

  async open() {
    if (this._account || !this._hass || !this._device) return;
    const device = this._device;
    try {
      const { account } = await this._call("get_account", {}, true);
      if (device !== this._device) return;
      this._account = account;
    } catch {
      // The rest is useful without it.
      return;
    }
    if (!this._form) this._render();
  }

  _parts() {
    const signedIn = this._value("signed_in_on") === "home_assistant";
    const signedOut = this._value("signed_in_on") === "other_device";
    this._canEdit = this._may("manage");
    const count = (key, symbol, label) =>
      this._value(key) === null
        ? null
        : el(
            "div",
            { className: "tile" },
            disc(icon(symbol), "off"),
            el(
              "div",
              { className: "grow" },
              el("div", { className: "count" }, this._value(key)),
              el("div", { className: "sub" }, label)
            )
          );
    const counts = [
      count("own_devices", "mdi:home-lock", "My devices"),
      count("guest_devices", "mdi:account-group", "Guest devices"),
    ].filter(Boolean);
    return [
      el(
        "div",
        { className: "group" },
        el(
          "div",
          { className: "row" },
          disc(icon("mdi:account-circle"), signedIn ? "" : "off"),
          el(
            "div",
            { className: "grow" },
            el("div", {}, this._account ?? "EasyKey account"),
            el(
              "div",
              { className: "sub" },
              signedIn
                ? "Home Assistant is signed in"
                : signedOut
                  ? "Home Assistant is signed out"
                  : "Not available right now"
            )
          )
        )
      ),
      counts.length ? el("div", { className: "tiles" }, counts) : null,
      this._state("account_notifications")
        ? el(
            "section",
            {},
            el("h3", {}, "Settings"),
            el(
              "div",
              { className: "group" },
              this._switch(
                "account_notifications",
                "Official account notifications",
                "mdi:bell-cog-outline",
                null,
                "From the EasyKey app, for every lock and phone on this account"
              )
            )
          )
        : null,
      signedOut && this._isAdmin ? this._signIn() : null,
      signedIn && this._state("sign_out") ? this._signOut() : null,
      el(
        "div",
        { className: "sub" },
        "EasyKey allows one signed-in device per account. To change the password or email, or to delete the account, use the EasyKey app."
      ),
    ];
  }

  _signIn() {
    return el(
      "button",
      {
        className: "wide",
        type: "button",
        "data-focus": "session",
        onclick: () => this._openIntegration(),
      },
      icon("mdi:login"),
      "Sign in"
    );
  }

  _signOut() {
    if (this._form?.id === "session") {
      return this._confirm(
        "Sign Home Assistant out of EasyKey? The lock's state and its alerts stop until " +
          (this._isAdmin
            ? "you sign in again with the password."
            : "an administrator signs in again with the password."),
        "Sign out",
        () =>
          this._hass.callService("button", "press", { entity_id: this._ids.sign_out })
      );
    }
    return el(
      "button",
      {
        className: "wide",
        type: "button",
        disabled: Boolean(this._form),
        "data-focus": "session",
        onclick: () => this._open({ id: "session" }),
      },
      icon("mdi:logout"),
      "Sign out Home Assistant…"
    );
  }
}

const TABS_TAG = "easykey-tabs-card";

/* The card people add. Its tabs stay in place, so switching keeps what they show. */
class EasyKeyTabsCard extends EasyKeyCard {
  constructor() {
    super();
    this._lockIcon = icon("mdi:lock");
    this._tabs = [
      ["history", "History", icon("mdi:history"), new EasyKeyHistoryCard()],
      ["lock", "Lock", this._lockIcon, new EasyKeyLockCard()],
      ["inbox", "Inbox", icon("mdi:inbox"), new EasyKeyInboxCard()],
      ["account", "Account", icon("mdi:account-circle"), new EasyKeyAccountCard()],
    ].map(([id, name, symbol, card]) => {
      const button = el(
        "button",
        {
          type: "button",
          role: "tab",
          id: `tab-${id}`,
          "aria-controls": id,
          onclick: () => this._select(id),
        },
        symbol,
        name
      );
      card.id = id;
      card.setAttribute("role", "tabpanel");
      card.setAttribute("aria-labelledby", button.id);
      return { id, button, card };
    });
    this._content.replaceWith(
      el(
        "div",
        {
          className: "tabs",
          role: "tablist",
          "aria-label": "EasyKey",
          onkeydown: (event) => this._onKey(event),
        },
        this._tabs.map((tab) => tab.button)
      ),
      ...this._tabs.map((tab) => tab.card)
    );
    this._select("history");
  }

  getCardSize() {
    return 9;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  setConfig(config) {
    for (const { card } of this._tabs) card.setConfig(config);
    super.setConfig(config);
  }

  set hass(hass) {
    super.hass = hass;
    for (const { card } of this._tabs) card.hass = hass;
  }

  _select(id) {
    for (const tab of this._tabs) {
      const selected = tab.id === id;
      tab.card.hidden = !selected;
      tab.button.setAttribute("aria-selected", String(selected));
      tab.button.tabIndex = selected ? 0 : -1;
      if (selected) tab.card.open?.();
    }
  }

  _onKey(event) {
    if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    const shown = this._tabs.filter((tab) => !tab.button.hidden);
    const step = event.key === "ArrowRight" ? 1 : shown.length - 1;
    const now = shown.findIndex((tab) => !tab.card.hidden);
    const other = shown[(now + step) % shown.length];
    this._select(other.id);
    other.button.focus();
  }

  _render() {
    // Both tell about the account, such as its email and other devices.
    for (const tab of this._tabs.filter(({ id }) => ["inbox", "account"].includes(id))) {
      tab.button.hidden = !this._may("manage");
      if (tab.button.hidden && !tab.card.hidden) this._select("history");
    }
    this._lockIcon.icon =
      this._value("lock") === "on" ? "mdi:lock-open-variant" : "mdi:lock";
  }
}

if (!customElements.get(TAG)) {
  customElements.define(TAG, EasyKeyLockCard);
  customElements.define(HISTORY_TAG, EasyKeyHistoryCard);
  customElements.define(INBOX_TAG, EasyKeyInboxCard);
  customElements.define(ACCOUNT_TAG, EasyKeyAccountCard);
  customElements.define(TABS_TAG, EasyKeyTabsCard);
  window.customCards = window.customCards || [];
  // Only this one is offered; the others are its tabs.
  window.customCards.push({
    type: TABS_TAG,
    name: "EasyKey lock",
    description: "The lock, its keys and settings, and who unlocked the door and when.",
  });
}
