const state = {
  files: {},
  report: "",
  reportPdf: "",
  reportName: "Project_Intelligence_Report.pdf",
  publicDemoMode: false,
};

const sampleFiles = {
  technical: "Asterion_Technical_Requirements.pdf",
  boq: "Asterion_BOQ.xlsx",
  vendor1: "Meridian_Quotation.pdf",
  vendor2: "NovaProcess_Quotation.pdf",
  po: "Asterion_Purchase_Order.pdf",
  invoice: "Asterion_Supplier_Invoice.pdf",
};

const projectKeys = ["technical", "boq", "vendor1", "vendor2"];
const invoiceKeys = ["po", "invoice"];
const loadingMessages = [
  "Extracting structured evidence…",
  "Validating fields and source references…",
  "Comparing quantities, scope and commercial terms…",
  "Preparing decision-ready findings…",
];

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((item) => {
      const selected = item === tab;
      item.classList.toggle("active", selected);
      item.setAttribute("aria-selected", String(selected));
    });
    document.querySelectorAll(".panel").forEach((panel) => {
      const selected = panel.id === tab.dataset.tab;
      panel.classList.toggle("active", selected);
      panel.hidden = !selected;
    });
  });
});

document.querySelectorAll("[data-file-key]").forEach((input) => {
  input.addEventListener("change", () => {
    if (input.files[0]) setFile(input.dataset.fileKey, input.files[0]);
  });
});

document.querySelectorAll(".upload-card").forEach((card) => {
  ["dragenter", "dragover"].forEach((eventName) => {
    card.addEventListener(eventName, (event) => {
      event.preventDefault();
      card.classList.add("dragging");
    });
  });
  ["dragleave", "drop"].forEach((eventName) => {
    card.addEventListener(eventName, (event) => {
      event.preventDefault();
      card.classList.remove("dragging");
    });
  });
  card.addEventListener("drop", (event) => {
    if (state.publicDemoMode) {
      showToast("Custom uploads are disabled in the public prototype.", true);
      return;
    }
    const file = event.dataTransfer.files[0];
    if (file) setFile(card.dataset.key, file);
  });
});

function setFile(key, file) {
  state.files[key] = file;
  const card = document.querySelector(`.upload-card[data-key="${key}"]`);
  const label = document.querySelector(`[data-file-name="${key}"]`);
  card.classList.add("complete");
  label.textContent = file.name;
  updateButtons();
}

function updateButtons() {
  document.getElementById("run-project").disabled = !projectKeys.every((key) => state.files[key]);
  document.getElementById("run-invoice").disabled = !invoiceKeys.every((key) => state.files[key]);
}

async function loadFictionalSamples() {
  const buttons = [...document.querySelectorAll("[data-load-samples]")];
  buttons.forEach((button) => {
    button.disabled = true;
    button.querySelector("span").textContent = "Loading samples...";
  });
  try {
    await Promise.all(Object.entries(sampleFiles).map(async ([key, filename]) => {
      const response = await fetch(`/samples/${filename}`);
      if (!response.ok) throw new Error(`Could not load ${filename}`);
      const blob = await response.blob();
      setFile(key, new File([blob], filename, { type: blob.type }));
    }));
    showToast("All fictional sample documents are ready.");
  } catch (error) {
    showToast(error.message, true);
  } finally {
    buttons.forEach((button) => {
      button.disabled = false;
      button.querySelector("span").textContent = "Load fictional samples";
    });
  }
}

document.querySelectorAll("[data-load-samples]").forEach((button) => {
  button.addEventListener("click", loadFictionalSamples);
});

document.getElementById("run-project").addEventListener("click", async () => {
  const form = new FormData();
  form.append("technical_requirements", state.files.technical);
  form.append("boq", state.files.boq);
  form.append("vendor_quotation_1", state.files.vendor1);
  form.append("vendor_quotation_2", state.files.vendor2);
  await runAnalysis("/project-intelligence", form, renderProject);
});

document.getElementById("run-invoice").addEventListener("click", async () => {
  const form = new FormData();
  form.append("purchase_order", state.files.po);
  form.append("supplier_invoice", state.files.invoice);
  await runAnalysis("/po-invoice-check", form, renderInvoice);
});

async function runAnalysis(url, form, renderer) {
  toggleLoading(true);
  try {
    const response = await fetch(url, { method: "POST", body: form });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(payload.detail || "Analysis could not be completed.");
    renderer(payload);
    document.getElementById("results").hidden = false;
    document.getElementById("results").scrollIntoView({ behavior: "smooth", block: "start" });
    showToast("Analysis completed successfully.");
  } catch (error) {
    showToast(error.message, true);
  } finally {
    toggleLoading(false);
  }
}

let loadingTimer;
function toggleLoading(visible) {
  const overlay = document.getElementById("loading");
  overlay.hidden = !visible;
  clearInterval(loadingTimer);
  if (visible) {
    let index = 0;
    document.getElementById("loading-message").textContent = loadingMessages[index];
    loadingTimer = setInterval(() => {
      index = (index + 1) % loadingMessages.length;
      document.getElementById("loading-message").textContent = loadingMessages[index];
    }, 1800);
  }
}

function renderProject(data) {
  document.getElementById("results-title").textContent = "Vendor evaluation completed";
  document.getElementById("results-subtitle").textContent = `${data.vendor_1.vendor_name || "Vendor 1"} compared with ${data.vendor_2.vendor_name || "Vendor 2"}`;
  renderWarnings(data.extraction_warnings);
  const technicalAlerts = data.technical_comparison.filter((item) => item.status !== "Compliant").length;
  const boqDeviations = data.boq_findings.filter((item) => item.status === "Deviation").length;
  renderMetrics([
    ["Requirements reviewed", data.technical_comparison.length, "good"],
    ["Technical review items", technicalAlerts, technicalAlerts ? "alert" : "good"],
    ["BOQ deviations", boqDeviations, boqDeviations ? "alert" : "good"],
    ["Vendor offers", 2, "good"],
  ]);
  const container = document.getElementById("result-sections");
  container.replaceChildren(
    resultTable("Technical comparison", `${data.technical_comparison.length} requirements`, data.technical_comparison, [
      ["Requirement", "field_or_item"], ["Required", "expected_value"], ["Vendor 1", "vendor_1_value"], ["Vendor 2", "vendor_2_value"], ["Status", "status"], ["Explanation", "explanation"],
    ]),
    resultTable("Commercial comparison", "Key commercial terms", data.commercial_comparison, [
      ["Commercial field", "field_or_item"], ["Vendor 1", "vendor_1_value"], ["Vendor 2", "vendor_2_value"], ["Status", "status"], ["Review note", "explanation"],
    ]),
    resultTable("BOQ reconciliation", `${data.boq_findings.length} line items`, data.boq_findings, [
      ["BOQ item", "field_or_item"], ["Required", "expected_value"], ["Vendor 1", "vendor_1_value"], ["Vendor 2", "vendor_2_value"], ["Status", "status"], ["Explanation", "explanation"],
    ]),
  );
  container.prepend(insightSection(data.ai_narrative));
  state.report = data.report_markdown;
  state.reportPdf = data.report_pdf_base64;
  state.reportName = "Techno_Commercial_Evaluation_Report.pdf";
}

function renderInvoice(data) {
  document.getElementById("results-title").textContent = "PO and invoice check completed";
  document.getElementById("results-subtitle").textContent = `${data.purchase_order.po_number || "Purchase order"} against ${data.invoice.invoice_number || "supplier invoice"}`;
  renderWarnings(data.extraction_warnings);
  const mismatch = data.findings.filter((item) => item.status === "Mismatch").length;
  const matches = data.findings.filter((item) => item.status === "Match").length;
  const review = data.findings.length - mismatch - matches;
  renderMetrics([
    ["Checks completed", data.findings.length, "good"],
    ["Exact matches", matches, "good"],
    ["Mismatches", mismatch, mismatch ? "alert" : "good"],
    ["Needs review", review, review ? "alert" : "good"],
  ]);
  const container = document.getElementById("result-sections");
  container.replaceChildren(
    resultTable("Field and line-item comparison", `${data.findings.length} checks`, data.findings, [
      ["Field / item", "field_or_item"], ["PO value", "po_value"], ["Invoice value", "invoice_value"], ["Status", "status"], ["Explanation", "explanation"],
    ]),
  );
  state.report = data.report_markdown;
  state.reportPdf = data.report_pdf_base64;
  state.reportName = "PO_Invoice_Control_Report.pdf";
}

function insightSection(narrative) {
  const card = document.createElement("section");
  card.className = "result-card insight-card";
  const heading = document.createElement("div");
  heading.className = "result-card-header";
  const h3 = document.createElement("h3");
  h3.textContent = "AI-assisted management insights";
  const tag = document.createElement("span");
  tag.textContent = "Grounded in validated findings";
  heading.append(h3, tag);
  const body = document.createElement("div");
  body.className = "insight-body";
  const summary = document.createElement("p");
  summary.textContent = narrative.executive_summary;
  body.appendChild(summary);
  [
    ["Key risks", narrative.key_risks],
    ["Cost optimisation opportunities", narrative.cost_optimisation_opportunities],
  ].forEach(([title, items]) => {
    const group = document.createElement("div");
    const label = document.createElement("h4");
    label.textContent = title;
    group.appendChild(label);
    items.forEach((item) => {
      const entry = document.createElement("p");
      const strong = document.createElement("strong");
      strong.textContent = `${item.title}: `;
      entry.append(strong, document.createTextNode(item.detail));
      group.appendChild(entry);
    });
    body.appendChild(group);
  });
  card.append(heading, body);
  return card;
}

function renderWarnings(warnings = []) {
  const area = document.getElementById("warning-area");
  area.replaceChildren();
  warnings.forEach((warning) => {
    const banner = document.createElement("div");
    banner.className = "warning-banner";
    banner.textContent = `Resilience mode: ${warning}`;
    area.appendChild(banner);
  });
}

function renderMetrics(metrics) {
  const grid = document.getElementById("metric-grid");
  grid.replaceChildren();
  metrics.forEach(([label, value, tone]) => {
    const card = document.createElement("div");
    card.className = `metric-card ${tone || ""}`;
    const caption = document.createElement("span");
    caption.textContent = label;
    const number = document.createElement("strong");
    number.textContent = value;
    card.append(caption, number);
    grid.appendChild(card);
  });
}

function resultTable(title, subtitle, rows, columns) {
  const card = document.createElement("section");
  card.className = "result-card";
  const heading = document.createElement("div");
  heading.className = "result-card-header";
  const h3 = document.createElement("h3");
  h3.textContent = title;
  const count = document.createElement("span");
  count.textContent = subtitle;
  heading.append(h3, count);
  const scroll = document.createElement("div");
  scroll.className = "table-scroll";
  const table = document.createElement("table");
  const thead = document.createElement("thead");
  const headerRow = document.createElement("tr");
  const hasEvidence = rows.some((row) => Array.isArray(row.evidence) && row.evidence.length);
  columns.forEach(([label]) => {
    const th = document.createElement("th");
    th.textContent = label;
    headerRow.appendChild(th);
  });
  if (hasEvidence) {
    const th = document.createElement("th");
    th.textContent = "Evidence";
    headerRow.appendChild(th);
  }
  thead.appendChild(headerRow);
  const tbody = document.createElement("tbody");
  rows.forEach((row) => {
    const tr = document.createElement("tr");
    columns.forEach(([, key]) => {
      const td = document.createElement("td");
      const value = displayValue(row[key]);
      if (key === "status") {
        const badge = document.createElement("span");
        badge.className = `status-badge status-${slug(value)}`;
        badge.textContent = value;
        td.appendChild(badge);
      } else {
        td.textContent = value;
      }
      tr.appendChild(td);
    });
    if (hasEvidence) {
      const td = document.createElement("td");
      td.className = "evidence-cell";
      const evidence = Array.isArray(row.evidence) ? row.evidence : [];
      const button = document.createElement("button");
      button.className = "evidence-button";
      button.type = "button";
      button.disabled = evidence.length === 0;
      const label = evidence.length === 1 ? "1 source" : `${evidence.length} sources`;
      button.innerHTML = `<span>View evidence</span><small>${label}</small>`;
      button.addEventListener("click", () => openEvidence(row, button));
      td.appendChild(button);
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  });
  table.append(thead, tbody);
  scroll.appendChild(table);
  card.append(heading, scroll);
  return card;
}

let lastEvidenceTrigger = null;

function openEvidence(row, trigger) {
  const overlay = document.getElementById("evidence-overlay");
  const list = document.getElementById("evidence-list");
  const context = document.getElementById("evidence-context");
  const evidence = Array.isArray(row.evidence) ? row.evidence : [];
  lastEvidenceTrigger = trigger;

  document.getElementById("evidence-title").textContent = row.field_or_item || "Finding evidence";
  document.getElementById("evidence-rationale").textContent = row.explanation || "Supporting document references for this finding.";
  document.getElementById("evidence-source-count").textContent = evidence.length === 1 ? "1 source" : `${evidence.length} sources`;

  context.replaceChildren();
  [
    ["Required", row.expected_value],
    ["Vendor 1", row.vendor_1_value],
    ["Vendor 2", row.vendor_2_value],
    ["PO value", row.po_value],
    ["Invoice value", row.invoice_value],
    ["Status", row.status],
  ].filter(([, value]) => value !== undefined).forEach(([label, value]) => {
    const item = document.createElement("div");
    const caption = document.createElement("span");
    const content = document.createElement("strong");
    caption.textContent = label;
    content.textContent = displayValue(value);
    item.append(caption, content);
    context.appendChild(item);
  });

  list.replaceChildren();
  evidence.forEach((source, index) => {
    const card = document.createElement("article");
    card.className = "evidence-source";
    const heading = document.createElement("div");
    heading.className = "evidence-source-heading";
    const number = document.createElement("span");
    number.className = "evidence-source-number";
    number.textContent = String(index + 1).padStart(2, "0");
    const identity = document.createElement("div");
    const filename = document.createElement("strong");
    const location = document.createElement("small");
    filename.textContent = source.source_filename || "Source document";
    location.textContent = evidenceLocation(source);
    identity.append(filename, location);
    heading.append(number, identity);
    const excerpt = document.createElement("blockquote");
    excerpt.textContent = source.excerpt || "A document-level source reference was captured without a separate excerpt.";
    card.append(heading, excerpt);
    list.appendChild(card);
  });

  overlay.hidden = false;
  document.body.classList.add("evidence-open");
  document.getElementById("evidence-close").focus();
}

function evidenceLocation(source) {
  if (source.page) return `PDF page ${source.page}`;
  if (source.sheet) return `Spreadsheet sheet: ${source.sheet}`;
  return "Document-level reference";
}

function closeEvidence() {
  document.getElementById("evidence-overlay").hidden = true;
  document.body.classList.remove("evidence-open");
  if (lastEvidenceTrigger) lastEvidenceTrigger.focus();
}

document.getElementById("evidence-close").addEventListener("click", closeEvidence);
document.getElementById("evidence-overlay").addEventListener("click", (event) => {
  if (event.target.id === "evidence-overlay") closeEvidence();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !document.getElementById("evidence-overlay").hidden) closeEvidence();
});

function displayValue(value) {
  if (value === null || value === undefined || value === "") return "Not specified";
  if (Array.isArray(value)) return value.length ? value.join("; ") : "Not specified";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
}

function slug(value) {
  return value.toLowerCase().replaceAll(" ", "-");
}

document.getElementById("download-report").addEventListener("click", () => {
  if (!state.reportPdf) return;
  const binary = atob(state.reportPdf);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) bytes[index] = binary.charCodeAt(index);
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
  link.download = state.reportName;
  link.click();
  URL.revokeObjectURL(link.href);
});

let toastTimer;
function showToast(message, error = false) {
  const toast = document.getElementById("toast");
  toast.textContent = message;
  toast.className = `toast show${error ? " error" : ""}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toast.className = "toast"; }, 4200);
}

async function checkHealth() {
  const pill = document.getElementById("provider-pill");
  const label = document.getElementById("provider-label");
  try {
    const response = await fetch("/health");
    if (!response.ok) throw new Error("Service unavailable");
    const health = await response.json();
    state.publicDemoMode = Boolean(health.public_demo_mode);
    if (state.publicDemoMode) {
      document.getElementById("public-demo-notice").hidden = false;
      document.querySelectorAll("[data-file-key]").forEach((input) => {
        input.disabled = true;
      });
      document.querySelectorAll(".upload-card").forEach((card) => {
        card.classList.add("demo-locked");
        card.title = "Use Load fictional samples in this public prototype";
      });
    }
    pill.classList.add("online");
    label.textContent = health.ai_provider ? `Service ready / ${health.ai_provider}` : "Service ready / fallback";
  } catch {
    pill.classList.add("offline");
    label.textContent = "Service unavailable";
  }
}

checkHealth();
