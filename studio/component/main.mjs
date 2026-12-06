import {mountCapture, mountLab} from "./capture.mjs";
import {mountPlayer} from "./player.mjs";
import {setLanguage, t} from "./i18n.mjs";
import {mountTable} from "./table.mjs";
import {mountDemo} from "./demo.mjs";

const app = document.getElementById("app");
let view = null;
let identity = "";
let lastHeight = 0;
const post = (type, fields = {}) => window.parent.postMessage({isStreamlitMessage: true, type, ...fields}, "*");
const value = payload => post("streamlit:setComponentValue", {value: payload, dataType: "json"});

window.addEventListener("message", event => {
  if (event.source !== window.parent || event.data?.type !== "streamlit:render") return;
  const args = event.data.args;
  if (!args) return;
  setLanguage(args.lang);
  document.documentElement.lang = args.lang === "en" ? "en" : "tr";
  app.setAttribute("aria-label", t("Fare hareketi çalışma alanı"));
  document.title = t("MouseGuard yörünge bileşeni");
  const theme = args.dark ? "dark" : "light";
  const themeChanged = document.documentElement.dataset.theme !== theme;
  document.documentElement.dataset.theme = theme;
  if (identity !== args.identity) {
    identity = args.identity;
    view?.stop();
    if (args.view === "live") view = mountCapture(app, value);
    else if (args.view === "lab") view = mountLab(app, value);
    else if (args.view === "demo") view = mountDemo(app, args, value);
    else if (args.view === "table") view = mountTable(app, args, value);
    else view = mountPlayer(app, args.traces, {
      compact: args.compact, startFull: true,
      onSelect: (label, index) => value({identity, label, index, action: "trace"}),
    });
    app.dataset.viewIdentity = identity;
  } else if (themeChanged) view?.refresh();
});

const resize = new ResizeObserver(() => {
  const height = Math.ceil(app.getBoundingClientRect().height);
  if (height > 0 && height !== lastHeight) {
    lastHeight = height;
    post("streamlit:setFrameHeight", {height});
  }
});
resize.observe(app);
post("streamlit:componentReady", {apiVersion: 1});
