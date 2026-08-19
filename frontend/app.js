// Servido por FastAPI en /ui (mismo origen que la API), por eso las rutas son relativas.
const API_BASE = "";

const STATUS_LABELS = {
  scheduled: "Scheduled",
  completed: "Completed",
  cancelled: "Cancelled",
  no_show: "No show",
};

const els = {
  apiDot: document.getElementById("apiDot"),
  apiStatusText: document.getElementById("apiStatusText"),
  createForm: document.getElementById("createForm"),
  filterForm: document.getElementById("filterForm"),
  clearFiltersBtn: document.getElementById("clearFiltersBtn"),
  refreshBtn: document.getElementById("refreshBtn"),
  viewingsBody: document.getElementById("viewingsBody"),
  toastContainer: document.getElementById("toastContainer"),
  rescheduleDialog: document.getElementById("rescheduleDialog"),
  rescheduleForm: document.getElementById("rescheduleForm"),
  cancelRescheduleBtn: document.getElementById("cancelRescheduleBtn"),
};

function showToast(message, type = "info") {
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  els.toastContainer.appendChild(toast);
  setTimeout(() => toast.remove(), 4500);
}

async function apiRequest(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  let body = null;
  const text = await res.text();
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }

  if (!res.ok) {
    const detail = extractErrorMessage(body) || `Error ${res.status}`;
    const error = new Error(detail);
    error.status = res.status;
    throw error;
  }

  return body;
}

function extractErrorMessage(body) {
  if (!body) return null;
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail)) {
    return body.detail.map((e) => `${(e.loc || []).join(".")}: ${e.msg}`).join(" · ");
  }
  return null;
}

function toDatetimeLocalValue(isoString) {
  const d = new Date(isoString);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function formatDate(isoString) {
  const d = new Date(isoString);
  return d.toLocaleString("es-CO", { dateStyle: "medium", timeStyle: "short" });
}

async function checkHealth() {
  try {
    await apiRequest("/health");
    els.apiDot.className = "dot online";
    els.apiStatusText.textContent = "API conectada";
  } catch {
    els.apiDot.className = "dot offline";
    els.apiStatusText.textContent = "API no disponible";
  }
}

function buildQuery(params) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value) query.set(key, value);
  });
  const qs = query.toString();
  return qs ? `?${qs}` : "";
}

async function loadViewings() {
  els.viewingsBody.innerHTML = `<tr><td colspan="8" class="empty">Cargando…</td></tr>`;
  const formData = new FormData(els.filterForm);
  const filters = Object.fromEntries(formData.entries());

  try {
    const viewings = await apiRequest(`/viewings${buildQuery(filters)}`);
    renderViewings(viewings);
  } catch (err) {
    els.viewingsBody.innerHTML = `<tr><td colspan="8" class="empty">Error al cargar: ${err.message}</td></tr>`;
    showToast(err.message, "error");
  }
}

function renderViewings(viewings) {
  if (!viewings.length) {
    els.viewingsBody.innerHTML = `<tr><td colspan="8" class="empty">No hay visitas registradas.</td></tr>`;
    return;
  }

  els.viewingsBody.innerHTML = viewings
    .map((v) => {
      const isScheduled = v.status === "scheduled";
      return `
      <tr data-id="${v.id}">
        <td><span class="badge badge-${v.status}">${STATUS_LABELS[v.status] ?? v.status}</span></td>
        <td>${v.lead_id}</td>
        <td>${v.property_id}</td>
        <td>${v.agent_id}</td>
        <td>${formatDate(v.scheduled_at)}</td>
        <td>${v.duration_minutes} min</td>
        <td>${v.notes ? v.notes : "—"}</td>
        <td>
          <div class="row-actions">
            ${
              isScheduled
                ? `
              <button class="btn btn-success btn-small" data-action="complete">Completar</button>
              <button class="btn btn-warning btn-small" data-action="no_show">No-show</button>
              <button class="btn btn-ghost btn-small" data-action="reschedule">Reprogramar</button>
              <button class="btn btn-ghost btn-small" data-action="cancel">Cancelar</button>
            `
                : ""
            }
            <button class="btn btn-danger btn-small" data-action="delete" ${
              v.status === "completed" ? "disabled title=\"No se puede eliminar una visita completada\"" : ""
            }>Eliminar</button>
          </div>
        </td>
      </tr>`;
    })
    .join("");
}

async function handleCreateSubmit(event) {
  event.preventDefault();
  const formData = new FormData(els.createForm);
  const payload = Object.fromEntries(formData.entries());
  payload.duration_minutes = Number(payload.duration_minutes) || 60;
  if (!payload.notes) delete payload.notes;
  payload.scheduled_at = new Date(payload.scheduled_at).toISOString();

  try {
    await apiRequest("/viewings", { method: "POST", body: JSON.stringify(payload) });
    showToast("Visita programada correctamente", "success");
    els.createForm.reset();
    els.createForm.duration_minutes.value = 60;
    loadViewings();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleTableClick(event) {
  const button = event.target.closest("button[data-action]");
  if (!button) return;

  const row = button.closest("tr");
  const id = row.dataset.id;
  const action = button.dataset.action;

  if (action === "delete") {
    if (!confirm("¿Eliminar esta visita?")) return;
    try {
      await apiRequest(`/viewings/${id}`, { method: "DELETE" });
      showToast("Visita eliminada", "success");
      loadViewings();
    } catch (err) {
      showToast(err.message, "error");
    }
    return;
  }

  if (action === "reschedule") {
    openRescheduleDialog(id, row);
    return;
  }

  const statusMap = { complete: "completed", cancel: "cancelled", no_show: "no_show" };
  const newStatus = statusMap[action];
  if (!newStatus) return;

  try {
    await apiRequest(`/viewings/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: newStatus }),
    });
    showToast(`Visita marcada como ${STATUS_LABELS[newStatus]}`, "success");
    loadViewings();
  } catch (err) {
    showToast(err.message, "error");
  }
}

let currentRescheduleId = null;

async function openRescheduleDialog(id) {
  try {
    const viewing = await apiRequest(`/viewings/${id}`);
    currentRescheduleId = id;
    els.rescheduleForm.scheduled_at.value = toDatetimeLocalValue(viewing.scheduled_at);
    els.rescheduleForm.duration_minutes.value = viewing.duration_minutes;
    els.rescheduleDialog.showModal();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleRescheduleSubmit(event) {
  event.preventDefault();
  const formData = new FormData(els.rescheduleForm);
  const payload = {
    scheduled_at: new Date(formData.get("scheduled_at")).toISOString(),
    duration_minutes: Number(formData.get("duration_minutes")) || undefined,
  };

  try {
    await apiRequest(`/viewings/${currentRescheduleId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    showToast("Visita reprogramada", "success");
    els.rescheduleDialog.close();
    loadViewings();
  } catch (err) {
    showToast(err.message, "error");
  }
}

els.createForm.addEventListener("submit", handleCreateSubmit);
els.filterForm.addEventListener("submit", (e) => {
  e.preventDefault();
  loadViewings();
});
els.clearFiltersBtn.addEventListener("click", () => {
  els.filterForm.reset();
  loadViewings();
});
els.refreshBtn.addEventListener("click", loadViewings);
els.viewingsBody.addEventListener("click", handleTableClick);
els.rescheduleForm.addEventListener("submit", handleRescheduleSubmit);
els.cancelRescheduleBtn.addEventListener("click", () => els.rescheduleDialog.close());

checkHealth();
loadViewings();
