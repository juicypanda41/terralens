const $ = (selector) => document.querySelector(selector);

const state = { analyze: null, before: null, after: null };
const toast = (message) => {
  const element = $("#toast");
  element.textContent = message;
  element.classList.add("show");
  setTimeout(() => element.classList.remove("show"), 2600);
};

function setPreview(file, imageSelector, zoneSelector, key) {
  if (!file || !file.type.startsWith("image/")) {
    toast("Please choose a JPG, PNG, or WebP image.");
    return;
  }
  state[key] = file;
  const image = $(imageSelector);
  image.src = URL.createObjectURL(file);
  $(zoneSelector).classList.add("has-image");
  $("#analyzeButton").disabled = !state.analyze;
  $("#compareButton").disabled = !(state.before && state.after);
}

function bindFile(inputSelector, imageSelector, zoneSelector, key) {
  $(inputSelector).addEventListener("change", (event) => setPreview(event.target.files[0], imageSelector, zoneSelector, key));
}

bindFile("#analyzeFile", "#analyzePreview", "#analyzeDropzone", "analyze");
bindFile("#beforeFile", "#beforePreview", "label[for='beforeFile']", "before");
bindFile("#afterFile", "#afterPreview", "label[for='afterFile']", "after");

const dropzone = $("#analyzeDropzone");
["dragenter", "dragover"].forEach((name) => dropzone.addEventListener(name, (event) => {
  event.preventDefault();
  dropzone.classList.add("dragging");
}));
["dragleave", "drop"].forEach((name) => dropzone.addEventListener(name, (event) => {
  event.preventDefault();
  dropzone.classList.remove("dragging");
}));
dropzone.addEventListener("drop", (event) => setPreview(event.dataTransfer.files[0], "#analyzePreview", "#analyzeDropzone", "analyze"));

document.querySelectorAll(".sample").forEach((button) => button.addEventListener("click", async () => {
  const response = await fetch(button.dataset.demo);
  const blob = await response.blob();
  const name = button.dataset.demo.split("/").pop();
  setPreview(new File([blob], name, { type: "image/jpeg" }), "#analyzePreview", "#analyzeDropzone", "analyze");
}));

document.querySelectorAll("[data-scroll]").forEach((button) => button.addEventListener("click", () => {
  document.getElementById(button.dataset.scroll).scrollIntoView({ behavior: "smooth" });
}));

function loadingMarkup(label) {
  return `<div class="loading-state"><div><div class="loading-ring"></div><strong>${label}</strong><p>Extracting evidence and testing uncertainty…</p></div></div>`;
}

async function postImages(url, fields) {
  const body = new FormData();
  Object.entries(fields).forEach(([key, value]) => body.append(key, value));
  const response = await fetch(url, { method: "POST", body });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error || "Analysis failed");
  return payload;
}

function analysisMarkup(data) {
  const primary = data.predictions[0];
  return `
    <div class="result-head">
      <div><small>PRIMARY INTERPRETATION</small><h3>${primary.label}</h3></div>
      <span class="tone ${data.confidence_tone}">${data.confidence_state}</span>
    </div>
    <div class="evidence-layout">
      <div class="heat-card"><img src="${data.heatmap}" alt="Occlusion evidence heatmap"><span>INFLUENCE MAP</span></div>
      <div class="predictions">
        ${data.predictions.map((item, index) => `
          <div class="prediction">
            <div class="prediction-top"><span>${String(index + 1).padStart(2, "0")} · ${item.label}</span><span>${item.probability}%</span></div>
            <div class="probability-track"><i style="width:${item.probability}%"></i></div>
            <p>${item.description}</p>
          </div>`).join("")}
        <div class="uncertainty"><span>Model uncertainty</span><strong>${data.uncertainty}%</strong></div>
      </div>
    </div>
    <p class="similar-title">NEAREST EVIDENCE FROM EUROSAT</p>
    <div class="similar-grid">
      ${data.similar.map((item) => `<div class="similar-item"><img src="${item.url}" alt="${item.label} example"><div><b>${item.label}</b><span>${item.similarity}%</span></div></div>`).join("")}
    </div>
    <p class="disclaimer">${data.disclaimer}</p>`;
}

$("#analyzeButton").addEventListener("click", async () => {
  const target = $("#analysisResults");
  target.innerHTML = loadingMarkup("Reading the landscape");
  try {
    const result = await postImages("/api/analyze", { image: state.analyze });
    target.innerHTML = analysisMarkup(result);
  } catch (error) {
    target.innerHTML = `<div class="empty-state"><strong>Analysis unavailable</strong><p>${error.message}</p></div>`;
    toast(error.message);
  }
});

$("#compareButton").addEventListener("click", async () => {
  const target = $("#compareResults");
  target.innerHTML = loadingMarkup("Comparing the two dates");
  try {
    const result = await postImages("/api/compare", { before: state.before, after: state.after });
    target.innerHTML = `
      <div class="comparison-result">
        <div class="comparison-summary">
          <div class="date-result"><small>BEFORE</small><strong>${result.before.predictions[0].label}</strong><span>${result.before.predictions[0].probability}%</span></div>
          <div class="change-score">
            <div class="score-ring" style="--score:${result.change_score}%"><strong>${Math.round(result.change_score)}</strong></div>
            <p><span class="tone ${result.status_tone}">${result.status}</span></p>
          </div>
          <div class="date-result"><small>AFTER</small><strong>${result.after.predictions[0].label}</strong><span>${result.after.predictions[0].probability}%</span></div>
        </div>
        <div class="difference-map"><img src="${result.difference_map}" alt="Visual difference map"><span>${result.transition}</span></div>
        <p class="disclaimer">${result.disclaimer}</p>
      </div>`;
  } catch (error) {
    target.innerHTML = "";
    toast(error.message);
  }
});

async function loadModelCard() {
  try {
    const response = await fetch("/api/model-card");
    if (!response.ok) return;
    const model = await response.json();
    $("#metricSamples").textContent = Number(model.samples).toLocaleString();
    $("#metricAccuracy").textContent = `${model.accuracy}%`;
    if (model.limitations) {
      $("#limitationsList").innerHTML = model.limitations.map((item) => `<li>${item}</li>`).join("");
    }
  } catch (_) { /* Static content remains useful while offline. */ }
}
loadModelCard();

