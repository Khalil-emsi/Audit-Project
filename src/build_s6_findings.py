"""Sprint 6 — Constats, cotation des risques, recommandations et feuille de route.

Consolide les Sprints 1 à 5 en fiches de constats (constat / critère / cause / impact /
preuve), cote chaque risque (probabilité × impact, échelle de methodologie.md §4),
et produit les recommandations priorisées et la feuille de route.

Tous les chiffres sont lus dans outputs/tables/. Les cotations sont des jugements
d'auditeur : chacune est justifiée dans la fiche.

Sorties :
- livrables/constats_recommandations.xlsx
- outputs/tables/s6_constats.csv, s6_recommandations.csv
- outputs/figures/s6_carte_risques.png, s6_feuille_de_route.png

Usage : .venv\\Scripts\\python.exe -m src.build_s6_findings
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.build_s2_matrix import BORDER, WRAP, fr, style_header, t
from src.config import OUT_FIGURES, OUT_TABLES, ROOT

OUT = ROOT / "livrables" / "constats_recommandations.xlsx"

LEVELS = [(12, "Critique", "C00000", "FFFFFF"), (8, "Élevé", "FF8C00", "000000"),
          (4, "Moyen", "FFD966", "000000"), (1, "Faible", "A9D08E", "000000")]
PRIORITY = {"Critique": "Immédiat (quick win ou mesure d'urgence)", "Élevé": "Court terme (< 6 mois)",
            "Moyen": "Moyen terme (6 – 12 mois)", "Faible": "Amélioration continue"}
PROBA = {1: "Rare", 2: "Possible", 3: "Probable", 4: "Quasi certain"}
IMPACT = {1: "Faible", 2: "Modéré", 3: "Important", 4: "Critique"}


def level(score: int) -> tuple[str, str, str]:
    for floor, name, bg, fg in LEVELS:
        if score >= floor:
            return name, bg, fg
    raise ValueError(score)


def pct(x: float) -> str:
    return fr(round(100 * x, 1)) + " %"


# --------------------------------------------------------------------------- constats
def build_findings() -> list[dict]:
    gt = t("s1_verite_terrain_resume")
    n_ins = int(gt.insiders.sum())
    inv = t("s1_inventaire_sources")
    retention = (pd.to_datetime(inv.fin).max() - pd.to_datetime(inv.debut).min()).days
    dep = t("s2_departs_synthese").iloc[0]
    hrs = t("s2_horaires").iloc[0]
    priv = t("s2_privileges").set_index("population")
    acc = t("s2_postes_acces").set_index("population")
    mail = t("s2_email_synthese").iloc[0]
    usb = t("s2_usb_synthese").iloc[0]
    usbh = t("s2_usb_hors_heures").iloc[0]
    ext = t("s2_usb_extensions").set_index("extension")
    web = t("s2_web_categories").set_index("categorie")
    leak = web.loc["Sites de fuite / divulgation"]
    spy = web.loc["Logiciels espions / keyloggers"]
    cloud = web.loc["Stockage cloud / partage de fichiers"]
    ev3 = t("s3_eval_regles").set_index("detection")
    crit = ev3.loc["Règles critiques (R05, R06, R08)"]
    ev4 = t("s4_eval_ueba").set_index("detection")
    hyb_name = "Hybride : critiques + UEBA statistique — 5/jour"
    hyb = ev4.loc[hyb_name]
    sc4 = t("s4_eval_par_scenario").set_index("detection")
    ttd4 = t("s4_delai_detection_synthese")
    ttd4 = ttd4[ttd4.scenario.astype(str) == "2"].set_index("detection")
    d_rules = ttd4.loc["Règles critiques + moyennes (réf. Sprint 3)", "delai_median_jours"]
    d_hyb = ttd4.loc[hyb_name, "delai_median_jours"]
    dur_s2 = ttd4.loc[hyb_name, "duree_activite_mediane"]
    psy = t("s4_psychometrie")
    auc_rng = f"{psy.auc.min():.2f} – {psy.auc.max():.2f}".replace(".", ",")
    g5 = t("s5_generalisation_detail")
    s2 = g5[g5.scenario == 2]
    s1 = g5[g5.scenario == 1]
    n_usb_ins = int(g5.usb_par_jour_phase_usb.notna().sum())
    usur = t("s5_usurpation_managers")
    top = usur.iloc[0]
    noise = t("s5_cas_B_bruit_signaux").set_index("signal").part_effectif_pct

    F = []
    F.append(dict(
        id="C01", titre="Aucune exploitation des journaux pour détecter les collaborateurs à risque",
        domaine="Détection", controles="P11", scenarios="S1 – S6",
        constat=(f"Aucune alerte, aucun SIEM ni aucune analyse comportementale n'apparaît. Les {n_ins} insiders de la période "
                 f"ont agi sans être identifiés. Les journaux existants permettraient pourtant de détecter "
                 f"{int(crit.insiders_detectes_sur_jour_malveillant)} insiders sur {n_ins} avec 3 règles "
                 f"({fr(round(crit.alertes_par_jour, 1))} alerte par jour), et {int(hyb.insiders_detectes_sur_jour_malveillant)} "
                 f"sur {n_ins} avec un dispositif hybride ({fr(round(hyb.alertes_par_jour, 1))} alertes par jour)."),
        critere="ISO 27001 8.16 · NIST SI-4, AU-6 · CERT-9, CERT-10",
        cause="Journalisation conçue pour l'archivage, sans cas d'usage de détection, sans outil ni analyste désigné.",
        impact="Les exfiltrations et sabotages ne sont découverts qu'après coup, ou jamais. Aucune possibilité d'interrompre un acte en cours.",
        preuve="s3_eval_regles.csv, s4_eval_ueba.csv, s4_eval_par_scenario.csv",
        proba=4, j_proba=f"{n_ins} insiders actifs sur 17 mois, aucun détecté.",
        impact_note=4, j_impact="Fuite massive et sabotage possibles sans limite de durée.",
        proba_cible=2, impact_cible=3,
        j_cible="Le dispositif hybride détecte 80 % des insiders ; la réponse rapide limite l'ampleur des faits."))
    F.append(dict(
        id="C02", titre="Supports amovibles et copies de fichiers sans aucun contrôle",
        domaine="Canaux d'exfiltration", controles="P05, P06", scenarios="S1, S4",
        constat=(f"{fr(usb.users_usb)} collaborateurs sur {fr(usb.effectif_total)} utilisent des supports amovibles, dans toutes les fonctions. "
                 f"{fr(usb.fichiers_copies)} fichiers ont été copiés, dont {fr(ext.loc['zip', 'copies'])} archives, jusqu'à "
                 f"{fr(usb.max_copies_jour_user)} par personne et par jour ; {fr(usbh.users_copies_hors_heures)} collaborateurs copient hors heures. "
                 f"Aucun blocage, aucune identification des périphériques, aucune classification. {n_usb_ins} insiders sur {n_ins} "
                 f"ont utilisé une clé USB pendant leurs actes."),
        critere="ISO 27001 7.10, 8.12, 5.12 · NIST MP-7, SC-7(10) · CERT-12 · MITRE T1052.001",
        cause="Aucune politique d'usage des supports amovibles ni solution de contrôle des périphériques ; données non classifiées.",
        impact="Exfiltration massive de documents sans trace exploitable du support utilisé.",
        preuve="s2_usb_synthese.csv, s2_usb_extensions.csv, s2_usb_hors_heures.csv, s5_generalisation_detail.csv",
        proba=4, j_proba=f"Canal utilisé par les {n_usb_ins} insiders ; usage courant et libre.",
        impact_note=4, j_impact="Copie de volumes importants de documents et d'archives.",
        proba_cible=2, impact_cible=3,
        j_cible="Blocage par défaut et liste blanche nominative ; DLP sur les données classifiées."))
    F.append(dict(
        id="C03", titre="Web et messagerie ouverts : sites de fuite, stockage cloud et webmails accessibles",
        domaine="Canaux d'exfiltration", controles="P07, P08", scenarios="S2, S3",
        constat=(f"Aucune catégorie web n'est filtrée. Un site de fuite a été consulté par {fr(leak.utilisateurs)} collaborateurs "
                 f"({fr(leak.visites)} visites, dont {fr(leak.visites_hors_heures)} hors heures) ; {fr(cloud.utilisateurs)} utilisent des services de "
                 f"stockage cloud. {fr(mail.users_envoi_externe_avec_pj)} collaborateurs envoient des pièces "
                 f"jointes vers l'extérieur et les {fr(mail.users_adresse_perso)} utilisent une messagerie personnelle depuis leur poste."),
        critere="ISO 27001 8.23, 5.14 · CERT-12 · MITRE T1567, T1048",
        cause="Pas de proxy à filtrage par catégorie ; usage des messageries personnelles non encadré par la charte.",
        impact="Divulgation publique de données (site de fuite) ou transfert vers des services hors de contrôle.",
        preuve="s2_web_categories.csv, s2_email_synthese.csv, annexe_investigations.md (cas A)",
        proba=4, j_proba=f"Fuites vers un site de divulgation observées chez {fr(leak.utilisateurs)} collaborateurs.",
        impact_note=4, j_impact="Divulgation publique : atteinte à l'image et risque juridique majeurs.",
        proba_cible=2, impact_cible=3,
        j_cible="Blocage des catégories à risque et d'un service cloud non approuvé ; alerte sur les tentatives."))
    F.append(dict(
        id="C04", titre="Comptes à privilèges et accès aux postes de travail non encadrés",
        domaine="Accès et privilèges", controles="P02, P03", scenarios="S5",
        constat=(f"Les {fr(priv.loc['ITAdmin', 'utilisateurs'])} administrateurs se connectent en médiane sur "
                 f"{fr(priv.loc['ITAdmin', 'postes_median'])} postes, à {fr(round(priv.loc['ITAdmin', 'pct_logons_hors_heures_moyen'], 1))} % hors heures, "
                 f"avec leur compte nominatif. Hors administrateurs, {fr(acc.loc['Autres', 'users_sur_poste_d_un_autre'])} collaborateurs se sont connectés "
                 f"{fr(acc.loc['Autres', 'logons_sur_poste_d_un_autre'])} fois sur le poste d'un collègue. "
                 f"Dans les {int(usur.incidents.sum())} sabotages du scénario 3, un administrateur a piégé le poste de son manager "
                 f"puis usurpé son compte, sans qu'aucune alerte ne soit possible."),
        critere="ISO 27001 8.2, 5.15, 5.18 · NIST AC-6, AC-2(12) · CERT-8, CERT-11",
        cause="Pas de comptes d'administration distincts, de bastion ni d'accès aux postes sur ticket ; pas d'authentification forte.",
        impact="Sabotage, usurpation d'identité de cadres, diffusion de fausses informations dans l'organisation.",
        preuve="s2_privileges.csv, s2_postes_acces.csv, s5_usurpation_managers.csv",
        proba=4, j_proba=f"{int(usur.incidents.sum())} sabotages par des administrateurs en 11 mois.",
        impact_note=4, j_impact="Accès global au parc ; usurpation de cadres ; panique dans l'organisation.",
        proba_cible=2, impact_cible=3,
        j_cible="Bastion, accès sur ticket et MFA : une connexion au poste d'un tiers devient justifiée et tracée."))
    F.append(dict(
        id="C05", titre="Aucun circuit manager / RH → sécurité pour les collaborateurs sur le départ ou en conflit",
        domaine="Ressources humaines", controles="P12", scenarios="S4, S5",
        constat=(f"Les signaux humains existent mais restent chez le manager : dans {int(s2.courriel_demission.notna().sum())} cas sur "
                 f"{len(s2)} du scénario 2, la démission a été annoncée par courriel au manager, et "
                 f"{int((s2.jours_usb_apres_demission > 0).sum())} insiders ont continué à copier sur USB ensuite "
                 f"(médiane {fr(s2.jours_usb_apres_demission.median())} jours). Dans les {int(usur.incidents.sum())} cas du scénario 3, "
                 f"l'administrateur avait exprimé ses griefs au manager le jour même. Sur {fr(dep.departs)} départs, aucun "
                 f"événement RH n'est transmis à la sécurité."),
        critere="NIST AC-2(13), PS-4, PS-5 · CERT-4, CERT-13",
        cause="Pas de procédure de signalement ni de rôle des managers dans la prévention ; RH et sécurité cloisonnées.",
        impact="Exfiltration pendant le préavis, sans renforcement de la vigilance au moment le plus risqué.",
        preuve="s5_generalisation.csv, s5_generalisation_detail.csv, annexe_investigations.md (cas B et C)",
        proba=4, j_proba=f"{fr(dep.departs)} départs ; démission connue du manager dans {int(s2.courriel_demission.notna().sum())} cas sur {len(s2)}.",
        impact_note=3, j_impact="Transfert de données sensibles à un concurrent.",
        proba_cible=2, impact_cible=2,
        j_cible=f"Surveillance renforcée pendant le préavis : {fr(s2.jours_usb_apres_demission.median())} jours de marge en médiane."))
    F.append(dict(
        id="C06", titre="Aucune gestion des incidents internes ni retour d'expérience",
        domaine="Gouvernance", controles="Nouveau (non couvert par la matrice)", scenarios="S5",
        constat=(f"Le compte du même manager a été usurpé {int(top.incidents)} fois, du {pd.Timestamp(top.premier):%d/%m/%Y} au "
                 f"{pd.Timestamp(top.dernier):%d/%m/%Y}, selon le même mode opératoire (keylogger puis courriel alarmant à "
                 f"{int(usur.dest_min.min())} – {int(usur.dest_max.max())} destinataires). Rien n'a changé entre les incidents : "
                 f"ni réinitialisation des identifiants, ni recherche de keylogger, ni authentification forte. "
                 f"Les {int(top.incidents)} seuls jours où ce compte ouvre deux sessions sont les jours d'usurpation."),
        critere="ISO 27001 5.24 – 5.27 · NIST IR-4(6), IR-5 · CERT-2",
        cause="Pas de procédure de réponse aux incidents internes, pas d'analyse des causes, pas de suivi des actions correctives.",
        impact="Les mêmes failles sont exploitées à répétition ; la confiance dans les communications internes s'effondre.",
        preuve="s5_usurpation_managers.csv, annexe_investigations.md §5",
        proba=4, j_proba=f"Même mode opératoire répété {int(top.incidents)} fois.",
        impact_note=3, j_impact="Usurpations répétées d'un cadre, désorganisation interne.",
        proba_cible=1, impact_cible=3,
        j_cible="Chaque incident déclenche des mesures correctives qui ferment le mode opératoire."))
    F.append(dict(
        id="C07", titre="Cycle de vie des comptes non synchronisé avec les départs",
        domaine="Accès et privilèges", controles="P01", scenarios="S4, S6",
        constat=(f"{fr(dep.departs)} départs sur la période, dont {fr(dep.itadmins_partis)} administrateurs. Pour "
                 f"{fr(dep.comptes_utilises_apres_retrait_annuaire)} d'entre eux, le compte reste utilisé après le retrait de l'annuaire "
                 f"(médiane {fr(dep.jours_activite_apres_retrait_median)} jours, maximum {fr(dep.jours_activite_apres_retrait_max)}). "
                 f"L'annuaire mensuel ne permet ni de dater un départ, ni de prouver une désactivation le jour même. "
                 f"Aucune activité n'est observée après la dernière journée de travail."),
        critere="ISO 27001 5.18, 6.5 · NIST PS-4, AC-2 · CERT-7, CERT-13",
        cause="Annuaire alimenté mensuellement, sans flux RH → gestion des identités ni revue des comptes.",
        impact="Risque d'accès après départ, notamment pour les administrateurs ; impossibilité de prouver la révocation.",
        preuve="s2_departs_synthese.csv, s2_departs_detail.csv",
        proba=2, j_proba="Aucun accès après le dernier jour observé ; la désactivation n'est cependant pas démontrable.",
        impact_note=4, j_impact=f"{fr(dep.itadmins_partis)} administrateurs partis avec un accès global.",
        proba_cible=1, impact_cible=4,
        j_cible="Flux RH → IAM quotidien et désactivation le jour du départ, immédiate pour les comptes à privilèges."))
    F.append(dict(
        id="C08", titre="Activité hors heures ouvrées non encadrée",
        domaine="Comportement", controles="P04", scenarios="S1, S5",
        constat=(f"{fr(hrs.users_hors_heures)} collaborateurs se connectent hors heures, dont {fr(hrs.users_entre_0h_et_5h)} entre 0 h et 5 h "
                 f"({fr(hrs.logons_hors_heures)} connexions). {fr(usbh.users_copies_hors_heures)} collaborateurs copient des fichiers sur USB hors heures. "
                 f"{int((s1.usb_reference_hors_preparation.eq(0) & s1.connexions_hh_reference.eq(0)).sum())} insiders sur {len(s1)} du scénario 1 "
                 f"n'avaient ni connexion hors heures ni usage USB pendant leurs deux mois de référence, puis ont agi hors heures."),
        critere="NIST AC-2(12), AC-2(11) · CERT-10",
        cause="Aucune restriction horaire ni déclaration d'astreinte ; l'activité nocturne n'est pas qualifiée.",
        impact="Les actes malveillants se déroulent hors de toute supervision humaine.",
        preuve="s2_horaires.csv, s2_usb_hors_heures.csv, s5_generalisation_detail.csv",
        proba=3, j_proba="Activité nocturne courante, utilisée par les insiders du scénario 1.",
        impact_note=2, j_impact="Facteur aggravant, pas une perte en soi.",
        proba_cible=2, impact_cible=2,
        j_cible="Astreintes déclarées ; l'activité nocturne inhabituelle est signalée à l'analyste."))
    F.append(dict(
        id="C09", titre="Postes de travail non durcis : exécutables et logiciels espions sans contrôle",
        domaine="Postes de travail", controles="P09", scenarios="S5",
        constat=(f"{fr(ext.loc['exe', 'copies'])} exécutables ont été copiés via USB par {fr(ext.loc['exe', 'utilisateurs'])} collaborateurs. "
                 f"{fr(spy.domaines_visites)} sites de keyloggers ont été consultés par {fr(spy.utilisateurs)} collaborateurs, et un keylogger a été "
                 f"installé sur le poste d'un manager à {int(usur.incidents.sum())} reprises. Aucun journal d'exécution, d'antivirus ou d'EDR n'existe."),
        critere="ISO 27001 8.1, 8.7, 8.19 · NIST CM-7, SI-3",
        cause="Pas de liste blanche applicative ni d'EDR ; exécution depuis un support amovible autorisée.",
        impact="Installation d'outils d'espionnage et vol d'identifiants, sans détection possible.",
        preuve="s2_usb_extensions.csv, s2_web_categories.csv, s5_usurpation_managers.csv",
        proba=3, j_proba=f"Keylogger installé {int(usur.incidents.sum())} fois.",
        impact_note=3, j_impact="Vol d'identifiants de cadres.",
        proba_cible=1, impact_cible=3,
        j_cible="Liste blanche applicative et EDR : l'installation est bloquée ou détectée."))
    F.append(dict(
        id="C10", titre="Journalisation insuffisante pour prouver une exfiltration ou une usurpation",
        domaine="Journalisation", controles="P10", scenarios="S1 – S6",
        constat=("Les 5 sources de journaux sont cohérentes et corrélables, mais 8 lacunes (J1 – J8) empêchent de prouver les faits : "
                 "le web ne distingue pas consultation et envoi, les périphériques ne sont pas identifiés, les pièces jointes ne sont pas décrites, "
                 "aucun journal d'actions privilégiées ni d'installation logicielle. Dans les investigations, la fuite du cas A n'est pas prouvable "
                 "et l'usurpation du cas C n'est établie que par corrélation."),
        critere="ISO 27001 8.15, 5.28 · NIST AU-2, AU-12 · ISO/IEC 27037",
        cause="Périmètre de journalisation défini sans analyse des besoins d'investigation.",
        impact="Sanction disciplinaire ou action en justice fragilisée faute de preuve recevable.",
        preuve="annexe_dictionnaire_donnees.md (J1 – J8), annexe_investigations.md",
        proba=4, j_proba="Chaque incident se heurte aux mêmes lacunes.",
        impact_note=2, j_impact="N'empêche pas la détection, mais affaiblit les suites données.",
        proba_cible=2, impact_cible=2,
        j_cible="Journaux enrichis (envois web, ID périphérique, pièces jointes, actions privilégiées)."))
    F.append(dict(
        id="C11", titre="Surveillance disproportionnée au regard du RGPD et du droit du travail",
        domaine="Conformité", controles="P13", scenarios="—",
        constat=(f"DATACORP détient un profil de personnalité de chaque collaborateur, journalise le contenu des courriels et des pages web, "
                 f"et conserve ses journaux {fr(retention)} jours. Les profils n'ont aucun pouvoir de détection (AUC "
                 f"{auc_rng}) et les mots-clés des courriels ne distinguent personne "
                 f"(« resignation » chez {fr(noise.loc['Courriels contenant le mot « resignation »'])} % des collaborateurs). "
                 f"Aucune AIPD ni information des salariés et du CSE n'a été fournie."),
        critere="RGPD art. 5, 6, 35 · Code du travail L1121-1, L1222-4, L2312-38 · CNIL (référentiel « gestion du personnel »)",
        cause="Collecte définie sans analyse de nécessité ni de proportionnalité ; DPO non associé.",
        impact="Sanction de la CNIL, contentieux prud'homal, preuves déclarées irrecevables, perte de confiance des salariés.",
        preuve="s4_psychometrie.csv, s5_cas_B_bruit_signaux.csv, s1_inventaire_sources.csv",
        proba=3, j_proba="Plainte d'un salarié ou contrôle CNIL plausibles au vu de la collecte.",
        impact_note=3, j_impact="Amende administrative, irrecevabilité des preuves.",
        proba_cible=1, impact_cible=3,
        j_cible="Données minimisées, conservation ≤ 12 mois, AIPD réalisée et salariés informés."))
    for f in F:
        f["score"] = f["proba"] * f["impact_note"]
        f["niveau"] = level(f["score"])[0]
        f["score_cible"] = f["proba_cible"] * f["impact_cible"]
        f["niveau_cible"] = level(f["score_cible"])[0]
        f["priorite"] = PRIORITY[f["niveau"]]
    return F


# --------------------------------------------------------------------------- recommandations
def build_recommendations() -> list[dict]:
    usb = t("s2_usb_synthese").iloc[0]
    ev3 = t("s3_eval_regles").set_index("detection")
    crit = ev3.loc["Règles critiques (R05, R06, R08)"]
    hyb = t("s4_eval_ueba").set_index("detection").loc["Hybride : critiques + UEBA statistique — 5/jour"]
    R = [
        dict(id="RC01", titre="Activer les règles critiques et traiter leurs alertes le jour même",
             actions=(f"Mettre en production les règles R05 (site de fuite), R06 (keylogger) et R08 (recherche d'emploi puis pic USB) "
                      f"sur les journaux existants. Désigner un analyste et fixer un délai de traitement : le jour même pour une alerte critique. "
                      f"Charge simulée : {fr(round(crit.alertes_par_jour, 1))} alerte par jour pour {int(crit.insiders_detectes_sur_jour_malveillant)} "
                      f"insiders détectés sur 70."),
             constats="C01, C03, C09", porteur="RSSI", effort="Faible", horizon="Quick win", debut=1, fin=3,
             indicateur="100 % des alertes critiques qualifiées en moins de 24 h", ref="NIST SI-4, IR-4(6) · CERT-9"),
        dict(id="RC02", titre="Bloquer les catégories web à haut risque",
             actions=("Filtrer par catégorie au proxy : sites de fuite, keyloggers, forums de piratage, torrents. "
                      "Restreindre le stockage cloud au service approuvé par l'entreprise. Journaliser et signaler les tentatives bloquées."),
             constats="C03, C09", porteur="DSI", effort="Faible", horizon="Quick win", debut=1, fin=3,
             indicateur="0 accès réussi aux catégories bloquées ; exceptions documentées", ref="ISO 27001 8.23 · CERT-12"),
        dict(id="RC03", titre="Créer un circuit de signalement managers / RH → sécurité",
             actions=("Procédure écrite : toute démission, préavis, rupture conventionnelle, conflit ou grief sérieux est signalé "
                      "par la RH à la sécurité. Pendant le préavis : revue de l'activité USB et des envois, seuils de détection abaissés, "
                      "rappel des obligations de confidentialité, entretien de sortie avec restitution des supports. "
                      "Mesure proportionnée, inscrite dans la charte et présentée au CSE."),
             constats="C05", porteur="DRH + RSSI", effort="Faible", horizon="Quick win", debut=1, fin=3,
             indicateur="100 % des départs signalés à la sécurité au plus tard le jour de l'annonce", ref="NIST AC-2(13), PS-4 · CERT-4, CERT-13"),
        dict(id="RC04", titre="Mettre en place la réponse aux incidents internes et le retour d'expérience",
             actions=("Mesures d'urgence : réinitialiser les identifiants des managers dont le compte a été usurpé, rechercher les keyloggers "
                      "sur leurs postes, activer l'authentification forte pour les cadres et les administrateurs. Ensuite : procédure de "
                      "réponse (qualification, préservation des preuves, confinement), analyse des causes et suivi des actions correctives "
                      "pour chaque incident."),
             constats="C06, C04", porteur="RSSI", effort="Faible", horizon="Quick win", debut=1, fin=3,
             indicateur="Retour d'expérience sous 30 jours pour 100 % des incidents ; aucune récidive du même mode opératoire",
             ref="ISO 27001 5.24 – 5.28 · NIST IR-4(6), IR-5"),
        dict(id="RC05", titre="Mettre la surveillance en conformité (RGPD, droit du travail)",
             actions=("Cesser l'usage des profils psychométriques et les supprimer. Arrêter la journalisation du contenu des courriels et "
                      "des pages web. Ramener la conservation des journaux à 12 mois au plus. Réaliser une AIPD, mettre à jour la charte "
                      "informatique, informer les salariés et consulter le CSE avant tout nouveau dispositif."),
             constats="C11", porteur="DPO + DRH", effort="Faible", horizon="Quick win", debut=1, fin=6,
             indicateur="AIPD validée ; profils supprimés ; durée de conservation conforme", ref="RGPD art. 5, 35 · L1121-1, L1222-4"),
        dict(id="RC06", titre="Désactiver les comptes le jour du départ",
             actions=("Flux quotidien RH → gestion des identités. Désactivation le dernier jour de travail, et dès l'annonce du départ "
                      "pour les comptes à privilèges. Revue mensuelle des comptes sans titulaire actif. Date de départ enregistrée."),
             constats="C07", porteur="DSI + DRH", effort="Moyen", horizon="Court terme", debut=2, fin=6,
             indicateur="100 % des comptes désactivés au plus tard à J0 ; 0 compte orphelin à la revue", ref="ISO 27001 5.18, 6.5 · NIST PS-4"),
        dict(id="RC07", titre="Contrôler les supports amovibles",
             actions=(f"Immédiat : bloquer les supports amovibles pour les {fr(usb.effectif_total - usb.users_usb)} collaborateurs qui n'en ont "
                      f"jamais utilisé, et l'exécution de programmes depuis un support amovible pour tous ; ouvrir un processus de dérogation. "
                      f"Sous 6 mois : liste blanche de clés chiffrées, nominatives et fournies par l'entreprise, attribuées sur justification "
                      f"métier ; journalisation de l'identifiant de chaque périphérique."),
             constats="C02, C09, C10", porteur="DSI", effort="Moyen", horizon="Quick win", debut=1, fin=6,
             indicateur="Utilisateurs autorisés limités aux besoins justifiés ; 100 % des périphériques identifiés",
             ref="ISO 27001 7.10 · NIST MP-7 · CERT-12"),
        dict(id="RC08", titre="Encadrer les comptes à privilèges",
             actions=("Comptes d'administration distincts des comptes nominatifs. Bastion (PAM) pour tout accès d'administration. Accès "
                      "aux postes de travail sur ticket. Authentification forte. Journal des actions privilégiées, revu chaque mois."),
             constats="C04", porteur="DSI + RSSI", effort="Élevé", horizon="Court terme", debut=3, fin=9,
             indicateur="100 % des accès d'administration via le bastion ; revue mensuelle réalisée", ref="ISO 27001 8.2 · NIST AC-6 · CERT-8"),
        dict(id="RC09", titre="Durcir les postes de travail",
             actions="Liste blanche applicative ou EDR sur tous les postes ; alerte sur l'installation d'outils de capture de frappe.",
             constats="C09", porteur="DSI", effort="Moyen", horizon="Court terme", debut=3, fin=9,
             indicateur="100 % des postes couverts par l'EDR", ref="ISO 27001 8.1, 8.7, 8.19"),
        dict(id="RC10", titre="Encadrer la messagerie",
             actions=("Bloquer l'accès aux webmails personnels depuis les postes, ou à défaut l'envoi de pièces jointes. Règles DLP "
                      "sur les envois externes de documents sensibles. Alerte sur les envois volumineux vers des messageries grand public."),
             constats="C03", porteur="DSI", effort="Moyen", horizon="Moyen terme", debut=4, fin=9,
             indicateur="Envois de documents sensibles vers l'extérieur bloqués ou justifiés", ref="ISO 27001 5.14, 8.12 · MITRE T1048"),
        dict(id="RC11", titre="Déployer une détection hybride (règles + analyse comportementale)",
             actions=(f"Intégrer les journaux à un SIEM. Compléter les règles critiques par une analyse comportementale explicable, "
                      f"plafonnée à 5 alertes par jour (simulation : {int(hyb.insiders_detectes_sur_jour_malveillant)} insiders sur 70, "
                      f"scénario « départ » repéré en 3 jours en médiane). Période de rodage de 3 mois, retour des analystes sur chaque alerte, "
                      f"exercices red team semestriels pour mesurer le taux de détection."),
             constats="C01, C05", porteur="RSSI", effort="Élevé", horizon="Moyen terme", debut=4, fin=12,
             indicateur="≥ 80 % des scénarios red team détectés pour ≤ 5 alertes par jour", ref="ISO 27001 8.16 · NIST SI-4, AC-2(12) · CERT-10"),
        dict(id="RC12", titre="Compléter la journalisation pour l'investigation",
             actions=("Combler les lacunes J1 – J8 : distinction consultation / envoi sur le web, identifiant des périphériques, nom, taille et "
                      "empreinte des pièces jointes, actions privilégiées, installations logicielles, impressions, événements RH datés. "
                      "Procédure de préservation des preuves."),
             constats="C10", porteur="DSI + RSSI", effort="Moyen", horizon="Moyen terme", debut=6, fin=12,
             indicateur="Lacunes J1 – J8 couvertes ; preuves extraites avec empreinte", ref="ISO 27001 8.15, 5.28 · ISO/IEC 27037"),
        dict(id="RC13", titre="Classifier les données et protéger les plus sensibles",
             actions="Politique de classification, marquage des documents sensibles, règles DLP adaptées au niveau de classification.",
             constats="C02, C03", porteur="Métiers + RSSI", effort="Élevé", horizon="Moyen terme", debut=6, fin=18,
             indicateur="Données sensibles des métiers prioritaires classifiées et couvertes par la DLP", ref="ISO 27001 5.12, 5.13, 8.12"),
        dict(id="RC14", titre="Encadrer l'activité hors heures",
             actions=("Déclarer les astreintes et les profils travaillant de nuit. Signaler à l'analyste l'activité nocturne inhabituelle "
                      "(sans blocage). Restreindre les connexions nocturnes pour les profils qui n'en ont pas besoin."),
             constats="C08", porteur="RSSI + managers", effort="Faible", horizon="Moyen terme", debut=6, fin=9,
             indicateur="Activité nocturne justifiée par une astreinte ou qualifiée par l'analyste", ref="NIST AC-2(11), AC-2(12)"),
        dict(id="RC15", titre="Formaliser un programme de gestion de la menace interne",
             actions=("Sponsor à la direction générale. Comité pluridisciplinaire (RSSI, DRH, DPO, juridique, représentants des managers). "
                      "Politique et charte révisées, présentées au CSE. Sensibilisation de tous les collaborateurs, et formation des managers "
                      "à reconnaître et remonter les signaux. Indicateurs suivis chaque trimestre. Vérification des points P14 – P16."),
             constats="C01, C05, C06, C11", porteur="Direction générale", effort="Moyen", horizon="Programme", debut=1, fin=24,
             indicateur="Comité réuni chaque trimestre ; 100 % des managers formés ; maturité ≥ 3 sur 5 à 24 mois",
             ref="NIST PM-12 · CERT-2, CERT-6 · ISO 27001 5.1, 6.3"),
    ]
    return R


# --------------------------------------------------------------------------- figures
def fig_risk_map(F: list[dict]) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 6), sharey=True)
    for ax, (pcol, icol, title) in zip(axes, [("proba", "impact_note", "Aujourd'hui"),
                                              ("proba_cible", "impact_cible", "Après la feuille de route (cible)")]):
        for p in range(1, 5):
            for i in range(1, 5):
                _, bg, _ = level(p * i)
                ax.add_patch(plt.Rectangle((i - 0.5, p - 0.5), 1, 1, color="#" + bg, alpha=0.55, lw=0))
                ax.text(i + 0.42, p - 0.42, str(p * i), ha="right", va="bottom", fontsize=7, color="dimgrey")
        cells: dict[tuple[int, int], list[str]] = {}
        for f in F:
            cells.setdefault((f[pcol], f[icol]), []).append(f["id"])
        for (p, i), ids in cells.items():
            lines = [", ".join(ids[k:k + 2]) for k in range(0, len(ids), 2)]
            ax.text(i, p, "\n".join(lines), ha="center", va="center", fontsize=9.5, fontweight="bold")
        ax.set_xlim(0.5, 4.5)
        ax.set_ylim(0.5, 4.5)
        ax.set_xticks(range(1, 5), [f"{k}\n{v}" for k, v in IMPACT.items()])
        ax.set_yticks(range(1, 5), [f"{v} {k}" for k, v in PROBA.items()])
        ax.set_xlabel("Impact")
        ax.set_title(title)
        ax.set_aspect("equal")
    axes[0].set_ylabel("Probabilité")
    handles = [plt.Rectangle((0, 0), 1, 1, color="#" + bg, alpha=0.55) for _, _, bg, _ in LEVELS]
    fig.legend(handles, [f"{n} ({lo}+)" for lo, n, _, _ in LEVELS], loc="lower center", ncol=4, fontsize=9)
    fig.suptitle("Carte des risques Insider Threat — DATACORP", fontsize=13)
    fig.tight_layout(rect=(0, 0.06, 1, 0.96))
    fig.savefig(OUT_FIGURES / "s6_carte_risques.png", dpi=150)
    plt.close(fig)


HORIZON_COLOR = {"Quick win": "#C00000", "Court terme": "#FF8C00", "Moyen terme": "#2F75B5", "Programme": "#7F7F7F"}


def fig_roadmap(R: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(12, 6.5))
    for k, r in enumerate(R):
        y = len(R) - 1 - k
        ax.barh(y, r["fin"] - r["debut"] + 1, left=r["debut"] - 0.5, color=HORIZON_COLOR[r["horizon"]], alpha=0.85, height=0.6)
        label = f"{r['id']} — {r['titre']}"
        if r["fin"] >= 20:   # barre trop longue : étiquette à l'intérieur
            ax.text(r["debut"] - 0.35, y, label, va="center", fontsize=8, color="white", fontweight="bold")
        else:
            ax.text(r["fin"] + 0.65, y, label, va="center", fontsize=8)
    ax.set_yticks([])
    ax.set_xlim(0.5, 24.5)
    ax.set_xticks(range(1, 25), [f"M{m}" for m in range(1, 25)], fontsize=7.5)
    for m in (3, 6, 12):
        ax.axvline(m + 0.5, color="black", lw=0.8, ls=":")
    for x, lbl in [(2, "Urgence"), (4.5, "Court terme"), (9, "Moyen terme"), (18.5, "Programme / amélioration continue")]:
        ax.text(x, len(R) - 0.2, lbl, ha="center", fontsize=9, fontweight="bold")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in HORIZON_COLOR.values()]
    ax.legend(handles, list(HORIZON_COLOR), loc="upper right", bbox_to_anchor=(1, 0.93), fontsize=8)
    ax.set_ylim(-0.7, len(R) + 0.3)
    ax.set_title("Feuille de route de remédiation (mois après lancement)")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUT_FIGURES / "s6_feuille_de_route.png", dpi=150)
    plt.close(fig)


# --------------------------------------------------------------------------- Excel
FIND_COLS = [
    ("id", "ID", 6), ("titre", "Constat", 30), ("domaine", "Domaine", 14), ("constat", "Constat détaillé (faits)", 60),
    ("critere", "Critère (référentiel)", 24), ("cause", "Cause", 30), ("impact", "Impact", 30), ("preuve", "Preuves (outputs/, livrables/)", 28),
    ("controles", "Contrôles liés", 12), ("scenarios", "Scénarios de menace", 11),
    ("proba", "Probabilité (1-4)", 10), ("j_proba", "Justification probabilité", 28),
    ("impact_note", "Impact (1-4)", 9), ("j_impact", "Justification impact", 28),
    ("score", "Score", 7), ("niveau", "Niveau", 10), ("priorite", "Priorité", 18), ("recommandations", "Recommandations", 14),
    ("proba_cible", "Probabilité cible", 10), ("impact_cible", "Impact cible", 9), ("score_cible", "Score cible", 8),
    ("niveau_cible", "Niveau cible", 10), ("j_cible", "Justification de la cible", 30),
]
REC_COLS = [
    ("id", "ID", 7), ("titre", "Recommandation", 32), ("actions", "Actions", 70), ("constats", "Constats traités", 14),
    ("niveau_max", "Risque traité (max)", 12), ("horizon", "Horizon", 12), ("debut", "Début (mois)", 8), ("fin", "Fin (mois)", 8),
    ("porteur", "Porteur", 16), ("effort", "Effort", 9), ("indicateur", "Indicateur de succès", 36), ("ref", "Référentiels", 24),
]


def fill(cell, bg: str, fg: str = "000000", bold: bool = True) -> None:
    cell.fill = PatternFill("solid", fgColor=bg)
    cell.font = Font(bold=bold, color=fg)


def write_table(ws, cols, rows, start_row: int) -> None:
    for i, (_, label, width) in enumerate(cols, start=1):
        ws.cell(row=start_row, column=i, value=label)
        ws.column_dimensions[get_column_letter(i)].width = width
    style_header(ws, start_row, len(cols))
    for r, row in enumerate(rows, start=start_row + 1):
        for c, (key, _, _) in enumerate(cols, start=1):
            cell = ws.cell(row=r, column=c, value=row.get(key, ""))
            cell.alignment = WRAP
            cell.border = BORDER
    ws.freeze_panes = ws.cell(row=start_row + 1, column=3)


def title(ws, text: str, sub: str) -> None:
    ws["A1"] = text
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = sub
    ws["A2"].font = Font(italic=True, size=9)


SUB = ("Sprint 6 · 6 décembre 2026 · Source : CERT r4.2 (Copyright © 2011 ExactData, LLC, All Rights Reserved). "
       "Chiffres issus de outputs/tables/ ; cotations : jugement d'auditeur justifié dans chaque fiche.")


POINTS_A_CONFIRMER = [
    ("P14", "Programme de gestion de la menace interne", "Existe-t-il une politique, un comité et un responsable désignés ?", "Direction, RSSI"),
    ("P15", "Sensibilisation", "Quel programme de formation existe, avec quel taux de participation ? Les managers sont-ils formés ?", "RSSI, DRH"),
    ("P16", "RH : embauche, confidentialité, discipline", "Contrats, clauses de confidentialité, charte informatique, procédure disciplinaire ?", "DRH, juridique"),
    ("P05", "Supports amovibles", "Une politique d'usage ou une solution de contrôle des périphériques existe-t-elle ?", "DSI"),
    ("P01", "Départs", "Qui déclenche la désactivation des comptes, et dans quel délai ?", "DSI, DRH"),
    ("P13", "Conformité", "Une AIPD a-t-elle été réalisée ? Pourquoi des profils psychométriques sont-ils détenus ?", "DPO"),
    ("C06", "Incidents", "Les courriels alarmants envoyés sous le compte de managers ont-ils été déclarés et analysés ?", "RSSI, Direction"),
]


def build_workbook(F: list[dict], R: list[dict]) -> None:
    wb = Workbook()

    # --- Synthèse
    s = wb.active
    s.title = "Synthèse"
    title(s, "DATACORP — Audit Insider Threat : constats et recommandations", SUB)
    s.append([])
    s.append(["Niveau de risque", "Constats aujourd'hui", "Constats après feuille de route (cible)"])
    style_header(s, s.max_row, 3)
    for _, name, bg, fg in LEVELS:
        s.append([name, sum(f["niveau"] == name for f in F), sum(f["niveau_cible"] == name for f in F)])
        fill(s.cell(row=s.max_row, column=1), bg, fg)
    s.append([])
    s.append(["Constats classés par score"])
    s.cell(row=s.max_row, column=1).font = Font(bold=True, size=12)
    s.append(["ID", "Constat", "Score", "Niveau", "Score cible", "Recommandations"])
    style_header(s, s.max_row, 6)
    for f in sorted(F, key=lambda x: (-x["score"], x["id"])):
        s.append([f["id"], f["titre"], f["score"], f["niveau"], f["score_cible"], f["recommandations"]])
        _, bg, fg = level(f["score"])
        fill(s.cell(row=s.max_row, column=4), bg, fg)
        s.cell(row=s.max_row, column=2).alignment = WRAP
    s.append([])
    s.append(["Mesures immédiates (quick wins, 0 – 3 mois)"])
    s.cell(row=s.max_row, column=1).font = Font(bold=True, size=12)
    for r in R:
        if r["horizon"] == "Quick win":
            s.append([r["id"], r["titre"], "", "", "", r["porteur"]])
            s.cell(row=s.max_row, column=2).alignment = WRAP
    for col, wdt in zip("ABCDEF", (16, 60, 10, 12, 12, 22)):
        s.column_dimensions[col].width = wdt

    # --- Constats
    c = wb.create_sheet("Constats")
    title(c, "Fiches de constats", SUB)
    write_table(c, FIND_COLS, F, 4)
    for r, f in enumerate(F, start=5):
        for col_key, sc in (("niveau", f["score"]), ("niveau_cible", f["score_cible"])):
            idx = [k for k, _, _ in FIND_COLS].index(col_key) + 1
            _, bg, fg = level(sc)
            fill(c.cell(row=r, column=idx), bg, fg)

    # --- Carte des risques
    m = wb.create_sheet("Carte des risques")
    title(m, "Carte des risques (probabilité × impact)", SUB)
    for block, (pcol, icol, label) in enumerate([("proba", "impact_note", "Aujourd'hui"),
                                                  ("proba_cible", "impact_cible", "Cible")]):
        c0 = 1 + block * 7
        m.cell(row=4, column=c0, value=label).font = Font(bold=True, size=12)
        m.cell(row=5, column=c0, value="Probabilité \\ Impact").font = Font(bold=True)
        for i in range(1, 5):
            m.cell(row=5, column=c0 + i, value=f"{i} {IMPACT[i]}").font = Font(bold=True)
        for p in range(4, 0, -1):
            row = 6 + (4 - p)
            m.cell(row=row, column=c0, value=f"{p} {PROBA[p]}").font = Font(bold=True)
            for i in range(1, 5):
                ids = ", ".join(f["id"] for f in F if f[pcol] == p and f[icol] == i)
                cell = m.cell(row=row, column=c0 + i, value=ids)
                _, bg, fg = level(p * i)
                fill(cell, bg, fg)
                cell.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
                cell.border = BORDER
            m.row_dimensions[row].height = 38
        m.column_dimensions[get_column_letter(c0)].width = 20
        for i in range(1, 5):
            m.column_dimensions[get_column_letter(c0 + i)].width = 15
    img = XLImage(str(OUT_FIGURES / "s6_carte_risques.png"))
    img.width, img.height = img.width * 0.55, img.height * 0.55
    m.add_image(img, "A12")

    # --- Recommandations
    rc = wb.create_sheet("Recommandations")
    title(rc, "Recommandations priorisées", SUB)
    write_table(rc, REC_COLS, R, 4)
    idx = [k for k, _, _ in REC_COLS].index("niveau_max") + 1
    for r, rec in enumerate(R, start=5):
        name = rec["niveau_max"]
        bg, fg = next((b, f) for _, n, b, f in LEVELS if n == name)
        fill(rc.cell(row=r, column=idx), bg, fg)

    # --- Feuille de route
    fr_ws = wb.create_sheet("Feuille de route")
    title(fr_ws, "Feuille de route (mois après lancement)", SUB)
    head = ["ID", "Recommandation", "Horizon", "Porteur"] + [f"M{k}" for k in range(1, 25)]
    for i, h in enumerate(head, start=1):
        fr_ws.cell(row=4, column=i, value=h)
    style_header(fr_ws, 4, len(head))
    for r, rec in enumerate(R, start=5):
        for i, v in enumerate([rec["id"], rec["titre"], rec["horizon"], rec["porteur"]], start=1):
            fr_ws.cell(row=r, column=i, value=v).alignment = WRAP
        for mth in range(rec["debut"], rec["fin"] + 1):
            fr_ws.cell(row=r, column=4 + mth).fill = PatternFill("solid", fgColor=HORIZON_COLOR[rec["horizon"]][1:])
    for col, wdt in zip("ABCD", (7, 42, 12, 18)):
        fr_ws.column_dimensions[col].width = wdt
    for k in range(5, 29):
        fr_ws.column_dimensions[get_column_letter(k)].width = 4
    img = XLImage(str(OUT_FIGURES / "s6_feuille_de_route.png"))
    img.width, img.height = img.width * 0.55, img.height * 0.55
    fr_ws.add_image(img, f"A{6 + len(R)}")

    # --- Points à confirmer
    pc = wb.create_sheet("Points à confirmer")
    title(pc, "Points non évaluables à partir des journaux (entretiens requis)", SUB)
    pc.append([])
    pc.append(["Contrôle", "Sujet", "Question à poser", "Interlocuteur"])
    style_header(pc, pc.max_row, 4)
    for row in POINTS_A_CONFIRMER:
        pc.append(list(row))
        for col in range(1, 5):
            pc.cell(row=pc.max_row, column=col).alignment = WRAP
    for col, wdt in zip("ABCD", (10, 34, 70, 18)):
        pc.column_dimensions[col].width = wdt

    # --- Légende
    lg = wb.create_sheet("Légende")
    lg.append(["Note", "Probabilité", "Impact"])
    style_header(lg, 1, 3)
    for k in range(1, 5):
        lg.append([k, PROBA[k], IMPACT[k]])
    lg.append([])
    lg.append(["Score", "Niveau", "Priorité de la recommandation"])
    style_header(lg, lg.max_row, 3)
    for rng, (_, name, bg, fg) in zip(["12 – 16", "8 – 9", "4 – 6", "1 – 3"], LEVELS):
        lg.append([rng, name, PRIORITY[name]])
        fill(lg.cell(row=lg.max_row, column=2), bg, fg)
    lg.append([])
    lg.append(["Scénarios", "S1 USB · S2 Web · S3 Messagerie · S4 Départ · S5 Abus de privilèges / usurpation · S6 Accès après départ"])
    lg.append(["Horizons", "Quick win : 0 – 3 mois · Court terme : < 6 – 9 mois · Moyen terme : 6 – 18 mois · Programme : 24 mois"])
    lg.append(["Note", "Les probabilités sont estimées sur le jeu de données, qui contient une proportion d'insiders "
                       "volontairement élevée (7 %). Elles doivent être recalibrées sur l'historique d'incidents réel de DATACORP."])
    for col, wdt in zip("ABC", (12, 40, 60)):
        lg.column_dimensions[col].width = wdt
    for row in lg.iter_rows(min_row=lg.max_row - 2):
        for cell in row:
            cell.alignment = WRAP

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)


# --------------------------------------------------------------------------- main
def main() -> None:
    F = build_findings()
    R = build_recommendations()
    # Liens constats ↔ recommandations, priorité de chaque recommandation
    by_id = {f["id"]: f for f in F}
    for f in F:
        f["recommandations"] = ", ".join(r["id"] for r in R if f["id"] in r["constats"].split(", "))
    for r in R:
        scores = [by_id[c]["score"] for c in r["constats"].split(", ")]
        r["niveau_max"] = level(max(scores))[0]
    assert all(f["recommandations"] for f in F), "constat sans recommandation"
    # Cohérence avec methodologie.md §4 : un risque critique appelle une mesure immédiate,
    # un risque élevé une mesure lancée dans les 6 mois.
    for f in F:
        recs = [r for r in R if f["id"] in r["constats"].split(", ")]
        if f["niveau"] == "Critique":
            assert any(r["horizon"] == "Quick win" for r in recs), f"{f['id']} : pas de mesure immédiate"
        if f["niveau"] == "Élevé":
            assert any(r["debut"] <= 6 for r in recs), f"{f['id']} : pas de mesure sous 6 mois"

    pd.DataFrame(F).to_csv(OUT_TABLES / "s6_constats.csv", index=False)
    pd.DataFrame(R).to_csv(OUT_TABLES / "s6_recommandations.csv", index=False)
    fig_risk_map(F)
    fig_roadmap(R)
    build_workbook(F, R)
    df = pd.DataFrame(F)
    print(df[["id", "titre", "proba", "impact_note", "score", "niveau", "score_cible", "recommandations"]].to_string(index=False))
    print(f"\nClasseur écrit : {OUT}")


if __name__ == "__main__":
    main()
