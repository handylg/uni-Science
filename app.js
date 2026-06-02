/* 科技信息聚合平台 - 纯静态前端 */
(function () {
  "use strict";

  var state = {
    allArticles: [],
    filteredArticles: [],
    page: 1,
    perPage: 20,
    pages: 0,
    sourceId: "",
    category: "",
    keyword: "",
    sources: [],
  };

  var $ = function (s) { return document.querySelector(s); };
  var $$ = function (s) { return document.querySelectorAll(s); };

  function esc(s) {
    if (!s) return "";
    var d = document.createElement("div");
    d.textContent = s;
    return d.innerHTML;
  }

  function toast(msg, type) {
    var el = $("#toast");
    el.textContent = msg;
    el.className = "toast " + type + " show";
    clearTimeout(el._t);
    el._t = setTimeout(function () { el.classList.remove("show"); }, 2500);
  }

  // 加载 data.json
  function loadData() {
    var xhr = new XMLHttpRequest();
    xhr.open("GET", "data.json", true);
    xhr.onload = function () {
      if (xhr.status === 200) {
        state.allArticles = JSON.parse(xhr.responseText);
        buildSourceFilter();
        applyFilter();
        var now = new Date();
        $("#update-time").textContent =
          now.getFullYear() + "-" +
          String(now.getMonth() + 1).padStart(2, "0") + "-" +
          String(now.getDate()).padStart(2, "0") + " " +
          String(now.getHours()).padStart(2, "0") + ":" +
          String(now.getMinutes()).padStart(2, "0");
      } else {
        $("#article-list").innerHTML =
          '<div class="empty"><h3>数据加载失败</h3><p>请确认 data.json 文件存在</p></div>';
      }
    };
    xhr.onerror = function () {
      $("#article-list").innerHTML =
        '<div class="empty"><h3>数据加载失败</h3><p>请确认 data.json 文件存在</p></div>';
    };
    xhr.send();
  }

  // 构建来源下拉
  function buildSourceFilter() {
    var seen = {};
    state.sources = [];
    state.allArticles.forEach(function (a) {
      if (!seen[a.source_id]) {
        seen[a.source_id] = true;
        state.sources.push({ id: a.source_id, name: a.source_name });
      }
    });
    var sel = $("#filter-source");
    sel.innerHTML = '<option value="">全部来源</option>';
    state.sources.forEach(function (s) {
      sel.innerHTML += '<option value="' + esc(s.id) + '">' + esc(s.name) + '</option>';
    });
  }

  // 筛选
  function applyFilter() {
    var filtered = state.allArticles;
    if (state.sourceId) {
      filtered = filtered.filter(function (a) { return a.source_id === state.sourceId; });
    }
    if (state.category) {
      filtered = filtered.filter(function (a) { return a.category === state.category; });
    }
    if (state.keyword) {
      var kw = state.keyword.toLowerCase();
      filtered = filtered.filter(function (a) {
        return (a.title && a.title.toLowerCase().indexOf(kw) >= 0) ||
               (a.source_name && a.source_name.toLowerCase().indexOf(kw) >= 0);
      });
    }
    state.filteredArticles = filtered;
    state.page = 1;
    render();
  }

  function render() {
    state.pages = Math.ceil(state.filteredArticles.length / state.perPage) || 1;
    var start = (state.page - 1) * state.perPage;
    var pageArticles = state.filteredArticles.slice(start, start + state.perPage);

    $("#stat-total").textContent = state.filteredArticles.length;

    // 来源统计
    var srcNames = {};
    state.filteredArticles.forEach(function (a) {
      srcNames[a.source_name] = true;
    });
    $("#stat-sources").textContent =
      "数据来源: " + Object.keys(srcNames).join("、");

    var list = $("#article-list");
    if (pageArticles.length === 0) {
      list.innerHTML = '<div class="empty"><h3>暂无数据</h3><p>请调整筛选条件后重试</p></div>';
    } else {
      list.innerHTML = pageArticles.map(function (a) {
        return '<a class="article-card" href="' + esc(a.url) + '" target="_blank" rel="noopener">' +
          '<div class="article-title">' + esc(a.title) + '</div>' +
          '<div class="article-meta">' +
          '<span class="source">' + esc(a.source_name) + '</span>' +
          '<span class="category">' + esc(a.type_name) + '</span>' +
          '<span class="date">' + esc(a.publish_date) + '</span>' +
          '</div></a>';
      }).join("");
    }
    renderPagination();
  }

  function renderPagination() {
    var p = $("#pagination");
    if (state.pages <= 1) { p.innerHTML = ""; return; }
    var html = "";
    html += '<button ' + (state.page <= 1 ? "disabled" : "") +
      ' data-page="' + (state.page - 1) + '">上一页</button>';
    for (var i = 1; i <= state.pages; i++) {
      html += '<button class="' + (i === state.page ? "active" : "") +
        '" data-page="' + i + '">' + i + '</button>';
    }
    html += '<button ' + (state.page >= state.pages ? "disabled" : "") +
      ' data-page="' + (state.page + 1) + '">下一页</button>';
    p.innerHTML = html;
  }

  // 导出 CSV
  function exportCSV() {
    var rows = [["标题", "来源", "类别", "发布日期", "链接"]];
    state.filteredArticles.forEach(function (a) {
      rows.push([a.title, a.source_name, a.type_name, a.publish_date, a.url]);
    });
    var csv = rows.map(function (r) {
      return r.map(function (c) { return '"' + (c || "").replace(/"/g, '""') + '"'; }).join(",");
    }).join("\n");
    var bom = "\uFEFF";
    downloadFile(bom + csv, "articles.csv", "text/csv;charset=utf-8");
    toast("CSV 导出成功", "success");
  }

  // 导出 JSON
  function exportJSON() {
    var json = JSON.stringify(state.filteredArticles, null, 2);
    downloadFile(json, "articles.json", "application/json");
    toast("JSON 导出成功", "success");
  }

  function downloadFile(content, filename, mime) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  // 事件绑定
  document.addEventListener("click", function (e) {
    var btn = e.target.closest(".pagination button[data-page]");
    if (btn) {
      if (btn.disabled) return;
      state.page = parseInt(btn.dataset.page);
      render();
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    var expBtn = e.target.closest(".btn-export");
    if (expBtn) {
      var fmt = expBtn.dataset.fmt;
      if (fmt === "csv") exportCSV();
      else if (fmt === "json") exportJSON();
      return;
    }
  });

  $("#btn-filter").addEventListener("click", function () {
    state.sourceId = $("#filter-source").value;
    state.category = $("#filter-category").value;
    state.keyword = $("#filter-keyword").value.trim();
    applyFilter();
  });

  $("#btn-clear").addEventListener("click", function () {
    $("#filter-source").value = "";
    $("#filter-category").value = "";
    $("#filter-keyword").value = "";
    state.sourceId = "";
    state.category = "";
    state.keyword = "";
    applyFilter();
  });

  $("#filter-keyword").addEventListener("keydown", function (e) {
    if (e.key === "Enter") {
      state.sourceId = $("#filter-source").value;
      state.category = $("#filter-category").value;
      state.keyword = this.value.trim();
      applyFilter();
    }
  });

  // 启动
  loadData();
})();
