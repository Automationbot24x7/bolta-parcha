(() => {
"use strict";
const D = JSON.parse(document.getElementById("data").textContent);
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const LETTERS = ["a", "b", "c", "d", "e"];
const label = o => D.labels["abcde".indexOf(o)];                /* the options as they are printed: A to D, or 1 to 4 */
const KEY = "bolta-parcha:" + D.id;
const store = {
  get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } },
  put(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { $("#storage-error").hidden = false; } },
};

const fresh = () => ({ mode: "", clock: true, extra: true, used: 0, cur: 0, a: {}, m: {}, over: false, begun: false });
let S = Object.assign(fresh(), store.get(KEY) || {});
let P = Object.assign({ size: 100, theme: "", maths: "words", rate: 1.1, voice: "", keys: true }, store.get("bolta-parcha:settings") || {});
const save = () => store.put(KEY, S);
const Q = D.questions, N = Q.length;
const sec = Q.map(q => $("#q" + q.n));
const place = Object.fromEntries(Q.map((q, i) => [q.n, i]));
const total = () => (D.minutes + (S.extra ? D.extra : 0)) * 60;
const status = t => { $("#polite").textContent = ""; setTimeout(() => { $("#polite").textContent = t; }, 60); };

/* ---------------------------------------------------------------- the built-in voice */
const Voice = {
  parts: [], at: 0, on: false, turn: 0, voices: [],
  works: "speechSynthesis" in window,
  load() {
    if (!this.works) return;
    const all = speechSynthesis.getVoices().filter(v => /^en/i.test(v.lang) && v.localService);
    const rank = v => (/en.IN/i.test(v.lang) ? 0 : /en.GB/i.test(v.lang) ? 1 : 2) + (v.localService ? 0 : .5);
    this.voices = all.sort((a, b) => rank(a) - rank(b));
    const s = $("#s-voice");
    s.replaceChildren(...this.voices.map(v => new Option(`${v.name} (${v.lang})`, v.voiceURI)));
    if (P.voice) s.value = P.voice;
  },
  pick() { return this.voices.find(v => v.voiceURI === P.voice) || this.voices[0]; },
  say(parts, then) {
    this.stop();
    this.parts = parts.flatMap(p => pieces(p.t).map(t => ({ t, el: p.el })));
    this.at = 0; this.then = then; this.on = true;
    this.next();
  },
  next() {
    const turn = ++this.turn, p = this.parts[this.at];
    light(p && p.el);
    if (!p) { this.on = false; button(); if (this.then) this.then(); return; }
    button();
    if (!this.works || !this.pick()) {
      this.on = false; button();
      $("#voice-error").hidden = false;
      return;
    }
    $("#voice-error").hidden = true;
    const u = new SpeechSynthesisUtterance(p.t);
    const v = this.pick();
    if (v) { u.voice = v; u.lang = v.lang; } else u.lang = "en-IN";
    u.rate = P.rate;
    u.onend = () => { if (turn === this.turn && this.on) { this.at++; this.next(); } };
    u.onerror = () => { if (turn === this.turn && this.on) { this.on = false; button(); $("#voice-error").hidden = false; } };
    window.__spoken = (window.__spoken || []); window.__spoken.push(p.t);
    speechSynthesis.speak(u);
  },
  hush() { this.turn++; if (this.works) speechSynthesis.cancel(); },
  stop() { this.on = false; this.hush(); light(null); button(); },
  pause() { this.on = false; this.hush(); button(); },
  resume() { if (this.at >= this.parts.length) return read(); this.on = true; this.next(); },
  step(d) {
    if (!this.parts.length) return read();
    let i = this.at, el = this.parts[Math.min(i, this.parts.length - 1)].el;
    if (d < 0) { while (i > 0 && this.parts[i - 1].el === el) i--; i--; el = (this.parts[i] || {}).el; while (i > 0 && this.parts[i - 1].el === el) i--; }
    else { while (i < this.parts.length && this.parts[i].el === el) i++; }
    this.hush(); this.at = Math.max(0, Math.min(i, this.parts.length)); this.on = true; this.next();
  },
};
/* long sentences are cut at a comma or a stop: some voices fall silent after fifteen seconds */
function pieces(t) {
  const out = [];
  while (t.length > 190) {
    let k = Math.max(t.lastIndexOf(". ", 190), t.lastIndexOf("; ", 190), t.lastIndexOf("? ", 190));
    if (k < 60) k = t.lastIndexOf(", ", 190);
    if (k < 60) k = t.lastIndexOf(" ", 190);
    if (k < 0) k = 189;
    out.push(t.slice(0, k + 1).trim()); t = t.slice(k + 1);
  }
  if (t.trim()) out.push(t.trim());
  return out;
}
function light(el) {
  $$(".now").forEach(x => x.classList.remove("now"));
  if (!el) return;
  el.classList.add("now");
  const r = el.getBoundingClientRect();
  if (r.top < 110 || r.bottom > innerHeight - 110) el.scrollIntoView({ block: "center", behavior: "auto" });
}
function button() { const b = $("#pad [data-do=play]"); if (b) b.textContent = Voice.on ? "Pause" : "Read"; }

/* ---------------------------------------------------------------- a question as things to say */
const named = a => [...a].map(label).join(" and ");              /* "ac" is A and C, where more than one can be right */
const chosen = q => !S.a[q.n] ? "" : q.w ? `You have written: ${S.a[q.n]}.` : `You chose ${named(S.a[q.n])}.`;
function sayQuestion(i, from) {
  const q = Q[i], el = sec[i], els = $$("[data-s]", el), parts = [];
  if (!from) {
    parts.push({ t: `Question ${q.n}.` + (S.m[q.n] ? " Marked for later." : "") + " " + chosen(q), el: $("h2", el) });
    if (q.v.doubt) parts.push({ t: q.v.doubt, el: $(".warned", el) });
    const old = $("details.shared", el);
    if (q.v.shared.length && !old) q.v.shared.forEach((t, k) => parts.push({ t, el: els[k] }));
    if (old) parts.push({ t: q.v.again, el: old });
    const skip = q.v.shared.length;
    q.v.text.forEach((t, k) => parts.push({ t, el: els[skip + k] }));
  }
  if (q.w) parts.push({ t: "Press Enter to write your answer.", el: $("textarea", el) });
  if (q.m) parts.push({ t: "More than one option can be right.", el: $("legend", el) });
  LETTERS.forEach(o => { if (q.v.options[o]) parts.push({ t: `${label(o)}:${q.v.options[o]}.`.replace(/\.\.$/, "."), el: $(`.opt[data-o=${o}]`, el) }); });
  const skip = q.v.shared.length + q.v.text.length;
  (q.v.after || []).forEach((t, k) => parts.push({ t, el: els[skip + k] }));
  return parts;
}
const read = from => { window.__spoken = []; Voice.say(sayQuestion(S.cur, from)); };
const tell = (t, then) => Voice.say([{ t }], then);
$("#switch-reader").onclick = () => {
  Voice.stop(); $("#voice-error").hidden = true;
  S.mode = "reader"; go(S.cur);
};
function passage() {
  const q = Q[S.cur], el = $(".shared", sec[S.cur]);
  const lines = q.v.passage || q.v.shared;
  if (!lines.length) return tell("There is no shared passage for this question.");
  if (el?.tagName === "DETAILS") el.open = true;
  Voice.say(lines.map(t => ({ t, el })));
}

/* ---------------------------------------------------------------- moving and answering */
function show() {
  document.body.className = S.mode;
  $("#start").hidden = S.begun; $("#questions").hidden = !S.begun || S.over; $("#end").hidden = !S.over;
  $("#bar").hidden = !S.begun || S.over; $("#pad").hidden = !S.begun || S.over || S.mode !== "voice";
  sec.forEach((s, i) => s.classList.toggle("here", i === S.cur));
  sec.forEach((_, i) => state(i));
  tick(); wideTables();
}
function go(i, quiet) {
  if (i < 0) return S.mode === "voice" ? tell("This is the first question.") : status("This is the first question.");
  if (i >= N) return S.mode === "voice" ? tell("That was the last question. Press Q for the list of questions, or Finish.") : status("That was the last question.");
  S.cur = i; save(); show();
  if (S.mode === "voice") scrollTo(0, 0); else sec[i].scrollIntoView();
  $("h2", sec[i]).focus({ preventScroll: S.mode === "voice" });
  if (S.mode === "voice" && !quiet) read();
}
function state(i) {
  const q = Q[i], a = S.a[q.n];
  const t = (!a ? "Not answered" : q.w ? "Answered" : `Answered: ${named(a)}`) + (S.m[q.n] ? ", marked for later" : "");
  const p = $(".state", sec[i]); if (p.textContent !== t) p.textContent = t;
  if (!q.w) $$(".opt input", sec[i]).forEach(r => { r.checked = !!a && a.includes(r.value); });
  if (q.w) { const w = $("textarea", sec[i]); if (w.value !== (a || "")) w.value = a || ""; }
  const m = $("[data-do=mark]", sec[i]); m.setAttribute("aria-pressed", !!S.m[q.n]);
  $("#done").textContent = `${Object.keys(S.a).length} of ${N} answered`;
}
function answer(i, o, speak) {
  const q = Q[i], one = o;
  if (o && !q.v.options[o]) return tell(q.w ? "This question has no options. Press Enter to write your answer." : `There is no option ${label(o)}.`);
  if (o && q.m) { const was = S.a[q.n] || ""; o = was.includes(o) ? was.replace(o, "") : [...was + o].sort().join(""); }      /* more than one can be right: pressed again, it is taken back */
  if (o) S.a[q.n] = o; else delete S.a[q.n];
  save(); state(i);
  if (speak) tell(!one ? "Answer taken back." : !o.includes(one) ? `${label(one)} taken back. ${chosen(q)}` : `${label(one)} chosen: ${q.v.options[one]}${o.length > 1 ? `. ${chosen(q)}` : ""}`);
}
function mark(i, speak) {
  const q = Q[i];
  if (S.m[q.n]) delete S.m[q.n]; else S.m[q.n] = 1;
  save(); state(i);
  const t = S.m[q.n] ? "Marked for later." : "Mark removed.";
  if (speak) tell(t); else status(t);
}

/* ---------------------------------------------------------------- the clock */
const words = s => { const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return [h && `${h} hour${h > 1 ? "s" : ""}`, (m || !h) && `${m} minute${m !== 1 ? "s" : ""}`].filter(Boolean).join(" "); };
let last = 0;
const left = () => Math.max(0, total() - S.used);
function tick() {
  const s = S.clock ? left() : S.used;
  $("#left").textContent = `${s >= 3600 ? Math.floor(s / 3600) + " h " : ""}${Math.floor(s % 3600 / 60)} min`;
  $("#clock .say").textContent = S.clock ? "Time left: " : "Time used: ";
}
setInterval(() => {
  const now = Date.now(), d = Math.max(0, (now - last) / 1000); last = now;
  if (!S.begun || S.over) return;
  const before = left(); S.used += d;
  if (S.clock) {
    for (const m of [30, 10, 5, 1]) if (before > m * 60 && left() <= m * 60) { const t = `${m} minute${m > 1 ? "s" : ""} left.`; if (S.mode === "voice") { const go = Voice.on; Voice.pause(); tell(t, () => go && read()); } else $("#now").textContent = t; }
    if (before > 0 && left() === 0) { S.used = total(); finish("Time is up. You can still review your answers."); return; }
  }
  if (Math.floor(S.used / 5) !== Math.floor((S.used-d) / 5)) save();
  tick();
}, 1000);
const timeWords = () => S.clock ? `${words(left())} left.` : `${words(S.used)} used. There is no clock running.`;

/* ---------------------------------------------------------------- walking through a formula */
let walkIds = [], walkAt = 0;
function openWalk(ids, at = 0) {
  if (!ids.length) return S.mode === "voice" ? tell("There is no formula to walk through in this question.") : status("There is no formula to walk through in this question.");
  walkIds = ids; walkAt = at; Voice.stop(); drawWalk(); if (!$("#d-walk").open) $("#d-walk").showModal();
  $("#walk-tree [role=treeitem]").focus();
}
function drawWalk() {
  const f = D.formulas[walkIds[walkAt]];
  $("#walk-where").textContent = walkIds.length > 1 ? `Formula ${walkAt + 1} of ${walkIds.length} in question ${Q[S.cur].n}` : `Question ${Q[S.cur].n}`;
  $("#walk-see").innerHTML = f.mathml;
  let groupId = 0;
  const make = (node, level, n, k) => {
    const row = document.createElement("li"), li = document.createElement("span");
    row.setAttribute("role","none"); row.append(li);
    li.textContent = node.say;
    li.setAttribute("role", "treeitem"); li.setAttribute("aria-label", node.say); li.setAttribute("aria-level", level);
    li.setAttribute("aria-setsize", n); li.setAttribute("aria-posinset", k + 1); li.tabIndex = -1; li.dataset.k = node.k;
    if (node.parts) {
      li.setAttribute("aria-expanded", "false");
      const ul = document.createElement("ul"); ul.setAttribute("role", "group");
      ul.id = "formula-group-" + groupId++;
      li.setAttribute("aria-owns",ul.id);
      ul.append(...node.parts.map((p, i) => make(p, level + 1, node.parts.length, i))); row.append(ul);
    }
    return row;
  };
  const tree = document.createElement("ul"); tree.setAttribute("role", "tree"); tree.setAttribute("aria-label", "Parts of the formula");
  tree.append(make(f.steps || { k: 0, say: f.say }, 1, 1, 0));
  $("[role=treeitem]", tree).tabIndex = 0;
  $("#walk-tree").replaceChildren(tree);
  $("#walk-prev").disabled = walkAt === 0; $("#walk-next").disabled = walkAt === walkIds.length - 1;
}
$("#walk-tree").addEventListener("focusin", e => {
  const li = e.target.closest("[role=treeitem]"); if (!li) return;
  $$("#walk-tree [role=treeitem]").forEach(x => { x.tabIndex = x === li ? 0 : -1; });
  $$("#walk-see .lit").forEach(x => x.classList.remove("lit"));
  if (li.dataset.k !== "0") $$("#walk-see [data-k]").filter(x => x.dataset.k.split(" ").includes(li.dataset.k)).forEach(x => x.classList.add("lit"));
  if (S.mode === "voice") tell(li.getAttribute("aria-label") + (li.getAttribute("aria-expanded") === "false" ? ". Has parts." : ""));
});
$("#walk-tree").addEventListener("keydown", e => {
  const li = e.target.closest("[role=treeitem]"), all = $$("#walk-tree [role=treeitem]").filter(x => x.getClientRects().length), i = all.indexOf(li);
  if (!li) return;
  const to = x => x && x.focus();
  const k = e.key, open = li.getAttribute("aria-expanded");
  if (k === "ArrowRight") { if (open === "false") li.setAttribute("aria-expanded","true"); if (open && (open==="true" || S.mode==="voice")) to($("[role=treeitem]",li.nextElementSibling)); }
  else if (k === "ArrowLeft") { if (open === "true") { li.setAttribute("aria-expanded", "false"); if (S.mode === "voice") { li.blur(); li.focus(); } } else to(li.closest("[role=group]")?.previousElementSibling); }
  else if (k === "ArrowDown") to(all[i + 1]);
  else if (k === "ArrowUp") to(all[i - 1]);
  else if (k === "Home") to(all[0]);
  else if (k === "End") to(all.at(-1));
  else return;
  e.preventDefault(); e.stopPropagation();
});
$("#walk-tree").addEventListener("click", e => { const li = e.target.closest("[role=treeitem]"); if (li) { if (li.hasAttribute("aria-expanded")) li.setAttribute("aria-expanded", li.getAttribute("aria-expanded") === "false"); li.focus(); } });
$("#walk-prev").onclick = () => openWalk(walkIds, walkAt - 1);
$("#walk-next").onclick = () => openWalk(walkIds, walkAt + 1);

/* ---------------------------------------------------------------- list, settings, help, end */
function dialog(id) { Voice.stop(); $(id).showModal(); $("h2", $(id)).focus(); }
function tiles() {
  const f = $("#show").value;
  const rows = Q.map((q, i) => ({ q, i })).filter(({ q }) => f === "all" || f === "open" && !S.a[q.n] || f === "mark" && S.m[q.n] || f === "doubt" && q.v.doubt);
  $("#tiles").replaceChildren(...rows.map(({ q, i }) => {
    const li = document.createElement("li"), b = document.createElement("button"), t = [!S.a[q.n] ? "not answered" : q.w ? "answered" : `answered ${named(S.a[q.n])}`];
    if (S.m[q.n]) t.push("marked for later"); if (q.v.doubt) t.push("a part is not sure");
    li.className = [S.a[q.n] && "a", S.m[q.n] && "m", q.v.doubt && "d"].filter(Boolean).join(" ");
    b.innerHTML = `<b>${q.n}</b>`; b.setAttribute("aria-label", `Question ${q.n}, ${t.join(", ")}`);
    b.onclick = () => { $("#d-list").close(); go(i); };
    li.append(b); return li;
  }));
  $("#tile-count").textContent = rows.length ? rows.length + (rows.length === 1 ? " question" : " questions") : "No questions match this filter.";
}
$("#show").onchange = tiles;
function openList() { tiles(); dialog("#d-list"); if (S.mode === "voice") { const open = N - Object.keys(S.a).length; tell(`List of questions. ${open} not answered, ${Object.keys(S.m).length} marked for later. Type a number and press Enter, or Escape to go back.`); typed = ""; } }
function openHelp() {
  const rows = S.mode === "voice" ? [["Right arrow or N", "next question"], ["Left arrow or P", "question before"], ["Down and up arrow", "one sentence on, one sentence back"], ["Space", "pause and go on"], ["R", "read the question again"], ["O", "read only the options"], ["A, B, C, D", "choose this option"], ["Backspace", "take the answer back"], ["M", "mark for later"], ["F", "walk through the formulas of this question"], ["T", "time left"], ["Q", "list of questions; type a number and press Enter to go there"], ["Plus and minus", "faster, slower"], ["H", "this help"]]
    : [["H or 2 in your screen reader", "next heading: every question is a heading at level 2"], ["Arrow keys in the options", "choose an answer"], ["Mark for later, Take the answer back", "buttons under each question"], ["Walk through the formulas", "a button under questions with long formulas: a tree you explore with the arrow keys"], ["Questions, at the top", "list of all questions with their state"], ["Time left, at the top", "says the time that is left"]];
  if (S.mode === "voice") {
    rows.push(["S","read the shared passage"],["W","next question with a warning"],["End","finish or review"]);
    if (Q.some(q=>q.w)) rows.push(["Enter, then Escape", "write an answer and return to navigation"]);
  }
  $("#help-text").innerHTML = "<table><thead><tr><th scope=col>Key</th><th scope=col>What it does</th></tr></thead><tbody>" + rows.map(r => `<tr><td>${r[0]}</td><td>${r[1]}</td></tr>`).join("") + "</tbody></table>";
  dialog("#d-help");
  if (S.mode === "voice") Voice.say(rows.map((r, i) => ({ t: `${r[0]}: ${r[1]}.`, el: $$("#help-text tbody tr")[i] })));
}
function ask(title, text, yes) { $("#ask-title").textContent = title; $("#ask-text").textContent = text; $("#ask-yes").onclick = () => { $("#d-ask").close(); yes(); }; dialog("#d-ask"); if (S.mode === "voice") tell(`${title} ${text} Press Enter on Yes, or Escape for no.`); $("#ask-yes").focus(); }
function finish(why) {
  S.over = true; save(); Voice.stop();
  $$("dialog[open]").forEach(d => d.close());
  show(); const t = summary(why); $("#sum").textContent = t;
  $("#report").hidden = !Q.some(q => q.v.doubt || S.m[q.n]);
  scrollTo(0, 0); $("#end-title").focus();
  if (S.mode === "voice") tell("Finished. " + t);
}
function download(name, text) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
$("#review").onclick = () => {
  const items = Q.flatMap((q,i) => q.v.doubt || S.m[q.n] ?
    ["Question " + q.n, $(".place",sec[i])?.textContent || "", q.v.doubt || "Please check this question.", ""] : []);
  download("check-the-print.txt",["Please compare these readings with the printed paper.", "", ...items].join("\r\n"));
};
if (D.sampleKey) {
  $("#sample-key").hidden = false;
  $("#key-help").textContent = "This practice paper has a built-in key. You can also enter a key below.";
  $("#sample-key").onclick = () => { $("#key").value = D.sampleKey; $("#mark").click(); };
}
function summary(why) {
  const n = Object.keys(S.a).length, d = Q.filter(q => q.v.doubt).map(q => q.n);
  return `${why ? why + " " : ""}You answered ${n} of ${N} questions in ${words(S.used)}.` + (d.length ? ` Questions with a part that is not sure: ${d.join(", ")}.` : "");
}
$("#b-end").onclick = () => { const open = N - Object.keys(S.a).length; ask("Finish the paper?", open ? `${open} question${open > 1 ? "s are" : " is"} not answered.` : "All questions are answered.", () => finish()); };
$("#b-list").onclick = openList; $("#b-help").onclick = openHelp;
$("#b-time").onclick = () => S.mode === "voice" ? tell(timeWords()) : status(timeWords());
$("#b-set").onclick = () => dialog("#d-set");
$("#back").onclick = () => { S.over = false; save(); show(); go(S.cur); };
$("#again").onclick = () => ask("Start again?", "All answers on this device are deleted.", () => { S = fresh(); save(); show(); first(); scrollTo(0, 0); $("#title").focus(); });
$("#save").onclick = () => {
  const t = [D.title, summary(), "", ...Q.map(q => `${q.n}. ${!S.a[q.n] ? "-" : q.w ? S.a[q.n] : named(S.a[q.n])}${S.m[q.n] ? "  (marked)" : ""}`)].join("\r\n");
  download("my-answers.txt",t);
};
$("#mark").onclick = () => {
  const key = {}, digits = D.labels[0] === "1", form = digits ? /(\d{1,3})\s*[.:)\-,\s]\s*\(?([1-5])\)?(?!\d)/g : /(\d{1,3})\s*[.:)\-,]?\s*\(?([a-eA-E](?:(?:\s*[,&]\s*|\s+and\s+)?[a-eA-E])*)\)?(?![a-zA-Z])/g;
  for (const m of $("#key").value.matchAll(form)) key[+m[1]] = digits ? "abcde"[m[2] - 1] : [...m[2].toLowerCase().replace(/and|[^a-e]/g, "")].sort().join("");
  const n = Object.keys(key).length, box = $("#score");
  if (!n) { box.innerHTML = `<p><b>No answers found.</b> Write them like this: ${D.labels[0] === "1" ? "1. 2, 2. 4, 3. 1" : "1 a, 2 c, 3 b"}.</p>`; box.focus(); return; }
  const f = $("#minus").value.match(/(\d+)\s*\/\s*(\d+)/), minus = f ? f[1] / f[2] : parseFloat($("#minus").value) || 0;
  const good = [], bad = [], none = [];
  Q.forEach((q, i) => { if (!(q.n in key) || q.w) return; (S.a[q.n] ? S.a[q.n] === key[q.n] ? good : bad : none).push([q, i, key[q.n]]); });
  if (!Number.isFinite(minus) || minus < 0 || !/^\s*(?:\d+(?:\.\d+)?|\d+\s*\/\s*\d+)\s*$/.test($("#minus").value)) {
    box.textContent = "Enter a penalty such as 0 or 1/3."; box.focus(); return;
  }
  if (!good.length && !bad.length && !none.length) { box.textContent = "No question numbers in this key match this paper."; box.focus(); return; }
  const marks = good.length - minus * bad.length;
  box.innerHTML = `<h3>${marks.toFixed(2)} of ${good.length + bad.length + none.length} marks</h3><p>${good.length} right, ${bad.length} wrong, ${none.length} not answered.</p>` +
    (bad.length ? `<h3>Wrong answers</h3><ul>${bad.map(([q, i, k]) => `<li><button data-i="${i}">Question ${q.n}</button> you chose ${named(S.a[q.n])}, the key says ${named(k)}</li>`).join("")}</ul>` : "");
  $$("button", box).forEach(b => { b.onclick = () => { S.over = false; show(); go(+b.dataset.i); }; });
  box.focus(); if (S.mode === "voice") tell(box.textContent);
};
$$("dialog .close").forEach(b => { b.onclick = () => b.closest("dialog").close(); });
$$("dialog").forEach(d => d.addEventListener("cancel", () => { if (S.mode === "voice") Voice.stop(); }));

/* ---------------------------------------------------------------- settings */
function apply() {
  document.documentElement.style.setProperty("--size", P.size + "%");
  document.documentElement.dataset.theme = P.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "night" : "day");
  $$(".fx").forEach(f => { const m = P.maths === "mathml"; $(".see", f).toggleAttribute("aria-hidden", false); if (m) { $(".see", f).removeAttribute("aria-hidden"); $(".say", f).setAttribute("aria-hidden", "true"); } else { $(".see", f).setAttribute("aria-hidden", "true"); $(".say", f).removeAttribute("aria-hidden"); } });
  $("#s-size").value = P.size; $("#s-theme").value = document.documentElement.dataset.theme; $("#s-maths").value = P.maths; $("#s-rate").value = P.rate; $("#s-keys").checked = P.keys;
}
const set = (k, v) => { P[k] = v; store.put("bolta-parcha:settings", P); apply(); };
$("#s-size").oninput = e => set("size", +e.target.value);
$("#s-theme").onchange = e => set("theme", e.target.value);
$("#s-maths").onchange = e => set("maths", e.target.value);
$("#s-rate").onchange = e => { set("rate", +e.target.value); if (S.mode === "voice") tell("This is the new speed."); };
$("#s-voice").onchange = e => { set("voice", e.target.value); tell("This is the new voice."); };
$("#s-keys").onchange = e => set("keys", e.target.checked);

/* ---------------------------------------------------------------- clicks and keys */
$("#questions").addEventListener("change", e => { if (e.target.closest(".opt")) { const i = place[e.target.closest(".q").dataset.n]; S.cur = i; answer(i, e.target.value, S.mode === "voice"); } });
$("#questions").addEventListener("input", e => {                  // a written answer
  if (e.target.tagName !== "TEXTAREA") return;
  const i = place[e.target.closest(".q").dataset.n], q = Q[i];
  S.cur = i; S.a[q.n] = e.target.value; if (!e.target.value.trim()) S.a = Object.fromEntries(Object.entries(S.a).filter(([n]) => +n !== q.n));
  save(); state(i);
});
$("#questions").addEventListener("focusout", e => { if (e.target.tagName === "TEXTAREA" && S.mode === "voice" && !S.over) tell(chosen(Q[S.cur]) || "Nothing is written."); });
$("#questions").addEventListener("click", e => {
  const b = e.target.closest("[data-do]"), f = e.target.closest(".fx"), q = e.target.closest(".q");
  if (!q) return;
  const i = place[q.dataset.n];
  if (b) { S.cur = i; if (b.dataset.do === "mark") mark(i, S.mode === "voice"); if (b.dataset.do === "clear") { answer(i, "", S.mode === "voice"); if (S.mode !== "voice") status("Answer taken back."); } if (b.dataset.do === "walk") openWalk(Q[i].f); }
  else if (f && !e.target.closest(".opt") && D.formulas[f.dataset.f].steps) { S.cur = i; openWalk(Q[i].f, Math.max(0, Q[i].f.indexOf(f.dataset.f))); }
});
$("#pad").addEventListener("click", e => { const d = e.target.dataset.do; if (d === "prev") go(S.cur - 1); if (d === "next") go(S.cur + 1); if (d === "play") Voice.on ? Voice.pause() : Voice.resume(); });

let typed = "";
document.addEventListener("keydown", e => {
  if (S.mode !== "voice" || !S.begun || S.over || e.ctrlKey || e.altKey || e.metaKey) return;
  const box = $("dialog[open]"), k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
  if (box) {
    if (box.id === "d-list" && /^\d$/.test(k) && e.target.tagName !== "SELECT") { typed += k; tell(typed.split("").join(" ")); e.preventDefault(); }
    else if (box.id === "d-list" && k === "Enter" && typed) { const i = place[+typed]; typed = ""; e.preventDefault(); if (i === undefined) tell("There is no such question."); else { box.close(); go(i); } }
    return;
  }
  if (e.target.tagName === "TEXTAREA" && k === "Escape") return $("h2", sec[S.cur]).focus({ preventScroll: true });
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) && !e.target.closest(".opt")) return;
  if (e.target.type === "checkbox" && k === " ") return;
  if (e.target.tagName === "BUTTON" && (k === " " || k === "Enter")) return;
  if (e.target.tagName === "SUMMARY" && (k === " " || k === "Enter")) return;
  if (e.target.classList.contains("scroll") && k.startsWith("Arrow")) return;
  const keys = {
    ArrowRight: () => go(S.cur + 1), ArrowLeft: () => go(S.cur - 1), ArrowDown: () => Voice.step(1), ArrowUp: () => Voice.step(-1),
    " ": () => Voice.on ? Voice.pause() : Voice.resume(), Backspace: () => answer(S.cur, "", true),
  };
  if (Q[S.cur].w) keys.Enter = () => tell("Write your answer. Press Escape when you are done.", $("textarea", sec[S.cur]).focus());
  const letters = {
    n: () => go(S.cur + 1), p: () => go(S.cur - 1), r: () => read(), o: () => read("options"), m: () => mark(S.cur, true), t: () => { const on = Voice.on; tell(timeWords(), () => on && read()); },
    f: () => openWalk(Q[S.cur].f), q: openList, h: openHelp, "?": openHelp, a: () => answer(S.cur, "a", true), b: () => answer(S.cur, "b", true), c: () => answer(S.cur, "c", true), d: () => answer(S.cur, "d", true),
    "+": () => speed(.2), "=": () => speed(.2), "-": () => speed(-.2),
  };
  if (Q[S.cur].v.options.e) letters.e = () => answer(S.cur, "e", true);
  if (D.labels[0] === "1") "12345".split("").forEach((x, i) => { letters[x] = () => answer(S.cur, "abcde"[i], true); });
  keys.End = () => $("#b-end").click();
  letters.s = passage;
  letters.w = () => {
    for (let step=1;step<=N;step++) {
      const i = (S.cur+step)%N;
      if (Q[i].v.doubt) return go(i);
    }
    tell("No reading warnings in this paper.");
  };
  const act = keys[k] || P.keys && letters[k];
  if (act) { e.preventDefault(); act(); }
});
function speed(d) { set("rate", Math.round(Math.min(3, Math.max(.6, P.rate + d)) * 10) / 10); tell(d > 0 ? "Faster." : "Slower."); }

/* ---------------------------------------------------------------- start */
function first() {
  const n = Object.keys(S.a).length, r = $("#resume");
  r.hidden = !S.used; if (S.used) r.innerHTML = `You stopped at question ${Q[S.cur].n}, with ${n} answered. Choose how to work, and you go on from there. <button id="wipe">Start again instead</button>`;
  if (S.used) $("#wipe").onclick = () => { S = fresh(); save(); first(); status("All answers deleted."); };
  $("#use-clock").checked = S.clock; $("#use-extra").checked = S.extra;
}
$$(".way").forEach(b => { b.onclick = () => {
  S.mode = b.dataset.mode; S.begun = true; S.clock = $("#use-clock").checked; S.extra = $("#use-extra").checked; last = Date.now(); save(); show();
  if (S.mode === "voice") {
    go(S.cur, true);
    tell((S.clock ? timeWords() : "Untimed practice.") + " H for help. End to finish.", () => read());
  } else go(S.cur);
}; });
addEventListener("pagehide", () => { if (S.begun) save(); });
S.begun = false; S.over = false;
if (Voice.works) { Voice.load(); speechSynthesis.onvoiceschanged = () => Voice.load(); addEventListener("pagehide", () => speechSynthesis.cancel()); }
/* a table or a formula that is wider than the screen moves inside its own box, with the arrow keys as well */
function wideTables() {
  const fx = $$(".fx"); fx.forEach(f => f.classList.remove("wide", "scroll"));
  const long = fx.filter(f => { const box = f.closest(".txt,.warned,li>*,td,.stem,.shared"); return box && box.clientWidth && $(".see", f).getBoundingClientRect().width > box.clientWidth; });
  long.forEach(f => f.classList.add("wide", "scroll"));
  $$(".scroll").forEach(e => {
    if (e.scrollWidth > e.clientWidth + 1) { e.tabIndex = 0; e.setAttribute("role", "group"); e.setAttribute("aria-label", `Wide ${e.classList.contains("fx") ? "formula" : "table"}, moves sideways`); }
    else if (e.tabIndex === 0) e.tabIndex = -1;
  });
  fx.forEach(f => { if (!f.classList.contains("wide")) ["tabindex", "role", "aria-label"].forEach(x => f.removeAttribute(x)); });
}
addEventListener("resize", wideTables);
new MutationObserver(wideTables).observe(document.documentElement, { attributes: true, attributeFilter: ["style", "class"] });
apply(); first(); show();
$$(".way").forEach(b => b.addEventListener("click", wideTables)); wideTables();
window.boltaParcha = { get state() { return S; }, Voice, go, answer };
})();
