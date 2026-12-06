/* =========================================================
   SCANF - Scanner page logic
   Talks to Flask via fetch(): /upload, /process, /enhance, /reset
   ========================================================= */
(function () {
  "use strict";

  const URLS = window.SCANF_URLS;
  const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/jpg"];
  const ALLOWED_EXT = ["jpg", "jpeg", "png"];
  const MAX_BYTES = 10 * 1024 * 1024;

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  // ---------- Elements ----------
  const dropzone = $("#dropzone");
  const fileInput = $("#fileInput");
  const cameraInput = $("#cameraInput");
  const uploadError = $("#uploadError");
  const scanBtn = $("#scanBtn");
  const resetBtn = $("#resetBtn");
  const newBtn = $("#newBtn");
  const dlPng = $("#dlPng");
  const dlPdf = $("#dlPdf");
  const adjustBtn = $("#adjustBtn");
  const statusBar = $("#statusBar");
  const statusText = $("#statusText");
  const warningBox = $("#warningBox");
  const processError = $("#processError");
  const finalImage = $("#finalImage");
  const finalBadge = $("#finalBadge");
  const finalLoading = $("#finalLoading");
  const emptyState = $("#emptyState");

  // ---------- State ----------
  const state = {
    uploaded: false,
    processed: false,
    busy: false,
    width: 0,
    height: 0,
    originalPreview: null,
    corners: null,        // last detected / applied corners (original px)
    manualCorners: null,  // corners chosen by the user
    images: {},
  };
  const DEFAULTS = collectSettings();

  // =========================================================
  // Status helpers
  // =========================================================
  function setStatus(kind, text) {
    statusBar.className = "status-bar status-" + kind;
    statusText.textContent = text;
  }
  function showUploadError(msg) {
    uploadError.textContent = msg;
    uploadError.classList.toggle("d-none", !msg);
  }
  function showProcessError(msg) {
    processError.textContent = msg || "";
    processError.classList.toggle("d-none", !msg);
  }
  function showWarnings(list) {
    if (list && list.length) {
      $("#warningText").textContent = list.join(" ");
      warningBox.classList.remove("d-none");
    } else {
      warningBox.classList.add("d-none");
    }
  }
  function setBusy(on, label) {
    state.busy = on;
    scanBtn.disabled = on || !state.uploaded;
    $(".btn-label", scanBtn).classList.toggle("d-none", on);
    $(".btn-busy", scanBtn).classList.toggle("d-none", !on);
    finalLoading.classList.toggle("d-none", !on);
    if (on) setStatus("busy", label || "Processing…");
  }
  function setStep(n) {
    $$("#progressSteps li").forEach((li) => {
      const s = Number(li.dataset.step);
      li.classList.toggle("active", s === n);
      li.classList.toggle("done", s < n);
    });
  }
  function setDownloads(enabled) {
    [dlPng, dlPdf].forEach((a) => {
      a.classList.toggle("disabled", !enabled);
      a.setAttribute("aria-disabled", String(!enabled));
    });
  }

  // =========================================================
  // Settings
  // =========================================================
  function collectSettings() {
    const s = {};
    $$(".setting").forEach((el) => {
      s[el.dataset.key] = el.type === "checkbox" ? el.checked : Number(el.value);
    });
    return s;
  }
  function applySettings(s) {
    $$(".setting").forEach((el) => {
      const v = s[el.dataset.key];
      if (v === undefined) return;
      if (el.type === "checkbox") el.checked = !!v;
      else el.value = v;
      updateOutput(el);
    });
  }
  function updateOutput(el) {
    const out = $(`output[data-for="${el.id}"]`);
    if (out) out.textContent = el.value;
  }
  function syncDependentControls() {
    const s = collectSettings();
    // Threshold sliders only matter in black & white mode
    ["threshold_c", "threshold_block"].forEach((id) => {
      $("#" + id).disabled = !s.bw;
    });
    // Canny sliders only matter when edge detection is on
    ["canny_low", "canny_high"].forEach((id) => {
      $("#" + id).disabled = !s.edge_detection;
    });
  }

  // =========================================================
  // Upload
  // =========================================================
  function validateFile(file) {
    if (!file) return "No file selected.";
    const ext = (file.name.split(".").pop() || "").toLowerCase();
    if (!ALLOWED_EXT.includes(ext) && !ALLOWED_TYPES.includes(file.type)) {
      if (ext === "heic" || ext === "heif" || /hei[cf]/.test(file.type)) {
        return "HEIC photos are not supported. On iPhone, set Camera → Formats → Most Compatible, or export the photo as JPG.";
      }
      return "Unsupported file type. Please upload a JPG, JPEG or PNG image.";
    }
    if (file.size > MAX_BYTES) return "File is too large. Maximum size is 10 MB.";
    if (file.size === 0) return "The selected file is empty.";
    return null;
  }

  async function handleFile(file) {
    showUploadError("");
    showProcessError("");
    const problem = validateFile(file);
    if (problem) {
      showUploadError(problem);
      setStatus("error", "Upload failed. " + problem);
      return;
    }
    const form = new FormData();
    form.append("image", file, file.name || "photo.jpg");
    setBusy(true, "Uploading and validating image…");
    try {
      const res = await fetch(URLS.upload, { method: "POST", body: form });
      const data = await safeJson(res);
      if (!res.ok || !data.success) throw new Error(data.error || "Upload failed.");

      resetResults();
      state.uploaded = true;
      state.width = data.width;
      state.height = data.height;
      state.originalPreview = data.preview;
      state.manualCorners = null;
      state.corners = null;

      $("#uploadPreview").src = data.preview;
      $("#fileName").textContent = data.filename;
      $("#fileDims").textContent = `${data.width} × ${data.height}px`;
      $("#dropEmpty").classList.add("d-none");
      $("#dropFilled").classList.remove("d-none");
      setStageImage("original", data.preview);

      resetBtn.disabled = false;
      adjustBtn.disabled = false;
      setStep(2);
      setBusy(false);
      setStatus("ready", "Image uploaded. Press Start Scan to process it.");
    } catch (err) {
      setBusy(false);
      showUploadError(err.message);
      setStatus("error", err.message);
    } finally {
      fileInput.value = "";
      cameraInput.value = "";
    }
  }

  async function safeJson(res) {
    try { return await res.json(); }
    catch (_) { return { success: false, error: `Server error (${res.status}). Please try again.` }; }
  }

  // drag & drop
  ["dragenter", "dragover"].forEach((ev) =>
    dropzone.addEventListener(ev, (e) => { e.preventDefault(); dropzone.classList.add("dragging"); })
  );
  ["dragleave", "dragend", "drop"].forEach((ev) =>
    dropzone.addEventListener(ev, (e) => { e.preventDefault(); dropzone.classList.remove("dragging"); })
  );
  dropzone.addEventListener("drop", (e) => {
    const file = e.dataTransfer && e.dataTransfer.files[0];
    if (file) handleFile(file);
  });
  dropzone.addEventListener("click", () => fileInput.click());
  dropzone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); }
  });
  $("#browseBtn").addEventListener("click", () => fileInput.click());
  $("#cameraBtn").addEventListener("click", () => cameraInput.click());
  fileInput.addEventListener("change", () => fileInput.files[0] && handleFile(fileInput.files[0]));
  cameraInput.addEventListener("change", () => cameraInput.files[0] && handleFile(cameraInput.files[0]));
  // Prevent the browser from opening files dropped outside the zone
  window.addEventListener("dragover", (e) => e.preventDefault());
  window.addEventListener("drop", (e) => e.preventDefault());

  // =========================================================
  // Processing
  // =========================================================
  async function runProcess(corners) {
    if (!state.uploaded || state.busy) return;
    showProcessError("");
    const settings = collectSettings();
    const body = { settings };
    if (corners && settings.perspective) body.corners = corners;

    setBusy(true, "Scanning: grayscale → blur → Canny edges → contours → perspective → enhancement…");
    try {
      const res = await fetch(URLS.process, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await safeJson(res);
      if (!res.ok || !data.success) throw new Error(data.error || "Processing failed.");

      state.processed = true;
      state.corners = data.corners;
      state.images = data.images;
      Object.entries(data.images).forEach(([k, v]) => setStageImage(k, v));
      showFinal(data.images.final, data.final_size);
      showWarnings(data.warnings);
      setDownloads(true);
      setStep(3);

      let msg = "Scan complete. ";
      if (data.detection_method === "manual") msg += "Your manual corners were applied.";
      else if (data.detected) msg += "Document boundary detected automatically.";
      else if (!settings.perspective) msg += "Perspective correction is off.";
      else msg += "Processed without perspective correction.";
      setBusy(false);
      setStatus(data.warnings && data.warnings.length ? "warn" : "success", msg + " You can fine-tune or download it.");
    } catch (err) {
      setBusy(false);
      showProcessError(err.message);
      setStatus("error", err.message);
    }
  }

  let enhanceTimer = null;
  let enhanceSeq = 0;
  function scheduleEnhance() {
    clearTimeout(enhanceTimer);
    enhanceTimer = setTimeout(runEnhance, 250);
  }
  async function runEnhance() {
    if (!state.processed) return;
    if (state.busy) { scheduleEnhance(); return; }
    const seq = ++enhanceSeq;
    finalLoading.classList.remove("d-none");
    setStatus("busy", "Applying enhancement…");
    try {
      const res = await fetch(URLS.enhance, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ settings: collectSettings() }),
      });
      const data = await safeJson(res);
      if (seq !== enhanceSeq) return;           // a newer request is on its way
      if (!res.ok || !data.success) throw new Error(data.error || "Enhancement failed.");
      state.images.final = data.image;
      setStageImage("final", data.image);
      finalImage.src = data.image;
      setStatus("success", "Enhancement updated. Download when ready.");
    } catch (err) {
      setStatus("error", err.message);
      showProcessError(err.message);
    } finally {
      if (seq === enhanceSeq) finalLoading.classList.add("d-none");
    }
  }

  let reprocessTimer = null;
  function scheduleReprocess() {
    clearTimeout(reprocessTimer);
    reprocessTimer = setTimeout(() => runProcess(state.manualCorners), 400);
  }

  $$(".setting").forEach((el) => {
    const evt = el.type === "range" ? "input" : "change";
    el.addEventListener(evt, () => {
      updateOutput(el);
      syncDependentControls();
      if (el.dataset.key === "canny_low" || el.dataset.key === "canny_high") keepCannyOrder(el);
      if (!state.processed) return;
      if (el.dataset.reprocess) scheduleReprocess();
      else scheduleEnhance();
    });
  });

  function keepCannyOrder(changed) {
    const low = $("#canny_low"), high = $("#canny_high");
    if (Number(low.value) >= Number(high.value)) {
      if (changed === low) high.value = Math.min(255, Number(low.value) + 1);
      else low.value = Math.max(0, Number(high.value) - 1);
      updateOutput(low); updateOutput(high);
    }
  }

  scanBtn.addEventListener("click", () => runProcess(state.manualCorners));

  // =========================================================
  // Reset / new
  // =========================================================
  function resetResults() {
    state.processed = false;
    state.images = {};
    $$(".stage-card").forEach((card) => {
      const img = $("img", card);
      img.removeAttribute("src");
      img.classList.add("d-none");
      $(".stage-ph", card).classList.remove("d-none");
      card.disabled = true;
    });
    finalImage.classList.add("d-none");
    finalImage.removeAttribute("src");
    emptyState.classList.remove("d-none");
    finalBadge.classList.add("d-none");
    setDownloads(false);
    showWarnings([]);
    showProcessError("");
    closeEditor();
  }

  resetBtn.addEventListener("click", async () => {
    if (state.busy) return;
    try {
      const res = await fetch(URLS.reset, { method: "POST" });
      const data = await safeJson(res);
      if (!res.ok || !data.success) throw new Error(data.error || "Reset failed.");
      resetResults();
      applySettings(DEFAULTS);
      syncDependentControls();
      state.manualCorners = null;
      state.corners = null;
      if (state.originalPreview) setStageImage("original", state.originalPreview);
      setStep(state.uploaded ? 2 : 1);
      setStatus("ready", "Processing reset. Settings restored to defaults. Press Start Scan to process again.");
    } catch (err) {
      setStatus("error", err.message);
    }
  });

  newBtn.addEventListener("click", () => {
    resetResults();
    applySettings(DEFAULTS);
    syncDependentControls();
    state.uploaded = false;
    state.manualCorners = null;
    state.corners = null;
    state.originalPreview = null;
    scanBtn.disabled = true;
    resetBtn.disabled = true;
    adjustBtn.disabled = true;
    $("#dropEmpty").classList.remove("d-none");
    $("#dropFilled").classList.add("d-none");
    showUploadError("");
    setStep(1);
    setStatus("idle", "Waiting for an image. Upload a document photo to begin.");
    fileInput.click();
  });

  // =========================================================
  // Previews
  // =========================================================
  function setStageImage(key, src) {
    const card = $(`.stage-card[data-stage="${key}"]`);
    if (!card) return;
    const img = $("img", card);
    img.src = src;
    img.classList.remove("d-none");
    $(".stage-ph", card).classList.add("d-none");
    card.disabled = false;
  }
  function showFinal(src, size) {
    finalImage.src = src;
    finalImage.classList.remove("d-none");
    emptyState.classList.add("d-none");
    if (size) {
      finalBadge.textContent = `${size[0]} × ${size[1]}px`;
      finalBadge.classList.remove("d-none");
    }
  }

  const modalEl = $("#previewModal");
  const modal = window.bootstrap ? new bootstrap.Modal(modalEl) : null;
  $$(".stage-card").forEach((card) =>
    card.addEventListener("click", () => {
      const img = $("img", card);
      if (!img.getAttribute("src")) return;
      $("#previewImg").src = img.src;
      $("#previewTitle").textContent = $(".stage-label", card).textContent.replace(/^\d+/, "").trim();
      modal && modal.show();
    })
  );
  finalImage.addEventListener("click", () => {
    $("#previewImg").src = finalImage.src;
    $("#previewTitle").textContent = "Final scanned document";
    modal && modal.show();
  });

  // =========================================================
  // Manual corner editor (works with mouse + touch via Pointer Events)
  // =========================================================
  const editor = $("#cornerEditor");
  const svg = $("#cornerSvg");
  const poly = $("#cornerPoly");
  const SVGNS = "http://www.w3.org/2000/svg";
  let editCorners = null;
  let handles = [];
  let dragIdx = -1;

  function defaultCorners() {
    const w = state.width, h = state.height, m = 0.08;
    return [[w * m, h * m], [w * (1 - m), h * m], [w * (1 - m), h * (1 - m)], [w * m, h * (1 - m)]];
  }
  function fullCorners() {
    const w = state.width - 1, h = state.height - 1;
    return [[0, 0], [w, 0], [w, h], [0, h]];
  }

  function openEditor() {
    if (!state.uploaded) return;
    editCorners = (state.manualCorners || state.corners || defaultCorners()).map((p) => p.slice());
    $("#cornerImage").src = state.originalPreview;
    svg.setAttribute("viewBox", `0 0 ${state.width} ${state.height}`);
    buildHandles();
    editor.classList.remove("d-none");
    editor.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  function closeEditor() {
    editor.classList.add("d-none");
  }

  function buildHandles() {
    handles.forEach((h) => h.remove());
    handles = [];
    const r = Math.max(state.width, state.height) / 45;
    editCorners.forEach((pt, i) => {
      const g = document.createElementNS(SVGNS, "g");
      g.setAttribute("class", "corner-handle");
      const hit = document.createElementNS(SVGNS, "circle");
      hit.setAttribute("r", r * 2.2);
      hit.setAttribute("class", "hit");
      const c = document.createElementNS(SVGNS, "circle");
      c.setAttribute("r", r);
      c.setAttribute("class", "dot");
      g.append(hit, c);
      g.addEventListener("pointerdown", (e) => {
        e.preventDefault();
        dragIdx = i;
        g.classList.add("dragging");
        svg.setPointerCapture(e.pointerId);
      });
      svg.appendChild(g);
      handles.push(g);
    });
    drawCorners();
  }

  function drawCorners() {
    poly.setAttribute("points", editCorners.map((p) => p.join(",")).join(" "));
    handles.forEach((g, i) => g.setAttribute("transform", `translate(${editCorners[i][0]} ${editCorners[i][1]})`));
  }

  function svgPoint(e) {
    const pt = svg.createSVGPoint();
    pt.x = e.clientX; pt.y = e.clientY;
    const p = pt.matrixTransform(svg.getScreenCTM().inverse());
    return [Math.min(Math.max(p.x, 0), state.width - 1), Math.min(Math.max(p.y, 0), state.height - 1)];
  }

  svg.addEventListener("pointermove", (e) => {
    if (dragIdx < 0) return;
    e.preventDefault();
    editCorners[dragIdx] = svgPoint(e);
    drawCorners();
  });
  const endDrag = () => {
    if (dragIdx >= 0 && handles[dragIdx]) handles[dragIdx].classList.remove("dragging");
    dragIdx = -1;
  };
  svg.addEventListener("pointerup", endDrag);
  svg.addEventListener("pointercancel", endDrag);

  $$(".open-corner-editor").forEach((b) => b.addEventListener("click", openEditor));
  $("#closeEditor").addEventListener("click", closeEditor);
  $("#fullImageCorners").addEventListener("click", () => { editCorners = fullCorners(); drawCorners(); });
  $("#applyCorners").addEventListener("click", () => {
    state.manualCorners = editCorners.map((p) => [Math.round(p[0]), Math.round(p[1])]);
    const persp = $('.setting[data-key="perspective"]');
    if (!persp.checked) { persp.checked = true; }
    closeEditor();
    runProcess(state.manualCorners);
  });
  $("#autoDetectBtn").addEventListener("click", () => {
    state.manualCorners = null;
    closeEditor();
    runProcess(null);
  });

  // ---------- init ----------
  syncDependentControls();
  $$(".setting").forEach(updateOutput);
  // Hide "Take photo" on devices without a touch screen (desktop file picker is enough)
  if (!("ontouchstart" in window) && !(navigator.maxTouchPoints > 0)) {
    $("#cameraBtn").classList.add("d-none");
  }
})();
