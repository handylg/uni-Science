/* 科技信息聚合应用 - 前端逻辑 */
(function () {
  "use strict";

  const state = {
    page: 1,
    perPage: 20,
    total: 0,
    pages: 0,
    sourceId: "",
    category: "",
    keyword: "",
    sources: [],
  };

  // --- 工具 ---
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => document.querySelectorAll(s);

  function esc(s) {
    if (!s) return "";
    const d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  function fmtDate(s) {
    if (!s) return "";
    return s.replace("T", " ").substring(0, 19);
  }

  // --- Toast ---
  function toast(msg, type) {
    const el = $("#toast");
    el.textContent = msg;
    el.className = "toast " + type + " show";
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.remove("show"), 2500);
  }

  // --- 加载来源列表 ---
  async function loadSources() {
    try {
      const resp = await fetch("/api/sources");
      const data = await resp.json();
      state.sources = data;
      const sel = $("#filter-source");
      sel.innerHTML = '<option value="">全部来源</option>';
      data.forEach((s) => {
        sel.innerHTML +=
          '<option value="' +
          esc(s.id) +
          '">' +
          esc(s.name) +
          "</option>";
      });
    } catch (e) {
      console.error("加载来源失败", e);
    }
  }

  // --- 加载文章 ---
  async function loadArticles() {
    const list = $("#article-list");
    list.innerHTML = '<div class="loading">加载中...</div>';

    const params = new URLSearchParams({
      page: state.page,
      per_page: state.perPage,
    });
    if (state.sourceId) params.set("source_id", state.sourceId);
    if (state.category) params.set("category", state.category);
    if (state.keyword) params.set("keyword", state.keyword);

    try {
      const resp = await fetch("/api/articles?" + params.toString());
      const data = await resp.json();
      state.total = data.total;
      state.pages = data.pages;

      $("#stat-total").textContent = data.total;
      renderStats();

      if (data.articles.length === 0) {
        list.innerHTML =
          '<div class="empty"><h3>暂无数据</h3><p>请点击"手动刷新"按钮抓取最新信息</p></div>';
      } else {
        list.innerHTML = data.articles
          .map(
            (a) =>
              '<div class="article-card" onclick="window.open(\'' +
              esc(a.url) +
              "','_blank')\">" +
              '<div class="article-title">' +
              esc(a.title) +
              "</div>" +
              '<div class="article-meta">' +
              '<span class="source">' +
              esc(a.source_name) +
              "</span>" +
              '<span class="category">' +
              esc(a.type_name) +
              "</span>" +
              '<span class="date">' +
              esc(a.publish_date) +
              "</span>" +
              "</div>" +
              "</div>"
          )
          .join("");
      }
      renderPagination();
    } catch (e) {
      list.innerHTML =
        '<div class="empty"><h3>加载失败</h3><p>' +
        esc(e.message) +
        "</p></div>";
    }
  }

  // --- 统计数据 ---
  async function renderStats() {
    try {
      const resp = await fetch("/api/stats");
      const data = await resp.json();
      $("#stat-sources").textContent =
        "数据来源: " + data.by_source.map((s) => s.source_name).join("、");
    } catch (e) {
      /* ignore */
    }
  }

  // --- 分页 ---
  function renderPagination() {
    const p = $("#pagination");
    if (state.pages <= 1) {
      p.innerHTML = "";
      return;
    }
    let html = "";
    html +=
      '<button ' +
      (state.page <= 1 ? "disabled" : "") +
      ' data-page="' +
      (state.page - 1) +
      '">上一页</button>';
    for (let i = 1; i <= state.pages; i++) {
      html +=
        '<button class="' +
        (i === state.page ? "active" : "") +
        '" data-page="' +
        i +
        '">' +
        i +
        "</button>";
    }
    html +=
      '<button ' +
      (state.page >= state.pages ? "disabled" : "") +
      ' data-page="' +
      (state.page + 1) +
      '">下一页</button>';
    p.innerHTML = html;
  }

  // --- 手动刷新 ---
  async function doRefresh() {
    $("#btn-refresh").disabled = true;
    $("#btn-refresh").textContent = "刷新中...";
    toast("正在抓取数据...", "info");
    try {
      const resp = await fetch("/api/scrape");
      const data = await resp.json();
      const msg =
        "抓取完成，新增 " +
        data.total_new +
        " 条信息（共 " +
        data.sources.filter((s) => s.status === "success").length +
        "/" +
        data.sources.length +
        " 个来源成功）";
      toast(msg, "success");
      state.page = 1;
      await loadArticles();
    } catch (e) {
      toast("刷新失败: " + e.message, "error");
    }
    $("#btn-refresh").disabled = false;
    $("#btn-refresh").textContent = "手动刷新";
  }

  // --- 导出 ---
  async function doExport(fmt) {
    try {
      const resp = await fetch("/api/export/" + fmt);
      if (!resp.ok) {
        toast("导出失败", "error");
        return;
      }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const ext = fmt === "excel" ? "xlsx" : fmt;
      a.download = "articles_" + new Date().toISOString().slice(0, 10) + "." + ext;
      a.click();
      URL.revokeObjectURL(url);
      toast("导出成功", "success");
    } catch (e) {
      toast("导出失败: " + e.message, "error");
    }
  }

  // --- 获取当前间隔 ---
  async function loadInterval() {
    try {
      const resp = await fetch("/api/interval");
      const data = await resp.json();
      $("#select-interval").value = String(data.interval);
    } catch (e) {
      /* ignore */
    }
  }

  // --- 事件绑定 ---
  document.addEventListener("click", function (e) {
    // 分页
    if (e.target.closest(".pagination button[data-page]")) {
      const btn = e.target.closest(".pagination button[data-page]");
      if (btn.disabled) return;
      state.page = parseInt(btn.dataset.page);
      loadArticles();
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
    // 导出
    if (e.target.closest(".btn-export")) {
      doExport(e.target.dataset.fmt);
    }
  });

  $("#btn-refresh").addEventListener("click", doRefresh);

  $("#btn-filter").addEventListener("click", function () {
    state.sourceId = $("#filter-source").value;
    state.category = $("#filter-category").value;
    state.keyword = $("#filter-keyword").value.trim();
    state.page = 1;
    loadArticles();
  });

  $("#btn-clear").addEventListener("click", function () {
    $("#filter-source").value = "";
    $("#filter-category").value = "";
    $("#filter-keyword").value = "";
    state.sourceId = "";
    state.category = "";
    state.keyword = "";
    state.page = 1;
    loadArticles();
  });

  $("#filter-keyword").addEventListener("keydown", function (e) {
    if (e.key === "Enter") {
      state.sourceId = $("#filter-source").value;
      state.category = $("#filter-category").value;
      state.keyword = this.value.trim();
      state.page = 1;
      loadArticles();
    }
  });

  $("#select-interval").addEventListener("change", async function () {
    const minutes = parseInt(this.value);
    try {
      await fetch("/api/interval", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ interval: minutes }),
      });
      toast("刷新间隔已设为 " + minutes + " 分钟", "success");
    } catch (e) {
      toast("设置失败", "error");
    }
  });

  // --- 初始化 ---
  async function init() {
    await loadSources();
    await loadInterval();
    await loadArticles();
  }
  init();
})();