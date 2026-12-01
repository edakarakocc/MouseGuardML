import {button, element, selector} from "./player.mjs";

let focusKey = "";

export function mountTable(parent, args, publish) {
  const {classes, columns, rows, order, page, pages, count, identity, ascending, trajectory, lang} = args;
  const en = lang === "en";
  const locale = en ? "en-US" : "tr-TR";
  const whole = new Intl.NumberFormat(locale);
  const float = new Intl.NumberFormat(locale, {maximumSignificantDigits: 4});
  const root = element("section", null, "mg-data");
  const table = element("table", null, "mg-feature-table");
  const body = table.createTBody();
  const heading = table.createTHead().insertRow();
  const detail = element("div", null, "mg-row-detail");
  detail.hidden = true;
  const navigation = element("nav", null, "mg-pagination");
  navigation.setAttribute("aria-label", en ? "Result pages" : "Sonuç sayfaları");

  function send(action, value, focus = "") {
    focusKey = focus;
    publish({identity, action, value});
  }

  function chip(label) {
    const tag = element("span", classes[label], "mg-class-tag");
    tag.dataset.class = label;
    return tag;
  }

  function formatted(value, i) {
    if (i === 1) return classes[value];
    return i < 4 ? whole.format(value) : float.format(value);
  }

  function open(row, trigger) {
    root.querySelectorAll(".mg-row-link").forEach(control =>
      control.setAttribute("aria-expanded", String(control.dataset.row === String(row[0]))));
    detail.hidden = false;
    const title = element("h2", (en ? "Record #" : "Kayıt #") + (row[0] + 1));
    const header = element("div", null, "mg-detail-header");
    const close = button(en ? "Close" : "Kapat", () => {
      detail.hidden = true;
      trigger.setAttribute("aria-expanded", "false");
      trigger.focus();
    });
    header.append(title, chip(row[1]), close);
    const values = element("dl", null, "mg-record-values");
    for (let i = 2; i < columns.length; i++) {
      const item = element("div");
      const dd = element("dd", formatted(row[i], i));
      dd.title = String(row[i]);
      item.append(element("dt", columns[i][2]), dd);
      values.append(item);
    }
    detail.replaceChildren(header, values);
    if (trajectory) detail.append(button(en ? "Open row trajectory" : "Satırın yörüngesini aç",
      () => send("trajectory", row[0]), "primary"));
    detail.focus();
  }

  for (const [key, short, full] of columns) {
    const cell = element("th");
    cell.scope = "col";
    if (order === key) cell.setAttribute("aria-sort", ascending ? "ascending" : "descending");
    const control = button(short + (order === key ? ascending ? " ↑" : " ↓" : ""), () => send("sort", key, key));
    control.title = full;
    control.setAttribute("aria-label", full);
    control.dataset.focus = key;
    cell.append(control);
    heading.append(cell);
  }

  detail.tabIndex = -1;
  for (const row of rows) {
    const line = body.insertRow();
    const index = line.insertCell();
    const trigger = button("#" + whole.format(row[0] + 1), () => open(row, trigger), "mg-row-link");
    trigger.dataset.row = String(row[0]);
    trigger.setAttribute("aria-label", (en ? "Inspect row " : "Satırı incele ") + (row[0] + 1));
    trigger.setAttribute("aria-expanded", "false");
    index.append(trigger);
    line.insertCell().append(chip(row[1]));
    for (let i = 2; i < columns.length; i++) {
      const cell = line.insertCell();
      cell.textContent = formatted(row[i], i);
      cell.title = String(row[i]);
      cell.classList.add("mg-measure");
    }
  }

  function pageButton(name, number, description, active = false, disabled = false) {
    const control = button(name, () => send("page", number, description));
    control.disabled = disabled;
    control.setAttribute("aria-label", description);
    control.dataset.focus = description;
    if (active) control.setAttribute("aria-current", "page");
    navigation.append(control);
  }

  const [mobileOrder, mobileSelect] = selector(en ? "Sort" : "Sırala",
    Object.fromEntries(columns.map(([key, title]) => [key, title])),
    key => send("sort", key, "mobile-sort"));
  mobileOrder.className = "mg-mobile-sort";
  mobileSelect.value = order;
  mobileSelect.dataset.focus = "mobile-sort";
  const direction = button(ascending ? "↑" : "↓", () => send("sort", order, "mobile-sort"));
  direction.setAttribute("aria-label", ascending
    ? (en ? "Ascending. Switch to descending" : "Artan. Azalan sıraya geç")
    : (en ? "Descending. Switch to ascending" : "Azalan. Artan sıraya geç"));
  mobileOrder.append(direction);
  const past = en ? "Previous page" : "Önceki sayfa";
  const next = en ? "Next page" : "Sonraki sayfa";
  pageButton("←", page - 1, past, false, page <= 1);
  const marks = [...new Set([1, page - 1, page, page + 1, pages])].filter(i => i >= 1 && i <= pages).sort((a, b) => a - b);
  marks.forEach((number, index) => {
    if (marks[index - 1] && number - marks[index - 1] > 1) navigation.append(element("span", "…"));
    pageButton(whole.format(number), number, (en ? "Page " : "Sayfa ") + number, number === page, number === page);
  });
  pageButton("→", page + 1, next, false, page >= pages);
  const footer = element("div", null, "mg-page-footer");
  const first = (page - 1) * 10 + 1;
  footer.append(element("p", whole.format(first) + "–" + whole.format(first + rows.length - 1) +
    " / " + whole.format(count)), navigation);
  root.append(mobileOrder, table, footer, detail);
  parent.append(root);
  if (focusKey) {
    const focus = [...root.querySelectorAll("[data-focus]")].find(control => control.dataset.focus === focusKey);
    if (focus && !focus.disabled) focus.focus({preventScroll: true});
    else { navigation.tabIndex = -1; navigation.focus({preventScroll: true}); }
    focusKey = "";
  }
  return {stop() { root.remove(); }};
}
