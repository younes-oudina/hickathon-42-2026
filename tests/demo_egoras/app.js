(function () {
  "use strict";
  const D = window.EGORAS_DATA;
  const $ = (s, r = document) => r.querySelector(s);

  // ---------- state ----------
  const state = {
    mode: load("mode", "egoras"),          // "egoras" | "classic"
    reactions: load("agree", {}),          // postId -> agreement gauge -100..+100 (never shown publicly)
    positions: migratePositions(load("positions", {})), // egoraId -> position gauge -100 (contre) .. +100 (pour)
    myPosts: [],                           // posts written in this session
    openWhy: new Set(),
    search: ""
  };
  function migratePositions(o) {          // older versions stored "pour" | "contre" | "abs"
    const m = { pour: 60, contre: -60, abs: 0 };
    Object.keys(o).forEach(k => { if (typeof o[k] === "string") o[k] = m[o[k]]; if (typeof o[k] !== "number") delete o[k]; });
    return o;
  }
  function load(k, d) { try { const v = localStorage.getItem("egoras:" + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } }
  function save(k, v) { try { localStorage.setItem("egoras:" + k, JSON.stringify(v)); } catch (e) { /* private mode */ } }

  // ---------- icons ----------
  const P = {
    home: '<path d="M3 10.5 12 3l9 7.5V21h-6v-6H9v6H3z"/>',
    landmark: '<path d="M3 21h18M5 21V10M10 21V10M14 21V10M19 21V10M2 8.5 12 3l10 5.5z"/>',
    explore: '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.6v.4"/>',
    pen: '<path d="M4 20l4-1L19 8l-3-3L5 16zM14 7l3 3"/>',
    reply: '<path d="M20.5 12a8.5 8.5 0 0 1-12.3 7.6L3.5 21l1.3-4.4A8.5 8.5 0 1 1 20.5 12z"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    back: '<path d="M20 12H5m6-6-6 6 6 6"/>',
    heart: '<path d="M12 20s-7.5-4.6-7.5-10.2A4.2 4.2 0 0 1 12 7.3a4.2 4.2 0 0 1 7.5 2.5C19.5 15.4 12 20 12 20z"/>',
    repost: '<path d="M4 10V8a2 2 0 0 1 2-2h12l-3-3M20 14v2a2 2 0 0 1-2 2H6l3 3"/>',
    check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    cross: '<path d="M6 6l12 12M18 6 6 18"/>',
    circle: '<circle cx="12" cy="12" r="7.5"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.6a3.5 3.5 0 0 1 0 6.8M21.5 20a6.5 6.5 0 0 0-4-6"/>'
  };
  const icon = (n, cls = "") => `<svg class="ic ${cls}" viewBox="0 0 24 24" aria-hidden="true">${P[n]}</svg>`;
  const logo = `<svg viewBox="0 0 64 64" aria-hidden="true"><path d="M14 46h36M18 42V26M28 42V26M36 42V26M46 42V26M12 24l20-10 20 10z"/></svg>`;

  // ---------- lookups ----------
  const amendments = [];
  D.demogora.items.forEach(it => it.amendments.forEach(a => amendments.push(Object.assign({ item: it }, a))));
  function egoraById(id) {
    const e = D.egoras.find(x => x.id === id);
    if (e) return e;
    const a = amendments.find(x => x.id === id);
    if (a) return { id: a.id, cat: "demogora", kind: a.num, title: a.num + " · " + a.article, short: a.num, desc: a.summary, question: a.summary, amendment: a, members: a.n };
    return null;
  }
  const allPosts = () => state.myPosts.concat(D.posts);
  const catOf = id => D.categories.find(c => c.id === id);

  // ---------- ranking ----------
  // Egoras ranking (same as the server's app/diversity.py, explained in CALCULS.md):
  // 1) tone zone of coefs.png as a pre-criterion, 2) debate quality, 3) MMR opinion diversity.
  const ZONE = { v: 0.72, a: 0.50, rv: 0.20, ra: 0.25, decay: 0.75, floor: 0.2, gate: 0.3, bridgingGate: 0.3 };
  function zoneScore(p) {      // 1 inside the recommended ellipse (valence on 0..1), Gaussian decay outside
    const d = Math.hypot(((p.valence + 1) / 2 - ZONE.v) / ZONE.rv, (p.arousal - ZONE.a) / ZONE.ra);
    return d <= 1 ? 1 : Math.exp(-((d - 1) ** 2) / (2 * ZONE.decay ** 2));
  }
  const zoneWeight = p => ZONE.floor + (1 - ZONE.floor) * zoneScore(p);
  function components(p) {
    return { bridging: p.bridging, args: p.args, fresh: Math.exp(-p.ageH / 12) };
  }
  const W = { bridging: 0.50, args: 0.30, fresh: 0.20 };
  const quality = p => { const c = components(p); return Object.keys(W).reduce((s, k) => s + W[k] * c[k], 0); };
  const egorasScore = p => zoneWeight(p) * quality(p);
  const classicScore = p => p.engagement / Math.pow(p.ageH + 2, 0.8);
  const notBoosted = p => zoneScore(p) < ZONE.gate && p.bridging < ZONE.bridgingGate;

  const MMR_LAMBDA = 0.7, SIM_WIDTH = 40;
  function similarity(a, b) {   // opinion similarity of two authors from their gauges
    const g1 = postGauge(a), g2 = postGauge(b);
    if (g1 == null || g2 == null) return 0.5;
    return Math.exp(-(((g1 - g2) / SIM_WIDTH) ** 2) / 2);
  }
  function mmr(posts) {         // Maximal Marginal Relevance (Carbonell & Goldstein 1998)
    const pool = posts.slice(), chosen = [];
    const top = Math.max(...pool.map(egorasScore), 0) || 1;
    while (pool.length) {
      let bi = 0, bg = -Infinity;
      pool.forEach((p, i) => {
        const red = chosen.length ? Math.max(...chosen.map(s => similarity(p, s))) : 0;
        const g = MMR_LAMBDA * egorasScore(p) / top - (1 - MMR_LAMBDA) * red;
        if (g > bg) { bg = g; bi = i; }
      });
      chosen.push(pool.splice(bi, 1)[0]);
    }
    return chosen;
  }

  function rank(posts) {
    if (state.mode === "classic") return { top: posts.slice().sort((a, b) => classicScore(b) - classicScore(a)), low: [] };
    const mine = posts.filter(p => p.isNew), rest = posts.filter(p => !p.isNew);
    const top = mine.concat(mmr(rest.filter(p => !notBoosted(p))));
    const seen = new Set();
    top.forEach((p, i) => {     // remember which post brought a new opinion camp to the feed
      const g = postGauge(p);
      p._newCamp = null;
      if (g == null || p.isNew) return;
      const c = gaugeLabel(g);
      if (!seen.has(c) && i > 0) p._newCamp = c;
      seen.add(c);
    });
    return { top, low: rest.filter(notBoosted).sort((a, b) => egorasScore(b) - egorasScore(a)) };
  }

  function whyReasons(p) {
    const r = [];
    if (p.isNew) return ["Votre message : il apparaît d'abord pour vous, puis sera classé comme les autres quand il aura reçu des évaluations."];
    if (state.mode === "classic") {
      r.push(`Parce qu'il fait réagir : ${fmt(p.engagement)} interactions.`);
      if (zoneScore(p) < ZONE.gate) r.push("Les messages hostiles ou très agités génèrent plus d'interactions, donc le fil classique les pousse.");
      return r;
    }
    if (notBoosted(p)) {
      r.push("Non mis en avant : ton loin de la zone recommandée (très négatif ou très agité) et approuvé par un seul camp.");
      r.push("Il n'est pas supprimé : il reste public, sur le profil de son auteur et dans le fil chronologique.");
      return r;
    }
    if (p._newCamp) r.push(`Diversité des opinions : premier message « ${p._newCamp} » de ce fil.`);
    if (p.camps >= 3) r.push(`Jugé utile par des personnes de ${p.camps} camps qui sont d'habitude en désaccord.`);
    else if (p.camps === 2) r.push("Jugé utile par des personnes de 2 camps différents.");
    if (p.args >= 0.7) r.push("Argumenté : raisons explicites, exemples ou sources.");
    const z = zoneScore(p);
    if (z >= 0.999) r.push("Ton dans la zone recommandée : plutôt positif, énergie modérée.");
    else if (z >= 0.5) r.push("Ton proche de la zone recommandée.");
    else if (z < ZONE.gate) r.push("Ton loin de la zone recommandée, mais approuvé par plusieurs camps : il reste mis en avant.");
    if (p.media) r.push("Compte média labellisé : mêmes règles de classement que tout le monde, aucune priorité payée.");
    if (p.note) r.push("Une note de la communauté ajoute du contexte.");
    if (!r.length) r.push("Message récent dans une egora que vous suivez.");
    return r;
  }

  // ---------- tone "mirror" (stand-in for the team's valence/arousal model) ----------
  const NEG = ["honte", "nul", "idiot", "débile", "pourri", "voleur", "crève", "parasite", "traître", "scandale", "menteur", "mentir", "dégueulasse", "haine", "ridicule", "stupide", "con", "imbécile", "liberticide", "fric"];
  const POS = ["merci", "bravo", "bien", "bonne", "intéressant", "d'accord", "accord", "utile", "juste", "solide", "enthousiaste", "génial", "super", "content", "ravi", "espoir", "beau"];
  const ARG = ["parce que", "car ", "donc", "selon", "étude", "source", "rapport", "par exemple", "en effet", "cependant", "toutefois", "mais", "chiffre", "%", "d'après", "je propose", "compromis"];
  function scoreText(t) {
    const low = " " + t.toLowerCase() + " ";
    const words = Math.max(1, t.trim().split(/\s+/).length);
    const neg = NEG.filter(w => low.includes(w)).length;
    const pos = POS.filter(w => low.includes(w)).length;
    const arg = ARG.filter(w => low.includes(w)).length;
    const excl = (t.match(/!/g) || []).length;
    const letters = t.replace(/[^A-Za-zÀ-ÿ]/g, "");
    const caps = letters.length ? (t.replace(/[^A-ZÀ-Þ]/g, "").length / letters.length) : 0;
    const valence = Math.max(-1, Math.min(1, (pos - 1.6 * neg) / 3));
    const arousal = Math.max(0, Math.min(1, 0.2 + 0.08 * excl + 1.2 * caps + 0.12 * (neg + pos)));
    const args = Math.max(0, Math.min(1, 0.25 * arg + Math.min(words, 60) / 120));
    return { valence, arousal, args };
  }
  function mirrorMessage(s, len) {
    if (len < 8) return { cls: "", text: "Le miroir analyse le ton de votre message pendant que vous écrivez. Il ne bloque jamais rien." };
    const z = zoneScore(s);
    if (z < ZONE.gate) return { cls: "hot", text: "Votre ton est loin de la zone recommandée (très négatif ou très agité). Le message sera publié, mais peu mis en avant tant que plusieurs camps ne l'approuvent pas. Voulez-vous le reformuler ? Vous pouvez aussi publier tel quel." };
    if (s.args < 0.35) return { cls: "warn", text: "Ajouter une raison (« parce que… », un exemple, une source) aide les autres camps à vous lire." };
    if (z >= 0.999) return { cls: "good", text: "Ton dans la zone recommandée et argumenté. Ce type de message a le plus de chances d'être jugé utile par plusieurs camps." };
    return { cls: "good", text: "Ton proche de la zone recommandée, et argumenté." };
  }

  // ---------- helpers ----------
  function fmt(n) { return n >= 1000 ? (n / 1000).toFixed(1).replace(".0", "").replace(".", ",") + " k" : String(n); }
  function esc(s) { return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function hue(s) { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) % 360; return h; }
  function avatar(name, media, cls = "") {
    const ini = name.replace(/^L'/, "").replace(/[^A-Za-zÀ-ÿ]/g, "").slice(0, 1).toUpperCase();
    return `<span class="avatar${media ? " media" : ""} ${cls}" style="--h:${hue(name)}">${esc(ini)}</span>`;
  }
  const handle = name => "@" + name.normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^A-Za-z0-9_]/g, "").toLowerCase();
  function ago(h) { if (h < 0.05) return "à l'instant"; if (h < 1) return Math.max(1, Math.round(h * 60)) + " min"; return Math.round(h) + " h"; }
  const STANCE = { pour: "Pour", contre: "Contre", abs: "Abstention" };
  const STANCE_IC = { pour: "check", contre: "cross", abs: "circle" };

  // ---------- position gauge ("jauge") ----------
  // Instead of voting pour / contre / abstention, people place themselves on a scale:
  // -100 = fully contre, 0 = undecided, +100 = fully pour. Same scale to agree with a post.
  const GAUGE_CAMPS = [[-60, "Fortement contre"], [-21, "Plutôt contre"], [20, "Partagé·e"], [59, "Plutôt pour"], [100, "Fortement pour"]];
  const gaugeLabel = g => GAUGE_CAMPS.find(c => g <= c[0])[1];
  const gaugeStance = g => g == null ? null : g > 20 ? "pour" : g < -20 ? "contre" : "abs";
  const postGauge = p => p.gauge != null ? p.gauge : p.stance ? { pour: 60, contre: -60, abs: 0 }[p.stance] : null;
  const signed = g => (g > 0 ? "+" : "") + g;
  // Colours at gauge position g: --gc = the track colour (--g0 red .. --g2 beige .. --g4 green),
  // --gt = the same hue in its readable text shade (--contre .. --abs .. --pour).
  const mix = (a, b, g) => g < 0 ? `color-mix(in oklab, var(${a[0]}) ${-g}%, var(${a[1]}))` : `color-mix(in oklab, var(${b[0]}) ${g}%, var(${b[1]}))`;
  const gaugeVars = g => `--gc:${mix(["--g0", "--g2"], ["--g4", "--g2"], g)};--gt:${mix(["--contre", "--abs"], ["--pour", "--abs"], g)}`;
  const gaugeValue = (v, numberOnly) =>
    `<span class="gval" style="${gaugeVars(v)}">${numberOnly ? "" : gaugeLabel(v)}<b>${signed(v)}</b></span>`;
  function gaugeChip(g) {
    if (g == null) return "";
    return `<span class="gchip" style="${gaugeVars(g)}" title="Position de l'auteur sur la jauge : ${signed(g)}"><i class="gmini"><b style="--x:${(g + 100) / 2}%"></b></i>${gaugeLabel(g)}</span>`;
  }
  function gaugeSlider(name, value, opts = {}) {
    const set = value != null;
    const v = set ? value : 0;
    return `<div class="jauge ${set ? "" : "unset"} ${opts.small ? "small" : ""}" ${opts.attrs || ""}>
      ${opts.small ? "" : `<div class="jauge-ends"><span class="lc">Contre</span><span class="la">Partagé</span><span class="lp">Pour</span></div>`}
      <input type="range" name="${name}" min="-100" max="100" step="5" value="${v}" aria-label="${esc(opts.label || "Ma position")}" aria-valuetext="${set ? gaugeLabel(v) : "Pas encore positionné"}">
      <output class="jauge-val">${set ? gaugeValue(v, opts.numberOnly) : esc(opts.hint || "Glissez pour vous positionner")}</output>
    </div>`;
  }
  const shortTitle = e => e.short || e.title;

  // ---------- left nav ----------
  function renderLeftnav(route) {
    const isDg = route.view === "demogora" || (route.egora && route.egora.startsWith("dg-"));
    const item = (href, ic, label, active, extra = "") =>
      `<a class="lnav-item ${active ? "active" : ""}" href="${href}">${icon(ic)}<span class="lnav-label">${label}</span>${extra}</a>`;
    let html = `<a class="lnav-brand" href="#/accueil" aria-label="Egoras, accueil"><span class="brand-mark">${logo}</span><span class="brand-name">Egoras</span></a>`;
    html += `<div class="lnav-main">`;
    html += item("#/accueil", "home", "Accueil", route.view === "accueil");
    html += item("#/demogora", "landmark", "Demogora", isDg, `<span class="pill-today">Aujourd'hui</span>`);
    html += item("#/explorer", "explore", "Explorer", route.view === "explorer");
    html += item("apropos.html", "info", "À propos d'Egoras", false);
    html += `</div>`;
    html += `<button type="button" class="btn-post" data-action="compose">${icon("pen")}<span>Publier</span></button>`;

    html += `<div class="lnav-section"><div class="lnav-title">Mes egoras</div>`;
    D.categories.filter(c => c.id !== "demogora").forEach(c => {
      const list = D.egoras.filter(e => e.cat === c.id);
      html += `<div class="lnav-cat"><div class="lnav-cat-name"><span>${c.icon}</span>${esc(c.label)}</div>`;
      list.forEach(e => {
        html += `<a class="lnav-egora ${route.egora === e.id ? "active" : ""}" href="#/e/${e.id}" title="${esc(e.title)}"><span class="kind kind-${esc(e.kind.toLowerCase())}">${esc(e.kind)}</span><span class="t">${esc(e.title)}</span></a>`;
      });
      html += `</div>`;
    });
    html += `<a class="lnav-more" href="#/explorer">Voir toutes les egoras</a></div>`;

    html += `<div class="lnav-me">${avatar(D.me.pseudo)}<div><strong>${esc(D.me.pseudo)}</strong><small>Pseudonyme vérifié · identité jamais affichée</small></div></div>`;
    $("#leftnav").innerHTML = html;

    $("#bottomnav").innerHTML =
      item("#/accueil", "home", "Accueil", route.view === "accueil") +
      item("#/demogora", "landmark", "Demogora", isDg) +
      item("#/explorer", "explore", "Explorer", route.view === "explorer") +
      item("apropos.html", "info", "À propos", false);
  }

  // ---------- header (sticky, with feed tabs) ----------
  function renderHeader(route) {
    let title = "Accueil", sub = "", back = false, tabs = true;
    if (route.view === "demogora") { title = "Demogora"; sub = D.demogora.date; tabs = false; }
    if (route.view === "explorer") { title = "Explorer les egoras"; sub = "Chaque egora est un fil sur un sujet précis"; tabs = false; }
    if (route.view === "egora") {
      const e = egoraById(route.egora);
      if (e) { title = shortTitle(e); sub = e.amendment ? e.amendment.item.title : `${catOf(e.cat).label} · ${fmt(e.members)} membres`; back = true; }
    }
    $("#tl-header").innerHTML = `
      <div class="tl-title">
        ${back ? `<button type="button" class="icon-btn" data-action="back" aria-label="Retour">${icon("back")}</button>` : `<span class="tl-logo-mobile brand-mark">${logo}</span>`}
        <div><h1>${esc(title)}</h1>${sub ? `<small>${esc(sub)}</small>` : ""}</div>
      </div>
      ${tabs ? `<div class="tabs" role="tablist" aria-label="Type de fil">
          <button type="button" role="tab" data-mode="egoras" aria-selected="${state.mode === "egoras"}" class="${state.mode === "egoras" ? "active" : ""}"><span>Fil Egoras</span></button>
          <button type="button" role="tab" data-mode="classic" aria-selected="${state.mode === "classic"}" class="${state.mode === "classic" ? "active classic" : ""}"><span>Fil classique</span></button>
        </div>
        <div class="mode-note ${state.mode}">${state.mode === "classic"
          ? "<strong>Fil classique :</strong> mêmes messages, triés par engagement, compteurs de likes visibles. La colère monte."
          : "<strong>Fil Egoras :</strong> classé par ton, rapprochement et argumentation, puis diversifié entre les camps. Aucun compteur de likes."}</div>` : ""}`;
    document.body.dataset.mode = state.mode;
  }

  // ---------- post ----------
  function postCard(p) {
    const my = state.reactions[p.id];
    const e = egoraById(p.egora);
    const classic = state.mode === "classic";
    const open = state.openWhy.has(p.id);
    const c = components(p);
    const bars = `<div class="bar"><span>Zone de ton</span><i style="--v:${(zoneScore(p) * 100).toFixed(0)}%"></i><b>poids ${zoneWeight(p).toFixed(2)}</b></div>` +
      Object.keys(W).map(k => {
        const label = { bridging: "Rapprochement", args: "Argumentation", fresh: "Fraîcheur" }[k];
        return `<div class="bar"><span>${label}</span><i style="--v:${(c[k] * 100).toFixed(0)}%"></i><b>× ${W[k].toFixed(2)}</b></div>`;
      }).join("");
    return `
    <article class="post ${notBoosted(p) && !classic ? "dim" : ""} ${p.isNew ? "new" : ""}" data-id="${p.id}">
      ${avatar(p.author, p.media)}
      <div class="post-body">
        <div class="post-head">
          <strong class="name">${esc(p.author)}</strong>
          ${p.media ? `<span class="badge-media" title="Média labellisé">${icon("check")}</span><span class="tag media-tag">Média</span>` : ""}
          <span class="handle">${esc(handle(p.author))}</span>
          <span class="dot">·</span><span class="time">${ago(p.ageH)}</span>
        </div>
        <div class="post-context">
          ${gaugeChip(postGauge(p))}
          <a href="#/e/${e.id}" class="in-egora">dans ${esc(shortTitle(e))}</a>
        </div>
        <p class="text">${esc(p.text)}</p>
        ${p.note ? `<div class="cnote"><div class="cnote-head">${icon("users")} Note de la communauté</div><p>${esc(p.note.text)}</p><small>${esc(p.note.raters)}</small></div>` : ""}
        <div class="actions">
          <span class="act">${icon("reply")}<span>${p.replies}</span></span>
          ${classic
            ? `<span class="act heart">${icon("heart")}<span>${fmt(Math.round(p.engagement * 0.7))}</span></span>
               <span class="act repost">${icon("repost")}<span>${fmt(Math.round(p.engagement * 0.2))}</span></span>`
            : `<div class="act agree" title="Votre accord avec ce message (jamais affiché publiquement)"><span class="agree-q">D'accord ?</span>${gaugeSlider("agree", typeof my === "number" ? my : null, { small: true, numberOnly: true, label: "Mon accord avec ce message", hint: "—", attrs: `data-agree="${p.id}"` })}</div>`}
          <button type="button" class="act why-btn ${open ? "on" : ""}" data-why="${p.id}" aria-expanded="${open}">${icon("info")}<span>Pourquoi je vois ça ?</span></button>
        </div>
        ${open ? `<div class="why">
            <ul>${whyReasons(p).map(r => `<li>${esc(r)}</li>`).join("")}</ul>
            ${!classic && !p.isNew ? `<div class="bars">${bars}<div class="bar total"><span>Poids zone × qualité</span><b>${egorasScore(p).toFixed(2)}</b></div></div>
            <small>Ensuite le fil alterne les camps (diversité des opinions) : un message proche d'un camp déjà affiché plus haut descend un peu.</small>
            <small>Mesures du modèle : valence ${p.valence.toFixed(2)}, arousal ${p.arousal.toFixed(2)}, zone de ton ${zoneScore(p).toFixed(2)}.</small>` : ""}
          </div>` : ""}
      </div>
    </article>`;
  }

  function adCard(cat, i, inFeed = true) {
    const pool = D.ads.filter(a => a.cats.includes(cat));
    const list = pool.length ? pool : D.ads;
    const ad = list[i % list.length];
    return `<div class="ad ${inFeed ? "in-feed" : "panel"}">
      ${avatar(ad.brand, true, "ad-av")}
      <div class="post-body">
        <div class="post-head"><strong class="name">${esc(ad.brand)}</strong><span class="handle">${esc(ad.tag)}</span></div>
        <p class="text">${esc(ad.text)}</p>
        <div class="ad-foot"><span class="ad-label">Publicité contextuelle</span> Choisie selon l'egora, sans profilage. Les revenus n'influencent jamais le classement.</div>
      </div></div>`;
  }

  function feedHtml(posts, cat) {
    const { top, low } = rank(posts);
    let html = "";
    top.forEach((p, i) => {
      html += postCard(p);
      if (i === 2 || i === 8) html += adCard(cat || egoraById(p.egora).cat, i);
    });
    if (!top.length) html += `<p class="empty">Aucun message pour l'instant. Lancez le débat !</p>`;
    if (low.length) html += `<details class="lowfeed"><summary>Afficher ${low.length} message${low.length > 1 ? "s" : ""} non mis en avant <span>· toujours publics, jamais supprimés</span></summary>${low.map(postCard).join("")}</details>`;
    return `<div class="feed">${html}</div>`;
  }

  function thermo(posts) {
    const avg = posts.length ? posts.reduce((s, p) => s + zoneScore(p), 0) / posts.length : 1;   // mean tone-zone score
    const label = avg >= 0.7 ? "Ton constructif" : avg >= 0.4 ? "Ton mitigé" : "Ton tendu";
    return `<div class="thermo" title="Part du débat hors de la zone de ton recommandée (modèle valence/arousal)">
      <span>🌡️ ${label}</span><div class="gauge"><i style="--v:${((1 - avg) * 100).toFixed(0)}%"></i></div></div>`;
  }

  function composer(egoraId) {
    const pos = egoraId ? state.positions[egoraId] : undefined;
    const choices = D.egoras.map(e => `<option value="${e.id}">${esc(e.title)}</option>`).join("") +
      amendments.map(a => `<option value="${a.id}">Demogora · ${esc(a.num)}</option>`).join("");
    return `<form class="composer" data-egora="${egoraId || ""}">
      ${avatar(D.me.pseudo)}
      <div class="composer-body">
        ${egoraId ? "" : `<label class="where">Dans <select name="egora">${choices}</select></label>`}
        <textarea name="text" rows="2" maxlength="800" placeholder="Quel est votre argument ?"></textarea>
        <div class="mirror" aria-live="polite"><span>🪞</span><span class="mirror-text">Le miroir analyse le ton de votre message pendant que vous écrivez. Il ne bloque jamais rien.</span><span class="mirror-scores"></span></div>
        <div class="composer-bottom">
          <div class="stance-pick">${gaugeSlider("gauge", pos, { small: true, label: "Ma position", hint: "Ma position" })}</div>
          <button type="submit" class="btn-primary">Publier</button>
        </div>
      </div>
    </form>`;
  }

  // ---------- views ----------
  function viewHome() {
    const posts = allPosts();
    return `<a class="today-card" href="#/demogora">
        <span class="today-icon">${icon("landmark")}</span>
        <span><strong>Demogora · ${esc(D.demogora.date)}</strong><br>${D.demogora.items.length} points à l'ordre du jour de l'Assemblée, ${amendments.length} amendements et questions à débattre.</span>
        <span class="arrow">→</span>
      </a>
      ${composer(null)}
      ${thermo(posts)}
      ${feedHtml(posts)}`;
  }

  // Distribution of the citizens' gauge, in 5 camps from "fortement contre" to "fortement pour".
  function splitBar(s, a) {
    const hist = (a && a.hist) || [s.contre / 2, s.contre / 2, s.abs, s.pour / 2, s.pour / 2].map(Math.round);
    const avg = a && a.avg != null ? a.avg : Math.round(0.6 * (s.pour - s.contre));
    const max = Math.max(1, ...hist);
    return `<div class="dist" aria-label="Répartition sur la jauge : ${GAUGE_CAMPS.map((c, i) => c[1] + " " + hist[i] + " %").join(", ")}">
        ${hist.map((h, i) => `<div class="dcol c${i}" title="${GAUGE_CAMPS[i][1]} : ${h} %"><i style="--h:${(h / max * 100).toFixed(0)}%"></i><small>${h} %</small></div>`).join("")}
      </div>
      <div class="dist-axis"><span>Contre</span><span class="avg" style="--x:${(avg + 100) / 2}%">moyenne ${signed(avg)}</span><span>Pour</span></div>
      <div class="split-legend"><span class="lc">Contre ${s.contre} %</span><span class="la">Partagés ${s.abs} %</span><span class="lp">Pour ${s.pour} %</span></div>`;
  }

  // ---------- citizens' synthesis: best-argued messages of each group (no AI) ----------
  // An off-zone or argument-free message weighs little here (it still counts in the pour/contre split above).
  const synthWeight = p => zoneWeight(p) * p.args;
  const SYNTH_GROUPS = [
    ["pour", "Pour : les arguments les plus solides", "lp"],
    ["contre", "Contre : les arguments les plus solides", "lc"],
    ["neutre", "Partagés : ce qui les fait hésiter", "la"]
  ];
  const groupOf = p => ({ pour: "pour", contre: "contre", abs: "neutre" })[gaugeStance(postGauge(p))];
  function synthArgs(id, posts) {
    const positioned = posts.filter(p => !p.isNew && groupOf(p));
    const kept = positioned.filter(p => synthWeight(p) >= 0.15);
    const dropped = positioned.length - kept.length;
    const cut = t => t.length > 160 ? t.slice(0, 157) + "…" : t;
    const groups = SYNTH_GROUPS.map(([g, label, cls]) => {
      const best = kept.filter(p => groupOf(p) === g).sort((a, b) => synthWeight(b) - synthWeight(a)).slice(0, 2);
      return best.length ? `<div class="sa-group"><h4 class="${cls}">${label}</h4><ul>${best.map(p =>
        `<li><span>« ${esc(cut(p.text))} »</span><span class="sa-srcs"><button type="button" class="sa-src" data-goto="${p.id}" title="Voir le message">${esc(p.author)}</button></span></li>`).join("")}</ul></div>` : "";
    }).join("");
    const plural = (n, s, p) => n > 1 ? p : s;
    const foot = "Extraits des messages les plus argumentés de chaque groupe, classés par poids de la zone de ton × argumentation."
      + (dropped ? ` ${dropped} message${plural(dropped, "", "s")} très virulent${plural(dropped, "", "s")} ou sans argument ${plural(dropped, "n'apparaît", "n'apparaissent")} pas ici, mais ${plural(dropped, "compte", "comptent")} dans la répartition.` : "");
    return groups ? `<div class="sa">${groups}<small>${foot}</small></div>` : "";
  }

  function viewDemogora() {
    const d = D.demogora;
    return `<section class="dg-intro">
        <p>${esc(d.seance)}. Chaque amendement a sa propre egora : débattez-en, puis prenez position. La synthèse est transmise aux député·es avant le vote, pour les aider à mieux représenter la Nation.</p>
      </section>
      ${d.items.map(it => `
        <section class="agenda">
          <div class="agenda-head"><span class="agenda-time">${esc(it.time)}</span><div><h2>${esc(it.title)}</h2><div class="stage">${esc(it.stage)}</div></div></div>
          ${it.amendments.map(a => {
            const my = state.positions[a.id];
            const count = allPosts().filter(p => p.egora === a.id).length;
            return `<a class="amend" href="#/e/${a.id}">
              <div class="amend-top"><strong>${esc(a.num)}</strong><span class="muted">· ${esc(a.article)}</span>${my != null ? `<span class="stance s-${gaugeStance(my)}">Vous : ${gaugeLabel(my)} (${signed(my)})</span>` : `<span class="todo">Placez-vous sur la jauge</span>`}</div>
              <p>${esc(a.summary)}</p>
              ${splitBar(a.split, a)}
              <div class="amend-foot">${fmt(a.n)} positions citoyennes · ${count} arguments <span class="go">Débattre →</span></div>
            </a>`;
          }).join("")}
        </section>`).join("")}`;
  }

  function viewExplorer() {
    return `<div class="explore">${D.categories.filter(c => c.id !== "demogora").map(c => `
      <section class="explore-cat"><h2>${c.icon} ${esc(c.label)}</h2>
        ${D.egoras.filter(e => e.cat === c.id).map(e => `<a class="explore-item" href="#/e/${e.id}">
          <div><span class="kind kind-${esc(e.kind.toLowerCase())}">${esc(e.kind)}</span><strong>${esc(e.title)}</strong></div>
          <p>${esc(e.desc)}</p><small>${fmt(e.members)} membres · ${allPosts().filter(p => p.egora === e.id).length} arguments</small></a>`).join("")}
      </section>`).join("")}
      <section class="explore-cat"><h2>Bientôt</h2><p class="muted pad">Économie, Sport, Littérature, Europe…</p></section></div>`;
  }

  function viewEgora(id) {
    const e = egoraById(id);
    if (!e) return `<p class="empty">Cette egora n'existe pas.</p>`;
    const posts = allPosts().filter(p => p.egora === id);
    const cat = catOf(e.cat);
    const my = state.positions[id];
    const a = e.amendment;
    return `<section class="egora-head ${a ? "dg" : ""}">
        <div class="banner" style="--h:${hue(e.id)}"><span>${cat.icon}</span></div>
        <div class="egora-info">
          <div class="kicker"><span class="kind kind-${esc((a ? "amendement" : e.kind).toLowerCase())}">${esc(a ? "Amendement" : e.kind)}</span> ${esc(cat.label)}</div>
          <h2>${esc(e.title)}</h2>
          <p>${esc(e.desc)}</p>
          <div class="position">
            <span class="q">${a ? "Votre position sur cet amendement" : "Votre position : « " + esc(e.question) + " »"}</span>
            ${gaugeSlider("position", my, { label: "Ma position sur la jauge", attrs: 'data-position="1"' })}
            ${my != null ? `<button type="button" class="link-btn" data-action="clear-pos">Retirer ma position</button>` : ""}
          </div>
          ${a ? `<div class="synth"><div class="synth-head">${icon("landmark")} Synthèse citoyenne transmise aux député·es</div>${splitBar(a.split, a)}
            ${synthArgs(id, posts)}
            <small>${fmt(a.n)} positions de pseudonymes vérifiés. Ce n'est pas un sondage représentatif : c'est un signal, publié avec les meilleurs arguments de chaque camp.</small></div>` : ""}
        </div>
      </section>
      ${composer(id)}
      ${thermo(posts)}
      ${feedHtml(posts, e.cat)}`;
  }

  // ---------- right column ----------
  function renderRightcol(route) {
    let html = `<div class="search">${icon("search")}<input type="search" id="search" placeholder="Chercher une egora" value="${esc(state.search)}" autocomplete="off"></div><div id="search-results"></div>`;
    const id = route.egora;
    if (id) {
      const posts = allPosts().filter(p => p.egora === id && postGauge(p) != null && !p.isNew);
      const myG = state.positions[id];
      const my = myG == null ? null : gaugeStance(myG);
      const best = s => posts.filter(p => gaugeStance(postGauge(p)) === s).sort((a, b) => egorasScore(b) - egorasScore(a))[0];
      if (my && my !== "abs") {
        const other = my === "pour" ? "contre" : "pour";
        const b = best(other);
        if (b) html += `<div class="panel steel"><h3>Le meilleur argument de l'autre camp</h3><p class="panel-sub">Vous êtes « ${gaugeLabel(myG).toLowerCase()} ». Voici l'argument « ${STANCE[other].toLowerCase()} » le plus apprécié par plusieurs camps.</p>
          <blockquote>${esc(b.text)}</blockquote><cite>${esc(b.author)}</cite></div>`;
      } else {
        const bp = best("pour"), bc = best("contre");
        html += `<div class="panel steel"><h3>Les meilleurs arguments de chaque camp</h3><p class="panel-sub">Placez-vous sur la jauge pour voir l'argument adverse le plus solide.</p>
          ${bp ? `<div class="mini"><span class="stance s-pour">Pour</span><p>${esc(bp.text.slice(0, 150))}…</p></div>` : ""}
          ${bc ? `<div class="mini"><span class="stance s-contre">Contre</span><p>${esc(bc.text.slice(0, 150))}…</p></div>` : ""}</div>`;
      }
    } else {
      html += `<div class="panel"><h3>Egoras sereines du moment</h3>
        ${D.egoras.slice().sort((a, b) => b.members - a.members).slice(0, 4).map(e => `<a class="trend" href="#/e/${e.id}"><small>${esc(catOf(e.cat).label)} · ${esc(e.kind)}</small><strong>${esc(e.title)}</strong><small>${fmt(e.members)} membres</small></a>`).join("")}
        <a class="panel-more" href="#/explorer">Voir plus</a></div>`;
    }
    html += `<div class="panel algo"><h3>Comment est classé ce fil ?</h3>
      ${state.mode === "classic"
        ? `<p>Fil classique : tri par <strong>engagement</strong> (likes, partages, réponses). C'est ce que font la plupart des réseaux : la colère fait réagir, donc elle monte.</p>`
        : `<p class="formula">1. zone de ton (valence, arousal)<br>2. qualité = 0,50 · rapprochement<br>&nbsp;&nbsp;+ 0,30 · argumentation<br>&nbsp;&nbsp;+ 0,20 · fraîcheur<br>score = (0,2 + 0,8 · zone) × qualité<br>3. diversité : on alterne les camps</p>
           <p>La <strong>zone de ton</strong> vient du modèle valence/arousal : plutôt positif, énergie modérée. Un message hors zone et approuvé par un seul camp n'est pas poussé, mais rien n'est supprimé. Puis le fil alterne les positions de la jauge pour montrer plusieurs opinions.</p>`}
    </div>`;
    html += adCard(id ? egoraById(id).cat : "philosophie", 1, false);
    html += `<div class="rc-footer"><a href="apropos.html">Qu'est-ce qu'Egoras ?</a> · <span>Démo, données fictives</span> · <span>Hi!ckathon #7</span></div>`;
    $("#rightcol").innerHTML = html;
    renderSearch();
  }
  function renderSearch() {
    const box = $("#search-results");
    if (!box) return;
    const q = state.search.trim().toLowerCase();
    if (!q) { box.innerHTML = ""; return; }
    const hits = D.egoras.concat(amendments.map(a => egoraById(a.id))).filter(e => (e.title + " " + e.desc).toLowerCase().includes(q)).slice(0, 6);
    box.innerHTML = `<div class="panel results">${hits.length ? hits.map(e => `<a class="trend" href="#/e/${e.id}"><strong>${esc(e.title)}</strong><small>${esc(catOf(e.cat).label)}</small></a>`).join("") : `<p class="muted">Aucune egora trouvée.</p>`}</div>`;
  }

  // ---------- routing ----------
  function parseRoute() {
    const h = location.hash.replace(/^#\/?/, "");
    if (h.startsWith("e/")) return { view: "egora", egora: h.slice(2) };
    if (h === "demogora" || h === "explorer") return { view: h };
    return { view: "accueil" };
  }
  function render(keepScroll) {
    const route = parseRoute();
    const y = window.scrollY;
    renderLeftnav(route);
    renderHeader(route);
    $("#main").innerHTML = route.view === "egora" ? viewEgora(route.egora)
      : route.view === "demogora" ? viewDemogora()
      : route.view === "explorer" ? viewExplorer() : viewHome();
    renderRightcol(route);
    if (keepScroll) window.scrollTo(0, y);
  }

  // ---------- events ----------
  document.addEventListener("click", ev => {
    const t = ev.target.closest("button");
    if (!t) return;
    if (t.dataset.mode) { state.mode = t.dataset.mode; save("mode", state.mode); render(true); return; }
    if (t.dataset.goto) {   // synthesis source -> scroll to the message and flash it
      const el = $(`.post[data-id="${t.dataset.goto}"]`);
      if (!el) return;
      const low = el.closest("details");
      if (low) low.open = true;
      el.scrollIntoView({ behavior: "smooth", block: "center" });
      el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
      return;
    }
    if (t.dataset.action === "back") { history.length > 1 ? history.back() : (location.hash = "#/accueil"); return; }
    if (t.dataset.action === "compose") {
      let ta = $(".composer textarea");
      if (!ta) { location.hash = "#/accueil"; setTimeout(() => { const x = $(".composer textarea"); x && x.focus(); }, 50); return; }
      ta.scrollIntoView({ behavior: "smooth", block: "center" }); ta.focus(); return;
    }
    if (t.dataset.why) { const id = +t.dataset.why; state.openWhy.has(id) ? state.openWhy.delete(id) : state.openWhy.add(id); render(true); return; }
    if (t.dataset.action === "clear-pos") {
      delete state.positions[parseRoute().egora];
      save("positions", state.positions); render(true); return;
    }
  });

  // Live label while dragging a gauge; the value is saved on "change" (when released).
  function syncGauge(input) {
    const box = input.closest(".jauge"), v = +input.value;
    box.classList.remove("unset");
    input.setAttribute("aria-valuetext", gaugeLabel(v));
    $(".jauge-val", box).innerHTML = gaugeValue(v, box.classList.contains("small") && box.dataset.agree);
    box.style.setProperty("--x", (v + 100) / 2 + "%");
  }
  document.addEventListener("change", ev => {
    const el = ev.target;
    if (el.type !== "range") return;
    const box = el.closest(".jauge");
    if (box.dataset.agree) { state.reactions[box.dataset.agree] = +el.value; save("agree", state.reactions); return; }
    if (box.dataset.position) { state.positions[parseRoute().egora] = +el.value; save("positions", state.positions); render(true); }
  });

  document.addEventListener("input", ev => {
    if (ev.target.type === "range" && ev.target.closest(".jauge")) { syncGauge(ev.target); return; }
    if (ev.target.id === "search") { state.search = ev.target.value; renderSearch(); return; }
    if (ev.target.name !== "text") return;
    const form = ev.target.closest(".composer");
    const t = ev.target.value;
    showMirror(form, t, scoreText(t));
    ev.target.style.height = "auto"; ev.target.style.height = ev.target.scrollHeight + "px";
    // When served by the Egoras server, ask the real model (POST /api/score) after a short pause.
    clearTimeout(form._scoreTimer);
    form._scoreTimer = setTimeout(() => apiScore(t).then(s => { if (s && form.text.value === t) showMirror(form, t, s); }), 250);
  });

  function showMirror(form, t, s) {
    const m = mirrorMessage(s, t.trim().length);
    const box = $(".mirror", form);
    box.className = "mirror " + m.cls;
    $(".mirror-text", box).textContent = m.text;
    $(".mirror-scores", box).textContent = t.trim().length >= 8 ? `valence ${s.valence.toFixed(2)} · arousal ${s.arousal.toFixed(2)}${s.model ? " · modèle" : ""}` : "";
  }
  // The model's tone for a text, or null when there is no server (static demo).
  const scoreCache = {};
  let apiDown = location.protocol === "file:";
  function apiScore(text) {
    if (apiDown || text.trim().length < 8) return Promise.resolve(null);
    if (scoreCache[text]) return Promise.resolve(scoreCache[text]);
    return fetch("/api/score", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) })
      .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(j => (scoreCache[text] = { valence: j.valence, arousal: j.arousal, args: j.args, model: j.scorer }))
      .catch(() => { apiDown = true; return null; });
  }

  document.addEventListener("submit", ev => {
    if (!ev.target.classList.contains("composer")) return;
    ev.preventDefault();
    const f = ev.target;
    const text = f.text.value.trim();
    if (!text) { f.text.focus(); return; }
    const egora = f.dataset.egora || f.egora.value;
    const gBox = f.querySelector('.jauge');
    const gauge = gBox && !gBox.classList.contains("unset") ? +f.gauge.value : null;
    const stance = gaugeStance(gauge);
    const local = scoreText(text), api = scoreCache[text];
    const s = api ? { valence: api.valence, arousal: api.arousal, args: local.args } : local;
    state.myPosts.unshift({
      id: 1000 + state.myPosts.length, egora, author: D.me.pseudo, stance, gauge,
      text, valence: s.valence, arousal: s.arousal, args: s.args, bridging: 0, camps: 0, engagement: 0, replies: 0, ageH: 0.01, isNew: true
    });
    if (gauge != null) { state.positions[egora] = gauge; save("positions", state.positions); }
    render(true);
  });

  window.addEventListener("hashchange", () => { state.openWhy.clear(); render(false); window.scrollTo(0, 0); });
  render(false);
})();
