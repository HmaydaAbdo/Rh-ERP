from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Table,
)

from staport.domains.audit.api import ChampAudite, EntiteAuditee, registre
from staport.platform.base_de_donnees import Base

from .models import Employee, EmployeeSortie

employee_aud = Table(
    "employe_aud",
    Base.metadata,
    Column("id", BigInteger, primary_key=True),
    Column("rev", BigInteger, ForeignKey("audit_revision.id"), primary_key=True),
    Column("revtype", SmallInteger, nullable=False),
    Column("nom_prenom", String(150)),
    Column("cin", String(30)),
    Column("date_naissance", Date),
    Column("date_embauche", Date),
    Column("fonction_id", BigInteger),
    Column("chantier_id", BigInteger),
    Column("equipe_id", BigInteger),
    Column("salaire", Numeric(10, 2)),
    Column("type_salaire", String(20)),
    Column("statut", String(20)),
    Column("matricule_cnss", String(20)),
    Column("date_declaration_cnss", Date),
    Column("civilite", String(12)),
    Column("banque_id", BigInteger),
    Column("rib", String(24)),
)
Index("idx_employe_aud_rev", employee_aud.c.rev)
registre.enregistrer(
    EntiteAuditee(
        classe=Employee,
        nom="Employee",
        nom_stocke="staport.rh.employee.entities.Employee",
        table_aud=employee_aud,
        champs=tuple(
            ChampAudite(c, c, c)
            for c in (
                "nom_prenom",
                "cin",
                "date_naissance",
                "date_embauche",
                "fonction_id",
                "chantier_id",
                "equipe_id",
                "salaire",
                "type_salaire",
                "statut",
                "matricule_cnss",
                "date_declaration_cnss",
                "civilite",
                "banque_id",
                "rib",
            )
        ),
    )
)


employee_sortie_aud = Table(
    "employe_sortie_aud",
    Base.metadata,
    Column("id", BigInteger, primary_key=True),
    Column("rev", BigInteger, ForeignKey("audit_revision.id"), primary_key=True),
    Column("revtype", SmallInteger, nullable=False),
    Column("employee_id", BigInteger),
    Column("periode", Integer),
    Column("motif", String(255)),
    Column("date_embauche", Date),
    Column("chantier_id", BigInteger),
    Column("equipe_id", BigInteger),
    Column("import_paie", Boolean),
    Column("date_declaration_cnss", Date),
    Column("date_fin_declaration_cnss", Date),
)
Index("idx_employe_sortie_aud_rev", employee_sortie_aud.c.rev)
registre.enregistrer(
    EntiteAuditee(
        classe=EmployeeSortie,
        nom="EmployeeSortie",
        nom_stocke="staport.rh.employee.entities.EmployeeSortie",
        table_aud=employee_sortie_aud,
        champs=tuple(
            ChampAudite(c, c, c)
            for c in (
                "employee_id",
                "periode",
                "motif",
                "date_embauche",
                "chantier_id",
                "equipe_id",
                "import_paie",
                "date_declaration_cnss",
                "date_fin_declaration_cnss",
            )
        ),
    )
)
