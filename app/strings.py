"""Interface texts: (English, French)."""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from abkit.i18n import Lang

UI: dict[str, tuple[str, str]] = {
    "app": ("A/B test analysis", "Analyse de tests A/B"),
    "nav_setup": ("Upload & configure", "Données et configuration"),
    "nav_checks": ("Sanity checks", "Contrôles de validité"),
    "nav_results": ("Results", "Résultats"),
    "nav_report": ("Decision report", "Rapport de décision"),
    "nav_power": ("Power calculator", "Calcul de puissance"),
    "nav_peeking": ("Peeking simulator", "Simulateur de peeking"),
    "sec_analysis": ("Your experiment", "Votre expérience"),
    "sec_tools": ("Tools", "Outils"),
    "current": ("Loaded experiment: {title}", "Expérience chargée : {title}"),
    "none": (
        "Load a demo or a file on the 'Upload & configure' page first.",
        "Chargez d'abord une démo ou un fichier dans la page « Données et configuration ».",
    ),
    "running": ("Running the analysis…", "Analyse en cours…"),
    "error": ("The analysis could not run: {error}", "L'analyse n'a pas pu être lancée : {error}"),
    # Setup
    "source": ("Data source", "Source des données"),
    "src_demo": ("Demo dataset", "Jeu de démonstration"),
    "src_upload": ("My CSV file", "Mon fichier CSV"),
    "demo_pick": ("Demo", "Démo"),
    "load": ("Load this experiment", "Charger cette expérience"),
    "loaded": (
        "Loaded. Continue with the sanity checks.",
        "Chargé. Passez aux contrôles de validité.",
    ),
    "upload": ("CSV file with one row per user", "Fichier CSV avec une ligne par utilisateur"),
    "upload_help": (
        "The file is processed in memory and is not saved by the app. Remove names, emails and other personal data "
        "before uploading.",
        "Le fichier est traité en mémoire et n'est pas enregistré par l'application. Retirez les noms, e-mails et "
        "autres données personnelles avant l'envoi.",
    ),
    "bad_csv": ("This file cannot be read as CSV: {error}", "Ce fichier n'est pas lisible en CSV : {error}"),
    "preview": ("Preview", "Aperçu"),
    "columns": ("Columns", "Colonnes"),
    "group": ("Group", "Groupe"),
    "control": ("Control value", "Valeur du contrôle"),
    "treatment": ("Treatment value", "Valeur du traitement"),
    "metric": ("Primary metric", "Métrique principale"),
    "mtype": ("Metric type", "Type de métrique"),
    "ty_binary": ("Binary (0/1)", "Binaire (0/1)"),
    "ty_continuous": ("Continuous", "Continue"),
    "ty_revenue": ("Revenue (many zeros, long tail)", "Revenu (beaucoup de zéros, longue traîne)"),
    "ty_ratio": ("Ratio (e.g. revenue per session)", "Ratio (ex. revenu par session)"),
    "denominator": ("Denominator column", "Colonne du dénominateur"),
    "lower_better": ("A lower value is better", "Une valeur plus basse est meilleure"),
    "user": ("User ID", "Identifiant utilisateur"),
    "date": ("Date", "Date"),
    "covariate": ("Pre-period covariate (CUPED)", "Covariable pré-test (CUPED)"),
    "segments": ("Segments", "Segments"),
    "segments_help": (
        "Only columns known before the assignment (device, country…).",
        "Uniquement des colonnes connues avant l'affectation (appareil, pays…).",
    ),
    "guardrails": ("Guardrails: must not increase", "Garde-fous : ne doivent pas augmenter"),
    "guardrails_help": (
        "Numeric columns such as refunds, errors or latency. Tolerated harm: 2% relative.",
        "Colonnes numériques comme les remboursements, les erreurs ou la latence. Dégradation tolérée : 2 % relatif.",
    ),
    "no_column": ("(none)", "(aucune)"),
    "plan": ("Plan", "Plan"),
    "plan_help": (
        "Enter the values fixed before the test. Choosing them after seeing the results biases the decision.",
        "Saisissez les valeurs fixées avant le test. Les choisir après avoir vu les résultats biaise la décision.",
    ),
    "baseline": ("Expected control value", "Valeur attendue du contrôle"),
    "sd": ("Expected standard deviation", "Écart-type attendu"),
    "mde": ("Minimum useful effect (absolute)", "Effet minimal utile (absolu)"),
    "share": ("Planned share of the treatment group", "Part prévue du groupe traitement"),
    "analyse": ("Analyse", "Analyser"),
    "pick_metric": (
        "Choose the primary metric to continue.",
        "Choisissez la métrique principale pour continuer.",
    ),
    "one_group": (
        "The group column needs at least two values.",
        "La colonne de groupe doit contenir au moins deux valeurs.",
    ),
    # Checks
    "n_problems": ("{n} failed, {w} warnings", "{n} en échec, {w} avertissements"),
    "all_good": ("All possible checks passed.", "Tous les contrôles possibles sont réussis."),
    "daily": ("Effect by period (not cumulative)", "Effet par période (non cumulé)"),
    "freq_D": ("Day", "Jour"),
    "freq_W": ("Week", "Semaine"),
    "period": ("Period", "Période"),
    # Results
    "cuped": ("Use CUPED", "Utiliser CUPED"),
    "cuped_na": (
        "CUPED needs a pre-period covariate and a metric that is not a ratio.",
        "CUPED nécessite une covariable pré-test et une métrique qui n'est pas un ratio.",
    ),
    "blocked": (
        "A critical check failed. These numbers are shown for diagnosis only.",
        "Un contrôle critique a échoué. Ces chiffres ne servent qu'au diagnostic.",
    ),
    "m_effect": ("Effect", "Effet"),
    "m_prob": ("P(better)", "P(meilleur)"),
    "m_loss": ("Expected loss", "Perte espérée"),
    "m_p": ("p-value", "p-valeur"),
    "side": ("Frequentist and Bayesian, side by side", "Fréquentiste et bayésien, côte à côte"),
    # Report
    "download": ("Download", "Télécharger"),
    "note_lang": (
        "Text written in the experiment config (title, hypothesis, context) keeps its original language.",
        "Les textes saisis dans la configuration (titre, hypothèse, contexte) restent dans leur langue d'origine.",
    ),
    # Power
    "pw_type": ("Metric", "Métrique"),
    "pw_rate": ("Proportion", "Proportion"),
    "pw_mean": ("Mean", "Moyenne"),
    "pw_baseline": ("Baseline rate (%)", "Taux de base (%)"),
    "pw_mde_pp": ("Minimum detectable effect (pp)", "Effet minimal détectable (pt)"),
    "pw_mde": ("Minimum detectable effect", "Effet minimal détectable"),
    "pw_sd": ("Standard deviation", "Écart-type"),
    "pw_rho": (
        "Correlation with a pre-period covariate (CUPED)",
        "Corrélation avec une covariable pré-test (CUPED)",
    ),
    "pw_alpha": ("Alpha (%)", "Alpha (%)"),
    "pw_power": ("Power (%)", "Puissance (%)"),
    "pw_share": ("Treatment share (%)", "Part du traitement (%)"),
    "pw_daily": ("Users per day in the test", "Utilisateurs par jour dans le test"),
    "pw_total": ("Total users", "Utilisateurs au total"),
    "pw_control": ("Control", "Contrôle"),
    "pw_treatment": ("Treatment", "Traitement"),
    "pw_days": ("Duration", "Durée"),
    "pw_days_v": ("{n} days", "{n} jours"),
    "pw_weeks": (
        "Rounded up to whole weeks, so that each weekday counts equally.",
        "Arrondie à des semaines entières, pour que chaque jour de la semaine compte autant.",
    ),
    "pw_table": ("What could be detected after…", "Ce qui serait détectable après…"),
    "pw_week": ("Weeks", "Semaines"),
    "pw_det": ("Minimum detectable effect", "Effet minimal détectable"),
    # Peeking
    "pk_intro": (
        "There is no real effect here: both groups are identical. If you check the test regularly and stop at the "
        "first significant result, how often do you announce a false winner?",
        "Ici, il n'y a aucun effet réel : les deux groupes sont identiques. Si vous regardez le test régulièrement et "
        "vous arrêtez au premier résultat significatif, combien de fois annoncez-vous un faux gagnant ?",
    ),
    "pk_looks": ("Number of looks", "Nombre d'analyses"),
    "pk_users": ("Users per group between two looks", "Utilisateurs par groupe entre deux analyses"),
    "pk_rate": ("Conversion rate (%)", "Taux de conversion (%)"),
    "pk_effect": ("True effect (pp)", "Effet réel (pt)"),
    "pk_effect_help": (
        "Set a value above zero to compare the power of the methods.",
        "Mettez une valeur supérieure à zéro pour comparer la puissance des méthodes.",
    ),
    "pk_method": ("Method", "Méthode"),
    "pk_fpr": ("False positives", "Faux positifs"),
    "pk_power": ("Power", "Puissance"),
    "pk_sample": ("Average sample used", "Échantillon moyen utilisé"),
    "pk_fixed": ("One look at the end", "Une seule analyse à la fin"),
    "pk_naive": ("Naive peeking", "Peeking naïf"),
    "pk_obrien_fleming": ("O'Brien-Fleming boundary", "Borne d'O'Brien-Fleming"),
    "pk_msprt": ("mSPRT (always valid)", "mSPRT (toujours valide)"),
    "pk_result": (
        "Naive peeking gives {rate} of false winners, instead of the promised {alpha}.",
        "Le peeking naïf donne {rate} de faux gagnants, au lieu des {alpha} annoncés.",
    ),
    "pk_note": (
        "Based on {n} simulated experiments: results vary by a few tenths of a point.",
        "Basé sur {n} expériences simulées : les résultats varient de quelques dixièmes de point.",
    ),
}


def lang() -> Lang:
    return st.session_state.get("lang", "en")


def ui(key: str, **values: object) -> str:
    text = UI[key][0 if lang() == "en" else 1]
    return text.format(**values) if values else text


def labels(prefix: str, options: list[str]) -> Callable[[str], str]:
    """A format function whose texts are resolved now, in the current language."""
    texts = {option: ui(f"{prefix}{option}") for option in options}
    return lambda option: texts.get(option, option)
