from collections.abc import Sequence
from datetime import date
from typing import Any

from pydantic.alias_generators import to_camel
from sqlalchemy import ColumnElement, and_, case, extract, func, or_, select
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from staport.domains.banque.models import Banque
from staport.domains.chantier.carte_filtre import condition_sur_carte
from staport.domains.chantier.models import Chantier
from staport.domains.common.cles import cin_canonique
from staport.domains.common.pagination import Pagination
from staport.domains.common.recherche import ECHAPPEMENT, motif_contient
from staport.domains.equipe.models import Equipe
from staport.domains.function.models import Fonction

from .models import Employee, EmployeeSortie, EmployeeStatut
from .schemas import DimensionEmployes, EmployeeRecherche

_FONCTION = aliased(Fonction)
_CHANTIER = aliased(Chantier)
_EQUIPE = aliased(Equipe)
_BANQUE = aliased(Banque)
# La dernière sortie de chacun, celle de la période que montre la fiche d'un employé sorti.
_SORTIE = (
    select(
        EmployeeSortie.employee_id,
        EmployeeSortie.periode,
        EmployeeSortie.motif,
        EmployeeSortie.date_fin_declaration_cnss,
    )
    .ext(distinct_on(EmployeeSortie.employee_id))
    .order_by(EmployeeSortie.employee_id, EmployeeSortie.periode.desc(), EmployeeSortie.id.desc())
    .subquery("derniere_sortie")
)
_JOINTURES: dict[str, tuple[Any, ColumnElement[bool]]] = {
    "fonction": (_FONCTION, _FONCTION.id == Employee.fonction_id),
    "chantier": (_CHANTIER, _CHANTIER.id == Employee.chantier_id),
    "equipe": (_EQUIPE, _EQUIPE.id == Employee.equipe_id),
    "banque": (_BANQUE, _BANQUE.id == Employee.banque_id),
    # Revenu en poste, un employé n'a plus de sortie en cours : sa ligne n'en montre pas, le tri non plus.
    "sortie": (_SORTIE, and_(_SORTIE.c.employee_id == Employee.id, Employee.statut == EmployeeStatut.INACTIF)),
}
# Nom de tri public (celui du JSON) -> (colonne, jointure externe nécessaire ou None).
_TRIS: dict[str, tuple[Any, str | None]] = {
    "id": (Employee.id, None),
    "version": (Employee.version, None),
    "nomPrenom": (Employee.nom_prenom, None),
    "cin": (Employee.cin, None),
    "dateEmbauche": (Employee.date_embauche, None),
    "dateNaissance": (Employee.date_naissance, None),
    "statut": (Employee.statut, None),
    "salaire": (Employee.salaire, None),
    "typeSalaire": (Employee.type_salaire, None),
    "fonction.abreviation": (_FONCTION.abreviation, "fonction"),
    "chantier.code": (_CHANTIER.code, "chantier"),
    "equipe.libelle": (_EQUIPE.libelle, "equipe"),
    "banque.sigle": (_BANQUE.sigle, "banque"),
    "banque.nom": (_BANQUE.nom, "banque"),
    "rib": (Employee.rib, None),
    "civilite": (Employee.civilite, None),
    "matriculeCnss": (Employee.matricule_cnss, None),
    "dateDeclarationCnss": (Employee.date_declaration_cnss, None),
    "dateFinDeclarationCnss": (_SORTIE.c.date_fin_declaration_cnss, "sortie"),
    "periodeSortie": (_SORTIE.c.periode, "sortie"),
    "motifSortie": (_SORTIE.c.motif, "sortie"),
}
# Le tri accepte toute propriété de l'association (`chantier.designation`, `equipe.code`…), pas seulement
# celles que l'écran utilise : mêmes noms (camelCase des attributs) pour les trois associations.
for _prefixe, _alias in (("fonction", _FONCTION), ("chantier", _CHANTIER), ("equipe", _EQUIPE)):
    for _attribut in sa_inspect(_alias).mapper.column_attrs:
        _TRIS.setdefault(f"{_prefixe}.{to_camel(_attribut.key)}", (getattr(_alias, _attribut.key), _prefixe))
TRIS_PUBLICS = frozenset(_TRIS)
# Noms internes (appels programmatiques, p. ex. outils MCP) acceptés en plus des noms publics.
_ALIAS_INTERNES = {"nom_prenom": "nomPrenom", "date_embauche": "dateEmbauche", "date_naissance": "dateNaissance"}


async def par_id(s: AsyncSession, i: int) -> Employee | None:
    return (await s.execute(select(Employee).where(Employee.id == i))).scalar_one_or_none()


async def existe_cin(s: AsyncSession, cin: str, sauf_id: int | None = None) -> bool:
    q = select(func.count()).select_from(Employee).where(Employee.cin == cin_canonique(cin))
    if sauf_id is not None:
        q = q.where(Employee.id != sauf_id)
    return (await s.execute(q)).scalar_one() > 0


async def existe_rib(s: AsyncSession, rib: str, sauf_id: int | None = None) -> bool:
    q = select(func.count()).select_from(Employee).where(Employee.rib == rib)
    if sauf_id is not None:
        q = q.where(Employee.id != sauf_id)
    return (await s.execute(q)).scalar_one() > 0


async def existe_matricule_cnss(s: AsyncSession, matricule: str, sauf_id: int | None = None) -> bool:
    q = select(func.count()).select_from(Employee).where(Employee.matricule_cnss == matricule)
    if sauf_id is not None:
        q = q.where(Employee.id != sauf_id)
    return (await s.execute(q)).scalar_one() > 0


def _a_declarer() -> ColumnElement[bool]:
    """La règle de `cnss.a_declarer` en SQL."""
    sortie = (
        select(func.max(EmployeeSortie.periode))
        .where(EmployeeSortie.employee_id == Employee.id)
        .correlate(Employee)
        .scalar_subquery()
    )
    declaree = extract("year", Employee.date_declaration_cnss) * 100 + extract("month", Employee.date_declaration_cnss)
    return and_(
        Employee.statut == EmployeeStatut.ACTIF,
        or_(
            Employee.date_declaration_cnss.is_(None),
            Employee.date_declaration_cnss < Employee.date_embauche,
            and_(sortie.is_not(None), declaree <= sortie),
        ),
    )


async def dernieres_sorties(s: AsyncSession, identifiants: Sequence[int]) -> dict[int, int]:
    """Le mois de la dernière sortie de chacun ; absent pour qui n'est jamais sorti."""
    q = (
        select(EmployeeSortie.employee_id, func.max(EmployeeSortie.periode))
        .where(EmployeeSortie.employee_id.in_(identifiants))
        .group_by(EmployeeSortie.employee_id)
    )
    return {i: p for i, p in (await s.execute(q)).all()}


async def derniers_departs(s: AsyncSession, identifiants: Sequence[int]) -> dict[int, tuple[int, str, date | None]]:
    """La dernière sortie de chacun `(mois, motif, fin de déclaration CNSS)` ; absente pour qui n'est jamais sorti."""
    q = select(_SORTIE).where(_SORTIE.c.employee_id.in_(identifiants))
    return {i: (periode, motif, fin) for i, periode, motif, fin in (await s.execute(q)).all()}


def filtres(c: EmployeeRecherche) -> list[ColumnElement[bool]]:
    """Filtres de la recherche, partagés par la liste, l'analyse et les regroupements."""
    f: list[ColumnElement[bool]] = []
    if c.nom_prenom and c.nom_prenom.strip():
        f.append(func.lower(Employee.nom_prenom).like(motif_contient(c.nom_prenom), escape=ECHAPPEMENT))
    if c.cin and c.cin.strip():
        f.append(func.lower(Employee.cin).like(motif_contient(c.cin), escape=ECHAPPEMENT))
    if c.recherche:
        for mot in c.recherche.split():
            motif = motif_contient(mot)
            f.append(
                or_(
                    func.lower(Employee.nom_prenom).like(motif, escape=ECHAPPEMENT),
                    func.lower(Employee.cin).like(motif, escape=ECHAPPEMENT),
                )
            )
    if c.fonction_ids:
        f.append(Employee.fonction_id.in_(c.fonction_ids))
    if c.chantier_ids:
        f.append(Employee.chantier_id.in_(c.chantier_ids))
    if c.sur_carte is not None:
        f.append(condition_sur_carte(Employee.chantier_id, c.sur_carte))
    if c.equipe_ids:
        equipe_filtres: list[ColumnElement[bool]] = []
        if ids := [x for x in c.equipe_ids if x]:
            equipe_filtres.append(Employee.equipe_id.in_(ids))
        if 0 in c.equipe_ids:
            equipe_filtres.append(Employee.equipe_id.is_(None))
        f.append(or_(*equipe_filtres))
    if c.statut is not None:
        f.append(Employee.statut == c.statut)
    if c.matricule_cnss is not None:
        f.append(Employee.matricule_cnss == c.matricule_cnss)
    if c.cnss_a_declarer:
        f.append(_a_declarer())
    if c.banque_ids:
        f.append(Employee.banque_id.in_(c.banque_ids))
    if c.rib_manquant is not None:
        f.append(Employee.rib.is_(None) if c.rib_manquant else Employee.rib.is_not(None))
    if c.salaire_a_completer is not None:
        # Vide ou à 0, le salaire manque (KAN-363).
        f.append(func.coalesce(Employee.salaire, 0) == 0 if c.salaire_a_completer else Employee.salaire > 0)
    return f


async def rechercher(s: AsyncSession, c: EmployeeRecherche, p: Pagination) -> tuple[Sequence[Employee], int]:
    f = filtres(c)
    total = (await s.execute(select(func.count()).select_from(Employee).where(*f))).scalar_one()
    q = select(Employee).where(*f)
    criteres = [(_TRIS[_ALIAS_INTERNES.get(champ, champ)], asc) for champ, asc in p.tri]
    for jointure in dict.fromkeys(j for (_, j), _ in criteres if j):
        cible, condition = _JOINTURES[jointure]
        q = q.outerjoin(cible, condition)
    for (colonne, jointure), asc in criteres:
        sens = colonne.asc() if asc else colonne.desc()
        # Trier par une colonne de la sortie montre d'abord les sortis, dans les deux sens.
        q = q.order_by(sens.nulls_last() if jointure == "sortie" else sens)
    q = q.order_by(Employee.id.asc()).limit(p.taille).offset(p.decalage)
    return (await s.execute(q)).scalars().all(), total


async def regrouper(
    s: AsyncSession, c: EmployeeRecherche, dimension: DimensionEmployes
) -> list[tuple[int | None, str | None, str | None, int, int]]:
    """Effectif et nombre en poste par chantier, équipe, banque ou fonction, comptés par la base (`GROUP BY`), du
    plus grand groupe au plus petit puis par code. Les employés sans chantier, équipe ou banque forment le groupe
    d'identifiant nul."""
    effectif = func.count(Employee.id)
    en_poste = func.sum(case((Employee.statut == EmployeeStatut.ACTIF, 1), else_=0))
    if dimension is DimensionEmployes.CHANTIER:
        colonnes = (Chantier.id, Chantier.code, Chantier.designation)
        q = (
            select(*colonnes, effectif, en_poste)
            .select_from(Employee)
            .outerjoin(Chantier, Chantier.id == Employee.chantier_id)
        )
    elif dimension is DimensionEmployes.EQUIPE:
        colonnes = (Equipe.id, Equipe.code, Equipe.libelle)
        q = (
            select(*colonnes, effectif, en_poste)
            .select_from(Employee)
            .outerjoin(Equipe, Equipe.id == Employee.equipe_id)
        )
    elif dimension is DimensionEmployes.BANQUE:
        colonnes = (Banque.id, Banque.sigle, Banque.nom)
        q = (
            select(*colonnes, effectif, en_poste)
            .select_from(Employee)
            .outerjoin(Banque, Banque.id == Employee.banque_id)
        )
    else:
        colonnes = (Fonction.id, Fonction.abreviation, Fonction.abreviation)
        q = (
            select(*colonnes, effectif, en_poste)
            .select_from(Employee)
            .join(Fonction, Fonction.id == Employee.fonction_id)
        )
    q = q.where(*filtres(c)).group_by(*colonnes).order_by(effectif.desc(), colonnes[1].asc())
    return [(i, code, libelle, int(n), int(a)) for i, code, libelle, n, a in (await s.execute(q)).all()]


async def sorties(s: AsyncSession, employee_id: int | None = None) -> list[tuple[int, int, str]]:
    """Départs enregistrés `(employé, mois, motif)`, du plus ancien au plus récent ; tous, ou ceux d'un employé."""
    q = select(EmployeeSortie.employee_id, EmployeeSortie.periode, EmployeeSortie.motif)
    if employee_id is not None:
        q = q.where(EmployeeSortie.employee_id == employee_id)
    q = q.order_by(EmployeeSortie.periode.asc(), EmployeeSortie.id.asc())
    return [(e, p, m) for e, p, m in (await s.execute(q)).all()]
