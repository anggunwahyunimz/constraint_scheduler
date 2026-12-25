const state = {
  user: null,
  rooms: [],
  instructors: [],
  schedules: [],
};

const COLOR_PALETTE = [
  "#dbeafe", "#dcfce7", "#fef3c7", "#fce7f3", "#ede9fe", "#cffafe",
];

function isAdmin() {
  return state.user?.role === "admin";
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

function showToast(message, type = "success") {
  const area = document.getElementById("toastArea");
  area.innerHTML = `
    <div class="alert alert-${type} alert-dismissible fade show py-2 small" role="alert">
      ${escapeHtml(message)}
      <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    </div>`;
}

function renderApiError(targetId, errData, formEl = null) {
  const el = document.getElementById(targetId);
  let html = "";
  if (errData?.message) {
    html += `<div class="fw-semibold">${escapeHtml(errData.message)}</div>`;
  } else if (Array.isArray(errData?.detail)) {
    html += errData.detail.map((d) => escapeHtml(d.msg)).join("<br>");
  } else if (typeof errData?.detail === "string") {
    html += escapeHtml(errData.detail);
  } else {
    html += "Terjadi kesalahan saat memproses permintaan.";
  }

  if (Array.isArray(errData?.conflicts) && errData.conflicts.length > 0) {
    html += `<ul class="mb-2 mt-1 ps-3">${errData.conflicts
      .map((c) => `<li>${escapeHtml(c)}</li>`)
      .join("")}</ul>`;
  }

  el.innerHTML = html;

  if (formEl && Array.isArray(errData?.suggestions) && errData.suggestions.length > 0) {
    const label = document.createElement("div");
    label.className = "mt-2 fw-semibold";
    label.textContent = "Klik slot kosong untuk mengisi otomatis:";
    el.appendChild(label);

    const wrap = document.createElement("div");
    wrap.className = "d-flex flex-wrap gap-1 mt-1";
    errData.suggestions.forEach((slot) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-outline-dark btn-sm suggestion-chip py-0 px-2";
      btn.textContent = `${slot.start_time}–${slot.end_time}`;
      btn.addEventListener("click", () => {
        formEl.querySelector("[name='start_time']").value = slot.start_time;
        formEl.querySelector("[name='end_time']").value = slot.end_time;
        el.classList.add("d-none");
      });
      wrap.appendChild(btn);
    });
    el.appendChild(wrap);
  }

  el.classList.remove("d-none");
}

function hideError(targetId) {
  const el = document.getElementById(targetId);
  el.classList.add("d-none");
  el.innerHTML = "";
}

function hideAllModals() {
  ["editScheduleModal", "editRoomModal", "editInstructorModal"].forEach((id) => {
    bootstrap.Modal.getInstance(document.getElementById(id))?.hide();
  });
}

function showAuthView(notice = null) {
  state.user = null;
  state.rooms = [];
  state.instructors = [];
  state.schedules = [];
  hideAllModals();
  const navUserArea = document.getElementById("navUserArea");
  navUserArea.classList.remove("d-flex");
  navUserArea.classList.add("d-none");
  document.getElementById("appSection").classList.add("d-none");
  document.getElementById("authSection").classList.remove("d-none");
  if (notice) showToast(notice, "warning");
}

function showAppView(user) {
  state.user = user;
  document.getElementById("authSection").classList.add("d-none");
  document.getElementById("appSection").classList.remove("d-none");
  const navUserArea = document.getElementById("navUserArea");
  navUserArea.classList.remove("d-none");
  navUserArea.classList.add("d-flex");

  const badge = document.getElementById("userBadge");
  if (isAdmin()) {
    badge.className = "badge bg-danger";
    badge.textContent = `Admin · ${user.full_name}`;
  } else {
    badge.className = "badge bg-info text-dark";
    badge.textContent = `Viewer · ${user.full_name}`;
  }

  document.querySelectorAll(".admin-only").forEach((el) => {
    el.classList.toggle("d-none", !isAdmin());
  });

  ["scheduleTableCol", "roomTableCol", "instructorTableCol"].forEach((id) => {
    const col = document.getElementById(id);
    col.classList.toggle("col-lg-8", isAdmin());
    col.classList.toggle("col-lg-12", !isAdmin());
  });
}

async function apiFetch(url, options = {}) {
  const { skipAuthRedirect = false, headers = {}, ...fetchOpts } = options;
  const resp = await fetch(url, {
    credentials: "same-origin",
    ...fetchOpts,
    headers: { "Content-Type": "application/json", ...headers },
  });
  if (resp.status === 204) return null;
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    if (resp.status === 401 && !skipAuthRedirect) {
      showAuthView("Sesi login Anda berakhir. Silakan login kembali.");
    }
    throw data;
  }
  return data;
}

function buildScheduleQuery() {
  const params = new URLSearchParams();
  const d = document.getElementById("filterDate").value;
  const r = document.getElementById("filterRoom").value;
  const i = document.getElementById("filterInstructor").value;
  const s = document.getElementById("filterSearch").value.trim();
  if (d) params.set("target_date", d);
  if (r) params.set("room_id", r);
  if (i) params.set("instructor_id", i);
  if (s) params.set("search", s);
  return params.toString();
}

function populateSelect(selectEl, items, labelFn, placeholder = null) {
  const prev = selectEl.value;
  selectEl.innerHTML = "";
  if (placeholder !== null) {
    const opt = document.createElement("option");
    opt.value = "";
    opt.textContent = placeholder;
    selectEl.appendChild(opt);
  }
  items.forEach((item) => {
    const opt = document.createElement("option");
    opt.value = item.id;
    opt.textContent = labelFn(item);
    selectEl.appendChild(opt);
  });
  if (prev && items.some((it) => String(it.id) === String(prev))) {
    selectEl.value = prev;
  }
}

async function loadAll() {
  if (!state.user) return;
  const qs = buildScheduleQuery();
  const [rooms, instructors, schedules, summary] = await Promise.all([
    apiFetch("/api/rooms"),
    apiFetch("/api/instructors"),
    apiFetch(`/api/schedules${qs ? `?${qs}` : ""}`),
    apiFetch("/api/schedules/summary"),
  ]);

  state.rooms = rooms;
  state.instructors = instructors;
  state.schedules = schedules;

  document.getElementById("statSchedules").textContent = summary.total_schedules;
  document.getElementById("statRooms").textContent = summary.active_rooms;
  document.getElementById("statInstructors").textContent = summary.active_instructors;
  document.getElementById("statParticipants").textContent = summary.total_participants;

  const icsParams = new URLSearchParams();
  const fd = document.getElementById("filterDate").value;
  const fr = document.getElementById("filterRoom").value;
  const fi = document.getElementById("filterInstructor").value;
  if (fd) icsParams.set("target_date", fd);
  if (fr) icsParams.set("room_id", fr);
  if (fi) icsParams.set("instructor_id", fi);
  document.getElementById("exportIcsBtn").href =
    `/api/schedules/export/ics${icsParams.toString() ? `?${icsParams}` : ""}`;

  const roomLabel = (r) => `${r.code} — ${r.name} (kap. ${r.capacity})`;
  const instLabel = (i) => `${i.name} (${i.department})`;

  populateSelect(document.getElementById("scheduleRoomSelect"), rooms, roomLabel);
  populateSelect(document.getElementById("editRoomSelect"), rooms, roomLabel);
  populateSelect(document.getElementById("filterRoom"), rooms, roomLabel, "Semua Ruangan");

  populateSelect(document.getElementById("scheduleInstructorSelect"), instructors, instLabel);
  populateSelect(document.getElementById("editInstructorSelect"), instructors, instLabel);
  populateSelect(document.getElementById("filterInstructor"), instructors, instLabel, "Semua Pengajar");

  renderSchedules();
  renderRooms();
  renderInstructors();
}

function renderSchedules() {
  const tbody = document.getElementById("scheduleTableBody");
  const timeline = document.getElementById("timelinePreview");
  const admin = isAdmin();
  const cols = admin ? 6 : 5;

  if (state.schedules.length === 0) {
    tbody.innerHTML = `<tr><td colspan="${cols}" class="text-center text-muted py-3">Belum ada jadwal.</td></tr>`;
    timeline.innerHTML = `<span class="text-muted small">Tidak ada sesi untuk ditampilkan.</span>`;
    return;
  }

  tbody.innerHTML = state.schedules
    .map(
      (s) => `
    <tr>
      <td class="small text-nowrap">
        <div class="fw-semibold">${escapeHtml(s.schedule_date)}</div>
        <div>${escapeHtml(s.start_time)}–${escapeHtml(s.end_time)} (${s.duration_minutes}m)</div>
      </td>
      <td>
        <div class="fw-semibold">${escapeHtml(s.title)}</div>
        <div class="small text-muted">${escapeHtml(s.notes)}</div>
      </td>
      <td class="small"><span class="badge bg-secondary">${escapeHtml(s.room_code)}</span></td>
      <td class="small">${escapeHtml(s.instructor_name)}</td>
      <td class="small">${s.participants}/${s.room_capacity}</td>
      ${
        admin
          ? `<td class="text-end text-nowrap">
              <button class="btn btn-outline-primary btn-sm py-0" onclick="openEditSchedule(${s.id})">Edit</button>
              <button class="btn btn-outline-danger btn-sm py-0" onclick="deleteSchedule(${s.id})">Hapus</button>
            </td>`
          : ""
      }
    </tr>`
    )
    .join("");

  timeline.innerHTML = state.schedules
    .map((s) => {
      const color = COLOR_PALETTE[s.room_id % COLOR_PALETTE.length];
      return `
        <div class="timeline-bar" style="background:${color};">
          <strong>${escapeHtml(s.schedule_date)} | ${escapeHtml(s.start_time)}–${escapeHtml(s.end_time)}</strong>
          — ${escapeHtml(s.title)}
          <span class="text-muted">(${escapeHtml(s.room_code)} · ${escapeHtml(s.instructor_name)})</span>
        </div>`;
    })
    .join("");
}

function renderRooms() {
  const tbody = document.getElementById("roomTableBody");
  const admin = isAdmin();
  const cols = admin ? 6 : 5;

  if (state.rooms.length === 0) {
    tbody.innerHTML = `<tr><td colspan="${cols}" class="text-center text-muted py-3">Belum ada ruangan.</td></tr>`;
    return;
  }
  tbody.innerHTML = state.rooms
    .map(
      (r) => `
    <tr>
      <td><span class="badge bg-secondary">${escapeHtml(r.code)}</span></td>
      <td>${escapeHtml(r.name)}</td>
      <td class="small">${escapeHtml(r.room_type)}</td>
      <td>${r.capacity}</td>
      <td>${r.schedule_count}</td>
      ${
        admin
          ? `<td class="text-end text-nowrap">
              <button class="btn btn-outline-primary btn-sm py-0" onclick="openEditRoom(${r.id})">Edit</button>
              <button class="btn btn-outline-danger btn-sm py-0" onclick="deleteRoom(${r.id})">Hapus</button>
            </td>`
          : ""
      }
    </tr>`
    )
    .join("");
}

function renderInstructors() {
  const tbody = document.getElementById("instructorTableBody");
  const admin = isAdmin();
  const cols = admin ? 5 : 4;

  if (state.instructors.length === 0) {
    tbody.innerHTML = `<tr><td colspan="${cols}" class="text-center text-muted py-3">Belum ada pengajar.</td></tr>`;
    return;
  }
  tbody.innerHTML = state.instructors
    .map(
      (i) => `
    <tr>
      <td class="fw-semibold">${escapeHtml(i.name)}</td>
      <td class="small">${escapeHtml(i.email)}</td>
      <td class="small">${escapeHtml(i.department)}</td>
      <td>${i.schedule_count}</td>
      ${
        admin
          ? `<td class="text-end text-nowrap">
              <button class="btn btn-outline-primary btn-sm py-0" onclick="openEditInstructor(${i.id})">Edit</button>
              <button class="btn btn-outline-danger btn-sm py-0" onclick="deleteInstructor(${i.id})">Hapus</button>
            </td>`
          : ""
      }
    </tr>`
    )
    .join("");
}

// --- Handlers Autentikasi ---
document.getElementById("tabLoginBtn").addEventListener("click", () => hideError("registerError"));
document.getElementById("tabRegisterBtn").addEventListener("click", () => hideError("loginError"));

document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError("loginError");
  const form = e.target;
  const payload = Object.fromEntries(new FormData(form).entries());
  try {
    const res = await apiFetch("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
      skipAuthRedirect: true,
    });
    form.reset();
    showAppView(res.user);
    showToast(`Selamat datang, ${res.user.full_name} (${res.user.role}).`);
    await loadAll();
  } catch (err) {
    renderApiError("loginError", err);
  }
});

document.getElementById("registerForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError("registerError");
  const form = e.target;
  const payload = Object.fromEntries(new FormData(form).entries());
  try {
    await apiFetch("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
      skipAuthRedirect: true,
    });
    form.reset();
    bootstrap.Tab.getOrCreateInstance(document.getElementById("tabLoginBtn")).show();
    showToast("Akun Viewer berhasil dibuat. Silakan login.");
  } catch (err) {
    renderApiError("registerError", err);
  }
});

document.getElementById("logoutBtn").addEventListener("click", async () => {
  try {
    await apiFetch("/api/auth/logout", { method: "POST", skipAuthRedirect: true });
  } finally {
    showAuthView("Anda telah logout.");
  }
});

// --- Handlers Jadwal ---
document.getElementById("createScheduleForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError("scheduleFormError");
  const form = e.target;
  const payload = Object.fromEntries(new FormData(form).entries());
  payload.room_id = Number(payload.room_id);
  payload.instructor_id = Number(payload.instructor_id);
  payload.participants = Number(payload.participants);
  try {
    await apiFetch("/api/schedules", { method: "POST", body: JSON.stringify(payload) });
    form.reset();
    showToast("Jadwal berhasil ditambahkan.");
    await loadAll();
  } catch (err) {
    renderApiError("scheduleFormError", err, form);
  }
});

async function openEditSchedule(id) {
  hideError("editScheduleError");
  try {
    const s = await apiFetch(`/api/schedules/${id}`);
    const form = document.getElementById("editScheduleForm");
    form.elements.id.value = s.id;
    form.elements.title.value = s.title;
    form.elements.schedule_date.value = s.schedule_date;
    form.elements.start_time.value = s.start_time;
    form.elements.end_time.value = s.end_time;
    form.elements.room_id.value = s.room_id;
    form.elements.instructor_id.value = s.instructor_id;
    form.elements.participants.value = s.participants;
    form.elements.notes.value = s.notes;
    bootstrap.Modal.getOrCreateInstance(document.getElementById("editScheduleModal")).show();
  } catch (err) {
    showToast(err?.message || "Gagal memuat detail jadwal.", "danger");
  }
}

document.getElementById("editScheduleForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError("editScheduleError");
  const form = e.target;
  const data = Object.fromEntries(new FormData(form).entries());
  const id = data.id;
  delete data.id;
  data.room_id = Number(data.room_id);
  data.instructor_id = Number(data.instructor_id);
  data.participants = Number(data.participants);
  try {
    await apiFetch(`/api/schedules/${id}`, { method: "PUT", body: JSON.stringify(data) });
    bootstrap.Modal.getOrCreateInstance(document.getElementById("editScheduleModal")).hide();
    showToast("Jadwal berhasil diperbarui.");
    await loadAll();
  } catch (err) {
    renderApiError("editScheduleError", err, form);
  }
});

async function deleteSchedule(id) {
  if (!confirm("Hapus jadwal ini?")) return;
  try {
    await apiFetch(`/api/schedules/${id}`, { method: "DELETE" });
    showToast("Jadwal dihapus.", "warning");
    await loadAll();
  } catch (err) {
    showToast(err?.message || "Gagal menghapus jadwal.", "danger");
  }
}

// --- Handlers Ruangan ---
document.getElementById("createRoomForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError("roomFormError");
  const form = e.target;
  const payload = Object.fromEntries(new FormData(form).entries());
  payload.capacity = Number(payload.capacity);
  try {
    await apiFetch("/api/rooms", { method: "POST", body: JSON.stringify(payload) });
    form.reset();
    showToast("Ruangan berhasil ditambahkan.");
    await loadAll();
  } catch (err) {
    renderApiError("roomFormError", err);
  }
});

function openEditRoom(id) {
  hideError("editRoomError");
  const r = state.rooms.find((x) => x.id === id);
  const form = document.getElementById("editRoomForm");
  form.elements.id.value = r.id;
  form.elements.code.value = r.code;
  form.elements.name.value = r.name;
  form.elements.capacity.value = r.capacity;
  form.elements.room_type.value = r.room_type;
  bootstrap.Modal.getOrCreateInstance(document.getElementById("editRoomModal")).show();
}

document.getElementById("editRoomForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError("editRoomError");
  const data = Object.fromEntries(new FormData(e.target).entries());
  const id = data.id;
  delete data.id;
  data.capacity = Number(data.capacity);
  try {
    await apiFetch(`/api/rooms/${id}`, { method: "PUT", body: JSON.stringify(data) });
    bootstrap.Modal.getOrCreateInstance(document.getElementById("editRoomModal")).hide();
    showToast("Ruangan berhasil diperbarui.");
    await loadAll();
  } catch (err) {
    renderApiError("editRoomError", err);
  }
});

async function deleteRoom(id) {
  if (!confirm("Hapus ruangan ini?")) return;
  try {
    await apiFetch(`/api/rooms/${id}`, { method: "DELETE" });
    showToast("Ruangan dihapus.", "warning");
    await loadAll();
  } catch (err) {
    showToast(err?.message || "Gagal menghapus ruangan.", "danger");
  }
}

// --- Handlers Pengajar ---
document.getElementById("createInstructorForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError("instructorFormError");
  const form = e.target;
  const payload = Object.fromEntries(new FormData(form).entries());
  try {
    await apiFetch("/api/instructors", { method: "POST", body: JSON.stringify(payload) });
    form.reset();
    showToast("Pengajar berhasil ditambahkan.");
    await loadAll();
  } catch (err) {
    renderApiError("instructorFormError", err);
  }
});

function openEditInstructor(id) {
  hideError("editInstructorError");
  const i = state.instructors.find((x) => x.id === id);
  const form = document.getElementById("editInstructorForm");
  form.elements.id.value = i.id;
  form.elements.name.value = i.name;
  form.elements.email.value = i.email;
  form.elements.department.value = i.department;
  bootstrap.Modal.getOrCreateInstance(document.getElementById("editInstructorModal")).show();
}

document.getElementById("editInstructorForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError("editInstructorError");
  const data = Object.fromEntries(new FormData(e.target).entries());
  const id = data.id;
  delete data.id;
  try {
    await apiFetch(`/api/instructors/${id}`, { method: "PUT", body: JSON.stringify(data) });
    bootstrap.Modal.getOrCreateInstance(document.getElementById("editInstructorModal")).hide();
    showToast("Data pengajar berhasil diperbarui.");
    await loadAll();
  } catch (err) {
    renderApiError("editInstructorError", err);
  }
});

async function deleteInstructor(id) {
  if (!confirm("Hapus pengajar ini?")) return;
  try {
    await apiFetch(`/api/instructors/${id}`, { method: "DELETE" });
    showToast("Pengajar dihapus.", "warning");
    await loadAll();
  } catch (err) {
    showToast(err?.message || "Gagal menghapus pengajar.", "danger");
  }
}

// --- Filter ---
document.getElementById("applyFilterBtn").addEventListener("click", loadAll);
document.getElementById("resetFilterBtn").addEventListener("click", () => {
  document.getElementById("filterDate").value = "";
  document.getElementById("filterRoom").value = "";
  document.getElementById("filterInstructor").value = "";
  document.getElementById("filterSearch").value = "";
  loadAll();
});

async function initAuth() {
  try {
    const user = await apiFetch("/api/auth/me", { skipAuthRedirect: true });
    showAppView(user);
    await loadAll();
  } catch {
    showAuthView();
  }
}

initAuth();
