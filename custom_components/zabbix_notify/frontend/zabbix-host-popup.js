/*
 * Host popup of the Zabbix Notify dashboard.
 *
 * Opened by a click on a host card. It asks the integration (websocket command
 * `zabbix_notify/host_detail`) for the host, its open problems, the values that fit the host
 * (picked by the integration from the host's items) and the history of the main values.
 * While the popup is open it reloads every minute, so values and charts stay live.
 * Colours and radii come from the variables of the panel, so it follows the Home Assistant theme.
 * On phones (below 600 px) it is a bottom sheet with a compact header, two value columns,
 * safe-area padding and 44 px touch targets.
 */

const REFRESH_MS = 60000;
const RANGES = ["1h", "6h", "24h", "7d"];

const SEVERITY_KEYS = ["not_classified", "information", "warning", "average", "high", "disaster"];
const SEVERITY_COLORS = ["#97AAB3", "#7499FF", "#FFC859", "#FFA059", "#E97659", "#E45959"];
const COLOR_MAINT = "#5B8DEF";

const TEXTS = {
  de: {
    close: "Schließen",
    open_zabbix: "In Zabbix öffnen",
    state_ok: "In Ordnung",
    state_problem: "Problem",
    state_maint: "Wartung",
    state_disabled: "Deaktiviert",
    problems: "Offene Probleme",
    no_problems: "Keine offenen Probleme",
    values: "Aktuelle Werte",
    history: "Verlauf",
    no_values: "Für diesen Host gibt es keine aktuellen Messwerte.",
    no_data: "Keine Daten im Zeitraum",
    updated: "Aktualisiert {time}",
    live: "Live, alle 60 s",
    refresh: "Jetzt aktualisieren",
    loading: "Lade Daten …",
    min: "Min",
    avg: "Ø",
    max: "Max",
    since: "seit {time}",
    ago: "vor {time}",
    just_now: "gerade eben",
    d: "Tg.",
    h: "Std.",
    m: "Min.",
    err_not_configured:
      "Für die Details braucht die Integration ein Zabbix-API-Token. Trage es in den Optionen der Integration ein.",
    err_zabbix: "Zabbix meldet einen Fehler: {error}",
    err_other: "Die Daten konnten nicht geladen werden: {error}",
    range: { "1h": "1 Std.", "6h": "6 Std.", "24h": "24 Std.", "7d": "7 Tage" },
    severity: {
      not_classified: "Nicht klassifiziert",
      information: "Information",
      warning: "Warnung",
      average: "Durchschnitt",
      high: "Hoch",
      disaster: "Katastrophe",
    },
  },
  en: {
    close: "Close",
    open_zabbix: "Open in Zabbix",
    state_ok: "OK",
    state_problem: "Problem",
    state_maint: "Maintenance",
    state_disabled: "Disabled",
    problems: "Open problems",
    no_problems: "No open problems",
    values: "Current values",
    history: "History",
    no_values: "This host has no current values.",
    no_data: "No data in this period",
    updated: "Updated {time}",
    live: "Live, every 60 s",
    refresh: "Refresh now",
    loading: "Loading data …",
    min: "Min",
    avg: "Avg",
    max: "Max",
    since: "for {time}",
    ago: "{time} ago",
    just_now: "just now",
    d: "d",
    h: "h",
    m: "min",
    err_not_configured:
      "The details need a Zabbix API token. Enter it in the options of the integration.",
    err_zabbix: "Zabbix reports an error: {error}",
    err_other: "The data could not be loaded: {error}",
    range: { "1h": "1 h", "6h": "6 h", "24h": "24 h", "7d": "7 days" },
    severity: {
      not_classified: "Not classified",
      information: "Information",
      warning: "Warning",
      average: "Average",
      high: "High",
      disaster: "Disaster",
    },
  },
};

const CSS = `
:host { position: fixed; inset: 0; z-index: 20; display: block; -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }
* { box-sizing: border-box; }
.backdrop {
  position: absolute; inset: 0; display: grid; place-items: center; padding: 16px;
  background: rgba(0, 0, 0, 0.5);
}
.sheet {
  --card: var(--zx-card, var(--ha-card-background, var(--card-background-color, #fff)));
  --border: var(--zx-border, var(--divider-color, rgba(127, 127, 127, 0.25)));
  --muted: var(--zx-muted, var(--secondary-text-color));
  --accent: var(--zx-accent, var(--primary-color, #03a9f4));
  --radius: var(--zx-radius, var(--ha-card-border-radius, 18px));
  width: min(980px, 100%); max-height: min(92vh, 900px); overflow: auto;
  overscroll-behavior: contain; -webkit-overflow-scrolling: touch;
  background: var(--primary-background-color); color: var(--primary-text-color);
  border: 1px solid var(--border); border-radius: var(--radius);
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.35);
}
.head {
  position: sticky; top: 0; z-index: 2; display: flex; align-items: center; gap: 14px;
  padding: 16px 18px; background: var(--card); border-bottom: 1px solid var(--border);
}
.head .ico {
  width: 46px; height: 46px; border-radius: 15px; display: grid; place-items: center; flex: none;
  background: color-mix(in srgb, var(--c) 18%, transparent); color: var(--c);
}
.head .ico ha-icon { --mdc-icon-size: 26px; }
.head .txt { min-width: 0; flex: 1; }
.head h2 { margin: 0; font-size: 20px; font-weight: 650; line-height: 1.2; overflow-wrap: anywhere; }
.head .sub { margin-top: 4px; display: flex; flex-wrap: wrap; gap: 6px 8px; align-items: center; font-size: 13px; color: var(--muted); }
.pill {
  display: inline-flex; align-items: center; gap: 6px; padding: 2px 10px; border-radius: 999px;
  background: color-mix(in srgb, var(--c) 24%, transparent); color: var(--primary-text-color); font-weight: 600; font-size: 12.5px;
}
.pill i { width: 8px; height: 8px; border-radius: 50%; background: var(--c); }
.tag { padding: 1px 9px; border-radius: 999px; border: 1px solid var(--border); font-size: 12px; }
.icon-btn, .btn {
  font: inherit; cursor: pointer; text-decoration: none; color: var(--primary-text-color);
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
}
.icon-btn { width: 38px; height: 38px; border-radius: 50%; border: none; background: transparent; color: var(--muted); padding: 0; flex: none; }
.icon-btn:hover { background: color-mix(in srgb, var(--primary-text-color) 8%, transparent); color: var(--primary-text-color); }
.btn { padding: 8px 14px; border-radius: 12px; border: 1px solid var(--border); background: var(--card); font-size: 14px; }
.btn:hover { filter: brightness(0.96); }
button:focus-visible, a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.body { padding: 16px 18px 12px; display: grid; gap: 18px; }
h3 { margin: 0 0 8px; font-size: 15px; font-weight: 600; }
.card { background: var(--card); border: 1px solid var(--border); border-radius: var(--radius); }

.problems { list-style: none; margin: 0; padding: 0; overflow: hidden; }
.problems li {
  position: relative; display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px;
  padding: 11px 14px 11px 20px; background: color-mix(in srgb, var(--c) 8%, transparent);
}
.problems li + li { border-top: 1px solid var(--border); }
.problems li::before { content: ""; position: absolute; inset: 0 auto 0 0; width: 6px; background: var(--c); }
.problems .pn { flex: 1 1 220px; font-weight: 600; overflow-wrap: anywhere; }
.problems .age { color: var(--muted); font-size: 13px; white-space: nowrap; }
.ok-note { display: flex; align-items: center; gap: 10px; padding: 12px 16px; color: var(--muted); }
.ok-note ha-icon { color: var(--success-color, #43a047); }

.values { display: grid; gap: 10px; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); }
.tile { padding: 11px 14px; min-width: 0; }
.tile .tl { color: var(--muted); font-size: 12.5px; overflow-wrap: anywhere; line-height: 1.3; }
.tile .tv { font-size: 24px; font-weight: 600; line-height: 1.25; margin-top: 4px; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.tile .tv small { font-size: 13px; font-weight: 500; color: var(--muted); margin-left: 3px; }
.tile .tv.text { font-size: 15px; }
.tile .bar { height: 5px; border-radius: 3px; margin-top: 8px; background: color-mix(in srgb, var(--primary-text-color) 10%, transparent); overflow: hidden; }
.tile .bar i { display: block; height: 100%; border-radius: 3px; background: var(--c); }

.range { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-bottom: 10px; }
.range .chip {
  font: inherit; color: inherit; cursor: pointer; padding: 5px 13px; border-radius: 999px; line-height: 1.2;
  border: 1px solid var(--border); background: var(--card);
}
.range .chip[aria-pressed="true"] { background: color-mix(in srgb, var(--accent) 16%, var(--card)); border-color: var(--accent); }
.charts { display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); }
.chart { padding: 12px 14px 10px; min-width: 0; }
.chart .ch { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
.chart .cn { font-weight: 600; font-size: 14px; overflow-wrap: anywhere; }
.chart .cv { font-weight: 650; font-size: 16px; white-space: nowrap; font-variant-numeric: tabular-nums; }
.plot { position: relative; margin-top: 8px; height: 96px; touch-action: pan-y; cursor: crosshair; -webkit-user-select: none; user-select: none; }
.plot svg { width: 100%; height: 100%; display: block; overflow: visible; }
.plot .grid { stroke: color-mix(in srgb, var(--primary-text-color) 14%, transparent); stroke-width: 1; vector-effect: non-scaling-stroke; }
.plot .line { fill: none; stroke: var(--c); stroke-width: 2; vector-effect: non-scaling-stroke; stroke-linejoin: round; }
.plot .area { fill: color-mix(in srgb, var(--c) 18%, transparent); stroke: none; }
.plot .cursor { position: absolute; top: 0; bottom: 0; width: 0; border-left: 1px dashed var(--muted); display: none; pointer-events: none; }
.plot .dot { position: absolute; width: 9px; height: 9px; margin: -4.5px 0 0 -4.5px; border-radius: 50%; background: var(--c); border: 2px solid var(--card); display: none; pointer-events: none; }
.plot .tip {
  position: absolute; top: -4px; display: none; pointer-events: none; z-index: 1; white-space: nowrap;
  padding: 3px 8px; border-radius: 8px; font-size: 12px; background: var(--card); border: 1px solid var(--border); box-shadow: 0 2px 8px rgba(0, 0, 0, 0.18);
}
.plot .empty { height: 100%; display: grid; place-items: center; color: var(--muted); font-size: 13px; }
.stats { display: flex; gap: 14px; margin-top: 6px; color: var(--muted); font-size: 12.5px; font-variant-numeric: tabular-nums; flex-wrap: wrap; }
.stats b { color: var(--primary-text-color); font-weight: 600; }

.foot { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 10px 18px 14px; color: var(--muted); font-size: 13px; }
.live { display: inline-flex; align-items: center; gap: 6px; }
.live i { width: 8px; height: 8px; border-radius: 50%; background: var(--success-color, #43a047); }
.foot .sp { flex: 1; }
.msg { padding: 28px 18px; text-align: center; color: var(--muted); }
.msg.err { color: var(--primary-text-color); }
.msg ha-icon { --mdc-icon-size: 34px; display: block; margin: 0 auto 8px; }
@supports (height: 1dvh) {
  .sheet { max-height: min(92dvh, 900px); }
}
@media (pointer: coarse) {
  .icon-btn { width: 44px; height: 44px; }
  .btn { min-height: 44px; }
  .range .chip { min-height: 40px; padding: 6px 15px; }
}
@media (prefers-reduced-motion: no-preference) {
  .live i { animation: pulse 2s ease-in-out infinite; }
  @keyframes pulse { 50% { opacity: 0.35; } }
}
@media (max-width: 600px) {
  .backdrop { padding: 0; align-items: end; }
  .sheet { max-height: 94vh; border-radius: var(--radius) var(--radius) 0 0; border-bottom: none; }
  @supports (height: 1dvh) { .sheet { max-height: 94dvh; } }
  .head { padding: 12px 8px 12px 14px; gap: 10px; }
  .head .ico { width: 40px; height: 40px; border-radius: 13px; }
  .head .ico ha-icon { --mdc-icon-size: 22px; }
  .head h2 { font-size: 18px; }
  /* "Open in Zabbix" shrinks to an icon button */
  .head .btn { width: 44px; min-width: 44px; height: 44px; padding: 0; border-radius: 50%; }
  .head .btn .lbl { display: none; }
  .body { padding: 14px 14px 8px; gap: 16px; }
  .values { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .tile { padding: 10px 12px; }
  .tile .tv { font-size: 20px; }
  .tile .tv.text { font-size: 14px; }
  .problems li { padding: 10px 12px 10px 18px; }
  .problems .pn { flex-basis: 100%; }
  .charts { grid-template-columns: 1fr; }
  .chart { padding: 12px 12px 10px; }
  .foot { padding: 10px 14px calc(14px + var(--zx-safe-b, env(safe-area-inset-bottom, 0px))); gap: 8px; }
  .foot .sp { display: none; }
  .foot .btn { margin-left: auto; }
}
`;

const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch],
  );
const icon = (name) => `<ha-icon icon="${name}"></ha-icon>`;
const safeUrl = (value) => (/^https?:\/\//i.test(value || "") ? value : null);

class ZabbixHostPopup extends HTMLElement {
  constructor() {
    super();
    this._data = undefined;
    this._error = undefined;
    this._loading = true;
    this._range = "1h";
    this._seq = 0;
    this._timer = undefined;
    this._hass = undefined;
    this._onKey = (ev) => {
      if (ev.key === "Escape") this.close();
    };
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `<style>${CSS}</style><div class="backdrop"><div class="sheet" role="dialog" aria-modal="true"></div></div>`;
    this._sheet = this.shadowRoot.querySelector(".sheet");
    this.shadowRoot.addEventListener("click", (ev) => this._onClick(ev));
  }

  set hass(hass) {
    this._hass = hass;
  }

  get _t() {
    return TEXTS[this._lang === "de" ? "de" : "en"];
  }

  open({ hass, hostid, name, entryId, baseUrl, lang, onClose }) {
    this._hass = hass;
    this._hostid = hostid;
    this._name = name;
    this._entryId = entryId;
    this._baseUrl = safeUrl(baseUrl);
    this._lang = lang;
    this._onClose = onClose;
    document.addEventListener("keydown", this._onKey);
    this._timer = window.setInterval(() => {
      if (!document.hidden) this._load(true);
    }, REFRESH_MS);
    this._render();
    this._load(false);
  }

  close() {
    window.clearInterval(this._timer);
    this._timer = undefined;
    this._seq += 1;
    document.removeEventListener("keydown", this._onKey);
    this._onClose?.();
    this.remove();
  }

  disconnectedCallback() {
    window.clearInterval(this._timer);
    document.removeEventListener("keydown", this._onKey);
  }

  async _load(silent) {
    const seq = (this._seq += 1);
    if (!silent) {
      this._loading = true;
      this._render();
    }
    try {
      const data = await this._hass.callWS({
        type: "zabbix_notify/host_detail",
        hostid: this._hostid,
        range: this._range,
        ...(this._entryId ? { entry_id: this._entryId } : {}),
      });
      if (seq !== this._seq) return;
      this._data = data;
      this._error = undefined;
    } catch (err) {
      if (seq !== this._seq) return;
      this._error = err;
    }
    this._loading = false;
    this._render();
  }

  // ------------------------------------------------------------ formatting

  _fmt(text, values) {
    return text.replace(/\{(\w+)\}/g, (_, key) => values[key]);
  }

  _num(value, digits) {
    return value.toLocaleString(this._lang === "de" ? "de-DE" : "en-US", {
      maximumFractionDigits: digits,
    });
  }

  _duration(seconds) {
    const t = this._t;
    const minutes = Math.max(0, Math.floor(seconds / 60));
    const days = Math.floor(minutes / 1440);
    const hours = Math.floor((minutes % 1440) / 60);
    if (days) return `${days} ${t.d}${hours ? ` ${hours} ${t.h}` : ""}`;
    if (hours) return `${hours} ${t.h}${minutes % 60 ? ` ${minutes % 60} ${t.m}` : ""}`;
    return `${minutes} ${t.m}`;
  }

  /** Value with a unit that reads well: bytes, bit rates and durations are scaled. */
  _value(raw, units) {
    const n = Number(raw);
    if (raw === "" || raw === null || !Number.isFinite(n)) return { text: String(raw ?? ""), unit: "" };
    const scale = (base, names) => {
      let v = Math.abs(n);
      let i = 0;
      while (v >= base && i < names.length - 1) {
        v /= base;
        i += 1;
      }
      return { text: this._num(Math.sign(n) * v, v >= 100 ? 0 : v >= 10 ? 1 : 2), unit: names[i] };
    };
    if (units === "B") return scale(1024, ["B", "KB", "MB", "GB", "TB"]);
    if (units === "bps") return scale(1000, ["bps", "Kbps", "Mbps", "Gbps"]);
    if (units === "Bps") return scale(1000, ["B/s", "KB/s", "MB/s", "GB/s"]);
    if (units === "uptime" || (units === "s" && Math.abs(n) >= 3600)) {
      return { text: this._duration(n), unit: "" };
    }
    if (units === "s" && Math.abs(n) < 1) return { text: this._num(n * 1000, 0), unit: "ms" };
    const a = Math.abs(n);
    return { text: this._num(n, a >= 100 ? 0 : a >= 10 ? 1 : 2), unit: units || "" };
  }

  _valueHtml(raw, units) {
    const { text, unit } = this._value(raw, units);
    return `${esc(text)}${unit ? `<small>${esc(unit)}</small>` : ""}`;
  }

  _age(seconds) {
    const t = this._t;
    const age = Math.floor(Date.now() / 1000) - seconds;
    return age < 60 ? t.just_now : this._fmt(t.ago, { time: this._duration(age) });
  }

  _state(host) {
    if (host.disabled) return ["disabled", "var(--zx-muted, #97AAB3)"];
    if (this._data.problems.length) {
      const worst = Math.max(...this._data.problems.map((p) => p.severity));
      return ["problem", SEVERITY_COLORS[worst] || SEVERITY_COLORS[3]];
    }
    if (host.maintenance) return ["maint", COLOR_MAINT];
    return ["ok", "var(--zx-ok, #43a047)"];
  }

  // ------------------------------------------------------------- rendering

  _render() {
    const t = this._t;
    const closeBtn = `<button class="icon-btn" data-close title="${esc(t.close)}" aria-label="${esc(t.close)}">${icon("mdi:close")}</button>`;
    if (!this._data) {
      const body = this._error
        ? this._errorHtml()
        : `<div class="msg">${icon("mdi:timer-sand")}${esc(t.loading)}</div>`;
      this._sheet.innerHTML = `<div class="head" style="--c: var(--zx-muted, #97AAB3)">
          <div class="ico">${icon("mdi:server")}</div>
          <div class="txt"><h2>${esc(this._name)}</h2></div>${closeBtn}</div>${body}`;
      return;
    }
    const { host, problems, metrics, charts } = this._data;
    const [state, color] = this._state(host);
    const link = this._baseUrl
      ? `${this._baseUrl.replace(/\/$/, "")}/zabbix.php?action=latest.view&hostids%5B%5D=${encodeURIComponent(host.hostid)}`
      : null;
    const stateLabel = t[`state_${state}`];

    const head = `<div class="head" style="--c: ${color}">
        <div class="ico">${icon("mdi:server")}</div>
        <div class="txt"><h2>${esc(host.name)}</h2>
          <div class="sub"><span class="pill"><i></i>${esc(stateLabel)}</span>
            ${host.groups.map((g) => `<span>${esc(g)}</span>`).join('<span aria-hidden="true">·</span>')}
            ${host.tags.map((tag) => `<span class="tag">${esc(tag.tag)}${tag.value ? `: ${esc(tag.value)}` : ""}</span>`).join("")}
          </div></div>
        ${link ? `<a class="btn" href="${esc(link)}" target="_blank" rel="noopener noreferrer" title="${esc(t.open_zabbix)}" aria-label="${esc(t.open_zabbix)}">${icon("mdi:open-in-new")}<span class="lbl">${esc(t.open_zabbix)}</span></a>` : ""}
        ${closeBtn}</div>`;

    const problemsHtml = problems.length
      ? `<section><h3>${esc(t.problems)}</h3><ul class="card problems">${problems
          .map((p) => {
            const key = SEVERITY_KEYS[p.severity] || "not_classified";
            return `<li style="--c: ${SEVERITY_COLORS[p.severity] || SEVERITY_COLORS[0]}">
              <span class="pill"><i></i>${esc(t.severity[key])}</span>
              <span class="pn">${esc(p.name)}</span>
              <span class="age">${esc(this._fmt(t.since, { time: this._duration(Date.now() / 1000 - p.since) }))}</span></li>`;
          })
          .join("")}</ul></section>`
      : `<section><div class="card ok-note">${icon("mdi:check-circle")}${esc(t.no_problems)}</div></section>`;

    const valuesHtml = metrics.length
      ? `<section><h3>${esc(t.values)}</h3><div class="values">${metrics
          .map((m) => {
            const pct = m.units === "%" && m.numeric ? Math.max(0, Math.min(100, Number(m.value))) : null;
            const barColor = pct === null ? "" : pct >= 90 ? SEVERITY_COLORS[4] : pct >= 75 ? SEVERITY_COLORS[2] : "var(--zx-ok, #43a047)";
            return `<div class="card tile" style="--c: ${barColor}">
              <div class="tl">${esc(m.name)}</div>
              <div class="tv${m.numeric ? "" : " text"}">${this._valueHtml(m.value, m.units)}</div>
              ${pct !== null && Number.isFinite(pct) ? `<div class="bar"><i style="width: ${pct}%"></i></div>` : ""}
            </div>`;
          })
          .join("")}</div></section>`
      : `<section><div class="card ok-note">${icon("mdi:information-outline")}${esc(t.no_values)}</div></section>`;

    const chartsHtml = charts.length
      ? `<section><h3>${esc(t.history)}</h3>
          <div class="range" role="group">${RANGES.map(
            (r) => `<button class="chip" data-range="${r}" aria-pressed="${this._range === r}">${esc(t.range[r])}</button>`,
          ).join("")}</div>
          <div class="charts">${charts.map((c, i) => this._chart(c, i)).join("")}</div></section>`
      : "";

    const foot = `<div class="foot"><span class="live"><i></i>${esc(t.live)}</span>
        <span>${esc(this._fmt(t.updated, { time: this._age(this._data.fetched) }))}</span>
        <span class="sp"></span>
        ${this._error ? `<span>${esc(this._errorText())}</span>` : ""}
        <button class="btn" data-refresh>${icon("mdi:refresh")}${esc(t.refresh)}</button></div>`;

    this._sheet.innerHTML = `${head}<div class="body">${problemsHtml}${valuesHtml}${chartsHtml}</div>${foot}`;
    this._bindPlots();
  }

  _errorText() {
    const t = this._t;
    const err = this._error;
    if (err?.code === "not_configured") return t.err_not_configured;
    if (err?.code === "zabbix_error") return this._fmt(t.err_zabbix, { error: err.message });
    return this._fmt(t.err_other, { error: err?.message || err });
  }

  _errorHtml() {
    return `<div class="msg err">${icon("mdi:alert-circle-outline")}${esc(this._errorText())}</div>`;
  }

  _chart(chart, index) {
    const t = this._t;
    const points = chart.points;
    const head = `<div class="ch"><span class="cn">${esc(chart.name)}</span>
        <span class="cv">${this._valueHtml(chart.value, chart.units)}</span></div>`;
    if (points.length < 2) {
      return `<div class="card chart">${head}<div class="plot"><div class="empty">${esc(t.no_data)}</div></div></div>`;
    }
    const values = points.map((p) => p[1]);
    let lo = Math.min(...values);
    let hi = Math.max(...values);
    if (chart.units === "%") {
      lo = 0;
      hi = Math.min(100, Math.max(hi * 1.15, 10));
    } else {
      const pad = (hi - lo || Math.abs(hi) || 1) * 0.12;
      lo -= pad;
      hi += pad;
      if (values.every((v) => v >= 0) && lo < 0) lo = 0;
    }
    const x0 = points[0][0];
    const x1 = points[points.length - 1][0];
    const W = 300;
    const H = 96;
    const px = (x) => ((x - x0) / (x1 - x0 || 1)) * W;
    const py = (v) => H - ((v - lo) / (hi - lo || 1)) * H;
    const line = points.map((p, i) => `${i ? "L" : "M"}${px(p[0]).toFixed(1)} ${py(p[1]).toFixed(1)}`).join(" ");
    const area = `${line} L${W} ${H} L0 ${H} Z`;
    const avg = values.reduce((a, b) => a + b, 0) / values.length;
    const fmt = (v) => {
      const { text, unit } = this._value(v, chart.units);
      return `${text}${unit ? ` ${unit}` : ""}`;
    };
    const color = chart.units === "%" && values[values.length - 1] >= 90 ? SEVERITY_COLORS[4] : "var(--zx-accent, #03a9f4)";
    return `<div class="card chart" style="--c: ${color}">${head}
      <div class="plot" data-chart="${index}">
        <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
          <line class="grid" x1="0" y1="0" x2="${W}" y2="0"></line>
          <line class="grid" x1="0" y1="${H / 2}" x2="${W}" y2="${H / 2}"></line>
          <line class="grid" x1="0" y1="${H}" x2="${W}" y2="${H}"></line>
          <path class="area" d="${area}"></path><path class="line" d="${line}"></path></svg>
        <div class="cursor"></div><div class="dot"></div><div class="tip"></div>
      </div>
      <div class="stats"><span>${esc(t.min)} <b>${esc(fmt(Math.min(...values)))}</b></span>
        <span>${esc(t.avg)} <b>${esc(fmt(avg))}</b></span>
        <span>${esc(t.max)} <b>${esc(fmt(Math.max(...values)))}</b></span></div>
      </div>`;
  }

  /** Hover or touch a chart to read the value at that moment. */
  _bindPlots() {
    this.shadowRoot.querySelectorAll(".plot[data-chart]").forEach((plot) => {
      const chart = this._data.charts[Number(plot.dataset.chart)];
      const points = chart.points;
      const cursor = plot.querySelector(".cursor");
      const dot = plot.querySelector(".dot");
      const tip = plot.querySelector(".tip");
      const values = points.map((p) => p[1]);
      let lo = Math.min(...values);
      let hi = Math.max(...values);
      if (chart.units === "%") {
        lo = 0;
        hi = Math.min(100, Math.max(hi * 1.15, 10));
      } else {
        const pad = (hi - lo || Math.abs(hi) || 1) * 0.12;
        lo -= pad;
        hi += pad;
        if (values.every((v) => v >= 0) && lo < 0) lo = 0;
      }
      const long = this._range === "7d" || this._range === "24h";
      const show = (ev) => {
        const rect = plot.getBoundingClientRect();
        const ratio = Math.max(0, Math.min(1, (ev.clientX - rect.left) / (rect.width || 1)));
        const x0 = points[0][0];
        const x1 = points[points.length - 1][0];
        const target = x0 + ratio * (x1 - x0);
        let best = 0;
        for (let i = 1; i < points.length; i += 1) {
          if (Math.abs(points[i][0] - target) < Math.abs(points[best][0] - target)) best = i;
        }
        const [ts, value] = points[best];
        const left = ((ts - x0) / (x1 - x0 || 1)) * rect.width;
        const top = (1 - (value - lo) / (hi - lo || 1)) * rect.height;
        cursor.style.cssText = `display:block;left:${left}px`;
        dot.style.cssText = `display:block;left:${left}px;top:${top}px`;
        const when = new Date(ts * 1000).toLocaleString(this._lang === "de" ? "de-DE" : "en-US", long
          ? { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }
          : { hour: "2-digit", minute: "2-digit" });
        const { text, unit } = this._value(value, chart.units);
        tip.textContent = `${when}: ${text}${unit ? ` ${unit}` : ""}`;
        tip.style.display = "block";
        const tipWidth = tip.offsetWidth;
        tip.style.left = `${Math.max(0, Math.min(rect.width - tipWidth, left - tipWidth / 2))}px`;
      };
      const hide = () => {
        cursor.style.display = dot.style.display = tip.style.display = "none";
      };
      plot.addEventListener("pointermove", show);
      plot.addEventListener("pointerdown", show);
      plot.addEventListener("pointerleave", hide);
    });
  }

  _onClick(ev) {
    const target = ev.target;
    if (target.classList?.contains("backdrop") || target.closest("[data-close]")) {
      this.close();
      return;
    }
    const range = target.closest("[data-range]");
    if (range && range.dataset.range !== this._range) {
      this._range = range.dataset.range;
      this._load(false);
      return;
    }
    if (target.closest("[data-refresh]")) this._load(false);
  }
}

if (!customElements.get("zabbix-host-popup")) {
  customElements.define("zabbix-host-popup", ZabbixHostPopup);
}
