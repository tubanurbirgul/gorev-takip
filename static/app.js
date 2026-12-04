/* =========================================================
   Görev Takip — arayüz davranışları
   (kenar çubuğu, yan panel, hızlı ekleme, takvim, kısayollar)
   ========================================================= */
(function () {
  "use strict";

  // CSRF: JavaScript ile yapılan tüm yazma isteklerine belirteci otomatik ekle.
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  if (csrfMeta) {
    const nativeFetch = window.fetch.bind(window);
    window.fetch = (input, init = {}) => {
      const method = (init.method || (input && input.method) || "GET").toUpperCase();
      if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
        const headers = new Headers(init.headers || {});
        headers.set("X-CSRFToken", csrfMeta.content);
        init = { ...init, headers };
      }
      return nativeFetch(input, init);
    };
  }

  const doc = document;
  const body = doc.body;
  const $ = (sel, ctx) => (ctx || doc).querySelector(sel);
  const $$ = (sel, ctx) => Array.from((ctx || doc).querySelectorAll(sel));

  const userId = String(body.dataset.userId || "");
  const currentTeamId = String(body.dataset.teamId || "");
  const urlParams = new URLSearchParams(location.search);
  const focus = ["mine", "today"].includes(urlParams.get("focus")) ? urlParams.get("focus") : "";

  const MONTHS = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split(" ");
  const STATUS_LIST = ["Yapılacak", "Devam Ediyor", "Tamamlandı"];

  const cssEscape = (value) =>
    window.CSS && typeof CSS.escape === "function"
      ? CSS.escape(String(value))
      : String(value).replace(/["\\]/g, "\\$&");

  const escapeHtml = (value) =>
    String(value == null ? "" : value).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));

  const pad = (n) => String(n).padStart(2, "0");
  const localISO = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const todayIso = localISO(new Date());

  const ICONS = {
    chevronRight: '<svg class="icon" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>',
    chevronLeft14: '<svg class="icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>',
    chevronRight14: '<svg class="icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>',
    success: '<svg class="icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="m8.5 12.5 2.5 2.5 4.5-5"/></svg>',
    error: '<svg class="icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4M12 17h.01"/></svg>',
    info: '<svg class="icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/></svg>',
    x: '<svg class="icon" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>',
  };

  /* ---------------------------------------------------------
     Tema
     --------------------------------------------------------- */
  (function initTheme() {
    const root = doc.documentElement;
    const buttons = $$("[data-theme-toggle]");
    if (!buttons.length) return;

    function sync() {
      const dark = root.getAttribute("data-theme") === "dark";
      buttons.forEach((btn) => {
        btn.setAttribute("aria-pressed", dark ? "true" : "false");
        btn.setAttribute("aria-label", dark ? "Aydınlık moda geç" : "Karanlık moda geç");
        btn.title = dark ? "Aydınlık moda geç" : "Karanlık moda geç";
      });
    }

    buttons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const dark = root.getAttribute("data-theme") === "dark";
        if (dark) root.removeAttribute("data-theme");
        else root.setAttribute("data-theme", "dark");
        try { localStorage.setItem("theme", dark ? "light" : "dark"); } catch (e) { /* yok say */ }
        sync();
      });
    });
    sync();
  })();

  /* ---------------------------------------------------------
     Bildirimler (toast)
     --------------------------------------------------------- */
  const toastStack = $("#toast-stack");

  function dismissToast(el) {
    if (!el || !el.isConnected) return;
    el.classList.add("is-leaving");
    setTimeout(() => el.remove(), 170);
  }

  function bindToast(el, timeout) {
    const btn = el.querySelector("[data-toast-close]");
    if (btn) btn.addEventListener("click", () => dismissToast(el));
    if (timeout) {
      setTimeout(() => { if (el.isConnected) dismissToast(el); }, timeout);
    }
  }

  function toast(message, type, timeout, action) {
    if (!toastStack) return null;
    const kind = type || "info";
    const el = doc.createElement("div");
    el.className = `toast toast--${kind}`;
    el.setAttribute("role", "status");
    el.innerHTML =
      `<span class="toast-icon">${ICONS[kind] || ICONS.info}</span>` +
      '<span class="toast-msg"></span>' +
      `<button type="button" class="icon-btn icon-btn--xs toast-close" data-toast-close aria-label="Bildirimi kapat">${ICONS.x}</button>`;
    el.querySelector(".toast-msg").textContent = message;

    if (action && action.label) {
      const btn = doc.createElement("button");
      btn.type = "button";
      btn.className = "toast-action";
      btn.textContent = action.label;
      btn.addEventListener("click", () => {
        dismissToast(el);
        if (typeof action.onClick === "function") action.onClick();
      });
      el.insertBefore(btn, el.querySelector("[data-toast-close]"));
    }

    toastStack.appendChild(el);
    bindToast(el, timeout || 3400);
    return el;
  }

  $$("[data-toast]").forEach((el) => bindToast(el, 6000));

  /* ---------------------------------------------------------
     Mevcut küçük davranışlar
     --------------------------------------------------------- */
  // Silme: görev silmelerinde onay yerine 5 sn "Geri al"; diğerlerinde onay
  const DELETE_PATH = /^\/tasks\/(\d+)\/delete$/;
  doc.addEventListener("submit", (event) => {
    const form = event.target;
    if (!(form.classList && form.classList.contains("js-confirm"))) return;

    let path = "";
    try { path = new URL(form.action, location.href).pathname; } catch (e) { /* yok say */ }
    const match = DELETE_PATH.exec(path);
    if (match) {
      event.preventDefault();
      const item = form.closest("[data-task-id]");
      const titleEl = item && item.querySelector(".task-title, .kc-title");
      const title = (item && item.dataset.title) || (titleEl && titleEl.textContent.trim()) || "Görev";
      deleteWithUndo(match[1], title);
      return;
    }

    const message = form.dataset.message || "Bu kaydı silmek istediğinize emin misiniz?";
    if (!window.confirm(message)) event.preventDefault();
  });

  // Davet kodunu kopyala
  $$("[data-copy]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const code = btn.dataset.copy || "";
      try {
        await navigator.clipboard.writeText(code);
        const label = btn.querySelector("span") || btn;
        const old = label.textContent;
        label.textContent = "Kopyalandı";
        setTimeout(() => { label.textContent = old; }, 1600);
        toast("Davet kodu kopyalandı.", "success", 2400);
      } catch (e) {
        window.prompt("Davet kodunu kopyalayın:", code);
      }
    });
  });

  /* ---------------------------------------------------------
     Kenar çubuğu — ekip/proje ağacı
     Ağaç SUNUCUDA çizilir (her sayfada aynı, önbelleğe bağlı değil);
     burada yalnızca aç/kapa durumu ve kısayol bağlantıları yönetilir.
     --------------------------------------------------------- */
  const LAST_TEAM_KEY = "gorevTakip.lastTeam";
  const EXPANDED_KEY = "gorevTakip.expandedTeams";
  const teamNav = $("#team-nav");
  const navTeamIds = teamNav ? $$("[data-team-group]", teamNav).map((el) => el.dataset.teamGroup) : [];

  let lastTeamId = null;
  try { lastTeamId = localStorage.getItem(LAST_TEAM_KEY) || null; } catch (e) { /* yok say */ }
  if (currentTeamId) {
    lastTeamId = currentTeamId;
    try { localStorage.setItem(LAST_TEAM_KEY, currentTeamId); } catch (e) { /* yok say */ }
  }

  // Hangi ekibe ait kısayol bağlantıları verilecek: şu anki > son açılan > ilk ekip
  const baseTeamId = currentTeamId
    || (lastTeamId && navTeamIds.includes(String(lastTeamId)) ? String(lastTeamId) : "")
    || (teamNav ? String(teamNav.dataset.firstTeam || "") : "");

  let expandedTeams = new Set();
  try {
    const raw = localStorage.getItem(EXPANDED_KEY);
    if (raw) expandedTeams = new Set(JSON.parse(raw));
  } catch (e) { /* yok say */ }
  if (currentTeamId) expandedTeams.add(currentTeamId);

  function saveExpanded() {
    try { localStorage.setItem(EXPANDED_KEY, JSON.stringify(Array.from(expandedTeams))); } catch (e) { /* yok say */ }
  }

  function applyExpanded() {
    $$("[data-team-group]").forEach((group) => {
      const id = String(group.dataset.teamGroup);
      const open = expandedTeams.has(id);
      const list = group.querySelector(".project-list");
      const btn = group.querySelector("[data-team-toggle]");
      if (list) list.hidden = !open;
      if (btn) btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  if (teamNav) {
    teamNav.addEventListener("click", (event) => {
      const btn = event.target.closest("[data-team-toggle]");
      if (!btn) return;
      const id = String(btn.dataset.teamToggle);
      if (expandedTeams.has(id)) expandedTeams.delete(id);
      else expandedTeams.add(id);
      saveExpanded();
      applyExpanded();
    });
  }
  applyExpanded();

  // Panel / Etkinlik bağlantıları son kullanılan ekibe işaret etsin
  if (baseTeamId) {
    const navPanel = $("#nav-panel");
    const navActivity = $("#nav-activity");
    if (navPanel) navPanel.href = `/teams/${baseTeamId}/panel`;
    if (navActivity) navActivity.href = `/teams/${baseTeamId}/activity`;
  }

  // "+ Görev"
  (function initNewTaskButton() {
    const newBtn = $("[data-new-task]");
    if (!newBtn) return;
    if (baseTeamId) newBtn.href = `/teams/${baseTeamId}?new=1`;
    newBtn.addEventListener("click", (event) => {
      if ($("#quick-add-input")) {
        event.preventDefault();
        focusQuickAdd();
      } else if (!baseTeamId) {
        event.preventDefault();
        openDialog("new-team");
      }
    });
  })();

  /* ---------------------------------------------------------
     Mobil kenar çubuğu
     --------------------------------------------------------- */
  const sidebar = $("#sidebar");
  const sidebarScrim = $(".sidebar-scrim");

  function openSidebar() {
    if (!sidebar) return;
    sidebar.classList.add("is-open");
    if (sidebarScrim) {
      sidebarScrim.hidden = false;
      requestAnimationFrame(() => sidebarScrim.classList.add("is-visible"));
    }
    const closeBtn = $(".sidebar-close", sidebar);
    if (closeBtn) closeBtn.focus({ preventScroll: true });
  }

  function closeSidebar() {
    if (!sidebar) return;
    sidebar.classList.remove("is-open");
    if (sidebarScrim) {
      sidebarScrim.classList.remove("is-visible");
      sidebarScrim.hidden = true;
    }
  }

  $$("[data-sidebar-open]").forEach((btn) => btn.addEventListener("click", openSidebar));
  $$("[data-sidebar-close]").forEach((btn) => btn.addEventListener("click", closeSidebar));

  /* ---------------------------------------------------------
     Açılır menüler ve filtre paneli
     --------------------------------------------------------- */
  function closeMenus(except) {
    $$(".menu, .popover").forEach((menu) => {
      if (menu === except || menu.hidden) return;
      menu.hidden = true;
      const trigger = $(`[data-menu-trigger="${cssEscape(menu.id)}"]`);
      if (trigger) trigger.setAttribute("aria-expanded", "false");
    });
  }

  doc.addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-menu-trigger]");
    if (trigger) {
      event.preventDefault();
      const menu = doc.getElementById(trigger.dataset.menuTrigger);
      if (!menu) return;
      const willOpen = menu.hidden;
      closeMenus();
      if (willOpen) {
        menu.hidden = false;
        trigger.setAttribute("aria-expanded", "true");
      }
      return;
    }

    // Menü içinden bir işlem seçildiyse menüyü kapat
    if (event.target.closest(".menu .menu-item, .menu a")) {
      const menu = event.target.closest(".menu");
      if (menu) {
        menu.hidden = true;
        const opener = $(`[data-menu-trigger="${cssEscape(menu.id)}"]`);
        if (opener) opener.setAttribute("aria-expanded", "false");
      }
      return;
    }

    if (!event.target.closest(".menu, .popover")) closeMenus();
  });

  /* ---------------------------------------------------------
     Diyaloglar
     --------------------------------------------------------- */
  function openDialog(name) {
    const dialog = doc.getElementById(`dlg-${name}`);
    if (!dialog || typeof dialog.showModal !== "function") return;
    closeMenus();
    closeSidebar();
    if (!dialog.open) dialog.showModal();
    const input = dialog.querySelector("input:not([type=hidden])");
    if (input) setTimeout(() => input.focus(), 40);
  }

  $$("[data-dialog-open]").forEach((btn) =>
    btn.addEventListener("click", () => openDialog(btn.dataset.dialogOpen)));

  $$("[data-dialog-close]").forEach((btn) =>
    btn.addEventListener("click", () => {
      const dialog = btn.closest("dialog");
      if (dialog) dialog.close();
    }));

  $$("dialog.modal").forEach((dialog) => {
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
  });

  /* ---------------------------------------------------------
     Tarih biçimlendirme
     --------------------------------------------------------- */
  function parseIso(iso) {
    const parts = String(iso).split("-").map(Number);
    if (parts.length !== 3 || parts.some((n) => Number.isNaN(n))) return null;
    return new Date(parts[0], parts[1] - 1, parts[2]);
  }

  function shortDate(iso) {
    const d = parseIso(iso);
    if (!d) return iso;
    const options = { day: "numeric", month: "short" };
    if (d.getFullYear() !== new Date().getFullYear()) options.year = "numeric";
    try {
      return new Intl.DateTimeFormat("tr-TR", options).format(d).replace(".", "");
    } catch (e) { return iso; }
  }

  function fullDate(iso) {
    const d = parseIso(iso);
    if (!d) return iso;
    try {
      return new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "long", year: "numeric" }).format(d);
    } catch (e) { return iso; }
  }

  function decorateDates() {
    $$("time[data-due]").forEach((el) => {
      const iso = el.dataset.due;
      if (!iso) return;
      const item = el.closest("[data-status]");
      const done = item && item.dataset.status === "Tamamlandı";
      const label = el.querySelector(".due-label");
      if (label) label.textContent = shortDate(iso);
      else el.textContent = shortDate(iso);
      el.title = fullDate(iso);
      el.classList.toggle("is-overdue", !done && iso < todayIso);
      el.classList.toggle("is-today", !done && iso === todayIso);
    });
  }

  /* ---------------------------------------------------------
     Liste özeti · odak · Kanban sayaçları
     --------------------------------------------------------- */
  const hasFilters = ["q", "status", "priority", "project", "assignee", "overdue"]
    .some((key) => urlParams.get(key));

  function updateSummary() {
    const summary = $("#task-summary");
    if (!summary || !$("#view-liste")) return;

    const rows = $$("#view-liste .task-row");
    const visible = rows.filter((row) => !row.hidden);
    const total = visible.length;
    const done = visible.filter((row) => row.dataset.status === "Tamamlandı").length;
    const overdue = visible.filter((row) =>
      row.dataset.status !== "Tamamlandı" && row.dataset.due && row.dataset.due < todayIso).length;
    const pct = total ? Math.round((done * 100) / total) : 0;

    summary.innerHTML =
      `<span class="summary-item">${total} görev</span>` +
      '<span class="dot-sep" aria-hidden="true">·</span>' +
      `<span class="summary-item ${overdue ? "is-danger" : "is-muted"}">${overdue} gecikmiş</span>` +
      '<span class="dot-sep" aria-hidden="true">·</span>' +
      `<span class="summary-item">%${pct} tamamlandı</span>` +
      (hasFilters ? '<span class="summary-item is-muted">· filtrelenmiş</span>' : "");
  }

  function matchesFocusItem(el) {
    if (!focus) return true;
    if (focus === "mine") return String(el.dataset.assignee || "") === userId;
    if (focus === "today") {
      const due = el.dataset.due;
      if (!due) return false;
      if (el.dataset.status === "Tamamlandı") return false;
      return due <= todayIso;
    }
    return true;
  }

  function applyFocus() {
    if (!focus) return;
    $$("#view-liste .task-row").forEach((row) => { row.hidden = !matchesFocusItem(row); });
    $$(".kanban-card").forEach((card) => { card.hidden = !matchesFocusItem(card); });

    updateKanbanCounts();
    updateSummary();

    const allRows = $$("#view-liste .task-row");
    const visible = allRows.filter((row) => !row.hidden);
    const emptyInfo = $("#focus-empty");
    if (emptyInfo) emptyInfo.hidden = !(allRows.length && !visible.length);

    const count = $("#focus-count");
    if (count) count.textContent = `${visible.length} görev`;

    renderCalendar();
  }

  function updateKanbanCounts() {
    STATUS_LIST.forEach((status) => {
      const col = doc.querySelector(`.kanban-col[data-kanban-status="${cssEscape(status)}"]`);
      if (!col) return;
      const n = col.querySelectorAll(".kanban-card:not([hidden])").length;
      const badge = col.querySelector("[data-kanban-count]");
      if (badge) badge.textContent = n;
      const empty = col.querySelector("[data-kanban-empty]");
      if (empty) empty.hidden = n > 0;
    });
  }

  /* ---------------------------------------------------------
     Durum değiştirme (sunucuya JSON ile gönderir)
     --------------------------------------------------------- */
  const pendingStatus = new Set();

  function statusClass(status) {
    if (status === "Tamamlandı") return "done";
    if (status === "Devam Ediyor") return "doing";
    return "todo";
  }

  function moveKanbanCard(card, newStatus) {
    const col = doc.querySelector(`.kanban-col[data-kanban-status="${cssEscape(newStatus)}"]`);
    if (!col) return;
    const bodyEl = col.querySelector("[data-kanban-body]");
    if (!bodyEl) return;
    const empty = bodyEl.querySelector("[data-kanban-empty]");
    bodyEl.insertBefore(card, empty || null);
  }

  function updateTaskUI(taskId, newStatus) {
    const id = String(taskId);
    const selector = `.task-row[data-task-id="${cssEscape(id)}"], .kanban-card[data-task-id="${cssEscape(id)}"]`;
    const cls = statusClass(newStatus);

    $$(selector).forEach((el) => {
      const oldStatus = el.dataset.status;
      el.dataset.status = newStatus;
      if (newStatus === "Tamamlandı") el.dataset.overdue = "0";
      else if (el.dataset.due && el.dataset.due < todayIso) el.dataset.overdue = "1";

      el.classList.toggle("is-done", newStatus === "Tamamlandı");
      el.classList.toggle("is-overdue",
        newStatus !== "Tamamlandı" && !!el.dataset.due && el.dataset.due < todayIso);

      $$(".status-btn", el).forEach((btn) => {
        btn.classList.remove("status-btn--todo", "status-btn--doing", "status-btn--done");
        btn.classList.add(`status-btn--${cls}`);
        btn.setAttribute("aria-label", `Durum: ${newStatus}. Değiştirmek için tıklayın.`);
        btn.title = newStatus;
      });

      $$("[data-set-status]", el).forEach((btn) =>
        btn.classList.toggle("is-active", btn.dataset.setStatus === newStatus));

      if (el.classList.contains("kanban-card") && oldStatus !== newStatus) {
        moveKanbanCard(el, newStatus);
      }
    });

    decorateDates();
    updateKanbanCounts();

    if (focus) applyFocus();
    else {
      updateSummary();
      renderCalendar();
    }
  }

  async function setStatus(taskId, newStatus) {
    const id = String(taskId);
    if (pendingStatus.has(id)) return;
    pendingStatus.add(id);

    try {
      const response = await fetch(`/tasks/${encodeURIComponent(id)}/move`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Accept": "application/json" },
        body: JSON.stringify({ status: newStatus }),
      });
      if (!response.ok) throw new Error("HTTP " + response.status);
      const data = await response.json();
      if (!data.ok) throw new Error("Sunucu reddetti");

      updateTaskUI(id, newStatus);
      toast(`Durum güncellendi: ${newStatus}`, "success", 2600);

      if (drawerTaskId && drawerTaskId === id) refreshDrawer();
    } catch (error) {
      toast("Durum değiştirilemedi. Lütfen tekrar deneyin.", "error");
    } finally {
      pendingStatus.delete(id);
    }
  }

  // Durum dairesine tıklama: tamamla / yeniden aç
  doc.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-status-toggle]");
    if (!btn) return;
    const item = btn.closest("[data-task-id]");
    if (!item) return;
    const next = item.dataset.status === "Tamamlandı" ? "Yapılacak" : "Tamamlandı";
    setStatus(item.dataset.taskId, next);
  });

  // Satır menüsünden durum seçimi
  doc.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-set-status]");
    if (!btn) return;
    const item = btn.closest("[data-task-id]");
    if (!item) return;
    setStatus(item.dataset.taskId, btn.dataset.setStatus);
    closeMenus();
  });

  // Satıra boş alana tıklayınca yan panel
  doc.addEventListener("click", (event) => {
    if (event.target.closest("a, button, form, input, select, textarea, label, .menu")) return;
    const row = event.target.closest(".task-row");
    if (row) openDrawer(row.dataset.taskId);
  });

  /* ---------------------------------------------------------
     Görev silme + 5 saniyelik "Geri al"
     Satır hemen gizlenir; süre dolunca sunucuya silme isteği gider.
     --------------------------------------------------------- */
  const pendingDeletes = new Map();

  function refreshAfterRemoval() {
    if (focus) applyFocus();
    else {
      updateKanbanCounts();
      updateSummary();
      renderCalendar();
    }
  }

  function deleteWithUndo(taskId, title) {
    const id = String(taskId);
    if (pendingDeletes.has(id)) return;

    const els = $$(`.task-row[data-task-id="${cssEscape(id)}"], .kanban-card[data-task-id="${cssEscape(id)}"]`);
    els.forEach((el) => el.classList.add("is-pending-delete"));

    let saved = null;
    if (Array.isArray(window.__boardTasks)) {
      saved = window.__boardTasks.find((task) => String(task.id) === id) || null;
      window.__boardTasks = window.__boardTasks.filter((task) => String(task.id) !== id);
    }
    refreshAfterRemoval();

    const entry = { timer: null, commit: null };

    function restore() {
      els.forEach((el) => el.classList.remove("is-pending-delete"));
      if (saved && Array.isArray(window.__boardTasks)) window.__boardTasks.push(saved);
      refreshAfterRemoval();
    }

    entry.commit = async function commit() {
      clearTimeout(entry.timer);
      pendingDeletes.delete(id);
      try {
        const response = await fetch(`/tasks/${encodeURIComponent(id)}/delete`, {
          method: "POST",
          headers: { "X-Requested-With": "fetch" },
          keepalive: true,
        });
        if (!response.ok) throw new Error("HTTP " + response.status);
        els.forEach((el) => el.remove());
      } catch (error) {
        restore();
        toast("Görev silinemedi. Lütfen tekrar deneyin.", "error");
      }
    };

    entry.timer = setTimeout(entry.commit, 5000);
    pendingDeletes.set(id, entry);

    toast(`"${title}" silindi.`, "success", 5000, {
      label: "Geri al",
      onClick: () => {
        clearTimeout(entry.timer);
        pendingDeletes.delete(id);
        restore();
        toast("Silme geri alındı.", "info", 2200);
      },
    });
  }

  // Sayfadan ayrılırken bekleyen silmeleri bırakma
  window.addEventListener("pagehide", () => {
    pendingDeletes.forEach((entry) => entry.commit());
  });

  /* ---------------------------------------------------------
     Kanban sürükle-bırak
     --------------------------------------------------------- */
  $$(".kanban-card").forEach((card) => {
    card.addEventListener("dragstart", (event) => {
      card.classList.add("dragging");
      event.dataTransfer.setData("text/plain", card.dataset.taskId);
      event.dataTransfer.effectAllowed = "move";
    });
    card.addEventListener("dragend", () => card.classList.remove("dragging"));

    $$("[data-move]", card).forEach((btn) => {
      btn.addEventListener("click", (event) => {
        event.stopPropagation();
        const col = card.closest(".kanban-col");
        if (!col) return;
        const index = STATUS_LIST.indexOf(col.dataset.kanbanStatus);
        const target = STATUS_LIST[index + (btn.dataset.move === "next" ? 1 : -1)];
        if (target) setStatus(card.dataset.taskId, target);
      });
    });
  });

  $$(".kanban-col").forEach((col) => {
    col.addEventListener("dragover", (event) => {
      event.preventDefault();
      col.classList.add("drag-over");
    });
    col.addEventListener("dragleave", () => col.classList.remove("drag-over"));
    col.addEventListener("drop", (event) => {
      event.preventDefault();
      col.classList.remove("drag-over");
      const id = event.dataTransfer.getData("text/plain");
      if (!id) return;
      const card = doc.querySelector(`.kanban-card[data-task-id="${cssEscape(id)}"]`);
      if (card && card.dataset.status === col.dataset.kanbanStatus) return;
      setStatus(id, col.dataset.kanbanStatus);
    });
  });

  /* ---------------------------------------------------------
     Kanban sütunu içi hızlı görev ekleme
     --------------------------------------------------------- */
  doc.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-kanban-add]");
    if (!btn) return;
    event.preventDefault();
    const col = btn.closest(".kanban-col");
    if (!col) return;
    const form = col.querySelector(".kanban-addform");
    if (!form) return;
    form.hidden = false;
    const input = form.querySelector('input[name="title"]');
    if (input) input.focus();
  });

  doc.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const form = event.target.closest && event.target.closest(".kanban-addform");
    if (!form) return;
    form.hidden = true;
    const input = form.querySelector('input[name="title"]');
    if (input) input.value = "";
    event.target.blur();
  });

  doc.addEventListener("submit", async (event) => {
    const form = event.target.closest(".kanban-addform");
    if (!form) return;
    event.preventDefault();
    event.stopPropagation();

    const input = form.querySelector('input[name="title"]');
    if (!input || !input.value.trim()) { if (input) input.focus(); return; }

    const submitBtn = form.querySelector('button[type="submit"]');
    if (submitBtn) submitBtn.disabled = true;

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { "X-Requested-With": "fetch" },
      });
      if (!response.ok) throw new Error("HTTP " + response.status);
      // Kanban görünümünde kalarak güncel veriyi yükle
      location.reload();
    } catch (error) {
      toast("Görev eklenemedi. Lütfen tekrar deneyin.", "error");
      if (submitBtn) submitBtn.disabled = false;
    }
  });

  /* ---------------------------------------------------------
     Görünüm sekmeleri (Liste / Kanban / Takvim)
     --------------------------------------------------------- */
  const views = $$(".view");
  const tabs = $$("[data-view-tab]");
  const requestedView = urlParams.get("view");
  let currentView = ["liste", "kanban", "takvim"].includes(requestedView) ? requestedView : "liste";

  function setView(view, updateUrl) {
    currentView = view;
    views.forEach((v) => { v.hidden = v.dataset.view !== view; });
    tabs.forEach((tab) => {
      const active = tab.dataset.viewTab === view;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", active ? "true" : "false");
    });
    $$('input[name="view"]').forEach((input) => { input.value = view; });
    if (view === "takvim") renderCalendar();

    if (updateUrl !== false) {
      const url = new URL(location.href);
      url.searchParams.set("view", view);
      history.replaceState(null, "", url);
    }
    // Görev eklendikten sonra aynı görünüme dönülsün
    $$('input[name="next"]').forEach((input) => {
      const u = new URL(location.href);
      u.searchParams.delete("task");
      input.value = u.pathname + u.search;
    });
  }

  tabs.forEach((tab) => {
    tab.addEventListener("click", (event) => {
      event.preventDefault();
      setView(tab.dataset.viewTab);
    });
  });

  /* ---------------------------------------------------------
     Takvim görünümü
     --------------------------------------------------------- */
  const calendarEl = $("#calendar");
  const calMonth = new Date();
  calMonth.setDate(1);

  function monthLabel(year, month) {
    return `${MONTHS[month]} ${year}`;
  }

  function focusMatchesTask(task) {
    if (!focus) return true;
    if (focus === "mine") return String(task.assigned_to || "") === userId;
    if (focus === "today") {
      if (!task.due_date || task.status === "Tamamlandı") return false;
      return task.due_date <= todayIso;
    }
    return true;
  }

  function renderCalendar() {
    if (!calendarEl) return;

    const tasks = (Array.isArray(window.__boardTasks) ? window.__boardTasks : [])
      .filter(focusMatchesTask);

    const year = calMonth.getFullYear();
    const month = calMonth.getMonth();
    const first = new Date(year, month, 1);
    const offset = (first.getDay() + 6) % 7; // Pazartesi ilk gün
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const cells = Math.ceil((offset + daysInMonth) / 7) * 7;

    const byDay = {};
    const undated = [];
    tasks.forEach((task) => {
      if (!task.due_date) { undated.push(task); return; }
      if (!byDay[task.due_date]) byDay[task.due_date] = [];
      byDay[task.due_date].push(task);
    });

    let html = '<div class="cal-toolbar">' +
      `<span class="cal-title">${escapeHtml(monthLabel(year, month))}</span>` +
      '<div class="cal-nav">' +
      `<button type="button" class="icon-btn" data-cal-nav="prev" aria-label="Önceki ay">${ICONS.chevronLeft14}</button>` +
      '<button type="button" class="btn btn-ghost btn-sm" data-cal-nav="today">Bugün</button>' +
      `<button type="button" class="icon-btn" data-cal-nav="next" aria-label="Sonraki ay">${ICONS.chevronRight14}</button>` +
      '</div></div>';

    if (!tasks.length) {
      html += '<div class="cal-empty">Bu görünümde görev yok.</div>';
      calendarEl.innerHTML = html;
      return;
    }

    html += '<div class="cal-grid">';
    ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"].forEach((d) => {
      html += `<div class="cal-dow">${d}</div>`;
    });

    for (let i = 0; i < cells; i++) {
      const dayNumber = i - offset + 1;
      const inMonth = dayNumber >= 1 && dayNumber <= daysInMonth;
      const date = new Date(year, month, dayNumber);
      const iso = localISO(date);
      const isToday = iso === todayIso;
      const dayTasks = inMonth ? (byDay[iso] || []) : [];
      const label = inMonth ? dayNumber : date.getDate();

      html += `<div class="cal-day${inMonth ? "" : " is-out"}${isToday ? " is-today" : ""}">`;
      html += `<span class="cal-daynum">${label}</span>`;

      if (inMonth) {
        dayTasks.slice(0, 3).forEach((task) => {
          const cls = statusClass(task.status);
          const overdue = task.status !== "Tamamlandı" && task.due_date < todayIso;
          html += `<button type="button" class="cal-task${task.status === "Tamamlandı" ? " is-done" : ""}${overdue ? " is-overdue" : ""}" data-task-open="${task.id}" title="${escapeHtml(task.title)}">` +
            `<span class="cal-task-dot cal-task-dot--${cls}"></span>` +
            `<span class="cal-task-title">${escapeHtml(task.title)}</span></button>`;
        });
        if (dayTasks.length > 3) {
          html += `<span class="cal-more">+${dayTasks.length - 3}</span>`;
        }
      }
      html += "</div>";
    }
    html += "</div>";

    if (undated.length) {
      html += '<div class="cal-unscheduled">' +
        `<span class="cal-unscheduled-title">Tarihsiz · ${undated.length}</span>` +
        '<div class="cal-unscheduled-list">' +
        undated.map((task) =>
          `<button type="button" class="cal-chip" data-task-open="${task.id}" title="${escapeHtml(task.title)}">` +
          `<span class="cal-task-dot cal-task-dot--${statusClass(task.status)}"></span>` +
          `<span>${escapeHtml(task.title)}</span></button>`).join("") +
        "</div></div>";
    }

    calendarEl.innerHTML = html;
  }

  if (calendarEl) {
    calendarEl.addEventListener("click", (event) => {
      const nav = event.target.closest("[data-cal-nav]");
      if (!nav) return;
      const action = nav.dataset.calNav;
      if (action === "prev") calMonth.setMonth(calMonth.getMonth() - 1);
      else if (action === "next") calMonth.setMonth(calMonth.getMonth() + 1);
      else {
        const now = new Date();
        calMonth.setFullYear(now.getFullYear(), now.getMonth(), 1);
      }
      renderCalendar();
    });
  }

  if (views.length) setView(currentView, false);

  /* ---------------------------------------------------------
     Hızlı ekleme
     --------------------------------------------------------- */
  function focusQuickAdd() {
    const input = $("#quick-add-input");
    if (!input) return;
    const form = $("#quick-add");
    if (form && typeof form.scrollIntoView === "function") {
      form.scrollIntoView({ block: "center", behavior: "smooth" });
    }
    input.focus({ preventScroll: true });
    input.select();
  }

  if (urlParams.get("new") === "1" || location.hash === "#quick-add") {
    setTimeout(focusQuickAdd, 90);
  }

  // Görev eklendikten sonra odak aynı satırda kalsın (arka arkaya görev yazmak için)
  const quickForm = $("#quick-add");
  if (quickForm && quickForm.tagName === "FORM") {
    quickForm.addEventListener("submit", () => {
      try { sessionStorage.setItem("gorevTakip.qaFocus", "1"); } catch (e) { /* yok say */ }
    });
    let wantsFocus = false;
    try {
      wantsFocus = sessionStorage.getItem("gorevTakip.qaFocus") === "1";
      sessionStorage.removeItem("gorevTakip.qaFocus");
    } catch (e) { /* yok say */ }
    if (wantsFocus) {
      const input = $("#quick-add-input");
      if (input) setTimeout(() => input.focus({ preventScroll: true }), 60);
    }
  }

  /* ---------------------------------------------------------
     Sağ yan panel (görev detayı)
     --------------------------------------------------------- */
  const drawerRoot = $("#drawer-root");
  const drawerBody = $("#drawer-body");
  let drawerTaskId = null;
  let drawerCloseTimer = null;
  let lastFocusElement = null;

  // Adres çubuğuna ?task=ID yazılır; bağlantı paylaşılınca panel açık gelir
  function setTaskParam(id) {
    try {
      const url = new URL(location.href);
      if (id) url.searchParams.set("task", id);
      else url.searchParams.delete("task");
      history.replaceState(null, "", url);
    } catch (e) { /* yok say */ }
  }

  function openDrawer(taskId) {
    if (!drawerRoot || !drawerBody || taskId == null) return;
    clearTimeout(drawerCloseTimer);

    drawerTaskId = String(taskId);
    lastFocusElement = doc.activeElement;
    drawerRoot.hidden = false;
    body.classList.add("drawer-open");
    requestAnimationFrame(() => drawerRoot.classList.add("is-open"));

    drawerBody.innerHTML = '<div class="drawer-loading"><span class="spinner"></span> Yükleniyor…</div>';
    setTaskParam(drawerTaskId);
    const closeBtn = drawerRoot.querySelector(".drawer-bar .icon-btn");
    if (closeBtn) closeBtn.focus({ preventScroll: true });

    loadDrawer(taskId);
  }

  async function loadDrawer(taskId) {
    try {
      const response = await fetch(`/tasks/${encodeURIComponent(taskId)}`, {
        headers: { "X-Requested-With": "fetch" },
      });
      if (!response.ok) throw new Error("HTTP " + response.status);
      const html = await response.text();
      const parsed = new DOMParser().parseFromString(html, "text/html");
      const content = parsed.querySelector("#task-detail-root");
      if (!content) throw new Error("İçerik bulunamadı");
      content.removeAttribute("id");
      drawerBody.innerHTML = content.outerHTML;
      drawerBody.scrollTop = 0;
    } catch (error) {
      drawerBody.innerHTML = '<div class="view-empty">Görev yüklenemedi veya erişim yetkiniz yok.</div>';
    }
  }

  function refreshDrawer() {
    if (drawerTaskId) loadDrawer(drawerTaskId);
  }

  function closeDrawer() {
    if (!drawerRoot || drawerRoot.hidden) return;
    drawerRoot.classList.remove("is-open");
    body.classList.remove("drawer-open");
    setTaskParam(null);

    clearTimeout(drawerCloseTimer);
    drawerCloseTimer = setTimeout(() => {
      drawerRoot.hidden = true;
      drawerBody.innerHTML = "";
      drawerTaskId = null;
      if (lastFocusElement && typeof lastFocusElement.focus === "function") {
        lastFocusElement.focus({ preventScroll: true });
      }
    }, 200);
  }

  // Bağlantı ve takvim çipleri
  doc.addEventListener("click", (event) => {
    const link = event.target.closest("[data-drawer]");
    if (link) {
      if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      openDrawer(link.dataset.drawer);
      return;
    }
    const chip = event.target.closest("[data-task-open]");
    if (chip) {
      event.preventDefault();
      openDrawer(chip.dataset.taskOpen);
    }
  });

  $$("[data-drawer-close]").forEach((btn) => btn.addEventListener("click", closeDrawer));

  function removeTaskFromPage(taskId) {
    const id = String(taskId);
    $$(`.task-row[data-task-id="${cssEscape(id)}"]`).forEach((row) => row.remove());
    $$(`.kanban-card[data-task-id="${cssEscape(id)}"]`).forEach((card) => card.remove());

    if (Array.isArray(window.__boardTasks)) {
      window.__boardTasks = window.__boardTasks.filter((task) => String(task.id) !== id);
    }

    if (focus) applyFocus();
    else {
      updateKanbanCounts();
      updateSummary();
      renderCalendar();
    }
  }

  if (drawerBody) {
    drawerBody.addEventListener("submit", async (event) => {
      const form = event.target.closest("form[data-drawer-form]");
      if (!form) return;

      event.preventDefault();
      event.stopPropagation(); // genel onay dinleyicisi tekrar sormasın

      const kind = form.dataset.formKind;
      const btn = form.querySelector("button[type=submit], button:not([type])");
      if (btn) btn.disabled = true;

      try {
        if (kind === "delete") {
          const id = drawerTaskId;
          const titleEl = drawerBody.querySelector(".task-detail-title");
          const title = titleEl ? titleEl.textContent.trim() : "Görev";
          closeDrawer();
          deleteWithUndo(id, title);
          return;
        }

        if (kind === "toggle") {
          const current = form.dataset.currentStatus || "Yapılacak";
          const next = current === "Tamamlandı" ? "Yapılacak" : "Tamamlandı";
          await setStatus(drawerTaskId, next);
          if (btn) btn.disabled = false;
          return;
        }

        if (kind === "comment") {
          const response = await fetch(form.action, {
            method: "POST",
            body: new FormData(form),
            headers: { "X-Requested-With": "fetch" },
          });
          const html = await response.text();
          const parsed = new DOMParser().parseFromString(html, "text/html");
          const content = parsed.querySelector("#task-detail-root");
          if (content) {
            content.removeAttribute("id");
            drawerBody.innerHTML = content.outerHTML;
            const comments = drawerBody.querySelector("#yorumlar");
            if (comments) comments.scrollIntoView({ block: "start" });
          }
          toast("Yorum eklendi.", "success");
          return;
        }
      } catch (error) {
        toast("İşlem tamamlanamadı. Lütfen tekrar deneyin.", "error");
        if (btn) btn.disabled = false;
      }
    });
  }

  /* ---------------------------------------------------------
     Klavye kısayolları
     C yeni görev · / ara · 1/2/3 görünüm · G+B/T/P/H gezinme · ? yardım
     --------------------------------------------------------- */
  let gPending = false;
  let gTimer = null;

  doc.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeMenus();
      if (drawerRoot && !drawerRoot.hidden) closeDrawer();
      if (sidebar && sidebar.classList.contains("is-open")) closeSidebar();
      const openDlg = doc.querySelector("dialog[open]");
      if (openDlg) openDlg.close();
      if (event.target instanceof Element &&
          event.target.matches("input, textarea, select")) {
        event.target.blur();
      }
      return;
    }

    const target = event.target;
    const typing = target instanceof Element &&
      (target.matches("input, textarea, select") || target.isContentEditable);
    if (typing || event.ctrlKey || event.metaKey || event.altKey) return;
    if (doc.querySelector("dialog[open]")) return;

    // G ile başlayan iki tuşlu gezinme
    if (gPending) {
      gPending = false;
      clearTimeout(gTimer);
      const destinations = {
        b: "/my-tasks",
        t: "/my-tasks?f=today",
        h: "/",
        p: baseTeamId ? `/teams/${baseTeamId}/panel` : null,
        a: baseTeamId ? `/teams/${baseTeamId}/activity` : null,
      };
      const dest = destinations[event.key.toLowerCase()];
      if (dest) {
        event.preventDefault();
        location.href = dest;
      }
      return;
    }

    const key = event.key;
    if (key === "/") {
      const search = $(".search input");
      if (search) {
        event.preventDefault();
        search.focus();
        search.select();
      }
    } else if (key === "c" || key === "C") {
      const input = $("#quick-add-input");
      if (input) {
        event.preventDefault();
        focusQuickAdd();
      } else {
        const newBtn = $("[data-new-task]");
        if (newBtn) {
          event.preventDefault();
          newBtn.click();
        }
      }
    } else if (key === "?") {
      event.preventDefault();
      openDialog("shortcuts");
    } else if (key === "1" || key === "2" || key === "3") {
      const view = ["liste", "kanban", "takvim"][Number(key) - 1];
      if (views.length && $(`[data-view-tab="${view}"]`)) {
        event.preventDefault();
        setView(view);
      }
    } else if (key === "g" || key === "G") {
      gPending = true;
      clearTimeout(gTimer);
      gTimer = setTimeout(() => { gPending = false; }, 1200);
    }
  });

  /* ---------------------------------------------------------
     Filtre seçimleri anında uygulanır
     --------------------------------------------------------- */
  $$("[data-autosubmit]").forEach((field) => {
    field.addEventListener("change", () => {
      const form = field.closest("form");
      if (!form) return;
      if (typeof form.requestSubmit === "function") form.requestSubmit();
      else form.submit();
    });
  });

  /* ---------------------------------------------------------
     İlk durum
     --------------------------------------------------------- */
  decorateDates();
  updateKanbanCounts();

  if (focus) applyFocus();
  else updateSummary();

  // ?task=ID ile gelindiyse görev panelini aç
  const deepTask = urlParams.get("task");
  if (deepTask && /^\d+$/.test(deepTask)) openDrawer(deepTask);
})();
