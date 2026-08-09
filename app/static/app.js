/* Dashboard + Ledger screens. Vanilla JS, no build step, no CDN
 * dependencies (the packaged app has no guaranteed internet access, so
 * everything it needs lives in app/static/). */
(function () {
  const initData = JSON.parse(document.getElementById("init-data").textContent || "{}");

  const CATEGORY_COLORS = [
    "#6b4a86",
    "#2f9e73",
    "#bb5a42",
    "#c9973e",
    "#3f7d9e",
    "#8a6ba8",
    "#5c8a4a",
  ];
  const UNCATEGORIZED_COLOR = "#9c94a3";

  function categoryColor(name) {
    if (!name || name === "Uncategorized") return UNCATEGORIZED_COLOR;
    let hash = 0;
    for (let i = 0; i < name.length; i++) {
      hash = (hash * 31 + name.charCodeAt(i)) >>> 0;
    }
    return CATEGORY_COLORS[hash % CATEGORY_COLORS.length];
  }

  function formatMoney(amount) {
    const n = Number(amount) || 0;
    const sign = n < 0 ? "-" : "";
    const abs = Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return sign + "$" + abs;
  }

  function formatDate(isoDate) {
    const d = new Date(isoDate + "T00:00:00");
    return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  // ---------------- Tabs ----------------

  const tabButtons = Array.from(document.querySelectorAll(".tab-btn"));
  const panels = {
    dashboard: document.getElementById("panel-dashboard"),
    ledger: document.getElementById("panel-ledger"),
  };

  function activateTab(name, opts) {
    opts = opts || {};
    tabButtons.forEach((btn) => btn.classList.toggle("active", btn.dataset.tab === name));
    Object.keys(panels).forEach((key) => panels[key].classList.toggle("active", key === name));
    if (!opts.skipPersist) {
      saveConfig({ last_tab: name });
    }
    if (name === "ledger" && !ledgerLoadedOnce) {
      loadLedger();
    }
  }

  tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => activateTab(btn.dataset.tab));
  });

  function saveConfig(payload) {
    fetch("/api/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }).catch(() => {
      /* best-effort - view state persistence failing silently is fine */
    });
  }

  // ---------------- Dashboard ----------------

  const periodToggle = document.getElementById("period-toggle");
  const periodLabel = document.getElementById("period-label");
  const dashboardContent = document.getElementById("dashboard-content");

  let currentPeriodType = ["week", "month", "year"].includes(initData.last_period_type)
    ? initData.last_period_type
    : "week";
  let currentDate = null; // null = today's period; otherwise an ISO date inside the desired period

  function setPeriodType(type, opts) {
    opts = opts || {};
    currentPeriodType = type;
    currentDate = null;
    Array.from(periodToggle.querySelectorAll("button")).forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.period === type);
    });
    if (!opts.skipPersist) {
      saveConfig({ last_period_type: type });
    }
    loadDashboard();
  }

  periodToggle.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => setPeriodType(btn.dataset.period));
  });

  document.getElementById("period-prev").addEventListener("click", () => {
    if (pendingNav && pendingNav.prev) {
      currentDate = pendingNav.prev;
      loadDashboard();
    }
  });
  document.getElementById("period-next").addEventListener("click", () => {
    if (pendingNav && pendingNav.next) {
      currentDate = pendingNav.next;
      loadDashboard();
    }
  });

  let pendingNav = { prev: null, next: null };

  function renderCategoryList(container, breakdown, total) {
    container.innerHTML = "";
    if (!breakdown.length) {
      container.appendChild(el("div", "empty-state", "No spending in this period yet."));
      return;
    }
    breakdown.forEach((item) => {
      const pct = total > 0 ? Math.round((item.total / total) * 100) : 0;
      const row = el("div", "category-row-wrap");

      const line = el("div", "category-row");
      const dot = el("span", "category-dot");
      dot.style.background = categoryColor(item.name);
      line.appendChild(dot);
      line.appendChild(el("span", "category-name", item.name));
      line.appendChild(el("span", "category-amount mono", formatMoney(item.total) + "  \u00b7  " + pct + "%"));
      row.appendChild(line);

      const track = el("div", "category-bar-track");
      const fill = el("div", "category-bar-fill");
      fill.style.width = pct + "%";
      fill.style.background = categoryColor(item.name);
      track.appendChild(fill);
      row.appendChild(track);

      container.appendChild(row);
    });
  }

  function renderTxnList(container, transactions) {
    container.innerHTML = "";
    if (!transactions.length) {
      container.appendChild(el("div", "empty-state", "No transactions in this period yet."));
      return;
    }
    transactions.forEach((t) => {
      const row = el("div", "txn-row");
      row.appendChild(el("div", "txn-merchant", t.merchant));
      row.appendChild(
        el("div", "txn-meta", t.category + (t.subcategory && t.subcategory !== t.category ? " \u00b7 " + t.subcategory : "") + "  \u00b7  " + t.card + "  \u00b7  " + formatDate(t.date))
      );
      row.appendChild(el("div", "txn-amount mono", formatMoney(t.amount)));
      container.appendChild(row);
    });
  }

  function loadDashboard() {
    dashboardContent.classList.add("loading-state");
    const params = new URLSearchParams({ period: currentPeriodType });
    if (currentDate) params.set("date", currentDate);

    fetch("/api/dashboard?" + params.toString())
      .then((res) => res.json().then((data) => ({ ok: res.ok, data })))
      .then(({ ok, data }) => {
        if (!ok) {
          dashboardContent.innerHTML = "";
          dashboardContent.appendChild(el("div", "empty-state", data.error || "Could not load the dashboard."));
          periodLabel.textContent = "";
          return;
        }
        renderDashboard(data);
      })
      .catch((err) => {
        dashboardContent.innerHTML = "";
        dashboardContent.appendChild(el("div", "empty-state", "Could not load the dashboard: " + err));
      });
  }

  function renderDashboard(data) {
    dashboardContent.classList.remove("loading-state");
    periodLabel.textContent = data.label;
    pendingNav = { prev: data.prev_period.date, next: data.next_period.date };

    dashboardContent.innerHTML = "";

    const grid = el("div", "grid");

    // Stat card
    const statCard = el("div", "card stat-card");
    statCard.appendChild(el("h2", null, "Total spend"));
    statCard.appendChild(el("div", "stat-total mono", formatMoney(data.total)));

    const deltaDir = data.delta > 0 ? "up" : data.delta < 0 ? "down" : "flat";
    const deltaSign = data.delta > 0 ? "+" : "";
    const deltaText =
      deltaSign + formatMoney(data.delta) + (data.delta_pct !== null ? " (" + deltaSign + data.delta_pct + "%)" : "");
    const deltaEl = el("div", "stat-delta " + deltaDir, deltaText + " vs. " + data.prev_period.label.toLowerCase());
    statCard.appendChild(deltaEl);
    statCard.appendChild(el("div", "stat-sub", data.count + " transaction" + (data.count === 1 ? "" : "s") + " this period"));

    if (data.uncategorized_count > 0) {
      const note = el("div", "uncategorized-note");
      note.textContent = data.uncategorized_count + " transaction" + (data.uncategorized_count === 1 ? "" : "s") + " uncategorized this period \u2014 ";
      const link = el("a", null, "view in ledger");
      link.href = "#";
      link.addEventListener("click", (evt) => {
        evt.preventDefault();
        activateTab("ledger");
        setLedgerCategory("Uncategorized");
      });
      note.appendChild(link);
      statCard.appendChild(note);
    }

    grid.appendChild(statCard);

    // Category breakdown card
    const catCard = el("div", "card");
    catCard.appendChild(el("h2", null, "By category"));
    const catList = el("div");
    renderCategoryList(catList, data.by_category, data.total);
    catCard.appendChild(catList);
    grid.appendChild(catCard);

    dashboardContent.appendChild(grid);

    // Recent transactions
    const recentCard = el("div", "card");
    recentCard.style.marginTop = "18px";
    recentCard.appendChild(el("h2", null, "Recent transactions"));
    const txnList = el("div", "txn-list");
    renderTxnList(txnList, data.recent_transactions);
    recentCard.appendChild(txnList);
    dashboardContent.appendChild(recentCard);
  }

  // ---------------- Ledger ----------------

  const ledgerContent = document.getElementById("ledger-content");
  const ledgerTags = document.getElementById("ledger-tags");
  const ledgerSearch = document.getElementById("ledger-search");

  let ledgerLoadedOnce = false;
  let ledgerCategory = "";
  let ledgerSearchTerm = "";
  let ledgerOffset = 0;
  let ledgerLimit = 200;
  let ledgerKnownCategories = [];
  let searchDebounce = null;

  function setLedgerCategory(category) {
    ledgerCategory = category === ledgerCategory ? "" : category;
    ledgerOffset = 0;
    renderTags();
    loadLedger();
  }

  function renderTags() {
    ledgerTags.innerHTML = "";
    const allTag = el("button", "filter-tag" + (ledgerCategory === "" ? " active" : ""), "All");
    allTag.type = "button";
    allTag.addEventListener("click", () => setLedgerCategory(""));
    ledgerTags.appendChild(allTag);

    ledgerKnownCategories.forEach((cat) => {
      const tag = el("button", "filter-tag" + (ledgerCategory === cat ? " active" : ""), cat);
      tag.type = "button";
      tag.addEventListener("click", () => setLedgerCategory(cat));
      ledgerTags.appendChild(tag);
    });
  }

  ledgerSearch.addEventListener("input", () => {
    clearTimeout(searchDebounce);
    searchDebounce = setTimeout(() => {
      ledgerSearchTerm = ledgerSearch.value.trim();
      ledgerOffset = 0;
      loadLedger();
    }, 200);
  });

  function loadLedger(append) {
    ledgerLoadedOnce = true;
    if (!append) {
      ledgerContent.classList.add("loading-state");
    }
    const params = new URLSearchParams({ limit: String(ledgerLimit), offset: String(ledgerOffset) });
    if (ledgerSearchTerm) params.set("search", ledgerSearchTerm);
    if (ledgerCategory) params.set("category", ledgerCategory);

    fetch("/api/transactions?" + params.toString())
      .then((res) => res.json().then((data) => ({ ok: res.ok, data })))
      .then(({ ok, data }) => {
        if (!ok) {
          ledgerContent.innerHTML = "";
          ledgerContent.appendChild(el("div", "empty-state", data.error || "Could not load transactions."));
          return;
        }
        ledgerKnownCategories = data.categories || [];
        renderTags();
        renderLedger(data, append);
      })
      .catch((err) => {
        ledgerContent.innerHTML = "";
        ledgerContent.appendChild(el("div", "empty-state", "Could not load transactions: " + err));
      });
  }

  function renderLedger(data, append) {
    ledgerContent.classList.remove("loading-state");

    if (!append) {
      ledgerContent.innerHTML = "";
    }

    let wrap = ledgerContent.querySelector(".ledger-table-wrap");
    let tbody = ledgerContent.querySelector("tbody");

    if (!wrap) {
      if (!data.transactions.length) {
        ledgerContent.appendChild(el("div", "empty-state", "No transactions match."));
        return;
      }
      wrap = el("div", "ledger-table-wrap");
      const table = document.createElement("table");
      table.className = "ledger-table";
      const thead = document.createElement("thead");
      thead.innerHTML =
        "<tr><th>Date</th><th>Merchant</th><th>Category</th><th>Card</th><th style=\"text-align:right\">Amount</th></tr>";
      table.appendChild(thead);
      tbody = document.createElement("tbody");
      table.appendChild(tbody);
      wrap.appendChild(table);
      ledgerContent.appendChild(wrap);
    }

    data.transactions.forEach((t) => {
      const tr = document.createElement("tr");
      const catText = t.category + (t.subcategory && t.subcategory !== t.category ? " \u00b7 " + t.subcategory : "");
      tr.innerHTML =
        "<td>" +
        formatDate(t.date) +
        "</td><td>" +
        escapeHtml(t.merchant) +
        "</td><td><span class=\"tag\">" +
        escapeHtml(catText) +
        "</span></td><td>" +
        escapeHtml(t.card) +
        "</td><td class=\"amount-cell mono\">" +
        formatMoney(t.amount) +
        "</td>";
      tbody.appendChild(tr);
    });

    let footer = ledgerContent.querySelector(".ledger-footer");
    if (!footer) {
      footer = el("div", "ledger-footer");
      ledgerContent.appendChild(footer);
    }
    footer.innerHTML = "";
    const shown = ledgerOffset + data.transactions.length;
    footer.appendChild(el("span", null, "Showing " + shown + " of " + data.total));
    if (shown < data.total) {
      const more = el("button", "btn-link", "Load more");
      more.type = "button";
      more.addEventListener("click", () => {
        ledgerOffset += ledgerLimit;
        loadLedger(true);
      });
      footer.appendChild(more);
    }
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  // ---------------- Init ----------------

  const initialTab = initData.last_tab === "ledger" ? "ledger" : "dashboard";
  activateTab(initialTab, { skipPersist: true });
  setPeriodType(currentPeriodType, { skipPersist: true });
})();
