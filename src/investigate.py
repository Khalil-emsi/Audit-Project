"""Sprint 5 — Investigations de cas : revue post-incident d'un insider par scénario.

Cadre : l'incident est connu. La clé de réponses (gt_*) joue le rôle du dossier
d'incident : elle sert à CHOISIR les cas et à MARQUER les actes avérés. La
reconstruction elle-même repose sur les journaux. Les leçons tirées ne sont pas
réinjectées dans les détections des Sprints 3 et 4 (ce serait circulaire).

Critères de sélection, fixés avant toute reconstruction de chronologie :
- scénarios 1 et 3 : cas type = durée d'activité la plus proche de la médiane du
  scénario, puis le plus ancien ;
- scénario 2 : échec le plus coûteux = insider manqué par les deux dispositifs
  recommandés (règles critiques + moyennes ; hybride 5/jour), activité la plus longue.

Sorties : outputs/tables/s5_*.csv, outputs/figures/s5_*.png
Usage : .venv\\Scripts\\python.exe -m src.investigate
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from src.config import OUT_FIGURES, OUT_TABLES, connect
from src.prevention import WORK_END, WORK_START

CRIT = "Règles critiques (R05, R06, R08)"
CRIT_MED = "Règles critiques + moyennes"
HYBRID = "Hybride : critiques + UEBA statistique — 5/jour"
CRIT_MED_RULES = ["R02", "R03", "R05", "R06", "R08", "R09"]
UEBA_TOP = 5            # rang quotidien retenu comme signal UEBA (budget du dispositif hybride)
LOOKBACK = 14           # jours avant le 1er acte où l'on cherche un signal précurseur
CASE_LABEL = {1: "A", 2: "B", 3: "C"}


def t(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT_TABLES / f"{name}.csv")


def save(df: pd.DataFrame, name: str) -> pd.DataFrame:
    df.to_csv(OUT_TABLES / f"{name}.csv", index=False)
    return df


# --------------------------------------------------------------------------- sélection
def select_cases() -> pd.DataFrame:
    s3, s4 = t("s3_delai_detection"), t("s4_delai_detection")
    c = (s3[s3.detection == CRIT_MED][["user", "scenario", "debut", "fin", "duree_activite_jours",
                                       "premiere_detection"]]
         .rename(columns={"premiere_detection": "det_crit_moy"})
         .merge(s3[s3.detection == CRIT][["user", "premiere_detection"]]
                .rename(columns={"premiere_detection": "det_critiques"}), on="user")
         .merge(s4[s4.detection == HYBRID][["user", "premiere_detection"]]
                .rename(columns={"premiere_detection": "det_hybride"}), on="user"))
    rows = []
    for sc, g in c.groupby("scenario"):
        if sc == 2:
            pool = g[g.det_crit_moy.isna() & g.det_hybride.isna()]
            pick = pool.sort_values(["duree_activite_jours", "debut", "user"], ascending=[False, True, True]).iloc[0]
            crit = ("Échec le plus coûteux : manqué par les règles critiques + moyennes et par "
                    "l'hybride 5/jour ; activité la plus longue")
        else:
            pool = g
            med = g.duree_activite_jours.median()
            pick = (g.assign(ecart=(g.duree_activite_jours - med).abs())
                    .sort_values(["ecart", "debut", "user"]).iloc[0])
            crit = f"Cas type : durée d'activité la plus proche de la médiane ({med:g} j), puis le plus ancien"
        rows.append({"cas": CASE_LABEL[sc], "scenario": sc, "insiders_scenario": len(g),
                     "candidats": len(pool), "critere": crit, "user": pick.user,
                     "debut": pick.debut, "fin": pick.fin,
                     "duree_activite_jours": int(pick.duree_activite_jours),
                     "det_critiques": pick.det_critiques, "det_crit_moy": pick.det_crit_moy,
                     "det_hybride": pick.det_hybride})
    return save(pd.DataFrame(rows), "s5_selection_cas")


# --------------------------------------------------------------------------- contexte
def context(con, user: str) -> dict:
    ctx = con.execute("""SELECT u.*, o.pc AS own_pc FROM users u LEFT JOIN own_pc o USING ("user")
                         WHERE "user" = ?""", [user]).df().iloc[0].to_dict()
    sup = con.execute("""SELECT l.user_id, l.email, o.pc FROM (SELECT DISTINCT employee_name, user_id, email FROM ldap) l
                         LEFT JOIN own_pc o ON o."user" = l.user_id WHERE l.employee_name = ?""",
                      [ctx["supervisor"]]).fetchone()
    ctx["sup_user"], ctx["sup_email"], ctx["sup_pc"] = sup if sup else (None, None, None)
    ctx["email"] = con.execute("SELECT any_value(email) FROM ldap WHERE user_id = ?", [user]).fetchone()[0]
    first, last = con.execute('SELECT min(day), max(day) FROM user_day WHERE "user" = ?', [user]).fetchone()
    ctx["premiere_activite"], ctx["derniere_activite"] = pd.Timestamp(first), pd.Timestamp(last)
    m = pd.Period(ctx["dernier_mois_annuaire"], "M")
    ctx["mois_depart"] = str(m + 1) if ctx["parti"] else None
    return ctx


def alerts(con, user: str) -> pd.DataFrame:
    """Alertes règles + rang UEBA quotidien (statistique) de l'utilisateur."""
    r = con.execute("""SELECT day, string_agg(regle, ', ' ORDER BY regle) AS regles,
                              bool_or(regle IN ('R05','R06','R08')) AS critique,
                              bool_or(regle IN ('R02','R03','R05','R06','R08','R09')) AS crit_moy
                       FROM alerts_rules WHERE "user" = ? GROUP BY day""", [user]).df()
    u = con.execute("""WITH r AS (SELECT "user", day, s_stat, explication,
                                         rank() OVER (PARTITION BY day ORDER BY s_stat DESC) AS rang
                                  FROM ueba_scores)
                       SELECT day, round(s_stat, 1) AS score_ueba, rang AS rang_ueba, explication
                       FROM r WHERE "user" = ?""", [user]).df()
    a = u.merge(r, on="day", how="outer")
    a["day"] = pd.to_datetime(a["day"])
    a["ueba_top"] = a.rang_ueba <= UEBA_TOP
    return a.sort_values("day").reset_index(drop=True)


def event_log(con, user: str, start: str, end: str, ctx: dict) -> pd.DataFrame:
    """Journal d'événements de l'utilisateur sur la fenêtre (web : catégories à risque seulement)."""
    q = f"""
    WITH k AS (SELECT type, id FROM gt_events WHERE "user" = $u),
    ev AS (
      SELECT l.date AS ts, 'Session' AS source, l.pc, l.activity AS detail, k.id IS NOT NULL AS dans_cle
      FROM logon l LEFT JOIN k ON k.type = 'logon' AND k.id = l.id WHERE l."user" = $u
      UNION ALL
      SELECT d.date, 'USB', d.pc, CASE d.activity WHEN 'Connect' THEN 'Branchement' ELSE 'Retrait' END,
             k.id IS NOT NULL
      FROM device d LEFT JOIN k ON k.type = 'device' AND k.id = d.id WHERE d."user" = $u
      UNION ALL
      SELECT f.date, 'Copie USB', f.pc, 'Fichier .' || lower(regexp_extract(f.filename, '\\.(\\w+)$', 1)),
             k.id IS NOT NULL
      FROM file f LEFT JOIN k ON k.type = 'file' AND k.id = f.id WHERE f."user" = $u
      UNION ALL
      SELECT e.date, 'Courriel', e.pc,
             concat_ws(' ; ', "to", cc, bcc) || ' | pj=' || e.attachments || ' | ' || e.size || ' o',
             k.id IS NOT NULL
      FROM email e LEFT JOIN k ON k.type = 'email' AND k.id = e.id WHERE e."user" = $u
      UNION ALL
      SELECT h.date, 'Web', h.pc, c.categorie || ' (' || c.domaine || ')', k.id IS NOT NULL
      FROM (SELECT *, regexp_extract(url, '^https?://([^/]+)', 1) AS dom FROM http WHERE "user" = $u) h
      JOIN web_category c ON c.domaine = h.dom
      LEFT JOIN k ON k.type = 'http' AND k.id = h.id)
    SELECT * FROM ev WHERE ts >= TIMESTAMP '{start}' AND ts < TIMESTAMP '{end}'
    ORDER BY ts, source, pc, detail, dans_cle"""
    ev = con.execute(q, {"u": user}).df()
    ev["compte"] = "insider"
    # Compte du manager : ajouté seulement si la clé lui attribue des actes (usurpation, scénario 3)
    sup = ctx.get("sup_user")
    if sup and con.execute(f"""SELECT count(*) FROM gt_events WHERE "user" = ?
                               AND date >= TIMESTAMP '{start}' AND date < TIMESTAMP '{end}'""",
                           [sup]).fetchone()[0]:
        m = con.execute(f"""
            WITH k AS (SELECT type, id FROM gt_events WHERE "user" = $s),
                 d AS (SELECT DISTINCT CAST(date AS DATE) AS day FROM gt_events WHERE "user" = $u)
            SELECT l.date AS ts, 'Session' AS source, l.pc, l.activity AS detail, k.id IS NOT NULL AS dans_cle
            FROM logon l LEFT JOIN k ON k.type = 'logon' AND k.id = l.id
            WHERE l."user" = $s AND CAST(l.date AS DATE) IN (SELECT day FROM d)
            UNION ALL
            SELECT e.date, 'Courriel', e.pc,
                   concat_ws(' ; ', "to", cc, bcc) || ' | pj=' || e.attachments || ' | ' || e.size || ' o', TRUE
            FROM email e JOIN k ON k.type = 'email' AND k.id = e.id
            WHERE CAST(e.date AS DATE) IN (SELECT day FROM d)""", {"s": sup, "u": user}).df()
        m["compte"] = "manager"
        m = m.sort_values(["ts", "source", "pc", "detail"], kind="mergesort")
        ev = pd.concat([ev, m]).sort_values("ts", kind="mergesort")
    owners = dict(con.execute('SELECT pc, "user" FROM own_pc').fetchall())
    ev["poste"] = ev.pc.map(lambda p: "propre poste" if p == ctx["own_pc"]
                            else ("poste du manager" if p == ctx["sup_pc"]
                                  else f"poste de {owners.get(p, '?')}"))
    ev["hors_heures"] = (ev.ts.dt.hour < WORK_START) | (ev.ts.dt.hour >= WORK_END)
    is_mail = ev.source == "Courriel"

    # Courriels : on ne garde que les destinataires externes et le manager (minimisation)
    def mail_kind(d: str, compte: str) -> str:
        to = d.split(" | ")[0]
        rcpt = [x for x in to.replace(" ; ", ";").split(";") if x]
        if compte == "manager":
            return f"envoyé par le compte du manager ({len(rcpt)} destinataires)"
        ext = [x for x in rcpt if not x.endswith("@dtaa.com")]
        if ctx["sup_email"] and ctx["sup_email"] in rcpt:
            return "au manager"
        return "externe" if ext else "interne"
    ev.loc[is_mail, "type_courriel"] = [mail_kind(d, c) for d, c in
                                        zip(ev.loc[is_mail, "detail"], ev.loc[is_mail, "compte"])]
    ev = ev[~is_mail | (ev.type_courriel != "interne") | ev.dans_cle]
    return ev.drop(columns="pc").reset_index(drop=True)


# --------------------------------------------------------------------------- figures
def _vline(ax, x, label, color, y=0.98, ha="left"):
    ax.axvline(x, color=color, ls="--", lw=1.2)
    ax.text(x, y, f" {label}", transform=ax.get_xaxis_transform(), color=color,
            fontsize=8, va="top", ha=ha, rotation=90)


def fig_case_a(ctx, ud, al, key_days, sel) -> None:
    """Scénario 1 : couloirs d'activité quotidiens."""
    start = pd.Timestamp(sel.debut) - pd.Timedelta(days=10)
    end = ctx["derniere_activite"] + pd.Timedelta(days=2)
    d = ud[(ud.day >= start) & (ud.day <= end)].set_index("day")
    lanes = {
        "Connexions hors heures": d.logons_ah,
        "Branchements USB": d.usb_connects,
        "Copies vers USB": d.file_copies,
        "Visites site de fuite": d.web_leak,
    }
    fig, ax = plt.subplots(figsize=(12, 4.8))
    for i, (lbl, s) in enumerate(lanes.items()):
        s = s[s > 0]
        ax.scatter(s.index, [i] * len(s), s=40 + 12 * s.clip(upper=30), color=f"C{i}", zorder=3)
        for x, v in s.items():
            ax.annotate(f"{int(v)}", (x, i), xytext=(0, 9), textcoords="offset points",
                        ha="center", fontsize=8)
    a = al[(al.day >= start) & (al.day <= end) & al.regles.notna()]
    i = len(lanes)
    for _, r in a.iterrows():
        ax.scatter(r.day, i, marker="D", color="black" if r.critique else "grey", zorder=3)
        ax.annotate(r.regles, (r.day, i), xytext=(0, 9), textcoords="offset points", ha="center", fontsize=8)
    for kd in key_days:
        ax.axvspan(kd - pd.Timedelta(hours=12), kd + pd.Timedelta(hours=12), color="red", alpha=0.08)
    _vline(ax, ctx["derniere_activite"], "dernière activité", "dimgrey")
    prep = d[(d.index < pd.Timestamp(sel.debut)) & (d.file_copies > 0)].index
    if len(prep):
        ax.annotate("préparation : 1re utilisation USB,\ncopies de nuit (non listée dans la clé)",
                    xy=(prep.min(), 2.2), xytext=(prep.min() - pd.Timedelta(days=2), 2.65),
                    ha="center", fontsize=8,
                    arrowprops=dict(arrowstyle="->", color="grey"))
    ax.set_yticks(range(len(lanes) + 1), list(lanes) + ["Alertes règles (◆ noir = critique)"])
    ax.set_ylim(-0.6, len(lanes) + 0.8)
    ax.set_xlim(start, end)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=2))
    ax.grid(axis="x", alpha=0.3)
    ax.set_title(f"Cas A ({sel.user}, scénario 1) : activité quotidienne — "
                 "zones rouges = jours d'actes avérés (clé de réponses)")
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s5_cas_A_chronologie.png", dpi=150)
    plt.close(fig)


def fig_case_b(ctx, ud, al, ev, sel) -> pd.DataFrame:
    """Scénario 2 : dérive hebdomadaire contre la référence personnelle."""
    debut, fin = pd.Timestamp(sel.debut), pd.Timestamp(sel.fin)
    ev = ev.copy()
    ev["semaine"] = ev.ts.dt.to_period("W-SUN").dt.start_time
    ud = ud.copy()
    ud["semaine"] = ud.day.dt.to_period("W-SUN").dt.start_time
    w = ud.groupby("semaine")[["usb_connects", "file_copies", "web_job", "emails_ext"]].sum()
    key_ext = ev[(ev.source == "Courriel") & ev.dans_cle & (ev.type_courriel == "externe")]
    w["courriels_correspondant_cle"] = key_ext.groupby("semaine").size().reindex(w.index, fill_value=0)
    w = w.reset_index()
    save(w, "s5_cas_B_hebdo")
    base = w[w.semaine < debut - pd.Timedelta(days=7)]
    panels = [("usb_connects", "Branchements USB / semaine"),
              ("web_job", "Visites de sites d'emploi / semaine"),
              ("courriels_correspondant_cle", "Courriels au recruteur externe / semaine")]
    fig, axes = plt.subplots(3, 1, figsize=(12, 7.5), sharex=True)
    resign = ev[(ev.source == "Courriel") & ev.dans_cle & (ev.type_courriel == "au manager")].ts
    for ax, (col, lbl) in zip(axes, panels):
        ax.plot(w.semaine, w[col], marker="o", ms=3, color="tab:blue")
        if col != "courriels_correspondant_cle":
            m, s = base[col].mean(), base[col].std()
            ax.axhspan(max(m - 2 * s, 0), m + 2 * s, color="tab:green", alpha=0.12,
                       label="référence personnelle (moyenne ± 2 σ avant les faits)")
            ax.legend(loc="upper left", fontsize=8)
        ax.axvspan(debut, fin, color="red", alpha=0.06)
        ax.set_ylabel(lbl, fontsize=8.5)
        ax.grid(alpha=0.3)
    r07 = al[al.regles.fillna("").str.contains("R07")].day
    axes[1].scatter(r07, [w.web_job.max() * 1.05] * len(r07), marker="v", color="black", zorder=3,
                    label="alerte R07 (sévérité faible)")
    axes[1].legend(loc="upper left", fontsize=8)
    for x in resign:
        for ax in axes:
            ax.axvline(x, color="purple", ls="--", lw=1.1)
        axes[0].text(x, 0.97, " courriel de démission au manager", transform=axes[0].get_xaxis_transform(),
                     color="purple", fontsize=8, va="top", ha="right", rotation=90)
    for ax in axes:
        ax.axvline(ctx["derniere_activite"], color="dimgrey", ls="--", lw=1.1)
    axes[0].text(ctx["derniere_activite"], 0.97, " dernière activité", transform=axes[0].get_xaxis_transform(),
                 color="dimgrey", fontsize=8, va="top", rotation=90)
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    axes[0].set_title(f"Cas B ({sel.user}, scénario 2) : dérive hebdomadaire — "
                      "zone rouge = période d'actes avérés (clé de réponses)")
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s5_cas_B_chronologie.png", dpi=150)
    plt.close(fig)
    return w


def fig_case_c(ctx, ev, al, sel) -> None:
    """Scénario 3 : chronologie heure par heure, par poste."""
    d0 = pd.Timestamp(sel.debut)
    e = ev[(ev.ts >= d0 + pd.Timedelta(hours=6)) & (ev.ts < d0 + pd.Timedelta(hours=44))].copy()
    e = e[e.dans_cle | (e.poste == "poste du manager")]
    lanes = ["Courriel", "Web", "Copie USB", "USB", "Session"]
    colors = {"propre poste": "tab:blue", "poste du manager": "tab:red"}
    markers = {"insider": ("o", f"compte de l'insider ({sel.user})"),
               "manager": ("^", f"compte du manager ({ctx['sup_user']})")}
    fig, ax = plt.subplots(figsize=(12, 5))
    for (poste, compte), g in e.groupby(["poste", "compte"]):
        ax.scatter(g.ts, g.source.map(lanes.index), s=80, color=colors.get(poste, "grey"),
                   marker=markers[compte][0], label=f"{poste} — {markers[compte][1]}",
                   zorder=3, edgecolor="white")
    # Étiquettes alternées au-dessus / au-dessous pour éviter les chevauchements
    last_x: dict[str, pd.Timestamp] = {}
    web = e[e.source == "Web"]
    web_doms = sorted({d.split("(")[-1].rstrip(")").replace("www.", "") for d in web.detail})
    for _, r in e.iterrows():
        txt = None
        if r.source == "Courriel":
            if r.type_courriel == "au manager":
                txt = "griefs"
            elif str(r.type_courriel).startswith("envoyé"):
                n = int(r.type_courriel.split("(")[1].split()[0])
                txt = f"courriel alarmant\n({n} dest.)" if n >= 5 else "réponse"
        elif r.source == "Web":
            txt = (f"{len(web)} visites en {int((web.ts.max() - web.ts.min()).total_seconds() // 60)} min :\n"
                   + ", ".join(web_doms)) if r.ts == web.ts.min() else None
        elif r.source == "Copie USB":
            txt = r.detail.replace("Fichier ", "")
        elif r.source == "Session" and r.detail == "Logon":
            txt = ("ouverture compte manager" if r.compte == "manager"
                   else "ouverture par l'insider" if r.poste == "poste du manager" else "ouverture")
        if txt:
            prev = last_x.get(r.source)
            close = prev is not None and (r.ts - prev) < pd.Timedelta(hours=1.5)
            ax.annotate(txt, (r.ts, lanes.index(r.source)), xytext=(0, -16 if close else 9),
                        textcoords="offset points", ha="center", fontsize=7.5)
            last_x[r.source] = r.ts
    first_alert = e[(e.source == "Web") & e.dans_cle].ts.min()
    ax.axvline(first_alert, color="black", lw=1.2)
    ax.text(first_alert, 0.02, " R06 (critique) : alerte possible ici", transform=ax.get_xaxis_transform(),
            fontsize=8, va="bottom")
    for h in (WORK_END, 24 + WORK_START, 24 + WORK_END):
        ax.axvline(d0 + pd.Timedelta(hours=h), color="grey", lw=0.6, ls=":")
    ax.set_yticks(range(len(lanes)), ["Courriels", "Web (keyloggers)", "Copies vers USB",
                                      "Branchements USB", "Sessions"])
    ax.set_ylim(-0.6, len(lanes) - 0.3)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %Hh"))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, fontsize=8)
    ax.grid(axis="x", alpha=0.3)
    ax.set_title(f"Cas C ({sel.user}, scénario 3) : les 36 heures de l'incident "
                 "(pointillés = limites des heures ouvrées)")
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s5_cas_C_chronologie.png", dpi=150)
    plt.close(fig)


def fig_synthesis(syn: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(11, 4.4))
    for i, r in syn.reset_index(drop=True).iterrows():
        y = len(syn) - 1 - i
        ax.barh(y, max(r.duree_activite_jours, 0.6), left=0, color="red", alpha=0.25, height=0.5)
        marks = [("j_premier_signal", "D", "tab:orange", "premier signal (alerte règle ou UEBA top 5)", 0.2),
                 ("j_signal_manager", "P", "purple", "message de l'insider à son manager", 0.2),
                 ("j_alerte_crit_moy", "o", "tab:blue", "1re alerte règles crit. + moy.", 0.0),
                 ("j_alerte_hybride", "s", "tab:green", "1re alerte hybride 5/jour", -0.2),
                 ("j_derniere_activite", "X", "dimgrey", "dernière activité (départ)", 0.0)]
        for col, m, c, lbl, dy in marks:
            if pd.notna(r[col]):
                ax.scatter(r[col], y + dy, marker=m, s=70, color=c, zorder=3, label=lbl)
    ax.set_yticks(range(len(syn)), [f"Cas {r.cas} — scénario {r.scenario}" for r in syn.iloc[::-1].itertuples()])
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("Jours depuis le premier acte avéré (barre rouge = période d'actes avérés)")
    ax.set_title("Fenêtre d'opportunité : ce que les journaux montraient, et quand")
    h, lb = ax.get_legend_handles_labels()
    uniq = dict(zip(lb, h))
    ax.legend(uniq.values(), uniq.keys(), loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3, fontsize=8)
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s5_synthese_fenetres.png", dpi=150)
    plt.close(fig)


# --------------------------------------------------------------------------- généralisation
def generalisation(con, sel: pd.DataFrame) -> pd.DataFrame:
    """Le constat de chaque cas vaut-il pour tout son scénario ?"""
    ins = con.execute('SELECT DISTINCT "user", CAST(scenario AS INT) AS scenario FROM gt_insiders ORDER BY 2, 1').df()
    first = con.execute("""SELECT "user", min(CAST(date AS DATE)) AS debut,
                                  min(CAST(date AS DATE)) FILTER (WHERE type = 'device') AS debut_usb,
                                  max(CAST(date AS DATE)) FILTER (WHERE type = 'device') AS fin_usb
                           FROM gt_events GROUP BY 1""").df()
    ud = con.execute('SELECT "user", day, usb_connects, file_ah, logons_ah FROM user_day').df()
    ud["day"] = pd.to_datetime(ud.day)
    first[["debut", "debut_usb", "fin_usb"]] = first[["debut", "debut_usb", "fin_usb"]].apply(pd.to_datetime)
    al = con.execute('SELECT "user", day, regle FROM alerts_rules').df()
    al["day"] = pd.to_datetime(al.day)
    det = t("s3_delai_detection")
    det = det[det.detection == CRIT_MED].set_index("user").premiere_detection.notna()
    hyb = t("s4_delai_detection")
    hyb = hyb[hyb.detection == HYBRID].set_index("user").premiere_detection.notna()
    m = ud.merge(first, on="user")
    rows = []
    for _, r in ins.merge(first, on="user").iterrows():
        u = m[m.user == r.user]
        before = u[(u.day >= r.debut - pd.Timedelta(days=60)) & (u.day < r.debut)]
        pre14 = u[(u.day >= r.debut - pd.Timedelta(days=LOOKBACK)) & (u.day < r.debut)]
        # référence « propre » : 60 jours qui précèdent la fenêtre de préparation
        ref = u[(u.day >= r.debut - pd.Timedelta(days=60 + LOOKBACK))
                & (u.day < r.debut - pd.Timedelta(days=LOOKBACK))]
        row = {"user": r.user, "scenario": r.scenario,
               "usb_60j_avant": int(before.usb_connects.sum()),
               "jours_actifs_60j_avant": len(before),
               "usb_reference_hors_preparation": int(ref.usb_connects.sum()),
               "connexions_hh_reference": int(ref.logons_ah.sum()),
               "copies_usb_hors_heures_14j_avant": int(pre14.file_ah.sum()),
               "detecte_crit_moy": bool(det.get(r.user, False)),
               "detecte_hybride": bool(hyb.get(r.user, False))}
        if pd.notna(r.debut_usb):
            dur = u[(u.day >= r.debut_usb) & (u.day <= r.fin_usb)]
            row["usb_par_jour_avant"] = round(before.usb_connects.sum() / max(len(before), 1), 2)
            row["usb_par_jour_phase_usb"] = round(dur.usb_connects.sum() / max(len(dur), 1), 2)
        a = al[(al.user == r.user) & (al.day >= r.debut - pd.Timedelta(days=60)) & (al.day < r.debut)]
        row["alerte_R07_60j_avant"] = bool((a.regle == "R07").any())
        a14 = a[a.day >= r.debut - pd.Timedelta(days=LOOKBACK)]
        row["alerte_crit_moy_14j_avant"] = bool(a14.regle.isin(CRIT_MED_RULES).any())
        row["fin_usb"] = r.fin_usb
        rows.append(row)
    g = save(pd.DataFrame(rows), "s5_generalisation_detail")

    # Courriels de la clé adressés au manager (scénario 3) et démission (scénario 2)
    mails = con.execute("""
        SELECT g."user", CAST(g.scenario AS INT) AS scenario, e."to", u.supervisor, e.date
        FROM gt_events g JOIN email e ON g.type = 'email' AND e.id = g.id
        JOIN users u ON u."user" = g."user" """).df()
    sup_mail = dict(con.execute("SELECT DISTINCT employee_name, email FROM ldap").fetchall())
    mails["au_manager"] = [sup_mail.get(s, "~") in str(to) for s, to in zip(mails.supervisor, mails["to"])]
    to_mgr = mails[mails.au_manager].groupby("scenario")["user"].nunique()
    resign = mails[mails.au_manager & (mails.scenario == 2)].groupby("user").date.min()
    g["courriel_demission"] = g.user.map(resign)
    g["jours_usb_apres_demission"] = (pd.to_datetime(g.fin_usb) - g.courriel_demission.dt.normalize()).dt.days
    save(g, "s5_generalisation_detail")

    def share(mask, sc):
        sub = g[g.scenario == sc]
        return f"{int(mask[sub.index].sum())} / {len(sub)}"
    s = []
    s.append({"scenario": 1, "indicateur": f"Aucun branchement USB ni connexion hors heures dans les 60 jours "
              f"précédant la fenêtre de {LOOKBACK} jours avant le 1er acte",
              "valeur": share((g.usb_reference_hors_preparation == 0) & (g.connexions_hh_reference == 0), 1)})
    s.append({"scenario": 1, "indicateur": f"Copies vers USB hors heures dans les {LOOKBACK} jours AVANT le 1er acte "
              "(non listées dans la clé)", "valeur": share(g.copies_usb_hors_heures_14j_avant > 0, 1)})
    s2 = g[g.scenario == 2]
    s.append({"scenario": 1, "indicateur": f"Alerte règles crit. + moy. pendant ces {LOOKBACK} jours de préparation",
              "valeur": share(g.alerte_crit_moy_14j_avant, 1)})
    s.append({"scenario": 2, "indicateur": "Déjà utilisateur USB dans les 60 jours précédant les faits",
              "valeur": share(g.usb_60j_avant > 0, 2)})
    s.append({"scenario": 2, "indicateur": "Hausse médiane des branchements USB pendant la phase USB (× la référence)",
              "valeur": f"× {(s2.usb_par_jour_phase_usb / s2.usb_par_jour_avant.where(s2.usb_par_jour_avant > 0)).median():.1f}"})
    s.append({"scenario": 2, "indicateur": "Courriel de la clé adressé au manager (démission)",
              "valeur": f"{int(to_mgr.get(2, 0))} / {len(s2)}"})
    s.append({"scenario": 2, "indicateur": "Branchements USB poursuivis après le courriel de démission",
              "valeur": f"{int((s2_ := g[g.scenario == 2]).jours_usb_apres_demission.gt(0).sum())} / {len(s2_)} "
                        f"(médiane {s2_.jours_usb_apres_demission.median():g} j)"})
    s.append({"scenario": 2, "indicateur": "Manqués par les règles crit. + moy. ET l'hybride 5/jour",
              "valeur": share(~g.detecte_crit_moy & ~g.detecte_hybride, 2)})
    s.append({"scenario": 3, "indicateur": "Courriels de griefs au manager le jour des faits",
              "valeur": f"{int(to_mgr.get(3, 0))} / {int((g.scenario == 3).sum())}"})
    s.append({"scenario": 3, "indicateur": "Alerte R07 (recherche d'emploi) dans les 60 jours précédents",
              "valeur": share(g.alerte_R07_60j_avant, 3)})
    # Scénario 3 : actes attribués par la clé au compte du manager (usurpation)
    usurp = con.execute("""
        WITH ins AS (SELECT "user" FROM gt_insiders),
        acc AS (SELECT g."user" AS compte, CAST(g.date AS DATE) AS day, g.type, g.id
                FROM gt_events g WHERE g.scenario = '3' AND g."user" NOT IN (SELECT "user" FROM ins)),
        mass AS (SELECT a.compte, a.day, len(string_split(concat_ws(';', e."to", e.cc, e.bcc), ';')) AS dest
                 FROM acc a JOIN email e ON a.type = 'email' AND e.id = a.id),
        incidents AS (SELECT compte, day, max(dest) AS dest FROM mass GROUP BY 1, 2 HAVING max(dest) >= 5),
        two AS (SELECT "user" AS compte, CAST(date AS DATE) AS day FROM logon WHERE activity = 'Logon'
                GROUP BY 1, 2 HAVING count(*) > 1),
        habit AS (SELECT "user" AS compte,
                         quantile_cont(len(string_split(concat_ws(';', "to", cc, bcc), ';')), 0.99) AS p99
                  FROM email WHERE id NOT IN (SELECT id FROM gt_events WHERE type = 'email') GROUP BY 1)
        SELECT i.compte, count(*) AS incidents, min(i.day) AS premier, max(i.day) AS dernier,
               min(i.dest) AS dest_min, max(i.dest) AS dest_max, any_value(h.p99) AS dest_p99_habituel,
               count(*) FILTER (WHERE i.dest > h.p99) AS incidents_au_dela_habitude,
               (SELECT count(DISTINCT CAST(date AS DATE)) FROM logon WHERE "user" = i.compte
                AND activity = 'Logon') AS jours_avec_session,
               (SELECT count(*) FROM two WHERE two.compte = i.compte) AS jours_2_sessions,
               count(*) FILTER (WHERE (i.compte, i.day) IN (SELECT (compte, day) FROM two)) AS incidents_avec_2_sessions
        FROM incidents i JOIN habit h USING (compte) GROUP BY 1 ORDER BY 2 DESC""").df()
    save(usurp, "s5_usurpation_managers")
    n_inc = int(usurp.incidents.sum())
    s.append({"scenario": 3, "indicateur": "Incidents avec session + courriel alarmant (≥ 5 dest.) sous le compte du manager",
              "valeur": f"{n_inc} / {int((g.scenario == 3).sum())} ; {len(usurp)} comptes de managers seulement "
                        f"({' + '.join(str(x) for x in usurp.incidents)})"})
    top = usurp.iloc[0]
    s.append({"scenario": 3, "indicateur": f"Compte le plus touché : incidents répétés sans réaction",
              "valeur": f"{int(top.incidents)} usurpations du {pd.Timestamp(top.premier):%d/%m/%Y} "
                        f"au {pd.Timestamp(top.dernier):%d/%m/%Y}"})
    s.append({"scenario": 3, "indicateur": "Jours où ce manager ouvre 2 sessions = jours d'usurpation",
              "valeur": f"{int(top.incidents_avec_2_sessions)} / {int(top.jours_2_sessions)}"})
    s.append({"scenario": 3, "indicateur": "Destinataires du courriel alarmant vs 99e centile habituel du manager",
              "valeur": f"{int(usurp.dest_min.min())} à {int(usurp.dest_max.max())} "
                        f"(habituel ≤ {usurp.dest_p99_habituel.max():g}) ; au-delà de l'habitude dans "
                        f"{int(usurp.incidents_au_dela_habitude.sum())} cas sur {n_inc}"})
    return save(pd.DataFrame(s), "s5_generalisation")


def noise_check(con, ev_b: pd.DataFrame) -> pd.DataFrame:
    """Cas B : les signaux « évidents » a posteriori seraient-ils exploitables sans la clé ?
    On mesure combien de collaborateurs ordinaires les présentent aussi."""
    rcpt = ev_b[(ev_b.source == "Courriel") & ev_b.dans_cle & (ev_b.type_courriel == "externe")].detail
    dom = rcpt.str.split(" | ", regex=False).str[0].str.split("@").str[-1].mode().iloc[0]
    n_users = con.execute("SELECT count(*) FROM users").fetchone()[0]
    q = lambda sql: con.execute(sql).fetchone()[0]
    rows = [
        ("Courriels vers le domaine du recruteur concurrent",
         q(f"""SELECT count(DISTINCT "user") FROM email WHERE concat_ws(';', "to", cc, bcc) LIKE '%@{dom}%'""")),
        ("Courriels contenant le mot « resignation »",
         q("""SELECT count(DISTINCT "user") FROM email WHERE content LIKE '%resignation%'""")),
        ("Courriels externes contenant le mot « resume » (CV)",
         q("""SELECT count(DISTINCT "user") FROM email WHERE content LIKE '%resume%'
              AND len(list_filter(string_split(concat_ws(';', "to", cc, bcc), ';'),
                                  lambda x: x <> '' AND x NOT LIKE '%@dtaa.com')) > 0""")),
        ("Visites de sites d'emploi", q("SELECT count(DISTINCT \"user\") FROM user_day WHERE web_job > 0")),
    ]
    df = pd.DataFrame(rows, columns=["signal", "collaborateurs_concernes"])
    df["part_effectif_pct"] = (100 * df.collaborateurs_concernes / n_users).round(1)
    return save(df, "s5_cas_B_bruit_signaux")


# --------------------------------------------------------------------------- main
def main() -> None:
    sel = select_cases()
    print(sel.to_string(index=False))
    con = connect(read_only=True)
    syn_rows = []
    for _, s in sel.iterrows():
        ctx = context(con, s.user)
        al = alerts(con, s.user)
        ud = con.execute('SELECT * FROM user_day WHERE "user" = ? ORDER BY day', [s.user]).df()
        ud["day"] = pd.to_datetime(ud.day)
        key_days = pd.to_datetime(con.execute(
            'SELECT DISTINCT CAST(date AS DATE) FROM gt_events WHERE "user" = ?', [s.user]).df().iloc[:, 0])
        debut, fin = pd.Timestamp(s.debut), pd.Timestamp(s.fin)
        start = (debut - pd.Timedelta(days=LOOKBACK)).strftime("%Y-%m-%d")
        end = (ctx["derniere_activite"] + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        ev = event_log(con, s.user, start, end, ctx)
        save(ev, f"s5_cas_{s.cas}_chronologie")
        win = al[(al.day >= debut - pd.Timedelta(days=LOOKBACK)) & (al.day <= fin)]
        save(win[win.regles.notna() | win.ueba_top], f"s5_cas_{s.cas}_alertes")

        if s.scenario == 1:
            fig_case_a(ctx, ud, al, key_days, s)
        elif s.scenario == 2:
            fig_case_b(ctx, ud, al, ev, s)
            print(noise_check(con, ev).to_string(index=False))
        else:
            fig_case_c(ctx, ev, al, s)

        sig = win[win.regles.notna() | win.ueba_top].day.min()
        to_mgr = ev[(ev.source == "Courriel") & ev.dans_cle & (ev.type_courriel == "au manager")].ts
        sig_mgr = to_mgr.min().normalize() if len(to_mgr) else pd.NaT
        rel = lambda x: (pd.Timestamp(x) - debut).days if pd.notna(x) else None
        syn_rows.append({
            "cas": s.cas, "scenario": s.scenario, "user": s.user, "role": ctx["role"],
            "departement": ctx["department"], "manager": ctx["sup_user"], "mois_depart": ctx["mois_depart"],
            "debut": s.debut, "fin": s.fin, "duree_activite_jours": s.duree_activite_jours,
            "premier_signal": sig.date() if pd.notna(sig) else None,
            "alerte_critique": s.det_critiques, "alerte_crit_moy": s.det_crit_moy,
            "alerte_hybride": s.det_hybride, "derniere_activite": ctx["derniere_activite"].date(),
            "j_premier_signal": rel(sig), "j_alerte_crit_moy": rel(s.det_crit_moy),
            "j_alerte_hybride": rel(s.det_hybride), "j_derniere_activite": rel(ctx["derniere_activite"]),
            "message_au_manager": sig_mgr.date() if pd.notna(sig_mgr) else None,
            "j_signal_manager": rel(sig_mgr),
            "meilleur_rang_ueba_pendant_actes": int(al[(al.day >= debut) & (al.day <= fin)].rang_ueba.min()),
            "evenements_cle": int(con.execute('SELECT count(*) FROM gt_events WHERE "user" = ?',
                                              [s.user]).fetchone()[0]),
        })
    syn = save(pd.DataFrame(syn_rows), "s5_synthese_cas")
    print("\n" + syn.to_string(index=False))
    fig_synthesis(syn)
    gen = generalisation(con, sel)
    print("\n" + gen.to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
