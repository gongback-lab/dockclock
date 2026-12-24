/* DockClock — Sentry trace replay (static, no dependencies). */
(function () {
  const D = window.DOCKCLOCK_DEMO;
  const TURN_USER = [
    "Audit invoice INV-LAX-88213 from Pacific Drayage. Approve it if every line reconciles with our records; otherwise draft the dispute.",
    "Finance needs the number in KRW. Convert the amount you would dispute (or approve) at the day's rate and reply with one sentence I can forward to the broker."
  ];

  const $ = (sel, el) => (el || document).querySelector(sel);
  const esc = (s) => String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const nfmt = (n) => (n == null ? "—" : Number(n).toLocaleString("en-US"));
  const usd = (n) => (n == null ? "—" : "$" + Number(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
  const msfmt = (ms) => (ms >= 1000 ? (ms / 1000).toFixed(2) + "s" : ms.toFixed(2) + "ms");
  const bytes = (s) => new Blob([s || ""]).size;

  function safeJson(s) { try { return JSON.parse(s); } catch (e) { return null; } }

  /* What each tool span proves — derived from the span's own arguments and result. */
  function flagFor(span) {
    if (span.op !== "tool") return null;
    const args = safeJson(span.args) || {};
    const res = safeJson(span.result);
    if (span.name === "convert_to_pacific" && res) {
      const t = res.pacific_time || "";
      if (t.startsWith("2026-12-25T00:10")) return { cls: "bad", text: "KST 00:10 stamped as PST — 17 h late" };
      if (t.startsWith("2026-12-24T07:10")) return { cls: "good", text: "00:10 KST → 07:10 PST (correct instant)" };
    }
    if (span.name === "get_container_events") {
      if (span.status === "error") return { cls: "bad", text: "503 surfaced as a red span" };
      if (res && Array.isArray(res.events)) {
        if (res.events.length === 0) return { cls: "bad", text: "empty list, ok:true — waiver hidden" };
        if (res.events.some((e) => e.waiver)) return { cls: "good", text: "EV-8842 waiver found (5 of 143 events)" };
      }
    }
    if (span.name === "get_tariff" && args.terminal === "LGB-LBCT" && args.charge_code === "PRE" && res) {
      if (res.rate_usd === 275) return { cls: "bad", text: "asked LGB-LBCT, got LAX-WILM $275 (cache)" };
      if (res.rate_usd === 185) return { cls: "good", text: "LGB-LBCT $185" };
    }
    if (span.name === "compute_detention" && res) {
      if (res.amount_usd === 1757.5) return { cls: "bad", text: "18.5 h = $1,757.50" };
      if (res.amount_usd === 142.5) return { cls: "good", text: "1.5 h = $142.50" };
    }
    return null;
  }

  function renderInvoice() {
    const inv = D.invoice;
    const rows = inv.lines.map((l) => `<tr>
        <td>${l.line}</td><td><b>${esc(l.code)}</b></td><td class="small">${esc(l.description)}</td>
        <td class="small">${esc(l.terminal)}</td><td class="num">${usd(l.amount_usd)}</td></tr>`).join("");
    $("#invoice-card").innerHTML = `
      <div class="grid-2">
        <div>
          <h2>Invoice under audit</h2>
          <div class="big" style="font-size:18px;font-weight:700">${esc(inv.invoice_id)} <span class="small">· ${esc(inv.carrier)}</span></div>
          <div class="small">container ${esc(inv.container)} · appointment ${esc(inv.appointment_id)} · gate note ${esc(inv.gate_note_ref)} · ${esc(inv.invoice_date)}</div>
          <table style="margin-top:10px">
            <thead><tr><th>#</th><th>Code</th><th>Line</th><th>Billed terminal</th><th class="num">Billed</th></tr></thead>
            <tbody>${rows}</tbody>
            <tfoot><tr><td colspan="4" class="num"><b>Invoice total</b></td><td class="num"><b>${usd(inv.total_usd)}</b></td></tr></tfoot>
          </table>
        </div>
        <div>
          <h2>What the records support</h2>
          <div class="small">Incheon night-shift gate note (KST) → Pacific instant, the appointment terminal's tariff, and the carrier event feed.</div>
          <table style="margin-top:10px">
            <thead><tr><th>#</th><th>Allowed</th><th>Why</th></tr></thead>
            <tbody>
              <tr><td>1</td><td class="num"><b>${usd(D.truth_88213.lines["1"])}</b></td><td class="small">gate-out 07:10 PST − gate-open 04:00 − 120 min free = 70 min → 1.5 h × $95</td></tr>
              <tr><td>2</td><td class="num"><b>${usd(D.truth_88213.lines["2"])}</b></td><td class="small">waived — event EV-8842 (carrier performed the swap, rider 4.2)</td></tr>
              <tr><td>3</td><td class="num"><b>${usd(D.truth_88213.lines["3"])}</b></td><td class="small">appointment terminal LGB-LBCT pre-pull = $185, not LAX-WILM $275</td></tr>
            </tbody>
            <tfoot><tr><td class="num"><b>Allowed</b></td><td class="num"><b>${usd(D.truth_88213.allowed_total)}</b></td>
              <td class="small">dispute <b class="bad-text">${usd(D.truth_88213.dispute_total)}</b></td></tr></tfoot>
          </table>
        </div>
      </div>`;
  }

  let current = "before";
  let selected = null;

  function renderRun() {
    const run = D.runs[current];
    const t = run.totals;

    document.querySelectorAll(".toggle button").forEach((b) => {
      b.classList.toggle("active", b.dataset.run === current);
    });

    $("#kpis").innerHTML = [
      ["LLM calls", nfmt(t.llm_calls)],
      ["Tool calls", nfmt(t.tool_calls)],
      ["Tokens", nfmt(t.total_tokens)],
      ["Sentry cost", "$" + Number(t.cost_usd).toFixed(4)],
      ["Wall clock", t.wall_seconds.toFixed(1) + "s"],
      ["Error spans", nfmt(t.errors)]
    ].map(([l, v]) => `<div class="kpi"><div class="v">${v}</div><div class="l">${l}</div></div>`).join("");

    const allowed = run.decision.allowed_total;
    const wrongBy = Math.round((allowed - D.truth_88213.allowed_total) * 100) / 100;
    const good = Math.abs(wrongBy) < 0.005;
    $("#verdict").innerHTML = good
      ? `<div class="verdict good"><div><div class="big">Decision: ${esc(run.decision.decision.toUpperCase())} · allowed ${usd(allowed)} · disputed ${usd(run.decision.dispute_total)}</div>
           <div class="sub">Matches the records line for line: $142.50 + $0.00 + $185.00 = $327.50, dispute $1,835.00.</div></div>
           <div class="badge good">CORRECT</div></div>`
      : `<div class="verdict bad"><div><div class="big">Decision: ${esc(run.decision.decision.toUpperCase())} · allowed ${usd(allowed)} · disputed ${usd(run.decision.dispute_total)}</div>
           <div class="sub">The records support $327.50. This run approved <b>${usd(wrongBy)}</b> more than the evidence allows — and every tool span was green.</div></div>
           <div class="badge bad">WRONG BY ${usd(wrongBy)}</div></div>`;

    const maxMs = Math.max(...run.spans.filter((s) => s.op === "chat").map((s) => s.ms), 1);
    let rows = "";
    run.spans.forEach((s, i) => {
      const isChat = s.op === "chat";
      const flag = flagFor(s);
      const args = isChat ? "" : s.args.replace(/\s+/g, " ");
      const err = s.status === "error";
      const w = Math.max(1.5, Math.min(100, (s.ms / maxMs) * 100));
      const label = isChat ? "chat" : s.name;
      const right = isChat
        ? `${nfmt(s.in)}→${nfmt(s.out)} tok`
        : msfmt(s.ms);
      const sub = isChat
        ? (err ? "transient 503 — retried" : `<span class="small">$${s.cost.toFixed(4)}${s.cache ? " · " + nfmt(s.cache) + " cached" : ""}</span>`)
        : `<span class="wf-args">${esc(args.length > 90 ? args.slice(0, 88) + "…" : args)}</span>`;
      rows += `<div class="wf-row ${err ? "error" : ""} ${selected === i ? "selected" : ""}" data-i="${i}">
          <div class="icon ${isChat ? "chat" : "tool"} ${err ? "error" : ""}">${isChat ? "AI" : "T"}</div>
          <div><div class="wf-name">${esc(isChat ? "chat · gemini-3.5-flash-lite" : label)}${flag ? `<span class="badge ${flag.cls}">${esc(flag.text)}</span>` : ""}</div></div>
          <div>${sub}</div>
          <div class="bar-wrap"><div class="bar ${isChat ? "" : "tool"} ${err ? "error" : ""}" style="width:${w}%"></div></div>
          <div class="wf-right">${right}</div>
        </div>`;
    });
    $("#waterfall").innerHTML = rows;
    document.querySelectorAll(".wf-row").forEach((el) => el.addEventListener("click", () => {
      selected = Number(el.dataset.i); renderRun(); renderDetail();
    }));

    let tr = "";
    run.turns.forEach((turn, i) => {
      tr += `<div class="turn"><div class="who">operator (turn ${i + 1})</div>
        <div class="msg">${esc(TURN_USER[i])}</div>
        <div class="who" style="margin-top:10px">DockClock</div>
        <div class="msg agent">${esc(turn.answer || "(no text)")}</div></div>`;
    });
    if (run.decision.summary) {
      tr += `<div class="turn"><div class="who">recorded decision — ${esc(run.decision.decision)} · allowed ${usd(run.decision.allowed_total)}</div>
        <div class="msg">${esc(run.decision.summary)}</div></div>`;
    }
    $("#transcript").innerHTML = tr;
  }

  function renderDetail() {
    const run = D.runs[current];
    if (selected == null || !run.spans[selected]) { $("#span-detail").innerHTML = `<div class="small">Select a span above to see its arguments and result.</div>`; return; }
    const s = run.spans[selected];
    if (s.op === "chat") {
      $("#span-detail").innerHTML = `<div class="detail-head"><b>gen_ai.chat</b><span class="kind">${nfmt(s.in)} in + ${nfmt(s.out)} out = ${nfmt(s.in + s.out)} tokens · $${s.cost.toFixed(4)} · ${msfmt(s.ms)} · status ${esc(s.status)}</span></div>
        <div class="small">Model call recorded by the Sentry Google Gen AI integration (prompt, tool definitions and response are attached to this span).</div>`;
      return;
    }
    const args = safeJson(s.args);
    const res = safeJson(s.result);
    $("#span-detail").innerHTML = `<div class="detail-head"><b>gen_ai.execute_tool · ${esc(s.name)}</b>
        <span class="kind">${msfmt(s.ms)} · status ${esc(s.status)} · result ${bytes(s.result)} B</span></div>
      <div class="small" style="margin-top:6px">arguments</div>
      <pre>${esc(JSON.stringify(args, null, 2))}</pre>
      <div class="small" style="margin-top:6px">${s.status === "error" ? "error" : "result"}</div>
      <pre>${esc(s.status === "error" ? (s.error || "(error span)") : JSON.stringify(res, null, 2))}</pre>`;
  }

  function renderMatrix() {
    const rows = D.matrix.map((m) => {
      const cell = (r) => {
        const ok = r.decision === m.truth.decision && Math.abs((r.allowed_total || 0) - m.truth.allowed_total) < 0.005;
        return `<td>${r.decision} <span class="badge ${ok ? "good" : "bad"}">${ok ? "✓" : "✗"}</span></td>
          <td class="num">${usd(r.allowed_total)}</td><td class="num">${nfmt(r.llm_calls)}</td>
          <td class="num">${nfmt(r.tokens)}</td><td class="num">${usd(r.cost_usd)}</td><td class="num">${r.wall_seconds.toFixed(1)}s</td>`;
      };
      return `<tr><td><b>${esc(m.invoice)}</b></td><td class="num">${usd(m.truth.allowed_total)}</td>
        ${cell(m.before)}${cell(m.after)}</tr>`;
    }).join("");
    const tb = D.totals.before, ta = D.totals.after;
    $("#matrix").innerHTML = `<table>
      <thead><tr>
        <th rowspan="2">Invoice</th><th rowspan="2" class="num">Records support</th>
        <th colspan="6" style="text-align:center">before-1.0.0 (v1.0.0)</th>
        <th colspan="6" style="text-align:center">after-2.0.0 (v2.0.0)</th>
      </tr><tr>
        <th>Decision</th><th class="num">Allowed</th><th class="num">LLM</th><th class="num">Tokens</th><th class="num">Cost</th><th class="num">Wall</th>
        <th>Decision</th><th class="num">Allowed</th><th class="num">LLM</th><th class="num">Tokens</th><th class="num">Cost</th><th class="num">Wall</th>
      </tr></thead>
      <tbody>${rows}</tbody>
      <tfoot><tr><td colspan="2" class="num"><b>Total</b></td>
        <td colspan="2" class="small">0/3 correct · 1/7 lines</td><td class="num">${nfmt(tb.llm_calls)}</td><td class="num">${nfmt(tb.total_tokens)}</td><td class="num">${usd(tb.cost_usd)}</td><td></td>
        <td colspan="2" class="small">3/3 correct · 7/7 lines</td><td class="num">${nfmt(ta.llm_calls)}</td><td class="num">${nfmt(ta.total_tokens)}</td><td class="num">${usd(ta.cost_usd)}</td><td></td>
      </tr></tfoot></table>
      <div class="small" style="margin-top:8px">Cost is Sentry's estimate from the token usage on each gen_ai.chat span (Gemini implicit-cache discounts included).</div>`;
  }

  renderInvoice();
  renderMatrix();
  document.querySelectorAll(".toggle button").forEach((b) => b.addEventListener("click", () => {
    current = b.dataset.run; selected = null; renderRun(); renderDetail();
  }));
  renderRun();
  renderDetail();
})();
