import { uploadFiles, startConversion, getProgress, downloadFileUrl, downloadZipUrl } from "./api.js";

const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("file-input");
const uploadError = document.getElementById("upload-error");

const filesSection = document.getElementById("files-section");
const fileListEl = document.getElementById("file-list");
const clearFilesBtn = document.getElementById("clear-files");

const optionsSection = document.getElementById("options-section");
const outputFormatSelect = document.getElementById("output-format");
const convertBtn = document.getElementById("convert-btn");
const convertError = document.getElementById("convert-error");

const progressSection = document.getElementById("progress-section");
const progressSummary = document.getElementById("progress-summary");
const progressBarFill = document.getElementById("progress-bar-fill");
const progressFileList = document.getElementById("progress-file-list");

const resultsSection = document.getElementById("results-section");
const resultsList = document.getElementById("results-list");
const downloadAllBtn = document.getElementById("download-all-btn");
const startOverBtn = document.getElementById("start-over-btn");

/** @type {Array<{clientId: string, file: File, previewUrl: string|null, status: string,
 *   error: string|null, fileId: string|null, extension: string, format: string,
 *   sizeBytes: number, width: number|null, height: number|null, renameValue: string}>}
 */
let items = [];
let currentJobId = null;
let pollTimer = null;

function uid() {
  return Math.random().toString(36).slice(2) + Date.now().toString(36);
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function formatBytes(bytes) {
  if (bytes == null) return "";
  const units = ["B", "KB", "MB", "GB"];
  let size = bytes;
  let unitIndex = 0;
  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024;
    unitIndex += 1;
  }
  return `${size.toFixed(unitIndex === 0 ? 0 : 1)} ${units[unitIndex]}`;
}

function isPreviewableImage(file) {
  return file.type.startsWith("image/") && file.type !== "image/svg+xml" ? true : file.type === "image/svg+xml";
}

/* ---------------- Dropzone ---------------- */

dropzone.addEventListener("click", () => fileInput.click());
dropzone.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    fileInput.click();
  }
});

["dragenter", "dragover"].forEach((eventName) => {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.add("dragover");
  });
});

["dragleave", "drop"].forEach((eventName) => {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.remove("dragover");
  });
});

dropzone.addEventListener("drop", (event) => {
  const droppedFiles = Array.from(event.dataTransfer.files || []);
  handleNewFiles(droppedFiles);
});

fileInput.addEventListener("change", () => {
  handleNewFiles(Array.from(fileInput.files || []));
  fileInput.value = "";
});

/* ---------------- File handling ---------------- */

async function handleNewFiles(fileList) {
  uploadError.textContent = "";
  if (!fileList.length) return;

  const newItems = fileList.map((file) => ({
    clientId: uid(),
    file,
    previewUrl: isPreviewableImage(file) ? URL.createObjectURL(file) : null,
    status: "uploading",
    error: null,
    fileId: null,
    extension: (file.name.split(".").pop() || "").toLowerCase(),
    format: null,
    sizeBytes: file.size,
    width: null,
    height: null,
    renameValue: "",
  }));

  items = items.concat(newItems);
  renderFileList();
  filesSection.classList.remove("hidden");

  try {
    const response = await uploadFiles(newItems.map((i) => i.file));
    response.files.forEach((serverFile, index) => {
      const item = newItems[index];
      item.status = "ready";
      item.fileId = serverFile.file_id;
      item.format = serverFile.format;
      item.sizeBytes = serverFile.size_bytes;
      item.width = serverFile.width;
      item.height = serverFile.height;
    });
  } catch (err) {
    newItems.forEach((item) => {
      item.status = "failed";
      item.error = err.message;
    });
    uploadError.textContent = err.message;
  }

  renderFileList();
  updateOptionsVisibility();
}

function removeItem(clientId) {
  items = items.filter((item) => item.clientId !== clientId);
  renderFileList();
  updateOptionsVisibility();
  if (!items.length) {
    filesSection.classList.add("hidden");
  }
}

clearFilesBtn.addEventListener("click", () => {
  items = [];
  renderFileList();
  filesSection.classList.add("hidden");
  optionsSection.classList.add("hidden");
});

function renderFileList() {
  fileListEl.innerHTML = "";
  for (const item of items) {
    const li = document.createElement("li");
    li.className = "file-item";

    const thumb = document.createElement(item.previewUrl ? "img" : "div");
    thumb.className = "file-thumb";
    if (item.previewUrl) {
      thumb.src = item.previewUrl;
      thumb.alt = "";
    } else {
      thumb.classList.add("file-thumb-icon");
      thumb.textContent = item.extension || "file";
    }

    const meta = document.createElement("div");
    meta.className = "file-meta";
    const dims = item.width && item.height ? ` &middot; ${item.width}&times;${item.height}` : "";
    meta.innerHTML = `
      <div class="file-name">${escapeHtml(item.file.name)}</div>
      <div class="file-details">.${escapeHtml(item.extension)} &middot; ${formatBytes(item.sizeBytes)}${dims}</div>
    `;

    const rename = document.createElement("input");
    rename.type = "text";
    rename.className = "text-input file-rename";
    rename.placeholder = "Output filename";
    rename.setAttribute("aria-label", `Rename output for ${item.file.name}`);
    rename.value = item.renameValue;
    rename.addEventListener("input", () => {
      item.renameValue = rename.value;
    });

    const status = document.createElement("span");
    status.className = `file-status ${item.status === "ready" ? "pending" : item.status}`;
    status.textContent =
      item.status === "uploading" ? "Uploading..." :
      item.status === "ready" ? "Ready" :
      item.status === "failed" ? "Failed" : item.status;

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "file-remove";
    removeBtn.setAttribute("aria-label", `Remove ${item.file.name}`);
    removeBtn.innerHTML = "&times;";
    removeBtn.addEventListener("click", () => removeItem(item.clientId));

    li.appendChild(thumb);
    li.appendChild(meta);
    if (item.status === "ready") li.appendChild(rename);
    li.appendChild(status);
    li.appendChild(removeBtn);

    if (item.status === "failed" && item.error) {
      const errEl = document.createElement("div");
      errEl.className = "form-error";
      errEl.textContent = item.error;
      li.appendChild(errEl);
    }

    fileListEl.appendChild(li);
  }
}

function updateOptionsVisibility() {
  const hasReadyFiles = items.some((item) => item.status === "ready");
  optionsSection.classList.toggle("hidden", !hasReadyFiles);
}

/* ---------------- Conversion ---------------- */

convertBtn.addEventListener("click", async () => {
  convertError.textContent = "";
  const readyItems = items.filter((item) => item.status === "ready");
  if (!readyItems.length) {
    convertError.textContent = "No files are ready to convert.";
    return;
  }

  const fileIds = readyItems.map((item) => item.fileId);
  const renameMap = {};
  readyItems.forEach((item) => {
    if (item.renameValue.trim()) {
      renameMap[item.fileId] = item.renameValue.trim();
    }
  });

  convertBtn.disabled = true;
  convertBtn.textContent = "Starting...";

  try {
    const job = await startConversion(fileIds, outputFormatSelect.value, renameMap);
    currentJobId = job.job_id;
    filesSection.classList.add("hidden");
    optionsSection.classList.add("hidden");
    progressSection.classList.remove("hidden");
    pollProgress();
  } catch (err) {
    convertError.textContent = err.message;
  } finally {
    convertBtn.disabled = false;
    convertBtn.textContent = "Convert Files";
  }
});

function pollProgress() {
  clearTimeout(pollTimer);
  const tick = async () => {
    try {
      const progress = await getProgress(currentJobId);
      renderProgress(progress);
      if (progress.status === "completed" || progress.status === "failed") {
        showResults(progress);
        return;
      }
      pollTimer = setTimeout(tick, 700);
    } catch (err) {
      progressSummary.textContent = err.message;
    }
  };
  tick();
}

function renderProgress(progress) {
  const total = progress.total_files || 1;
  const done = progress.completed_files + progress.failed_files;
  const pct = Math.round((done / total) * 100);
  progressBarFill.style.width = `${pct}%`;
  progressSummary.textContent = `${done} of ${total} files processed`;

  progressFileList.innerHTML = "";
  for (const file of progress.files) {
    const li = document.createElement("li");
    li.className = "file-item";
    const label =
      file.status === "completed" ? "Completed" :
      file.status === "failed" ? "Failed" : "Converting...";
    li.innerHTML = `
      <div class="file-meta">
        <div class="file-name">${escapeHtml(file.original_filename)}</div>
      </div>
      <span class="file-status ${file.status}">${label}</span>
    `;
    progressFileList.appendChild(li);
  }
}

function showResults(progress) {
  progressSection.classList.add("hidden");
  resultsSection.classList.remove("hidden");
  resultsList.innerHTML = "";

  for (const file of progress.files) {
    const li = document.createElement("li");
    li.className = "file-item";
    if (file.status === "completed") {
      const url = downloadFileUrl(currentJobId, file.output_filename);
      li.innerHTML = `
        <div class="file-meta">
          <div class="file-name">${escapeHtml(file.original_filename)}</div>
          <div class="file-details">&rarr; ${escapeHtml(file.output_filename)}</div>
        </div>
        <a class="file-download-btn" href="${url}" download>Download</a>
      `;
    } else {
      li.innerHTML = `
        <div class="file-meta">
          <div class="file-name">${escapeHtml(file.original_filename)}</div>
          <div class="file-details form-error">${escapeHtml(file.error || "Conversion failed")}</div>
        </div>
        <span class="file-status failed">Failed</span>
      `;
    }
    resultsList.appendChild(li);
  }

  const hasCompleted = progress.files.some((f) => f.status === "completed");
  downloadAllBtn.classList.toggle("hidden", !hasCompleted);
}

downloadAllBtn.addEventListener("click", () => {
  if (currentJobId) {
    window.location.href = downloadZipUrl(currentJobId);
  }
});

startOverBtn.addEventListener("click", () => {
  items.forEach((item) => {
    if (item.previewUrl) URL.revokeObjectURL(item.previewUrl);
  });
  items = [];
  currentJobId = null;
  clearTimeout(pollTimer);

  filesSection.classList.add("hidden");
  optionsSection.classList.add("hidden");
  progressSection.classList.add("hidden");
  resultsSection.classList.add("hidden");
  renderFileList();
});
