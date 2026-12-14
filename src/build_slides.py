"""Sprint 7 — Support de soutenance (PowerPoint).

Construit livrables/soutenance.pptx (16:9, 15 diapositives, notes de l'orateur) à partir des mêmes
données que le rapport (outputs/tables et registres des Sprints 2 et 6). Graphiques natifs PowerPoint.
Sous Windows, si PowerPoint est installé, une version PDF est exportée pour relecture.

Usage : .venv\\Scripts\\python.exe -m src.build_slides
"""
from __future__ import annotations

import subprocess
import sys

import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt
from lxml import etree

from src.build_report import AUDITEURS, COPYRIGHT, DATE, ROLES, d_short, load, n, pc, row_of
from src.config import OUT_FIGURES, ROOT

OUT = ROOT / "livrables" / "soutenance.pptx"
OUT_PDF = OUT.with_suffix(".pdf")

NAVY = "1E2761"
NAVY_2 = "2E3B7A"
ICE = "CADCFC"
ICE_2 = "EEF3FD"
CORAL = "E04F5F"
SKY = "8FB3E8"
INK = "1F2430"
MUTED = "5F6675"
WHITE = "FFFFFF"
HEAD = "Cambria"
BODY = "Calibri"
W, H = 13.333, 7.5


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


class Deck:
    def __init__(self) -> None:
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(W), Inches(H)
        self.blank = self.prs.slide_layouts[6]
        self.no = 0

    # --- primitives
    def slide(self, dark: bool = False, notes: str = ""):
        s = self.prs.slides.add_slide(self.blank)
        self.no += 1
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = rgb(NAVY if dark else WHITE)
        if notes:
            s.notes_slide.notes_text_frame.text = notes
        if self.no > 1:
            self.text(s, "DATACORP · Audit du dispositif Insider Threats · Confidentiel", 0.6, 7.0, 8, 0.3,
                      size=10, color=ICE if dark else MUTED)
            self.text(s, str(self.no), 12.2, 7.0, 0.5, 0.3, size=10, color=ICE if dark else MUTED, align=PP_ALIGN.RIGHT)
        return s

    def text(self, s, content, x, y, w, h, size=16, color=INK, bold=False, font=BODY, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, italic=False, name=None):
        """content : str, ou liste de paragraphes ; un paragraphe = str ou liste de (texte, gras)."""
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        if name:
            tb.name = name
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = anchor
        paras = content if isinstance(content, list) else [content]
        for i, para in enumerate(paras):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            runs = para if isinstance(para, list) else [(para, bold)]
            for txt, b in runs:
                r = p.add_run()
                r.text = txt
                f = r.font
                f.size, f.bold, f.italic, f.name = Pt(size), b, italic, font
                f.color.rgb = rgb(color)
        return tb

    def bullets(self, s, items, x, y, w, h, size=16, color=INK, space=8):
        tb = self.text(s, [[(t, False)] if isinstance(t, str) else t for t in items], x, y, w, h, size=size, color=color)
        for p in tb.text_frame.paragraphs:
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", str(Emu(Inches(0.28))))
            pPr.set("indent", str(-Emu(Inches(0.28))))
            for tag in ("a:buNone", "a:buChar", "a:buAutoNum"):
                for e in pPr.findall(qn(tag)):
                    pPr.remove(e)
            buf = etree.SubElement(pPr, qn("a:buFont"))
            buf.set("typeface", "Arial")
            bu = etree.SubElement(pPr, qn("a:buChar"))
            bu.set("char", "•")
            p.space_after = Pt(space)
        return tb

    def box(self, s, x, y, w, h, fill=ICE_2, radius=0.08, shape=MSO_SHAPE.ROUNDED_RECTANGLE, line=None, name=None):
        sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
        if name:
            sh.name = name
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
        if line:
            sh.line.color.rgb = rgb(line)
            sh.line.width = Pt(1)
        else:
            sh.line.fill.background()
        if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
            sh.adjustments[0] = radius
        sh.shadow.inherit = False
        sh.text_frame.text = ""
        return sh

    def title(self, s, text, sub=None, dark=False):
        self.text(s, text, 0.6, 0.45, 12.1, 0.8, size=32, bold=True, font=HEAD, color=WHITE if dark else NAVY,
                  name="Titre")
        if sub:
            self.text(s, sub, 0.6, 1.25, 12.1, 0.5, size=16, color=ICE if dark else MUTED, name="Sous-titre")

    def stat(self, s, x, y, w, h, value, label, fill=ICE_2, vcolor=NAVY, lcolor=INK, vsize=44):
        self.box(s, x, y, w, h, fill=fill)
        self.text(s, value, x + 0.25, y + 0.2, w - 0.5, 0.9, size=vsize, bold=True, font=HEAD, color=vcolor)
        self.text(s, label, x + 0.25, y + 0.2 + vsize / 72 * 1.25, w - 0.5, h - 0.4 - vsize / 72 * 1.25,
                  size=14, color=lcolor)

    def circle_no(self, s, x, y, label, fill=NAVY, color=WHITE, d=0.5, size=14):
        c = self.box(s, x, y, d, d, fill=fill, shape=MSO_SHAPE.OVAL)
        tf = c.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = label
        r.font.size, r.font.bold, r.font.name = Pt(size), True, BODY
        r.font.color.rgb = rgb(color)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE

    def bar_chart(self, s, x, y, w, h, cats, series, colors, fmt='0" %"', maxv=100, legend=False, gap=60):
        cd = CategoryChartData()
        cd.categories = cats
        for name, vals in series:
            cd.add_series(name, vals)
        gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), cd)
        ch = gf.chart
        ch.font.size, ch.font.name = Pt(12), BODY
        ch.font.color.rgb = rgb(INK)
        ch.has_title = False
        ch.has_legend = legend
        if legend:
            ch.legend.position = XL_LEGEND_POSITION.TOP
            ch.legend.include_in_layout = False
            ch.legend.font.size = Pt(12)
        plot = ch.plots[0]
        plot.gap_width = gap
        plot.overlap = -10 if len(series) > 1 else 0
        plot.has_data_labels = True
        dl = plot.data_labels
        dl.number_format, dl.number_format_is_linked = fmt, False
        dl.position = XL_LABEL_POSITION.OUTSIDE_END
        dl.font.size = Pt(11)
        dl.font.color.rgb = rgb(INK)
        for ser, col in zip(plot.series, colors):
            ser.format.fill.solid()
            ser.format.fill.fore_color.rgb = rgb(col)
        va = ch.value_axis
        va.minimum_scale, va.maximum_scale = 0, maxv
        va.has_major_gridlines = True
        va.major_gridlines.format.line.color.rgb = rgb("E3E6EC")
        va.format.line.fill.background()
        va.tick_labels.font.size = Pt(10)
        va.tick_labels.font.color.rgb = rgb(MUTED)
        va.tick_labels.number_format, va.tick_labels.number_format_is_linked = fmt, False
        ca = ch.category_axis
        ca.reverse_order = True
        ca.format.line.color.rgb = rgb("C2C7D0")
        ca.tick_labels.font.size = Pt(12)
        return gf


# --------------------------------------------------------------------------- diapositives
def build(D: dict) -> Deck:
    K = Deck()
    inv, vt = D["s1_inventaire_sources"], D["s1_verite_terrain_resume"]
    ev3, ev4, sc4, d4 = D["s3_eval_regles"], D["s4_eval_ueba"], D["s4_eval_par_scenario"], D["s4_delai_detection_synthese"]
    C, F, RC = D["controls"], D["F"], D["R"]
    n_ins = int(vt.insiders.sum())
    crit = row_of(ev3, "detection", "Règles critiques (R05, R06, R08)")
    allr = row_of(ev3, "detection", "Toutes les règles")
    hyb_key = "Hybride : critiques + UEBA statistique — 5/jour"
    hyb = row_of(ev4, "detection", hyb_key)
    mat = [c["maturite"] for c in C if c["maturite"] is not None]
    st = pd.Series([c["statut"] for c in C]).value_counts()
    lv = pd.Series([f["niveau"] for f in F]).value_counts()
    lvc = pd.Series([f["niveau_cible"] for f in F]).value_counts()

    def delay(det):
        return d4[(d4.detection == det) & (d4.scenario.astype(str) == "2")].iloc[0]
    d_rules, d_hyb = delay("Règles critiques + moyennes (réf. Sprint 3)"), delay(hyb_key)

    # 1 — titre
    s = K.slide(dark=True, notes=(
        "Bonjour. Je présente l'audit du dispositif de prévention et de détection des menaces internes de DATACORP. "
        "La question posée par DATACORP : est-elle capable d'identifier un collaborateur à risque ou une tentative "
        "d'exfiltration ? Je donne la réponse tout de suite, puis je montre comment nous l'avons établie et ce que "
        "nous recommandons."))
    K.text(s, "DATACORP · Soutenance d'audit", 0.8, 1.6, 11, 0.5, size=18, color=ICE, bold=True)
    K.text(s, "Audit du dispositif de prévention et de détection des menaces internes", 0.8, 2.2, 11.2, 1.8,
           size=42, bold=True, font=HEAD, color=WHITE)
    K.text(s, "Insider Threats — capacité à identifier un collaborateur à risque ou une tentative d'exfiltration",
           0.8, 4.15, 11, 0.6, size=18, color=ICE)
    K.text(s, f"{DATE} · {AUDITEURS}", 0.8, 5.3, 8, 0.4, size=16, color=WHITE)
    K.text(s, f"Données : CERT Insider Threat Test Dataset r4.2 — {COPYRIGHT} Données brutes non redistribuables.",
           0.8, 6.7, 11.5, 0.4, size=10, color=SKY)

    # 2 — réponse
    s = K.slide(notes=(
        f"La réponse est non. {n_ins} insiders malveillants ont agi pendant la période observée, et aucun dispositif "
        "ne les a repérés : il n'existe aucune alerte, et aucun des trois canaux d'exfiltration n'est fermé. "
        f"Mais la bonne nouvelle, c'est que les journaux existent : trois règles simples en auraient repéré "
        f"{n(crit.insiders_detectes_sur_jour_malveillant)}, un dispositif hybride {n(hyb.insiders_detectes_sur_jour_malveillant)}."))
    K.title(s, "DATACORP ne sait pas aujourd'hui repérer un insider",
            "Réponse à la question posée, en trois chiffres")
    cards = [(str(n_ins), "insiders malveillants actifs pendant la période observée", NAVY, WHITE, ICE),
             ("0", "alerte en place : aucun SIEM, aucune règle, aucune analyse des journaux", CORAL, WHITE, WHITE),
             ("0 sur 3", "canaux d'exfiltration fermés : clés USB, web, messagerie personnelle", ICE_2, NAVY, INK)]
    for i, (v, l, fill, vc, lc) in enumerate(cards):
        K.stat(s, 0.6 + i * 4.1, 2.0, 3.8, 2.4, v, l, fill=fill, vcolor=vc, lcolor=lc, vsize=54)
    K.box(s, 0.6, 4.8, 12.1, 1.6, fill=ICE_2)
    K.text(s, [[("Mais la marche est accessible. ", True),
                (f"Avec les journaux existants, 3 règles simples auraient repéré "
                 f"{n(crit.insiders_detectes_sur_jour_malveillant)} insiders sur {n_ins} "
                 f"({n(crit.alertes_par_jour, 1)} alerte par jour), et un dispositif hybride "
                 f"{n(hyb.insiders_detectes_sur_jour_malveillant)} sur {n_ins} ({n(hyb.alertes_par_jour, 1)} alertes par jour).", False)]],
           0.95, 5.05, 11.4, 1.2, size=18, anchor=MSO_ANCHOR.MIDDLE)

    # 3 — démarche
    s = K.slide(notes=(
        "La démarche suit huit sprints. Deux garde-fous méthodologiques : chaque chiffre est produit par un "
        "programme et enregistré dans un fichier de résultats, donc reproductible ; et la clé de réponses du jeu de "
        "données ne sert qu'à mesurer la performance des détections, jamais à les régler. Seule exception, "
        "documentée : le choix des cas pour les investigations, comme dans une revue post-incident."))
    K.title(s, "Une démarche en huit sprints, preuves à l'appui", "Cadrage, tests, mesure, investigation, synthèse")
    steps = [("0", "Cadrage", "Mission, référentiels, méthode"), ("1", "Données", "5 journaux, qualité"),
             ("2", "Prévention", f"{len(C)} contrôles testés"), ("3", "Règles", "11 règles évaluées"),
             ("4", "UEBA", "Analyse comportementale"), ("5", "Enquêtes", "3 cas reconstitués"),
             ("6", "Synthèse", f"{len(F)} constats, {len(RC)} recos"), ("7", "Restitution", "Rapport, tableau de bord")]
    for i, (k, t1, t2) in enumerate(steps):
        x = 0.6 + i * 1.53
        K.circle_no(s, x + 0.45, 2.05, k, d=0.55, size=16, fill=NAVY if i not in (3, 4) else CORAL)
        K.text(s, t1, x, 2.75, 1.45, 0.35, size=15, bold=True, align=PP_ALIGN.CENTER, color=NAVY)
        K.text(s, t2, x, 3.1, 1.45, 0.7, size=12, align=PP_ALIGN.CENTER, color=MUTED)
    K.box(s, 0.6, 4.25, 5.9, 2.3, fill=ICE_2)
    K.text(s, "Chaîne de preuve", 0.9, 4.45, 5.3, 0.4, size=18, bold=True, color=NAVY)
    K.text(s, "Constat → critère → preuve → cause → impact → recommandation. Chaque chiffre vient d'un fichier "
              "de résultats produit par un programme : l'analyse est entièrement reproductible.",
           0.9, 4.95, 5.3, 1.5, size=15)
    K.box(s, 6.8, 4.25, 5.9, 2.3, fill=ICE_2)
    K.text(s, "Clé de réponses : pour mesurer, pas pour régler", 7.1, 4.45, 5.4, 0.4, size=18, bold=True, color=NAVY)
    K.text(s, "Seuils fixés avant toute évaluation. La clé ne sert qu'à mesurer la détection, et à choisir les "
              "cas d'investigation (revue post-incident).", 7.1, 4.95, 5.3, 1.5, size=15)

    # 4 — données
    s = K.slide(notes=(
        "Les données : cinq journaux, un annuaire mensuel et des profils de personnalité. "
        f"{n(inv.lignes.sum() / 1e6, 1)} millions d'événements sur 16 mois, pour {n(1000)} collaborateurs. "
        "Les sources sont complètes et cohérentes : c'est le point fort de DATACORP. Limites : ce sont des données "
        "synthétiques, avec une proportion d'insiders bien plus élevée que dans la réalité, et nous n'avons pas pu "
        "mener d'entretiens ; l'absence d'un contrôle est donc souvent déduite des journaux."))
    K.title(s, "Des journaux complets, cohérents… et inexploités",
            f"Du {d_short(inv.debut.min())} au {d_short(inv.fin.max())} — jeu de données CERT r4.2 (synthétique)")
    stats = [(f"{n(inv.lignes.sum() / 1e6, 1)} M", "événements journalisés"), (n(1000), "collaborateurs, tous couverts"),
             ("5", "sources : sessions, USB, fichiers, courriels, web"), (str(n_ins), "insiders, en 3 scénarios")]
    for i, (v, l) in enumerate(stats):
        K.stat(s, 0.6 + i * 3.08, 2.0, 2.85, 2.0, v, l, vsize=40)
    labels = {1: "Exfiltration par clé USB et site de fuite", 2: "Départ avec exfiltration progressive",
              3: "Sabotage par un administrateur, usurpation"}
    for i, r in enumerate(vt.itertuples()):
        y = 4.45 + i * 0.7
        K.circle_no(s, 0.6, y, str(r.scenario), d=0.5)
        K.text(s, [[(f"Scénario {r.scenario} — {labels[int(r.scenario)]} ", True), (f"· {n(r.insiders)} insiders", False)]],
               1.3, y + 0.08, 7.5, 0.4, size=16)
    K.box(s, 8.9, 4.45, 3.8, 1.95, fill=ICE_2)
    K.text(s, [[("Limites", True)], [("Données synthétiques ; 7 % d'insiders ; pas d'entretiens : contrôles déduits des journaux.", False)]],
           9.15, 4.6, 3.35, 1.7, size=14, color=INK)

    # 5 — prévention
    usb, web = D["s2_usb_synthese"].iloc[0], D["s2_web_categories"].set_index("categorie")
    adm = D["s2_privileges"][D["s2_privileges"].population == "ITAdmin"].iloc[0]
    dep = D["s2_departs_synthese"].iloc[0]
    s = K.slide(notes=(
        f"Sur {len(C)} contrôles de prévention, aucun n'est en place de façon satisfaisante. Les canaux "
        f"d'exfiltration sont tous ouverts : {n(usb.users_usb)} collaborateurs utilisent des clés USB sans contrôle, "
        "aucune catégorie web n'est filtrée, même les sites de fuite et de keyloggers. Les administrateurs se "
        "connectent sur des centaines de postes avec leur compte nominatif. Maturité moyenne : "
        f"{n(sum(mat) / len(mat), 1)} sur 5."))
    K.title(s, "Prévention : tous les canaux d'exfiltration sont ouverts",
            f"{len(C)} contrôles testés à partir des journaux — maturité moyenne {n(sum(mat) / len(mat), 1)} / 5")
    seg = [("Absent", st.get("Absent", 0), CORAL, WHITE), ("Partiel", st.get("Partiel", 0), SKY, NAVY),
           ("Non évaluable", st.get("Non évaluable", 0), "D5D9E0", INK), ("Existant", st.get("Existant", 0), NAVY, WHITE)]
    x0, tot = 0.6, len(C)
    for lab, cnt, fill, col in seg:
        if not cnt:
            continue
        w = 12.1 * cnt / tot
        K.box(s, x0, 2.0, w - 0.04, 0.75, fill=fill, radius=0.12)
        K.text(s, f"{cnt} {lab.lower()}{'s' if cnt > 1 and lab != 'Non évaluable' else ''}", x0 + 0.15, 2.0, w - 0.3, 0.75,
               size=16, bold=True, color=col, anchor=MSO_ANCHOR.MIDDLE)
        x0 += w
    K.text(s, f"Aucun contrôle « existant ». Les non évaluables (programme, sensibilisation, RH) demandent des entretiens.",
           0.6, 2.85, 12, 0.4, size=13, color=MUTED)
    tiles = [("Utilisateurs de clés USB", n(usb.users_usb), f"{n(usb.fichiers_copies)} fichiers copiés, sans blocage ni identification du périphérique"),
             ("Visiteurs d'un site de fuite", n(web.loc['Sites de fuite / divulgation'].utilisateurs), "aucune catégorie web filtrée, keyloggers compris"),
             ("Postes par administrateur", n(adm.postes_median), f"en médiane ; {n(adm.pct_logons_hors_heures_moyen, 0)} % des connexions hors heures"),
             ("Comptes actifs après départ", f"{n(dep.comptes_utilises_apres_retrait_annuaire)} / {n(dep.departs)}", "encore utilisés après la sortie de l'annuaire")]
    for i, (h, v, d) in enumerate(tiles):
        x = 0.6 + i * 3.08
        K.box(s, x, 3.5, 2.85, 2.95, fill=ICE_2)
        K.text(s, h, x + 0.25, 3.7, 2.4, 0.4, size=14, bold=True, color=MUTED)
        K.text(s, v, x + 0.25, 4.1, 2.4, 0.75, size=36, bold=True, font=HEAD, color=NAVY)
        K.text(s, d, x + 0.25, 4.95, 2.4, 1.4, size=14)

    # 6 — règles
    names = [("Règles critiques (R05, R06, R08)", "3 règles critiques"), ("Règles critiques + moyennes", "6 règles crit. + moy."),
             ("Toutes les règles", "11 règles")]
    rows = [row_of(ev3, "detection", k) for k, _ in names]
    s = K.slide(notes=(
        f"Nous avons simulé onze règles de type SIEM, tirées des référentiels. Trois règles critiques suffisent à "
        f"repérer {pc(crit.rappel_utilisateurs)} des insiders, pour {n(crit.alertes_par_jour, 1)} alerte par jour. "
        f"Ajouter des règles dégrade vite le dispositif : avec les onze, {n(allr.pct_population_signalee, 0)} % du "
        "personnel est signalé. Et le scénario de départ avec exfiltration progressive échappe largement aux règles."))
    K.title(s, f"Trois règles simples auraient repéré {pc(crit.rappel_utilisateurs)} des insiders",
            "Part des 70 insiders détectés un jour d'acte malveillant, selon le nombre de règles activées")
    K.bar_chart(s, 0.5, 1.9, 7.4, 4.7, [lbl for _, lbl in names],
                [("Insiders détectés", [round(100 * r.rappel_utilisateurs, 1) for r in rows])], [NAVY], maxv=100)
    for i, r in enumerate(rows):
        y = 2.3 + i * 1.45
        K.box(s, 8.3, y, 4.4, 1.3, fill=CORAL if i == 2 else ICE_2)
        col = WHITE if i == 2 else INK
        K.text(s, [[(f"{n(r.alertes_par_jour, 1)} alerte{'s' if r.alertes_par_jour >= 2 else ''} par jour", True)],
                   [(f"{n(r.utilisateurs_signales)} personnes signalées ({n(r.pct_population_signalee, 0)} % du personnel)", False)]],
               8.55, y + 0.18, 4.0, 1.0, size=15, color=col)
    K.text(s, "Charge d'alertes correspondante", 8.3, 1.9, 4.4, 0.35, size=14, color=MUTED, bold=True)

    # 7 — UEBA et hybride
    keys = [("Règles critiques (réf. Sprint 3)", "Règles critiques"),
            ("Règles critiques + moyennes (réf. Sprint 3)", "Règles crit. + moy."),
            ("UEBA statistique — 5/jour", "UEBA seule, 5/jour"),
            (hyb_key, "Hybride, 5/jour")]
    sc = [row_of(sc4, "detection", k) for k, _ in keys]
    s = K.slide(notes=(
        "L'analyse comportementale compare chaque collaborateur à lui-même et à ses pairs. Seule, elle ne fait pas "
        "mieux que des règles bien choisies. Son apport, c'est le scénario 2, le départ avec exfiltration progressive : "
        f"combinée aux règles critiques, elle en repère {pc(sc[3].rappel_scenario_2)}, et surtout en "
        f"{n(d_hyb.delai_median_jours)} jours en médiane au lieu de {n(d_rules.delai_median_jours)}, alors que "
        f"l'activité dure {n(d_rules.duree_activite_mediane)} jours. On peut donc intervenir avant la fin. "
        "Les profils psychométriques, eux, n'apportent rien."))
    K.title(s, "L'hybride détecte à temps le départ avec exfiltration",
            "Part des insiders détectés par scénario — règles critiques + analyse comportementale (UEBA)")
    K.bar_chart(s, 0.5, 1.85, 7.6, 4.85, [lbl for _, lbl in keys],
                [(f"Scénario {k}", [round(100 * getattr(r, f"rappel_scenario_{k}"), 1) for r in sc]) for k in (1, 2, 3)],
                [NAVY, CORAL, SKY], maxv=110, legend=True, gap=50)
    K.stat(s, 8.5, 1.95, 4.2, 2.15, f"{n(d_hyb.delai_median_jours)} jours",
           f"délai médian de détection du scénario 2 (hybride), contre {n(d_rules.delai_median_jours)} jours avec les règles",
           fill=NAVY, vcolor=WHITE, lcolor=ICE, vsize=44)
    K.stat(s, 8.5, 4.3, 4.2, 2.35, f"{pc(hyb.rappel_utilisateurs)}",
           f"des insiders détectés par l'hybride, pour {n(hyb.alertes_par_jour, 1)} alertes par jour : la charge d'un analyste à temps partiel",
           vsize=44)

    # 8 — investigations
    s5, us = D["s5_synthese_cas"].set_index("cas"), D["s5_usurpation_managers"]
    a, b, c = s5.loc["A"], s5.loc["B"], s5.loc["C"]
    top = us.sort_values("incidents", ascending=False).iloc[0]
    s = K.slide(notes=(
        "Trois incidents reconstitués à partir des seuls journaux. Cas A : la préparation, des copies USB de nuit, "
        f"était visible {-int(a.j_premier_signal)} jours avant le premier acte retenu. Cas B : un utilisateur habituel "
        "de clés USB double sa fréquence de branchements ; aucune règle ne se déclenche, mais il a annoncé sa démission "
        "à son manager, et l'exfiltration a continué. Cas C : un administrateur piège le poste de son manager et envoie "
        f"un courriel alarmant sous son identité ; le même compte a été usurpé {n(top.incidents)} fois sans réaction."))
    K.title(s, "Trois incidents reconstitués : les signaux étaient là",
            "Investigation post-incident à partir des seuls journaux (J0 = premier acte avéré)")
    cases = [("A", f"Scénario {a.scenario} · {ROLES.get(a.role, a.role)}", "Exfiltration par clé USB",
              f"Copies USB massives, de nuit, pour la première fois : signal à J−{-int(a.j_premier_signal)}, "
              "avant même le premier acte retenu.", "Détectable, et tôt"),
             ("B", f"Scénario {b.scenario} · {ROLES.get(b.role, b.role)}", f"Exfiltration sur {n(b.duree_activite_jours)} jours",
              f"Dérive lente des branchements USB, noyée au quotidien. Démission annoncée au manager à J+{n(b.j_signal_manager)}, "
              "l'exfiltration continue.", "Aucune alerte"),
             ("C", f"Scénario {c.scenario} · {ROLES.get(c.role, c.role)}", "Sabotage et usurpation",
              f"Keylogger posé sur le poste du manager, courriel alarmant sous son nom. Même compte usurpé "
              f"{n(top.incidents)} fois en {round((pd.Timestamp(top.dernier) - pd.Timestamp(top.premier)).days / 30.44)} mois.",
              "Alerte, mais aucune réaction")]
    for i, (k, who, what, body, verdict) in enumerate(cases):
        x = 0.6 + i * 4.1
        K.box(s, x, 1.95, 3.8, 4.7, fill=ICE_2)
        K.circle_no(s, x + 0.3, 2.2, k, d=0.6, size=20, fill=CORAL if k == "B" else NAVY)
        K.text(s, what, x + 1.1, 2.2, 2.55, 0.65, size=17, bold=True, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)
        K.text(s, who, x + 0.3, 3.0, 3.3, 0.35, size=13, color=MUTED)
        K.text(s, body, x + 0.3, 3.45, 3.25, 2.3, size=15)
        K.text(s, verdict, x + 0.3, 5.95, 3.3, 0.4, size=15, bold=True, color=CORAL if k != "A" else NAVY)

    # 9 — signaux humains
    g = D["s5_generalisation"]

    def val(prefix):
        return g[g.indicateur.str.startswith(prefix)].valeur.iloc[0]
    s = K.slide(notes=(
        "Le constat le plus important des investigations : les signaux humains arrivent toujours chez le manager, "
        "et s'y arrêtent. Démission annoncée par courriel dans tous les cas du scénario 2, griefs exprimés dans tous "
        "les cas du scénario 3. Un simple circuit manager ou RH vers la sécurité, avec une vigilance proportionnée "
        "pendant le préavis, est la mesure la plus efficace et la moins intrusive."))
    K.title(s, "Les signaux humains restent chez le manager",
            "Vérifié sur l'ensemble des insiders des scénarios 2 et 3")
    items = [(val("Courriel de la clé adressé au manager"), "démissions annoncées par courriel au manager (scénario 2)"),
             (val("Branchements USB poursuivis").split(" (")[0], "insiders qui continuent à copier sur USB après l'annonce"),
             (val("Courriels de griefs au manager"), "sabotages précédés de griefs exprimés au manager (scénario 3)")]
    for i, (v, l) in enumerate(items):
        K.stat(s, 0.6 + i * 4.1, 2.0, 3.8, 2.3, v.replace(" / ", " sur "), l, vsize=44,
               fill=NAVY if i == 1 else ICE_2, vcolor=WHITE if i == 1 else NAVY, lcolor=ICE if i == 1 else INK)
    K.box(s, 0.6, 4.7, 12.1, 1.75, fill=ICE_2)
    K.text(s, [[("Ce qu'il manque : ", True), ("un circuit manager / RH → sécurité. ", False)],
               [("Une démission ou un conflit déclenche une vigilance proportionnée pendant le préavis : revue de l'activité "
                 "USB, rappel des obligations de confidentialité, entretien de sortie avec restitution des supports.", False)]],
           0.95, 4.9, 11.4, 1.4, size=16)

    # 10 — carte des risques
    s = K.slide(notes=(
        f"Onze constats, cotés probabilité fois impact. {lv.get('Critique', 0)} sont critiques : absence de détection, "
        "supports amovibles, web et messagerie, comptes à privilèges, circuit RH, gestion des incidents. "
        f"Après la feuille de route, la cible est de {lvc.get('Moyen', 0)} risques moyens et {lvc.get('Faible', 0)} faibles. "
        "Le risque ne disparaît pas, mais un insider ne peut plus agir longtemps sans être vu."))
    K.title(s, f"{lv.get('Critique', 0)} risques critiques sur {len(F)}, ramenés à moyen ou faible",
            "Carte des risques : aujourd'hui et après la feuille de route")
    pic = s.shapes.add_picture(str(OUT_FIGURES / "s6_carte_risques.png"), Inches(0.5), Inches(1.8), width=Inches(7.9))
    pic.name = "Carte des risques"
    crit_f = [f for f in sorted(F, key=lambda f: (-f["score"], f["id"])) if f["niveau"] == "Critique"]
    x_txt = 0.6 + pic.width / 914400 + 0.3
    K.text(s, "Les risques critiques", x_txt, 1.9, W - x_txt - 0.6, 0.4, size=16, bold=True, color=NAVY)
    short = {"Détection": "Aucune détection", "Canaux d'exfiltration": None, "Accès et privilèges": "Comptes à privilèges",
             "Ressources humaines": "Aucun circuit RH → sécurité", "Gouvernance": "Aucune gestion des incidents"}
    labels = {"C02": "Supports amovibles ouverts", "C03": "Web et messagerie ouverts"}
    K.bullets(s, [[(f"{f['id']} ", True), (labels.get(f["id"]) or short.get(f["domaine"]) or f["titre"], False)]
                  for f in crit_f], x_txt, 2.4, W - x_txt - 0.6, 4.3, size=15, space=8)
    K.box(s, 0.6, 5.8, 12.1, 0.85, fill=ICE_2)
    K.text(s, [[("Aujourd'hui : ", False), (f"{lv.get('Critique', 0)} critiques, {lv.get('Élevé', 0)} élevés, "
                                             f"{lv.get('Moyen', 0)} moyen", True),
                ("   →   après la feuille de route : ", False),
                (f"{lvc.get('Moyen', 0)} moyens, {lvc.get('Faible', 0)} faibles", True)]],
           0.9, 5.8, 11.5, 0.85, size=18, color=NAVY, anchor=MSO_ANCHOR.MIDDLE)

    # 11 — mesures immédiates
    qw = [r for r in RC if r["horizon"] == "Quick win"]
    s = K.slide(notes=(
        "Les mesures immédiates : elles s'appuient sur l'existant et coûtent peu. Activer les trois règles critiques ; "
        "bloquer les catégories web à risque ; créer le circuit RH vers la sécurité ; organiser la réponse aux "
        "incidents et traiter en urgence les comptes usurpés ; mettre la surveillance en conformité, en supprimant "
        "notamment les profils de personnalité ; et bloquer les clés USB pour ceux qui n'en ont pas besoin."))
    K.title(s, "Six mesures immédiates, sur les outils existants",
            "Lancées dans les 3 à 6 premiers mois — chaque risque critique en a au moins une")
    for i, r in enumerate(qw):
        col, row = i % 2, i // 2
        x, y = 0.6 + col * 6.15, 1.95 + row * 1.6
        K.box(s, x, y, 5.95, 1.4, fill=ICE_2)
        K.circle_no(s, x + 0.25, y + 0.42, r["id"].replace("RC", ""), d=0.56, size=14,
                    fill=CORAL if i == 0 else NAVY)
        K.text(s, r["titre"], x + 1.05, y + 0.18, 4.7, 0.65, size=15, bold=True, color=NAVY)
        K.text(s, f"{r['porteur']} · M{r['debut']} – M{r['fin']} · effort {r['effort'].lower()}", x + 1.05, y + 0.88,
               4.7, 0.4, size=13, color=MUTED)

    # 12 — feuille de route
    s = K.slide(notes=(
        "La feuille de route sur 24 mois : les mesures immédiates d'abord, puis le court terme (désactivation des "
        "comptes au départ, comptes à privilèges, durcissement des postes), puis le moyen terme : détection hybride, "
        "journalisation enrichie, classification des données. Le tout porté par un programme de gestion de la menace "
        "interne, sous la responsabilité de la direction générale."))
    K.title(s, "Une feuille de route sur 24 mois, portée par la direction",
            f"{len(RC)} recommandations : 6 immédiates, {sum(r['horizon'] in ('Court terme', 'Moyen terme') for r in RC)} à court et moyen terme, 1 programme")
    pic = s.shapes.add_picture(str(OUT_FIGURES / "s6_feuille_de_route.png"), Inches(0.6), Inches(1.85), width=Inches(8.4))
    pic.name = "Feuille de route"
    K.box(s, 9.3, 1.85, 3.4, 4.8, fill=ICE_2)
    K.text(s, "Dépendances clés", 9.55, 2.05, 3.0, 0.4, size=16, bold=True, color=NAVY)
    K.bullets(s, ["La détection hybride (RC11) s'appuie sur les premières règles (RC01) et le circuit RH (RC03).",
                  "Les restrictions USB et messagerie suivent l'information des salariés et du CSE.",
                  "Le bastion (RC08) prolonge l'authentification forte d'urgence (RC04)."],
              9.55, 2.55, 2.95, 4.0, size=14, space=8)

    # 13 — limites
    s = K.slide(notes=(
        "Trois limites à garder en tête. Les données sont synthétiques et contiennent beaucoup plus d'insiders que la "
        "réalité : les taux de détection sont indicatifs, les précisions surestimées. Nous n'avons pas pu mener "
        "d'entretiens : trois contrôles organisationnels restent à confirmer. Enfin, toute détection doit respecter "
        "le droit : information des salariés et du CSE, analyse d'impact, proportionnalité."))
    K.title(s, "Ce que l'audit ne permet pas de dire", "Limites et points à confirmer")
    lims = [("Données synthétiques", f"{pc(n_ins / 1000)} d'insiders, bien au-dessus de la réalité : taux de détection indicatifs, précisions surestimées."),
            ("Pas d'entretiens", "Contrôles déduits des journaux ; programme, sensibilisation et clauses RH (P14 – P16) à confirmer."),
            ("Cadre juridique", "Toute détection suppose information des salariés et du CSE, AIPD et proportionnalité (RGPD, Code du travail).")]
    for i, (h, d) in enumerate(lims):
        y = 1.95 + i * 1.55
        K.circle_no(s, 0.6, y + 0.2, str(i + 1), d=0.6, size=18)
        K.text(s, h, 1.5, y + 0.1, 11, 0.45, size=19, bold=True, color=NAVY)
        K.text(s, d, 1.5, y + 0.6, 11, 0.7, size=16)

    # 14 — conclusion
    s = K.slide(dark=True, notes=(
        "Pour conclure : DATACORP a les journaux, il lui manque l'organisation pour s'en servir. La priorité n'est pas "
        "d'acheter un outil, mais de désigner un responsable, de relier RH, managers et sécurité, et de remplacer une "
        "collecte massive et intrusive par une détection ciblée. L'objectif : passer d'une maturité de "
        f"{n(sum(mat) / len(mat), 1)} à au moins 3 sur 5 en 24 mois."))
    K.title(s, "Conclusion : la priorité est organisationnelle", dark=True)
    pts = [("1", "Les journaux suffisent", f"pour détecter {n(hyb.insiders_detectes_sur_jour_malveillant)} insiders sur {n_ins} avec une charge raisonnable."),
           ("2", "Le signal humain d'abord", "un circuit manager / RH → sécurité couvre le cas le plus fréquent."),
           ("3", "Mieux surveiller, moins collecter", "une détection ciblée et encadrée remplace la collecte massive.")]
    for i, (k, h, d) in enumerate(pts):
        x = 0.6 + i * 4.1
        K.box(s, x, 1.9, 3.8, 3.1, fill=NAVY_2)
        K.circle_no(s, x + 0.3, 2.15, k, fill=CORAL, d=0.6, size=18)
        K.text(s, h, x + 0.3, 2.95, 3.25, 0.8, size=20, bold=True, font=HEAD, color=WHITE)
        K.text(s, d, x + 0.3, 3.8, 3.25, 1.1, size=15, color=ICE)
    K.text(s, [[("Maturité ", False), (f"{n(sum(mat) / len(mat), 1)} / 5", True), (" aujourd'hui  →  cible ", False),
                ("≥ 3 / 5", True), (" à 24 mois", False)]], 0.6, 5.45, 12.1, 0.6, size=22, color=WHITE)

    # 15 — questions
    s = K.slide(dark=True, notes="Merci. Je suis à votre disposition pour vos questions. Annexes disponibles dans le rapport : matrice des contrôles, règles de détection, chronologies des cas.")
    K.text(s, "Merci", 0.8, 2.3, 11, 1.2, size=54, bold=True, font=HEAD, color=WHITE)
    K.text(s, "Questions et échanges", 0.8, 3.5, 11, 0.6, size=24, color=ICE)
    K.text(s, "Rapport d'audit · tableau de bord de détection · classeur des constats et recommandations",
           0.8, 4.4, 11.5, 0.5, size=16, color=SKY)
    return K


PS_EXPORT = r"""
$ErrorActionPreference = 'Stop'
$pp = New-Object -ComObject PowerPoint.Application
try {
  $p = $pp.Presentations.Open('{pptx}', $true, $false, $false)
  $p.SaveAs('{pdf}', 32)
  $p.Close()
} finally { $pp.Quit() }
"""


def main() -> None:
    K = build(load())
    K.prs.core_properties.title = "Soutenance — Audit Insider Threats DATACORP"
    K.prs.core_properties.author = AUDITEURS
    K.prs.core_properties.language = "fr-FR"
    K.prs.save(OUT)
    print(f"Soutenance : {OUT.relative_to(ROOT)} ({K.no} diapositives)")
    if sys.platform == "win32":
        res = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                              PS_EXPORT.replace("{pptx}", str(OUT)).replace("{pdf}", str(OUT_PDF))],
                             capture_output=True, text=True, timeout=300)
        print("PDF :", OUT_PDF.relative_to(ROOT) if not res.returncode else "export impossible — " + res.stderr.strip()[:200])


if __name__ == "__main__":
    main()
