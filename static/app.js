(function () {
  "use strict";
  var BASE = new URL(".", document.currentScript ? document.currentScript.src : location.href).href;
  var grid = document.getElementById("grid");
  if (!grid) return;
  var state = { stories: [], cat: "all", region: "all", q: "", sort: "new", shown: 12, cats: [] };
  var saved = loadSaved();

  function loadSaved() { try { return JSON.parse(localStorage.getItem("goodlight-saved") || "[]"); } catch (e) { return []; } }
  function storeSaved() { try { localStorage.setItem("goodlight-saved", JSON.stringify(saved)); } catch (e) {} }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function fmt(iso) { var d = new Date(iso); return isNaN(d) ? "" : d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }); }
  function ago(iso) {
    var d = new Date(iso), m = Math.round((Date.now() - d) / 60000);
    if (isNaN(d)) return "";
    if (m < 60) return Math.max(1, m) + " min ago";
    if (m < 48 * 60) return Math.round(m / 60) + " h ago";
    return fmt(iso);
  }
  function label(id) { var c = state.cats.find(function (x) { return x.id === id; }); return c ? c.label : id; }

  function filtered() {
    var q = state.q.trim().toLowerCase();
    var list = state.stories.filter(function (s) {
      if (state.cat !== "all" && s.category !== state.cat) return false;
      if (state.region !== "all" && s.region !== state.region) return false;
      if (state.sort === "saved" && saved.indexOf(s.id) < 0) return false;
      if (q && (s.title + " " + s.summary + " " + s.source + " " + s.region).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
    return list;
  }

  function media(s, cls) {
    if (s.image) return '<img src="' + esc(s.image) + '" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.parentNode.classList.add(\'placeholder\',\'cat-' + esc(s.category) + '\');this.remove()">';
    return '<span class="ph-label"></span>';
  }

  function card(s) {
    var page = "story/" + encodeURIComponent(s.slug) + "/";
    var isSaved = saved.indexOf(s.id) >= 0;
    var ph = s.image ? "" : " placeholder cat-" + esc(s.category);
    return '<article class="card">' +
      '<a class="thumb' + ph + '" href="' + page + '" tabindex="-1" aria-hidden="true">' + (s.image ? media(s) : '<span>' + esc(label(s.category)) + '</span>') + '</a>' +
      '<div class="card-body">' +
      '<div class="meta"><span class="pill cat-' + esc(s.category) + '">' + esc(label(s.category)) + '</span><span class="pill region">' + esc(s.region) + '</span><time datetime="' + esc(s.published) + '">' + esc(fmt(s.published)) + '</time></div>' +
      '<h3><a href="' + page + '">' + esc(s.title) + '</a></h3>' +
      '<p class="summary">' + esc(s.summary) + '</p>' +
      '<div class="card-foot"><span class="src">' + esc(s.source) + '</span><span>' +
      '<button class="icon-btn" type="button" data-save="' + esc(s.id) + '" aria-pressed="' + isSaved + '">' + (isSaved ? "★ Saved" : "☆ Save") + '</button> ' +
      '<a class="icon-btn" href="' + esc(s.url) + '" target="_blank" rel="noopener">Source ↗</a></span></div>' +
      '</div></article>';
  }

  function render() {
    var list = filtered();
    grid.innerHTML = list.slice(0, state.shown).map(card).join("");
    document.getElementById("empty").hidden = list.length > 0;
    var more = document.getElementById("more");
    more.hidden = list.length <= state.shown;
    document.getElementById("count").textContent = list.length + (list.length === 1 ? " good story" : " good stories") + (state.region !== "all" ? " from " + state.region : "");
  }

  function chips(el, items, key) {
    el.innerHTML = items.map(function (it) {
      return '<button class="chip" type="button" data-key="' + key + '" data-val="' + esc(it.id) + '" aria-pressed="' + (state[key] === it.id) + '">' + esc(it.label) + "</button>";
    }).join("");
  }

  function renderFilters() {
    var cats = [{ id: "all", label: "All good news" }].concat(state.cats.filter(function (c) { return state.stories.some(function (s) { return s.category === c.id; }); }));
    chips(document.getElementById("cats"), cats, "cat");
    var counts = {};
    state.stories.forEach(function (s) { counts[s.region] = (counts[s.region] || 0) + 1; });
    var regs = [{ id: "all", label: "🌍 Everywhere" }].concat(Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a]; }).map(function (r) { return { id: r, label: r + " · " + counts[r] }; }));
    chips(document.getElementById("regions"), regs, "region");
  }

  function hero(updated) {
    var withImg = state.stories.filter(function (s) { return s.image; });
    var s = withImg[0] || state.stories[0];
    var el = document.getElementById("hero-card");
    if (!s || !el) return;
    el.hidden = false;
    el.href = "story/" + encodeURIComponent(s.slug) + "/";
    el.innerHTML = (s.image ? '<img src="' + esc(s.image) + '" alt="" referrerpolicy="no-referrer">' : "") +
      '<span class="shade"></span><span class="hc-body"><span class="hc-kicker">Latest · ' + esc(s.region) + '</span><h2>' + esc(s.title) + '</h2><p>' + esc(s.source) + " · " + esc(ago(s.published)) + "</p></span>";
    if (updated) {
      document.getElementById("status").textContent = "Updated " + ago(updated) + " · " + state.stories.length + " stories · refreshes automatically every 2 hours";
    }
  }

  function apply(data) {
    state.stories = data.stories || [];
    state.cats = data.categories || [];
    renderFilters();
    hero(data.updated);
    render();
  }

  function load() {
    return fetch("feed.json", { cache: "no-cache" }).then(function (r) { if (!r.ok) throw new Error("feed " + r.status); return r.json(); }).then(apply).catch(function (e) {
      document.getElementById("status").textContent = "The live feed could not be loaded right now. The latest stories are listed below if JavaScript is off.";
    });
  }

  document.addEventListener("click", function (ev) {
    var chip = ev.target.closest(".chip");
    if (chip) {
      state[chip.dataset.key] = chip.dataset.val; state.shown = 12;
      document.querySelectorAll('.chip[data-key="' + chip.dataset.key + '"]').forEach(function (c) { c.setAttribute("aria-pressed", String(c === chip)); });
      render(); return;
    }
    var sb = ev.target.closest("[data-save]");
    if (sb) {
      var id = sb.dataset.save, i = saved.indexOf(id);
      if (i >= 0) saved.splice(i, 1); else saved.push(id);
      storeSaved(); render();
    }
  });
  document.getElementById("q").addEventListener("input", function (e) { state.q = e.target.value; state.shown = 12; render(); });
  document.getElementById("sort").addEventListener("change", function (e) { state.sort = e.target.value; render(); });
  document.getElementById("more").addEventListener("click", function () { state.shown += 12; render(); });
  document.getElementById("surprise").addEventListener("click", function () {
    var pool = filtered(); if (!pool.length) pool = state.stories; if (!pool.length) return;
    var s = pool[Math.floor(Math.random() * pool.length)];
    location.href = "story/" + encodeURIComponent(s.slug) + "/";
  });
  document.addEventListener("keydown", function (e) { if (e.key === "/" && document.activeElement !== document.getElementById("q")) { e.preventDefault(); document.getElementById("q").focus(); } });

  var params = new URLSearchParams(location.search);
  if (params.get("region")) state.region = params.get("region");
  if (params.get("category")) state.cat = params.get("category");
  load();
  setInterval(function () { if (!document.hidden) load(); }, 10 * 60 * 1000);
})();
