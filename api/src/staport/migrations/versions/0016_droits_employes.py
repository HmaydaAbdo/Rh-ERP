"""Droits du domaine Employés : une permission par action, une lecture et une écriture par groupe de champs (KAN-338).

Décisions du propriétaire (2026-12-04) :
- dix-sept permissions créées (actions et groupes de champs, plus la lecture et l'export des écrans Entrants et
  STC / Sortie, voir `domains/employee/droits.py`) ;
- conversion sans perte : chaque rôle et chaque refus individuel reçoit l'équivalent de ce qu'il avait. Consulter donne
  la lecture des Données personnelles et de la CNSS ; Voir la paie donne la lecture de la Rémunération ;
  Créer/modifier donne les actions Créer, Modifier, Sortie, Réembaucher et l'écriture d'Identité, Emploi, Données
  personnelles et CNSS ;
  Modifier la paie donne l'écriture de la Rémunération ; Importer donne aussi l'import des déclarations CNSS ;
- SYSTEM_ADMIN et PAIE_MANAGER (gestionnaire de paie) détiennent toutes les permissions d'Employés, sauf la
  suppression pour PAIE_MANAGER, qui la perd s'il l'avait : la suppression reste à l'administrateur seul ;
- CHARGE_RH (chargé RH) reçoit la gestion des fiches (créer, modifier, sortie, réembaucher, importer les fiches et les
  déclarations CNSS) et tous les groupes sauf la Rémunération, qu'il ne voit plus : ses fiches naissent « Salaire à
  compléter ». Son droit Voir la paie reste pour le domaine Paie (session à venir) ;
- Entrants et STC / Sortie : leur lecture suit « Consulter », leur export suit « Exporter » ; les trois rôles les ont ;
- la Carte (CARTE_READ) et les documents administratifs (DOCUMENT_ADMIN_EDITER) sont ouverts aux trois rôles ;
- EMPLOYEE_WRITE disparaît une fois remplacé (rôles, refus individuels, catalogue).
Les droits restent ensuite administrables dans l'écran Rôles. Tables auditées : révision MIGRATION, lignes `_aud`,
entrées du journal (gabarit de `conventions/database.md`).

Revision ID: 0016_droits_employes
Revises: 0015_fonctions_fautes_frappe
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0016_droits_employes"
down_revision = "0015_fonctions_fautes_frappe"
branch_labels = None
depends_on = None

MIGRATION = "0016_droits_employes"
NOUVELLES = {
    "EMPLOYEE_CREATE": "Créer un employé",
    "EMPLOYEE_UPDATE": "Modifier un employé",
    "EMPLOYEE_SORTIE": "Enregistrer la sortie d'un employé",
    "EMPLOYEE_REEMBAUCHE": "Réembaucher un ancien employé",
    "EMPLOYEE_CNSS_IMPORT": "Importer les déclarations CNSS",
    "EMPLOYEE_IDENTITE_WRITE": "Modifier l'identité (nom, CIN, civilité)",
    "EMPLOYEE_EMPLOI_WRITE": "Modifier l'emploi (embauche, fonction, chantier, équipe)",
    "EMPLOYEE_PERSONNEL_READ": "Voir les données personnelles (naissance, âge)",
    "EMPLOYEE_PERSONNEL_WRITE": "Modifier les données personnelles",
    "EMPLOYEE_REMUNERATION_READ": "Voir la rémunération (salaire et montants)",
    "EMPLOYEE_REMUNERATION_WRITE": "Modifier la rémunération",
    "EMPLOYEE_CNSS_READ": "Voir la déclaration CNSS",
    "EMPLOYEE_CNSS_WRITE": "Modifier la déclaration CNSS",
    "ENTRANT_READ": "Consulter les entrants",
    "ENTRANT_EXPORT": "Exporter les entrants en PDF",
    "SORTIE_READ": "Consulter les STC et sorties",
    "SORTIE_EXPORT": "Exporter les STC et sorties en PDF",
}
# Écrans Entrants et STC / Sortie : leur lecture vient de « Consulter », leur export de « Exporter » (Employés).
MOUVEMENTS_LECTURE = ("ENTRANT_READ", "SORTIE_READ")
MOUVEMENTS_EXPORT = ("ENTRANT_EXPORT", "SORTIE_EXPORT")
TROIS_ROLES = ("SYSTEM_ADMIN", "PAIE_MANAGER", "CHARGE_RH")
# Écrans ouverts aux trois rôles (décision du 2026-12-04) : la Carte et les documents administratifs.
ECRANS_COMMUNS = ("CARTE_READ", "DOCUMENT_ADMIN_EDITER")
ANCIENNE = "EMPLOYEE_WRITE"
GESTION = (
    "EMPLOYEE_CREATE",
    "EMPLOYEE_UPDATE",
    "EMPLOYEE_SORTIE",
    "EMPLOYEE_REEMBAUCHE",
    "EMPLOYEE_IDENTITE_WRITE",
    "EMPLOYEE_EMPLOI_WRITE",
    "EMPLOYEE_PERSONNEL_WRITE",
    "EMPLOYEE_CNSS_WRITE",
)
LECTURES = ("EMPLOYEE_PERSONNEL_READ", "EMPLOYEE_CNSS_READ")
TOUTES = (
    "EMPLOYEE_READ",
    "EMPLOYEE_DELETE",
    "EMPLOYEE_IMPORT",
    "EMPLOYEE_EXPORT",
    *NOUVELLES,
)
SANS_REMUNERATION = "CHARGE_RH"  # décision du 2026-12-04 : seuls l'admin et la paie voient les salaires


def equivalents(role: str, codes: set[str]) -> set[str]:
    """Les nouvelles permissions qu'un rôle reçoit d'après celles qu'il détient (et les décisions par rôle)."""
    ajout: set[str] = set()
    remuneration = role != SANS_REMUNERATION
    if "EMPLOYEE_READ" in codes:
        ajout |= {*LECTURES, *MOUVEMENTS_LECTURE}
    if "EMPLOYEE_EXPORT" in codes:
        ajout |= set(MOUVEMENTS_EXPORT)
        if remuneration and "PAIE_READ" in codes:
            ajout.add("EMPLOYEE_REMUNERATION_READ")
    if ANCIENNE in codes:
        ajout |= set(GESTION)
        if remuneration and "PAIE_WRITE" in codes:
            ajout.add("EMPLOYEE_REMUNERATION_WRITE")
    if "EMPLOYEE_IMPORT" in codes:
        ajout.add("EMPLOYEE_CNSS_IMPORT")
    if role == "SYSTEM_ADMIN":
        ajout |= set(TOUTES)
    elif role == "PAIE_MANAGER":
        ajout |= set(TOUTES) - {"EMPLOYEE_DELETE"}
    elif role == SANS_REMUNERATION:
        ajout |= {*GESTION, *LECTURES, "EMPLOYEE_READ", "EMPLOYEE_IMPORT", "EMPLOYEE_CNSS_IMPORT"}
        ajout |= {*MOUVEMENTS_LECTURE, *MOUVEMENTS_EXPORT}
    if role in TROIS_ROLES:
        ajout |= set(ECRANS_COMMUNS)
    return ajout


def retraits(role: str, codes: set[str]) -> set[str]:
    """Les permissions qu'un rôle perd : l'ancien droit, et ce que les décisions par rôle lui retirent."""
    retire = {ANCIENNE}
    if role in ("PAIE_MANAGER", SANS_REMUNERATION):
        retire.add("EMPLOYEE_DELETE")  # la suppression reste à l'administrateur seul
    if role == SANS_REMUNERATION:
        retire |= {"EMPLOYEE_REMUNERATION_READ", "EMPLOYEE_REMUNERATION_WRITE"}
    return retire & codes


# Refus individuels : un compte privé d'un ancien droit est privé de ses équivalents.
REFUS_EQUIVALENTS = {
    ANCIENNE: GESTION,
    "PAIE_READ": ("EMPLOYEE_REMUNERATION_READ",),
    "PAIE_WRITE": ("EMPLOYEE_REMUNERATION_WRITE",),
    "EMPLOYEE_IMPORT": ("EMPLOYEE_CNSS_IMPORT",),
    "EMPLOYEE_READ": MOUVEMENTS_LECTURE,
    "EMPLOYEE_EXPORT": MOUVEMENTS_EXPORT,
}


def _journal(
    conn: sa.Connection,
    rev: int,
    request_id: str,
    action: str,
    operation: str,
    nombre: int,
    perimetre: dict[str, object],
) -> None:
    conn.execute(
        sa.text("""
        INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat, utilisateur_nom, origine,
                                   request_id, nombre_elements, perimetre, revision_id)
        VALUES (now(), 'OPERATION', :action, :operation, 'SUCCES', 'Système', 'MIGRATION', :request_id, :nombre,
                CAST(:perimetre AS jsonb), :rev)
        """),
        {
            "action": action,
            "operation": operation,
            "request_id": request_id,
            "nombre": nombre,
            "perimetre": json.dumps({"migration": MIGRATION, **perimetre}),
            "rev": rev,
        },
    )


def upgrade() -> None:
    conn = op.get_bind()
    rev, request_id = conn.execute(
        sa.text("""
        INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
        VALUES (now(), NULL, 'Système', 'MIGRATION', gen_random_uuid()::text, NULL)
        RETURNING id, request_id
        """)
    ).one()

    # 1. Catalogue : les dix-sept permissions, créées si elles n'existent pas encore.
    creees = 0
    for code, description in NOUVELLES.items():
        ligne = conn.execute(
            sa.text("""
            INSERT INTO permission (code, description) VALUES (:code, :description)
            ON CONFLICT (code) DO NOTHING RETURNING id, code, description
            """),
            {"code": code, "description": description},
        ).one_or_none()
        if ligne is not None:
            creees += 1
            conn.execute(
                sa.text(
                    "INSERT INTO permission_aud (id, rev, revtype, code, description) "
                    "VALUES (:id, :rev, 0, :code, :description)"
                ),
                {"id": ligne.id, "rev": rev, "code": ligne.code, "description": ligne.description},
            )
    ids = dict(conn.execute(sa.text("SELECT code, id FROM permission")).all())

    # 2. Rôles : les équivalents de leurs droits actuels, puis le retrait de l'ancien droit.
    roles = conn.execute(sa.text("SELECT id, nom, description FROM role ORDER BY id")).all()
    attribuees = retirees = otees = 0
    for role in roles:
        codes = set(
            conn.execute(
                sa.text(
                    "SELECT p.code FROM role_permission rp JOIN permission p ON p.id = rp.permission_id "
                    "WHERE rp.role_id = :r"
                ),
                {"r": role.id},
            ).scalars()
        )
        manquantes = sorted(equivalents(role.nom, codes) - codes)
        for code in manquantes:
            conn.execute(
                sa.text("INSERT INTO role_permission (role_id, permission_id) VALUES (:r, :p)"),
                {"r": role.id, "p": ids[code]},
            )
            conn.execute(
                sa.text(
                    "INSERT INTO role_permission_aud (rev, revtype, role_id, permission_id) VALUES (:rev, 0, :r, :p)"
                ),
                {"rev": rev, "r": role.id, "p": ids[code]},
            )
        retire = sorted(retraits(role.nom, codes))
        for code in retire:
            conn.execute(
                sa.text("DELETE FROM role_permission WHERE role_id = :r AND permission_id = :p"),
                {"r": role.id, "p": ids[code]},
            )
            conn.execute(
                sa.text(
                    "INSERT INTO role_permission_aud (rev, revtype, role_id, permission_id) VALUES (:rev, 2, :r, :p)"
                ),
                {"rev": rev, "r": role.id, "p": ids[code]},
            )
        if manquantes or retire:
            attribuees += len(manquantes)
            retirees += int(ANCIENNE in retire)
            otees += len(retire) - int(ANCIENNE in retire)
            conn.execute(
                sa.text(
                    "INSERT INTO role_aud (id, rev, revtype, nom, description) "
                    "VALUES (:id, :rev, 1, :nom, :description)"
                ),
                {"id": role.id, "rev": rev, "nom": role.nom, "description": role.description},
            )

    # 3. Refus individuels : reportés sur les équivalents, puis l'ancien refus retiré.
    refus = conn.execute(
        sa.text("""
        SELECT upr.utilisateur_id, p.code FROM utilisateur_permission_refusee upr
        JOIN permission p ON p.id = upr.permission_id
        WHERE p.code = ANY(:codes)
        """),
        {"codes": list(REFUS_EQUIVALENTS)},
    ).all()
    comptes: set[int] = set()
    for utilisateur, ancien in refus:
        for code in REFUS_EQUIVALENTS[ancien]:
            ajoute = conn.execute(
                sa.text("""
                INSERT INTO utilisateur_permission_refusee (utilisateur_id, permission_id) VALUES (:u, :p)
                ON CONFLICT DO NOTHING RETURNING permission_id
                """),
                {"u": utilisateur, "p": ids[code]},
            ).scalar_one_or_none()
            if ajoute is not None:
                comptes.add(utilisateur)
                conn.execute(
                    sa.text(
                        "INSERT INTO utilisateur_permission_refusee_aud (rev, revtype, utilisateur_id, permission_id) "
                        "VALUES (:rev, 0, :u, :p)"
                    ),
                    {"rev": rev, "u": utilisateur, "p": ids[code]},
                )
        if ancien == ANCIENNE:
            comptes.add(utilisateur)
            conn.execute(
                sa.text("DELETE FROM utilisateur_permission_refusee WHERE utilisateur_id = :u AND permission_id = :p"),
                {"u": utilisateur, "p": ids[ANCIENNE]},
            )
            conn.execute(
                sa.text(
                    "INSERT INTO utilisateur_permission_refusee_aud (rev, revtype, utilisateur_id, permission_id) "
                    "VALUES (:rev, 2, :u, :p)"
                ),
                {"rev": rev, "u": utilisateur, "p": ids[ANCIENNE]},
            )
    if comptes:
        conn.execute(
            sa.text("""
            INSERT INTO utilisateur_aud (id, rev, revtype, username, email, actif, employee_id)
            SELECT id, :rev, 1, username, email, actif, employee_id FROM utilisateur WHERE id = ANY(:ids)
            """),
            {"rev": rev, "ids": sorted(comptes)},
        )

    # 4. L'ancien droit quitte le catalogue.
    ancienne = conn.execute(
        sa.text("DELETE FROM permission WHERE code = :code RETURNING id, code, description"), {"code": ANCIENNE}
    ).one_or_none()
    if ancienne is not None:
        conn.execute(
            sa.text(
                "INSERT INTO permission_aud (id, rev, revtype, code, description) "
                "VALUES (:id, :rev, 2, :code, :description)"
            ),
            {"id": ancienne.id, "rev": rev, "code": ancienne.code, "description": ancienne.description},
        )

    conn.execute(
        sa.text("""
        INSERT INTO audit_revision_entite (revision_id, entite) VALUES
            (:rev, 'staport.rh.auth.entities.Permission'),
            (:rev, 'staport.rh.auth.entities.Role'),
            (:rev, 'staport.rh.auth.entities.Utilisateur')
        """),
        {"rev": rev},
    )
    _journal(conn, rev, request_id, "PERMISSION_CREATION", "CREATE", creees, {"permissionsCreees": creees})
    _journal(
        conn,
        rev,
        request_id,
        "ROLE_MODIFICATION",
        "UPDATE",
        attribuees + retirees + otees,
        {
            "permissionsAttribuees": attribuees,
            "rolesSansAncienDroit": retirees,
            "permissionsRetirees": otees,
            "comptesRefusReportes": len(comptes),
        },
    )
    _journal(
        conn, rev, request_id, "PERMISSION_SUPPRESSION", "DELETE", int(ancienne is not None), {"permission": ANCIENNE}
    )


def downgrade() -> None:
    """Rien : rétablir l'ancien droit fusionnerait des droits que l'écran Rôles a pu séparer depuis."""
