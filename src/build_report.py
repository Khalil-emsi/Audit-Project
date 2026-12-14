"""Sprint 7 — Rapport d'audit (Word).

Construit livrables/rapport_audit.docx à partir des tables de outputs/tables/, des figures de
outputs/figures/ et des registres des Sprints 2 et 6 (build_controls, build_findings,
build_recommendations). Aucun chiffre n'est saisi à la main.

Sous Windows, si Microsoft Word est installé, le sommaire et les numéros de page sont mis à
jour automatiquement et une version PDF est exportée (livrables/rapport_audit.pdf).
Sinon, Word propose de mettre à jour les champs à l'ouverture.

Usage : .venv\\Scripts\\python.exe -m src.build_report
"""
from __future__ import annotations

import re
import subprocess
import sys

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from src.build_s2_matrix import build_controls
from src.build_s6_findings import LEVELS, POINTS_A_CONFIRMER, PROBA, IMPACT, build_findings, build_recommendations
from src.config import OUT_FIGURES, OUT_TABLES, ROOT

OUT = ROOT / "livrables" / "rapport_audit.docx"
OUT_PDF = OUT.with_suffix(".pdf")

DATE = "6 décembre 2026"
VERSION = "1.0 — version finale"
AUDITEURS = "Khalil Aaraba et Walid Benhachimi"  # page de garde du rapport et de la soutenance
NAVY = "1F3864"
LIGHT = "EAF1FB"
GREY = "F2F2F2"
FONT = "Calibri"
WIDTH = 16.6  # largeur utile en cm (A4, marges de 2,2 cm)
NBSP = " "
COPYRIGHT = "Copyright © 2011 ExactData, LLC, All Rights Reserved."

MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
          "septembre", "octobre", "novembre", "décembre"]
ROLES = {"Salesman": "commercial", "Mathematician": "mathématicien", "ITAdmin": "administrateur informatique"}
LEVEL_COLORS = {name: (bg, fg) for _, name, bg, fg in LEVELS}


# --------------------------------------------------------------------------- formats
def t(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT_TABLES / f"{name}.csv")


def n(x, dec: int = 0) -> str:
    """Nombre au format français, espaces insécables comme séparateur de milliers."""
    s = f"{x:,.{dec}f}".replace(",", NBSP).replace(".", ",")
    return s


def pc(x: float, dec: int = 0) -> str:
    return f"{n(100 * x, dec)}{NBSP}%"


def d_long(s) -> str:
    ts = pd.Timestamp(s)
    return f"{ts.day} {MONTHS[ts.month - 1]} {ts.year}"


def d_short(s) -> str:
    return pd.Timestamp(s).strftime("%d/%m/%Y")


def jday(x) -> str:
    x = int(x)
    return "J0" if x == 0 else (f"J+{x}" if x > 0 else f"J−{-x}")


def typo(s: str) -> str:
    """Espaces insécables : milliers, avant % et avant les deux-points des sigles chiffrés."""
    s = re.sub(r"(\d) (\d{3})\b", f"\\1{NBSP}\\2", s)
    s = re.sub(r"(\d) (\d{3})\b", f"\\1{NBSP}\\2", s)
    return s.replace(" %", f"{NBSP}%")


# --------------------------------------------------------------------------- bas niveau docx
def shade(cell, fill: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:shd")):
        tcPr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def row_flags(row, header: bool = False) -> None:
    trPr = row._tr.get_or_add_trPr()
    cs = OxmlElement("w:cantSplit")
    cs.set(qn("w:val"), "true")
    trPr.append(cs)
    if header:
        th = OxmlElement("w:tblHeader")
        th.set(qn("w:val"), "true")
        trPr.append(th)


def table_borders(table, color: str = "BFBFBF") -> None:
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tblPr.append(borders)


def add_field(paragraph, instr: str, placeholder: str = "") -> None:
    """Champ Word (PAGE, NUMPAGES, TOC…)."""
    def fld(kind: str):
        r = OxmlElement("w:r")
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), kind)
        r.append(fc)
        return r
    p = paragraph._p
    p.append(fld("begin"))
    r = OxmlElement("w:r")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r.append(it)
    p.append(r)
    p.append(fld("separate"))
    r = OxmlElement("w:r")
    tx = OxmlElement("w:t")
    tx.text = placeholder
    r.append(tx)
    p.append(r)
    p.append(fld("end"))


def set_style_font(style, size: float, bold: bool = False, color: str | None = None,
                   italic: bool = False) -> None:
    style.font.name = FONT
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = italic
    if color:
        style.font.color.rgb = RGBColor.from_string(color)
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for att in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rfonts.attrib.pop(qn(att), None)
    for att in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(att), FONT)


# --------------------------------------------------------------------------- rédaction
class Report:
    def __init__(self) -> None:
        self.doc = Document()
        self.fig_no = 0
        self.tab_no = 0
        self._setup()

    # --- mise en page et styles
    def _setup(self) -> None:
        doc = self.doc
        sec = doc.sections[0]
        sec.page_width, sec.page_height = Cm(21), Cm(29.7)
        sec.left_margin = sec.right_margin = Cm(2.2)
        sec.top_margin, sec.bottom_margin = Cm(2.3), Cm(2.0)
        sec.header_distance = sec.footer_distance = Cm(1.0)
        sec.different_first_page_header_footer = True

        st = doc.styles
        set_style_font(st["Normal"], 10.5)
        st["Normal"].paragraph_format.space_after = Pt(6)
        st["Normal"].paragraph_format.line_spacing = 1.12
        for name, size, before, after, pbb in (("Heading 1", 17, 0, 12, True),
                                              ("Heading 2", 13.5, 16, 6, False),
                                              ("Heading 3", 11.5, 12, 4, False)):
            s = st[name]
            set_style_font(s, size, bold=True, color=NAVY)
            pf = s.paragraph_format
            pf.space_before, pf.space_after = Pt(before), Pt(after)
            pf.keep_with_next = True
            pf.page_break_before = pbb
        set_style_font(st["Title"], 26, bold=True, color=NAVY)
        st["Title"].paragraph_format.space_after = Pt(6)
        # Le style Title du modèle porte une bordure basse : on la retire
        ppr = st["Title"].element.get_or_add_pPr()
        for b in ppr.findall(qn("w:pBdr")):
            ppr.remove(b)
        for name in ("List Bullet", "List Number"):
            set_style_font(st[name], 10.5)
            st[name].paragraph_format.space_after = Pt(3)
        set_style_font(st["Caption"], 9, italic=True, color="404040")
        st["Caption"].paragraph_format.space_after = Pt(10)
        st["Caption"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        # Langue de vérification : français
        lang = OxmlElement("w:lang")
        lang.set(qn("w:val"), "fr-FR")
        st["Normal"].element.get_or_add_rPr().append(lang)

        # En-tête et pied de page (pas sur la page de garde)
        hp = sec.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = hp.add_run("DATACORP — Audit du dispositif Insider Threats · Confidentiel")
        r.font.size, r.font.color.rgb = Pt(8.5), RGBColor.from_string("7F7F7F")
        fp = sec.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for txt, fld in (("Page ", "PAGE"), (" sur ", "NUMPAGES")):
            r = fp.add_run(txt)
            r.font.size = Pt(8.5)
            add_field(fp, fld, "1")
        for r in fp.runs:
            r.font.size = Pt(8.5)

        # Word met à jour les champs à l'ouverture si l'automatisation COM n'est pas disponible
        settings = doc.settings.element
        uf = OxmlElement("w:updateFields")
        uf.set(qn("w:val"), "true")
        settings.append(uf)

    # --- texte
    def runs(self, p, text: str, size: float | None = None, color: str | None = None) -> None:
        """Ajoute du texte avec **gras** et *italique* (balises simples)."""
        for part in re.split(r"(\*\*.+?\*\*|\*[^*]+?\*|`[^`]+`)", typo(text)):
            if not part:
                continue
            if part.startswith("`"):
                r = p.add_run(part[1:-1])
                r.font.name = "Consolas"
                r.font.size = Pt((size or 10.5) - 1)
                if color:
                    r.font.color.rgb = RGBColor.from_string(color)
                continue
            if part.startswith("**"):
                r = p.add_run(part[2:-2])
                r.bold = True
            elif part.startswith("*"):
                r = p.add_run(part[1:-1])
                r.italic = True
            else:
                r = p.add_run(part)
            if size:
                r.font.size = Pt(size)
            if color:
                r.font.color.rgb = RGBColor.from_string(color)

    def h1(self, text: str) -> None:
        self.doc.add_heading(text, level=1)

    def h2(self, text: str) -> None:
        self.doc.add_heading(text, level=2)

    def h3(self, text: str) -> None:
        self.doc.add_heading(text, level=3)

    def p(self, text: str, align=None, size=None, space_after=None, keep_next=False):
        para = self.doc.add_paragraph()
        self.runs(para, text, size=size)
        if align:
            para.alignment = align
        if space_after is not None:
            para.paragraph_format.space_after = Pt(space_after)
        if keep_next:
            para.paragraph_format.keep_with_next = True
        return para

    def bullets(self, items: list[str], style: str = "List Bullet") -> None:
        for it in items:
            para = self.doc.add_paragraph(style=style)
            self.runs(para, it)

    def label(self, text: str) -> None:
        """Intertitre non repris au sommaire."""
        para = self.doc.add_paragraph()
        r = para.add_run(typo(text))
        r.bold, r.font.color.rgb = True, RGBColor.from_string(NAVY)
        para.paragraph_format.space_before = Pt(8)
        para.paragraph_format.space_after = Pt(3)
        para.paragraph_format.keep_with_next = True

    def callout(self, title: str, body: list[str], fill: str = LIGHT, edge: str = NAVY) -> None:
        tb = self.doc.add_table(rows=1, cols=1)
        tb.alignment = WD_TABLE_ALIGNMENT.CENTER
        table_borders(tb, edge)
        c = tb.cell(0, 0)
        c.width = Cm(WIDTH)
        shade(c, fill)
        first = c.paragraphs[0]
        r = first.add_run(typo(title))
        r.bold, r.font.color.rgb, r.font.size = True, RGBColor.from_string(NAVY), Pt(11)
        first.paragraph_format.space_before = Pt(4)
        for line in body:
            para = c.add_paragraph()
            self.runs(para, line)
            para.paragraph_format.space_after = Pt(4)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def caption(self, kind: str, text: str) -> None:
        if kind == "Figure":
            self.fig_no += 1
            no = self.fig_no
        else:
            self.tab_no += 1
            no = self.tab_no
        para = self.doc.add_paragraph(style="Caption")
        para.add_run(typo(f"{kind} {no} — {text}"))
        if kind == "Tableau":
            para.paragraph_format.keep_with_next = True
            para.paragraph_format.space_before = Pt(6)
            para.paragraph_format.space_after = Pt(3)

    def figure(self, name: str, text: str, width: float = WIDTH) -> None:
        self.doc.add_picture(str(OUT_FIGURES / name), width=Cm(width))
        pic = self.doc.paragraphs[-1]
        pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pic.paragraph_format.keep_with_next = True
        pic.paragraph_format.space_after = Pt(2)
        self.caption("Figure", text)

    def table(self, header: list[str] | None, rows: list[list], widths: list[float], caption: str | None = None,
              size: float = 9, zebra: bool = True, bold_first: bool = False,
              fills: dict[tuple[int, int], tuple[str, str]] | None = None,
              center: set[int] | None = None, keep: bool | None = None) -> None:
        assert abs(sum(widths) - WIDTH) < 0.05 or sum(widths) < WIDTH, (sum(widths), header)
        if caption:
            self.caption("Tableau", caption)
        tb = self.doc.add_table(rows=1 if header else 0, cols=len(widths))
        tb.alignment = WD_TABLE_ALIGNMENT.CENTER
        tb.autofit = False
        table_borders(tb)
        center = center or set()
        fills = fills or {}

        def fill_cell(cell, text, w, bold=False, color=None, align_center=False):
            cell.width = Cm(w)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            para = cell.paragraphs[0]
            para.paragraph_format.space_after = Pt(1)
            para.paragraph_format.space_before = Pt(1)
            para.paragraph_format.line_spacing = 1.0
            if align_center:
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            lines = str(text).split("\n")
            for k, line in enumerate(lines):
                if k:
                    para = cell.add_paragraph()
                    para.paragraph_format.space_after = Pt(1)
                    para.paragraph_format.line_spacing = 1.0
                    if align_center:
                        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                self.runs(para, line, size=size, color=color)
                if bold:
                    for r in para.runs:
                        r.bold = True

        if header:
            hdr = tb.rows[0]
            row_flags(hdr, header=True)
            for j, (h, w) in enumerate(zip(header, widths)):
                c = hdr.cells[j]
                shade(c, NAVY)
                fill_cell(c, h, w, bold=True, color="FFFFFF", align_center=j in center)
        for i, row in enumerate(rows):
            cells = tb.add_row()
            row_flags(cells)
            for j, (val, w) in enumerate(zip(row, widths)):
                c = cells.cells[j]
                bg, fg = fills.get((i, j), (None, None))
                if bg:
                    shade(c, bg)
                elif zebra and i % 2 == 1:
                    shade(c, GREY)
                fill_cell(c, "—" if val is None or (isinstance(val, float) and pd.isna(val)) else val, w,
                          bold=(bold_first and j == 0) or bool(bg and fg == "FFFFFF"), color=fg,
                          align_center=j in center)
        if (keep if keep is not None else len(rows) <= 14):
            for row in tb.rows[:-1]:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        para.paragraph_format.keep_with_next = True
        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.space_after = Pt(4)

    def page_break(self) -> None:
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# --------------------------------------------------------------------------- données
def load() -> dict:
    D = {name: t(name) for name in [
        "s1_inventaire_sources", "s1_verite_terrain_resume", "s1_couverture_utilisateurs", "s1_doublons",
        "s1_ldap_effectifs", "s2_departs_synthese", "s2_usb_synthese", "s2_privileges", "s2_web_categories",
        "s2_email_synthese", "s2_horaires", "s2_usb_hors_heures", "s3_eval_regles", "s3_eval_par_scenario",
        "s3_delai_detection_synthese", "s3_regles_definition", "s4_eval_ueba", "s4_eval_par_scenario",
        "s4_delai_detection_synthese", "s4_classement_utilisateurs", "s4_psychometrie", "s5_synthese_cas",
        "s5_generalisation", "s5_usurpation_managers", "s4_liste_ecarts", "s1_valeurs_manquantes"]}
    D["controls"] = build_controls()
    D["F"] = build_findings()
    D["R"] = build_recommendations()
    # Liens constat → recommandations : tels qu'enregistrés par le Sprint 6
    links = t("s6_constats").set_index("id").recommandations
    for f in D["F"]:
        f["recommandations"] = links[f["id"]]
    return D


def row_of(df: pd.DataFrame, col: str, value: str) -> pd.Series:
    m = df[df[col] == value]
    assert len(m) == 1, (col, value, len(m))
    return m.iloc[0]


# --------------------------------------------------------------------------- sections
def cover(R: Report, D: dict) -> None:
    inv = D["s1_inventaire_sources"]
    for _ in range(5):
        R.doc.add_paragraph()
    p = R.p("DATACORP", size=14, space_after=2)
    p.runs[0].font.color.rgb = RGBColor.from_string("7F7F7F")
    p.runs[0].bold = True
    R.doc.add_paragraph("Audit du dispositif de prévention et de détection des menaces internes", style="Title")
    R.p("Insider Threats — Rapport d'audit", size=15, space_after=30)
    rows = [["Client", "DATACORP"],
            ["Commanditaire", "Direction générale / RSSI"],
            ["Auditeurs", AUDITEURS],
            ["Date", DATE],
            ["Version", VERSION],
            ["Classification", "Confidentiel — diffusion restreinte"],
            ["Période observée", f"{d_long(inv.debut.min())} – {d_long(inv.fin.max())}"]]
    R.table(None, rows, [4.5, 9.0], zebra=False, bold_first=True, size=10)
    for _ in range(6):
        R.doc.add_paragraph()
    R.p("*Données : CERT Insider Threat Test Dataset r4.2 (Carnegie Mellon University, Software Engineering "
        f"Institute) — {COPYRIGHT} Données soumises au contrat de licence ExactData : les données brutes ne "
        "doivent être ni redistribuées ni publiées en ligne ; ce rapport n'en reproduit que le strict nécessaire. Les identifiants de collaborateurs cités sont ceux du jeu de "
        "données synthétique.*", size=8.5)
    R.page_break()
    para = R.doc.add_paragraph()
    r = para.add_run("Sommaire")
    r.bold, r.font.size, r.font.color.rgb = True, Pt(17), RGBColor.from_string(NAVY)
    toc = R.doc.add_paragraph()
    add_field(toc, 'TOC \\o "1-2" \\h \\z \\u', "Sommaire : clic droit, puis « Mettre à jour les champs ».")


def synthese(R: Report, D: dict) -> None:
    inv, vt, ev3, ev4 = D["s1_inventaire_sources"], D["s1_verite_terrain_resume"], D["s3_eval_regles"], D["s4_eval_ueba"]
    F, RC, C = D["F"], D["R"], D["controls"]
    crit = row_of(ev3, "detection", "Règles critiques (R05, R06, R08)")
    hyb = row_of(ev4, "detection", "Hybride : critiques + UEBA statistique — 5/jour")
    hyb_sc = row_of(D["s4_eval_par_scenario"], "detection", "Hybride : critiques + UEBA statistique — 5/jour")
    d4 = D["s4_delai_detection_synthese"]
    d_hyb = d4[(d4.detection == "Hybride : critiques + UEBA statistique — 5/jour") & (d4.scenario.astype(str) == "2")].iloc[0]
    d_rul = d4[(d4.detection == "Règles critiques + moyennes (réf. Sprint 3)") & (d4.scenario.astype(str) == "2")].iloc[0]
    n_ins = int(vt.insiders.sum())
    mat = [c["maturite"] for c in C if c["maturite"] is not None]
    lv = pd.Series([f["niveau"] for f in F]).value_counts()
    lv_c = pd.Series([f["niveau_cible"] for f in F]).value_counts()
    months = (pd.Timestamp(inv.fin.max()) - pd.Timestamp(inv.debut.min())).days / 30.44
    usb = D["s2_usb_synthese"].iloc[0]
    g = D["s5_generalisation"]
    def sur(v: str) -> str:  # « 29 / 30 (médiane 13 j) » → « 29 cas sur 30 (médiane 13 jours) »
        return re.sub(r"(\d+) / (\d+)", r"\1 cas sur \2", v).replace(" j)", " jours)")
    resign = sur(g[g.indicateur.str.startswith("Courriel de la clé adressé au manager")].valeur.iloc[0])
    after = sur(g[g.indicateur.str.startswith("Branchements USB poursuivis")].valeur.iloc[0])
    us = D["s5_usurpation_managers"].sort_values("incidents", ascending=False).iloc[0]
    span = round((pd.Timestamp(us.dernier) - pd.Timestamp(us.premier)).days / 30.44)
    n_mid = sum(r["horizon"] in ("Court terme", "Moyen terme") for r in RC)

    R.h1("1. Synthèse pour la direction")
    R.p("DATACORP nous a demandé d'évaluer **sa capacité à identifier un collaborateur présentant un comportement "
        "à risque ou une tentative d'exfiltration de données**. Nous avons analysé les journaux d'activité de "
        f"{n(1000)} collaborateurs sur {n(months, 1)} mois ({n(inv.lignes.sum() / 1e6, 1)} millions d'événements), "
        f"évalué {len(C)} contrôles de prévention, mesuré ce qu'aurait permis un dispositif de détection, et reconstitué "
        "trois incidents.")
    R.callout("Notre réponse : DATACORP n'en est pas capable aujourd'hui.", [
        f"Les **{n_ins} insiders** présents dans les journaux de la période ont agi sans être repérés : aucune "
        "alerte, aucun outil de corrélation, aucune analyse n'exploite les journaux. Aucun canal d'exfiltration "
        "n'est fermé (supports USB, web, messagerie personnelle), et les signaux humains (démissions, conflits) "
        "s'arrêtent chez les managers.",
        f"La situation est rattrapable rapidement : avec les journaux existants, **trois règles simples** auraient "
        f"repéré **{n(crit.insiders_detectes_sur_jour_malveillant)} insiders sur {n_ins}** pour "
        f"{n(crit.alertes_par_jour, 1)} alerte par jour, et un **dispositif hybride** "
        f"{n(hyb.insiders_detectes_sur_jour_malveillant)} sur {n_ins} ({pc(hyb.rappel_utilisateurs)}) pour "
        f"{n(hyb.alertes_par_jour, 1)} alertes par jour.",
    ])

    R.label("Chiffres clés")
    R.table(["Indicateur", "Valeur"], [
        ["Insiders malveillants dans la période (3 scénarios)", f"{n_ins}"],
        ["Mécanismes d'alerte en place", "Aucun (contrôle P11 absent)"],
        ["Canaux d'exfiltration fermés (USB, web, messagerie)", "0 sur 3"],
        ["Maturité moyenne des contrôles de prévention évalués", f"{n(sum(mat) / len(mat), 1)} / 5"],
        ["Détection possible avec 3 règles simples", f"{n(crit.insiders_detectes_sur_jour_malveillant)} / {n_ins} "
         f"({pc(crit.rappel_utilisateurs)}) — {n(crit.alertes_par_jour, 1)} alerte par jour"],
        ["Détection possible avec un dispositif hybride", f"{n(hyb.insiders_detectes_sur_jour_malveillant)} / {n_ins} "
         f"({pc(hyb.rappel_utilisateurs)}) — {n(hyb.alertes_par_jour, 1)} alertes par jour"],
        ["Départ avec exfiltration progressive (scénario 2)", f"au mieux {pc(hyb_sc.rappel_scenario_2)} détectés ; "
         f"délai médian {n(d_hyb.delai_median_jours)} jours (contre {n(d_rul.delai_median_jours)} avec les règles)"],
        ["Risques cotés", f"{lv.get('Critique', 0)} critiques, {lv.get('Élevé', 0)} élevés, {lv.get('Moyen', 0)} moyen"],
    ], [8.6, 8.0], caption="Chiffres clés de l'audit", bold_first=True)

    R.label("Ce que nous avons constaté")
    R.bullets([
        f"**Tous les canaux d'exfiltration sont ouverts.** {n(usb.users_usb)} collaborateurs utilisent des clés USB "
        f"sans contrôle ({n(usb.fichiers_copies)} fichiers copiés) ; aucune catégorie web n'est filtrée, sites de fuite "
        "et keyloggers compris ; les messageries personnelles sont accessibles à tous.",
        "**Les journaux existent mais personne ne les lit.** Ils sont complets et cohérents sur toute la population, "
        "mais aucune règle ni aucun analyste ne les exploite. Ils manquent par ailleurs des éléments nécessaires à "
        "une preuve (périphérique, téléversement, actions privilégiées).",
        f"**Les signaux humains ne remontent pas.** Dans le scénario de départ, la démission a été annoncée par "
        f"courriel au manager dans {resign}, et l'exfiltration a continué ensuite dans {after}. Aucun circuit "
        "ne relie les managers et la RH à la sécurité.",
        "**Les administrateurs ont tous les droits sans contrepartie.** Des administrateurs ont piégé le poste de "
        f"leur manager pour usurper son compte ; le même compte l'a été {n(us.incidents)} fois en {n(span)} mois, "
        "sans réaction de l'organisation.",
        "**La surveillance actuelle est à la fois inefficace et disproportionnée.** DATACORP conserve le contenu des "
        "courriels et des pages web et un profil de personnalité de chaque salarié, sans base légale démontrée. "
        "Ces profils ne distinguent pas les insiders mieux que le hasard.",
    ])

    R.label("Ce que nous recommandons en priorité (0 – 6 mois)")
    qw = [r for r in RC if r["horizon"] == "Quick win"]
    R.table(["ID", "Mesure", "Porteur", "Délai"],
            [[r["id"], r["titre"], r["porteur"], f"M{r['debut']} – M{r['fin']}"] for r in qw],
            [1.4, 10.4, 2.6, 2.2], caption="Mesures immédiates", center={0, 3})
    R.p(f"Ces mesures couvrent les {lv.get('Critique', 0)} risques critiques. Elles s'appuient sur les outils et "
        f"journaux existants et demandent peu d'investissement. Elles sont complétées par {n(n_mid)} mesures à court "
        f"et moyen terme et par un programme de gestion de la menace interne sur 24 mois (RC15). À l'issue de la "
        f"feuille de route, la cible est de **{lv_c.get('Moyen', 0)} risques moyens et {lv_c.get('Faible', 0)} "
        "faibles**, et une maturité d'au moins 3 sur 5.")


def contexte(R: Report, D: dict) -> None:
    inv, vt, cov = D["s1_inventaire_sources"], D["s1_verite_terrain_resume"], D["s1_couverture_utilisateurs"].iloc[0]
    R.h1("2. Contexte, objectifs et périmètre")
    R.h2("2.1 Contexte")
    R.p("La **menace interne** (*insider threat*) est le risque qu'une personne disposant d'un accès légitime au "
        "système d'information (salarié, ancien salarié, prestataire) l'utilise au détriment de l'organisation : "
        "vol de données, sabotage, fraude, usurpation d'identité. Elle est difficile à traiter pour deux raisons : "
        "l'auteur utilise des **accès légitimes**, ce qui rend inopérants les contrôles périmétriques, et les "
        "signaux sont **faibles et dispersés** entre plusieurs sources (connexions, périphériques, web, messagerie, RH).")
    R.p("DATACORP souhaite savoir si elle est en mesure d'identifier un collaborateur à risque ou une tentative "
        "d'exfiltration. Elle a mis à disposition les journaux d'activité de son système d'information et son "
        "annuaire. Aucun interlocuteur n'était disponible pour des entretiens.")
    R.h2("2.2 Objectifs")
    R.bullets([
        "**Prévention** : évaluer les mesures qui réduisent la probabilité d'un incident interne (accès, cycle de "
        "vie RH, supports amovibles, filtrage web, messagerie, conformité de la surveillance).",
        "**Détection** : mesurer la capacité à repérer, à partir des journaux, un collaborateur à risque ou une "
        "exfiltration, et dans quel délai.",
        "**Investigation** : vérifier que les journaux permettent de reconstituer un incident et d'en apporter la preuve.",
        "**Recommandations** : proposer un plan de remédiation priorisé et réaliste.",
    ])
    R.h2("2.3 Périmètre")
    R.table(["Inclus", "Exclus"], [[
        "Journaux de connexion, périphériques, fichiers, messagerie et navigation web\n"
        "Annuaire mensuel (rôle, service, responsable)\n"
        "Profils psychométriques, en contexte et pour en évaluer la conformité\n"
        "Contrôles observables à travers ces journaux",
        "Tests d'intrusion et tests techniques sur l'infrastructure\n"
        "Sécurité physique, réseau et périmétrique\n"
        "Audit organisationnel par entretiens (aucun interlocuteur disponible)\n"
        "Menace interne non intentionnelle (erreur, négligence)"]],
        [8.3, 8.3], caption="Périmètre de l'audit", zebra=False)
    R.h2("2.4 Scénarios de menace")
    R.p("Les scénarios sont tirés des référentiels (CERT, MITRE ATT&CK), pas des données. Ils orientent les tests.")
    R.table(["#", "Scénario", "Signaux attendus"], [
        ["S1", "Exfiltration par support amovible", "Usage inhabituel de clés USB, copies massives"],
        ["S2", "Exfiltration par le web", "Stockage cloud, sites de fuite"],
        ["S3", "Exfiltration par la messagerie", "Envois externes avec pièces jointes, adresses personnelles"],
        ["S4", "Départ d'un collaborateur", "Recherche d'emploi, puis hausse des copies avant le départ"],
        ["S5", "Abus de privilèges, sabotage, usurpation", "Administrateur hors heures, poste d'un tiers, logiciel espion"],
        ["S6", "Accès après le départ", "Activité d'un compte après la sortie"],
    ], [1.2, 6.0, 9.4], caption="Scénarios de menace retenus", center={0})
    R.h2("2.5 Données analysées")
    labels = {"logon": "Connexions et déconnexions", "device": "Branchements de supports amovibles",
              "file": "Copies de fichiers vers un support amovible", "email": "Courriels envoyés",
              "http": "Navigation web"}
    R.table(["Source", "Contenu", "Événements", "Utilisateurs", "Postes"],
            [[r.source, labels[r.source], n(r.lignes), n(r.utilisateurs), n(r.postes)] for r in inv.itertuples()]
            + [["Total", "", n(inv.lignes.sum()), "", ""]],
            [2.0, 7.4, 2.8, 2.2, 2.2], caption=f"Journaux d'activité, du {d_long(inv.debut.min())} au "
                                                f"{d_long(inv.fin.max())}", center={2, 3, 4})
    R.p(f"S'y ajoutent l'annuaire mensuel ({n(cov.utilisateurs_dans_annuaire)} collaborateurs) et un profil de "
        f"personnalité (modèle OCEAN) pour chaque collaborateur. Le jeu de données comprend aussi une **clé de "
        f"réponses** qui identifie {n(vt.insiders.sum())} insiders malveillants répartis en trois scénarios "
        f"({', '.join(f'{n(r.insiders)} dans le scénario {r.scenario}' for r in vt.itertuples())}). Son usage est "
        "strictement encadré (section 3.5).")
    R.h2("2.6 Hypothèses et limites")
    R.bullets([
        "**Données synthétiques.** Les journaux sont générés artificiellement (CERT r4.2). Ils reproduisent des "
        "comportements réalistes, sans le bruit ni les cas limites d'un SI réel. La proportion d'insiders "
        f"({pc(vt.insiders.sum() / cov.utilisateurs_dans_annuaire)}) est très supérieure à la réalité : les performances de détection sont **indicatives**.",
        "**Pas d'entretiens.** L'existence d'un contrôle est **déduite des journaux** (par exemple, l'usage généralisé "
        "des clés USB montre l'absence de blocage). Chaque déduction est signalée comme telle. Trois contrôles "
        "organisationnels n'ont pas pu être évalués (section 6.5).",
        "**Cadre juridique.** La surveillance des salariés est encadrée (RGPD, Code du travail, recommandations de "
        "la CNIL). Toutes les recommandations de détection sont soumises à ce cadre.",
    ])


def methodologie(R: Report, D: dict) -> None:
    R.h1("3. Méthodologie")
    R.h2("3.1 Démarche")
    R.p("L'audit a été conduit en huit itérations courtes (sprints), chacune produisant des résultats vérifiables.")
    R.table(["Phase", "Travaux", "Sprint"], [
        ["Cadrage", "Lettre de mission, référentiels, méthodologie", "0"],
        ["Collecte", "Chargement des journaux, qualité et couverture des données", "1"],
        ["Prévention", "Tests de 16 contrôles de prévention à partir des journaux", "2"],
        ["Détection", "Règles de détection, puis analyse comportementale (UEBA), évaluées sur la clé de réponses", "3 – 4"],
        ["Investigation", "Reconstitution de trois incidents", "5"],
        ["Synthèse", "Constats, cotation des risques, recommandations, feuille de route", "6"],
        ["Restitution", "Rapport, tableau de bord, soutenance", "7"],
    ], [3.0, 11.6, 2.0], caption="Démarche de l'audit", center={2}, bold_first=True)
    R.h2("3.2 Chaîne de preuve")
    R.p("Chaque constat suit le même schéma : **constat** (ce qui est observé) → **critère** (l'exigence du "
        "référentiel) → **preuve** → **cause probable** → **impact** → **recommandation**.")
    R.bullets([
        "Chaque preuve est **reproductible** : elle est produite par un programme du dossier `src/`, et son résultat "
        "est enregistré dans `outputs/tables/`. Tous les chiffres de ce rapport viennent de ces fichiers (annexe E).",
        "On distingue la **preuve directe**, observée dans les journaux, de la **déduction** (par exemple, l'absence "
        "de blocage USB déduite d'un usage généralisé).",
    ])
    R.h2("3.3 Évaluation des contrôles de prévention")
    R.p("Chaque contrôle reçoit un **statut** (existant, partiel, absent, non évaluable) et une **maturité** de 0 "
        "(inexistant) à 5 (optimisé), sur une échelle inspirée de CMMI : 1 initial, 2 reproductible, 3 défini, "
        "4 maîtrisé, 5 optimisé.")
    R.h2("3.4 Évaluation de la détection")
    R.bullets([
        "**Périodes.** Apprentissage du comportement normal : 2 janvier – 2 mars 2010 (60 jours, sans activité "
        "malveillante). Évaluation : 3 mars 2010 – 17 mai 2011.",
        "**Seuils fixés à l'avance.** Les règles et les scores sont paramétrés à partir de la distribution des "
        "données et des référentiels, avant toute comparaison avec la clé de réponses. Aucun seuil n'a été "
        "ajusté ensuite ; la seule itération postérieure (score « exfiltration ») est présentée comme telle.",
        "**Définition stricte de la détection.** Un insider est compté comme détecté seulement si une alerte tombe "
        "sur l'un de ses jours d'activité malveillante.",
        "**Charge égale.** Les dispositifs sont comparés à nombre d'alertes par jour comparable, comme le vivrait "
        "un analyste.",
    ])
    R.table(["Métrique", "Définition", "Pourquoi elle compte"], [
        ["Rappel (utilisateurs)", "Part des insiders signalés un jour d'acte malveillant", "Capacité à identifier le collaborateur"],
        ["Précision (utilisateurs)", "Part des personnes signalées qui sont des insiders", "Charge inutile pour l'analyste"],
        ["Alertes par jour", "Nombre moyen d'alertes quotidiennes", "Faisabilité opérationnelle"],
        ["Délai de détection", "Jours entre le premier acte et la première alerte", "Possibilité d'interrompre les faits"],
        ["Précision@K, AUC", "Qualité du classement des collaborateurs par niveau de risque", "Pertinence de la liste remise à l'analyste"],
    ], [3.8, 6.8, 6.0], caption="Métriques de détection", bold_first=True)
    R.h2("3.5 Usage de la clé de réponses")
    R.p("La clé de réponses sert **uniquement à mesurer** les performances, jamais à concevoir ou calibrer les "
        "détections. Seule exception, documentée : pour les investigations (Sprint 5), elle joue le rôle du "
        "dossier d'incident d'une revue post-incident. Elle sert à choisir les cas, selon des critères fixés à "
        "l'avance, et à marquer les actes avérés. La reconstitution repose sur les journaux, et ses enseignements "
        "ne sont pas réinjectés dans les détections.")
    R.h2("3.6 Cotation des risques")
    R.p("**Risque = Probabilité × Impact**, chacun noté de 1 à 4. La probabilité reflète la fréquence observée "
        "dans les journaux ; l'impact, la gravité des conséquences pour DATACORP.")
    fills = {}
    rows = []
    for i, (rng, (_, name, bg, fg)) in enumerate(zip(["12 – 16", "8 – 9", "4 – 6", "1 – 3"], LEVELS)):
        rows.append([rng, name, {"Critique": "Immédiat : mesure d'urgence ou quick win (0 – 3 mois)",
                                 "Élevé": "Court terme : mesure engagée sous 6 mois",
                                 "Moyen": "Moyen terme (6 – 12 mois)",
                                 "Faible": "Amélioration continue"}[name]])
        fills[(i, 1)] = (bg, fg)
    R.table(["Score", "Niveau", "Priorité de traitement"], rows, [2.4, 3.0, 11.2],
            caption="Niveaux de risque", fills=fills, zebra=False, center={0, 1})
    R.p("Probabilité : " + " · ".join(f"{k} {v.lower()}" for k, v in PROBA.items()) + ". Impact : "
        + " · ".join(f"{k} {v.lower()}" for k, v in IMPACT.items()) + ".", size=9.5)
    R.h2("3.7 Référentiels")
    R.bullets([
        "**CERT** — *Common Sense Guide to Mitigating Insider Threats*, 7ᵉ édition (pratiques CERT-1 à CERT-13 citées).",
        "**ISO/IEC 27001:2022**, annexe A (mesures organisationnelles, humaines et technologiques).",
        "**NIST SP 800-53 Rev. 5** (PM-12 programme de menace interne, AC-2, AU-6, IR-4(6), MP-7, PS-4, SI-4).",
        "**MITRE ATT&CK** (techniques d'exfiltration et d'usurpation, par exemple T1052.001, T1567, T1078).",
        "**Cadre juridique français** : RGPD (art. 5, 6, 13, 35), Code du travail (L1121-1, L1222-4, L2312-38), "
        "recommandations de la CNIL.",
    ])


def resultats(R: Report, D: dict) -> None:
    inv, vt = D["s1_inventaire_sources"], D["s1_verite_terrain_resume"]
    dup = int(D["s1_doublons"].ids_en_double.sum())
    mv = D["s1_valeurs_manquantes"]
    key_missing = int(mv[mv.colonne.isin(["id", "date", "user", "pc"])].vides.sum())
    R.h1("4. Résultats des travaux")

    # ---- 4.1 données
    R.h2("4.1 Données et journalisation")
    quality = ("sans identifiant en double ni valeur manquante dans les champs clés (identifiant, date, "
               "utilisateur, poste)" if dup == 0 and key_missing == 0 else
               f"avec {n(dup)} identifiants en double et {n(key_missing)} valeurs manquantes dans les champs clés")
    R.p(f"Les cinq sources sont **cohérentes et corrélables** : elles couvrent les {n(1000)} collaborateurs de "
        f"l'annuaire, {quality}, sur "
        f"{n(inv.jours_actifs.max())} jours d'activité. Tous les événements de la clé de réponses "
        f"({n(vt.evenements.sum())}) se retrouvent dans les journaux : un incident est donc, en principe, "
        "observable. La journalisation est le point le plus solide du dispositif de DATACORP.")
    R.p("Le profil horaire (figure 1) montre une activité concentrée entre 7 h et 19 h, avec une activité "
        "nocturne marginale mais réelle : c'est là que se situent une partie des actes malveillants.")
    R.figure("s1_profil_horaire.png", "Répartition horaire de l'activité, par source", width=12.5)

    # ---- 4.2 prévention
    C = D["controls"]
    R.h2("4.2 Dispositif de prévention")
    st = pd.Series([c["statut"] for c in C]).value_counts()
    mat = [c["maturite"] for c in C if c["maturite"] is not None]
    R.p(f"Seize contrôles de prévention ont été testés à partir des journaux. **Aucun n'est en place de façon "
        f"satisfaisante** : {st.get('Partiel', 0)} sont partiels, {st.get('Absent', 0)} absents et "
        f"{st.get('Non évaluable', 0)} non évaluables sans entretien. La maturité moyenne des contrôles évalués est "
        f"de **{n(sum(mat) / len(mat), 1)} sur 5**. Le détail des tests et des résultats chiffrés figure en annexe A.")
    colors = {"Existant": ("A9D08E", "000000"), "Partiel": ("FFD966", "000000"),
              "Absent": ("C00000", "FFFFFF"), "Non évaluable": ("D9D9D9", "000000")}
    fills = {(i, 2): colors[c["statut"]] for i, c in enumerate(C)}
    R.table(["ID", "Contrôle attendu", "Statut", "Maturité"],
            [[c["id"], c["controle"], c["statut"], "—" if c["maturite"] is None else str(c["maturite"])] for c in C],
            [1.3, 10.9, 2.6, 1.8], caption="Évaluation des contrôles de prévention (statut et maturité de 0 à 5)",
            fills=fills, center={0, 2, 3})
    usb, dep, prv = D["s2_usb_synthese"].iloc[0], D["s2_departs_synthese"].iloc[0], D["s2_privileges"]
    web, mail, hor = D["s2_web_categories"].set_index("categorie"), D["s2_email_synthese"].iloc[0], D["s2_horaires"].iloc[0]
    adm = prv[prv.population == "ITAdmin"].iloc[0]
    leak = web.loc["Sites de fuite / divulgation"]
    R.label("Principaux résultats")
    R.bullets([
        f"**Supports amovibles (P05, P06).** {n(usb.users_usb)} collaborateurs sur {n(usb.effectif_total)} utilisent des "
        f"clés USB, dans toutes les fonctions. {n(usb.fichiers_copies)} fichiers ont été copiés, jusqu'à "
        f"{n(usb.max_copies_jour_user)} par personne et par jour, sans blocage ni identification du périphérique.",
        f"**Web et messagerie (P07, P08).** Aucune catégorie n'est filtrée : un site de fuite a été consulté par "
        f"{n(leak.utilisateurs)} collaborateurs ({n(leak.visites_hors_heures)} visites sur {n(leak.visites)} hors heures), "
        f"le stockage cloud par {n(web.loc['Stockage cloud / partage de fichiers'].utilisateurs)}. "
        f"{n(mail.users_envoi_externe_avec_pj)} collaborateurs envoient des pièces jointes à l'extérieur et les "
        f"{n(mail.users_adresse_perso)} utilisent une messagerie personnelle.",
        f"**Administrateurs (P03).** Les {n(adm.utilisateurs)} administrateurs se connectent en médiane sur "
        f"{n(adm.postes_median)} postes, à {n(adm.pct_logons_hors_heures_moyen, 1)} % hors heures, avec leur compte "
        "nominatif : ni compte distinct, ni bastion, ni trace des actions privilégiées.",
        f"**Départs (P01, P12).** {n(dep.departs)} départs sur la période ; {n(dep.comptes_utilises_apres_retrait_annuaire)} "
        f"comptes restent utilisés après la sortie de l'annuaire (médiane {n(dep.jours_activite_apres_retrait_median)} "
        f"jours, maximum {n(dep.jours_activite_apres_retrait_max)}). Aucun signal RH n'alerte la sécurité.",
        f"**Horaires (P04).** {n(hor.users_hors_heures)} collaborateurs se connectent hors heures, dont "
        f"{n(hor.users_entre_0h_et_5h)} entre 0 h et 5 h, sans astreinte documentée.",
        "**Conformité (P13).** Profils de personnalité de chaque salarié, contenu intégral des courriels et des "
        "pages web conservés environ 16 mois : la proportionnalité n'est pas démontrée (RGPD, art. L1121-1).",
    ])
    R.figure("s2_web_categories.png", "Catégories web à risque : collaborateurs concernés, aucune n'est filtrée", width=14.5)

    # ---- 4.3 règles
    ev3, sc3, d3 = D["s3_eval_regles"], D["s3_eval_par_scenario"], D["s3_delai_detection_synthese"]
    R.h2("4.3 Détection par règles")
    R.p("DATACORP ne dispose d'aucun mécanisme d'alerte. Nous avons mesuré ce qu'aurait permis une détection par "
        "règles classique, du type SIEM, avec les journaux existants : **onze règles** tirées des référentiels, "
        "réparties en trois niveaux de sévérité (annexe B). Les règles critiques sont des listes de surveillance "
        "(site de fuite, keylogger) et une corrélation départ / exfiltration (recherche d'emploi puis pic de copies USB).")
    names = {"Règles critiques (R05, R06, R08)": "Règles critiques (3)",
             "Règles critiques + moyennes": "Critiques + moyennes (6)", "Toutes les règles": "Toutes les règles (11)"}
    rows = []
    for k, lbl in names.items():
        e, s = row_of(ev3, "detection", k), row_of(sc3, "detection", k)
        rows.append([lbl, n(e.alertes_par_jour, 1), f"{n(e.utilisateurs_signales)} ({n(e.pct_population_signalee, 0)} %)",
                     f"{n(e.insiders_detectes_sur_jour_malveillant)} ({pc(e.rappel_utilisateurs)})",
                     pc(e.precision_utilisateurs), pc(s.rappel_scenario_1), pc(s.rappel_scenario_2), pc(s.rappel_scenario_3)])
    R.table(["Dispositif", "Alertes / jour", "Personnes signalées", "Insiders détectés (/ 70)", "Précision",
             "Scén. 1", "Scén. 2", "Scén. 3"], rows, [3.6, 1.7, 2.4, 2.6, 1.7, 1.5, 1.5, 1.6],
            caption="Résultats de la détection par règles", center={1, 2, 3, 4, 5, 6, 7}, bold_first=True)
    dc = d3[(d3.detection == "Règles critiques (R05, R06, R08)") & (d3.scenario == 2)].iloc[0]
    da = d3[(d3.detection == "Toutes les règles") & (d3.scenario == 2)].iloc[0]
    r05, r06, r02 = (row_of(ev3, "detection", x) for x in ("R05 Consultation d'un site de fuite",
                                                           "R06 Consultation d'un site de logiciel espion",
                                                           "R02 Utilisation USB inhabituelle"))
    R.bullets([
        f"**Trois règles suffisent pour {pc(row_of(ev3, 'detection', 'Règles critiques (R05, R06, R08)').rappel_utilisateurs)} "
        "des insiders**, pour une charge qu'un analyste à temps partiel peut absorber. Les listes de surveillance "
        f"R05 et R06 détectent tous les insiders des scénarios 1 et 3, le jour même, sans aucun faux positif "
        f"({n(r05.faux_positifs_utilisateurs + r06.faux_positifs_utilisateurs)}). Elles supposent toutefois une "
        "catégorisation du trafic web, que DATACORP n'a pas.",
        f"**Ajouter des règles dégrade vite le dispositif.** Avec les onze règles, "
        f"{n(row_of(ev3, 'detection', 'Toutes les règles').pct_population_signalee, 0)} % du personnel est signalé : "
        "ce n'est plus de la détection.",
        f"**Le départ avec exfiltration progressive (scénario 2) échappe aux règles.** Les règles critiques n'en "
        f"détectent que {n(dc.detectes)} sur {n(dc.insiders)}, en médiane {n(dc.delai_median_jours)} jours après le "
        f"premier acte, pour une activité qui dure {n(dc.duree_activite_mediane)} jours. Les signaux existent "
        "(recherche d'emploi, puis hausse des copies), mais ils sont graduels et individuellement banals.",
        f"**La première utilisation d'une clé USB (R02) est un bon signal précoce** : {n(r02.utilisateurs_signales)} "
        f"personnes signalées, toutes des insiders, mais souvent avant le jour de l'acte.",
    ])
    R.figure("s3_regles_rappel_charge.png", "Règles de détection : insiders détectés et charge d'alertes", width=15)

    # ---- 4.4 UEBA
    ev4, sc4, d4, rk, psy = (D["s4_eval_ueba"], D["s4_eval_par_scenario"], D["s4_delai_detection_synthese"],
                             D["s4_classement_utilisateurs"], D["s4_psychometrie"])
    nb_ecarts = len(D["s4_liste_ecarts"])
    R.h2("4.4 Détection comportementale (UEBA)")
    R.p(f"Une analyse comportementale (*User and Entity Behavior Analytics*) compare chaque collaborateur **à "
        f"lui-même** (60 jours précédents), **à ses pairs** (même fonction, même jour) et **sur la durée** (cumul "
        f"de 14 jours), soit {nb_ecarts} écarts standardisés par jour. Trois scores non supervisés ont été testés : "
        "un score statistique interprétable, un Isolation Forest, et un score limité aux indicateurs d'exfiltration "
        "(conçu après l'évaluation des deux premiers, présenté par transparence). Les catégories web à risque "
        "sont exclues : elles relèvent des règles. On simule un analyste qui traite chaque jour les K alertes les "
        "mieux classées.")
    keys = [("Règles critiques (réf. Sprint 3)", "Règles critiques"),
            ("Règles critiques + moyennes (réf. Sprint 3)", "Règles critiques + moyennes"),
            ("UEBA statistique — 1/jour", "UEBA statistique — 1/jour"),
            ("UEBA Isolation Forest — 1/jour", "UEBA Isolation Forest — 1/jour"),
            ("UEBA statistique — 5/jour", "UEBA statistique — 5/jour"),
            ("Hybride : critiques + UEBA statistique — 1/jour", "**Hybride** : critiques + UEBA stat. 1/jour"),
            ("Hybride : critiques + UEBA statistique — 5/jour", "**Hybride** : critiques + UEBA stat. 5/jour")]
    rows = []
    for k, lbl in keys:
        e, s = row_of(ev4, "detection", k), row_of(sc4, "detection", k)
        rows.append([lbl, n(e.alertes_par_jour, 1),
                     f"{n(e.insiders_detectes_sur_jour_malveillant)} ({pc(e.rappel_utilisateurs)})",
                     pc(s.rappel_scenario_1), pc(s.rappel_scenario_2), pc(s.rappel_scenario_3), n(e.utilisateurs_signales)])
    R.table(["Dispositif", "Alertes / jour", "Insiders détectés (/ 70)", "Scén. 1", "Scén. 2", "Scén. 3",
             "Personnes signalées"], rows, [5.4, 1.8, 2.8, 1.5, 1.5, 1.5, 2.1],
            caption="Règles, UEBA et dispositif hybride, à charge d'alertes comparable", center={1, 2, 3, 4, 5, 6})

    def delay(det):
        r = d4[(d4.detection == det) & (d4.scenario.astype(str) == "2")].iloc[0]
        return r
    dr, du, dh = (delay("Règles critiques + moyennes (réf. Sprint 3)"), delay("UEBA statistique — 5/jour"),
                  delay("Hybride : critiques + UEBA statistique — 5/jour"))
    R.table(["Dispositif", "Insiders détectés (/ 30)", "Délai médian depuis le 1er acte"], [
        ["Règles critiques + moyennes", n(dr.detectes), f"{n(dr.delai_median_jours)} jours"],
        ["UEBA statistique — 5/jour", n(du.detectes), f"{n(du.delai_median_jours)} jours"],
        ["Hybride critiques + UEBA stat. — 5/jour", n(dh.detectes), f"{n(dh.delai_median_jours)} jours"],
        ["*Durée médiane de l'activité malveillante*", "", f"*{n(dr.duree_activite_mediane)} jours*"],
    ], [7.6, 4.0, 5.0], caption="Scénario 2 (départ avec exfiltration) : délai de détection", center={1, 2})
    rk = rk.set_index("score")
    rows = [[s, n(r.auc, 2), f"{n(round(10 * r['P@10']))} / 10", f"{n(round(30 * r['P@30']))} / 30",
             f"{n(round(70 * r['P@70']))} / 70"] for s, r in rk.iterrows()]
    R.table(["Score", "AUC", "Insiders parmi les 10 premiers", "… les 30 premiers", "… les 70 premiers"], rows,
            [5.0, 1.8, 3.6, 3.0, 3.2], caption="Classement des collaborateurs par niveau de risque", center={1, 2, 3, 4})
    best = rk.auc.idxmax()
    R.label("Enseignements")
    st1 = row_of(ev4, "detection", "UEBA statistique — 1/jour")
    hyb = row_of(ev4, "detection", "Hybride : critiques + UEBA statistique — 5/jour")
    R.bullets([
        f"**L'UEBA n'est pas une solution miracle.** À une alerte par jour, l'UEBA statistique détecte "
        f"{n(st1.insiders_detectes_sur_jour_malveillant)} insiders, moins que les règles critiques et moyennes à "
        "charge équivalente : sur des dizaines d'indicateurs, le bruit des collaborateurs ordinaires masque le signal.",
        f"**Son apport est la rapidité et la priorisation.** Sur le scénario 2, elle repère l'exfiltration en "
        f"médiane {n(du.delai_median_jours)} jours après le premier acte, contre {n(dr.delai_median_jours)} pour les "
        f"règles. Le classement {best} atteint une AUC de {n(rk.auc.max(), 2)} : les 10 premiers collaborateurs "
        "de chaque classement sont presque tous des insiders.",
        f"**Le meilleur dispositif est hybride** : règles critiques pour les marqueurs explicites, UEBA pour les "
        f"dérives lentes. Il détecte {pc(hyb.rappel_utilisateurs)} des insiders pour {n(hyb.alertes_par_jour, 1)} "
        "alertes par jour, avec une explication lisible pour chaque alerte.",
        f"**Les profils psychométriques n'apportent rien** : aucun trait ne distingue les insiders mieux que le "
        f"hasard (AUC entre {n(psy.auc.min(), 2)} et {n(psy.auc.max(), 2)}, 0,5 = hasard). Leur collecte, déjà "
        "contestable, ne peut pas être justifiée par un objectif de sécurité.",
    ])
    R.figure("s4_comparaison_scenarios.png", "Détection par scénario selon le dispositif, à charge comparable", width=15.5)

    # ---- 4.5 investigations
    s5, gen, us = D["s5_synthese_cas"].set_index("cas"), D["s5_generalisation"], D["s5_usurpation_managers"]
    a, b, c = s5.loc["A"], s5.loc["B"], s5.loc["C"]
    top = us.sort_values("incidents", ascending=False).iloc[0]
    R.h2("4.5 Investigations")
    R.p("Trois incidents, un par scénario, ont été reconstitués à partir des seuls journaux, comme le ferait "
        "une revue post-incident. Les cas ont été choisis selon des critères fixés à l'avance : pour les "
        "scénarios 1 et 3, le cas de durée la plus proche de la médiane ; pour le scénario 2, le cas le plus long "
        "parmi ceux qu'aucun dispositif simulé ne détecte. Les chronologies détaillées figurent en annexe C.")
    R.table(["Cas", "Profil", "Durée des faits", "Premier signal", "Alerte hybride", "Signal au manager",
             "Meilleur rang UEBA"], [
        [f"A — scén. {a.scenario}", ROLES.get(a.role, a.role), f"{n(a.duree_activite_jours)} j",
         jday(a.j_premier_signal), jday(a.j_alerte_hybride), "—",
         f"{n(a.meilleur_rang_ueba_pendant_actes)}er"],
        [f"B — scén. {b.scenario}", ROLES.get(b.role, b.role), f"{n(b.duree_activite_jours)} j",
         jday(b.j_premier_signal), "aucune", f"{jday(b.j_signal_manager)} (démission)",
         f"{n(b.meilleur_rang_ueba_pendant_actes)}e"],
        [f"C — scén. {c.scenario}", ROLES.get(c.role, c.role), f"{n(c.duree_activite_jours)} j",
         jday(c.j_premier_signal), jday(c.j_alerte_hybride), f"{jday(c.j_signal_manager)} (griefs)",
         f"{n(c.meilleur_rang_ueba_pendant_actes)}e"],
    ], [2.4, 3.6, 2.0, 2.2, 2.1, 2.5, 1.8], caption="Synthèse des trois cas (J0 = premier acte avéré)",
        center={2, 3, 4, 5, 6}, bold_first=True)
    R.bullets([
        f"**Cas A — exfiltration par clé USB avant un départ.** Un {ROLES.get(a.role, a.role)} copie massivement des "
        f"documents sur une clé USB, de nuit, pour la première fois, puis consulte un site de fuite. La préparation "
        f"déclenche deux règles moyennes et la première place de l'UEBA **{-int(a.j_premier_signal)} jours avant** le "
        "premier acte retenu par la clé : le cas était détectable, et plus tôt que prévu.",
        f"**Cas B — exfiltration progressive sur {n(b.duree_activite_jours)} jours.** Un "
        f"{ROLES.get(b.role, b.role)}, utilisateur régulier de clés USB, double sa fréquence de branchements : "
        "une dérive visible à la semaine, noyée au jour le jour. Aucune règle critique ne se déclenche, et l'UEBA "
        f"ne le classe au mieux que {n(b.meilleur_rang_ueba_pendant_actes)}e. Sa démission est annoncée au manager "
        f"à J+{n(b.j_signal_manager)}, et l'exfiltration continue ensuite : seul un circuit RH → sécurité l'aurait arrêtée.",
        f"**Cas C — sabotage et usurpation par un administrateur.** Après des griefs exprimés à son manager, un "
        f"administrateur consulte des sites de keyloggers, piège le poste de son manager, puis envoie un courriel "
        f"alarmant sous son identité. La règle critique se déclenche le jour même. Mais le compte du même "
        f"manager a été usurpé **{n(top.incidents)} fois du {d_short(top.premier)} au {d_short(top.dernier)}**, "
        "selon le même mode opératoire, sans aucune réaction : DATACORP ne tire aucun enseignement de ses incidents (C06).",
    ])
    rows = [[f"Scénario {r.scenario}", r.indicateur, re.sub(r"(\d)\.(\d)", r"\1,\2", str(r.valeur))]
            for r in gen.itertuples()]
    R.table(["Scénario", "Indicateur (tous les insiders du scénario)", "Résultat"], rows, [2.2, 9.4, 5.0],
            caption="Les enseignements des cas se vérifient sur l'ensemble des insiders", size=8.5)
    R.p("Les investigations ont aussi montré les **limites probatoires** des journaux : le journal web ne distingue "
        "pas une consultation d'un téléversement, les périphériques ne sont pas identifiés, aucune trace "
        "d'installation logicielle n'existe. Enfin, l'exploitation de ces journaux à des fins disciplinaires "
        "suppose une information préalable des salariés (art. L1222-4) et le respect de leur vie privée : les "
        "messages identifiés comme personnels ne peuvent pas être ouverts hors de leur présence (Cass. soc., "
        "2 octobre 2001, *Nikon*). Une sanction doit être engagée dans les deux mois de la connaissance des faits "
        "(art. L1332-4).")
    R.figure("s5_synthese_fenetres.png", "Fenêtres de détection : premiers signaux, alertes et signaux humains", width=15.5)


def constats(R: Report, D: dict) -> None:
    F = sorted(D["F"], key=lambda f: (-f["score"], f["id"]))
    R.h1("5. Constats et cotation des risques")
    R.h2("5.1 Synthèse des constats")
    lv = pd.Series([f["niveau"] for f in F]).value_counts()
    R.p(f"L'audit retient **{len(F)} constats**, cotés selon la méthode de la section 3.6 : "
        f"**{lv.get('Critique', 0)} critiques**, {lv.get('Élevé', 0)} élevés et {lv.get('Moyen', 0)} moyen.")
    fills = {(i, 5): LEVEL_COLORS[f["niveau"]] for i, f in enumerate(F)}
    R.table(["ID", "Constat", "P", "I", "Score", "Niveau", "Recommandations"],
            [[f["id"], f["titre"], str(f["proba"]), str(f["impact_note"]), str(f["score"]), f["niveau"],
              f["recommandations"]] for f in F],
            [1.2, 7.6, 0.8, 0.8, 1.3, 1.9, 3.0], caption="Registre des constats (P = probabilité, I = impact)",
            fills=fills, center={0, 2, 3, 4, 5})
    R.h2("5.2 Carte des risques")
    R.p("La carte situe chaque constat aujourd'hui et après mise en œuvre de la feuille de route. Les risques ne "
        "disparaissent pas : un insider déterminé reste possible. Mais la probabilité d'un acte non détecté et "
        "l'ampleur des dommages baissent nettement.")
    R.figure("s6_carte_risques.png", "Carte des risques : situation actuelle et cible", width=16)
    R.h2("5.3 Trois causes communes")
    R.bullets([
        "**Aucune gouvernance de la menace interne.** Personne n'est chargé du sujet ; aucun processus ne relie la "
        "RH, les managers, la sécurité et le juridique (C01, C05, C06, C11).",
        "**Une confiance implicite par défaut.** Tous les canaux sont ouverts et les administrateurs ont tous les "
        "droits, sans contrepartie de contrôle (C02, C03, C04, C08, C09).",
        "**Une journalisation pensée pour l'archivage, pas pour l'action.** Riche en contenu personnel, pauvre en "
        "éléments de preuve, et lue par personne (C01, C07, C10, C11).",
    ])
    R.h2("5.4 Fiches de constats")
    R.p("Chaque fiche présente le constat chiffré, le critère de référence, la cause, l'impact, les preuves "
        "(fichiers de `outputs/tables/`), la cotation justifiée et la cible après remédiation.")
    for f in F:
        bg, fg = LEVEL_COLORS[f["niveau"]]
        bgc, fgc = LEVEL_COLORS[f["niveau_cible"]]
        R.h3(f"{f['id']} — {f['titre']}")
        ctl = ("nouveau constat, hors matrice des contrôles" if f["controles"].startswith("Nouveau")
               else f"contrôles {f['controles']}")
        scn = "" if f["scenarios"].strip() in ("", "—") else f" · scénarios {f['scenarios']}"
        rows = [
            ["Domaine", f"{f['domaine']} · {ctl}{scn}"],
            ["Constat", f["constat"]],
            ["Critère", f["critere"]],
            ["Cause", f["cause"]],
            ["Impact", f["impact"]],
            ["Preuves", f["preuve"]],
            ["Cotation actuelle", f"{f['niveau']} — P {f['proba']} × I {f['impact_note']} = {f['score']}\n"
                                  f"Probabilité : {f['j_proba']}\nImpact : {f['j_impact']}"],
            ["Cible", f"{f['niveau_cible']} — P {f['proba_cible']} × I {f['impact_cible']} = {f['score_cible']}\n"
                      f"{f['j_cible']}"],
            ["Recommandations", f"{f['recommandations']} · priorité : {f['priorite'].lower()}"],
        ]
        R.table(None, rows, [3.2, 13.4], zebra=False, bold_first=True, keep=True,
                fills={(6, 0): (bg, fg), (7, 0): (bgc, fgc)})


def recommandations(R: Report, D: dict) -> None:
    RC, F = D["R"], {f["id"]: f for f in D["F"]}
    R.h1("6. Recommandations et feuille de route")
    R.h2("6.1 Principes")
    R.bullets([
        "**Commencer par ce qui coûte peu et protège beaucoup** : règles critiques, filtrage web, circuit RH → "
        "sécurité, blocage USB pour ceux qui n'en ont pas besoin. Chaque risque critique a au moins une mesure "
        "immédiate ; chaque risque élevé, une mesure engagée sous six mois.",
        "**Proportionnalité.** Une surveillance plus ciblée et mieux encadrée remplace la collecte massive actuelle. "
        "Toute mesure de détection est précédée d'une information des salariés et du CSE, et d'une analyse "
        "d'impact (AIPD).",
        "**Des résultats mesurables.** Chaque recommandation a un porteur, un horizon et un indicateur de succès.",
    ])
    R.h2("6.2 Vue d'ensemble")
    fills = {(i, 6): LEVEL_COLORS[r["niveau_max"]] for i, r in enumerate(RC) if "niveau_max" in r}
    rows = []
    for i, r in enumerate(RC):
        lvl = max((F[c.strip()]["score"] for c in r["constats"].split(",")), default=0)
        name = next(nm for floor, nm, _, _ in LEVELS if lvl >= floor)
        fills[(i, 6)] = LEVEL_COLORS[name]
        rows.append([r["id"], r["titre"], r["constats"], r["porteur"], r["effort"],
                     f"{r['horizon']}\nM{r['debut']} – M{r['fin']}", name])
    R.table(["ID", "Recommandation", "Constats", "Porteur", "Effort", "Horizon", "Risque max."], rows,
            [1.2, 5.5, 2.2, 2.2, 1.4, 2.5, 1.6], caption="Recommandations (M = mois après le lancement)",
            fills=fills, size=8.5, center={0, 4, 5, 6})
    R.h2("6.3 Détail des recommandations")
    for r in RC:
        R.label(f"{r['id']} — {r['titre']}")
        R.p(r["actions"], space_after=2)
        R.p(f"*Porteur : {r['porteur']} · effort {r['effort'].lower()} · M{r['debut']} – M{r['fin']} · "
            f"indicateur : {r['indicateur']} · référence : {r['ref']}*", size=9)
    R.h2("6.4 Feuille de route")
    R.figure("s6_feuille_de_route.png", "Feuille de route sur 24 mois", width=16.4)
    R.bullets([
        "RC11 (détection hybride) s'appuie sur RC01 (premières règles, analyste désigné) et gagne en efficacité "
        "avec RC03 (signaux RH) et RC12 (journaux enrichis).",
        "RC07 et RC10 (restrictions USB et messagerie) doivent être précédées de l'information des salariés, "
        "prévue dans RC05 et RC15.",
        "RC08 (bastion d'administration) rend les accès des administrateurs aux postes justifiables ; il prolonge "
        "la mesure d'urgence d'authentification forte de RC04.",
    ])
    R.h2("6.5 Points à confirmer en entretien")
    R.p("Les journaux ne permettent pas de conclure sur les points suivants. Une réponse positive aux trois "
        "premiers pourrait réduire la cotation de C05, C06 et C11 ; elle ne changerait rien aux constats techniques.")
    R.table(["Réf.", "Sujet", "Question à poser", "Interlocuteur"], [list(x) for x in POINTS_A_CONFIRMER],
            [1.3, 4.3, 8.0, 3.0], caption="Questions pour les entretiens complémentaires", center={0})


def conclusion(R: Report, D: dict) -> None:
    ev3, ev4 = D["s3_eval_regles"], D["s4_eval_ueba"]
    crit = row_of(ev3, "detection", "Règles critiques (R05, R06, R08)")
    hyb = row_of(ev4, "detection", "Hybride : critiques + UEBA statistique — 5/jour")
    R.h1("7. Conclusion")
    R.p("DATACORP dispose d'un atout que beaucoup d'organisations n'ont pas : des journaux complets, cohérents et "
        "corrélables sur l'ensemble de ses collaborateurs. Elle n'en tire aujourd'hui aucun bénéfice. Aucun canal "
        "d'exfiltration n'est fermé, aucune alerte n'existe, et les signaux humains restent chez les managers. "
        "**En l'état, DATACORP n'est pas en mesure d'identifier un collaborateur à risque ni une tentative "
        "d'exfiltration.**")
    R.p(f"L'audit montre aussi que la marche à franchir est accessible. Trois règles simples auraient repéré "
        f"{n(crit.insiders_detectes_sur_jour_malveillant)} des 70 insiders ; un dispositif hybride en repère "
        f"{n(hyb.insiders_detectes_sur_jour_malveillant)}, pour une charge compatible avec un analyste à temps "
        "partiel. Le cas le plus fréquent et le plus difficile, le départ avec exfiltration progressive, se traite "
        "d'abord par l'organisation : un circuit manager / RH → sécurité, et une vigilance proportionnée pendant le préavis.")
    R.p("La priorité est donc moins technologique qu'organisationnelle : désigner un responsable, relier les "
        "fonctions concernées, et réorienter la surveillance d'une collecte massive vers une détection ciblée, "
        "encadrée et efficace. La feuille de route proposée permet d'atteindre ces objectifs en 24 mois, en "
        "commençant par des mesures immédiates et peu coûteuses.")


def annexes(R: Report, D: dict) -> None:
    C, ev3 = D["controls"], D["s3_eval_regles"]
    R.h1("Annexes")
    R.h2("A. Matrice des contrôles de prévention")
    R.p("Version abrégée ; le détail (référentiels, tests réalisés, preuves, constats) figure dans "
        "`matrice_controles_prevention.xlsx`.", size=9.5)
    R.table(["ID", "Contrôle", "Résultat des tests", "Statut (maturité)"],
            [[c["id"], c["controle"], c["resultat"],
              f"{c['statut']}\n({'—' if c['maturite'] is None else c['maturite']})"] for c in C],
            [1.1, 4.2, 9.0, 2.3], size=8, center={0, 3})
    R.h2("B. Règles de détection")
    defs = D["s3_regles_definition"]
    rows = []
    for r in defs.itertuples():
        e = ev3[ev3.detection.str.startswith(r.regle + " ")].iloc[0]
        rows.append([r.regle, f"**{r.nom}**\n{r.logique}", r.severite, f"{r.referentiel}\nATT&CK {r.attack}",
                     n(e.alertes_par_jour, 2), f"{n(e.insiders_detectes_sur_jour_malveillant)} / "
                                               f"{n(e.faux_positifs_utilisateurs)}"])
    R.table(["Règle", "Nom et logique", "Sévérité", "Références", "Alertes / jour", "Détectés / faux pos."], rows,
            [1.2, 7.4, 1.7, 3.0, 1.5, 1.8], size=8, center={0, 2, 4, 5},
            caption="Les onze règles, leurs références et leurs résultats individuels")
    R.h2("C. Chronologies des cas")
    s5 = D["s5_synthese_cas"].set_index("cas")
    for k, txt in (("A", "exfiltration par clé USB"), ("B", "exfiltration progressive avant départ"),
                   ("C", "sabotage et usurpation du compte d'un manager")):
        r = s5.loc[k]
        R.figure(f"s5_cas_{k}_chronologie.png",
                 f"Cas {k} ({r.user}, {ROLES.get(r.role, r.role)}) : {txt}, du {d_short(r.debut)} au {d_short(r.fin)}",
                 width=16)
    R.p("Le détail des événements de chaque cas figure dans `livrables/annexe_investigations.md` et dans les "
        "tables `s5_cas_*_chronologie.csv`.", size=9.5)
    R.h2("D. Reproductibilité")
    R.p("Tous les résultats sont reproductibles à partir des données brutes :")
    R.table(["Étape", "Commande ou fichier"], [
        ["Installation", "python -m venv .venv puis pip install -r requirements.txt"],
        ["Chargement des journaux (≈ 1 h)", "python -m src.ingest"],
        ["Analyse et livrables", "python -m src.run_all"],
        ["Résultats chiffrés", "outputs/tables/*.csv (un fichier par analyse)"],
        ["Figures", "outputs/figures/*.png"],
        ["Graine aléatoire", "Isolation Forest : random_state = 42, ordre des données fixé"],
    ], [5.0, 11.6], bold_first=True)
    R.p("Les modules `src/evaluate.py`, `src/evaluate_ueba.py` et `src/investigate.py` sont les seuls à lire la "
        "clé de réponses. Deux exécutions complètes successives produisent des tables identiques.", size=9.5)
    R.h2("E. Glossaire")
    R.table(["Terme", "Définition"], [
        ["AIPD", "Analyse d'impact relative à la protection des données (RGPD, art. 35)"],
        ["AUC", "Probabilité qu'un insider soit classé plus haut qu'un collaborateur ordinaire (0,5 = hasard, 1 = parfait)"],
        ["DLP", "Data Loss Prevention : prévention de la fuite de données"],
        ["EDR", "Endpoint Detection and Response : détection et réponse sur les postes de travail"],
        ["Insider", "Collaborateur ou ancien collaborateur utilisant ses accès légitimes au détriment de l'organisation"],
        ["Isolation Forest", "Algorithme non supervisé qui isole les observations atypiques"],
        ["Liste de surveillance", "Liste de domaines ou d'indicateurs dont la seule présence déclenche une alerte"],
        ["Précision@K", "Part d'insiders parmi les K collaborateurs les mieux classés"],
        ["Rappel", "Part des insiders effectivement détectés"],
        ["SIEM", "Outil de centralisation et de corrélation des journaux de sécurité"],
        ["UEBA", "User and Entity Behavior Analytics : analyse des écarts de comportement"],
    ], [3.4, 13.2], bold_first=True, size=9)


# --------------------------------------------------------------------------- Word (COM)
PS_UPDATE = r"""
$ErrorActionPreference = 'Stop'
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$w.DisplayAlerts = 0
try {
  $d = $w.Documents.Open('{docx}')
  foreach ($k in -20, -21) { $st = $d.Styles.Item($k); $st.ParagraphFormat.SpaceAfter = 1; $st.ParagraphFormat.SpaceBefore = 0; $st.ParagraphFormat.LineSpacingRule = 0 }
  foreach ($toc in $d.TablesOfContents) { $toc.Update() }
  $d.Fields.Update() | Out-Null
  foreach ($toc in $d.TablesOfContents) { $toc.Update() }
  $d.Save()
  $d.SaveAs2('{pdf}', 17)
  $d.Close(0)
} finally { $w.Quit() }
"""


def word_update() -> None:
    if sys.platform != "win32":
        print("Word indisponible : le sommaire sera mis à jour à l'ouverture.")
        return
    script = PS_UPDATE.replace("{docx}", str(OUT)).replace("{pdf}", str(OUT_PDF))
    res = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                         capture_output=True, text=True, timeout=300)
    if res.returncode:
        print("Mise à jour par Word impossible :", res.stderr.strip()[:300])
    else:
        print(f"Sommaire mis à jour, PDF : {OUT_PDF.relative_to(ROOT)}")


def main() -> None:
    D = load()
    R = Report()
    cover(R, D)
    synthese(R, D)
    contexte(R, D)
    methodologie(R, D)
    resultats(R, D)
    constats(R, D)
    recommandations(R, D)
    conclusion(R, D)
    annexes(R, D)
    R.doc.core_properties.title = "Audit du dispositif de prévention et de détection des menaces internes — DATACORP"
    R.doc.core_properties.subject = "Rapport d'audit Insider Threats"
    R.doc.core_properties.author = AUDITEURS
    R.doc.core_properties.language = "fr-FR"
    R.doc.save(OUT)
    print(f"Rapport : {OUT.relative_to(ROOT)} ({R.fig_no} figures, {R.tab_no} tableaux)")
    word_update()


if __name__ == "__main__":
    main()
