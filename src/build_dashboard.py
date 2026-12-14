"""Sprint 7 — Tableau de bord de détection (HTML autonome).

Produit livrables/tableau_de_bord.html : un seul fichier, sans dépendance ni appel réseau,
à ouvrir dans un navigateur. Toutes les valeurs viennent de outputs/tables/.

Licence des données : fichier à usage interne, à ne pas publier en ligne (contrat ExactData).

Usage : .venv\\Scripts\\python.exe -m src.build_dashboard
"""
from __future__ import annotations

import json

import pandas as pd

from src.config import OUT_TABLES, ROOT

OUT = ROOT / "livrables" / "tableau_de_bord.html"
DATE = "6 décembre 2026"
COPYRIGHT = "Copyright © 2011 ExactData, LLC, All Rights Reserved."

# (clé dans les tables, libellé affiché, table des délais, table d'évaluation)
SETUPS = [
    ("Règles critiques (réf. Sprint 3)", "Règles critiques (3)", "s4", "s4"),
    ("Règles critiques + moyennes (réf. Sprint 3)", "Règles critiques + moyennes (6)", "s4", "s4"),
    ("Toutes les règles", "Toutes les règles (11)", "s3", "s3"),
    ("UEBA statistique — 5/jour", "UEBA statistique, 5 / jour", "s4", "s4"),
    ("UEBA Isolation Forest — 5/jour", "UEBA Isolation Forest, 5 / jour", "s4", "s4"),
    ("Hybride : critiques + UEBA statistique — 1/jour", "Hybride : critiques + UEBA, 1 / jour", "s4", "s4"),
    ("Hybride : critiques + UEBA statistique — 5/jour", "Hybride : critiques + UEBA, 5 / jour", "s4", "s4"),
]
ROLES = {
    "Accountant": "Comptable", "AdministrativeAssistant": "Assistant administratif",
    "AdministrativeStaff": "Personnel administratif", "AssemblySupervisor": "Chef d'atelier", "Attorney": "Juriste",
    "ChiefEngineer": "Ingénieur en chef", "ComputerProgrammer": "Programmeur", "ComputerScientist": "Informaticien",
    "ComputerTrainer": "Formateur informatique", "Director": "Directeur", "ElectricalEngineer": "Ingénieur électricien",
    "Engineer": "Ingénieur", "FieldServiceEngineer": "Ingénieur de terrain", "FinancialAnalyst": "Analyste financier",
    "HardwareEngineer": "Ingénieur matériel", "HealthSafetyEngineer": "Ingénieur hygiène et sécurité",
    "HumanResourceSpecialist": "Chargé RH", "ITAdmin": "Administrateur IT", "IndustrialEngineer": "Ingénieur industriel",
    "InstructionalCoordinator": "Coordinateur pédagogique", "LabManager": "Responsable de laboratoire",
    "ManagementTrainer": "Formateur management", "Manager": "Manager", "MaterialsEngineer": "Ingénieur matériaux",
    "Mathematician": "Mathématicien", "MechanicalEngineer": "Ingénieur mécanicien", "Nurse": "Infirmier",
    "NursePractitioner": "Infirmier praticien", "Physicist": "Physicien", "President": "Président",
    "ProductionLineWorker": "Opérateur de production", "PurchasingClerk": "Acheteur", "Salesman": "Commercial",
    "Scientist": "Scientifique", "SecurityGuard": "Agent de sécurité", "SoftwareEngineer": "Ingénieur logiciel",
    "Statistician": "Statisticien", "SystemsEngineer": "Ingénieur systèmes", "TechnicalTrainer": "Formateur technique",
    "Technician": "Technicien", "TestEngineer": "Ingénieur de test", "VicePresident": "Vice-président"}


def t(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT_TABLES / f"{name}.csv")


def build_data() -> dict:
    inv, vt = t("s1_inventaire_sources"), t("s1_verite_terrain_resume")
    ev = {"s3": t("s3_eval_regles").set_index("detection"), "s4": t("s4_eval_ueba").set_index("detection")}
    dl = {"s3": t("s3_delai_detection"), "s4": t("s4_delai_detection")}
    det = t("s4_classement_detail")
    role = det.set_index("user").role

    # Insiders : identité, scénario, période des faits (clé de réponses, évaluation uniquement)
    base = dl["s4"][dl["s4"].detection == SETUPS[0][0]][["user", "scenario", "debut", "duree_activite_jours"]]
    rank = det.set_index("user").rang_if
    insiders = [{"user": r.user, "scenario": int(r.scenario), "debut": r.debut, "duree": int(r.duree_activite_jours),
                 "role": ROLES.get(role.get(r.user, ""), role.get(r.user, "—")),
                 "rang": None if pd.isna(rank.get(r.user)) else int(rank.get(r.user))}
                for r in base.sort_values(["scenario", "debut", "user"]).itertuples()]

    setups = []
    for key, label, dsrc, esrc in SETUPS:
        e = ev[esrc].loc[key]
        d = dl[dsrc][dl[dsrc].detection == key].set_index("user")
        assert len(d) == len(insiders), key
        setups.append({"key": key, "label": label, "alertes_jour": round(float(e.alertes_par_jour), 2),
                       "personnes": int(e.utilisateurs_signales),
                       "delais": {u: (None if pd.isna(x) else int(x)) for u, x in d.delai_jours.items()}})

    F, R = t("s6_constats"), t("s6_recommandations")
    findings = [{"id": f.id, "titre": f.titre, "domaine": f.domaine, "p": int(f.proba), "i": int(f.impact_note),
                 "score": int(f.score), "niveau": f.niveau, "pc": int(f.proba_cible), "ic": int(f.impact_cible),
                 "score_cible": int(f.score_cible), "niveau_cible": f.niveau_cible, "recos": f.recommandations}
                for f in F.itertuples()]
    recos = [{"id": r.id, "titre": r.titre, "porteur": r.porteur, "horizon": r.horizon, "debut": int(r.debut),
              "fin": int(r.fin), "indicateur": r.indicateur} for r in R.itertuples()]

    top = det.head(20)
    top_users = [{"rang": int(r.rang_if), "user": r.user, "role": ROLES.get(r.role, r.role),
                  "jour": r.jour_max_stat, "explication": r.explication_jour_max if isinstance(r.explication_jour_max, str) else "",
                  "crit": int(r.jours_alerte_critique), "moy": int(r.jours_alerte_moyenne),
                  "scenario": None if pd.isna(r.scenario_cle) else int(r.scenario_cle)} for r in top.itertuples()]

    hyb = ev["s4"].loc["Hybride : critiques + UEBA statistique — 5/jour"]
    crit = ev["s4"].loc["Règles critiques (réf. Sprint 3)"]
    meta = {"date": DATE, "debut": inv.debut.min()[:10], "fin": inv.fin.max()[:10],
            "evenements": int(inv.lignes.sum()), "collaborateurs": 1000, "insiders": int(vt.insiders.sum()),
            "classes": int(len(det)),
            "hyb_detectes": int(hyb.insiders_detectes_sur_jour_malveillant), "hyb_alertes": round(float(hyb.alertes_par_jour), 1),
            "crit_detectes": int(crit.insiders_detectes_sur_jour_malveillant), "crit_alertes": round(float(crit.alertes_par_jour), 1),
            "copyright": COPYRIGHT}
    return {"meta": meta, "insiders": insiders, "setups": setups, "findings": findings, "recos": recos,
            "top": top_users}


HTML = r"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DATACORP — Tableau de bord de détection des menaces internes</title>
<style>
:root {
  color-scheme: light;
  --page: #f9f9f9; --surface-1: #ffffff; --text-primary: #191919; --text-secondary: #666666;
  --grid: #e7e7e7; --axis: #c2c2c2; --border: rgba(11,11,11,0.10); --wash: #f2f6fc;
  --series-1: #257de0; --series-1-hover: #1b64be;
  --good: #0aac23; --warning: #fbb315; --serious: #f18a59; --critical: #dc3c3d;
  --good-wash: rgba(10,172,35,0.16); --warning-wash: rgba(251,179,21,0.22);
  --serious-wash: rgba(241,138,89,0.24); --critical-wash: rgba(220,60,61,0.20);
  --ok-text: #006c10;
}
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) {
    color-scheme: dark;
    --page: #0b0b0b; --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c;
    --grid: #303030; --axis: #474747; --border: rgba(255,255,255,0.10); --wash: #1f2733;
    --series-1: #338ced; --series-1-hover: #6aabf1; --ok-text: #53c556;
    --good-wash: rgba(10,172,35,0.22); --warning-wash: rgba(251,179,21,0.20);
    --serious-wash: rgba(241,138,89,0.22); --critical-wash: rgba(220,60,61,0.26);
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #0b0b0b; --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c;
  --grid: #303030; --axis: #474747; --border: rgba(255,255,255,0.10); --wash: #1f2733;
  --series-1: #338ced; --series-1-hover: #6aabf1; --ok-text: #53c556;
  --good-wash: rgba(10,172,35,0.22); --warning-wash: rgba(251,179,21,0.20);
  --serious-wash: rgba(241,138,89,0.22); --critical-wash: rgba(220,60,61,0.26);
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--page); color: var(--text-primary);
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1180px; margin: 0 auto; padding: 24px 20px 48px; }
header.top { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; }
h1 { font-size: 22px; margin: 0 0 4px; }
h2 { font-size: 17px; margin: 32px 0 4px; }
.sub, .note { color: var(--text-secondary); }
.note { font-size: 12px; }
button { font: inherit; color: var(--text-primary); background: var(--surface-1); border: 1px solid var(--border);
  border-radius: 6px; padding: 5px 10px; cursor: pointer; }
button:hover { background: var(--wash); }
button[aria-pressed="true"] { border-color: var(--series-1); box-shadow: inset 0 0 0 1px var(--series-1); font-weight: 600; }
button:focus-visible, [tabindex]:focus-visible { outline: 2px solid var(--series-1); outline-offset: 2px; }
.card { background: var(--surface-1); border: 1px solid var(--border); border-radius: 10px; padding: 16px 18px; }
.card h3 { font-size: 15px; margin: 0 0 2px; }
.card-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 12px; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 860px) { .grid2 { grid-template-columns: 1fr; } }
.kpis { display: grid; grid-template-columns: 1.6fr repeat(4, 1fr); gap: 12px; margin-top: 18px; }
@media (max-width: 960px) { .kpis { grid-template-columns: 1fr 1fr; } }
.tile .label { color: var(--text-secondary); font-size: 13px; }
.tile .value { font-size: 28px; font-weight: 600; margin-top: 4px; }
.tile .detail { color: var(--text-secondary); font-size: 12.5px; margin-top: 2px; }
.tile.hero .value { font-size: 52px; line-height: 1.05; }
.filters { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin: 10px 0 14px; }
.filters .lbl { color: var(--text-secondary); margin-right: 4px; }
/* barres horizontales */
.bars { display: grid; grid-template-columns: minmax(170px, 34%) 1fr; row-gap: 10px; column-gap: 12px; align-items: center; }
.bars .rl { font-size: 13px; }
.bars .rl small { display: block; color: var(--text-secondary); font-size: 11.5px; }
.track { position: relative; height: 26px; }
.track .gl { position: absolute; top: -4px; bottom: -4px; width: 1px; background: var(--grid); }
.track .gl.base { background: var(--axis); }
.bar { position: absolute; left: 0; top: 5px; height: 16px; background: var(--series-1); border-radius: 0 4px 4px 0;
  cursor: default; }
.bar:hover, .bar:focus-visible { background: var(--series-1-hover); }
.bar-hit { position: absolute; left: 0; right: 0; top: 0; bottom: 0; }
.bar-val { position: absolute; top: 4px; font-size: 12.5px; font-weight: 600; white-space: nowrap; font-variant-numeric: tabular-nums; }
.ref { position: absolute; top: -8px; bottom: -8px; width: 0; border-left: 2px solid var(--text-secondary); }
.axis { display: grid; grid-template-columns: minmax(170px, 34%) 1fr; column-gap: 12px; margin-top: 6px; }
.axis .ticks { position: relative; height: 16px; font-size: 11px; color: var(--text-secondary); font-variant-numeric: tabular-nums; }
.axis .ticks span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
.axis .ticks span:last-child { transform: translateX(-100%); }
.ref-label { font-size: 11.5px; color: var(--text-secondary); margin-top: 6px; }
/* matrice des risques */
.matrix { display: grid; grid-template-columns: 92px repeat(4, 1fr); grid-template-rows: repeat(4, minmax(62px, auto)) 34px; gap: 3px; }
.mcell { border-radius: 6px; padding: 5px; display: flex; flex-wrap: wrap; gap: 4px; align-content: flex-start; }
.mrow, .mcol { font-size: 11.5px; color: var(--text-secondary); display: flex; align-items: center; }
.mcol { justify-content: center; text-align: center; }
.chip { background: var(--surface-1); border: 1px solid var(--border); border-radius: 999px; padding: 1px 8px;
  font-size: 12px; font-weight: 600; cursor: default; }
.chip:hover, .chip:focus-visible { box-shadow: 0 0 0 2px var(--series-1); }
.legend { display: flex; flex-wrap: wrap; gap: 14px; margin-top: 10px; font-size: 12px; color: var(--text-secondary); }
.legend .sw { display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 5px; vertical-align: -2px; }
/* tableaux */
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th { text-align: left; font-weight: 600; color: var(--text-secondary); font-size: 12px; border-bottom: 1px solid var(--axis); padding: 6px 8px; }
td { border-bottom: 1px solid var(--grid); padding: 6px 8px; vertical-align: top; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
td.nw { white-space: nowrap; }
.scroll { max-height: 420px; overflow: auto; }
.badge { white-space: nowrap; font-weight: 600; }
.badge .ic { display: inline-block; width: 1.1em; text-align: center; margin-right: 3px; }
.ic.Critique { color: var(--critical); } .ic.Élevé { color: var(--serious); }
.ic.Moyen { color: var(--warning); } .ic.Faible { color: var(--good); }
.miss { color: var(--text-secondary); }
.hit { font-weight: 600; }
.tag { display: inline-block; border: 1px solid var(--border); border-radius: 4px; padding: 0 6px; font-size: 12px; }
.table-view { margin-top: 12px; }
.hidden { display: none; }
/* infobulle */
#tip { position: fixed; z-index: 10; pointer-events: none; background: var(--surface-1); color: var(--text-primary);
  border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; font-size: 12.5px; max-width: 320px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.15); }
#tip .v { font-weight: 700; font-size: 14px; }
#tip .k { color: var(--text-secondary); }
footer { margin-top: 36px; color: var(--text-secondary); font-size: 12px; border-top: 1px solid var(--grid); padding-top: 12px; }
@media print { button, .filters button { display: none; } .card { break-inside: avoid; } }
</style>
</head>
<body>
<main>
  <header class="top">
    <div>
      <h1>DATACORP — Tableau de bord de détection des menaces internes</h1>
      <div class="sub" id="subtitle"></div>
    </div>
    <button id="theme" type="button" aria-label="Changer de thème">Thème sombre</button>
  </header>

  <section class="kpis" id="kpis" aria-label="Indicateurs clés"></section>

  <h2>Risques</h2>
  <div class="sub">Onze constats cotés Probabilité × Impact (1 à 4). Survolez un identifiant pour son intitulé.</div>
  <div class="grid2" style="margin-top:12px">
    <div class="card">
      <div class="card-head">
        <div><h3>Carte des risques</h3><div class="note" id="matrix-sub"></div></div>
        <div role="group" aria-label="Situation">
          <button type="button" data-view="now" aria-pressed="true">Aujourd'hui</button>
          <button type="button" data-view="target" aria-pressed="false">Cible à 24 mois</button>
        </div>
      </div>
      <div class="matrix" id="matrix" role="img" aria-label="Carte des risques"></div>
      <div class="legend" id="matrix-legend"></div>
    </div>
    <div class="card">
      <div class="card-head"><div><h3>Registre des constats</h3><div class="note">Trié par score actuel ; la vue tableau de la carte.</div></div></div>
      <div class="scroll"><table id="register"></table></div>
    </div>
  </div>

  <div class="card" style="margin-top:16px">
    <div class="card-head"><div><h3>Mesures immédiates</h3><div class="note">Recommandations à lancer dans les 6 premiers mois (quick wins).</div></div></div>
    <table id="quickwins"></table>
  </div>

  <h2>Priorisation des enquêtes</h2>
  <div class="sub">Les 20 collaborateurs au score UEBA Isolation Forest le plus élevé sur la période, avec le jour le plus atypique et son explication.</div>
  <div class="card" style="margin-top:12px">
    <div class="scroll"><table id="top"></table></div>
    <div class="note" style="margin-top:8px">La colonne « Clé de réponses » sert uniquement à l'évaluation de l'audit ; un analyste ne la connaîtrait pas.</div>
  </div>

  <h2>Détection simulée</h2>
  <div class="sub">Ce que chaque dispositif aurait détecté avec les journaux existants (un insider est détecté si une alerte tombe un jour d'acte malveillant). Le filtre s'applique à toute la section.</div>
  <div class="filters" role="group" aria-label="Scénario de menace" id="filters">
    <span class="lbl">Scénario :</span>
  </div>
  <div class="grid2">
    <div class="card">
      <div class="card-head">
        <div><h3>Insiders détectés</h3><div class="note" id="det-sub"></div></div>
        <button type="button" class="tv" data-target="det">Tableau</button>
      </div>
      <div id="det-chart"></div>
      <div id="det-table" class="table-view hidden"></div>
    </div>
    <div class="card">
      <div class="card-head">
        <div><h3>Délai médian de détection</h3><div class="note" id="delay-sub"></div></div>
        <button type="button" class="tv" data-target="delay">Tableau</button>
      </div>
      <div id="delay-chart"></div>
      <div id="delay-table" class="table-view hidden"></div>
    </div>
  </div>
  <div class="card" style="margin-top:16px">
    <div class="card-head"><div><h3>Insiders de la sélection</h3><div class="note">Délai entre le premier acte et la première alerte (J+n) ; « — » = non détecté. Rang : position au classement UEBA Isolation Forest.</div></div></div>
    <div class="scroll"><table id="insiders"></table></div>
  </div>

  <footer id="footer"></footer>
</main>
<div id="tip" class="hidden" role="tooltip"></div>
<script id="data" type="application/json">__DATA__</script>
<script>
"use strict";
const D = JSON.parse(document.getElementById("data").textContent);
// Vue partageable : #theme=light|dark&scenario=0..3
const H = new URLSearchParams(location.hash.slice(1));
if (["light", "dark"].includes(H.get("theme"))) document.documentElement.dataset.theme = H.get("theme");
const nf = new Intl.NumberFormat("fr-FR");
const nf1 = new Intl.NumberFormat("fr-FR", {minimumFractionDigits: 1, maximumFractionDigits: 1});
const pct = x => nf.format(Math.round(100 * x)) + " %";
const fdate = s => { const [y, m, d] = s.split("-"); return `${d}/${m}/${y}`; };
const LV = {Critique: ["◆", "critical"], "Élevé": ["▲", "serious"], Moyen: ["●", "warning"], Faible: ["✓", "good"]};
const levelOf = s => s >= 12 ? "Critique" : s >= 8 ? "Élevé" : s >= 4 ? "Moyen" : "Faible";

function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v; else if (k === "style") e.style.cssText = v; else e.setAttribute(k, v);
  }
  for (const k of kids) if (k !== null && k !== undefined) e.append(k instanceof Node ? k : document.createTextNode(String(k)));
  return e;
}
function badge(level) {
  return el("span", {class: "badge"}, el("span", {class: "ic " + level, "aria-hidden": "true"}, LV[level][0]), level);
}

/* ---------- infobulle (textContent uniquement) ---------- */
const tip = document.getElementById("tip");
function showTip(ev, value, lines) {
  tip.replaceChildren(el("div", {class: "v"}, value), ...lines.map(l => el("div", {class: "k"}, l)));
  tip.classList.remove("hidden");
  const r = ev.target.getBoundingClientRect();
  const x = ev.clientX ?? (r.left + r.width / 2), y = ev.clientY ?? r.top;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.min(window.innerWidth - w - 8, x + 12) + "px";
  tip.style.top = Math.max(8, y - h - 12) + "px";
}
function hideTip() { tip.classList.add("hidden"); }
function bindTip(node, value, lines) {
  node.tabIndex = 0;
  node.setAttribute("aria-label", value + " — " + lines.join(" ; "));
  node.addEventListener("pointermove", e => showTip(e, value, lines));
  node.addEventListener("pointerleave", hideTip);
  node.addEventListener("focus", e => showTip(e, value, lines));
  node.addEventListener("blur", hideTip);
}

/* ---------- en-tête et indicateurs ---------- */
const M = D.meta;
document.getElementById("subtitle").textContent =
  `Journaux du ${fdate(M.debut)} au ${fdate(M.fin)} · ${nf.format(M.collaborateurs)} collaborateurs · ` +
  `${nf1.format(M.evenements / 1e6)} millions d'événements · audit du ${M.date}`;
const crit = D.findings.filter(f => f.niveau === "Critique").length;
const hyb = D.setups[D.setups.length - 1], rc = D.setups[0];
const s2 = D.insiders.filter(i => i.scenario === 2);
const med = a => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y), m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const delays = (setup, list) => list.map(i => setup.delais[i.user]).filter(v => v !== null);
const tiles = [
  {hero: true, label: "Insiders détectables avec un dispositif hybride", value: `${M.hyb_detectes} sur ${M.insiders}`,
   detail: `${nf1.format(M.hyb_alertes)} alertes par jour · aujourd'hui : aucune alerte en place`},
  {label: "Avec 3 règles critiques", value: `${M.crit_detectes} / ${M.insiders}`, detail: `${nf1.format(M.crit_alertes)} alerte par jour`},
  {label: "Délai médian, départ avec exfiltration", value: `${nf.format(med(delays(hyb, s2)))} jours`,
   detail: `hybride ; ${nf.format(med(delays(D.setups[1], s2)))} jours avec les règles`},
  {label: "Risques critiques", value: `${crit} sur ${D.findings.length}`, detail: "cible : aucun à 24 mois"},
  {label: "Collaborateurs classés par l'UEBA", value: nf.format(M.classes), detail: "au moins 20 jours d'activité"},
];
const kp = document.getElementById("kpis");
for (const t of tiles) kp.append(el("div", {class: "card tile" + (t.hero ? " hero" : "")},
  el("div", {class: "label"}, t.label), el("div", {class: "value"}, t.value), el("div", {class: "detail"}, t.detail)));

/* ---------- carte des risques ---------- */
const PROBA = ["Rare", "Possible", "Probable", "Quasi certain"], IMPACT = ["Faible", "Modéré", "Important", "Critique"];
let view = "now";
function drawMatrix() {
  const mx = document.getElementById("matrix");
  mx.replaceChildren();
  for (let p = 4; p >= 1; p--) {
    mx.append(el("div", {class: "mrow"}, `${p} · ${PROBA[p - 1]}`));
    for (let i = 1; i <= 4; i++) {
      const lvl = levelOf(p * i);
      const cell = el("div", {class: "mcell", style: `background: var(--${LV[lvl][1]}-wash)`});
      for (const f of D.findings) {
        const fp = view === "now" ? f.p : f.pc, fi = view === "now" ? f.i : f.ic;
        if (fp === p && fi === i) {
          const c = el("span", {class: "chip"}, f.id);
          bindTip(c, `${f.id} — ${view === "now" ? f.niveau : f.niveau_cible} (${p} × ${i} = ${p * i})`, [f.titre, "Recommandations : " + f.recos]);
          cell.append(c);
        }
      }
      mx.append(cell);
    }
  }
  mx.append(el("div"));
  for (let i = 1; i <= 4; i++) mx.append(el("div", {class: "mcol"}, `${i} · ${IMPACT[i - 1]}`));
  const counts = {};
  for (const f of D.findings) { const l = view === "now" ? f.niveau : f.niveau_cible; counts[l] = (counts[l] || 0) + 1; }
  document.getElementById("matrix-sub").textContent = "Lignes : probabilité · colonnes : impact · " +
    Object.keys(LV).filter(k => counts[k]).map(k => `${counts[k]} ${k.toLowerCase()}${counts[k] > 1 ? "s" : ""}`).join(", ");
  mx.setAttribute("aria-label", "Carte des risques, " + (view === "now" ? "aujourd'hui" : "cible") + " : " +
    D.findings.map(f => `${f.id} ${view === "now" ? f.niveau : f.niveau_cible}`).join(", "));
}
const lg = document.getElementById("matrix-legend");
for (const k of Object.keys(LV)) lg.append(el("span", {}, el("span", {class: "sw", style: `background: var(--${LV[k][1]})`}),
  el("span", {class: "ic " + k, "aria-hidden": "true"}, LV[k][0] + " "), k));
document.querySelectorAll("[data-view]").forEach(b => b.addEventListener("click", () => {
  view = b.dataset.view;
  document.querySelectorAll("[data-view]").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
  drawMatrix();
}));
drawMatrix();

function table(id, head, rows, numCols = [], nowrap = []) {
  const t = document.getElementById(id);
  const cls = j => numCols.includes(j) ? "num" : nowrap.includes(j) ? "nw" : "";
  t.replaceChildren(el("thead", {}, el("tr", {}, ...head.map((h, j) => el("th", {class: cls(j)}, h)))),
    el("tbody", {}, ...rows.map(r => el("tr", {}, ...r.map((c, j) => el("td", {class: cls(j)}, c))))));
}
const reg = [...D.findings].sort((a, b) => b.score - a.score || a.id.localeCompare(b.id));
table("register", ["ID", "Constat", "P × I", "Niveau", "Cible", "Recos."],
  reg.map(f => [f.id, f.titre, `${f.p} × ${f.i} = ${f.score}`, badge(f.niveau), badge(f.niveau_cible), f.recos]), [2], [0]);
table("quickwins", ["ID", "Mesure", "Porteur", "Période", "Indicateur de succès"],
  D.recos.filter(r => r.horizon === "Quick win").map(r => [r.id, r.titre, r.porteur, `M${r.debut} – M${r.fin}`, r.indicateur]), [], [0, 3]);

/* ---------- priorisation ---------- */
table("top", ["Rang", "Collaborateur", "Fonction", "Jour le plus atypique", "Pourquoi (3 plus forts écarts)", "Jours d'alerte crit. / moy.", "Clé de réponses"],
  D.top.map(u => [u.rang, u.user, u.role, fdate(u.jour), u.explication || "—", `${u.crit} / ${u.moy}`,
    u.scenario ? el("span", {class: "tag"}, `Insider, scénario ${u.scenario}`) : el("span", {class: "miss"}, "—")]), [0, 5]);

/* ---------- détection : filtre de scénario ---------- */
let scen = [0, 1, 2, 3].includes(Number(H.get("scenario"))) ? Number(H.get("scenario")) : 0;
const fl = document.getElementById("filters");
for (const [v, lbl] of [[0, "Tous"], [1, "1 — USB et site de fuite"], [2, "2 — Départ et exfiltration"], [3, "3 — Sabotage par un administrateur"]]) {
  const b = el("button", {type: "button", "aria-pressed": String(v === scen)}, lbl);
  b.addEventListener("click", () => { scen = v; fl.querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", String(x === b))); drawDetection(); });
  fl.append(b);
}

function hbars(container, rows, max, ticks, fmtTick, ref) {
  const c = document.getElementById(container);
  c.replaceChildren();
  const g = el("div", {class: "bars"});
  for (const r of rows) {
    const tr = el("div", {class: "track"});
    for (const tk of ticks) tr.append(el("div", {class: "gl" + (tk === 0 ? " base" : ""), style: `left:${100 * tk / max}%`}));
    if (ref !== undefined && ref !== null) tr.append(el("div", {class: "ref", style: `left:${100 * ref / max}%`}));
    if (r.value !== null) {
      const w = 100 * r.value / max;
      const bar = el("div", {class: "bar", style: `width:calc(${w}% )`});
      if (r.value === 0) bar.style.width = "0";
      tr.append(bar);
      tr.append(el("div", {class: "bar-val", style: `left:calc(${w}% + 6px)`}, r.display));
    } else {
      tr.append(el("div", {class: "bar-val miss", style: "left:6px"}, r.display));
    }
    const hit = el("div", {class: "bar-hit"});
    bindTip(hit, r.tipValue, r.tipLines);
    tr.append(hit);
    g.append(el("div", {class: "rl"}, r.label, el("small", {}, r.sub)), tr);
  }
  c.append(g);
  const ax = el("div", {class: "axis"}, el("div"));
  const tk = el("div", {class: "ticks"});
  for (const t of ticks) tk.append(el("span", {style: `left:${100 * t / max}%`}, fmtTick(t)));
  ax.append(tk);
  c.append(ax);
}

function drawDetection() {
  const sel = scen ? D.insiders.filter(i => i.scenario === scen) : D.insiders;
  const n = sel.length;
  const label = scen ? `scénario ${scen} (${n} insiders)` : `tous scénarios (${n} insiders)`;
  document.getElementById("det-sub").textContent = `Part des insiders détectés, ${label}`;
  const det = D.setups.map(s => { const d = delays(s, sel); return {s, n: d.length, r: d.length / n, med: med(d)}; });
  hbars("det-chart", det.map(x => ({
    label: x.s.label, sub: `${nf1.format(x.s.alertes_jour)} alerte${x.s.alertes_jour >= 2 ? "s" : ""} par jour`,
    value: x.r, display: pct(x.r),
    tipValue: `${x.n} / ${n} insiders détectés (${pct(x.r)})`,
    tipLines: [x.s.label, `${nf1.format(x.s.alertes_jour)} alertes par jour`, `${nf.format(x.s.personnes)} personnes signalées sur la période`],
  })), 1, [0, 0.25, 0.5, 0.75, 1], pct);
  const dur = med(sel.map(i => i.duree));
  document.getElementById("delay-sub").textContent = `Jours entre le premier acte et la première alerte, insiders détectés · ${label}`;
  const maxD = Math.max(10, dur, ...det.map(x => x.med ?? 0));
  const step = maxD > 40 ? 20 : maxD > 20 ? 10 : 5;
  const top = Math.ceil(maxD / step) * step;
  const ticks = []; for (let t = 0; t <= top; t += step) ticks.push(t);
  hbars("delay-chart", det.map(x => ({
    label: x.s.label, sub: `${x.n} détecté${x.n > 1 ? "s" : ""} sur ${n}`,
    value: x.med, display: x.med === null ? "aucun détecté" : `${nf.format(x.med)} j`,
    tipValue: x.med === null ? "Aucun insider détecté" : `${nf.format(x.med)} jours (médiane)`,
    tipLines: [x.s.label, `${x.n} insiders détectés sur ${n}`, `Durée médiane des faits : ${nf.format(dur)} jours`],
  })), top, ticks, t => nf.format(t), dur);
  let rl = document.getElementById("delay-ref");
  if (!rl) { rl = el("div", {class: "ref-label", id: "delay-ref"}); document.getElementById("delay-chart").after(rl); }
  rl.textContent = `Trait vertical : durée médiane de l'activité malveillante (${nf.format(dur)} jours). Une barre à gauche du trait = détection avant la fin des faits.` +
    (scen === 2 ? "" : " Les scénarios 1 et 3 sont détectés le jour même ; le scénario 2 montre les écarts entre dispositifs.");

  // vues tableau
  const tv = (id, head, rows) => { const d = document.getElementById(id); const t = el("table");
    t.append(el("thead", {}, el("tr", {}, ...head.map((h, j) => el("th", {class: j ? "num" : ""}, h)))),
      el("tbody", {}, ...rows.map(r => el("tr", {}, ...r.map((c, j) => el("td", {class: j ? "num" : ""}, c))))));
    d.replaceChildren(t); };
  tv("det-table", ["Dispositif", "Alertes / jour", "Détectés", "Part"], det.map(x => [x.s.label, nf1.format(x.s.alertes_jour), `${x.n} / ${n}`, pct(x.r)]));
  tv("delay-table", ["Dispositif", "Détectés", "Délai médian (j)"], det.map(x => [x.s.label, `${x.n} / ${n}`, x.med === null ? "—" : nf.format(x.med)]));

  const keys = [0, 1, 6];
  const cell = v => v === null ? el("span", {class: "miss"}, "—") : el("span", {class: "hit"}, "J+" + v);
  table("insiders", ["Collaborateur", "Scén.", "Fonction", "Début des faits", "Durée (j)", "Rang UEBA",
    ...keys.map(k => D.setups[k].label)],
    sel.map(i => [i.user, i.scenario, i.role, fdate(i.debut), i.duree, i.rang ?? "—", ...keys.map(k => cell(D.setups[k].delais[i.user]))]),
    [1, 4, 5]);
}
document.querySelectorAll(".tv").forEach(b => b.addEventListener("click", () => {
  const t = document.getElementById(b.dataset.target + "-table"), c = document.getElementById(b.dataset.target + "-chart");
  const show = t.classList.contains("hidden");
  t.classList.toggle("hidden", !show); c.classList.toggle("hidden", show);
  b.textContent = show ? "Graphique" : "Tableau";
}));
drawDetection();

/* ---------- thème ---------- */
const tb = document.getElementById("theme");
const isDark = () => document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark"
  : matchMedia("(prefers-color-scheme: dark)").matches;
const syncTheme = () => { tb.textContent = isDark() ? "Thème clair" : "Thème sombre"; };
tb.addEventListener("click", () => { document.documentElement.dataset.theme = isDark() ? "light" : "dark"; syncTheme(); });
syncTheme();

document.getElementById("footer").textContent =
  `Audit Insider Threats — DATACORP · Sources : outputs/tables (s3, s4, s6) · Données : CERT Insider Threat Test Dataset r4.2 — ${M.copyright} ` +
  "Document confidentiel, à usage interne : ne pas publier en ligne (contrat de licence ExactData). Identifiants du jeu de données synthétique.";
</script>
</body>
</html>
"""


def main() -> None:
    data = json.dumps(build_data(), ensure_ascii=False).replace("</", "<\\/")
    OUT.write_text(HTML.replace("__DATA__", data), encoding="utf-8")
    print(f"Tableau de bord : {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:,.0f} Ko)")


if __name__ == "__main__":
    main()
