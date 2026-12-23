"""Base Alembic (scripts SQL V1-V44 puis révisions) sur un vrai PostgreSQL (KAN-212).

Même image PostgreSQL que les autres tests (`conftest.py`). Sans Docker, les tests sont ignorés avec la cause.
"""

from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import BigInteger, Column, Connection, MetaData, String, Table, create_engine, text
from sqlalchemy.engine import make_url

from staport.migrations.deploiement import migrer

RACINE = Path(__file__).resolve().parent.parent
SCRIPTS_V44 = list((RACINE / "src" / "staport" / "migrations" / "base_v44").glob("V*.sql"))

COMPTE_APP = "staport_app"
TETE = "0032_droits_sortie_documents"
MOT_DE_PASSE_APP = "mdp-app-essai"


def _variables_migration(url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    adresse = make_url(url)
    for nom, valeur in {
        "DB_HOST": adresse.host,
        "DB_PORT": str(adresse.port),
        "DB_NAME": adresse.database,
        "DB_MIGRATION_USER": adresse.username,
        "DB_MIGRATION_PASSWORD": adresse.password,
        "DB_USER": "staport_env_test",
        "DB_PASSWORD": MOT_DE_PASSE_APP,
    }.items():
        assert valeur is not None
        monkeypatch.setenv(nom, valeur)


def _config(url: str, compte: str | None = None) -> Config:
    config = Config(str(RACINE / "alembic.ini"))
    config.set_main_option("script_location", str(RACINE / "src" / "staport" / "migrations"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    if compte:
        config.set_main_option("compte_applicatif", compte)
        config.set_main_option("mot_de_passe_applicatif", MOT_DE_PASSE_APP)
    return config


def test_la_base_construit_le_schema_et_les_donnees_de_reference(creer_base: Callable[[str], str]) -> None:
    url = creer_base("neuve")
    command.upgrade(_config(url, COMPTE_APP), "head")
    moteur = create_engine(url)
    with moteur.connect() as c:
        version = c.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert version == TETE
        retiree = text("SELECT count(*) FROM pg_constraint WHERE conname = 'ck_heures_supp_forfait_stc'")
        assert c.execute(retiree).scalar_one() == 0
        tables = set(c.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public'")).scalars())
        assert {"employe", "paie", "heures_supp", "audit_journal", "permission", "role"} <= tables
        titulaires = c.execute(
            text(
                "SELECT r.nom FROM role r JOIN role_permission rp ON rp.role_id = r.id "
                "JOIN permission p ON p.id = rp.permission_id WHERE p.code = 'EMPLOYEE_EXPORT' ORDER BY r.nom"
            )
        ).scalars()
        assert list(titulaires) == ["CHARGE_RH", "PAIE_MANAGER", "SYSTEM_ADMIN"]
        assert c.execute(text("SELECT count(*) FROM permission")).scalar_one() > 0
        assert (
            c.execute(text("SELECT count(*) FROM pg_extension WHERE extname IN ('vector','pgcrypto')")).scalar_one()
            == 2
        )
    moteur.dispose()
    assert len(SCRIPTS_V44) == 44


def test_le_compte_applicatif_ne_peut_pas_reecrire_l_audit(creer_base: Callable[[str], str]) -> None:
    url = creer_base("droits")
    command.upgrade(_config(url, COMPTE_APP), "head")
    appli = make_url(url).set(username=COMPTE_APP, password=MOT_DE_PASSE_APP).render_as_string(hide_password=False)
    moteur = create_engine(appli)
    with moteur.connect() as c:
        assert c.execute(text("SELECT count(*) FROM permission")).scalar_one() > 0
        c.execute(text("DELETE FROM permission WHERE false"))  # table métier : DELETE permis
        with pytest.raises(Exception, match="permission denied"):
            c.execute(text("DELETE FROM audit_journal WHERE false"))
    moteur.dispose()


def test_migration_par_environnement_applique_les_droits(
    creer_base: Callable[[str], str], monkeypatch: pytest.MonkeyPatch
) -> None:
    url = creer_base("droits_env")
    _variables_migration(url, monkeypatch)
    config = Config(str(RACINE / "alembic.ini"))
    config.set_main_option("script_location", str(RACINE / "src" / "staport" / "migrations"))
    command.upgrade(config, "head")
    moteur = create_engine(url)
    with moteur.connect() as connexion:
        assert connexion.execute(
            text("SELECT has_table_privilege('staport_env_test', 'audit_journal', 'INSERT')")
        ).scalar_one()
        assert not connexion.execute(
            text("SELECT has_table_privilege('staport_env_test', 'audit_journal', 'DELETE')")
        ).scalar_one()
    moteur.dispose()


def test_deploiement_sur_base_neuve_et_relance_sont_idempotents(
    creer_base: Callable[[str], str], monkeypatch: pytest.MonkeyPatch
) -> None:
    url = creer_base("deploiement_neuf")
    _variables_migration(url, monkeypatch)
    migrer()
    migrer()
    moteur = create_engine(url)
    with moteur.connect() as connexion:
        assert connexion.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == TETE
        assert connexion.execute(text("SELECT count(*) FROM role")).scalar_one() > 0
        assert connexion.execute(
            text("SELECT has_table_privilege('staport_env_test', 'audit_journal', 'INSERT')")
        ).scalar_one()
    moteur.dispose()


COLONNES_MONTANTS = {
    "employe": ["salaire"],
    "paie": ["salaire_mensuel", "prime_roulage_ordinaire", "prime_roulage_dimanche", "salaire_total"],
    "heures_supp": ["salaire_reference", "s_h", "montant", "stc_dh", "forfait", "net_a_payer"],
}


def _echelles(connexion: Connection) -> set[tuple[str, str, int]]:
    lignes = connexion.execute(
        text(
            "SELECT table_name, column_name, numeric_scale FROM information_schema.columns "
            "WHERE table_name IN ('employe', 'employe_aud', 'paie', 'paie_aud', 'heures_supp', 'heures_supp_aud') "
            "AND numeric_scale IS NOT NULL AND column_name NOT IN ('latitude', 'longitude')"
        )
    )
    return {(table, colonne, echelle) for table, colonne, echelle in lignes}


def test_tous_les_montants_sont_des_entiers_de_dirham_et_le_retour_arriere_rend_les_centimes(
    creer_base: Callable[[str], str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Salaire, bulletin, heures supplémentaires et leurs tables d'audit : plus aucune colonne de montant à centimes."""
    url = creer_base("montants_entiers")
    _variables_migration(url, monkeypatch)
    migrer()
    moteur = create_engine(url)
    with moteur.connect() as connexion:
        echelles = _echelles(connexion)
        for table, colonnes in COLONNES_MONTANTS.items():
            for colonne in colonnes:
                assert (table, colonne, 0) in echelles, (table, colonne)
        for table, colonne in (
            ("paie", "nombre_jours_travailles"),
            ("paie", "jours_recuperation_ouvrable"),
            ("paie", "jours_recuperation_dimanche"),
            ("heures_supp", "p_h"),
        ):
            assert (table, colonne, 0) in echelles, (table, colonne)
        # Les anciennes traces restent append-only et conservent leur échelle historique.
        assert ("paie_aud", "nombre_jours_travailles", 2) in echelles
        assert ("paie_aud", "jours_recuperation_ouvrable", 2) in echelles
        assert ("paie_aud", "jours_recuperation_dimanche", 2) in echelles
        assert ("heures_supp_aud", "p_h", 1) in echelles
        # Expression de conversion de la révision : 0,5 descend, 0,51 monte (HALF_DOWN, comme `arrondir_montant`).
        assert connexion.execute(text("SELECT CEIL(4500.5 - 0.5), CEIL(4500.51 - 0.5), CEIL(0.4 - 0.5)")).one() == (
            4500,
            4501,
            0,
        )
    moteur.dispose()
    config = _config(url)
    command.downgrade(config, "0002_paie_materiel")
    moteur = create_engine(url)
    with moteur.connect() as connexion:
        assert ("employe", "salaire", 2) in _echelles(connexion)
    moteur.dispose()


def test_une_base_de_production_restauree_monte_a_la_derniere_revision_et_perd_l_historique_de_l_ancien_outil(
    creer_base: Callable[[str], str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Base de production restaurée : révision 0004 et table de suivi obsolète encore présente."""
    url = creer_base("deploiement_restaure")
    command.upgrade(_config(url), "0004_nombres_metier_entiers")
    moteur = create_engine(url)
    with moteur.begin() as connexion:
        connexion.execute(text("CREATE TABLE flyway_schema_history (installed_rank int)"))
        roles_avant = connexion.execute(text("SELECT count(*) FROM role")).scalar_one()
    moteur.dispose()
    _variables_migration(url, monkeypatch)
    migrer()
    moteur = create_engine(url)
    with moteur.connect() as connexion:
        assert connexion.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == TETE
        assert connexion.execute(text("SELECT to_regclass('public.flyway_schema_history')")).scalar_one() is None
        # Les rôles existants sont conservés ; seul CHARGE_RH (révision 0010) s'ajoute.
        assert connexion.execute(text("SELECT count(*) FROM role")).scalar_one() == roles_avant + 1
    moteur.dispose()


@pytest.mark.parametrize("revision_en_base", ["0027_salaire_nul_a_completer", "0027_banques_et_rib"])
def test_une_base_arretee_sur_une_des_deux_revisions_0027_monte_et_accepte_un_salaire_de_zero(
    creer_base: Callable[[str], str], monkeypatch: pytest.MonkeyPatch, revision_en_base: str
) -> None:
    """Production du 2026-12-17 : la révision retirée était en base et le déploiement ne la trouvait plus."""
    url = creer_base(f"reprise_{revision_en_base}")
    command.upgrade(_config(url), "0026_fonction_abreviation")
    moteur = create_engine(url)
    if revision_en_base == "0027_banques_et_rib":
        command.upgrade(_config(url), revision_en_base)
    else:
        # Ce que la version d'origine avait laissé en base : la contrainte resserrée et son identifiant.
        with moteur.begin() as c:
            c.execute(text("ALTER TABLE employe DROP CONSTRAINT ck_employe_salaire"))
            c.execute(text("ALTER TABLE employe ADD CONSTRAINT ck_employe_salaire CHECK (salaire > 0)"))
        command.stamp(_config(url), revision_en_base)
    _variables_migration(url, monkeypatch)

    migrer()

    with moteur.begin() as c:
        assert c.execute(text("SELECT version_num FROM alembic_version")).scalars().all() == [TETE]
        assert c.execute(text("SELECT count(*) FROM banque")).scalar_one() == 10
        c.execute(text("INSERT INTO fonction (abreviation) VALUES ('CHEF EQ')"))
        _employe_minimal(c, "ZERO1")
        c.execute(text("UPDATE employe SET salaire = 0, type_salaire = 'MENSUEL' WHERE cin = 'ZERO1'"))
    moteur.dispose()


def test_deploiement_refuse_un_schema_non_vide_sans_historique_alembic(
    creer_base: Callable[[str], str], monkeypatch: pytest.MonkeyPatch
) -> None:
    url = creer_base("deploiement_sans_historique")
    moteur = create_engine(url)
    with moteur.begin() as connexion:
        connexion.execute(text("CREATE TABLE employe (id int)"))
    moteur.dispose()
    _variables_migration(url, monkeypatch)
    with pytest.raises(RuntimeError, match="restauration requise"):
        migrer()
    moteur = create_engine(url)
    with moteur.connect() as connexion:
        assert connexion.execute(text("SELECT to_regclass('public.alembic_version')")).scalar_one() is None
    moteur.dispose()


def test_les_modeles_correspondent_exactement_a_la_base_alembic(creer_base: Callable[[str], str]) -> None:
    """Contrôle de dérive : l'autogénération ne doit proposer aucune différence (modèles migrés vs base réelle)."""
    from staport.migrations.derive import Base, inclure

    url = creer_base("derive")
    command.upgrade(_config(url), "head")
    moteur = create_engine(url)
    with moteur.connect() as c:
        contexte = MigrationContext.configure(c, opts={"include_object": inclure, "compare_type": True})
        differences = compare_metadata(contexte, Base.metadata)
        # Témoin : le contrôle détecte bien une dérive (colonne plus courte que dans la base).
        fausse = MetaData()
        Table("permission", fausse, Column("id", BigInteger, primary_key=True), Column("code", String(10)))
        temoin = compare_metadata(
            MigrationContext.configure(c, opts={"include_object": inclure, "compare_type": True}), fausse
        )
    moteur.dispose()
    assert differences == []
    assert temoin != []


def test_la_revision_0009_corrige_les_types_de_salaire_et_recalcule_les_heures_supp(
    creer_base: Callable[[str], str],
) -> None:
    """5 500 DH « journalier » (S/H 550) et 150 DH « mensuel » reprennent le type du montant ; un type juste reste."""
    url = creer_base("type_salaire_deduit")
    command.upgrade(_config(url), "0008_retrait_vues_libres")
    moteur = create_engine(url)
    with moteur.begin() as c:
        fonction = c.execute(text("INSERT INTO fonction (libelle) VALUES ('Pneumaticien') RETURNING id")).scalar_one()
        chantier = c.execute(text("INSERT INTO chantier (code) VALUES ('C168') RETURNING id")).scalar_one()
        identifiants: dict[str, int] = {}
        for cin, salaire, type_salaire in (
            ("ERR1", 5500, "JOURNALIER"),
            ("ERR2", 150, "MENSUEL"),
            ("OK1", 3000, "MENSUEL"),
        ):
            employe = c.execute(
                text(
                    "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, chantier_id, "
                    "statut, salaire, type_salaire) VALUES (:n, :cin, '1990-01-01', '2020-01-01', :f, :c, 'ACTIF', "
                    ":s, :t) RETURNING id"
                ),
                {"n": cin, "cin": cin, "f": fonction, "c": chantier, "s": salaire, "t": type_salaire},
            ).scalar_one()
            identifiants[cin] = employe
            paie = c.execute(
                text(
                    "INSERT INTO paie (employee_id, periode, fonction_id, chantier_id, nombre_jours_travailles, "
                    "salaire_mensuel, salaire_total) VALUES (:e, 202610, :f, :c, 26, :s, :s) RETURNING id"
                ),
                {"e": employe, "f": fonction, "c": chantier, "s": salaire},
            ).scalar_one()
            taux = salaire // 10 if type_salaire == "JOURNALIER" else round(salaire / 260)
            c.execute(
                text(
                    "INSERT INTO heures_supp (employee_id, paie_id, fonction_id, chantier_id, periode, "
                    "salaire_reference, type_salaire_reference, s_h, p_h, montant, est_stc_ou_sortie, stc_dh, "
                    "forfait, net_a_payer) VALUES (:e, :p, :f, :c, 202610, :s, :t, :sh, 15, :m, false, 0, NULL, :m)"
                ),
                {
                    "e": employe,
                    "p": paie,
                    "f": fonction,
                    "c": chantier,
                    "s": salaire,
                    "t": type_salaire,
                    "sh": taux,
                    "m": taux * 15,
                },
            )
    moteur.dispose()

    command.upgrade(_config(url), "head")

    moteur = create_engine(url)
    with moteur.connect() as c:
        types = dict(c.execute(text("SELECT cin, type_salaire FROM employe")).all())
        assert types == {"ERR1": "MENSUEL", "ERR2": "JOURNALIER", "OK1": "MENSUEL"}
        lignes = {
            cin: ligne
            for cin, *ligne in c.execute(
                text(
                    "SELECT e.cin, h.type_salaire_reference, h.s_h, h.montant, h.net_a_payer, h.version "
                    "FROM heures_supp h JOIN employe e ON e.id = h.employee_id"
                )
            )
        }
        assert lignes["ERR1"] == ["MENSUEL", 21, 315, 315, 1]  # 5 500 / 260 = 21,15 : le cas du CIN Q100000
        assert lignes["ERR2"] == ["JOURNALIER", 15, 225, 225, 1]
        assert lignes["OK1"] == ["MENSUEL", 12, 180, 180, 0]  # intacte
        revision = c.execute(
            text("SELECT count(*) FROM audit_revision WHERE origine = 'MIGRATION' AND utilisateur_nom = 'Système'")
        ).scalar_one()
        assert revision >= 1
        assert c.execute(text("SELECT count(*) FROM employe_aud WHERE revtype = 1")).scalar_one() == 2
        assert c.execute(text("SELECT count(*) FROM heures_supp_aud WHERE revtype = 1")).scalar_one() == 2
        assert (
            c.execute(
                text(
                    "SELECT sum(nombre_elements) FROM audit_journal "
                    "WHERE perimetre ->> 'migration' = '0009_type_salaire_deduit'"
                )
            ).scalar_one()
            == 4
        )
    moteur.dispose()


PERMISSIONS_CHARGE_RH = {
    "ACCUEIL_READ",
    "ACCUEIL_WRITE",
    "CHANTIER_READ",
    "EMPLOYEE_EXPORT",
    "EMPLOYEE_READ",
    "EQUIPE_READ",
    "FUNCTION_READ",
    "HEURES_SUP_READ",
    "IA_UTILISER",
    "PAIE_EXPORT",
    "PAIE_READ",
}


def test_la_revision_0010_cree_le_role_charge_rh_et_le_compte_de_rania_atik(creer_base: Callable[[str], str]) -> None:
    """Rôle en consultation seule, compte sans mot de passe utilisable relié à sa fiche, le tout journalisé."""
    from pwdlib import PasswordHash
    from pwdlib.hashers.argon2 import Argon2Hasher

    url = creer_base("role_charge_rh")
    command.upgrade(_config(url), "0009_type_salaire_deduit")
    moteur = create_engine(url)
    with moteur.begin() as c:
        fonction = c.execute(text("INSERT INTO fonction (libelle) VALUES ('Chargée RH') RETURNING id")).scalar_one()
        chantier = c.execute(text("INSERT INTO chantier (code) VALUES ('SIEGE') RETURNING id")).scalar_one()
        fiche = c.execute(
            text(
                "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, chantier_id, "
                "statut) VALUES ('ATIK RANIA', 'RA1', '1995-01-01', '2024-01-01', :f, :c, 'ACTIF') RETURNING id"
            ),
            {"f": fonction, "c": chantier},
        ).scalar_one()
    moteur.dispose()

    command.upgrade(_config(url), "0010_role_charge_rh")

    moteur = create_engine(url)
    with moteur.connect() as c:
        permissions = set(
            c.execute(
                text(
                    "SELECT p.code FROM role r JOIN role_permission rp ON rp.role_id = r.id "
                    "JOIN permission p ON p.id = rp.permission_id WHERE r.nom = 'CHARGE_RH'"
                )
            ).scalars()
        )
        assert permissions == PERMISSIONS_CHARGE_RH
        compte = c.execute(
            text(
                "SELECT u.id, u.email, u.actif, u.employee_id, u.mot_de_passe_hash, r.nom FROM utilisateur u "
                "JOIN utilisateur_role ur ON ur.utilisateur_id = u.id JOIN role r ON r.id = ur.role_id "
                "WHERE u.username = 'rania.atik'"
            )
        ).one()
        assert (compte.email, compte.actif, compte.employee_id, compte.nom) == (
            "rania.atik@staport-sa.ma",
            True,
            fiche,
            "CHARGE_RH",
        )
        # Empreinte Argon2 valide (la connexion ne plante pas) mais d'un secret que personne ne connaît.
        assert compte.mot_de_passe_hash.startswith("$argon2")
        assert not PasswordHash((Argon2Hasher(),)).verify("", compte.mot_de_passe_hash)
        assert c.execute(
            text("SELECT revtype FROM utilisateur_aud WHERE id = :id"), {"id": compte.id}
        ).scalars().all() == [0]
        assert c.execute(
            text(
                "SELECT count(*) FROM role_permission_aud rpa JOIN role r ON r.id = rpa.role_id "
                "WHERE r.nom = 'CHARGE_RH'"
            )
        ).scalar_one() == len(PERMISSIONS_CHARGE_RH)
        actions = set(
            c.execute(
                text("SELECT action FROM audit_journal WHERE perimetre ->> 'migration' = '0010_role_charge_rh'")
            ).scalars()
        )
        assert actions == {"ROLE_CREATION", "UTILISATEUR_CREATION"}
    moteur.dispose()


def test_la_revision_0030_retire_la_paie_et_les_heures_sup_au_seul_charge_rh(creer_base: Callable[[str], str]) -> None:
    url = creer_base("charge_rh_sans_paie")
    command.upgrade(_config(url), "0029_declaration_cnss_par_cycle")

    def droits() -> dict[str, set[str]]:
        moteur = create_engine(url)
        with moteur.connect() as c:
            lignes = c.execute(
                text(
                    "SELECT r.nom, p.code FROM role r JOIN role_permission rp ON rp.role_id = r.id "
                    "JOIN permission p ON p.id = rp.permission_id"
                )
            ).all()
        moteur.dispose()
        par_role: dict[str, set[str]] = {}
        for nom, code in lignes:
            par_role.setdefault(nom, set()).add(code)
        return par_role

    avant = droits()
    retirees = {"HEURES_SUP_READ", "PAIE_EXPORT", "PAIE_READ"}
    assert retirees <= avant["CHARGE_RH"]

    command.upgrade(_config(url), "0030_charge_rh_sans_paie")

    assert droits() == {**avant, "CHARGE_RH": avant["CHARGE_RH"] - retirees}
    moteur = create_engine(url)
    with moteur.connect() as c:
        journal = c.execute(
            text(
                "SELECT action, nombre_elements, perimetre -> 'permissionsRetirees', revision_id FROM audit_journal "
                "WHERE perimetre ->> 'migration' = '0030_charge_rh_sans_paie'"
            )
        ).one()
        assert tuple(journal)[:3] == ("ROLE_MODIFICATION", 3, sorted(retirees))
        assert (
            c.execute(
                text("SELECT count(*) FROM role_permission_aud WHERE rev = :rev AND revtype = 2"), {"rev": journal[3]}
            ).scalar_one()
            == 3
        )
    moteur.dispose()

    # Rejouée sur un rôle déjà privé de la paie, la révision n'écrit rien de plus.
    command.downgrade(_config(url), "0029_declaration_cnss_par_cycle")
    command.upgrade(_config(url), "head")
    moteur = create_engine(url)
    with moteur.connect() as c:
        assert (
            c.execute(
                text("SELECT count(*) FROM audit_journal WHERE perimetre ->> 'migration' = '0030_charge_rh_sans_paie'")
            ).scalar_one()
            == 1
        )
    moteur.dispose()


def test_la_revision_0032_met_les_regles_d_affichage_en_permissions(creer_base: Callable[[str], str]) -> None:
    url = creer_base("droits_sortie_documents")
    command.upgrade(_config(url), "0031_fin_declaration_cnss")
    moteur = create_engine(url)

    def droits() -> dict[str, set[str]]:
        par_role: dict[str, set[str]] = {}
        with moteur.connect() as c:
            lignes = c.execute(
                text(
                    "SELECT r.nom, p.code FROM role r JOIN role_permission rp ON rp.role_id = r.id "
                    "JOIN permission p ON p.id = rp.permission_id"
                )
            ).all()
        for nom, code in lignes:
            par_role.setdefault(nom, set()).add(code)
        return par_role

    with moteur.begin() as c:
        # Un rôle créé par l'administrateur, qui consulte sans CNSS ni documents, et un compte privé de la CNSS.
        role = c.execute(text("INSERT INTO role (nom, description) VALUES ('LECTEUR', '') RETURNING id")).scalar_one()
        c.execute(
            text("INSERT INTO role_permission SELECT :r, id FROM permission WHERE code = 'EMPLOYEE_READ'"), {"r": role}
        )
        compte = c.execute(
            text(
                "INSERT INTO utilisateur (username, email, mot_de_passe_hash) "
                "VALUES ('essai', 'essai@example.test', 'x') RETURNING id"
            )
        ).scalar_one()
        c.execute(
            text(
                "INSERT INTO utilisateur_permission_refusee (utilisateur_id, permission_id) "
                "SELECT :u, id FROM permission WHERE code = 'EMPLOYEE_CNSS_READ'"
            ),
            {"u": compte},
        )
    avant = droits()

    command.upgrade(_config(url), "0032_droits_sortie_documents")

    sortie, documents = {"EMPLOYEE_SORTIE_READ"}, {"DOCUMENT_TRAVAIL_EDITER"}
    cnss = {"EMPLOYEE_CNSS_READ", "EMPLOYEE_CNSS_WRITE", "EMPLOYEE_CNSS_IMPORT"}
    attendus = {
        **avant,
        "SYSTEM_ADMIN": avant["SYSTEM_ADMIN"] | sortie | documents,
        "PAIE_MANAGER": (avant["PAIE_MANAGER"] - cnss) | sortie | documents,
        "CHARGE_RH": avant["CHARGE_RH"] | documents,
        "LECTEUR": avant["LECTEUR"] | sortie,
    }
    assert droits() == attendus
    with moteur.connect() as c:
        refus = c.execute(
            text(
                "SELECT p.code FROM utilisateur_permission_refusee u JOIN permission p ON p.id = u.permission_id "
                "WHERE u.utilisateur_id = :u ORDER BY p.code"
            ),
            {"u": compte},
        ).scalars()
        assert list(refus) == ["DOCUMENT_TRAVAIL_EDITER", "EMPLOYEE_CNSS_READ"]
        action, nombre, retirees, rev = c.execute(
            text(
                "SELECT action, nombre_elements, perimetre -> 'retirees', revision_id FROM audit_journal "
                "WHERE perimetre ->> 'migration' = '0032_droits_sortie_documents'"
            )
        ).one()
        assert (action, nombre, retirees) == ("ROLE_MODIFICATION", 9, 3)
        historique = c.execute(
            text("SELECT revtype, count(*) FROM role_permission_aud WHERE rev = :rev GROUP BY revtype"), {"rev": rev}
        ).all()
        assert dict(historique) == {0: 6, 2: 3}
    moteur.dispose()


def test_la_revision_0010_reprend_un_role_et_un_compte_deja_crees(creer_base: Callable[[str], str]) -> None:
    """Créés à la main avant la migration : rien n'est dupliqué, il ne manque que les permissions et le rôle."""
    url = creer_base("role_charge_rh_existant")
    command.upgrade(_config(url), "0009_type_salaire_deduit")
    moteur = create_engine(url)
    with moteur.begin() as c:
        role = c.execute(
            text("INSERT INTO role (nom, description) VALUES ('Charge_RH', 'créé à la main') RETURNING id")
        ).scalar_one()
        c.execute(
            text(
                "INSERT INTO role_permission (role_id, permission_id) "
                "SELECT :r, id FROM permission WHERE code = 'EMPLOYEE_READ'"
            ),
            {"r": role},
        )
        c.execute(
            text(
                "INSERT INTO utilisateur (username, email, mot_de_passe_hash) "
                "VALUES ('ratik', 'Rania.Atik@staport-sa.ma', 'x')"
            )
        )
    moteur.dispose()

    command.upgrade(_config(url), "0010_role_charge_rh")

    moteur = create_engine(url)
    with moteur.connect() as c:
        assert c.execute(text("SELECT count(*) FROM role WHERE UPPER(nom) = 'CHARGE_RH'")).scalar_one() == 1
        assert c.execute(text("SELECT count(*) FROM utilisateur")).scalar_one() == 1
        assert (
            c.execute(
                text(
                    "SELECT r.nom FROM utilisateur u JOIN utilisateur_role ur ON ur.utilisateur_id = u.id "
                    "JOIN role r ON r.id = ur.role_id WHERE u.username = 'ratik'"
                )
            ).scalar_one()
            == "Charge_RH"
        )
        assert c.execute(
            text("SELECT count(*) FROM role_permission WHERE role_id = :r"), {"r": role}
        ).scalar_one() == len(PERMISSIONS_CHARGE_RH)
        assert (
            c.execute(text("SELECT count(*) FROM role_permission_aud WHERE role_id = :r"), {"r": role}).scalar_one()
            == len(PERMISSIONS_CHARGE_RH) - 1
        )
    moteur.dispose()


def test_la_revision_0011_fusionne_les_doublons_et_pose_les_identifiants_canoniques(
    creer_base: Callable[[str], str],
) -> None:
    """Cas réels du 06/11/2026 (KAN-319) : CIN avec espace, CIN abîmé par Excel, fonction à double espace."""
    url = creer_base("identifiants_canoniques")
    command.upgrade(_config(url), "0010_role_charge_rh")
    moteur = create_engine(url)
    with moteur.begin() as c:
        f_ok = c.execute(text("INSERT INTO fonction (libelle) VALUES ('OP. COMPACTEUR') RETURNING id")).scalar_one()
        f_dbl = c.execute(text("INSERT INTO fonction (libelle) VALUES ('OP.  COMPACTEUR') RETURNING id")).scalar_one()
        chantier = c.execute(text("INSERT INTO chantier (code) VALUES ('service  mines') RETURNING id")).scalar_one()

        def employe(nom: str, cin: str, statut: str, fonction: int) -> int:
            return c.execute(
                text(
                    "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, chantier_id, "
                    "statut) VALUES (:n, :cin, '1995-08-04', '2025-05-06', :f, :c, :s) RETURNING id"
                ),
                {"n": nom, "cin": cin, "f": fonction, "c": chantier if statut == "ACTIF" else None, "s": statut},
            ).scalar_one()

        def bulletin(employe_id: int, periode: int) -> None:
            c.execute(
                text(
                    "INSERT INTO paie (employee_id, periode, fonction_id, chantier_id, nombre_jours_travailles, "
                    "salaire_mensuel, salaire_total) VALUES (:e, :p, :f, :c, 26, 120, 120)"
                ),
                {"e": employe_id, "p": periode, "f": f_ok, "c": chantier},
            )

        ancien = employe("BENNANI  OMAR", "XY 100200", "INACTIF", f_ok)
        nouveau = employe("BENNANI  OMAR", "XY100200", "ACTIF", f_dbl)
        bulletin(ancien, 202609)
        bulletin(nouveau, 202610)
        c.execute(
            text("INSERT INTO employe_sortie (employee_id, periode, motif) VALUES (:e, 202610, 'NON_PRECISE')"),
            {"e": ancien},
        )
        bon = employe("DIALLO MAMADOU", "900000000001", "INACTIF", f_ok)
        abime = employe("DIALLO MAMADOU", "9.00000E+11", "ACTIF", f_ok)
        bulletin(bon, 202610)
        minuscule = employe("AUTRE", "qw708000", "ACTIF", f_ok)
    moteur.dispose()

    command.upgrade(_config(url), "head")

    moteur = create_engine(url)
    with moteur.connect() as c:
        restants = dict(c.execute(text("SELECT id, cin FROM employe")).all())
        assert restants == {nouveau: "XY100200", abime: "900000000001", minuscule: "QW708000"}
        paies = c.execute(text("SELECT employee_id, periode FROM paie ORDER BY 1, 2")).all()
        assert sorted(paies) == sorted([(nouveau, 202609), (nouveau, 202610), (abime, 202610)])
        assert c.execute(text("SELECT count(*) FROM employe_sortie")).scalar_one() == 0  # faux départ retiré
        assert c.execute(text("SELECT id, abreviation FROM fonction")).all() == [(f_ok, "OP. COMPACTEUR")]
        assert c.execute(text("SELECT fonction_id FROM employe WHERE id = :i"), {"i": nouveau}).scalar_one() == f_ok
        assert c.execute(text("SELECT code FROM chantier")).scalar_one() == "service mines"
        actions = dict(
            c.execute(
                text(
                    "SELECT action, nombre_elements FROM audit_journal "
                    "WHERE perimetre ->> 'migration' = '0011_identifiants_canoniques'"
                )
            ).all()
        )
        assert actions == {
            "EMPLOYE_FUSION": 2,
            "FONCTION_FUSION": 1,
            "EMPLOYE_MODIFICATION": 1,
            "REFERENTIEL_NORMALISATION": 1,
        }
        assert c.execute(text("SELECT count(*) FROM employe_aud WHERE revtype = 2")).scalar_one() == 2
        assert c.execute(text("SELECT count(*) FROM fonction_aud WHERE revtype = 2")).scalar_one() == 1
        valides = dict(
            c.execute(text("SELECT conname, convalidated FROM pg_constraint WHERE conname LIKE 'ck_%_canonique'")).all()
        )
        assert valides == dict.fromkeys(
            (
                "ck_employe_cin_canonique",
                "ck_fonction_abreviation_canonique",  # renommée par 0026
                "ck_fonction_libelle_canonique",  # libellé complet ajouté par 0026
                "ck_equipe_code_canonique",
                "ck_equipe_libelle_canonique",
                "ck_chantier_code_canonique",
            ),
            True,
        )
    with pytest.raises(Exception, match="ck_employe_cin_canonique"), moteur.begin() as c:
        c.execute(text("UPDATE employe SET cin = 'XY 100200' WHERE id = :i"), {"i": nouveau})
    with pytest.raises(Exception, match="ck_fonction_abreviation_canonique"), moteur.begin() as c:
        c.execute(text("INSERT INTO fonction (abreviation) VALUES ('OP.  NOUVEAU')"))
    moteur.dispose()


def test_la_revision_0012_ajoute_la_declaration_cnss_et_la_permission_des_documents(
    creer_base: Callable[[str], str],
) -> None:
    url = creer_base("documents_administratifs")
    command.upgrade(_config(url), "head")
    moteur = create_engine(url)
    with moteur.connect() as c:
        titulaires = c.execute(
            text(
                "SELECT r.nom FROM role r JOIN role_permission rp ON rp.role_id = r.id "
                "JOIN permission p ON p.id = rp.permission_id WHERE p.code = 'DOCUMENT_ADMIN_EDITER' ORDER BY r.nom"
            )
        ).scalars()
        assert list(titulaires) == ["CHARGE_RH", "PAIE_MANAGER", "SYSTEM_ADMIN"]
        for table in ("employe", "employe_aud"):
            colonnes = set(
                c.execute(
                    text("SELECT column_name FROM information_schema.columns WHERE table_name = :t"), {"t": table}
                ).scalars()
            )
            assert {"matricule_cnss", "date_declaration_cnss", "civilite"} <= colonnes
        journal = c.execute(
            text(
                "SELECT action, nombre_elements FROM audit_journal "
                "WHERE perimetre ->> 'migration' = '0012_documents_administratifs'"
            )
        ).one()
        assert tuple(journal) == ("PERMISSION_CREATION", 3)
    with moteur.begin() as c:
        fonction = c.execute(text("INSERT INTO fonction (abreviation) VALUES ('CHAUFFEUR') RETURNING id")).scalar_one()
        c.execute(
            text(
                "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, statut, "
                "matricule_cnss, date_declaration_cnss, civilite) VALUES ('ALAMI YOUSSEF', 'AB123456', '1990-01-01', "
                "'2024-06-01', :f, 'INACTIF', '123456789', '2024-06-01', 'MONSIEUR')"
            ),
            {"f": fonction},
        )
    for invalide in ("matricule_cnss = '12A'", "civilite = 'MR'"):
        with pytest.raises(Exception, match="ck_employe_"), moteur.begin() as c:
            c.execute(text(f"UPDATE employe SET {invalide}"))  # noqa: S608
    moteur.dispose()


def test_la_revision_0013_retire_mademoiselle_et_journalise_les_fiches_corrigees(
    creer_base: Callable[[str], str],
) -> None:
    url = creer_base("civilite_sans_mademoiselle")
    command.upgrade(_config(url), "0012_documents_administratifs")
    moteur = create_engine(url)
    with moteur.begin() as c:
        fonction = c.execute(text("INSERT INTO fonction (libelle) VALUES ('CHAUFFEUR') RETURNING id")).scalar_one()
        employe = c.execute(
            text(
                "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, statut, civilite) "
                "VALUES ('ALAMI SARA', 'AB123456', '1990-01-01', '2024-06-01', :f, 'INACTIF', 'MADEMOISELLE') "
                "RETURNING id"
            ),
            {"f": fonction},
        ).scalar_one()

    command.upgrade(_config(url), "head")

    with moteur.connect() as c:
        assert c.execute(text("SELECT civilite FROM employe WHERE id = :i"), {"i": employe}).scalar_one() == "MADAME"
        assert (
            c.execute(
                text("SELECT civilite FROM employe_aud WHERE id = :i AND revtype = 1"), {"i": employe}
            ).scalar_one()
            == "MADAME"
        )
        journal = c.execute(
            text(
                "SELECT action, nombre_elements FROM audit_journal "
                "WHERE perimetre ->> 'migration' = '0013_civilite_sans_mademoiselle'"
            )
        ).one()
        assert tuple(journal) == ("EMPLOYE_MODIFICATION", 1)
    with pytest.raises(Exception, match="ck_employe_civilite"), moteur.begin() as c:
        c.execute(text("UPDATE employe SET civilite = 'MADEMOISELLE'"))
    moteur.dispose()


def test_la_revision_0015_fusionne_les_fonctions_mal_orthographiees_et_valide_les_garde_fous(
    creer_base: Callable[[str], str],
) -> None:
    """Contrôle des doublons du 30/11/2026 : deux fautes de frappe de la paie dans les fonctions."""
    url = creer_base("fonctions_fautes_frappe")
    command.upgrade(_config(url), "0014_parametre_capital_social")
    moteur = create_engine(url)
    with moteur.begin() as c:

        def fonction(libelle: str) -> int:
            return c.execute(
                text("INSERT INTO fonction (libelle) VALUES (:l) RETURNING id"), {"l": libelle}
            ).scalar_one()

        bonne = fonction("OP. AUTOBETONNIERE")
        mauvaise = fonction("OP. AOUTOBETONNIERE")
        seule = fonction("THECNICIEN DE QUALITÉ")
        chantier = c.execute(text("INSERT INTO chantier (code) VALUES ('C001') RETURNING id")).scalar_one()
        employe = c.execute(
            text(
                "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, chantier_id, "
                "statut) VALUES ('ALAMI YOUSSEF', 'AB123456', '1990-01-01', '2024-06-01', :f, :c, 'ACTIF') RETURNING id"
            ),
            {"f": mauvaise, "c": chantier},
        ).scalar_one()
        c.execute(
            text(
                "INSERT INTO paie (employee_id, periode, fonction_id, chantier_id, nombre_jours_travailles, "
                "salaire_mensuel, salaire_total) VALUES (:e, 202610, :f, :c, 26, 120, 120)"
            ),
            {"e": employe, "f": mauvaise, "c": chantier},
        )

    command.upgrade(_config(url), "head")

    with moteur.connect() as c:
        assert dict(c.execute(text("SELECT id, abreviation FROM fonction")).all()) == {
            bonne: "OP. AUTOBETONNIERE",
            seule: "TECHNICIEN DE QUALITE",
        }
        assert c.execute(text("SELECT fonction_id FROM employe")).scalar_one() == bonne
        assert c.execute(text("SELECT fonction_id FROM paie")).scalar_one() == bonne
        assert c.execute(text("SELECT count(*) FROM fonction_aud WHERE revtype = 2")).scalar_one() == 1
        journal = dict(
            c.execute(
                text(
                    "SELECT action, nombre_elements FROM audit_journal "
                    "WHERE perimetre ->> 'migration' = '0015_fonctions_fautes_frappe'"
                )
            ).all()
        )
        assert journal == {"FONCTION_FUSION": 1, "REFERENTIEL_NORMALISATION": 1}
        assert not c.execute(
            text(
                "SELECT count(*) FROM pg_constraint "
                "WHERE conname LIKE 'ck_%_sans_espaces_exterieurs' AND NOT convalidated"
            )
        ).scalar_one()
    moteur.dispose()


def test_la_revision_0019_date_les_anciens_departs_et_ouvre_les_droits_des_cycles(
    creer_base: Callable[[str], str],
) -> None:
    url = creer_base("departs_dates_embauche")
    command.upgrade(_config(url), "0018_sortie_import_paie")
    moteur = create_engine(url)
    with moteur.begin() as c:
        fonction = c.execute(text("INSERT INTO fonction (libelle) VALUES ('MACON') RETURNING id")).scalar_one()
        chantier = c.execute(text("INSERT INTO chantier (code) VALUES ('C001') RETURNING id")).scalar_one()
        employe = c.execute(
            text(
                "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, statut) "
                "VALUES ('ESSAI UN', 'ZZ000001', '1990-01-01', '2024-01-15', :f, 'INACTIF') RETURNING id"
            ),
            {"f": fonction},
        ).scalar_one()
        c.execute(
            text(
                "INSERT INTO paie (employee_id, periode, fonction_id, chantier_id, nombre_jours_travailles, "
                "salaire_mensuel, salaire_total) VALUES (:e, 202409, :f, :c, 26, 120, 120)"
            ),
            {"e": employe, "f": fonction, "c": chantier},
        )
        # Premier départ : date de la fiche. Deuxième : premier mois payé. Troisième : rien à déduire.
        c.execute(
            text(
                "INSERT INTO employe_sortie (employee_id, periode, motif) "
                "VALUES (:e, 202406, 'STC'), (:e, 202412, 'STC'), (:e, 202503, 'STC')"
            ),
            {"e": employe},
        )

    command.upgrade(_config(url), "0019_departs_dates_embauche")

    with moteur.connect() as c:
        dates = c.execute(text("SELECT periode, date_embauche FROM employe_sortie ORDER BY periode")).all()
        assert [tuple(x) for x in dates] == [(202406, date(2024, 1, 15)), (202412, date(2024, 9, 1)), (202503, None)]
        assert c.execute(text("SELECT count(*) FROM employe_sortie_aud WHERE revtype = 1")).scalar_one() == 2
        droits = c.execute(
            text(
                "SELECT p.code, count(*) FROM role_permission rp JOIN permission p ON p.id = rp.permission_id "
                "WHERE p.code IN ('SORTIE_READ', 'CYCLE_READ', 'SORTIE_EXPORT', 'CYCLE_EXPORT') GROUP BY p.code"
            )
        ).all()
        nombres = dict(droits)
        assert nombres["CYCLE_READ"] == nombres["SORTIE_READ"] > 0
        assert nombres["CYCLE_EXPORT"] == nombres["SORTIE_EXPORT"] > 0
    moteur.dispose()


def test_la_revision_0020_date_les_retours_et_retire_les_departs_qui_n_etaient_qu_une_absence(
    creer_base: Callable[[str], str],
) -> None:
    url = creer_base("retours_sans_date")
    command.upgrade(_config(url), "0019_departs_dates_embauche")
    moteur = create_engine(url)
    with moteur.begin() as c:
        fonction = c.execute(text("INSERT INTO fonction (libelle) VALUES ('MACON') RETURNING id")).scalar_one()
        chantier = c.execute(text("INSERT INTO chantier (code) VALUES ('C001') RETURNING id")).scalar_one()
        identifiants: dict[str, int] = {}
        # CIN : (motif du départ de 2026-08, premier mois repayé)
        for cin, motif, reprise in (
            ("RETOUR1", "STC", 202610),
            ("RETOUR2", "Sortie", 202609),
            ("ABSENT1", "sans motif", 202609),
            ("LONGUE1", "conakry", 202611),
            ("AUTRE01", "Démission", 202609),
            ("PARTI01", "STC", None),
        ):
            employe = c.execute(
                text(
                    "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, chantier_id, "
                    "statut) VALUES (:cin, :cin, '1990-01-01', '2024-01-15', :f, :c, 'ACTIF') RETURNING id"
                ),
                {"cin": cin, "f": fonction, "c": chantier},
            ).scalar_one()
            identifiants[cin] = employe
            c.execute(
                text("INSERT INTO employe_sortie (employee_id, periode, motif) VALUES (:e, 202608, :m)"),
                {"e": employe, "m": motif},
            )
            if reprise is not None:
                c.execute(
                    text(
                        "INSERT INTO paie (employee_id, periode, fonction_id, chantier_id, nombre_jours_travailles, "
                        "salaire_mensuel, salaire_total) VALUES (:e, :p, :f, :c, 26, 120, 120)"
                    ),
                    {"e": employe, "p": reprise, "f": fonction, "c": chantier},
                )

    command.upgrade(_config(url), "head")

    with moteur.connect() as c:
        dates = dict(c.execute(text("SELECT cin, date_embauche FROM employe")).all())
        assert dates["RETOUR1"] == date(2026, 10, 1)
        assert dates["RETOUR2"] == date(2026, 9, 1)
        # Absence, longue absence, autre motif, jamais repayé : la fiche ne bouge pas.
        assert {dates[cin] for cin in ("ABSENT1", "LONGUE1", "AUTRE01", "PARTI01")} == {date(2024, 1, 15)}
        restants = set(c.execute(text("SELECT employee_id FROM employe_sortie")).scalars())
        assert restants == set(identifiants.values()) - {identifiants["ABSENT1"]}
        assert c.execute(text("SELECT count(*) FROM employe_aud WHERE revtype = 1")).scalar_one() == 2
        assert c.execute(text("SELECT count(*) FROM employe_sortie_aud WHERE revtype = 2")).scalar_one() == 1
        journal = dict(
            c.execute(
                text(
                    "SELECT action, nombre_elements FROM audit_journal "
                    "WHERE perimetre ->> 'migration' = '0020_retours_sans_date'"
                )
            ).all()
        )
        assert journal == {"EMPLOYE_MODIFICATION": 2, "EMPLOYE_SORTIE_SUPPRESSION": 1}
    moteur.dispose()


def test_la_revision_0022_ramene_tous_les_motifs_de_sortie_a_stc_ou_abandon(
    creer_base: Callable[[str], str],
) -> None:
    url = creer_base("motifs_stc_abandon")
    command.upgrade(_config(url), "0021_forfait_en_stc")
    moteur = create_engine(url)
    with moteur.begin() as c:
        fonction = c.execute(text("INSERT INTO fonction (libelle) VALUES ('MACON') RETURNING id")).scalar_one()
        chantier = c.execute(text("INSERT INTO chantier (code) VALUES ('C001') RETURNING id")).scalar_one()
        for rang, motif in enumerate(
            ("STC", " stc ", "Sortie", "Absent du fichier", "Démission", "Autre : Mutation", "NON_PRECISE", "Abandon")
        ):
            employe = c.execute(
                text(
                    "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, chantier_id, "
                    "statut) VALUES (:n, :n, '1990-01-01', '2024-01-15', :f, :c, 'ACTIF') RETURNING id"
                ),
                {"n": f"MOTIF{rang}", "f": fonction, "c": chantier},
            ).scalar_one()
            c.execute(
                text("INSERT INTO employe_sortie (employee_id, periode, motif) VALUES (:e, 202608, :m)"),
                {"e": employe, "m": motif},
            )

    command.upgrade(_config(url), "head")

    with moteur.connect() as c:
        motifs = [r[0] for r in c.execute(text("SELECT motif FROM employe_sortie ORDER BY employee_id")).all()]
    assert motifs == ["STC", "STC", "Abandon", "Abandon", "Abandon", "Abandon", "Abandon", "Abandon"]
    moteur.dispose()


def test_la_revision_0024_corrige_la_note_ter_la_sortie_manquante_et_les_dates_de_retour(
    creer_base: Callable[[str], str],
) -> None:
    url = creer_base("correctifs_audit_sorties")
    command.upgrade(_config(url), "0023_observation_stc_abandon")
    moteur = create_engine(url)
    with moteur.begin() as c:
        fonction = c.execute(text("INSERT INTO fonction (libelle) VALUES ('MACON') RETURNING id")).scalar_one()
        chantier = c.execute(text("INSERT INTO chantier (code) VALUES ('C001') RETURNING id")).scalar_one()

        def employe(identifiant: int, cin: str, embauche: str, statut: str) -> None:
            c.execute(
                text(
                    "INSERT INTO employe (id, nom_prenom, cin, date_naissance, date_embauche, fonction_id, "
                    "chantier_id, statut) OVERRIDING SYSTEM VALUE VALUES (:i, :cin, :cin, '1990-01-01', :d, :f, "
                    "CASE WHEN :s = 'ACTIF' THEN :c END, :s)"
                ),
                {"i": identifiant, "cin": cin, "d": embauche, "f": fonction, "c": chantier, "s": statut},
            )

        def bulletin(identifiant: int, periode: int, observation: str | None) -> int:
            return c.execute(
                text(
                    "INSERT INTO paie (employee_id, periode, fonction_id, chantier_id, nombre_jours_travailles, "
                    "salaire_mensuel, salaire_total, observation) "
                    "VALUES (:e, :p, :f, :c, 3, 5500, 635, :o) RETURNING id"
                ),
                {"e": identifiant, "p": periode, "f": fonction, "c": chantier, "o": observation},
            ).scalar_one()

        # 6959 : en poste, bulletin de novembre noté « TER ». 6971 : inactif sans sortie, heures sup à 126 DH.
        employe(6959, "TER0001", "2026-11-20", "ACTIF")
        bulletin(6959, 202611, "TER")
        employe(6971, "SANS001", "2026-11-27", "INACTIF")
        paie_6971 = bulletin(6971, 202611, None)
        c.execute(
            text(
                "INSERT INTO heures_supp (employee_id, paie_id, fonction_id, chantier_id, periode, salaire_reference, "
                "type_salaire_reference, s_h, p_h, montant, est_stc_ou_sortie, stc_dh, net_a_payer) "
                "VALUES (6971, :p, :f, :c, 202611, 5500, 'MENSUEL', 21, 6, 126, false, 0, 126)"
            ),
            {"p": paie_6971, "f": fonction, "c": chantier},
        )
        # 800 : sorti en STC (2026-10), revenu le 2026-11-01, ressorti en Abandon (2026-11) ; la fiche date d'avant.
        employe(800, "DEUX001", "2026-05-05", "INACTIF")
        # 801 : même chose mais la fiche porte déjà la date du dernier retour. 802 : un seul départ, rien à dater.
        employe(801, "DEUX002", "2026-11-01", "INACTIF")
        employe(802, "UNSEUL1", "2026-05-05", "INACTIF")
        for identifiant, premiere, reprise in ((800, 202610, "2026-11-01"), (801, 202610, "2026-11-01")):
            c.execute(
                text(
                    "INSERT INTO employe_sortie (employee_id, periode, motif, date_embauche) VALUES "
                    "(:e, :p, 'STC', '2026-05-05'), (:e, 202611, 'Abandon', :r)"
                ),
                {"e": identifiant, "p": premiere, "r": reprise},
            )
        c.execute(
            text(
                "INSERT INTO employe_sortie (employee_id, periode, motif, date_embauche) VALUES (802, 202610, 'STC', "
                "'2026-05-05')"
            )
        )

    command.upgrade(_config(url), "head")

    with moteur.connect() as c:
        assert c.execute(text("SELECT observation FROM paie WHERE employee_id = 6959")).scalar_one() is None
        sortie = c.execute(
            text("SELECT periode, motif, chantier_id FROM employe_sortie WHERE employee_id = 6971")
        ).one()
        assert (sortie.periode, sortie.motif) == (202611, "STC")
        assert c.execute(text("SELECT observation FROM paie WHERE employee_id = 6971")).scalar_one() == "STC"
        heures = c.execute(
            text("SELECT est_stc_ou_sortie, stc_dh, net_a_payer FROM heures_supp WHERE employee_id = 6971")
        ).one()
        assert (heures.est_stc_ou_sortie, heures.stc_dh, heures.net_a_payer) == (True, 126, 0)
        dates = dict(c.execute(text("SELECT id, date_embauche FROM employe WHERE id IN (800, 801, 802)")).all())
        assert dates == {800: date(2026, 11, 1), 801: date(2026, 11, 1), 802: date(2026, 5, 5)}
        # Rien d'autre ne bouge, et chaque changement est audité.
        assert c.execute(text("SELECT count(*) FROM employe_sortie")).scalar_one() == 6
        assert c.execute(text("SELECT count(*) FROM employe_aud WHERE revtype = 1")).scalar_one() == 1
        assert c.execute(text("SELECT count(*) FROM paie_aud WHERE revtype = 1")).scalar_one() == 2
        assert c.execute(text("SELECT count(*) FROM employe_sortie_aud WHERE revtype = 0")).scalar_one() == 1
        assert c.execute(text("SELECT count(*) FROM heures_supp_aud WHERE revtype = 1")).scalar_one() == 1
        journal = dict(
            c.execute(
                text(
                    "SELECT action, nombre_elements FROM audit_journal "
                    "WHERE perimetre ->> 'migration' = '0024_correctifs_audit_sorties'"
                )
            ).all()
        )
        assert journal == {
            "PAIE_MODIFICATION": 2,
            "EMPLOYE_SORTIE": 1,
            "HEURES_SUP_MODIFICATION": 1,
            "EMPLOYE_MODIFICATION": 1,
        }
    moteur.dispose()


def test_la_revision_0025_reprend_l_affectation_des_sorties_du_bulletin(creer_base: Callable[[str], str]) -> None:
    url = creer_base("affectation_des_sorties")
    command.upgrade(_config(url), "0024_correctifs_audit_sorties")
    moteur = create_engine(url)
    with moteur.begin() as c:
        fonction = c.execute(text("INSERT INTO fonction (libelle) VALUES ('MACON') RETURNING id")).scalar_one()
        ancien, dernier, fixe = (
            c.execute(text("INSERT INTO chantier (code) VALUES (:c) RETURNING id"), {"c": code}).scalar_one()
            for code in ("C001", "C002", "C003")
        )
        equipe = c.execute(text("INSERT INTO equipe (code, libelle) VALUES ('E1', 'E1') RETURNING id")).scalar_one()

        def sorti(cin: str, chantier: int | None) -> int:
            employe = c.execute(
                text(
                    "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, statut) "
                    "VALUES (:n, :n, '1990-01-01', '2026-05-05', :f, 'INACTIF') RETURNING id"
                ),
                {"n": cin, "f": fonction},
            ).scalar_one()
            c.execute(
                text(
                    "INSERT INTO employe_sortie (employee_id, periode, motif, chantier_id) "
                    "VALUES (:e, 202610, 'STC', :c)"
                ),
                {"e": employe, "c": chantier},
            )
            return employe

        def bulletin(employe: int, periode: int, chantier: int, equipe_id: int | None) -> None:
            c.execute(
                text(
                    "INSERT INTO paie (employee_id, periode, fonction_id, chantier_id, equipe_id, "
                    "nombre_jours_travailles, salaire_mensuel, salaire_total) VALUES (:e, :p, :f, :c, :q, 20, 120, 120)"
                ),
                {"e": employe, "p": periode, "f": fonction, "c": chantier, "q": equipe_id},
            )

        # Sans affectation, payé en septembre et octobre : prend octobre. Sans bulletin du mois : prend le dernier.
        mois = sorti("MOIS001", None)
        bulletin(mois, 202609, ancien, None)
        bulletin(mois, 202610, dernier, equipe)
        avant = sorti("AVANT01", None)
        bulletin(avant, 202609, ancien, equipe)
        # Déjà affecté : ne bouge pas. Jamais payé : reste sans affectation.
        affecte = sorti("FIXE001", fixe)
        bulletin(affecte, 202610, dernier, equipe)
        jamais = sorti("JAMAIS1", None)

    command.upgrade(_config(url), "head")

    with moteur.connect() as c:
        lignes = {
            r.employee_id: (r.chantier_id, r.equipe_id)
            for r in c.execute(text("SELECT employee_id, chantier_id, equipe_id FROM employe_sortie")).all()
        }
        assert lignes == {
            mois: (dernier, equipe),
            avant: (ancien, equipe),
            affecte: (fixe, None),
            jamais: (None, None),
        }
        assert c.execute(text("SELECT count(*) FROM employe_sortie_aud WHERE revtype = 1")).scalar_one() == 2
        journal = c.execute(
            text(
                "SELECT action, nombre_elements FROM audit_journal "
                "WHERE perimetre ->> 'migration' = '0025_affectation_des_sorties'"
            )
        ).one()
        assert tuple(journal) == ("EMPLOYE_SORTIE", 2)
    moteur.dispose()


def test_la_revision_0026_renomme_le_libelle_en_abreviation_sans_perte_et_ajoute_un_libelle_facultatif(
    creer_base: Callable[[str], str],
) -> None:
    url = creer_base("fonction_abreviation")
    command.upgrade(_config(url), "0025_affectation_des_sorties")
    moteur = create_engine(url)
    with moteur.begin() as c:
        fonction = c.execute(text("INSERT INTO fonction (libelle) VALUES ('CHEF EQ') RETURNING id")).scalar_one()
        rev = c.execute(
            text(
                "INSERT INTO audit_revision (horodatage, utilisateur_nom, origine) "
                "VALUES (now(), 'x', 'API') RETURNING id"
            )
        ).scalar_one()
        c.execute(
            text("INSERT INTO fonction_aud (id, rev, revtype, libelle) VALUES (:f, :r, 0, 'CHEF EQ')"),
            {"f": fonction, "r": rev},
        )

    command.upgrade(_config(url), "head")

    with moteur.begin() as c:
        assert c.execute(text("SELECT abreviation, libelle, version FROM fonction")).one() == ("CHEF EQ", None, 0)
        assert c.execute(text("SELECT libelle, libelle_complet FROM fonction_aud")).one() == ("CHEF EQ", None)
        c.execute(text("UPDATE fonction SET libelle = 'Chef d''équipe' WHERE id = :f"), {"f": fonction})
        with pytest.raises(Exception, match="uk_fonction_abreviation_normalise"), c.begin_nested():
            c.execute(text("INSERT INTO fonction (abreviation) VALUES ('chef eq')"))
        with pytest.raises(Exception, match="ck_fonction_libelle_canonique"), c.begin_nested():
            c.execute(text("UPDATE fonction SET libelle = ' Chef ' WHERE id = :f"), {"f": fonction})

    command.downgrade(_config(url), "0025_affectation_des_sorties")
    with moteur.connect() as c:
        assert c.execute(text("SELECT libelle FROM fonction")).scalar_one() == "CHEF EQ"


RIB_VALIDE = "111111111111111111111189"  # RIB synthétique : 22 chiffres et leur clé
AUTRE_RIB_VALIDE = "222222222222222222222281"
RIB_CLE_FAUSSE = "111111111111111111111188"


def _employe_minimal(c: Any, cin: str) -> None:
    c.execute(
        text(
            "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, statut) "
            "SELECT 'X ESSAI', :cin, '1990-01-01', '2024-01-01', min(id), 'INACTIF' FROM fonction"
        ),
        {"cin": cin},
    )


def test_la_revision_0027_cree_les_banques_les_droits_et_les_garde_fous_du_rib(
    creer_base: Callable[[str], str],
) -> None:
    url = creer_base("banques_rib")
    command.upgrade(_config(url), "0026_fonction_abreviation")
    moteur = create_engine(url)
    with moteur.begin() as c:
        c.execute(text("INSERT INTO fonction (abreviation) VALUES ('CHEF EQ')"))
    command.upgrade(_config(url), "head")

    with moteur.begin() as c:
        banques = c.execute(text("SELECT sigle, genre_directeur FROM banque ORDER BY id")).all()
        assert len(banques) == 10
        assert dict(banques)["AWB"] == "MONSIEUR"
        assert [genre for sigle, genre in banques if sigle != "AWB"] == [None] * 9
        assert c.execute(text("SELECT count(*) FROM banque_aud WHERE revtype = 0")).scalar_one() == 10
        titulaires = c.execute(
            text(
                "SELECT r.nom FROM role r JOIN role_permission rp ON rp.role_id = r.id "
                "JOIN permission p ON p.id = rp.permission_id WHERE p.code = 'EMPLOYEE_BANQUE_READ' ORDER BY r.nom"
            )
        ).scalars()
        assert list(titulaires) == ["CHARGE_RH", "SYSTEM_ADMIN"]  # pas le gestionnaire de paie
        assert (
            c.execute(
                text(
                    "SELECT count(*) FROM permission WHERE code IN ('BANQUE_READ', 'BANQUE_WRITE', 'BANQUE_DELETE', "
                    "'EMPLOYEE_BANQUE_READ', 'EMPLOYEE_BANQUE_WRITE', 'EMPLOYEE_BANQUE_IMPORT')"
                )
            ).scalar_one()
            == 6
        )
        journal = c.execute(
            text(
                "SELECT action, nombre_elements FROM audit_journal "
                "WHERE perimetre ->> 'migration' = '0027_banques_et_rib'"
            )
        ).one()
        assert journal[0] == "BANQUE_CREATION"
        # La migration n'écrit aucun RIB : seules des colonnes vides s'ajoutent.
        assert c.execute(text("SELECT count(*) FROM employe WHERE rib IS NOT NULL")).scalar_one() == 0
        banque = c.execute(text("SELECT id FROM banque WHERE sigle = 'AWB'")).scalar_one()

    with moteur.begin() as c:
        for cin, rib, motif in (
            ("RIB1", "12345", "ck_employe_rib_(format|cle)"),
            ("RIB2", RIB_CLE_FAUSSE, "ck_employe_rib_cle"),
        ):
            _employe_minimal(c, cin)
            with pytest.raises(Exception, match=motif), c.begin_nested():
                c.execute(
                    text("UPDATE employe SET banque_id = :b, rib = :r WHERE cin = :cin"),
                    {"b": banque, "r": rib, "cin": cin},
                )
        with pytest.raises(Exception, match="ck_employe_banque_avec_rib"), c.begin_nested():
            c.execute(text("UPDATE employe SET banque_id = :b WHERE cin = 'RIB1'"), {"b": banque})
        with pytest.raises(Exception, match="ck_employe_banque_avec_rib"), c.begin_nested():
            c.execute(text("UPDATE employe SET rib = :r WHERE cin = 'RIB1'"), {"r": RIB_VALIDE})
        c.execute(
            text("UPDATE employe SET banque_id = :b, rib = :r WHERE cin = 'RIB1'"), {"b": banque, "r": RIB_VALIDE}
        )
        with pytest.raises(Exception, match="uk_employe_rib"), c.begin_nested():
            c.execute(
                text("UPDATE employe SET banque_id = :b, rib = :r WHERE cin = 'RIB2'"), {"b": banque, "r": RIB_VALIDE}
            )
        c.execute(
            text("UPDATE employe SET banque_id = :b, rib = :r WHERE cin = 'RIB2'"),
            {"b": banque, "r": AUTRE_RIB_VALIDE},
        )
        with pytest.raises(Exception, match="uk_banque_sigle_normalise"), c.begin_nested():
            c.execute(text("INSERT INTO banque (nom, sigle) VALUES ('Autre', 'awb')"))
        with pytest.raises(Exception, match="fk_employe_banque"), c.begin_nested():
            c.execute(text("DELETE FROM banque WHERE id = :b"), {"b": banque})
        c.execute(text("DELETE FROM employe WHERE cin IN ('RIB1', 'RIB2')"))

    command.downgrade(_config(url), "0026_fonction_abreviation")
    with moteur.connect() as c:
        assert c.execute(text("SELECT to_regclass('banque')")).scalar_one() is None
        assert c.execute(text("SELECT count(*) FROM permission WHERE code LIKE '%BANQUE%'")).scalar_one() == 0
    moteur.dispose()


def test_la_revision_0029_aligne_l_embauche_sur_la_declaration_cnss_et_range_celle_d_un_cycle_precedent(
    creer_base: Callable[[str], str],
) -> None:
    url = creer_base("declaration_cnss_par_cycle")
    command.upgrade(_config(url), "0028_fusion_salaire_zero_accepte")
    moteur = create_engine(url)
    with moteur.begin() as c:
        fonction = c.execute(text("INSERT INTO fonction (abreviation) VALUES ('MACON') RETURNING id")).scalar_one()
        chantier = c.execute(text("INSERT INTO chantier (code) VALUES ('C001') RETURNING id")).scalar_one()

        def employe(identifiant: int, embauche: str, declaration: str | None, statut: str = "ACTIF") -> None:
            c.execute(
                text(
                    "INSERT INTO employe (id, nom_prenom, cin, date_naissance, date_embauche, fonction_id, "
                    "chantier_id, statut, matricule_cnss, date_declaration_cnss) OVERRIDING SYSTEM VALUE VALUES "
                    "(:i, 'X ESSAI', :cin, '1990-01-01', :d, :f, CASE WHEN :s = 'ACTIF' THEN :c END, :s, :m, :cnss)"
                ),
                {
                    "i": identifiant,
                    "cin": f"CN{identifiant}",
                    "d": embauche,
                    "f": fonction,
                    "c": chantier,
                    "s": statut,
                    "m": None if declaration is None else str(identifiant),
                    "cnss": declaration,
                },
            )

        def bulletin(identifiant: int, periode: int) -> None:
            c.execute(
                text(
                    "INSERT INTO paie (employee_id, periode, fonction_id, chantier_id, nombre_jours_travailles, "
                    "salaire_mensuel, salaire_total) VALUES (:e, :p, :f, :c, 20, 4000, 4000)"
                ),
                {"e": identifiant, "p": periode, "f": fonction, "c": chantier},
            )

        def sortie(identifiant: int, periode: int, embauche: str) -> None:
            c.execute(
                text(
                    "INSERT INTO employe_sortie (employee_id, periode, motif, date_embauche) VALUES (:e, :p, 'STC', :d)"
                ),
                {"e": identifiant, "p": periode, "d": embauche},
            )

        # 901 : déclaré douze jours avant l'embauche. 902 : en règle. 903 : un bulletin précède le mois de déclaration.
        employe(901, "2026-09-20", "2026-09-08")
        employe(902, "2026-09-01", "2026-09-08")
        employe(903, "2026-11-15", "2026-10-05")
        bulletin(903, 202609)
        # 904 : sorti, déclaré avant l'embauche de la période que sa sortie a close.
        employe(904, "2026-08-20", "2026-08-03", "INACTIF")
        sortie(904, 202610, "2026-08-20")
        # 905 : réembauché, la déclaration date de sa première période, elle-même antérieure à sa première embauche.
        employe(905, "2026-11-02", "2026-03-10")
        sortie(905, 202609, "2026-03-25")
        # 906 : jamais déclaré.
        employe(906, "2026-09-20", None)

    command.upgrade(_config(url), "head")

    with moteur.connect() as c:
        fiches = {
            i: (embauche, declaration)
            for i, embauche, declaration in c.execute(
                text("SELECT id, date_embauche, date_declaration_cnss FROM employe WHERE id BETWEEN 901 AND 906")
            ).all()
        }
        assert fiches == {
            901: (date(2026, 9, 8), date(2026, 9, 8)),
            902: (date(2026, 9, 1), date(2026, 9, 8)),
            903: (date(2026, 9, 1), date(2026, 10, 5)),
            904: (date(2026, 8, 3), date(2026, 8, 3)),
            905: (date(2026, 11, 2), date(2026, 3, 10)),  # la période en cours reste « CNSS à déclarer »
            906: (date(2026, 9, 20), None),
        }
        sorties = {
            i: (embauche, declaration)
            for i, embauche, declaration in c.execute(
                text("SELECT employee_id, date_embauche, date_declaration_cnss FROM employe_sortie")
            ).all()
        }
        assert sorties == {904: (date(2026, 8, 3), None), 905: (date(2026, 3, 10), date(2026, 3, 10))}
        assert c.execute(text("SELECT count(*) FROM employe_aud WHERE revtype = 1")).scalar_one() == 3
        assert c.execute(text("SELECT count(*) FROM employe_sortie_aud WHERE revtype = 1")).scalar_one() == 2
        journal = c.execute(
            text(
                "SELECT action, nombre_elements FROM audit_journal "
                "WHERE perimetre ->> 'migration' = '0029_declaration_cnss_par_cycle'"
            )
        ).all()
        assert [tuple(ligne) for ligne in journal] == [("EMPLOYE_MODIFICATION", 5)]
    command.downgrade(_config(url), "0028_fusion_salaire_zero_accepte")
    command.upgrade(_config(url), "head")
    with moteur.connect() as c:
        # Rejouée sur une base déjà reprise, la révision ne touche plus aucune fiche.
        assert c.execute(text("SELECT count(*) FROM employe_aud WHERE revtype = 1")).scalar_one() == 3
    moteur.dispose()
