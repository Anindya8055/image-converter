const API_BASE = "/api";

function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.content : "";
}

async function parseResponse(response) {
  let body = null;
  try {
    body = await response.json();
  } catch (_err) {
    body = null;
  }
  if (!response.ok) {
    const message = (body && body.error) || `Request failed (${response.status}).`;
    throw new Error(message);
  }
  return body;
}

export async function uploadFiles(files) {
  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }
  const response = await fetch(`${API_BASE}/upload`, {
    method: "POST",
    headers: { "X-CSRFToken": getCsrfToken() },
    body: formData,
  });
  return parseResponse(response);
}

export async function startConversion(fileIds, outputFormat, renameMap) {
  const response = await fetch(`${API_BASE}/convert`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": getCsrfToken(),
    },
    body: JSON.stringify({ file_ids: fileIds, output_format: outputFormat, rename: renameMap }),
  });
  return parseResponse(response);
}

export async function getProgress(jobId) {
  const response = await fetch(`${API_BASE}/progress/${jobId}`);
  return parseResponse(response);
}

export function downloadFileUrl(jobId, filename) {
  return `${API_BASE}/download/${jobId}/${encodeURIComponent(filename)}`;
}

export function downloadZipUrl(jobId) {
  return `${API_BASE}/download/${jobId}/zip`;
}
