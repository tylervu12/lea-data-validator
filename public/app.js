// Front end for the LEA Submission Validator. No framework, no build step.
(() => {
  "use strict";

  const $ = (sel) => document.querySelector(sel);
  const state = { csv: null, fileName: null, prior: null, report: null };

  const fileInput = $("#file");
  const priorInput = $("#prior");
  const drop = $("#drop");
  const runBtn = $("#run");

  const CATEGORY_ORDER = ["Structure", "Enrollment", "Attendance", "School"];
  const STATUS_COPY = {
    pass: { icon: "✓", title: "Ready to submit", body: "No errors or warnings. This file can be loaded as is." },
    review: { icon: "!", title: "Needs review", body: "No blocking errors, but some values are unusual. The school should confirm them before the file is loaded." },
    fail: { icon: "×", title: "Not ready to submit", body: "This file has errors that must be fixed before it can be loaded." },
  };

  // ---------- helpers ----------
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pct = (x) => (x == null ? "—" : `${(x * 100).toFixed(1)}%`);
  const fmt = (n) => Number(n).toLocaleString();

  function showMessage(text) {
    const m = $("#message");
    m.textContent = text;
    m.hidden = !text;
  }

  function setFile(name, text) {
    state.csv = text;
    state.fileName = name;
    $("#file-label").textContent = name;
    drop.classList.add("has-file");
    runBtn.disabled = false;
    showMessage("");
  }

  function readFile(file) {
    return new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(r.result);
      r.onerror = () => reject(new Error("Could not read the file."));
      r.readAsText(file);
    });
  }

  function download(name, text, type) {
    const url = URL.createObjectURL(new Blob([text], { type }));
    const a = Object.assign(document.createElement("a"), { href: url, download: name });
    document.body.append(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  // ---------- inputs ----------
  fileInput.addEventListener("change", async () => {
    const f = fileInput.files[0];
    if (f) setFile(f.name, await readFile(f));
  });

  ["dragenter", "dragover"].forEach((ev) =>
    drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("dragging"); }));
  ["dragleave", "drop"].forEach((ev) =>
    drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("dragging"); }));
  drop.addEventListener("drop", async (e) => {
    const f = e.dataTransfer.files[0];
    if (!f) return;
    if (!/\.csv$/i.test(f.name)) return showMessage("Please drop a .csv file.");
    setFile(f.name, await readFile(f));
  });

  priorInput.addEventListener("change", async () => {
    const f = priorInput.files[0];
    state.prior = null;
    if (!f) return;
    try {
      state.prior = JSON.parse(await readFile(f));
      showMessage("");
    } catch {
      showMessage("Prior-year counts must be a JSON file like {\"101\": 412, \"102\": 288}.");
    }
  });

  document.querySelectorAll("[data-sample]").forEach((btn) =>
    btn.addEventListener("click", async () => {
      const kind = btn.dataset.sample;
      const name = kind === "errors" ? "submission_with_errors.csv" : "submission_clean.csv";
      const [csv, prior] = await Promise.all([
        fetch(`/samples/${name}`).then((r) => r.text()),
        kind === "errors" ? fetch("/samples/prior_year_counts.json").then((r) => r.json()) : null,
      ]);
      $("#year").value = "2025-26";
      state.prior = prior;
      priorInput.value = "";
      setFile(`${name} (sample)`, csv);
      run();
    }));

  $("#form").addEventListener("submit", (e) => { e.preventDefault(); run(); });

  // ---------- validate ----------
  async function run() {
    if (!state.csv) return;
    runBtn.disabled = true;
    runBtn.classList.add("loading");
    showMessage("");
    try {
      const res = await fetch("/api/validate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ csv: state.csv, school_year: $("#year").value, prior_counts: state.prior }),
      });
      const data = await res.json().catch(() => ({ error: `The server returned ${res.status}.` }));
      if (!res.ok) throw new Error(data.error || `The server returned ${res.status}.`);
      state.report = data;
      render(data);
    } catch (err) {
      $("#results").hidden = true;
      showMessage(err.message);
    } finally {
      runBtn.disabled = false;
      runBtn.classList.remove("loading");
    }
  }

  // ---------- render ----------
  function render(r) {
    const s = STATUS_COPY[r.status];
    const status = $("#status");
    status.className = `status ${r.status}`;
    status.innerHTML = `<span class="status-icon" aria-hidden="true">${s.icon}</span>
      <div><h2>${s.title}</h2><p>${s.body}</p></div>`;

    $("#s-rows").textContent = fmt(r.row_count);
    $("#s-schools").textContent = fmt(r.school_count);
    $("#s-errors").textContent = fmt(r.error_count);
    $("#s-warnings").textContent = fmt(r.warning_count);

    $("#schools tbody").innerHTML = r.schools.length
      ? r.schools.map((sc) => `<tr>
          <td><span class="school-name">${esc(sc.school_name)}</span><span class="school-id">ID ${esc(sc.school_id)}</span></td>
          <td><span class="pill ${sc.status}">${STATUS_COPY[sc.status].title}</span></td>
          <td class="num">${fmt(sc.students)}</td>
          <td class="num">${fmt(sc.errors)}</td>
          <td class="num">${fmt(sc.warnings)}</td>
          <td class="num">${pct(sc.attendance_rate)}</td>
          <td class="num">${pct(sc.chronic_absence_rate)}</td>
        </tr>`).join("")
      : `<tr><td colspan="7" class="empty">School summaries need the required columns. Fix the header and run again.</td></tr>`;

    renderChecks();
    $("#results").hidden = false;
    $("#status").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function renderChecks() {
    const list = $("#check-list");
    const onlyIssues = $("#only-issues").checked;
    const tpl = $("#check-tpl");
    list.innerHTML = "";
    const checks = state.report.checks.filter((c) => !onlyIssues || c.count > 0);
    if (!checks.length) {
      list.innerHTML = `<p class="empty">Every check passed.</p>`;
      return;
    }
    checks.forEach((c) => {
      const node = tpl.content.cloneNode(true);
      const det = node.querySelector("details");
      node.querySelector(".check-code").textContent = c.code;
      node.querySelector(".check-name").textContent = c.name;
      const badge = node.querySelector(".badge");
      badge.textContent = c.count ? `${fmt(c.count)} ${c.severity}${c.count === 1 ? "" : "s"}` : "Passed";
      if (c.count) badge.classList.add(c.severity);
      node.querySelector(".check-desc").textContent = c.description;
      node.querySelector(".check-fix span").textContent = c.how_to_fix;
      const body = node.querySelector("tbody");
      if (c.count) {
        body.innerHTML = c.findings.map((f) => `<tr>
          <td class="num">${f.row ?? "—"}</td>
          <td>${esc(f.school_id ?? "")}</td>
          <td>${esc(f.student_id ?? "")}</td>
          <td>${f.column ? `<code>${esc(f.column)}</code>` : ""}</td>
          <td>${f.value ? `<code>${esc(f.value)}</code>` : ""}</td>
          <td>${esc(f.message)}</td></tr>`).join("");
      } else {
        node.querySelector(".table-wrap").remove();
      }
      node.querySelector(".truncated").hidden = !c.truncated;
      if (c.count && c.count <= 3) det.open = true;
      list.append(node);
    });
  }

  $("#only-issues").addEventListener("change", () => state.report && renderChecks());

  // ---------- downloads ----------
  $("#dl-json").addEventListener("click", () =>
    download("validation_report.json", JSON.stringify(state.report, null, 2), "application/json"));

  $("#dl-csv").addEventListener("click", () => {
    const cols = ["code", "severity", "row", "school_id", "student_id", "column", "value", "message"];
    const q = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const rows = state.report.checks.flatMap((c) => c.findings);
    download("validation_findings.csv", [cols.join(","), ...rows.map((f) => cols.map((k) => q(f[k])).join(","))].join("\n"), "text/csv");
  });

  // ---------- check reference ----------
  fetch("/api/checks")
    .then((r) => r.json())
    .then(({ checks }) => {
      $("#reference").innerHTML = CATEGORY_ORDER.map((cat) => {
        const items = checks.filter((c) => c.category === cat);
        return `<div class="ref-group"><h3>${cat}</h3>${items.map((c) => `
          <div class="ref-item"><b>${c.code}</b>
            <div>${esc(c.name)}<p>${esc(c.description)}</p></div>
            <span class="pill ${c.severity}">${c.severity === "error" ? "Error" : "Warning"}</span>
          </div>`).join("")}</div>`;
      }).join("");
    })
    .catch(() => { $("#reference").innerHTML = `<p class="empty">Could not load the check list.</p>`; });
})();
