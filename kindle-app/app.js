/* BRÚJULA — Cliente Kindle Mesquite (ES5 puro, sin dependencias externas, 100% offline cache) */
(function (win, doc) {
  "use strict";

  var STORAGE_UI = "brujula_ui_v1";
  var STORAGE_CFG = "brujula_cfg_v1";
  var STORAGE_FB = "brujula_feedback_v1";
  var STORAGE_INDEX = "brujula_index_v1";
  var STORAGE_DATES = "brujula_cache_dates_v1";
  var STORAGE_ED_PREFIX = "brujula_edition_";

  var SECTION_ORDER = [
    { key: "dossier", label: "01 / EL DOSSIER DEL DÍA" },
    { key: "portada", label: "02 / LA PORTADA — LO GORDO" },
    { key: "mercados", label: "03 / MERCADOS Y PASTA" },
    { key: "radar_oculto", label: "04 / EL RADAR OCULTO Y PUNTOS CIEGOS" },
    { key: "buenas_noticias", label: "05 / BUENAS NOTICIAS — SIN HUMO" },
    { key: "nota_bizarra", label: "06 / LA NOTA BIZARRA" }
  ];

  var FONT_SIZES = ["size-sm", "size-md", "size-lg", "size-xl"];
  var svgIdCounter = 0;

  var state = {
    edition: null,
    archiveIndex: null,
    isOfflineCache: false,
    mode: "cafe", /* "prisa" | "cafe" */
    fontFamily: "serif", /* "serif" | "sans" */
    sizeIdx: 1,
    aaOpen: false,
    view: "front", /* "front" | "article" */
    stories: [],
    currentIndex: 0,
    resolvedBaseUrl: null
  };

  /* -------------------- Utilidades ES5 -------------------- */

  function byId(id) {
    return doc.getElementById(id);
  }

  function esc(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function trimStr(str) {
    return String(str || "").replace(/^\s+|\s+$/g, "");
  }

  function readLS(key, fallback) {
    try {
      var raw = win.localStorage.getItem(key);
      if (!raw) return fallback;
      return JSON.parse(raw);
    } catch (e) {
      return fallback;
    }
  }

  function writeLS(key, val) {
    try {
      win.localStorage.setItem(key, JSON.stringify(val));
      return true;
    } catch (e) {
      return false;
    }
  }

  function showStatus(msg) {
    var el = byId("status-banner");
    if (!msg) {
      el.className = "status-banner is-hidden";
      el.innerHTML = "";
      return;
    }
    el.innerHTML = esc(msg);
    el.className = "status-banner";
  }

  function setHidden(el, hidden) {
    if (!el) return;
    var cls = el.className.replace(/\bis-hidden\b/g, "");
    cls = trimStr(cls.replace(/\s+/g, " "));
    el.className = hidden ? (cls ? cls + " is-hidden" : "is-hidden") : cls;
  }

  function syncTopPadding() {
    var bar = byId("top-bar");
    var shell = byId("app-shell");
    if (bar && shell) {
      var h = bar.offsetHeight || 62;
      shell.style.paddingTop = (h + 14) + "px";
    }
  }

  function formatDateLabel(dateStr) {
    if (!dateStr) return "";
    var parts = String(dateStr).split("-");
    if (parts.length !== 3) return dateStr;
    var y = parseInt(parts[0], 10);
    var m = parseInt(parts[1], 10) - 1;
    var d = parseInt(parts[2], 10);
    var days = ["DOMINGO", "LUNES", "MARTES", "MIÉRCOLES", "JUEVES", "VIERNES", "SÁBADO"];
    var months = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"];
    var dt = new Date(y, m, d);
    if (isNaN(dt.getTime())) return dateStr;
    return days[dt.getDay()] + ", " + d + " " + months[m] + " " + y;
  }

  function pad3(n) {
    var s = String(n || 1);
    while (s.length < 3) s = "0" + s;
    return s;
  }

  function xhrGetJson(url, onOk, onErr) {
    try {
      var xhr = new win.XMLHttpRequest();
      var sep = url.indexOf("?") === -1 ? "?" : "&";
      xhr.open("GET", url + sep + "_t=" + new Date().getTime(), true);
      xhr.timeout = 9000;
      xhr.onreadystatechange = function () {
        if (xhr.readyState !== 4) return;
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            var parsed = JSON.parse(xhr.responseText);
            onOk(parsed);
          } catch (parseErr) {
            onErr("JSON inválido en " + url);
          }
        } else if (xhr.status === 0 && xhr.responseText) {
          /* Algunos entornos file:// locales devuelven status 0 con respuesta válida */
          try {
            var localParsed = JSON.parse(xhr.responseText);
            onOk(localParsed);
          } catch (e2) {
            onErr("Error leyendo archivo local " + url);
          }
        } else {
          onErr("HTTP " + xhr.status + " en " + url);
        }
      };
      xhr.ontimeout = function () {
        onErr("Tiempo agotado al cargar " + url);
      };
      xhr.send(null);
    } catch (err) {
      onErr(err.message || "Error de red");
    }
  }

  /* -------------------- Configuración, Tipografía y Feedback -------------------- */

  function getConfig() {
    var cfg = readLS(STORAGE_CFG, {});
    return {
      baseUrl: cfg.baseUrl || "",
      ntfyTopic: cfg.ntfyTopic || "",
      ghRepo: cfg.ghRepo || "",
      ghToken: cfg.ghToken || ""
    };
  }

  function saveConfig(cfg) {
    writeLS(STORAGE_CFG, cfg);
  }

  function getFeedback() {
    var fb = readLS(STORAGE_FB, {});
    return {
      votesById: fb.votesById || {},
      tagScores: fb.tagScores || {}
    };
  }

  function saveFeedback(fb) {
    writeLS(STORAGE_FB, fb);
  }

  function computeAffinityScore(tags) {
    if (!tags || !tags.length) return 0;
    var fb = getFeedback();
    var sum = 0;
    var i;
    for (i = 0; i < tags.length; i++) {
      var t = String(tags[i]).toLowerCase();
      if (fb.tagScores.hasOwnProperty(t)) {
        sum += fb.tagScores[t];
      }
    }
    return sum;
  }

  function applyTypography() {
    var fontCls = state.fontFamily === "sans" ? "font-sans" : "font-serif";
    var sizeCls = FONT_SIZES[state.sizeIdx] || "size-md";
    doc.body.className = fontCls + " " + sizeCls;

    byId("btn-font-serif").className = "pill-btn pill-compact" + (state.fontFamily === "serif" ? " is-active" : "");
    byId("btn-font-sans").className = "pill-btn pill-compact" + (state.fontFamily === "sans" ? " is-active" : "");
    byId("btn-mode-prisa").className = "seg-btn" + (state.mode === "prisa" ? " is-active" : "");
    byId("btn-mode-cafe").className = "seg-btn" + (state.mode === "cafe" ? " is-active" : "");

    writeLS(STORAGE_UI, {
      mode: state.mode,
      fontFamily: state.fontFamily,
      sizeIdx: state.sizeIdx
    });
    syncTopPadding();
    if (state.view === "article") {
      updateScrollProgress();
    }
  }

  /* -------------------- Caché Offline (7 días) -------------------- */

  function cacheEdition(ed) {
    if (!ed || !ed.meta || !ed.meta.edition_date) return;
    var d = ed.meta.edition_date;
    writeLS(STORAGE_ED_PREFIX + d, ed);
    var dates = readLS(STORAGE_DATES, []);
    var next = [d];
    var i;
    for (i = 0; i < dates.length; i++) {
      if (dates[i] !== d && next.length < 7) {
        next.push(dates[i]);
      }
    }
    /* Eliminar ediciones más antiguas de la ventana de 7 días */
    for (i = 0; i < dates.length; i++) {
      if (next.indexOf(dates[i]) === -1) {
        try {
          win.localStorage.removeItem(STORAGE_ED_PREFIX + dates[i]);
        } catch (e) {}
      }
    }
    writeLS(STORAGE_DATES, next);
  }

  function loadLatestCachedEdition() {
    var dates = readLS(STORAGE_DATES, []);
    var i, ed;
    for (i = 0; i < dates.length; i++) {
      ed = readLS(STORAGE_ED_PREFIX + dates[i], null);
      if (ed && ed.meta) return ed;
    }
    return null;
  }

  function normalizeBaseCandidates() {
    var cfg = getConfig();
    var out = [];
    if (cfg.baseUrl) {
      var u = trimStr(cfg.baseUrl).replace(/\/+$/, "");
      if (u.slice(-5) === "/data") {
        u = u.slice(0, -5);
      }
      out.push(u);
    }
    var pathStr = (win.location && win.location.pathname) ? win.location.pathname : "";
    if (pathStr.indexOf("/kindle-app/") !== -1) {
      out.push("../public");
      out.push(".");
    } else {
      out.push(".");
      out.push("../public");
    }
    return out;
  }

  function fetchWithBaseFallback(candidates, idx, relativeJsonPath, onOk, onAllFail) {
    if (idx >= candidates.length) {
      onAllFail();
      return;
    }
    var base = candidates[idx];
    var url = base + "/" + relativeJsonPath;
    xhrGetJson(
      url,
      function (data) {
        state.resolvedBaseUrl = base;
        onOk(data);
      },
      function () {
        fetchWithBaseFallback(candidates, idx + 1, relativeJsonPath, onOk, onAllFail);
      }
    );
  }

  function loadEditionData(forceRefresh) {
    var candidates = normalizeBaseCandidates();
    if (forceRefresh) {
      showStatus("Actualizando edición desde la red...");
    }

    fetchWithBaseFallback(
      candidates,
      0,
      "data/latest.json",
      function (edition) {
        state.edition = edition;
        state.isOfflineCache = false;
        cacheEdition(edition);
        buildStoryList();
        showStatus("");
        renderCurrentView();

        /* Cargar índice de los últimos 7 días en paralelo/segundo plano */
        var idxBase = state.resolvedBaseUrl ? [state.resolvedBaseUrl] : candidates;
        fetchWithBaseFallback(
          idxBase,
          0,
          "data/index.json",
          function (indexObj) {
            state.archiveIndex = indexObj;
            writeLS(STORAGE_INDEX, indexObj);
          },
          function () {}
        );
      },
      function () {
        var cached = loadLatestCachedEdition();
        var cachedIdx = readLS(STORAGE_INDEX, null);
        if (cached) {
          state.edition = cached;
          state.archiveIndex = cachedIdx;
          state.isOfflineCache = true;
          buildStoryList();
          showStatus(
            forceRefresh
              ? "Sin conexión: mostrando última edición guardada en caché offline."
              : ""
          );
          renderCurrentView();
        } else {
          showStatus(
            "No se pudo cargar la edición. Abre Ajustes para indicar la URL de GitHub Pages o ejecuta --mock en el simulador."
          );
        }
      }
    );
  }

  function loadArchivedEdition(entry) {
    if (!entry || !entry.edition_date) return;
    var cached = readLS(STORAGE_ED_PREFIX + entry.edition_date, null);
    if (cached && cached.meta) {
      state.edition = cached;
      state.isOfflineCache = false;
      buildStoryList();
      closeModal();
      openFrontPage();
      return;
    }
    var base = state.resolvedBaseUrl || normalizeBaseCandidates()[0];
    var relPath = entry.path || ("data/archive/" + entry.edition_date + ".json");
    showStatus("Cargando edición " + entry.edition_date + "...");
    xhrGetJson(
      base + "/" + relPath,
      function (ed) {
        state.edition = ed;
        state.isOfflineCache = false;
        cacheEdition(ed);
        buildStoryList();
        showStatus("");
        closeModal();
        openFrontPage();
      },
      function () {
        showStatus("No hay conexión para descargar la edición del " + entry.edition_date + ".");
      }
    );
  }

  /* -------------------- Normalización de historias -------------------- */

  function buildStoryList() {
    var ed = state.edition;
    if (!ed) {
      state.stories = [];
      return;
    }
    var list = [];
    if (ed.dossier) {
      list.push({
        type: "dossier",
        sectionKey: "dossier",
        sectionLabel: "01 / EL DOSSIER DEL DÍA",
        item: ed.dossier
      });
    }
    var i, j, sec, arr;
    for (i = 1; i < SECTION_ORDER.length; i++) {
      sec = SECTION_ORDER[i];
      arr = (ed.sections && ed.sections[sec.key]) ? ed.sections[sec.key] : [];
      /* Orden suave dentro de la sección si el lector dio feedback local */
      var decorated = [];
      for (j = 0; j < arr.length; j++) {
        decorated.push({
          art: arr[j],
          score: computeAffinityScore(arr[j].tags) + (arr[j].is_radar_personal ? 0.5 : 0),
          orig: j
        });
      }
      decorated.sort(function (a, b) {
        if (b.score !== a.score) return b.score - a.score;
        return a.orig - b.orig;
      });
      for (j = 0; j < decorated.length; j++) {
        list.push({
          type: "article",
          sectionKey: sec.key,
          sectionLabel: sec.label,
          item: decorated[j].art
        });
      }
    }
    state.stories = list;
  }

  /* -------------------- Gráficos SVG Blanco y Negro -------------------- */

  function renderStatChartSVG(stat) {
    if (!stat || !stat.chart_data || !stat.chart_data.length) return "";
    svgIdCounter++;
    var patId = "stat-hatch-" + svgIdCounter;
    var pts = stat.chart_data;
    var w = 560;
    var h = 195;
    var padL = 24;
    var padR = 24;
    var padT = 28;
    var padB = 34;
    var plotW = w - padL - padR;
    var plotH = h - padT - padB;

    var maxVal = 0;
    var minVal = pts[0].value;
    var i;
    for (i = 0; i < pts.length; i++) {
      if (pts[i].value > maxVal) maxVal = pts[i].value;
      if (pts[i].value < minVal) minVal = pts[i].value;
    }
    if (maxVal <= 0) maxVal = 1;
    var baseMin = stat.chart_type === "line" && minVal > 0 ? Math.max(0, minVal * 0.75) : 0;
    var span = maxVal - baseMin;
    if (span <= 0) span = 1;

    var out = [];
    out.push(
      '<svg viewBox="0 0 ' + w + " " + h + '" width="100%" style="max-width:560px;height:auto;display:block;margin:0 auto;" xmlns="http://www.w3.org/2000/svg">'
    );
    out.push(
      "<defs>" +
        '<pattern id="' + patId + '" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">' +
        '<rect width="6" height="6" fill="#FFFFFF"/>' +
        '<line x1="0" y1="0" x2="0" y2="6" stroke="#000000" stroke-width="2"/>' +
        "</pattern>" +
      "</defs>"
    );

    /* Línea base Tufte limpia */
    var baseY = padT + plotH;
    out.push('<line x1="' + padL + '" y1="' + baseY + '" x2="' + (w - padR) + '" y2="' + baseY + '" stroke="#000000" stroke-width="1.5"/>');

    if (stat.chart_type === "line") {
      var polyPts = [];
      var stepX = pts.length > 1 ? plotW / (pts.length - 1) : 0;
      for (i = 0; i < pts.length; i++) {
        var cx = pts.length > 1 ? padL + i * stepX : padL + plotW / 2;
        var norm = (pts[i].value - baseMin) / span;
        var cy = baseY - norm * (plotH - 12);
        polyPts.push(cx.toFixed(1) + "," + cy.toFixed(1));
      }
      out.push('<polyline fill="none" stroke="#000000" stroke-width="2.5" points="' + polyPts.join(" ") + '"/>');
      for (i = 0; i < pts.length; i++) {
        var xy = polyPts[i].split(",");
        var xNum = parseFloat(xy[0]);
        var yNum = parseFloat(xy[1]);
        out.push('<circle cx="' + xNum + '" cy="' + yNum + '" r="4.5" fill="#FFFFFF" stroke="#000000" stroke-width="2.5"/>');
        out.push(
          '<text x="' + xNum + '" y="' + (yNum - 10) + '" text-anchor="middle" fill="#000000" ' +
          'font-family="Helvetica, Arial, sans-serif" font-size="12" font-weight="bold">' + esc(pts[i].value) + "</text>"
        );
        out.push(
          '<text x="' + xNum + '" y="' + (baseY + 20) + '" text-anchor="middle" fill="#000000" ' +
          'font-family="Helvetica, Arial, sans-serif" font-size="11">' + esc(pts[i].label) + "</text>"
        );
      }
    } else {
      var slotW = plotW / pts.length;
      var barW = Math.min(54, slotW * 0.56);
      for (i = 0; i < pts.length; i++) {
        var barH = Math.max(4, (pts[i].value / maxVal) * (plotH - 10));
        var bx = padL + i * slotW + (slotW - barW) / 2;
        var by = baseY - barH;
        var isLast = i === pts.length - 1;
        var fillStyle = isLast ? "#000000" : ("url(#" + patId + ")");
        out.push(
          '<rect x="' + bx.toFixed(1) + '" y="' + by.toFixed(1) + '" width="' + barW.toFixed(1) + '" height="' + barH.toFixed(1) + '" ' +
          'fill="' + fillStyle + '" stroke="#000000" stroke-width="1.5"/>'
        );
        out.push(
          '<text x="' + (bx + barW / 2).toFixed(1) + '" y="' + (by - 7).toFixed(1) + '" text-anchor="middle" fill="#000000" ' +
          'font-family="Helvetica, Arial, sans-serif" font-size="12" font-weight="bold">' + esc(pts[i].value) + "</text>"
        );
        out.push(
          '<text x="' + (bx + barW / 2).toFixed(1) + '" y="' + (baseY + 20) + '" text-anchor="middle" fill="#000000" ' +
          'font-family="Helvetica, Arial, sans-serif" font-size="11">' + esc(pts[i].label) + "</text>"
        );
      }
    }

    out.push("</svg>");
    return out.join("");
  }

  function renderPoliticalBarSVG(political, compact) {
    if (!political) return "";
    svgIdCounter++;
    var patId = "compass-hatch-" + svgIdCounter;
    var left = political.left_count || 0;
    var center = political.center_count || 0;
    var right = political.right_count || 0;
    var total = left + center + right;
    if (total <= 0) total = 1;

    var w = compact ? 190 : 520;
    var h = compact ? 12 : 20;
    var lW = Math.round((left / total) * w);
    var cW = Math.round((center / total) * w);
    var rW = Math.max(0, w - lW - cW);

    var parts = [];
    parts.push(
      '<svg viewBox="0 0 ' + w + " " + h + '" width="' + (compact ? w : "100%") + '" height="' + h + '" ' +
      'style="display:block;max-width:' + w + 'px;" xmlns="http://www.w3.org/2000/svg">'
    );
    parts.push(
      "<defs>" +
        '<pattern id="' + patId + '" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">' +
        '<rect width="6" height="6" fill="#FFFFFF"/>' +
        '<line x1="0" y1="0" x2="0" y2="6" stroke="#000000" stroke-width="1.6"/>' +
        "</pattern>" +
      "</defs>"
    );
    if (lW > 0) {
      parts.push('<rect x="0" y="1" width="' + lW + '" height="' + (h - 2) + '" fill="#000000"/>');
    }
    if (cW > 0) {
      parts.push('<rect x="' + lW + '" y="1" width="' + cW + '" height="' + (h - 2) + '" fill="url(#' + patId + ')" stroke="#000000" stroke-width="1.2"/>');
    }
    if (rW > 0) {
      parts.push('<rect x="' + (lW + cW) + '" y="1" width="' + Math.max(1, rW - 1) + '" height="' + (h - 2) + '" fill="#FFFFFF" stroke="#000000" stroke-width="2"/>');
    }
    parts.push("</svg>");
    return parts.join("");
  }

  function formatGeoLensLabel(lens) {
    if (lens === "west") return "OCCIDENTE";
    if (lens === "asia") return "ASIA";
    if (lens === "middle_east") return "ORIENTE MEDIO";
    if (lens === "global_south") return "SUR GLOBAL";
    if (lens === "economics") return "ECONOMÍA";
    return String(lens || "").toUpperCase();
  }

  /* -------------------- Renderizado de Portada -------------------- */

  function renderFrontPage() {
    var ed = state.edition;
    var root = byId("front-view");
    if (!ed) {
      root.innerHTML = '<div class="editorial-box"><p>Cargando edición de BRÚJULA...</p></div>';
      return;
    }

    var meta = ed.meta;
    var readMin = state.mode === "prisa" ? meta.reading_time_quick_min : meta.reading_time_deep_min;
    var modeName = state.mode === "prisa" ? "MODO PRISA" : "LECTURA COMPLETA";
    var cacheTag = state.isOfflineCache ? " · CACHÉ OFFLINE" : "";

    var html = [];
    html.push('<div class="masthead">');
    html.push('  <div class="masthead-inner">');
    html.push('    <h1 class="masthead-title">BRÚJULA</h1>');
    html.push('    <p class="masthead-tagline">Geopolítica, Economía y Ciencia sin Ruido</p>');
    html.push("  </div>");
    html.push(
      '  <div class="masthead-meta">' +
        "N.º " + pad3(meta.issue_number) + " &middot; " +
        esc(formatDateLabel(meta.edition_date)) + " &middot; " +
        readMin + " MIN (" + modeName + ") &middot; " +
        meta.total_word_count + " PALABRAS" + cacheTag +
      "</div>"
    );
    html.push("</div>");

    html.push('<div class="edition-deck">');
    html.push('  <p class="edition-deck-title">«' + esc(meta.edition_title) + '»</p>');
    html.push('  <div class="edition-actions">');
    html.push('    <button id="btn-start-dossier" class="pill-btn pill-solid" type="button">Leer El Dossier del Día &rarr;</button>');
    html.push('    <button id="btn-open-archive" class="pill-btn" type="button">Ediciones (7 días)</button>');
    html.push("  </div>");
    html.push("</div>");

    /* Briefing en 60 segundos */
    html.push('<div class="editorial-box">');
    html.push('  <div class="box-tag">60 Segundos · Briefing Ejecutivo</div>');
    html.push('  <ul class="briefing-list">');
    var i;
    for (i = 0; i < ed.executive_briefing.length; i++) {
      html.push("<li>" + esc(ed.executive_briefing[i]) + "</li>");
    }
    html.push("  </ul>");
    html.push("</div>");

    /* El Dato del Día */
    var stat = ed.stat_of_the_day;
    if (stat) {
      html.push('<div class="editorial-box editorial-box-thick">');
      html.push('  <div class="box-tag">El Dato del Día</div>');
      html.push('  <div class="stat-hero-row">');
      html.push('    <div class="stat-hero-num"><div class="stat-big-value">' + esc(stat.value) + '<span class="stat-unit">' + esc(stat.unit) + "</span></div></div>");
      html.push('    <div class="stat-hero-desc"><p class="stat-label">' + esc(stat.label) + '</p><p class="stat-context">' + esc(stat.context) + "</p></div>");
      html.push("  </div>");
      html.push('  <div class="stat-chart-wrap">' + renderStatChartSVG(stat) + "</div>");
      html.push('  <p class="stat-source">Fuente: ' + esc(stat.source_note) + "</p>");
      html.push("</div>");
    }

    /* Índice visual de los 6 bloques */
    var secIdx;
    for (secIdx = 0; secIdx < SECTION_ORDER.length; secIdx++) {
      var secDef = SECTION_ORDER[secIdx];
      var cardsHtml = [];
      var stIdx;
      for (stIdx = 0; stIdx < state.stories.length; stIdx++) {
        var entry = state.stories[stIdx];
        if (entry.sectionKey !== secDef.key) continue;
        var item = entry.item;
        var badges = [];
        if (item.is_radar_personal) {
          badges.push('<span class="inline-badge inline-badge-solid">Radar Personal</span>');
        }
        if (item.chapter_info) {
          badges.push('<span class="inline-badge">Capítulo ' + item.chapter_info.chapter_number + "</span>");
        }
        if (item.blindspot_label) {
          badges.push('<span class="inline-badge">' + esc(item.blindspot_label) + "</span>");
        }
        if (computeAffinityScore(item.tags) > 0) {
          badges.push('<span class="inline-badge">+ Afinidad</span>');
        }

        var snippet = entry.type === "dossier" ? item.subheadline : (state.mode === "prisa" ? item.quick_summary : item.subheadline);
        var compassMini = item.double_compass ? renderPoliticalBarSVG(item.double_compass.political, true) : "";

        cardsHtml.push(
          '<div class="story-card" data-story-idx="' + stIdx + '">' +
            '<div class="kicker-line">' + esc(item.kicker) + " &middot; " + esc(item.region) + " &middot; " + (item.estimated_read_min || 3) + " MIN</div>" +
            (badges.length ? "<div>" + badges.join("") + "</div>" : "") +
            '<h2 class="card-headline">' + esc(item.headline) + "</h2>" +
            '<p class="card-subheadline">' + esc(snippet) + "</p>" +
            '<div class="card-footer-row">' +
              '<div class="card-footer-left">' + compassMini + "</div>" +
              '<div class="card-footer-right"><span class="read-link">Abrir &rarr;</span></div>' +
            "</div>" +
          "</div>"
        );
      }

      if (cardsHtml.length) {
        html.push('<div class="section-block">');
        html.push('  <div class="section-header">' + esc(secDef.label) + "</div>");
        html.push(cardsHtml.join(""));
        html.push("</div>");
      }
    }

    root.innerHTML = html.join("\n");

    /* Listeners en portada */
    var dossierBtn = byId("btn-start-dossier");
    if (dossierBtn) {
      dossierBtn.onclick = function () {
        openArticleByIndex(0);
      };
    }
    var archBtn = byId("btn-open-archive");
    if (archBtn) {
      archBtn.onclick = openArchiveModal;
    }

    var cards = root.getElementsByClassName("story-card");
    for (i = 0; i < cards.length; i++) {
      cards[i].onclick = function () {
        var idxAttr = parseInt(this.getAttribute("data-story-idx"), 10);
        if (!isNaN(idxAttr)) {
          openArticleByIndex(idxAttr);
        }
      };
    }
  }

  /* -------------------- Renderizado de Doble Brújula -------------------- */

  function renderDoubleCompassModule(compass, storyIdx) {
    if (!compass) return "";
    var p = compass.political || { left_count: 0, center_count: 0, right_count: 0 };
    var g = compass.geographic || { west_angle: "", non_west_angle: "", lenses_present: [] };
    var persp = compass.perspectives || { left_angle: "", center_angle: "", right_angle: "" };
    var lensesText = [];
    var i;
    if (g.lenses_present) {
      for (i = 0; i < g.lenses_present.length; i++) {
        lensesText.push(formatGeoLensLabel(g.lenses_present[i]));
      }
    }

    var sourcesHtml = [];
    if (compass.sources) {
      for (i = 0; i < compass.sources.length; i++) {
        var s = compass.sources[i];
        sourcesHtml.push(
          "<li><strong>" + esc(s.name) + "</strong> (" +
          esc(s.political_bias.toUpperCase()) + " &middot; " +
          esc(formatGeoLensLabel(s.geo_lens)) + ")</li>"
        );
      }
    }

    return (
      '<div class="editorial-box">' +
        '<div class="box-tag">Doble Brújula · Sesgo Político y Lente Geográfica</div>' +
        renderPoliticalBarSVG(p, false) +
        '<div class="compass-legend">' +
          '<span class="legend-swatch swatch-left"></span>Izquierda: <strong>' + p.left_count + "</strong> &nbsp;&middot;&nbsp; " +
          "Centro (trama): <strong>" + p.center_count + "</strong> &nbsp;&middot;&nbsp; " +
          '<span class="legend-swatch swatch-right"></span>Derecha: <strong>' + p.right_count + "</strong>" +
          (lensesText.length ? "<br/>Lentes presentes: <strong>" + esc(lensesText.join(" · ")) + "</strong>" : "") +
        "</div>" +
        '<div class="geo-compare">' +
          "<p style='margin:0 0 6px 0;'><strong>Enfoque Occidente:</strong> " + esc(g.west_angle) + "</p>" +
          "<p style='margin:0;'><strong>Enfoque No Occidental / Regional:</strong> " + esc(g.non_west_angle) + "</p>" +
        "</div>" +
        '<table class="editorial-table">' +
          "<tr><th>Izquierda</th><th>Centro</th><th>Derecha</th></tr>" +
          "<tr><td>" + esc(persp.left_angle) + "</td><td>" + esc(persp.center_angle) + "</td><td>" + esc(persp.right_angle) + "</td></tr>" +
        "</table>" +
        '<div class="module-field-label">Fuentes originales (' + (compass.sources ? compass.sources.length : 0) + ")</div>" +
        '<ul class="source-list">' + sourcesHtml.join("") + "</ul>" +
        '<div class="bridge-actions">' +
          '<button class="pill-btn pill-compact btn-qr-sources" data-story-idx="' + storyIdx + '" type="button">QR Fuentes (Offline)</button>' +
          '<button class="pill-btn pill-compact btn-send-ntfy" data-story-idx="' + storyIdx + '" type="button">Enviar al móvil</button>' +
        "</div>" +
      "</div>"
    );
  }

  function renderParagraphs(text) {
    var raw = String(text || "").split(/\n\n+/);
    var out = [];
    var i;
    for (i = 0; i < raw.length; i++) {
      var p = trimStr(raw[i]);
      if (p) {
        out.push("<p>" + esc(p) + "</p>");
      }
    }
    return out.join("");
  }

  /* -------------------- Renderizado de Artículo / Dossier -------------------- */

  function renderArticleView() {
    var root = byId("article-view");
    var entry = state.stories[state.currentIndex];
    if (!entry) {
      root.innerHTML = '<div class="editorial-box"><p>Artículo no disponible.</p></div>';
      return;
    }

    var item = entry.item;
    var isDossier = entry.type === "dossier";
    var useDropCap = isDossier || entry.sectionKey === "portada";
    var html = [];

    html.push(
      '<div class="article-section-tag">' +
        esc(entry.sectionLabel) + " &middot; " + (state.currentIndex + 1) + " DE " + state.stories.length +
      "</div>"
    );

    html.push('<div class="kicker-line">' + esc(item.kicker) + " &middot; " + esc(item.region) + "</div>");

    if (item.is_radar_personal || item.blindspot_label || item.chapter_info) {
      html.push('<div class="chapter-bar">');
      if (item.is_radar_personal) {
        html.push('<span class="inline-badge inline-badge-solid">Radar Personal</span>');
      }
      if (item.blindspot_label) {
        html.push('<span class="inline-badge">' + esc(item.blindspot_label) + "</span>");
      }
      if (item.chapter_info) {
        html.push('<span class="inline-badge">Capítulo ' + item.chapter_info.chapter_number + "</span>");
        html.push('<button id="btn-chapter-recap" class="pill-btn pill-compact" type="button">¿Qué pasó antes?</button>');
      }
      html.push("</div>");
    }

    html.push('<h1 class="article-headline">' + esc(item.headline) + "</h1>");
    html.push('<p class="article-subheadline">' + esc(item.subheadline) + "</p>");
    html.push(
      '<div class="article-meta-bar">' +
        "Lectura estimada: " + (item.estimated_read_min || 3) + " min &middot; " +
        (state.mode === "prisa" ? "Modo Voy con Prisa" : "Modo Café (Análisis completo)") +
      "</div>"
    );

    if (isDossier) {
      /* Dossier del Día */
      if (state.mode === "prisa") {
        html.push('<div class="editorial-box">');
        html.push('  <div class="box-tag">Síntesis Express · El Dossier</div>');
        html.push('  <div class="prose-block">' + renderParagraphs(item.lead) + "</div>");
        html.push('  <p style="margin:12px 0 0 0;"><button id="btn-switch-cafe" class="pill-btn pill-compact" type="button">Leer dossier completo en Modo Café</button></p>');
        html.push("</div>");
      } else {
        html.push('<div class="prose-block ' + (useDropCap ? "drop-cap-prose" : "") + '">' + renderParagraphs(item.lead) + "</div>");
        if (item.pull_quote) {
          html.push('<blockquote class="pull-quote">«' + esc(item.pull_quote) + '»</blockquote>');
        }
        var sIdx;
        for (sIdx = 0; sIdx < item.sections.length; sIdx++) {
          html.push('<h2 class="subchapter-title">' + esc(item.sections[sIdx].subtitle) + "</h2>");
          html.push('<div class="prose-block">' + renderParagraphs(item.sections[sIdx].body) + "</div>");
        }

        if (item.timeline && item.timeline.length) {
          html.push('<div class="article-subheading">Cronología para entender el tablero</div>');
          html.push('<table class="editorial-table"><tr><th style="width:26%;">Hito</th><th>Qué ocurrió</th></tr>');
          for (sIdx = 0; sIdx < item.timeline.length; sIdx++) {
            html.push("<tr><td><strong>" + esc(item.timeline[sIdx].date) + "</strong></td><td>" + esc(item.timeline[sIdx].event) + "</td></tr>");
          }
          html.push("</table>");
        }

        if (item.actors_table && item.actors_table.length) {
          html.push('<div class="article-subheading">Mapa de actores: quién gana y quién pierde</div>');
          html.push('<table class="editorial-table"><tr><th>Actor</th><th>Postura</th><th>Balance</th></tr>');
          for (sIdx = 0; sIdx < item.actors_table.length; sIdx++) {
            html.push(
              "<tr><td><strong>" + esc(item.actors_table[sIdx].actor) + "</strong></td>" +
              "<td>" + esc(item.actors_table[sIdx].stance) + "</td>" +
              "<td>" + esc(item.actors_table[sIdx].wins_or_loses) + "</td></tr>"
            );
          }
          html.push("</table>");
        }
      }
    } else {
      /* Artículo estándar (Bloques 2-6) */
      html.push('<div class="editorial-box">');
      html.push('  <div class="box-tag">Resumen Express · Modo Prisa</div>');
      html.push('  <p style="margin:0;line-height:1.52;">' + esc(item.quick_summary) + "</p>");
      html.push("</div>");

      /* Solo hechos verificables */
      if (item.facts_only && item.facts_only.length) {
        html.push('<div class="editorial-box">');
        html.push('  <div class="box-tag">Solo hechos verificables</div>');
        if (typeof item.facts_only === "string") {
          html.push("<p style='margin:0;'>" + esc(item.facts_only) + "</p>");
        } else {
          html.push('<ul class="briefing-list">');
          var fi;
          for (fi = 0; fi < item.facts_only.length; fi++) {
            html.push("<li>" + esc(item.facts_only[fi]) + "</li>");
          }
          html.push("</ul>");
        }
        html.push("</div>");
      }

      if (state.mode === "prisa") {
        if (item.real_world_impact) {
          html.push('<div class="editorial-box editorial-box-thick">');
          html.push('  <div class="box-tag">¿Y esto cómo se nota en el mundo real?</div>');
          html.push('  <p style="margin:0;line-height:1.52;">' + esc(item.real_world_impact) + "</p>");
          html.push("</div>");
        }
        html.push('<p style="text-align:center;margin:18px 0;"><button id="btn-switch-cafe" class="pill-btn" type="button">Pasar a Modo Café para leer análisis completo</button></p>');
      } else {
        html.push('<div class="article-subheading">Análisis en profundidad</div>');
        html.push('<div class="prose-block ' + (useDropCap ? "drop-cap-prose" : "") + '">' + renderParagraphs(item.deep_analysis) + "</div>");

        if (item.pull_quote) {
          html.push('<blockquote class="pull-quote">«' + esc(item.pull_quote) + '»</blockquote>');
        }

        if (item.real_world_impact) {
          html.push('<div class="editorial-box editorial-box-thick">');
          html.push('  <div class="box-tag">¿Y esto cómo se nota en el mundo real?</div>');
          html.push('  <p style="margin:0;line-height:1.52;">' + esc(item.real_world_impact) + "</p>");
          html.push("</div>");
        }

        if (item.smoke_detector) {
          html.push('<div class="editorial-box">');
          html.push('  <div class="box-tag">Detector de Humo</div>');
          html.push('  <div class="module-table">');
          html.push('    <div class="module-col module-col-left"><div class="module-field-label">Titular alarmista</div><p class="module-field-text">«' + esc(item.smoke_detector.sensational_headline) + "»</p></div>");
          html.push('    <div class="module-col module-col-right"><div class="module-field-label">Realidad verificada</div><p class="module-field-text">' + esc(item.smoke_detector.reality_check) + "</p></div>");
          html.push("  </div>");
          html.push("</div>");
        }

        if (item.diplomacy_translator) {
          html.push('<div class="editorial-box">');
          html.push('  <div class="box-tag">Traductor Diplomático</div>');
          html.push('  <div class="module-table">');
          html.push('    <div class="module-col module-col-left"><div class="module-field-label">Lo que dijeron oficialmente</div><p class="module-field-text">«' + esc(item.diplomacy_translator.official_quote) + "»</p></div>");
          html.push('    <div class="module-col module-col-right"><div class="module-field-label">En cristiano</div><p class="module-field-text">' + esc(item.diplomacy_translator.plain_spanish) + "</p></div>");
          html.push("  </div>");
          html.push("</div>");
        }
      }
    }

    /* Doble Brújula */
    html.push(renderDoubleCompassModule(item.double_compass, state.currentIndex));

    /* Qué vigilar y Glosario (en Modo Café) */
    if (state.mode === "cafe") {
      if (item.what_to_watch && item.what_to_watch.length) {
        html.push('<div class="article-subheading">Qué vigilar ahora</div>');
        html.push('<ul class="briefing-list">');
        var wi;
        for (wi = 0; wi < item.what_to_watch.length; wi++) {
          html.push("<li>" + esc(item.what_to_watch[wi]) + "</li>");
        }
        html.push("</ul>");
      }

      if (item.glossary && item.glossary.length) {
        html.push('<div class="editorial-box">');
        html.push('  <div class="box-tag">Glosario mínimo</div>');
        html.push('  <ul class="briefing-list">');
        var gi;
        for (gi = 0; gi < item.glossary.length; gi++) {
          html.push("<li><strong>" + esc(item.glossary[gi].term) + ":</strong> " + esc(item.glossary[gi].definition) + "</li>");
        }
        html.push("  </ul>");
        html.push("</div>");
      }
    }

    /* Bloque de Feedback (+ de esto / Me da igual) */
    var fb = getFeedback();
    var currentVote = fb.votesById[item.id] || "";
    html.push('<div class="feedback-box">');
    html.push('  <p class="feedback-prompt">¿Qué te ha parecido este tema?</p>');
    html.push(
      '  <button id="btn-vote-up" class="pill-btn' + (currentVote === "up" ? " is-active" : "") + '" type="button">+ de esto</button>' +
      '  <button id="btn-vote-down" class="pill-btn' + (currentVote === "down" ? " is-active" : "") + '" type="button">Me da igual</button>'
    );
    html.push('  <p id="feedback-status" class="settings-help"></p>');
    html.push("</div>");

    root.innerHTML = html.join("\n");

    /* Listeners dentro del artículo */
    var recapBtn = byId("btn-chapter-recap");
    if (recapBtn && item.chapter_info) {
      recapBtn.onclick = function () {
        openChapterModal(item.chapter_info);
      };
    }

    var switchCafe = byId("btn-switch-cafe");
    if (switchCafe) {
      switchCafe.onclick = function () {
        state.mode = "cafe";
        applyTypography();
        renderArticleView();
      };
    }

    var qrBtns = root.getElementsByClassName("btn-qr-sources");
    if (qrBtns.length) {
      qrBtns[0].onclick = function () {
        openQrModal(item);
      };
    }

    var ntfyBtns = root.getElementsByClassName("btn-send-ntfy");
    if (ntfyBtns.length) {
      ntfyBtns[0].onclick = function () {
        sendToMobileNtfy(item);
      };
    }

    var upBtn = byId("btn-vote-up");
    var downBtn = byId("btn-vote-down");
    if (upBtn) {
      upBtn.onclick = function () {
        submitArticleFeedback(item, "up");
      };
    }
    if (downBtn) {
      downBtn.onclick = function () {
        submitArticleFeedback(item, "down");
      };
    }

    updateScrollProgress();
  }

  /* -------------------- Navegación y Paginación E-Ink -------------------- */

  function renderCurrentView() {
    var frontEl = byId("front-view");
    var artEl = byId("article-view");
    var homeBtn = byId("btn-home");
    var bottomBar = byId("bottom-bar");
    var progRail = byId("progress-rail");

    if (state.view === "front") {
      setHidden(frontEl, false);
      setHidden(artEl, true);
      setHidden(homeBtn, true);
      setHidden(bottomBar, true);
      setHidden(progRail, true);
      renderFrontPage();
    } else {
      setHidden(frontEl, true);
      setHidden(artEl, false);
      setHidden(homeBtn, false);
      setHidden(bottomBar, false);
      setHidden(progRail, false);
      renderArticleView();
    }
    syncTopPadding();
  }

  function openFrontPage() {
    state.view = "front";
    win.scrollTo(0, 0);
    renderCurrentView();
  }

  function openArticleByIndex(idx) {
    if (!state.stories.length) return;
    if (idx < 0) idx = 0;
    if (idx >= state.stories.length) idx = state.stories.length - 1;
    state.currentIndex = idx;
    state.view = "article";
    win.scrollTo(0, 0);
    renderCurrentView();
  }

  function getPageMetrics() {
    var winH = win.innerHeight || doc.documentElement.clientHeight || 720;
    var step = Math.max(220, Math.floor(winH * 0.85));
    var docH = Math.max(
      doc.body.scrollHeight || 0,
      doc.documentElement.scrollHeight || 0
    );
    var scrollY = win.pageYOffset !== undefined ? win.pageYOffset : (doc.documentElement.scrollTop || 0);
    var maxScroll = Math.max(0, docH - winH);
    var totalPages = maxScroll <= 14 ? 1 : (Math.ceil(maxScroll / step) + 1);
    var currentPage = scrollY >= maxScroll - 14
      ? totalPages
      : Math.min(totalPages, Math.floor((scrollY + Math.floor(step * 0.4)) / step) + 1);
    return {
      winH: winH,
      step: step,
      docH: docH,
      scrollY: scrollY,
      maxScroll: maxScroll,
      totalPages: totalPages,
      currentPage: currentPage
    };
  }

  function updateScrollProgress() {
    if (state.view !== "article") return;
    var m = getPageMetrics();
    var pct = m.maxScroll <= 0 ? 100 : Math.min(100, Math.round((m.scrollY / m.maxScroll) * 100));
    byId("progress-fill").style.width = pct + "%";
    byId("btn-page-indicator").innerHTML =
      "Índice &middot; Pág. " + m.currentPage + "/" + m.totalPages;

    var atTop = m.scrollY <= 14;
    var atBottom = m.scrollY >= m.maxScroll - 14;
    byId("btn-prev").innerHTML = atTop
      ? (state.currentIndex === 0 ? "&larr; Portada" : "&larr; Art. ant.")
      : "&larr; Pág. ant.";
    byId("btn-next").innerHTML = atBottom
      ? (state.currentIndex >= state.stories.length - 1 ? "Fin &middot; Portada" : "Sig. art. &rarr;")
      : "Sig. pág. &rarr;";
  }

  function stepBackward() {
    if (state.view !== "article") return;
    var m = getPageMetrics();
    if (m.scrollY > 14) {
      win.scrollTo(0, Math.max(0, m.scrollY - m.step));
      updateScrollProgress();
      return;
    }
    if (state.currentIndex > 0) {
      openArticleByIndex(state.currentIndex - 1);
    } else {
      openFrontPage();
    }
  }

  function stepForward() {
    if (state.view !== "article") return;
    var m = getPageMetrics();
    if (m.scrollY < m.maxScroll - 14) {
      win.scrollTo(0, Math.min(m.maxScroll, m.scrollY + m.step));
      updateScrollProgress();
      return;
    }
    if (state.currentIndex < state.stories.length - 1) {
      openArticleByIndex(state.currentIndex + 1);
    } else {
      openFrontPage();
    }
  }

  /* -------------------- Modales (sin animaciones) -------------------- */

  function openModal(title, bodyHtml) {
    byId("modal-title").innerHTML = esc(title);
    byId("modal-body").innerHTML = bodyHtml;
    setHidden(byId("modal-backdrop"), false);
  }

  function closeModal() {
    setHidden(byId("modal-backdrop"), true);
    byId("modal-body").innerHTML = "";
  }

  function openIndexModal() {
    if (!state.stories.length) {
      openModal("Índice", "<p>Todavía no hay una edición cargada.</p>");
      return;
    }
    var out = [];
    out.push('<button class="index-item" id="idx-go-front" type="button">Portada · Briefing 60s y El Dato del Día</button>');
    var secIdx, stIdx, lastSec = "";
    for (stIdx = 0; stIdx < state.stories.length; stIdx++) {
      var st = state.stories[stIdx];
      if (st.sectionLabel !== lastSec) {
        lastSec = st.sectionLabel;
        out.push('<div class="section-header" style="margin-top:16px;">' + esc(st.sectionLabel) + "</div>");
      }
      var isCurr = state.view === "article" && stIdx === state.currentIndex;
      var star = computeAffinityScore(st.item.tags) > 0 ? "★ " : "";
      var rad = st.item.is_radar_personal ? "[RADAR] " : "";
      out.push(
        '<button class="index-item' + (isCurr ? " is-current" : "") + '" data-idx="' + stIdx + '" type="button">' +
          esc(star + rad + st.item.headline) +
        "</button>"
      );
    }
    openModal("Índice de la Edición", out.join(""));

    byId("idx-go-front").onclick = function () {
      closeModal();
      openFrontPage();
    };
    var btns = byId("modal-body").getElementsByClassName("index-item");
    for (secIdx = 0; secIdx < btns.length; secIdx++) {
      if (btns[secIdx].id === "idx-go-front") continue;
      btns[secIdx].onclick = function () {
        var idxVal = parseInt(this.getAttribute("data-idx"), 10);
        closeModal();
        openArticleByIndex(idxVal);
      };
    }
  }

  function openChapterModal(chapterInfo) {
    var html =
      '<div class="box-tag">Capítulo ' + chapterInfo.chapter_number + "</div>" +
      '<h3 style="margin:6px 0 12px 0;">' + esc(chapterInfo.storyline_title) + "</h3>" +
      '<p style="margin:0;line-height:1.58;">' + esc(chapterInfo.recap_before) + "</p>";
    openModal("¿Qué pasó antes?", html);
  }

  function openQrModal(item) {
    var sources = (item.double_compass && item.double_compass.sources) ? item.double_compass.sources : [];
    if (!sources.length) {
      openModal("QR Fuentes", "<p>No hay enlaces de fuentes disponibles para este artículo.</p>");
      return;
    }

    var tabs = [];
    var i;
    for (i = 0; i < sources.length; i++) {
      tabs.push(
        '<button class="pill-btn pill-compact qr-tab-btn' + (i === 0 ? " is-active" : "") + '" data-qr-i="' + i + '" type="button">' +
        (i + 1) + ". " + esc(sources[i].name) + "</button>"
      );
    }
    var body =
      '<div class="qr-tabs">' + tabs.join("") + "</div>" +
      '<div id="qr-stage" class="qr-stage"></div>' +
      '<p class="settings-help">Escanea el código con la cámara del móvil para abrir la fuente original sin salir del modo lectura en Kindle.</p>';

    openModal("QR Fuentes · Lectura Cruzada", body);

    function drawQrIdx(idx) {
      var src = sources[idx];
      var svgHtml = win.BrujulaQR
        ? win.BrujulaQR.renderSVG(src.url, 184)
        : "<p>Generador QR no cargado.</p>";
      byId("qr-stage").innerHTML =
        '<div style="margin-bottom:8px;font-weight:bold;">' + esc(src.name) +
        " (" + esc(src.political_bias.toUpperCase()) + " · " + esc(formatGeoLensLabel(src.geo_lens)) + ")</div>" +
        svgHtml +
        '<div class="qr-url">' + esc(src.url) + "</div>";

      var tabBtns = byId("modal-body").getElementsByClassName("qr-tab-btn");
      var j;
      for (j = 0; j < tabBtns.length; j++) {
        tabBtns[j].className = "pill-btn pill-compact qr-tab-btn" + (j === idx ? " is-active" : "");
      }
    }

    drawQrIdx(0);
    var tabBtns = byId("modal-body").getElementsByClassName("qr-tab-btn");
    for (i = 0; i < tabBtns.length; i++) {
      tabBtns[i].onclick = function () {
        drawQrIdx(parseInt(this.getAttribute("data-qr-i"), 10));
      };
    }
  }

  function openArchiveModal() {
    var cachedDates = readLS(STORAGE_DATES, []);
    var entries = [];
    var seen = {};
    var i, entry;

    if (state.archiveIndex && state.archiveIndex.editions) {
      for (i = 0; i < state.archiveIndex.editions.length; i++) {
        entry = state.archiveIndex.editions[i];
        entries.push(entry);
        seen[entry.edition_date] = true;
      }
    }
    for (i = 0; i < cachedDates.length; i++) {
      var d = cachedDates[i];
      if (!seen[d]) {
        var ed = readLS(STORAGE_ED_PREFIX + d, null);
        if (ed && ed.meta) {
          entries.push({
            edition_date: ed.meta.edition_date,
            issue_number: ed.meta.issue_number,
            edition_title: ed.meta.edition_title,
            reading_time_deep_min: ed.meta.reading_time_deep_min,
            path: "data/archive/" + d + ".json"
          });
        }
      }
    }

    if (!entries.length) {
      openModal("Ediciones Recientes", "<p>Solo está cargada la edición actual.</p>");
      return;
    }

    var rows = [];
    for (i = 0; i < entries.length; i++) {
      entry = entries[i];
      var isCached = readLS(STORAGE_ED_PREFIX + entry.edition_date, null) !== null;
      var isCurr = state.edition && state.edition.meta && state.edition.meta.edition_date === entry.edition_date;
      rows.push(
        '<button class="index-item archive-item-btn' + (isCurr ? " is-current" : "") + '" data-arch-i="' + i + '" type="button">' +
          "<strong>N.º " + pad3(entry.issue_number) + " · " + esc(entry.edition_date) + "</strong>" +
          (isCached ? " [CACHÉ]" : " [ONLINE]") + "<br/>" +
          esc(entry.edition_title) +
        "</button>"
      );
    }
    openModal("Ediciones (Últimos 7 días)", rows.join(""));

    var btns = byId("modal-body").getElementsByClassName("archive-item-btn");
    for (i = 0; i < btns.length; i++) {
      btns[i].onclick = function () {
        var idx = parseInt(this.getAttribute("data-arch-i"), 10);
        loadArchivedEdition(entries[idx]);
      };
    }
  }

  function openSettingsModal() {
    var cfg = getConfig();
    var body =
      '<div class="settings-field">' +
        '<label class="settings-label" for="inp-base-url">URL Base de GitHub Pages</label>' +
        '<input id="inp-base-url" class="settings-input" type="text" value="' + esc(cfg.baseUrl) + '" placeholder="https://tuusuario.github.io/brujula"/>' +
        '<p class="settings-help">Déjalo vacío en el simulador local. En Kindle, indica la URL de tu GitHub Pages (con o sin /data).</p>' +
      "</div>" +
      '<div class="settings-field">' +
        '<label class="settings-label" for="inp-ntfy">Canal privado de ntfy.sh (Puente al móvil)</label>' +
        '<input id="inp-ntfy" class="settings-input" type="text" value="' + esc(cfg.ntfyTopic) + '" placeholder="brujula-mi-canal-privado"/>' +
        '<p class="settings-help">Suscríbete a ese canal en la app ntfy de iOS/Android para recibir titulares y enlaces con un toque.</p>' +
      "</div>" +
      '<div class="settings-field">' +
        '<label class="settings-label" for="inp-gh-repo">Repositorio GitHub (opcional, feedback)</label>' +
        '<input id="inp-gh-repo" class="settings-input" type="text" value="' + esc(cfg.ghRepo) + '" placeholder="tuusuario/brujula"/>' +
      "</div>" +
      '<div class="settings-field">' +
        '<label class="settings-label" for="inp-gh-token">GitHub Token repository_dispatch (opcional)</label>' +
        '<input id="inp-gh-token" class="settings-input" type="password" value="' + esc(cfg.ghToken) + '" placeholder="github_pat_..."/>' +
        '<p class="settings-help">Se guarda solo localmente en el dispositivo para afinar editorial_config.json al pulsar "+ de esto" o "Me da igual".</p>' +
      "</div>" +
      '<div style="margin-top:16px;">' +
        '<button id="btn-save-settings" class="pill-btn pill-solid" type="button">Guardar ajustes</button> ' +
        '<button id="btn-clear-cache" class="pill-btn" type="button">Limpiar caché</button>' +
      "</div>";

    openModal("Ajustes de BRÚJULA", body);

    byId("btn-save-settings").onclick = function () {
      saveConfig({
        baseUrl: trimStr(byId("inp-base-url").value),
        ntfyTopic: trimStr(byId("inp-ntfy").value),
        ghRepo: trimStr(byId("inp-gh-repo").value),
        ghToken: trimStr(byId("inp-gh-token").value)
      });
      closeModal();
      loadEditionData(true);
    };

    byId("btn-clear-cache").onclick = function () {
      var dates = readLS(STORAGE_DATES, []);
      var i;
      for (i = 0; i < dates.length; i++) {
        try {
          win.localStorage.removeItem(STORAGE_ED_PREFIX + dates[i]);
        } catch (e) {}
      }
      writeLS(STORAGE_DATES, []);
      showStatus("Caché offline limpiada.");
      closeModal();
    };
  }

  /* -------------------- Puente ntfy.sh y Feedback GitHub -------------------- */

  function toAsciiSafe(str) {
    return String(str || "").replace(/[^\x20-\x7E]/g, "");
  }

  function sendToMobileNtfy(item) {
    var cfg = getConfig();
    if (!cfg.ntfyTopic) {
      openSettingsModal();
      showStatus("Configura primero tu canal de ntfy.sh para enviar artículos al móvil.");
      return;
    }
    var sources = (item.double_compass && item.double_compass.sources) ? item.double_compass.sources : [];
    var lines = [item.headline, "", item.quick_summary, "", "Fuentes:"];
    var i;
    for (i = 0; i < sources.length; i++) {
      lines.push("- " + sources[i].name + ": " + sources[i].url);
    }

    var endpoint = "https://ntfy.sh/" + encodeURIComponent(cfg.ntfyTopic);
    try {
      var xhr = new win.XMLHttpRequest();
      xhr.open("POST", endpoint, true);
      xhr.setRequestHeader("Title", "BRUJULA: " + toAsciiSafe(item.kicker || "Lectura"));
      xhr.setRequestHeader("Content-Type", "text/plain; charset=utf-8");
      xhr.onreadystatechange = function () {
        if (xhr.readyState !== 4) return;
        if (xhr.status >= 200 && xhr.status < 300) {
          showStatus("Enviado al móvil vía ntfy.sh (" + cfg.ntfyTopic + ").");
        } else {
          showStatus("Error enviando a ntfy.sh (HTTP " + xhr.status + ").");
        }
      };
      xhr.send(lines.join("\n"));
    } catch (e) {
      showStatus("Error enviando a ntfy.sh.");
    }
  }

  function submitArticleFeedback(item, vote) {
    var fb = getFeedback();
    var prev = fb.votesById[item.id] || "";
    if (prev === vote) return;

    var delta = vote === "up" ? 1 : -1;
    if (prev === "up" && vote === "down") delta = -2;
    if (prev === "down" && vote === "up") delta = 2;

    fb.votesById[item.id] = vote;
    var tags = item.tags || [];
    var i;
    for (i = 0; i < tags.length; i++) {
      var t = String(tags[i]).toLowerCase();
      var curr = fb.tagScores[t] || 0;
      fb.tagScores[t] = Math.max(-2, Math.min(2, curr + delta));
    }
    saveFeedback(fb);

    byId("btn-vote-up").className = "pill-btn" + (vote === "up" ? " is-active" : "");
    byId("btn-vote-down").className = "pill-btn" + (vote === "down" ? " is-active" : "");
    var statusEl = byId("feedback-status");

    var cfg = getConfig();
    if (cfg.ghRepo && cfg.ghToken && tags.length) {
      try {
        var xhr = new win.XMLHttpRequest();
        xhr.open("POST", "https://api.github.com/repos/" + cfg.ghRepo + "/dispatches", true);
        xhr.setRequestHeader("Accept", "application/vnd.github+json");
        xhr.setRequestHeader("Authorization", "Bearer " + cfg.ghToken);
        xhr.setRequestHeader("Content-Type", "application/json");
        xhr.onreadystatechange = function () {
          if (xhr.readyState !== 4) return;
          if (xhr.status >= 200 && xhr.status < 300) {
            if (statusEl) statusEl.innerHTML = "Preferencia guardada localmente y enviada al repositorio.";
          } else {
            if (statusEl) statusEl.innerHTML = "Guardado en Kindle (sync GitHub HTTP " + xhr.status + ").";
          }
        };
        xhr.send(JSON.stringify({
          event_type: "brujula-feedback",
          client_payload: {
            topic: tags[0],
            vote: vote,
            article_id: item.id
          }
        }));
      } catch (e) {
        if (statusEl) statusEl.innerHTML = "Preferencia guardada localmente en el dispositivo.";
      }
    } else if (statusEl) {
      statusEl.innerHTML = "Preferencia guardada en este Kindle para priorizar futuras lecturas.";
    }
  }

  /* -------------------- Inicialización -------------------- */

  function bindGlobalControls() {
    byId("btn-home").onclick = openFrontPage;
    byId("btn-index").onclick = openIndexModal;
    byId("btn-page-indicator").onclick = openIndexModal;

    byId("btn-mode-prisa").onclick = function () {
      state.mode = "prisa";
      applyTypography();
      renderCurrentView();
    };
    byId("btn-mode-cafe").onclick = function () {
      state.mode = "cafe";
      applyTypography();
      renderCurrentView();
    };

    byId("btn-aa").onclick = function () {
      state.aaOpen = !state.aaOpen;
      setHidden(byId("aa-panel"), !state.aaOpen);
      byId("btn-aa").className = "pill-btn pill-compact" + (state.aaOpen ? " is-active" : "");
      syncTopPadding();
    };

    byId("btn-font-dec").onclick = function () {
      if (state.sizeIdx > 0) {
        state.sizeIdx--;
        applyTypography();
      }
    };
    byId("btn-font-inc").onclick = function () {
      if (state.sizeIdx < FONT_SIZES.length - 1) {
        state.sizeIdx++;
        applyTypography();
      }
    };
    byId("btn-font-serif").onclick = function () {
      state.fontFamily = "serif";
      applyTypography();
    };
    byId("btn-font-sans").onclick = function () {
      state.fontFamily = "sans";
      applyTypography();
    };

    byId("btn-refresh").onclick = function () {
      loadEditionData(true);
    };
    byId("btn-settings").onclick = openSettingsModal;
    byId("modal-close").onclick = closeModal;

    byId("btn-prev").onclick = stepBackward;
    byId("btn-next").onclick = stepForward;

    win.onscroll = function () {
      if (state.view === "article") {
        updateScrollProgress();
      }
    };
    win.onresize = function () {
      syncTopPadding();
      if (state.view === "article") {
        updateScrollProgress();
      }
    };

    doc.onkeydown = function (evt) {
      var e = evt || win.event;
      var code = e.keyCode || e.which;
      if (code === 27) {
        closeModal();
        return;
      }
      if (state.view !== "article") return;
      if (code === 39 || code === 34) {
        stepForward();
      } else if (code === 37 || code === 33) {
        stepBackward();
      }
    };

    /* Puente opcional para preview.html */
    win.addEventListener("message", function (evt) {
      if (evt && evt.data === "brujula:reload") {
        loadEditionData(true);
      }
    }, false);
  }

  function init() {
    var ui = readLS(STORAGE_UI, null);
    if (ui) {
      state.mode = ui.mode === "prisa" ? "prisa" : "cafe";
      state.fontFamily = ui.fontFamily === "sans" ? "sans" : "serif";
      if (typeof ui.sizeIdx === "number" && ui.sizeIdx >= 0 && ui.sizeIdx < FONT_SIZES.length) {
        state.sizeIdx = ui.sizeIdx;
      }
    }
    bindGlobalControls();
    applyTypography();
    loadEditionData(false);
  }

  if (doc.readyState === "loading") {
    doc.addEventListener("DOMContentLoaded", init, false);
  } else {
    init();
  }
})(window, document);
