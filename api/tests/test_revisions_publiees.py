"""Garde-fou de la chaîne Alembic, sans base de données (incident de production du 2026-12-17).

Une révision poussée sur `main` a pu être appliquée en production : son fichier ne se supprime jamais, sinon le
déploiement ne retrouve plus la révision de la base et s'arrête (`conventions/database.md`). La liste ci-dessous ne fait
que grandir : toute nouvelle révision s'y ajoute, aucune n'en sort.
"""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

RACINE = Path(__file__).resolve().parent.parent

REVISIONS_PUBLIEES = frozenset(
    {
        "0001_base_v44",
        "0002_paie_materiel",
        "0003_montants_entiers",
        "0004_nombres_metier_entiers",
        "0005_permission_employee_export",
        "0006_retrait_table_suivi",
        "0007_parametres_vues_libres",
        "0008_retrait_vues_libres",
        "0009_type_salaire_deduit",
        "0010_role_charge_rh",
        "0011_identifiants_canoniques",
        "0012_documents_administratifs",
        "0013_civilite_sans_mademoiselle",
        "0014_parametre_capital_social",
        "0015_fonctions_fautes_frappe",
        "0016_droits_employes",
        "0017_sortie_periode_emploi",
        "0018_sortie_import_paie",
        "0019_departs_dates_embauche",
        "0020_retours_sans_date",
        "0021_forfait_en_stc",
        "0022_motifs_sortie_stc_abandon",
        "0023_observation_stc_abandon",
        "0024_correctifs_audit_sorties",
        "0025_affectation_des_sorties",
        "0026_fonction_abreviation",
        "0027_banques_et_rib",
        "0027_salaire_nul_a_completer",
        "0028_fusion_salaire_zero_accepte",
        "0029_declaration_cnss_par_cycle",
        "0030_charge_rh_sans_paie",
        "0031_fin_declaration_cnss",
        "0032_droits_sortie_documents",
    }
)


def _scripts() -> ScriptDirectory:
    config = Config(str(RACINE / "alembic.ini"))
    config.set_main_option("script_location", str(RACINE / "src" / "staport" / "migrations"))
    return ScriptDirectory.from_config(config)


def test_aucune_revision_publiee_n_a_disparu() -> None:
    presentes = {script.revision for script in _scripts().walk_revisions()}
    manquantes = REVISIONS_PUBLIEES - presentes
    assert not manquantes, f"Révisions publiées supprimées (les vider au lieu de les supprimer) : {sorted(manquantes)}"


def test_toute_nouvelle_revision_est_inscrite_comme_publiee() -> None:
    presentes = {script.revision for script in _scripts().walk_revisions()}
    nouvelles = presentes - REVISIONS_PUBLIEES
    assert not nouvelles, f"Inscrire dans REVISIONS_PUBLIEES : {sorted(nouvelles)}"


def test_la_chaine_a_une_seule_tete_et_va_de_la_base_a_la_tete() -> None:
    scripts = _scripts()
    assert len(scripts.get_heads()) == 1, f"Plusieurs têtes : {scripts.get_heads()} (ajouter une révision de fusion)"
    # Parcourt la chaîne de la base à la tête : lève une erreur si un parent est introuvable.
    assert len(list(scripts.walk_revisions("base", "heads"))) == len(REVISIONS_PUBLIEES)
