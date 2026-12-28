const WS = "espsomfy_rts_enhanced/panel";
const DAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
const WEEK = [1, 2, 3, 4, 5, 6, 0];
const LANGS = ["fr", "en", "de", "es"];
const STORE = "espsomfy-panel-entry";

const ICONS = {
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  shutter: "M3 4H21V8H19V20H17V8H7V20H5V8H3V4M8 9H16V11H8V9M8 12H16V14H8V12M8 15H16V17H8V15M8 18H16V20H8V18Z",
  group: "M3,11H11V3H3M3,21H11V13H3M13,21H21V13H13M13,3V11H21V3",
  calendar: "M19,19H5V8H19M16,1V3H8V1H6V3H5C3.89,3 3,3.89 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V5C21,3.89 20.1,3 19,3H18V1M17,12H12V17H17V12Z",
  save: "M15,9H5V5H15M12,19A3,3 0 0,1 9,16A3,3 0 0,1 12,13A3,3 0 0,1 15,16A3,3 0 0,1 12,19M17,3H5C3.89,3 3,3.9 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V7L17,3Z",
  scene: "M 18.69 1.13 C 18.57 1.13 18.44 1.15 18.32 1.18 L 2.8 5.05 C 1.82 5.3 1.2 6.31 1.45 7.29 L 2.15 10.1 L 2.15 19 C 2.15 20.56 3.44 21.85 5 21.85 L 19 21.85 C 20.56 21.85 21.85 20.56 21.85 19 L 21.85 10 A 0.85 0.85 0 0 0 21 9.15 L 9.92 9.15 L 20.67 6.47 A 0.85 0.85 0 0 0 21.29 5.44 L 20.56 2.53 C 20.35 1.67 19.54 1.1 18.69 1.13 z M 18.77 2.82 C 18.84 2.82 18.89 2.86 18.91 2.94 L 19.44 5.03 L 17.71 5.46 L 18.27 2.95 L 18.73 2.83 C 18.74 2.83 18.76 2.83 18.77 2.82 z M 16.43 3.4 L 15.87 5.92 L 12.86 6.67 L 13.42 4.15 L 16.43 3.4 z M 11.58 4.62 L 11.02 7.12 L 8.01 7.88 L 8.57 5.37 L 11.58 4.62 z M 6.73 5.82 L 6.17 8.34 L 3.62 8.97 L 3.1 6.88 C 3.08 6.79 3.12 6.72 3.21 6.7 L 6.73 5.82 z M 3.85 10.85 L 20.15 10.85 L 20.15 19 C 20.15 19.65 19.65 20.15 19 20.15 L 5 20.15 C 4.35 20.15 3.85 19.65 3.85 19 L 3.85 10.85 z",
  play: "M8,5.14V19.14L19,12.14L8,5.14Z",
  chip: "M6,4H18V5H21V7H18V9H21V11H18V13H21V15H18V17H21V19H18V20H6V19H3V17H6V15H3V13H6V11H3V9H6V7H3V5H6V4M8,7V17H16V7H8Z",
  pen: "M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.93L14.06,6.18L3,17.25Z",
  del: "M19,4H15.5L14.5,3H9.5L8.5,4H5V6H19M6,19A2,2 0 0,0 8,21H16A2,2 0 0,0 18,19V7H6V19Z",
  dl: "M5,20H19V18H5M19,9H15V3H9V9H5L12,16L19,9Z",
  plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
  ext: "M14,3V5H17.59L7.76,14.83L9.17,16.24L19,6.41V10H21V3M19,19H5V5H12V3H5C3.89,3 3,3.9 3,5V19A2,2 0 0,0 5,21H19A2,2 0 0,0 21,19V12H19V19Z",
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
};

const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const icon = (name, cls = "") => `<svg class="ic ${cls}" viewBox="0 0 24 24"><path d="${ICONS[name]}"/></svg>`;
const bytes = (s) => new TextEncoder().encode(s).length;
const pad = (n) => String(n).padStart(2, "0");
const version = (v) => `v${String(v ?? "").replace(/^v/i, "")}`;
const localDay = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

const STYLE = `
:host { display: block; min-height: 100vh; background: var(--primary-background-color); color: var(--primary-text-color); font-family: var(--ha-font-family-body, Roboto, sans-serif); --sp-card: var(--card-background-color, #fff); --sp-line: var(--divider-color, #e0e0e0); --sp-soft: color-mix(in srgb, var(--primary-color) 14%, transparent); --sp-fill: var(--input-fill-color, var(--secondary-background-color, #f5f5f5)); --sp-radius: var(--ha-card-border-radius, 12px); }
* { box-sizing: border-box; }
button, input, select { font: inherit; color: inherit; }
.ic { width: 24px; height: 24px; fill: currentColor; flex: none; }
.ic.s { width: 18px; height: 18px; }
.bar { position: sticky; top: 0; z-index: 4; height: var(--header-height, 56px); display: flex; align-items: center; gap: 8px; padding: 0 8px 0 16px; background: var(--app-header-background-color, var(--primary-background-color)); color: var(--app-header-text-color, var(--primary-text-color)); border-bottom: var(--app-header-border-bottom, 1px solid var(--sp-line)); }
.bar h1 { margin: 0; font-size: 20px; font-weight: 400; flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.bar .menu { margin-left: -8px; }
.wrap { max-width: 1100px; margin: 0 auto; padding: 16px; }
.head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; margin-bottom: 12px; }
.dev { display: flex; align-items: center; gap: 10px; flex: 1; min-width: 0; font-weight: 500; }
.dev select, .tg select, .tg input[type=time] { border: 1px solid var(--sp-line); background: var(--sp-card); border-radius: 8px; padding: 8px 10px; font-weight: 500; max-width: 100%; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: var(--success-color, #43a047); flex: none; }
.dot.off { background: var(--error-color, #db4437); }
.meta { color: var(--secondary-text-color); font-size: 13px; white-space: nowrap; }
.btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 36px; padding: 0 14px; border-radius: 18px; border: 0; background: transparent; color: var(--primary-color); font-weight: 500; cursor: pointer; text-decoration: none; white-space: nowrap; }
.btn:hover { background: var(--sp-soft); }
.btn.fill { background: var(--primary-color); color: var(--text-primary-color, #fff); }
.btn.out { border: 1px solid var(--sp-line); }
.btn.danger { color: var(--error-color, #db4437); }
.btn[disabled] { opacity: .4; pointer-events: none; }
.ib { width: 40px; height: 40px; border-radius: 50%; border: 0; background: transparent; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; color: var(--secondary-text-color); }
.ib:hover { background: var(--sp-soft); }
.ib[disabled] { opacity: .35; pointer-events: none; }
.bar .ib { color: inherit; }
.tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--sp-line); margin-bottom: 16px; overflow-x: auto; scrollbar-width: none; position: relative; }
.tabs.fl { -webkit-mask-image: linear-gradient(to right, transparent, #000 40px); mask-image: linear-gradient(to right, transparent, #000 40px); }
.tabs.fr { -webkit-mask-image: linear-gradient(to left, transparent, #000 40px); mask-image: linear-gradient(to left, transparent, #000 40px); }
.tabs.fl.fr { -webkit-mask-image: linear-gradient(to right, transparent, #000 40px, #000 calc(100% - 40px), transparent); mask-image: linear-gradient(to right, transparent, #000 40px, #000 calc(100% - 40px), transparent); }
.tabs button { border: 0; background: none; padding: 12px 14px; font-weight: 500; color: var(--secondary-text-color); border-bottom: 2px solid transparent; cursor: pointer; white-space: nowrap; display: inline-flex; gap: 8px; align-items: center; }
.tabs button.on { color: var(--primary-color); border-bottom-color: var(--primary-color); }
.tabs .n { font-size: 12px; background: var(--sp-fill); color: var(--secondary-text-color); border-radius: 10px; padding: 1px 7px; }
.sec { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: 20px 0 8px; }
.sec:first-child { margin-top: 0; }
.sec h2 { margin: 0; font-size: 16px; font-weight: 500; color: var(--secondary-text-color); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 12px; }
.card { background: var(--sp-card); border-radius: var(--sp-radius); border: var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--sp-line)); box-shadow: var(--ha-card-box-shadow, none); }
.note { font-size: 13px; color: var(--secondary-text-color); line-height: 1.5; }
.empty { padding: 32px 16px; text-align: center; color: var(--secondary-text-color); }
.banner { padding: 10px 12px; border-radius: 8px; background: color-mix(in srgb, var(--warning-color, #ffa600) 16%, transparent); font-size: 13px; line-height: 1.45; margin-top: 12px; }
.eq { padding: 14px; display: grid; grid-template-columns: auto 1fr auto; gap: 2px 12px; align-items: center; }
.badge { width: 40px; height: 40px; border-radius: 50%; background: var(--sp-soft); color: var(--primary-color); display: flex; align-items: center; justify-content: center; grid-row: span 2; }
.name { font-weight: 500; font-size: 15px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sub { color: var(--secondary-text-color); font-size: 13px; }
.eq .acts { grid-row: span 2; }
.gauge { grid-column: 1 / -1; height: 6px; border-radius: 3px; background: var(--sp-fill); margin-top: 10px; overflow: hidden; }
.gauge i { display: block; height: 100%; background: var(--primary-color); border-radius: 3px; transition: width .4s; }
.ctl { grid-column: 1 / -1; display: flex; justify-content: space-between; align-items: center; margin-top: 4px; }
button.name { all: unset; box-sizing: border-box; display: block; max-width: 100%; cursor: pointer; font-weight: 500; font-size: 15px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; border-radius: 4px; }
button.name:hover { color: var(--primary-color); text-decoration: underline; text-underline-offset: 3px; }
button.name:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
.params { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
button.chip { border: 0; color: inherit; font: inherit; font-size: 13px; cursor: pointer; }
button.chip:hover { color: var(--primary-color); }
.chip.warn { color: var(--warning-color, #ffa600); }
.gr { padding: 14px; }
.gr-top { display: flex; align-items: center; gap: 12px; }
.gr-top .badge { grid-row: auto; }
.gr-top > div { flex: 1; min-width: 0; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
.chip { display: inline-flex; align-items: center; gap: 4px; min-height: 30px; padding: 0 12px; border-radius: 15px; background: var(--sp-fill); font-size: 13px; }
.chip em { font-style: normal; font-size: 11px; color: var(--warning-color, #ffa600); }
.pick { border: 1px solid var(--sp-line); border-radius: 8px; padding: 0 12px; }
.pick h4 { margin: 0; padding: 12px 0 4px; font-size: 12px; font-weight: 500; color: var(--secondary-text-color); border-top: 1px solid var(--sp-line); }
.pick h4:first-child { border-top: 0; }
.pick label { display: flex; align-items: center; gap: 12px; min-height: 40px; cursor: pointer; }
.pick label.fixed { opacity: .6; cursor: default; }
.pick input { width: 18px; height: 18px; margin: 0; flex: none; accent-color: var(--primary-color); }
.pick span { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.chip .v { color: var(--secondary-text-color); }
.sub.run { color: var(--primary-color); font-weight: 500; }
.today { padding: 14px 16px 18px; }
.today-h { font-size: 13px; color: var(--secondary-text-color); margin-bottom: 30px; }
.tl { position: relative; height: 28px; border-top: 2px solid var(--sp-line); margin: 0 8px; }
.tl .h { position: absolute; top: 6px; font-size: 11px; color: var(--secondary-text-color); transform: translateX(-50%); }
.tl .ev { position: absolute; top: -26px; transform: translateX(-50%); display: flex; flex-direction: column; align-items: center; }
.tl .ev b { min-width: 22px; height: 22px; padding: 0 5px; border-radius: 11px; background: var(--primary-color); color: var(--text-primary-color, #fff); font-size: 11px; display: flex; align-items: center; justify-content: center; }
.tl .ev.done b { background: var(--disabled-text-color, #9e9e9e); }
.tl .ev::after { content: ""; width: 2px; height: 5px; background: currentColor; opacity: .5; }
.tl .now { position: absolute; top: -10px; height: 12px; width: 2px; background: var(--error-color, #db4437); }
.sch { padding: 12px 14px; display: grid; grid-template-columns: 1fr auto; gap: 8px 12px; align-items: center; }
.sch.off { opacity: .55; }
.sch-t { font-size: 20px; font-weight: 500; display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; min-width: 0; }
.sch-t small { font-size: 13px; color: var(--secondary-text-color); font-weight: 400; overflow: hidden; text-overflow: ellipsis; }
.days { display: flex; gap: 4px; grid-column: 1 / -1; }
.days span { width: 26px; height: 26px; border-radius: 50%; font-size: 11px; display: flex; align-items: center; justify-content: center; background: var(--sp-fill); color: var(--secondary-text-color); }
.days span.on { background: var(--primary-color); color: var(--text-primary-color, #fff); font-weight: 500; }
.what { grid-column: 1 / -1; font-size: 13px; }
.foot { grid-column: 1 / -1; display: flex; justify-content: space-between; align-items: center; border-top: 1px solid var(--sp-line); padding-top: 8px; font-size: 12px; color: var(--secondary-text-color); gap: 8px; }
.sw { position: relative; width: 36px; height: 20px; flex: none; display: inline-block; }
.sw input { position: absolute; opacity: 0; inset: 0; margin: 0; cursor: pointer; z-index: 1; }
.sw i { position: absolute; inset: 3px 0; border-radius: 7px; background: var(--disabled-text-color, #bdbdbd); transition: .15s; }
.sw i::after { content: ""; position: absolute; left: -2px; top: -3px; width: 20px; height: 20px; border-radius: 50%; background: #fafafa; box-shadow: 0 1px 3px rgba(0,0,0,.35); transition: .15s; }
.sw input:checked + i { background: color-mix(in srgb, var(--primary-color) 50%, transparent); }
.sw input:checked + i::after { left: 18px; background: var(--primary-color); }
.row { display: flex; align-items: center; gap: 12px; padding: 10px 8px 10px 16px; border-top: 1px solid var(--sp-line); }
.row:first-child { border-top: 0; }
.row .grow { flex: 1; min-width: 0; }
.row .t { font-weight: 500; }
.row .d { font-size: 12px; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; }
.tag { font-size: 11px; font-weight: 500; padding: 2px 8px; border-radius: 10px; background: var(--sp-soft); color: var(--primary-color); margin-left: 6px; }
.tag.type { display: inline-block; margin: 6px 0 0; }
.tag.paired { background: var(--sp-fill); color: var(--secondary-text-color); }
.slots { display: flex; gap: 4px; margin-top: 8px; }
.slots i { width: 24px; height: 6px; border-radius: 3px; background: var(--primary-color); }
.slots i.e { background: var(--sp-fill); }
.panelbox { padding: 16px; display: flex; gap: 16px; align-items: center; flex-wrap: wrap; }
.panelbox .grow { flex: 1; min-width: 200px; }
.big { font-size: 18px; font-weight: 500; }
.kv .row { padding: 12px 16px; }
.kv .k { color: var(--secondary-text-color); flex: 1; }
.kv .v { font-weight: 500; text-align: right; }
.away { padding: 14px 16px; }
.away ul { margin: 8px 0 12px; padding-left: 18px; line-height: 1.7; }
.tg { display: flex; align-items: center; gap: 12px; padding: 10px 0; border-top: 1px solid var(--sp-line); }
.tg:first-child { border-top: 0; }
.tg > div { flex: 1; }
.tg.bk-days { flex-wrap: wrap; }
.tg.bk-days .dpick { flex: none; }
.tg small { display: block; color: var(--secondary-text-color); font-size: 12px; margin-top: 2px; }
.scrim { position: fixed; inset: 0; background: rgba(0,0,0,.32); opacity: 0; pointer-events: none; transition: opacity .2s; z-index: 10; }
.drawer { position: fixed; top: 0; right: 0; bottom: 0; width: 420px; max-width: 100%; background: var(--sp-card); box-shadow: -8px 0 24px rgba(0,0,0,.25); transform: translateX(100%); visibility: hidden; transition: transform .22s, visibility .22s; z-index: 11; display: flex; flex-direction: column; }
:host([editing]) .scrim { opacity: 1; pointer-events: auto; }
:host([editing]) .drawer { transform: none; visibility: visible; }
.dr-head { display: flex; align-items: center; gap: 8px; padding: 8px 8px 8px 16px; border-bottom: 1px solid var(--sp-line); min-height: 56px; }
.dr-head h3 { margin: 0; font-size: 18px; font-weight: 500; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dr-body { flex: 1; overflow-y: auto; padding: 16px; }
.dr-foot { display: flex; justify-content: space-between; gap: 8px; padding: 12px 16px; border-top: 1px solid var(--sp-line); }
.dr-foot .r { display: flex; gap: 8px; margin-left: auto; }
.f { margin-bottom: 18px; }
.f > label, .f > .lb { display: block; font-size: 12px; font-weight: 500; color: var(--secondary-text-color); margin-bottom: 6px; }
.f input[type=text], .f input[type=number], .f input[type=time], .f select { width: 100%; height: 44px; border: 0; border-bottom: 1px solid var(--secondary-text-color); background: var(--sp-fill); border-radius: 4px 4px 0 0; padding: 0 12px; outline: 0; }
.f input:focus, .f select:focus { border-bottom: 2px solid var(--primary-color); }
.f.bad input { border-bottom: 2px solid var(--error-color, #db4437); }
.help { display: flex; justify-content: space-between; font-size: 12px; color: var(--secondary-text-color); margin-top: 4px; gap: 8px; }
.help span:last-child { white-space: nowrap; }
.f.bad .help { color: var(--error-color, #db4437); }
.err { color: var(--error-color, #db4437); font-size: 13px; margin-bottom: 12px; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.seg { display: flex; border: 1px solid var(--sp-line); border-radius: 8px; overflow: hidden; }
.seg button { flex: 1; border: 0; background: none; padding: 9px 4px; cursor: pointer; font-weight: 500; border-left: 1px solid var(--sp-line); font-size: 13px; }
.seg button:first-child { border-left: 0; }
.seg button.on { background: var(--sp-soft); color: var(--primary-color); }
.seg button[disabled] { opacity: .35; pointer-events: none; }
.dpick { display: flex; gap: 6px; flex-wrap: wrap; }
.dpick button { width: 38px; height: 38px; border-radius: 50%; border: 1px solid var(--sp-line); background: none; cursor: pointer; font-weight: 500; font-size: 12px; }
.dpick button.on { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
.range { display: flex; align-items: center; gap: 12px; }
.range input { flex: 1; accent-color: var(--primary-color); }
.range b { width: 48px; text-align: right; }
.hide { display: none !important; }
.dialog { position: fixed; inset: 0; z-index: 20; display: flex; align-items: center; justify-content: center; background: rgba(0,0,0,.4); padding: 16px; }
.dialog .box { background: var(--sp-card); border-radius: 16px; padding: 20px; max-width: 380px; width: 100%; }
.dialog p { margin: 0 0 18px; line-height: 1.5; }
.dialog .r { display: flex; justify-content: flex-end; gap: 8px; }
.toast { position: fixed; left: 50%; bottom: 24px; transform: translate(-50%, 140px); background: #323232; color: #fff; padding: 12px 18px; border-radius: 6px; font-size: 14px; transition: transform .25s; z-index: 30; max-width: calc(100% - 32px); }
.toast.on { transform: translate(-50%, 0); }
@media (max-width: 600px) {
  .wrap { padding: 12px 16px; }
  .grid { grid-template-columns: 1fr; }
  .meta.long, .bar .lbl { display: none; }
  .tg.bk-days .dpick { order: 1; flex: 1 0 100%; flex-wrap: nowrap; justify-content: space-between; gap: 4px; }
  .tg.bk-days .dpick button { flex: 0 1 38px; width: auto; height: auto; aspect-ratio: 1; }
}
`;

class EspsomfyRtsPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    try {
      this._tab = sessionStorage.getItem(`${STORE}:tab`) || "eq";
    } catch {
      this._tab = "eq";
    }
    this._texts = {};
    this._devices = [];
    this._data = null;
    this._edit = null;
  }

  set panel(panel) {
    this._config = panel?.config || {};
  }

  set narrow(narrow) {
    this._narrow = narrow;
    this.shadowRoot.querySelector(".menu")?.classList.toggle("hide", !narrow);
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._start();
    else this._live();
  }

  connectedCallback() {
    if (this._hass && !this._unsub) this._subscribe();
  }

  disconnectedCallback() {
    this._unsub?.then((off) => off());
    this._unsub = null;
  }

  async _start() {
    const lang = (this._hass.language || "en").slice(0, 2);
    const base = this._config?.base || "/espsomfy_rts_enhanced_panel";
    const stamp = this._config?.stamp || "";
    for (const code of [LANGS.includes(lang) ? lang : "en", "en"]) {
      try {
        const resp = await fetch(`${base}/i18n/${code}.json?v=${stamp}`);
        if (resp.ok) {
          this._texts = await resp.json();
          break;
        }
      } catch {
        continue;
      }
    }
    this._lang = this._hass.locale?.language || this._hass.language;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <div class="bar">
        <button class="ib menu ${this._narrow ? "" : "hide"}" data-act="menu" aria-label="${esc(this._t("menu"))}">${icon("menu")}</button>
        <h1>ESPSomfy RTS</h1>
        <a class="btn" id="devlink" target="_blank" rel="noreferrer">${icon("ext", "s")}<span class="lbl">${esc(this._t("open_device"))}</span></a>
      </div>
      <div class="wrap" id="main"></div>
      <div class="scrim" data-act="close"></div>
      <aside class="drawer" id="drawer"></aside>
      <div class="toast" id="toast"></div>`;
    this.shadowRoot.addEventListener("click", (e) => this._click(e));
    this.shadowRoot.addEventListener("input", (e) => this._input(e));
    this.shadowRoot.addEventListener("change", (e) => this._change(e));
    this._subscribe();
    await this._loadDevices();
  }

  _t(key, vars = {}) {
    let text = this._texts[key] ?? key;
    for (const [k, v] of Object.entries(vars)) text = text.replaceAll(`{${k}}`, v);
    return text;
  }

  _ws(type, data = {}) {
    return this._hass.callWS({ type: `${WS}/${type}`, ...data });
  }

  _subscribe() {
    this._unsub = this._hass.connection.subscribeMessage(
      (msg) => {
        if (this._entry && msg.entry_id !== this._entry) return;
        if (msg.scene) {
          this._sceneProgress(msg.scene);
          return;
        }
        clearTimeout(this._reload);
        this._reload = setTimeout(() => (this._entry ? this._loadState() : this._loadDevices()), 600);
      },
      { type: `${WS}/subscribe` }
    );
  }

  async _loadDevices() {
    this._devices = await this._ws("devices").catch(() => []);
    let saved = null;
    try {
      saved = localStorage.getItem(STORE);
    } catch {
      saved = null;
    }
    const asked = new URLSearchParams(location.search).get("config_entry");
    const known = this._devices.find((d) => d.entry_id === (asked || this._entry || saved));
    this._entry = (known || this._devices[0])?.entry_id;
    await this._loadState();
  }

  async _loadState() {
    if (!this._entry) {
      this._data = null;
      this._render();
      return;
    }
    try {
      this._data = await this._ws("state", { entry_id: this._entry });
      this._failed = false;
    } catch {
      this._failed = !this._data;
    }
    this._render();
  }

  get _device() {
    return this._devices.find((d) => d.entry_id === this._entry);
  }

  _state(entityId) {
    return entityId ? this._hass.states[entityId] : undefined;
  }

  _render() {
    const main = this.shadowRoot.getElementById("main");
    if (!main) return;
    const dev = this._device;
    const link = this.shadowRoot.getElementById("devlink");
    link.classList.toggle("hide", !dev);
    if (dev) link.href = dev.url;
    if (!dev) {
      main.innerHTML = `<div class="card empty">${esc(this._t("no_device"))}</div>`;
      return;
    }
    const d = this._data;
    const counts = d ? { eq: d.shades.length, gr: d.groups.length, sn: d.scenes?.length, sc: d.schedules?.length } : {};
    const tabs = [
      ["eq", "shutter", "tab_shades"],
      ["gr", "group", "tab_groups"],
      ["sn", "scene", "tab_scenes"],
      ["sc", "calendar", "tab_schedules"],
      ["bk", "save", "tab_backups"],
      ["dv", "chip", "tab_device"],
    ];
    const choice =
      this._devices.length > 1
        ? `<select data-act="device" aria-label="${esc(this._t("device"))}">${this._devices
            .map((x) => `<option value="${esc(x.entry_id)}" ${x.entry_id === this._entry ? "selected" : ""}>${esc(x.name)}</option>`)
            .join("")}</select>`
        : `<span>${esc(dev.name)}</span>`;
    main.innerHTML = `
      <div class="head">
        <div class="dev"><span class="dot" id="dot"></span>${choice}</div>
        <span class="meta">${esc(version(dev.version))}</span>
        <span class="meta long">${esc(dev.host)}</span>
      </div>
      <div class="tabs" role="tablist">${tabs
        .map(
          ([id, ic, key]) =>
            `<button role="tab" class="${this._tab === id ? "on" : ""}" data-tab="${id}">${icon(ic, "s")}${esc(this._t(key))}${
              counts[id] !== undefined ? ` <span class="n">${counts[id]}</span>` : ""
            }</button>`
        )
        .join("")}</div>
      <section id="view">${this._failed || !d ? `<div class="card empty">${esc(this._t(this._failed ? "not_loaded" : "loading"))}</div>` : this._view()}</section>`;
    this._live();
    this._tabs();
  }

  _tabs() {
    const bar = this.shadowRoot.querySelector(".tabs");
    if (!bar) return;
    const fade = () => {
      bar.classList.toggle("fl", bar.scrollLeft > 1);
      bar.classList.toggle("fr", bar.scrollLeft + bar.clientWidth < bar.scrollWidth - 1);
    };
    const on = bar.querySelector(".on");
    if (on) bar.scrollLeft = on.offsetLeft - (bar.clientWidth - on.offsetWidth) / 2;
    bar.addEventListener("scroll", fade, { passive: true });
    fade();
  }

  _view() {
    switch (this._tab) {
      case "gr":
        return this._groupsView();
      case "sn":
        return this._scenesView();
      case "sc":
        return this._schedulesView();
      case "bk":
        return this._backupsView();
      case "dv":
        return this._deviceView();
      default:
        return this._shadesView();
    }
  }

  _roomName(id) {
    return this._data.rooms.find((r) => r.id === id)?.name || this._t("no_room");
  }

  _byRoom(items) {
    const order = [...this._data.rooms.map((r) => r.id), 0];
    const groups = new Map(order.map((id) => [id, []]));
    for (const item of items) (groups.get(item.room) || groups.get(0)).push(item);
    return [...groups].filter(([, list]) => list.length);
  }

  _shadesView() {
    const shades = this._data.shades;
    if (!shades.length) return `<div class="card empty">${esc(this._t("no_shades"))}</div>`;
    return this._byRoom(shades)
      .map(
        ([room, list]) => `<div class="sec"><h2>${esc(this._roomName(room))}</h2></div><div class="grid">${list
          .map(
            (s) => `<div class="card eq">
              <span class="badge">${icon("shutter")}</span>
              ${this._nameButton(s.name, s.entity_id)}
              <span class="acts"><button class="ib" data-act="edit" data-kind="shade" data-id="${s.id}" title="${esc(this._t("edit"))}">${icon("pen", "s")}</button></span>
              <span class="sub" data-pos="${esc(s.entity_id || "")}"></span>
              <div class="gauge"><i data-gauge="${esc(s.entity_id || "")}"></i></div>
              <div class="params">${this._shadeParams(s)}</div>
            </div>`
          )
          .join("")}</div>`
      )
      .join("");
  }

  _nameButton(name, entityId) {
    if (!entityId) return `<span class="name">${esc(name)}</span>`;
    return `<button class="name" data-act="info" data-entity="${esc(entityId)}" title="${esc(this._t("open_entity", { name }))}">${esc(name)}</button>`;
  }

  _shadeParams(s) {
    const tilt = !s.has_tilt ? null : s.tilt_steps ? esc(this._t("steps", { n: s.tilt_steps })) : s.tilt_time != null
      ? `${this._num(s.tilt_time)} s`
      : `${this._num(s.tilt_time_up)} s ↑ · ${this._num(s.tilt_time_down)} s ↓`;
    return [
      `<span class="chip">${this._num(s.up_time)} s ↑ · ${this._num(s.down_time)} s ↓</span>`,
      tilt ? `<span class="chip">${esc(this._t("slats"))} ${tilt}</span>` : "",
      s.flip_commands ? `<span class="chip warn">${esc(this._t("flip_commands_on"))}</span>` : "",
      s.flip_position ? `<span class="chip warn">${esc(this._t("flip_position_on"))}</span>` : "",
    ].join("");
  }

  _memberChips(members) {
    const shade = (id) => this._data.shades.find((s) => s.id === id);
    return members
      .map((id) => {
        const s = shade(id);
        const label = `${esc(s?.name ?? `#${id}`)}${s?.flip_position ? ` <em>${esc(this._t("reversed"))}</em>` : ""}`;
        return s?.entity_id
          ? `<button class="chip" data-act="info" data-entity="${esc(s.entity_id)}" title="${esc(this._t("open_entity", { name: s.name }))}">${label}</button>`
          : `<span class="chip">${label}</span>`;
      })
      .join("");
  }

  /** Names the members that open the other way from the rest, the fewer of the two sides. */
  _mixedBanner(members) {
    const shades = members.map((id) => this._data.shades.find((s) => s.id === id));
    const opposite = shades.filter((s) => s?.opposite);
    const others = shades.filter((s) => !s?.opposite);
    if (!opposite.length || !others.length) return "";
    const side = others.length < opposite.length && others.every(Boolean) ? others : opposite;
    const names = new Intl.ListFormat(this._lang, { type: "conjunction" }).format(side.map((s) => this._t("quoted", { name: s.name })));
    return `<div class="banner">${esc(this._t(side.length > 1 ? "group_mixed_many" : "group_mixed_one", { names }))}</div>`;
  }

  _memberPicker(g) {
    const rows = this._byRoom(this._data.shades)
      .map(
        ([room, list]) => `<h4>${esc(this._roomName(room))}</h4>${list
          .map((s) => {
            const fixed = g.paired.includes(s.id);
            return `<label class="${fixed ? "fixed" : ""}"><input type="checkbox" data-member="${s.id}" ${g.members.includes(s.id) ? "checked" : ""} ${fixed ? "disabled" : ""}><span>${esc(s.name)}</span></label>`;
          })
          .join("")}`
      )
      .join("");
    return `<div class="f"><span class="lb">${esc(this._t("members"))}</span>
      <div class="note" style="margin-bottom:10px">${esc(this._t(g.paired.length ? "members_pairing" : "members_free"))}</div>
      <div class="pick">${rows}</div><div id="mixed">${this._mixedBanner(g.members)}</div></div>`;
  }

  _pickedMembers() {
    return [...this.shadowRoot.querySelectorAll("[data-member]:checked")].map((x) => Number(x.dataset.member));
  }

  _num(value) {
    return new Intl.NumberFormat(this._lang, { maximumFractionDigits: 1 }).format(value);
  }

  _posText(entityId) {
    const st = this._state(entityId);
    if (!st || st.state === "unavailable") return this._t("unavailable");
    const pos = st.attributes.current_position;
    let text = pos === undefined ? this._t(`cover_${st.state}`) : pos >= 100 ? this._t("pos_open") : pos <= 0 ? this._t("pos_closed") : this._t("pos_at", { pos });
    if (st.state === "opening" || st.state === "closing") text = this._t(`cover_${st.state}`);
    const tilt = st.attributes.current_tilt_position;
    if (tilt !== undefined) text += ` · ${this._t("tilt_at", { pos: tilt })}`;
    return text;
  }

  _live() {
    const root = this.shadowRoot;
    for (const el of root.querySelectorAll("[data-pos]")) el.textContent = this._posText(el.dataset.pos);
    for (const el of root.querySelectorAll("[data-gauge]")) {
      const pos = this._state(el.dataset.gauge)?.attributes.current_position;
      el.style.width = `${pos ?? 0}%`;
    }
    const dev = this._device;
    const upd = this._state(dev?.update_entity);
    root.getElementById("dot")?.classList.toggle("off", !upd || upd.state === "unavailable");
    const fw = root.getElementById("fw");
    if (fw) fw.innerHTML = this._firmware();
    for (const el of root.querySelectorAll("[data-scene-last]")) {
      const st = this._state(el.dataset.sceneLast);
      const at = st && !Number.isNaN(Date.parse(st.state)) ? st.state : null;
      el.textContent = this._last({ last_run: at });
    }
  }

  _groupsView() {
    const groups = this._data.groups;
    const add = this._data.free_groups
      ? `<div class="sec"><h2></h2><button class="btn fill" data-act="edit" data-kind="group">${icon("plus", "s")}${esc(this._t("add_free_group"))}</button></div>`
      : "";
    if (!groups.length) return `${add}<div class="card empty">${esc(this._t("no_groups"))}</div>`;
    return `${add}<div class="grid">${groups
      .map(
        (g) => `<div class="card gr">
          <div class="gr-top">
            <span class="badge">${icon("group")}</span>
            <div>${this._nameButton(g.name, g.entity_id)}<div class="sub">${esc(this._roomName(g.room))} · ${esc(this._t("members_count", { n: g.members.length }))}</div>${g.free === null ? "" : `<span class="tag type ${g.free ? "" : "paired"}">${esc(this._t(g.free ? "group_free" : "group_paired"))}</span>`}</div>
            <button class="ib" data-act="edit" data-kind="group" data-id="${g.id}" title="${esc(this._t("edit"))}">${icon("pen", "s")}</button>
          </div>
          ${this._mixedBanner(g.members)}
          <div class="chips">${this._memberChips(g.members)}</div>
          <div class="ctl" style="margin-top:10px"><span class="sub" data-pos="${esc(g.entity_id || "")}"></span></div>
        </div>`
      )
      .join("")}</div>`;
  }

  _scenesView() {
    const scenes = this._data.scenes;
    if (scenes === null) return `<div class="card empty">${esc(this._t("scenes_unsupported"))}</div>`;
    if (!scenes.length) return `<div class="card empty">${esc(this._t("no_scenes"))}</div>`;
    const shade = (id) => this._data.shades.find((s) => s.id === id);
    const plans = (id) => (this._data.schedules || []).filter((s) => s.target === `scene:${id}`).length;
    return this._byRoom(scenes)
      .map(
        ([room, list]) => `<div class="sec"><h2>${esc(this._roomName(room))}</h2></div><div class="grid">${list
          .map((sc) => {
            const n = plans(sc.id);
            return `<div class="card gr">
              <div class="gr-top">
                <span class="badge">${icon("scene")}</span>
                <div><div class="name">${esc(sc.name)}</div><div class="sub" data-scene="${sc.id}">${esc(this._t("steps_count", { n: sc.steps.length }))}</div></div>
                <button class="btn" data-act="run-scene" data-id="${sc.id}" ${sc.entity_id ? "" : "disabled"}>${icon("play", "s")}${esc(this._t("run"))}</button>
              </div>
              <div class="chips">${sc.steps
                .map((st) => `<span class="chip">${esc(shade(st.shade)?.name ?? `#${st.shade}`)} <span class="v">${esc(this._stepText(st))}</span></span>`)
                .join("")}</div>
              <div class="ctl" style="margin-top:10px">
                <span class="sub">${esc(this._t("last_run"))} <span data-scene-last="${esc(sc.entity_id || "")}"></span></span>
                ${n ? `<button class="btn" data-tab="sc">${esc(this._t("schedules_count", { n }))}</button>` : ""}
              </div>
            </div>`;
          })
          .join("")}</div>`
      )
      .join("");
  }

  _stepText(st) {
    if (st.mode === "my") return this._t("act_my");
    const tilt = st.tilt === null ? "" : this._t("tilt_at", { pos: st.tilt });
    if (st.mode === "tiltonly") return tilt;
    const pos = st.pos >= 100 ? this._t("pos_open") : st.pos <= 0 ? this._t("pos_closed") : this._t("pos_at", { pos: st.pos });
    return tilt ? `${pos} · ${tilt}` : pos;
  }

  _sceneProgress(p) {
    const el = this.shadowRoot.querySelector(`[data-scene="${p.sceneId}"]`);
    const sc = this._data?.scenes?.find((x) => x.id === p.sceneId);
    if (!el || !sc) return;
    el.textContent = p.done ? this._t("steps_count", { n: sc.steps.length }) : this._t("scene_step", { step: p.step, steps: p.steps });
    el.classList.toggle("run", !p.done);
  }

  _targetName(key) {
    const [kind, id] = key.split(":");
    const list = { group: this._data.groups, scene: this._data.scenes || [] }[kind] || this._data.shades;
    return list.find((x) => String(x.id) === id)?.name ?? key;
  }

  _when(s) {
    if (s.time_ref === "clock") return (s.time || "").slice(0, 5);
    const base = this._t(s.time_ref);
    return s.offset ? `${base} ${s.offset > 0 ? "+" : "−"}${Math.abs(s.offset)} min` : base;
  }

  _what(s) {
    if (s.action === "scene") return this._t("act_scene");
    if (s.action === "my") return this._t("act_my");
    if (s.action === "tilt_only") return this._t("tilt_at", { pos: s.tilt_position ?? 0 });
    const pos = s.position ?? 0;
    return pos >= 100 ? this._t("pos_open") : pos <= 0 ? this._t("pos_closed") : this._t("pos_at", { pos });
  }

  _dayShort(day) {
    const date = new Date(2026, 10, 1 + DAYS.indexOf(day));
    return new Intl.DateTimeFormat(this._lang, { weekday: "narrow" }).format(date);
  }

  _dayLong(index) {
    return new Intl.DateTimeFormat(this._lang, { weekday: "long" }).format(new Date(2026, 10, 1 + index));
  }

  _ranToday(s) {
    return Boolean(s.last_run && s.last_run.slice(0, 10) === localDay(new Date()));
  }

  _next(s) {
    if (!s.enabled) return this._t("disabled");
    if (!s.next_time) return "—";
    const now = new Date();
    const today = now.getDay();
    const hm = `${pad(now.getHours())}:${pad(now.getMinutes())}`;
    for (let i = 0; i < 8; i += 1) {
      const day = (today + i) % 7;
      if (!s.days.includes(DAYS[day])) continue;
      if (i === 0 && (s.next_time <= hm || this._ranToday(s))) continue;
      const when = i === 0 ? this._t("today") : i === 1 ? this._t("tomorrow") : this._dayLong(day);
      return `${when} ${s.time_ref === "clock" ? "" : "≈"}${s.next_time}`;
    }
    return "—";
  }

  _last(s) {
    if (!s.last_run) return this._t("never");
    const date = new Date(s.last_run);
    const day = localDay(date);
    const now = new Date();
    const yesterday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1);
    const hm = `${pad(date.getHours())}:${pad(date.getMinutes())}`;
    if (day === localDay(now)) return `${this._t("today")} ${hm}`;
    if (day === localDay(yesterday)) return `${this._t("yesterday")} ${hm}`;
    return new Intl.DateTimeFormat(this._lang, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(date);
  }

  _schedulesView() {
    const list = this._data.schedules;
    if (list === null) return `<div class="card empty">${esc(this._t("schedules_unsupported"))}</div>`;
    const now = new Date();
    const today = DAYS[now.getDay()];
    const events = list
      .map((s, i) => ({ s, n: i + 1 }))
      .filter(({ s }) => s.enabled && s.next_time && s.days.includes(today));
    const at = (hm) => {
      const [h, m] = hm.split(":").map(Number);
      return ((h * 60 + m) / 1440) * 100;
    };
    const nowAt = at(`${now.getHours()}:${now.getMinutes()}`);
    const timeline = `<div class="card today">
        <div class="today-h">${esc(this._t("today_title", { day: this._dayLong(now.getDay()) }))}</div>
        <div class="tl">${[0, 6, 12, 18, 24].map((h) => `<span class="h" style="left:${(h / 24) * 100}%">${pad(h)}h</span>`).join("")}
          ${events
            .map(({ s, n }) => `<span class="ev ${this._ranToday(s) || at(s.next_time) <= nowAt ? "done" : ""}" style="left:${at(s.next_time)}%" title="${esc(`${s.next_time} · ${s.name || this._targetName(s.target)}`)}"><b>${n}</b></span>`)
            .join("")}
          <span class="now" style="left:${nowAt}%"></span>
        </div>
      </div>`;
    const cards = list.length
      ? `<div class="grid">${list
          .map(
            (s, i) => `<div class="card sch ${s.enabled ? "" : "off"}">
              <div class="sch-t">${esc(this._when(s))} <small>${i + 1}${s.name ? ` · ${esc(s.name)}` : ""}</small></div>
              <label class="sw" title="${esc(this._t("enabled"))}"><input type="checkbox" data-act="enable" data-id="${s.id}" ${s.enabled ? "checked" : ""}><i></i></label>
              <div class="days">${WEEK.map((d) => `<span class="${s.days.includes(DAYS[d]) ? "on" : ""}">${esc(this._dayShort(DAYS[d]))}</span>`).join("")}</div>
              <div class="what"><b>${esc(this._targetName(s.target))}</b> → ${esc(this._what(s))}</div>
              <div class="foot">
                <span>${esc(this._t("last_run"))} ${esc(this._last(s))}<br>${esc(this._t("next_run"))} ${esc(this._next(s))}</span>
                <button class="ib" data-act="edit" data-kind="schedule" data-id="${s.id}" title="${esc(this._t("edit"))}">${icon("pen", "s")}</button>
              </div>
            </div>`
          )
          .join("")}</div>`
      : `<div class="card empty">${esc(this._t("no_schedules"))}</div>`;
    return `${timeline}<div class="sec"><h2>${esc(this._t("all_schedules"))}</h2><button class="btn fill" data-act="edit" data-kind="schedule">${icon("plus", "s")}${esc(this._t("add"))}</button></div>${cards}`;
  }

  _size(n) {
    return `${this._num(n / 1024)} ${this._t("kb")}`;
  }

  _date(iso) {
    return new Intl.DateTimeFormat(this._lang, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));
  }

  _backupsView() {
    const list = this._data.backups;
    const keep = 5;
    const rows = list.length
      ? list
          .map(
            (b, i) => `<div class="row">
              <div class="grow"><div class="t">${esc(this._date(b.time))}${i === 0 ? `<span class="tag">${esc(this._t("newest"))}</span>` : ""}</div><div class="d">${esc(b.name)} · ${esc(this._size(b.size))}</div></div>
              <button class="ib" data-act="download" data-name="${esc(b.name)}" title="${esc(this._t("download"))}">${icon("dl")}</button>
              <button class="ib" data-act="delete-backup" data-name="${esc(b.name)}" title="${esc(this._t("delete"))}">${icon("del")}</button>
            </div>`
          )
          .join("")
      : `<div class="row"><span class="note">${esc(this._t("no_backups"))}</span></div>`;
    return `<div class="card panelbox">
        <div class="grow">
          <div class="big">${esc(list.length ? this._t("last_backup", { when: this._date(list[0].time) }) : this._t("no_backups"))}</div>
          <div class="note">${esc(this._t("backup_keep", { n: keep }))}</div>
          <div class="slots">${Array.from({ length: keep }, (_, i) => `<i class="${i < list.length ? "" : "e"}"></i>`).join("")}</div>
        </div>
        <button class="btn fill" data-act="backup">${icon("plus", "s")}${esc(this._t("backup_now"))}</button>
      </div>
      ${this._backupScheduleView()}
      <div class="sec"><h2>${esc(this._t("kept_backups"))}</h2>${list.length ? `<button class="btn danger" data-act="delete-backups">${esc(this._t("delete_all"))}</button>` : ""}</div>
      <div class="card">${rows}</div>`;
  }

  _backupScheduleView() {
    const bs = this._data.backup_schedule;
    if (!bs) return "";
    const all = bs.days.length === DAYS.length;
    return `<div class="card" style="padding:0 16px;margin-top:12px">
        <div class="tg"><div>${esc(this._t("backup_schedule"))}${bs.next ? `<small>${esc(this._t("backup_next", { when: this._date(bs.next) }))}</small>` : ""}</div>
          <label class="sw"><input type="checkbox" data-act="backup-auto" ${bs.auto ? "checked" : ""}><i></i></label></div>
        <div class="tg bk-days ${bs.auto ? "" : "hide"}"><div>${esc(this._t("days"))}</div>
          <div class="dpick">${WEEK.map(
            (i) => `<button type="button" data-act="bday" data-d="${DAYS[i]}" class="${bs.days.includes(DAYS[i]) ? "on" : ""}" title="${esc(this._dayLong(i))}">${esc(this._dayShort(DAYS[i]))}</button>`
          ).join("")}</div>
          <button class="btn ${all ? "fill" : ""}" data-act="all-days">${esc(this._t("backup_all_days"))}</button></div>
        <div class="tg ${bs.auto ? "" : "hide"}"><div>${esc(this._t("time"))}</div>
          <input type="time" data-act="backup-at" value="${esc(bs.at)}"></div>
      </div>`;
  }

  _saveBackupSchedule(patch) {
    const bs = { ...this._data.backup_schedule, ...patch };
    // Turning on with no day ticked ticks the whole week; unticking the last day turns it off.
    if (patch.auto && !bs.days.length) bs.days = [...DAYS];
    if (!bs.days.length) bs.auto = false;
    return this._run(
      this._ws("backup_schedule", { entry_id: this._entry, auto: bs.auto, days: bs.days, at: bs.at || "03:00" }),
      this._t("saved_ha")
    );
  }

  _firmware() {
    const upd = this._state(this._device?.update_entity);
    if (!upd || upd.state === "unavailable") return `<div class="grow"><div class="note">${esc(this._t("firmware"))}</div><div class="big">${esc(version(this._device?.version))}</div></div>`;
    const a = upd.attributes;
    let note = this._t("up_to_date");
    let action = "";
    if (a.in_progress) note = this._t("installing", { pct: a.update_percentage ?? 0 });
    else if (upd.state === "on") {
      note = this._t("update_available", { version: a.latest_version });
      action = `<button class="btn fill" data-act="install">${esc(this._t("install", { version: a.latest_version }))}</button>`;
    }
    return `<div class="grow"><div class="note">${esc(this._t("firmware"))}</div><div class="big">${esc(version(a.installed_version))}</div><div class="note">${esc(note)}</div></div>${action}`;
  }

  _deviceView() {
    const dev = this._device;
    return `<div class="card panelbox" id="fw">${this._firmware()}</div>
      <div class="sec"><h2>${esc(this._t("settings"))}</h2></div>
      <div class="card" style="padding:0 16px">
        ${this._data.relay_ota ? `<div class="tg"><div>${esc(this._t("dev_channel"))}<small>${esc(this._t("dev_channel_help"))}</small></div>
          <label class="sw"><input type="checkbox" data-act="dev-channel" ${this._data.dev_channel ? "checked" : ""}><i></i></label></div>` : ""}
        <div class="tg"><div>${esc(this._t("sidebar"))}<small>${esc(this._t("sidebar_help"))}</small></div>
          <label class="sw"><input type="checkbox" data-act="sidebar" ${this._sidebar ?? this._hass.panels?.[this._hass.panelUrl]?.show_in_sidebar ? "checked" : ""}><i></i></label></div>
      </div>
      <div class="sec"><h2>${esc(this._t("connection"))}</h2></div>
      <div class="card kv">
        <div class="row"><span class="k">${esc(this._t("address"))}</span><span class="v">${esc(dev.host)}</span></div>
        <div class="row"><span class="k"></span><button class="btn" data-act="reconfigure">${esc(this._t("change_access"))}</button></div>
      </div>
      <div class="sec"><h2>${esc(this._t("on_device"))}</h2></div>
      <div class="card away">
        <div class="note">${esc(this._t("on_device_intro"))}</div>
        <ul><li>${esc(this._t("on_device_1"))}</li><li>${esc(this._t("on_device_2"))}</li><li>${esc(this._t("on_device_3"))}</li></ul>
        <a class="btn out" href="${esc(dev.url)}" target="_blank" rel="noreferrer">${icon("ext", "s")}${esc(this._t("open_device"))}</a>
      </div>`;
  }

  _nameField(value, optional = false) {
    return `<div class="f" id="f-name"><label>${esc(this._t("name"))}</label><input type="text" id="name" value="${esc(value)}" ${optional ? `placeholder="${esc(this._t("optional"))}" data-optional="1"` : ""}>
      <div class="help"><span id="name-help"></span><span id="name-count"></span></div></div>`;
  }

  _roomField(value) {
    return `<div class="f"><label>${esc(this._t("room"))}</label><select id="room"><option value="0">${esc(this._t("no_room"))}</option>${this._data.rooms
      .map((r) => `<option value="${r.id}" ${r.id === value ? "selected" : ""}>${esc(r.name)}</option>`)
      .join("")}</select></div>`;
  }

  _toggle(id, label, help, on) {
    return `<div class="tg"><div>${esc(label)}${help ? `<small>${esc(help)}</small>` : ""}</div><label class="sw"><input type="checkbox" id="${id}" ${on ? "checked" : ""}><i></i></label></div>`;
  }

  _seconds(id, label, value) {
    return `<div class="f"><label>${esc(label)}</label><input type="number" id="${id}" min="0" max="300" step="0.1" value="${value}"></div>`;
  }

  _open(kind, id) {
    const d = this._data;
    let title;
    let body;
    let canDelete = false;
    if (kind === "shade") {
      const s = d.shades.find((x) => x.id === id);
      title = this._t("edit_named", { name: s.name });
      body = `${this._nameField(s.name)}${this._roomField(s.room)}
        <div class="two">${this._seconds("up_time", this._t("up_time"), s.up_time)}${this._seconds("down_time", this._t("down_time"), s.down_time)}</div>
        ${!s.has_tilt || s.tilt_steps ? "" : s.tilt_time != null
          ? this._seconds("tilt_time", this._t("tilt_time"), s.tilt_time)
          : `<div class="two">${this._seconds("tilt_time_up", this._t("tilt_time_up"), s.tilt_time_up)}${this._seconds("tilt_time_down", this._t("tilt_time_down"), s.tilt_time_down)}</div>`}
        ${this._toggle("flip_commands", this._t("flip_commands"), this._t("flip_commands_help"), s.flip_commands)}
        ${this._toggle("flip_position", this._t("flip_position"), this._t("flip_position_help"), s.flip_position)}`;
    } else if (kind === "group") {
      const g = d.groups.find((x) => x.id === id) || { name: "", room: 0, members: [], paired: [], free: true };
      canDelete = id !== undefined && g.free && !g.paired.length;
      title = id === undefined ? this._t("new_free_group") : this._t("edit_named", { name: g.name });
      body = `${this._nameField(g.name)}${this._roomField(g.room)}
        ${g.free ? this._memberPicker(g) : `<div class="f"><span class="lb">${esc(this._t("members"))}</span><div class="chips" style="margin-top:0">${this._memberChips(g.members)}</div>
          <div class="note" style="margin-top:10px">${esc(this._t("members_on_device"))}</div></div>`}`;
    } else {
      const s =
        d.schedules.find((x) => x.id === id) ||
        { target: d.shades[0] ? `shade:${d.shades[0].id}` : "", days: ["mon", "tue", "wed", "thu", "fri"], time_ref: "clock", time: "08:00", offset: 0, action: "position", position: 100, name: "", enabled: true };
      canDelete = id !== undefined;
      title = canDelete ? this._t("edit_named", { name: s.name || this._targetName(s.target) }) : this._t("new_schedule");
      const options = [
        ...d.shades.map((x) => [`shade:${x.id}`, x.name, true]),
        ...d.groups.map((x) => [`group:${x.id}`, `${x.name} (${this._t("group")})`, x.schedulable]),
        ...(d.scenes || []).map((x) => [`scene:${x.id}`, `${x.name} (${this._t("scene")})`, true]),
      ];
      const isScene = s.target.startsWith("scene:");
      const pos = s.action === "tilt_only" ? s.tilt_position ?? 0 : s.position ?? 100;
      body = `<div class="f"><label>${esc(this._t("target"))}</label><select id="target">${options
          .map(([v, n, ok]) => `<option value="${esc(v)}" ${v === s.target ? "selected" : ""} ${ok ? "" : "disabled"}>${esc(n)}</option>`)
          .join("")}</select></div>
        <div class="f"><span class="lb">${esc(this._t("days"))}</span><div class="dpick">${WEEK.map(
          (i) => `<button type="button" data-day="${DAYS[i]}" class="${s.days.includes(DAYS[i]) ? "on" : ""}" title="${esc(this._dayLong(i))}">${esc(this._dayShort(DAYS[i]))}</button>`
        ).join("")}</div></div>
        <div class="f"><span class="lb">${esc(this._t("when"))}</span><div class="seg" id="time_ref">${["clock", "sunrise", "sunset"]
          .map((r) => `<button type="button" data-ref="${r}" class="${s.time_ref === r ? "on" : ""}">${esc(this._t(r))}</button>`)
          .join("")}</div></div>
        <div class="f ${s.time_ref === "clock" ? "" : "hide"}" id="f-time"><label>${esc(this._t("time"))}</label><input type="time" id="time" value="${esc((s.time || "08:00").slice(0, 5))}"></div>
        <div class="f ${s.time_ref === "clock" ? "hide" : ""}" id="f-offset"><label>${esc(this._t("offset"))}</label><input type="number" id="offset" min="-720" max="720" step="1" value="${s.offset || 0}"><div class="help"><span>${esc(this._t("offset_help"))}</span></div></div>
        <div class="f ${isScene ? "hide" : ""}" id="f-action"><span class="lb">${esc(this._t("action"))}</span><div class="seg" id="action">${[
          ["position", "act_position"],
          ["my", "act_my"],
          ["tilt_only", "act_tilt"],
        ]
          .map(([a, key]) => `<button type="button" data-action="${a}" class="${s.action === a || (isScene && a === "position") ? "on" : ""}">${esc(this._t(key))}</button>`)
          .join("")}</div></div>
        <div class="f ${isScene || s.action === "my" ? "hide" : ""}" id="f-pos"><label id="pos-label">${esc(this._t(s.action === "tilt_only" ? "tilt" : "position"))}</label>
          <div class="range"><input type="range" id="pos" min="0" max="100" value="${pos}"><b id="pos-value">${pos} %</b></div></div>
        ${this._nameField(s.name, true)}
        ${this._toggle("enabled", this._t("enabled"), this._t("enabled_help"), s.enabled)}`;
    }
    this._edit = { kind, id };
    const drawer = this.shadowRoot.getElementById("drawer");
    drawer.innerHTML = `<div class="dr-head"><h3>${esc(title)}</h3><button class="ib" data-act="close" aria-label="${esc(this._t("close"))}">${icon("close")}</button></div>
      <div class="dr-body"><div class="err hide" id="err"></div>${body}</div>
      <div class="dr-foot">${canDelete ? `<button class="btn danger" data-act="delete-${kind}">${icon("del", "s")}${esc(this._t("delete"))}</button>` : ""}
        <div class="r"><button class="btn" data-act="close">${esc(this._t("cancel"))}</button><button class="btn fill" data-act="save" id="save">${esc(this._t("save"))}</button></div></div>`;
    this.setAttribute("editing", "");
    this._checkName();
  }

  _close() {
    this.removeAttribute("editing");
    this._edit = null;
  }

  _checkName() {
    const root = this.shadowRoot;
    const input = root.getElementById("name");
    if (!input) return true;
    const value = input.value.trim();
    const max = this._data.name_max;
    const n = bytes(value);
    const optional = Boolean(input.dataset.optional);
    const bad = n > max || (!value && !optional);
    root.getElementById("f-name").classList.toggle("bad", bad);
    root.getElementById("name-count").textContent = `${n} / ${max}`;
    root.getElementById("name-help").textContent = !value && !optional ? this._t("name_empty") : n > max ? this._t("name_long") : this._t("name_help");
    root.getElementById("save").disabled = bad;
    return !bad;
  }

  _val(id) {
    return this.shadowRoot.getElementById(id)?.value;
  }

  _checked(id) {
    return Boolean(this.shadowRoot.getElementById(id)?.checked);
  }

  async _save() {
    if (!this._checkName()) return;
    const root = this.shadowRoot;
    const { kind, id } = this._edit;
    const name = this._val("name").trim();
    const entry_id = this._entry;
    let call;
    if (kind === "shade") {
      const s = this._data.shades.find((x) => x.id === id);
      const msg = {
        entry_id, shade_id: id, name, room: Number(this._val("room")),
        up_time: Number(this._val("up_time")), down_time: Number(this._val("down_time")),
        flip_commands: this._checked("flip_commands"), flip_position: this._checked("flip_position"),
      };
      const timed = s.has_tilt && !s.tilt_steps;
      if (timed && s.tilt_time != null) msg.tilt_time = Number(this._val("tilt_time"));
      else if (timed) Object.assign(msg, { tilt_time_up: Number(this._val("tilt_time_up")), tilt_time_down: Number(this._val("tilt_time_down")) });
      call = this._ws("save_shade", msg);
    } else if (kind === "group") {
      const msg = { entry_id, name, room: Number(this._val("room")) };
      if (root.querySelector("[data-member]")) msg.members = this._pickedMembers();
      call = id === undefined ? this._ws("add_group", msg) : this._ws("save_group", { ...msg, group_id: id });
    } else {
      const target = this._val("target");
      const action = target.startsWith("scene:") ? "scene" : root.querySelector("#action .on")?.dataset.action || "position";
      const msg = {
        entry_id,
        target,
        days: [...root.querySelectorAll("[data-day].on")].map((x) => x.dataset.day),
        time_ref: root.querySelector("#time_ref .on")?.dataset.ref || "clock",
        time: this._val("time"),
        offset: Number(this._val("offset")) || 0,
        action,
        name,
        enabled: this._checked("enabled"),
      };
      if (action === "position") msg.position = Number(this._val("pos"));
      if (action === "tilt_only") msg.tilt_position = Number(this._val("pos"));
      if (id !== undefined) msg.schedule_id = id;
      call = this._ws("save_schedule", msg);
    }
    root.getElementById("save").disabled = true;
    try {
      await call;
      this._close();
      this._toast(this._t("saved"));
      await this._loadState();
    } catch (err) {
      const box = root.getElementById("err");
      box.textContent = this._error(err);
      box.classList.remove("hide");
      box.scrollIntoView({ block: "nearest" });
      root.getElementById("save").disabled = false;
    }
  }

  _error(err) {
    const key = `err_${err?.code}`;
    return key in this._texts ? this._t(key, { max: this._data?.name_max ?? 20 }) : this._t("err_failed");
  }

  _toast(text) {
    const el = this.shadowRoot.getElementById("toast");
    el.textContent = text;
    el.classList.add("on");
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => el.classList.remove("on"), 2800);
  }

  _confirm(text, okLabel) {
    return new Promise((resolve) => {
      const box = document.createElement("div");
      box.className = "dialog";
      box.innerHTML = `<div class="box"><p>${esc(text)}</p><div class="r"><button class="btn" data-r="0">${esc(this._t("cancel"))}</button><button class="btn fill" data-r="1">${esc(okLabel)}</button></div></div>`;
      box.addEventListener("click", (e) => {
        const b = e.target.closest("[data-r]");
        if (!b && e.target !== box) return;
        e.stopPropagation();
        box.remove();
        resolve(b?.dataset.r === "1");
      });
      this.shadowRoot.appendChild(box);
    });
  }

  async _run(promise, done) {
    try {
      await promise;
      if (done) this._toast(done);
    } catch (err) {
      this._toast(this._error(err));
    }
    await this._loadState();
  }

  async _click(e) {
    const b = e.target.closest("button, a, [data-act]");
    if (!b) return;
    if (b.dataset.tab) {
      this._tab = b.dataset.tab;
      try {
        sessionStorage.setItem(`${STORE}:tab`, this._tab);
      } catch {}
      this._render();
      return;
    }
    if (b.dataset.day !== undefined) {
      b.classList.toggle("on");
      return;
    }
    if (b.dataset.ref) {
      b.parentNode.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
      this.shadowRoot.getElementById("f-time").classList.toggle("hide", b.dataset.ref !== "clock");
      this.shadowRoot.getElementById("f-offset").classList.toggle("hide", b.dataset.ref === "clock");
      return;
    }
    if (b.dataset.action) {
      b.parentNode.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
      this.shadowRoot.getElementById("f-pos").classList.toggle("hide", b.dataset.action === "my");
      this.shadowRoot.getElementById("pos-label").textContent = this._t(b.dataset.action === "tilt_only" ? "tilt" : "position");
      return;
    }
    const act = b.dataset.act;
    const entry_id = this._entry;
    switch (act) {
      case "menu":
        this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
        break;
      case "edit":
        this._open(b.dataset.kind, b.dataset.id === undefined ? undefined : Number(b.dataset.id));
        break;
      case "close":
        this._close();
        break;
      case "save":
        await this._save();
        break;
      case "info":
        this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: b.dataset.entity }, bubbles: true, composed: true }));
        break;
      case "run-scene": {
        const sc = this._data.scenes.find((x) => String(x.id) === b.dataset.id);
        if (!sc?.entity_id) break;
        if (sc.confirm && !(await this._confirm(this._t("confirm_scene", { name: sc.name }), this._t("run")))) break;
        this._hass.callService("scene", "turn_on", { entity_id: sc.entity_id });
        break;
      }
      case "delete-group": {
        const g = this._data.groups.find((x) => x.id === this._edit.id);
        const n = (this._data.schedules || []).filter((s) => s.target === `group:${g.id}`).length;
        const text = this._t("confirm_delete_group", { name: g.name }) + (n ? ` ${this._t("confirm_delete_group_schedules", { n })}` : "");
        if (await this._confirm(text, this._t("delete"))) {
          this._close();
          await this._run(this._ws("delete_group", { entry_id, group_id: g.id }), this._t("group_deleted"));
        }
        break;
      }
      case "delete-schedule":
        if (await this._confirm(this._t("confirm_delete_schedule"), this._t("delete"))) {
          const id = this._edit.id;
          this._close();
          await this._run(this._ws("delete_schedule", { entry_id, schedule_id: id }), this._t("deleted"));
        }
        break;
      case "backup":
        b.disabled = true;
        await this._run(this._ws("backup", { entry_id }), this._t("backup_done"));
        break;
      case "delete-backup":
        if (await this._confirm(this._t("confirm_delete_backup", { name: b.dataset.name }), this._t("delete")))
          await this._run(this._ws("delete_backup", { entry_id, name: b.dataset.name }), this._t("deleted"));
        break;
      case "bday": {
        const days = this._data.backup_schedule.days;
        const d = b.dataset.d;
        await this._saveBackupSchedule({ days: days.includes(d) ? days.filter((x) => x !== d) : [...days, d] });
        break;
      }
      case "all-days":
        await this._saveBackupSchedule({ days: this._data.backup_schedule.days.length === DAYS.length ? [] : [...DAYS] });
        break;
      case "delete-backups":
        if (await this._confirm(this._t("confirm_delete_backups"), this._t("delete_all")))
          await this._run(this._ws("delete_backup", { entry_id }), this._t("deleted"));
        break;
      case "download":
        try {
          const { url } = await this._ws("download_backup", { entry_id, name: b.dataset.name });
          const a = document.createElement("a");
          a.href = url;
          a.download = b.dataset.name;
          a.target = "_blank";
          a.rel = "noreferrer";
          this.shadowRoot.appendChild(a);
          a.click();
          a.remove();
        } catch (err) {
          this._toast(this._error(err));
        }
        break;
      case "install":
        b.disabled = true;
        this._hass.callService("update", "install", { entity_id: this._device.update_entity }).catch((err) => this._toast(this._error(err)));
        break;
      case "reconfigure":
        history.pushState(null, "", "/config/integrations/integration/espsomfy_rts_enhanced");
        window.dispatchEvent(new CustomEvent("location-changed"));
        break;
      default:
        break;
    }
  }

  _input(e) {
    if (e.target.id === "name") this._checkName();
    if (e.target.id === "pos") this.shadowRoot.getElementById("pos-value").textContent = `${e.target.value} %`;
  }

  async _change(e) {
    const t = e.target;
    const entry_id = this._entry;
    if (t.id === "target") {
      const root = this.shadowRoot;
      const isScene = t.value.startsWith("scene:");
      const action = root.querySelector("#action .on")?.dataset.action;
      root.getElementById("f-action").classList.toggle("hide", isScene);
      root.getElementById("f-pos").classList.toggle("hide", isScene || action === "my");
    } else if (t.dataset.member) {
      const shown = new Set(this._data.shades.map((s) => s.id));
      const g = this._data.groups.find((x) => x.id === this._edit.id);
      const hidden = (g?.members || []).filter((id) => !shown.has(id));
      this.shadowRoot.getElementById("mixed").innerHTML = this._mixedBanner([...hidden, ...this._pickedMembers()]);
    } else if (t.dataset.act === "device") {
      this._entry = t.value;
      try {
        localStorage.setItem(STORE, t.value);
      } catch {
        this._entry = t.value;
      }
      this._data = null;
      this._render();
      await this._loadState();
    } else if (t.dataset.act === "enable") {
      await this._run(this._ws("enable_schedule", { entry_id, schedule_id: Number(t.dataset.id), enabled: t.checked }));
    } else if (t.dataset.act === "backup-auto") {
      await this._saveBackupSchedule({ auto: t.checked });
    } else if (t.dataset.act === "backup-at" && t.value) {
      await this._saveBackupSchedule({ at: t.value });
    } else if (t.dataset.act === "dev-channel") {
      await this._run(this._ws("dev_channel", { entry_id, enabled: t.checked }), this._t("saved"));
    } else if (t.dataset.act === "sidebar") {
      this._sidebar = t.checked;
      await this._run(
        this._hass.callWS({ type: "frontend/update_panel", url_path: this._hass.panelUrl, show_in_sidebar: t.checked }),
        this._t("saved")
      );
    }
  }
}

customElements.define("espsomfy-rts-panel", EspsomfyRtsPanel);
