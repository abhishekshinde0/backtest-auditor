"use strict";
const D = window.DATA, FRESH = `Data as of ${nice(D.data_to)}`, NAV = { dashboard: "Audit report", compare: "Audit summary", test: "Custom data", method: "Methodology" };
const OPINION = { CLEAN: "Clean opinion", QUALIFIED: "Qualified opinion", ADVERSE: "Adverse opinion" }, RESULT = { PASS: "Pass", CONCERN: "Concern", FAIL: "Fail", "NOT TESTED": "Not tested" };
const S = [{ key: "strategy", name: "Strategy", color: "var(--s1)" }, { key: "hold", name: "Buy and hold", color: "var(--s2)" }];
const state = { page: "dashboard", rule: Object.keys(D.rules)[0], market: Object.keys(D.markets)[0] };
let file = null; // a visitor's own audit: {text, name, rule, cost, trials, result}
const card = (title, right, ...body) => h("section", { class: "card" }, h("div", { class: "top" }, h("h2", {}, title), right), h("div", { class: "body" }, body));
const signed = (v, text) => (v > 0 ? "+" : "") + text;
function kpi(name, value, ...lines) { return h("div", { class: "card kpi" }, h("div", { class: "l" }, name), h("div", { class: "v" }, value), h("dl", {}, lines.flatMap(([a, b, tone]) => [h("dt", {}, a), h("dd", { class: tone }, b)]))); }
const alertBox = (text, bad) => h("div", { class: "alert" + (bad ? " bad" : "") }, text);
function versus(name, a, b, percent) { const gap = Math.round((a - b) * (percent ? 1000 : 100)) / (percent ? 1000 : 100), f = v => percent ? pct(v) : num(v);
  return kpi(name, f(a), ["Buy and hold", f(b)], ["Difference", signed(gap, percent ? pct(gap).replace("%", " pp") : num(gap)), gap > 0 ? "up" : gap < 0 ? "down" : null]); }
function saveState() { history.replaceState(null, "", "#" + new URLSearchParams(state)); }
function readState() { const q = new URLSearchParams(location.hash.slice(1)); for (const [k, set] of Object.entries({ page: NAV, rule: D.rules, market: D.markets })) if (Object.hasOwn(set, q.get(k) ?? "")) state[k] = q.get(k); }
const go = change => { Object.assign(state, change); render(); };

function render() {
  saveState(); document.querySelectorAll("nav a").forEach(a => a.toggleAttribute("aria-current", a.dataset.page === state.page));
  $("rule").value = state.rule; $("market").value = state.market; $("controls").hidden = state.page !== "dashboard";
  $("title").textContent = NAV[state.page];
  $("sub").textContent = { compare: "Audit opinion for each strategy and market.", test: "Audit a strategy using your own daily price series.", method: "Audit tests, opinions and assumptions." }[state.page] || "";
  if (state.page === "compare") return compare();
  if (state.page === "test") return test();
  if (state.page === "method") return method();
  const r = D.results[state.market][state.rule], rule = D.rules[state.rule];
  $("title").textContent = `${rule.name} on ${D.markets[state.market].name}`; $("sub").textContent = period(r);
  report($("page"), r, rule.about);
}
const period = r => `Audit period from ${nice(r.from)} to ${nice(r.to)}, with transaction costs of ${r.cost_bps} basis points per side.`;
function report(el, r, about) {
  const a = r.stats.strategy, b = r.stats.hold, count = k => r.findings.filter(f => f.result === k).length, of = part => S.map(s => ({ ...s, values: r[part][s.key] }));
  const tone = { CLEAN: "good", QUALIFIED: "warn", ADVERSE: "bad" }[r.opinion], c1 = h("div", { class: "chart" }), c2 = h("div", { class: "chart" }), c3 = h("div", { class: "chart" });
  const log = Math.min(...r.curve.strategy, ...r.curve.hold) > .5;
  el.replaceChildren(
    h("section", { class: "card banner " + tone }, h("b", {}, mark(r.opinion === "CLEAN" ? "PASS" : r.opinion, OPINION[r.opinion])), h("p", {}, r.basis)),
    h("div", { class: "kpis" }, versus("Annualised return", a.return, b.return, true), versus("Sharpe ratio", a.sharpe, b.sharpe), versus("Maximum drawdown", a.fall, b.fall, true),
      kpi("Market exposure", pct(a.time_in), ["Buy and hold", "100.0%"], ["Difference", pct(a.time_in - 1).replace("%", " pp")]),
      kpi("Tests passed", `${count("PASS")} of ${r.findings.length}`, ["Concerns", String(count("CONCERN"))], ["Failed", String(count("FAIL"))], ["Not tested", String(count("NOT TESTED"))])),
    card("Audit findings", null, table(["Test", "Result", "Evidence"], r.findings.map(f => [h("b", {}, f.test), mark(f.result, RESULT[f.result]), f.evidence])), about && h("p", { class: "note", style: "margin-top:12px" }, about)),
    card("Growth of 100", legend(S), c1, h("p", { class: "note" }, `Both series start at 100 on ${nice(r.dates[0])}${log ? " and are shown on a logarithmic scale" : ""}.`)),
    h("div", { class: "half" }, card("Drawdown", legend(S), c2), card("Calendar year return", legend(S, true), c3)),
    h("div", { class: "half" },
      card("Sensitivity to transaction costs", null, table(["Cost per side", "Annualised return"], r.costs.map(c => [`${c.bps} bps`, pct(c.return)]), [1]), h("p", { class: "note", style: "margin-top:10px" }, "One basis point (bps) equals 0.01%.")),
      card("Calendar year return table", null, h("div", { style: "max-height:300px;overflow:auto" }, table(["Year", "Strategy", "Buy and hold", "Difference"], [...r.years].reverse().map(y => [String(y.year), pct(y.strategy), pct(y.hold), signed(Math.round((y.strategy - y.hold) * 1000), pct(y.strategy - y.hold).replace("%", " pp"))]), [1, 2, 3])))));
  lineChart(c1, { dates: r.dates, series: of("curve"), log, label: "Growth of 100", fmt: (v, f) => v >= 1000 ? Math.round(v).toLocaleString("en") : num(v, f ? 1 : v < 5 ? 1 : 0) });
  lineChart(c2, { dates: r.dates, series: of("fall"), zeroTop: true, area: true, height: 230, label: "Drawdown", fmt: (v, f) => pct(v, f ? 1 : 0) });
  barChart(c3, { names: r.years.map(y => y.year), series: S.map(s => ({ ...s, values: r.years.map(y => y[s.key]) })), label: "Calendar year return", fmt: (v, f) => pct(v, f ? 1 : 0) });
}
function compare() {
  const all = Object.values(D.results).flatMap(Object.values), n = k => all.filter(r => r.opinion === k).length, line = ["Audits performed", String(all.length)];
  $("page").replaceChildren(
    h("div", { class: "kpis" }, kpi("Clean opinions", String(n("CLEAN")), line), kpi("Qualified opinions", String(n("QUALIFIED")), line), kpi("Adverse opinions", String(n("ADVERSE")), line)),
    card("Audit opinion by strategy and market", null, h("div", { class: "scroll" }, h("table", { class: "matrix" }, h("thead", {}, h("tr", {}, h("th", {}, "Strategy"), Object.values(D.markets).map(m => h("th", {}, m.name)))),
      h("tbody", {}, Object.entries(D.rules).map(([k, rule]) => h("tr", {}, h("td", {}, h("b", {}, rule.name)), Object.keys(D.markets).map(m => { const r = D.results[m][k]; return h("td", {}, h("button", { type: "button", class: "cell", onclick: () => { go({ page: "dashboard", rule: k, market: m }); scrollTo(0, 0); } },
        mark(r.opinion === "CLEAN" ? "PASS" : r.opinion, OPINION[r.opinion].split(" ")[0]), h("small", {}, "Sharpe ratio", h("span", {}, num(r.stats.strategy.sharpe))), h("small", {}, "Buy and hold", h("span", {}, num(r.stats.hold.sharpe))))); })))))),
      h("p", { class: "note", style: "margin-top:12px" }, "The look-ahead control case deliberately uses future prices and is expected to receive an adverse opinion. Select a cell to view the full audit report.")));
}
function test() {
  const f = file ??= { rule: "trend", cost: 10, trials: 1 }, status = h("div", { role: "status" }), out = h("div", { class: "stack" });
  const say = (t, bad) => status.replaceChildren(t ? alertBox(t, bad) : "");
  const names = Object.entries(D.rules).filter(([k]) => k !== "cheat").map(([k, r]) => [k, `${r.name} on uploaded prices`]).concat([["positions", "Positions recorded in the file"]]);
  const pick = h("select", { onchange: e => { f.rule = e.target.value; run(); } }, names.map(([k, n]) => h("option", { value: k, selected: k === f.rule }, n)));
  const field = (key, min, max) => h("input", { type: "number", min, max, step: 1, value: f[key], onchange: e => { f[key] = Number(e.target.value) || 0; run(); } });
  const show = () => { if (f.result) report(out, f.result, `${names.find(([k]) => k === f.rule)[1]}: ${f.name}. ${period(f.result)}`); };
  async function run() {
    if (!f.text) return; out.style.opacity = .4;
    try { f.result = await callPython({ sources: D.sources, packages: ["pandas", "scipy"], say, module: "backtest_auditor.web", fn: "from_upload", args: { text: f.text, rule: f.rule, cost_bps: f.cost, trials: f.trials || null } }); say(""); show(); }
    catch (e) { f.result = null; out.replaceChildren(); say(e.message, true); }
    out.style.opacity = 1;
  }
  $("page").replaceChildren(card("Audit custom data", null,
    h("p", {}, "The file must contain a date column and a close column covering at least 252 trading days. A position column (1 for long, 0 for cash and -1 for short) is required only when auditing recorded positions."),
    h("div", { class: "form", style: "margin-top:14px" }, h("label", {}, "Strategy ", pick), h("label", {}, "Cost per side (bps) ", field("cost", 0, 500)), h("label", {}, "Variants tested ", field("trials", 1, 100000)), h("button", { type: "button", onclick: sample }, "Download sample file")),
    filePicker((text, name) => { Object.assign(f, { text, name }); run(); }, "The file is processed in your browser and is not uploaded to a server. It is discarded when the page is closed."), status), out);
  show();
}
function sample() { // simulated prices with the positions of a 50-day moving average
  let seed = 7, p = 100; const u = () => (seed = seed * 16807 % 2147483647) / 2147483647, rows = ["date,close,position"], past = [];
  for (let d = new Date(Date.UTC(2021, 0, 4)); rows.length <= 1200; d.setUTCDate(d.getUTCDate() + 1)) { if (d.getUTCDay() % 6 === 0) continue;
    p *= 1 + .0004 + .011 * Math.sqrt(-2 * Math.log(u())) * Math.cos(2 * Math.PI * u()); past.push(p); const avg = past.slice(-50).reduce((a, b) => a + b) / Math.min(50, past.length);
    rows.push(`${d.toISOString().slice(0, 10)},${p.toFixed(2)},${past.length >= 50 && p > avg ? 1 : 0}`); }
  saveText("sample_backtest.csv", rows.join("\n"));
}
function method() {
  $("page").replaceChildren(
    card("Audit tests", null, table(["Test", "Procedure", "Exception criteria"], [
      ["Look-ahead", "The strategy is recalculated on 60 dates with all later prices withheld.", "Fail if any position changes."],
      ["Price data", "Each closing price is compared with the median of the five surrounding observations.", "Fail above 30%. Concern above 10%, or above eight times the typical daily move if higher."],
      ["Trading costs", "The break-even cost is calculated as gross profit divided by total turnover.", "Fail if net profit is not positive. Concern if the break-even cost is below twice the assumed cost."],
      ["Delay", "Execution is delayed by one bar.", "Concern if the Sharpe ratio falls by more than half."],
      ["Multiple testing", "The deflated Sharpe ratio adjusts for the declared number of variants, skewness and kurtosis.", "Concern below 95%. Fail below 80%."],
      ["Sample size", "The number of position changes is counted.", "Concern below 30."],
      ["Concentration", "The best 1% of trading days are excluded.", "Concern if the remaining return is not positive."],
      ["Stability", "The Sharpe ratio is calculated for consecutive thirds of the period.", "Concern if any ratio is zero or below."],
      ["Survivorship", "The author's declaration on the investment universe is considered.", "Fail if only surviving constituents are included. Not tested if undeclared."]].map(([a, b, c]) => [h("b", {}, a), b, c]))),
    h("div", { class: "half" },
      card("Audit opinions", null, h("ul", {}, [["Clean", "No exceptions were identified in the tests performed."], ["Qualified", "At least one test raised a concern or could not be performed."], ["Adverse", "At least one test failed."]].map(([a, b]) => h("li", {}, h("b", {}, a + ". "), b))), h("p", { class: "note" }, "The terms are adopted from financial audit reports. The review is not an audit performed under any auditing standard.")),
      card("Measurement and assumptions", null, h("ul", {}, [["Execution", "Positions are determined and executed at the daily close and earn the return to the next close."], ["Buy and hold", "The benchmark is a continuous investment in the same market, without transaction costs."], ["Sharpe ratio", "The ratio is annualised and assumes a risk-free rate of zero."], ["Variants tested", `The published audits declare ${Object.keys(D.markets).length * 3} variants, representing three strategies in ${Object.keys(D.markets).length} markets.`], ["Limitations", "The tests cover one instrument at a time. The number of variants and the survivorship status rely on the author's declaration."]].map(([a, b]) => h("li", {}, h("b", {}, a + ". "), b))),
        h("p", {}, h("a", { href: "https://github.com/abhishekshinde0/backtest-auditor/blob/main/docs/METHOD.md" }, "View the full methodology")))));
}
for (const [k, r] of Object.entries(D.rules)) $("rule").append(h("option", { value: k }, r.name));
for (const [k, m] of Object.entries(D.markets)) $("market").append(h("option", { value: k }, m.name));
$("rule").onchange = e => go({ rule: e.target.value }); $("market").onchange = e => go({ market: e.target.value });
document.querySelectorAll("nav a").forEach(a => a.onclick = e => { e.preventDefault(); go({ page: a.dataset.page }); scrollTo(0, 0); });
const age = Math.floor((Date.now() - new Date(D.built)) / 864e5);
$("fresh").textContent = FRESH; $("fresh").title = `Last updated ${new Date(D.built).toLocaleString("en-GB")}`; $("fresh").classList.toggle("old", age > 5);
if (age > 5) { $("notices").append(alertBox(`The data was last updated ${age} days ago.`)); $("notices").style.marginBottom = "14px"; }
const setTheme = t => { document.documentElement.dataset.theme = t; $("theme").textContent = t === "dark" ? "Light" : "Dark"; try { localStorage.setItem("theme", t); } catch { } };
let saved; try { saved = localStorage.getItem("theme"); } catch { } setTheme(saved || "light"); $("theme").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
readState(); render(); addEventListener("hashchange", () => { readState(); render(); });
