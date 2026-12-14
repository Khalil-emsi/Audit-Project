"""Sprint 2 — Génère livrables/matrice_controles_prevention.xlsx à partir des
résultats de src/prevention.py (outputs/tables/s2_*.csv).

Usage : .venv\\Scripts\\python.exe -m src.build_s2_matrix
"""
from __future__ import annotations

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.config import OUT_TABLES, ROOT

OUT = ROOT / "livrables" / "matrice_controles_prevention.xlsx"


def t(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT_TABLES / f"{name}.csv")


def fr(n) -> str:
    """Nombre au format français (espace insécable comme séparateur de milliers)."""
    if isinstance(n, float) and not n.is_integer():
        return f"{n:,.1f}".replace(",", " ").replace(".", ",")
    return f"{int(n):,}".replace(",", " ")


def build_controls() -> list[dict]:
    dep = t("s2_departs_synthese").iloc[0]
    acc = t("s2_postes_acces").set_index("population")
    priv = t("s2_privileges").set_index("population")
    hrs = t("s2_horaires").iloc[0]
    usbh = t("s2_usb_hors_heures").iloc[0]
    usb = t("s2_usb_synthese").iloc[0]
    ext = t("s2_usb_extensions").set_index("extension")
    usb_role = t("s1_usb_par_role")
    mail = t("s2_email_synthese").iloc[0]
    mail1 = t("s1_email_exposition").iloc[0]
    web = t("s2_web_categories").set_index("categorie")
    inv = t("s1_inventaire_sources")

    ev3 = t("s3_eval_regles").set_index("detection")
    ev4 = t("s4_eval_ueba").set_index("detection")
    sc4 = t("s4_eval_par_scenario").set_index("detection")
    ttd4 = t("s4_delai_detection_synthese")
    hyb_name = "Hybride : critiques + UEBA statistique — 5/jour"
    crit = ev3.loc["Règles critiques (R05, R06, R08)"]
    hyb = ev4.loc[hyb_name]
    hyb_sc = sc4.loc[hyb_name]
    hyb_ttd = float(ttd4[(ttd4.detection == hyb_name) & (ttd4.scenario.astype(str) == "2")]
                    .delai_median_jours.iloc[0])
    # Sprint 5 : investigations (scénario 2, démission annoncée au manager)
    g5 = t("s5_generalisation_detail")
    g5_s2 = g5[g5.scenario == 2]
    n_s2 = len(g5_s2)
    n_resign = int(g5_s2.courriel_demission.notna().sum())
    n_after = int((g5_s2.jours_usb_apres_demission > 0).sum())
    med_after = float(g5_s2.jours_usb_apres_demission.median())

    big_roles = usb_role[usb_role.effectif >= 30]
    core = big_roles[big_roles.pct < 30]
    high = big_roles[big_roles.pct >= 30].sort_values("pct", ascending=False)
    usb_range = (f"{fr(core.pct.min())} à {fr(core.pct.max())} % dans {len(core)} des {len(big_roles)} fonctions "
                 f"de plus de 30 personnes ; plus élevée chez "
                 + " et ".join(f"les {r.role} ({fr(r.pct)} %)" for r in high.itertuples()))
    admin = priv.loc["ITAdmin"]
    others = acc.loc["Autres"]
    w = lambda c, col: fr(web.loc[c, col])  # noqa: E731
    days = (pd.to_datetime(inv.fin).max() - pd.to_datetime(inv.debut).min()).days

    return [
        dict(id="P01", domaine="Gestion des identités et des accès",
             controle="Désactivation des comptes au départ et synchronisation avec le référentiel RH",
             ref="ISO 27001 6.5, 5.18 · NIST PS-4, AC-2 · CERT-13",
             test="Comparer la date de retrait de l'annuaire LDAP mensuel avec la dernière activité de chaque collaborateur parti.",
             resultat=(f"{fr(dep.departs)} départs sur la période (15,5 % de l'effectif), dont {fr(dep.itadmins_partis)} administrateurs ITAdmin. "
                       f"Pour {fr(dep.comptes_utilises_apres_retrait_annuaire)} d'entre eux, le compte est encore utilisé après le retrait de l'annuaire "
                       f"(médiane {fr(dep.jours_activite_apres_retrait_median)} jours, maximum {fr(dep.jours_activite_apres_retrait_max)} jours ; "
                       f"plus de 15 jours pour {fr(dep.departs_plus_de_15j_apres_retrait)} départs). Aucune activité n'est observée après le dernier jour."),
             preuve="s2_departs_synthese.csv, s2_departs_detail.csv, s2_latence_retrait_annuaire.png",
             type_preuve="Directe (écart annuaire / activité) + déduction (désactivation)",
             statut="Partiel", maturite=1,
             constat=("L'annuaire n'est pas synchronisé avec les accès réels : des comptes restent actifs jusqu'à un mois après la sortie du référentiel. "
                      "L'annuaire étant mensuel, il ne permet ni de dater le départ, ni de prouver une désactivation le jour même. "
                      "17 administrateurs à privilèges globaux sont partis : la révocation de leurs accès est un point critique."),
             scenario="S4, S6"),
        dict(id="P02", domaine="Gestion des identités et des accès",
             controle="Restriction de l'accès aux postes de travail (poste attitré, moindre privilège)",
             ref="ISO 27001 5.15, 5.18 · NIST AC-6 · CERT-11",
             test="Identifier le poste attitré de chaque utilisateur, puis compter les connexions sur le poste attitré d'un autre utilisateur.",
             resultat=(f"Hors administrateurs : {fr(others.users_sur_poste_d_un_autre)} utilisateurs se sont connectés {fr(others.logons_sur_poste_d_un_autre)} fois "
                       f"sur le poste attitré d'un collègue, dont {fr(others.dont_hors_heures)} fois hors heures ouvrées."),
             preuve="s2_postes_acces.csv", type_preuve="Directe",
             statut="Partiel", maturite=2,
             constat=("L'usage du poste d'un tiers reste marginal, mais rien ne l'empêche techniquement. Ces connexions, surtout hors heures, "
                      "ne déclenchent aucune alerte, alors qu'elles sont un vecteur d'usurpation (keylogger, session d'un tiers)."),
             scenario="S5"),
        dict(id="P03", domaine="Comptes à privilèges",
             controle="Encadrement et surveillance renforcée des administrateurs",
             ref="ISO 27001 8.2, 5.3 · NIST AC-6, AC-2(12) · CERT-8",
             test="Comparer l'activité des 40 comptes ITAdmin (postes utilisés, horaires, USB) avec celle des autres utilisateurs.",
             resultat=(f"Un administrateur se connecte en médiane sur {fr(admin.postes_median)} postes (maximum {fr(admin.postes_max)}). "
                       f"{fr(admin.pct_logons_hors_heures_moyen)} % de leurs connexions ont lieu hors heures ouvrées "
                       f"(contre {fr(priv.loc['Autres'].pct_logons_hors_heures_moyen)} % pour les autres). "
                       f"{fr(admin.users_usb)} administrateurs sur 40 utilisent des clés USB."),
             preuve="s2_privileges.csv, s2_postes_acces.csv, s1_usb_par_role.csv", type_preuve="Directe",
             statut="Absent", maturite=1,
             constat=("Les administrateurs disposent d'un accès global à tout le parc, à toute heure, sans compte d'administration distinct "
                      "ni journal d'actions privilégiées (pas de bastion / PAM visible). Leur activité, massive et atypique par nature, "
                      "masque tout abus potentiel. 42,5 % d'entre eux utilisent des supports amovibles."),
             scenario="S5"),
        dict(id="P04", domaine="Comportement et horaires",
             controle="Encadrement de l'activité hors heures ouvrées",
             ref="NIST AC-2(12) · CERT-10",
             test="Compter les connexions hors de la plage 7 h – 19 h et le week-end.",
             resultat=(f"{fr(hrs.logons_hors_heures)} connexions hors heures par {fr(hrs.users_hors_heures)} utilisateurs, dont "
                       f"{fr(hrs.users_entre_0h_et_5h)} utilisateurs entre 0 h et 5 h ; {fr(hrs.logons_week_end)} connexions le week-end "
                       f"({fr(hrs.users_week_end)} utilisateurs). {fr(usbh.users_copies_hors_heures)} utilisateurs ont copié "
                       f"{fr(usbh.copies_hors_heures)} fichiers sur USB hors heures."),
             preuve="s2_horaires.csv, s2_usb_hors_heures.csv", type_preuve="Directe",
             statut="Absent", maturite=1,
             constat=("Aucune restriction horaire n'est appliquée, ni pour la connexion, ni pour l'usage des supports amovibles. "
                      "L'activité nocturne n'est pas justifiée par une astreinte documentée."),
             scenario="S1, S5"),
        dict(id="P05", domaine="Canaux d'exfiltration",
             controle="Contrôle des supports amovibles (liste blanche, chiffrement, blocage)",
             ref="ISO 27001 7.10, 8.12 · NIST MP-7 · CERT-12 · MITRE T1052.001",
             test="Mesurer qui utilise des clés USB, avec quelle fréquence, et par fonction.",
             resultat=(f"{fr(usb.users_usb)} utilisateurs sur {fr(usb.effectif_total)} (26,5 %) ont branché des supports amovibles "
                       f"({fr(usb.branchements)} branchements). Proportion : {usb_range}. "
                       f"{fr(usb.fichiers_copies)} fichiers copiés, jusqu'à {fr(usb.max_copies_jour_user)} par utilisateur et par jour."),
             preuve="s2_usb_synthese.csv, s1_usb_par_role.csv", type_preuve="Directe + déduction (absence de blocage)",
             statut="Absent", maturite=0,
             constat=("L'usage des supports amovibles ne suit aucune politique d'attribution : il concerne toutes les fonctions, "
                      "y compris celles sans besoin évident (production, commerciaux, assistants). Les profils techniques l'utilisent davantage. "
                      "Aucun blocage n'est journalisé et les périphériques ne sont pas identifiés (impossible de distinguer une clé d'entreprise "
                      "d'une clé personnelle)."),
             scenario="S1, S4"),
        dict(id="P06", domaine="Canaux d'exfiltration",
             controle="Prévention de la fuite de données sur les fichiers (DLP, classification)",
             ref="ISO 27001 8.12, 5.12 · NIST SC-7(10)",
             test="Analyser les copies de fichiers vers USB : volumes, types de fichiers, pics.",
             resultat=(f"Les copies concernent surtout des documents ({fr(ext.loc['doc', 'copies'])} .doc, {fr(ext.loc['pdf', 'copies'])} .pdf) "
                       f"et des archives ({fr(ext.loc['zip', 'copies'])} .zip). Le 99ᵉ centile est de {fr(usb.copies_jour_user_p99)} copies par utilisateur "
                       f"et par jour, le maximum de {fr(usb.max_copies_jour_user)}."),
             preuve="s2_usb_synthese.csv, s2_usb_extensions.csv", type_preuve="Directe + déduction",
             statut="Absent", maturite=0,
             constat=("Aucune classification ni règle DLP n'apparaît : toute donnée peut être copiée sur un support personnel, "
                      "y compris en volume et sous forme d'archives compressées, ce qui facilite l'exfiltration massive."),
             scenario="S1, S4"),
        dict(id="P07", domaine="Canaux d'exfiltration",
             controle="Encadrement de la messagerie (envois externes, adresses personnelles, pièces jointes)",
             ref="ISO 27001 5.14, 8.12 · CERT-12 · MITRE T1048",
             test="Mesurer les envois vers l'extérieur, avec pièces jointes, et l'usage d'adresses non professionnelles depuis les postes.",
             resultat=(f"{fr(mail1.avec_dest_externe)} messages (48,1 %) ont un destinataire externe, dont {fr(mail1.externe_avec_pj)} avec pièce jointe. "
                       f"{fr(mail.users_envoi_externe_avec_pj)} utilisateurs ont envoyé des pièces jointes vers l'extérieur (médiane "
                       f"{fr(mail.envois_ext_pj_median_par_user)} envois par utilisateur). Les {fr(mail.users_adresse_perso)} utilisateurs "
                       f"ont envoyé des messages depuis une adresse personnelle."),
             preuve="s1_email_exposition.csv, s2_email_synthese.csv", type_preuve="Directe",
             statut="Absent", maturite=1,
             constat=("La messagerie personnelle (webmail) est accessible depuis les postes et utilisée par tous. Les envois de pièces jointes "
                      "vers des messageries grand public sont courants et non contrôlés : ce canal d'exfiltration est entièrement ouvert."),
             scenario="S3"),
        dict(id="P08", domaine="Canaux d'exfiltration",
             controle="Filtrage web (stockage cloud, sites de fuite, logiciels espions, piratage)",
             ref="ISO 27001 8.23 · MITRE T1567 · CERT-12",
             test="Classer les domaines visités selon des catégories standard de filtrage web et mesurer les accès.",
             resultat=(f"Toutes les catégories à risque sont accessibles. Stockage cloud : {w('Stockage cloud / partage de fichiers', 'utilisateurs')} utilisateurs ; "
                       f"recherche d'emploi : {w('Recherche d' + chr(39) + 'emploi', 'utilisateurs')} ; torrents : {w('Piratage / torrents', 'utilisateurs')} ; "
                       f"prise de main à distance : {w('Prise de main à distance', 'utilisateurs')}. "
                       f"Un site de fuite a été consulté {w('Sites de fuite / divulgation', 'visites')} fois par "
                       f"{w('Sites de fuite / divulgation', 'utilisateurs')} utilisateurs, dont {w('Sites de fuite / divulgation', 'visites_hors_heures')} visites hors heures. "
                       f"{w('Logiciels espions / keyloggers', 'domaines_visites')} sites de keyloggers ont été visités par "
                       f"{w('Logiciels espions / keyloggers', 'utilisateurs')} utilisateurs."),
             preuve="s2_web_categories.csv, s2_web_referentiel_categories.csv, s2_web_categories.png",
             type_preuve="Directe + déduction (absence de blocage)",
             statut="Absent", maturite=0,
             constat=("Aucun filtrage par catégorie n'est en place : l'accès aux sites de fuite, aux keyloggers et au stockage cloud n'est ni bloqué "
                      "ni signalé. Les visites de sites de fuite et de keyloggers sont des signaux forts, mais ne déclenchent aucune alerte."),
             scenario="S2, S4, S5"),
        dict(id="P09", domaine="Postes de travail",
             controle="Contrôle des logiciels et exécutables (liste blanche, EDR)",
             ref="ISO 27001 8.1, 8.19, 8.7",
             test="Rechercher les transferts d'exécutables et l'accès à des outils malveillants.",
             resultat=(f"{fr(ext.loc['exe', 'copies'])} fichiers .exe copiés via USB par {fr(ext.loc['exe', 'utilisateurs'])} utilisateurs. "
                       f"Les sites de keyloggers sont accessibles. Aucun journal d'exécution, d'antivirus ou d'EDR n'est disponible."),
             preuve="s2_usb_extensions.csv, s2_web_categories.csv", type_preuve="Déduction",
             statut="Absent", maturite=1,
             constat=("Rien ne montre l'existence d'un contrôle applicatif : des exécutables circulent librement par USB et des logiciels espions "
                      "peuvent être téléchargés. Sans journal d'exécution, l'installation d'un keylogger ne peut être ni empêchée ni détectée."),
             scenario="S5"),
        dict(id="P10", domaine="Journalisation",
             controle="Journalisation des événements de sécurité (couverture, qualité, conservation)",
             ref="ISO 27001 8.15, 5.28 · NIST AU-12",
             test="Évaluer la couverture et la qualité des journaux (Sprint 1, lacunes J1 – J8).",
             resultat=(f"5 sources centralisées, cohérentes (1 000 utilisateurs, aucun doublon), conservées {fr(days)} jours. "
                       "8 lacunes identifiées : web sans distinction consultation / envoi, USB non identifiés, fichiers limités aux copies USB, "
                       "verrouillages d'écran absents, pièces jointes non décrites, aucun événement de blocage, aucun journal d'impression, "
                       "d'accès distant ou d'actions privilégiées, événements RH réduits à l'annuaire mensuel."),
             preuve="annexe_dictionnaire_donnees.md §3 – 5, s1_*.csv", type_preuve="Directe",
             statut="Partiel", maturite=2,
             constat=("La journalisation de base existe et permet la corrélation multi-sources, mais elle manque de profondeur pour prouver "
                      "une exfiltration (volume, destination, support). La conservation d'environ 16 mois dépasse la durée de 6 mois à 1 an "
                      "recommandée par la CNIL, sans justification documentée."),
             scenario="Tous"),
        dict(id="P11", domaine="Détection",
             controle="Surveillance et corrélation des comportements (UEBA / SIEM)",
             ref="ISO 27001 8.16 · NIST SI-4, AU-6 · CERT-9, CERT-10",
             test=("Aucun mécanisme existant à tester. Simulation de ce que permettraient les journaux : 11 règles (Sprint 3) "
                   "et une analyse comportementale (Sprint 4), évaluées sur la vérité terrain."),
             resultat=(f"Aucune alerte n'existe dans les journaux. Simulation : règles critiques = {fr(crit.insiders_detectes_sur_jour_malveillant)} "
                       f"insiders sur 70 détectés pour {fr(crit.alertes_par_jour)} alerte par jour ; hybride règles + UEBA = "
                       f"{fr(hyb.insiders_detectes_sur_jour_malveillant)} sur 70 pour {fr(hyb.alertes_par_jour)} alertes par jour. "
                       f"Scénario « départ et exfiltration USB » : au mieux {fr(round(100 * hyb_sc.rappel_scenario_2))} % détectés, "
                       f"en médiane {fr(hyb_ttd)} jours après le premier acte."),
             preuve="s3_eval_regles.csv, s4_eval_ueba.csv, s4_eval_par_scenario.csv, s4_delai_detection_synthese.csv",
             type_preuve="Directe (absence) + simulation", statut="Absent", maturite=0,
             constat=("DATACORP n'exploite pas ses journaux : aucun collaborateur à risque ne peut être identifié en temps utile. "
                      "Les données existantes permettraient pourtant une détection significative avec des moyens simples. "
                      "Les données psychométriques n'apportent aucun pouvoir de détection (AUC 0,43 – 0,55)."),
             scenario="Tous"),
        dict(id="P12", domaine="Gouvernance",
             controle="Suivi renforcé des collaborateurs à risque ou sur le départ",
             ref="NIST AC-2(13), PS-4 · CERT-4, CERT-13",
             test="Vérifier si une source de données permet d'identifier un collaborateur sur le départ avant sa sortie.",
             resultat=(f"Le seul événement RH disponible est la disparition de l'annuaire, a posteriori. "
                       f"Pendant ce temps, {w('Recherche d' + chr(39) + 'emploi', 'utilisateurs')} utilisateurs ont consulté des sites d'emploi. "
                       f"Mise à jour Sprint 5 : l'information existe mais reste informelle. Dans {n_resign} cas sur {n_s2} "
                       f"du scénario 2, l'insider a annoncé sa démission par courriel à son manager ; {n_after} ont continué "
                       f"à brancher des supports USB après cette annonce (médiane {fr(med_after)} jours)."),
             preuve="annexe_dictionnaire_donnees.md (J8), s2_web_categories.csv, s5_generalisation_detail.csv",
             type_preuve="Déduction + investigation",
             statut="Absent", maturite=0,
             constat=("Sans signal RH en amont (démission, préavis, conflit, évaluation), DATACORP ne peut pas renforcer la surveillance "
                      "d'un collaborateur pendant la période la plus à risque, celle qui précède son départ."),
             scenario="S4"),
        dict(id="P13", domaine="Conformité",
             controle="Proportionnalité et conformité RGPD de la surveillance",
             ref="RGPD art. 5, 6, 35 · Code du travail L1121-1, L1222-4 · CNIL",
             test="Examiner les catégories de données collectées et leur durée de conservation.",
             resultat=("Un profil psychométrique (Big Five) est détenu pour les 1 000 collaborateurs. "
                       "Les contenus (mots-clés des courriels, des pages web et des fichiers) sont journalisés. "
                       f"Les journaux sont conservés environ {fr(days)} jours."),
             preuve="annexe_dictionnaire_donnees.md §2.7, s1_inventaire_sources.csv", type_preuve="Directe",
             statut="Partiel", maturite=1,
             constat=("La détention de profils de personnalité des salariés paraît disproportionnée au regard de l'article L1121-1 et du principe "
                      "de minimisation. La collecte des contenus et la durée de conservation exigent une AIPD et l'information préalable des salariés "
                      "et du CSE. Aucune preuve de ces formalités n'a été fournie."),
             scenario="—"),
        dict(id="P14", domaine="Gouvernance",
             controle="Programme formel de gestion de la menace interne",
             ref="NIST PM-12 · CERT-2, CERT-5 · ISO 27001 5.1",
             test="Entretiens et revue documentaire (hors périmètre : aucun interlocuteur disponible).",
             resultat="Aucune donnée disponible.", preuve="—", type_preuve="—",
             statut="Non évaluable", maturite=None,
             constat="À vérifier par entretien avec le RSSI, la DRH et le DPO.", scenario="Tous"),
        dict(id="P15", domaine="Ressources humaines",
             controle="Sensibilisation à la menace interne",
             ref="ISO 27001 6.3 · NIST AT-2(2) · CERT-6",
             test="Revue documentaire (hors périmètre).", resultat="Aucune donnée disponible.",
             preuve="—", type_preuve="—", statut="Non évaluable", maturite=None,
             constat="À vérifier : programme de formation, taux de participation.", scenario="Tous"),
        dict(id="P16", domaine="Ressources humaines",
             controle="Vérifications à l'embauche, clauses de confidentialité, processus disciplinaire",
             ref="ISO 27001 6.1, 6.2, 6.4, 6.6 · NIST PS-3",
             test="Revue documentaire (hors périmètre).", resultat="Aucune donnée disponible.",
             preuve="—", type_preuve="—", statut="Non évaluable", maturite=None,
             constat="À vérifier : contrats, charte informatique, procédure disciplinaire.", scenario="Tous"),
    ]


HEADERS = [
    ("id", "ID", 6), ("domaine", "Domaine", 18), ("controle", "Contrôle attendu", 32),
    ("ref", "Référentiels", 24), ("test", "Test réalisé", 34), ("resultat", "Résultat chiffré", 60),
    ("preuve", "Preuves (outputs/)", 28), ("type_preuve", "Type de preuve", 18),
    ("statut", "Statut", 13), ("maturite", "Maturité (0-5)", 10),
    ("constat", "Constat préliminaire", 60), ("scenario", "Scénarios", 11),
]
STATUS_FILL = {
    "Existant": "C6EFCE", "Partiel": "FFEB9C", "Absent": "FFC7CE", "Non évaluable": "D9D9D9",
}
HEAD_FILL = PatternFill("solid", fgColor="1F3864")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")


def style_header(ws, row: int, ncols: int) -> None:
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEAD_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        cell.border = BORDER


def main() -> None:
    controls = build_controls()
    wb = Workbook()

    # --- Feuille 1 : matrice
    ws = wb.active
    ws.title = "Matrice"
    ws["A1"] = "DATACORP — Matrice d'évaluation des contrôles de prévention (Insider Threat)"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = ("Sprint 2 · 5 décembre 2026 · Source : CERT r4.2 (Copyright © 2011 ExactData, LLC, All Rights Reserved). "
                "Les chiffres proviennent de outputs/tables/. Statuts et maturité : voir l'onglet Légende.")
    ws["A2"].font = Font(italic=True, size=9)
    hr = 4
    for i, (_, label, width) in enumerate(HEADERS, start=1):
        ws.cell(row=hr, column=i, value=label)
        ws.column_dimensions[get_column_letter(i)].width = width
    style_header(ws, hr, len(HEADERS))
    for r, ctrl in enumerate(controls, start=hr + 1):
        for c, (key, _, _) in enumerate(HEADERS, start=1):
            val = ctrl[key]
            cell = ws.cell(row=r, column=c, value="—" if val is None else val)
            cell.alignment = WRAP
            cell.border = BORDER
        st = ws.cell(row=r, column=9)
        st.fill = PatternFill("solid", fgColor=STATUS_FILL[ctrl["statut"]])
        st.font = Font(bold=True)
        ws.cell(row=r, column=10).alignment = Alignment(horizontal="center", vertical="top")
    ws.freeze_panes = ws.cell(row=hr + 1, column=3)
    ws.auto_filter.ref = f"A{hr}:{get_column_letter(len(HEADERS))}{hr + len(controls)}"

    # --- Feuille 2 : synthèse
    df = pd.DataFrame(controls)
    s = wb.create_sheet("Synthèse")
    s["A1"] = "Synthèse par statut"
    s["A1"].font = Font(bold=True, size=12)
    s.append(["Statut", "Nombre de contrôles"])
    style_header(s, 2, 2)
    for st in ["Existant", "Partiel", "Absent", "Non évaluable"]:
        s.append([st, int((df.statut == st).sum())])
        s.cell(row=s.max_row, column=1).fill = PatternFill("solid", fgColor=STATUS_FILL[st])
    s.append([])
    s.append(["Synthèse par domaine (contrôles évalués)"])
    s.cell(row=s.max_row, column=1).font = Font(bold=True, size=12)
    s.append(["Domaine", "Contrôles", "Absents", "Partiels", "Maturité moyenne (0-5)"])
    style_header(s, s.max_row, 5)
    ev = df[df.maturite.notna()]
    for dom, g in ev.groupby("domaine", sort=False):
        s.append([dom, len(g), int((g.statut == "Absent").sum()), int((g.statut == "Partiel").sum()),
                  round(float(g.maturite.mean()), 1)])
    s.append([])
    s.append(["Maturité moyenne globale (contrôles évalués)", round(float(ev.maturite.mean()), 2)])
    s.cell(row=s.max_row, column=1).font = Font(bold=True)
    for col, wdt in zip("ABCDE", (42, 18, 10, 10, 22)):
        s.column_dimensions[col].width = wdt

    # --- Feuille 3 : catégories web
    wc = wb.create_sheet("Catégories web")
    web = t("s2_web_categories")
    wc.append(["Catégorie", "Domaines listés", "Domaines visités", "Visites", "Utilisateurs",
               "Visites hors heures", "Première visite", "Dernière visite"])
    style_header(wc, 1, 8)
    for row in web.itertuples(index=False):
        wc.append(list(row))
    for col, wdt in zip("ABCDEFGH", (38, 14, 14, 12, 12, 16, 20, 20)):
        wc.column_dimensions[col].width = wdt
    wc.append([])
    wc.append(["Référentiel des domaines classés : outputs/tables/s2_web_referentiel_categories.csv"])

    # --- Feuille 4 : légende
    lg = wb.create_sheet("Légende")
    lg.append(["Statut", "Définition"])
    style_header(lg, 1, 2)
    for st, d in [("Existant", "Le contrôle est en place et efficace dans les journaux"),
                  ("Partiel", "Le contrôle existe, mais avec des exceptions ou des contournements observés"),
                  ("Absent", "Aucun élément ne montre que le contrôle existe, ou les journaux le contredisent"),
                  ("Non évaluable", "Les journaux ne permettent pas de conclure")]:
        lg.append([st, d])
        lg.cell(row=lg.max_row, column=1).fill = PatternFill("solid", fgColor=STATUS_FILL[st])
    lg.append([])
    lg.append(["Maturité", "Description"])
    style_header(lg, lg.max_row, 2)
    for lvl, d in [(0, "Inexistant"), (1, "Initial : pratiques ponctuelles, non formalisées"),
                   (2, "Reproductible : pratique répétée mais non documentée"),
                   (3, "Défini : processus documenté et appliqué"),
                   (4, "Maîtrisé : processus mesuré et contrôlé"), (5, "Optimisé : amélioration continue")]:
        lg.append([lvl, d])
    lg.append([])
    lg.append(["Scénarios", "S1 USB · S2 Web · S3 Messagerie · S4 Départ · S5 Abus de privilèges / usurpation · S6 Accès après départ"])
    lg.column_dimensions["A"].width = 16
    lg.column_dimensions["B"].width = 90

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"Matrice écrite : {OUT}")
    print(df[["id", "controle", "statut", "maturite"]].to_string(index=False))


if __name__ == "__main__":
    main()
