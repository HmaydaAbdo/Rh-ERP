import asyncio
from collections.abc import Callable
from datetime import date
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Any, cast

from openpyxl import Workbook, load_workbook
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.chantier.models import Chantier
from staport.domains.common.audit_contexte import Auditeur, TypeOperation
from staport.domains.common.cles import CIN_REGLE, cin_canonique, cin_valide, texte_canonique
from staport.domains.common.montant import arrondir_montant
from staport.domains.employee.assistants import (
    autoriser_creation,
    autoriser_mise_a_jour,
    autoriser_retour,
    autoriser_sortie,
)
from staport.domains.employee.comptes import ComptesEmploye
from staport.domains.employee.doublons import fiches_proches
from staport.domains.employee.droits import DroitsEmploye, Groupe
from staport.domains.employee.models import Employee, EmployeeSortie, EmployeeStatut
from staport.domains.employee.periodes import embauche_attendue
from staport.domains.employee.periodes import mois as mois_du_jour
from staport.domains.equipe.models import Equipe
from staport.domains.function.models import Fonction

from .exceptions import ErreurImportPaie, raison_avant_embauche
from .fiche_employe import motif_du_depart
from .models import Paie
from .observation import MOTIF_ABANDON, MOTIFS_SORTIE, est_sortie, motif_de_observation, normaliser_observation
from .periode import afficher_periode, mois_precedent, mois_suivant
from .reprise import reprises
from .schemas import (
    PaieImportAnalyse,
    PaieImportChamp,
    PaieImportChantierCloture,
    PaieImportCinInconnu,
    PaieImportControlePeriode,
    PaieImportCorrections,
    PaieImportDecisionsEquipe,
    PaieImportDepart,
    PaieImportDeparts,
    PaieImportEcart,
    PaieImportErreur,
    PaieImportFonctionACreer,
    PaieImportReprise,
    PaieImportResult,
    PaieImportRetour,
)

COLONNE_CIN = 2
COLONNES_CODES = (1, 11, 12)  # fonction, chantier, équipe


# Refus par défaut : sans droits transmis, aucun départ ni retour ne peut être confirmé.
SANS_DROITS = DroitsEmploye(frozenset())


def _identifiants_canoniques(ligne: list[Any]) -> list[Any]:
    """CIN, fonction, chantier et équipe du fichier sous leur forme canonique (`common/cles.py`, KAN-319).

    Sans elle, « XY 100200 » ne retrouvait pas la fiche « XY100200 » et l'étape de correction créait un doublon.
    """
    ligne = list(ligne)
    if len(ligne) > COLONNE_CIN and ligne[COLONNE_CIN] is not None:
        ligne[COLONNE_CIN] = cin_canonique(ligne[COLONNE_CIN]) or None
    for index in COLONNES_CODES:
        if len(ligne) > index and isinstance(ligne[index], str):
            ligne[index] = texte_canonique(ligne[index]) or None
    return ligne


def lire_lignes_paie(contenu: bytes) -> list[tuple[int, list[Any]]]:
    try:
        classeur = load_workbook(BytesIO(contenu), read_only=True, data_only=True)
    except Exception as erreur:  # openpyxl lève des types variés (BadZipFile, InvalidFileException…)
        raise ErreurImportPaie(
            "Fichier Excel illisible : le fichier n'est pas un classeur Excel (.xlsx) valide."
        ) from erreur
    try:
        if not classeur.worksheets:
            return []
        feuille = classeur.worksheets[0]
        lignes: list[tuple[int, list[Any]]] = []
        for numero, cellules in enumerate(feuille.iter_rows(min_row=4, values_only=True), start=4):
            # Une cellule vide d'apparence (texte vide ou espaces, fréquent après une formule) vaut une cellule absente.
            ligne = [None if isinstance(valeur, str) and not valeur.strip() else valeur for valeur in cellules]
            if any(valeur is not None and str(valeur).strip() for valeur in ligne):
                lignes.append((numero, _identifiants_canoniques(ligne)))
        return lignes
    finally:
        classeur.close()


SEUIL_CONTENU_IDENTIQUE = 0.9
PERIODES_COMPAREES = 3


def montant_ligne(ligne: list[Any], index: int) -> Decimal | None:
    """Montant d'une cellule, arrondi à l'entier (règle commune des montants) ; `None` si vide ou illisible."""
    valeur = ligne[index] if len(ligne) > index else None
    if valeur is None:
        return None
    try:
        nombre = Decimal(str(valeur).strip())
    except InvalidOperation, ValueError:
        return None
    return arrondir_montant(nombre) if nombre.is_finite() else None


def salaire_pour_la_fiche(ligne: list[Any], actuel: Decimal | None = None) -> Decimal | None:
    """Salaire que la ligne donne à la fiche. Vide ou à 0, elle n'en donne pas : la fiche garde le sien (KAN-363)."""
    return montant_ligne(ligne, 6) or actuel


def _nombre_ligne(ligne: list[Any], index: int) -> Decimal | None:
    valeur = ligne[index] if len(ligne) > index else None
    if valeur is None:
        return None
    try:
        nombre = Decimal(str(valeur).strip())
    except InvalidOperation, ValueError:
        return None
    return arrondir_montant(nombre) if nombre.is_finite() else None


def signature_ligne(ligne: list[Any]) -> tuple[Any, ...]:
    """Ce qui fait la paie d'un employé : jours, récupérations, salaire, primes, total et observation."""
    observation = (normaliser_observation(str(ligne[10])) or "").strip().lower() if len(ligne) > 10 else ""
    return (
        _nombre_ligne(ligne, 3),
        _nombre_ligne(ligne, 4),
        _nombre_ligne(ligne, 5),
        montant_ligne(ligne, 6),
        montant_ligne(ligne, 7),
        montant_ligne(ligne, 8),
        montant_ligne(ligne, 9),
        observation,
    )


def departs_et_retours(
    lignes: list[tuple[int, list[Any]]],
    employees: dict[str, Employee],
    numeros_en_erreur: set[int],
    sortis_ce_mois: frozenset[int] = frozenset(),
    periode: int | None = None,
    derniers_departs: dict[int, int] | None = None,
    payes_le_mois_precedent: frozenset[int] | None = None,
) -> tuple[list[PaieImportDepart], list[PaieImportRetour]]:
    """STC et sorties du fichier, retours des inactifs présents, puis actifs absents du fichier.

    Une sortie déjà enregistrée au mois importé (par les RH) reste acquise : la ligne du mois est son dernier salaire,
    jamais un retour ni un second départ, et le motif des RH est conservé (décision du propriétaire, KAN-328). Un
    inactif sorti après le mois importé n'est pas un retour : son bulletin s'enregistre seul. Un retour propose le 1er
    du mois importé comme nouvelle date d'embauche (KAN-329)."""
    sorties = derniers_departs or {}
    departs: list[PaieImportDepart] = []
    retours: list[PaieImportRetour] = []
    cins_du_fichier = {str(ligne[2]).strip().upper() for _, ligne in lignes if len(ligne) > 2 and ligne[2] is not None}
    for numero, ligne in lignes:
        cin = str(ligne[2]).strip().upper() if len(ligne) > 2 and ligne[2] is not None else None
        employe = employees.get(cin) if cin is not None and numero not in numeros_en_erreur else None
        if employe is None or employe.id in sortis_ce_mois:
            continue
        observation = str(ligne[10]) if len(ligne) > 10 and ligne[10] is not None else None
        if est_sortie(observation) and employe.statut == EmployeeStatut.INACTIF:
            # Déjà sorti : la ligne STC est son solde de tout compte, ni second départ ni retour (KAN-340).
            continue
        if est_sortie(observation):
            motif = cast(str, motif_de_observation(observation))
            departs.append(
                PaieImportDepart(employe_id=employe.id, cin=employe.cin, nom_prenom=employe.nom_prenom, motif=motif)
            )
        elif employe.statut == EmployeeStatut.INACTIF:
            sortie = sorties.get(employe.id)
            if periode is not None and sortie is not None and sortie > periode:
                continue
            retours.append(
                PaieImportRetour(
                    employe_id=employe.id,
                    cin=employe.cin,
                    nom_prenom=employe.nom_prenom,
                    periode_sortie=sortie,
                    date_embauche_proposee=date(periode // 100, periode % 100, 1) if periode is not None else None,
                )
            )
    absents = sorted(
        (
            e
            for e in employees.values()
            if e.statut == EmployeeStatut.ACTIF
            and e.cin.strip().upper() not in cins_du_fichier
            and (payes_le_mois_precedent is None or e.id in payes_le_mois_precedent)
        ),
        key=lambda e: e.nom_prenom.lower(),
    )
    departs.extend(
        PaieImportDepart(employe_id=e.id, cin=e.cin, nom_prenom=e.nom_prenom, motif=MOTIF_ABANDON) for e in absents
    )
    return departs, retours


class ServiceImportPaie:
    @staticmethod
    def _bulletin(
        employee_id: int, periode: int, fonction_id: int, chantier_id: int, equipe: int | None, ligne: list[Any]
    ) -> Paie:
        return Paie(
            employee_id=employee_id,
            periode=periode,
            fonction_id=fonction_id,
            chantier_id=chantier_id,
            equipe_id=equipe,
            nombre_jours_travailles=arrondir_montant(Decimal(str(ligne[3] or 0))),
            jours_recuperation_ouvrable=arrondir_montant(Decimal(str(ligne[4])))
            if len(ligne) > 4 and ligne[4] is not None
            else None,
            jours_recuperation_dimanche=arrondir_montant(Decimal(str(ligne[5])))
            if len(ligne) > 5 and ligne[5] is not None
            else None,
            salaire_mensuel=montant_ligne(ligne, 6) or Decimal(0),
            prime_roulage_ordinaire=montant_ligne(ligne, 7),
            prime_roulage_dimanche=montant_ligne(ligne, 8),
            salaire_total=montant_ligne(ligne, 9) or Decimal(0),
            observation=normaliser_observation(str(ligne[10])) if len(ligne) > 10 and ligne[10] is not None else None,
        )

    def __init__(
        self,
        auditeur: Auditeur,
        aujourd_hui: Callable[[], date] = date.today,
        comptes: ComptesEmploye | None = None,
    ) -> None:
        self._auditeur = auditeur
        self._aujourd_hui = aujourd_hui
        self._comptes = comptes

    def generer_modele(self) -> BytesIO:
        classeur = Workbook()
        feuille = classeur.active
        if feuille is None:
            raise RuntimeError("Feuille du modèle de paie indisponible")
        feuille.title = "Paie"
        feuille.append([])
        feuille.append([])
        feuille.append(
            [
                "Nom & prénom",
                "Fonction",
                "CIN",
                "Nbre Jrs",
                "J.R.O",
                "J.R.D",
                "Salaire",
                "Prime RO",
                "Prime RD",
                "Total",
                "Observation",
                "Chantier",
                "Équipe",
            ]
        )
        for index in range(13):
            feuille.column_dimensions[chr(65 + index)].width = 4500 / 256
        sortie = BytesIO()
        classeur.save(sortie)
        sortie.seek(0)
        return sortie

    def _controle_calendrier(self, periode: int, derniere: int | None = None) -> PaieImportControlePeriode | None:
        """Le mois attendu est le mois civil précédent (en novembre, la paie d'octobre) ; tout autre mois se confirme.

        Mois en cours ou à venir : la paie n'existe pas encore. Mois plus ancien que l'attendu : rattrapage. Mois
        attendu mais précédé d'un trou depuis la dernière paie importée : mois sautés. Rien à signaler sinon.
        """
        aujourd_hui = self._aujourd_hui()
        courant = aujourd_hui.year * 100 + aujourd_hui.month
        attendu = mois_precedent(courant)
        if periode >= courant:
            return PaieImportControlePeriode(
                code="PERIODE_COURANTE_OU_FUTURE",
                message=(
                    f"La période {afficher_periode(periode)} est le mois en cours ou un mois à venir : la paie d'un "
                    f"mois n'existe qu'à sa fin (le mois attendu est {afficher_periode(attendu)}). Confirmez si ce "
                    "choix est voulu."
                ),
                periode_reference=attendu,
            )
        sautes = self._mois_sautes(periode, derniere)
        detail = f" Mois non importés entre-temps : {', '.join(afficher_periode(m) for m in sautes)}." if sautes else ""
        if periode < attendu:
            return PaieImportControlePeriode(
                code="MOIS_HORS_CYCLE",
                message=(
                    f"Le mois attendu est {afficher_periode(attendu)} (le mois précédent) ; vous importez "
                    f"{afficher_periode(periode)}, un rattrapage.{detail} Confirmez si ce choix est voulu."
                ),
                periode_reference=attendu,
            )
        if sautes:
            return PaieImportControlePeriode(
                code="MOIS_SAUTE",
                message=(
                    f"La dernière paie importée est {afficher_periode(derniere or 0)} : "
                    f"{', '.join(afficher_periode(m) for m in sautes)} n'a pas été importé avant "
                    f"{afficher_periode(periode)}. Confirmez si ces mois n'ont pas de paie à importer."
                ),
                periode_reference=derniere,
            )
        return None

    @staticmethod
    def _mois_sautes(periode: int, derniere: int | None) -> list[int]:
        """Les mois strictement compris entre la dernière paie importée et le mois choisi."""
        if derniere is None or periode <= derniere:
            return []
        sautes: list[int] = []
        mois = mois_suivant(derniere)
        while mois < periode:
            sautes.append(mois)
            mois = mois_suivant(mois)
        return sautes

    @staticmethod
    def _blocage_mois(periode: int, derniere: int | None, lignes_existantes: int) -> PaieImportControlePeriode | None:
        """Un import n'écrase jamais un bulletin : mois déjà importé ou plus ancien que la dernière paie, refusé."""
        if lignes_existantes > 0:
            return PaieImportControlePeriode(
                code="MOIS_DEJA_IMPORTE",
                message=(
                    f"La paie de {afficher_periode(periode)} existe déjà pour {lignes_existantes} employé(s) du "
                    "fichier : un import n'écrase jamais un bulletin. Modifiez les bulletins depuis l'écran Paie, ou "
                    "supprimez-les d'abord pour réimporter le mois."
                ),
                periode_reference=periode,
            )
        if derniere is not None and periode < derniere:
            return PaieImportControlePeriode(
                code="MOIS_ANTERIEUR_AU_DERNIER",
                message=(
                    f"{afficher_periode(periode)} est plus ancien que la dernière paie importée "
                    f"({afficher_periode(derniere)}) : les fiches Employé suivent le dernier mois de paie, "
                    "importer un mois ancien les ferait régresser. Choisissez le bon mois, ou supprimez d'abord "
                    "les paies plus récentes si elles sont erronées."
                ),
                periode_reference=derniere,
            )
        return None

    @staticmethod
    def _controle_doublon(
        lignes: list[tuple[int, list[Any]]],
        employees: dict[str, Employee],
        bulletins_voisins: dict[int, dict[int, tuple[Any, ...]]],
    ) -> PaieImportControlePeriode | None:
        """Le fichier reprend (presque) à l'identique les bulletins d'un autre mois : même fichier importé deux fois."""
        if not lignes:
            return None
        for autre in sorted(bulletins_voisins, reverse=True):
            bulletins = bulletins_voisins[autre]
            identiques = 0
            for _, ligne in lignes:
                cin = str(ligne[2]).strip().upper() if len(ligne) > 2 and ligne[2] is not None else None
                employe = employees.get(cin) if cin else None
                if employe is not None and bulletins.get(employe.id) == signature_ligne(ligne):
                    identiques += 1
            if identiques / len(lignes) >= SEUIL_CONTENU_IDENTIQUE:
                return PaieImportControlePeriode(
                    code="CONTENU_DEJA_IMPORTE",
                    message=(
                        f"{identiques} bulletin(s) sur {len(lignes)} sont identiques à ceux de "
                        f"{afficher_periode(autre)} "
                        "(jours, salaires, primes, total, observation) : ce fichier semble déjà importé. Confirmez "
                        "seulement s'il s'agit bien d'un autre mois."
                    ),
                    periode_reference=autre,
                )
        return None

    async def analyser(
        self,
        session: AsyncSession,
        contenu: bytes,
        periode: int,
        *,
        rouvrir_chantiers: bool = False,
        creer_fonctions: bool = False,
    ) -> PaieImportAnalyse:
        """Analyse sans écriture. Avec `rouvrir_chantiers` / `creer_fonctions` (droits CHANTIER_WRITE / FUNCTION_WRITE),
        un chantier clôturé et une fonction inconnue ne bloquent plus : l'import les rouvre et les crée."""
        erreurs: list[PaieImportErreur] = []
        fonctions_a_creer: dict[str, PaieImportFonctionACreer] = {}
        chantiers_a_rouvrir: dict[int, PaieImportChantierCloture] = {}
        avertissements: list[PaieImportErreur] = []
        cins_vus: set[str] = set()
        clotures: dict[int, PaieImportChantierCloture] = {}
        cin_inconnus: list[PaieImportCinInconnu] = []
        ecarts: list[PaieImportEcart] = []
        lignes_existantes = 0
        async with session.begin():
            employees = {x.cin.strip().upper(): x for x in (await session.execute(select(Employee))).scalars()}
            fonctions_lues = list((await session.execute(select(Fonction))).scalars())
            fonctions = {x.abreviation.strip().upper() for x in fonctions_lues}
            chantiers_lus = list((await session.execute(select(Chantier))).scalars())
            chantiers = {x.code.strip().upper(): x for x in chantiers_lus}
            equipes_lues = list((await session.execute(select(Equipe))).scalars())
            equipes = {x.code.strip().upper() for x in equipes_lues}
            employes_avec_bulletin = set(
                (await session.execute(select(Paie.employee_id).where(Paie.periode == periode))).scalars()
            )
            sortis_ce_mois = frozenset(
                (
                    await session.execute(select(EmployeeSortie.employee_id).where(EmployeeSortie.periode == periode))
                ).scalars()
            )
            departs_connus: dict[int, list[tuple[int, date | None]]] = {}
            for d in (
                await session.execute(
                    select(EmployeeSortie.employee_id, EmployeeSortie.periode, EmployeeSortie.date_embauche)
                )
            ).all():
                departs_connus.setdefault(d.employee_id, []).append((d.periode, d.date_embauche))
            derniers_departs = {i: max(mois_sortie for mois_sortie, _ in d) for i, d in departs_connus.items()}
            payes_le_mois_precedent = frozenset(
                (
                    await session.execute(select(Paie.employee_id).where(Paie.periode == mois_precedent(periode)))
                ).scalars()
            )
            derniere_periode = (await session.execute(select(func.max(Paie.periode)))).scalar_one()
            autres_periodes = list(
                (
                    await session.execute(
                        select(Paie.periode)
                        .where(Paie.periode != periode)
                        .distinct()
                        .order_by(Paie.periode.desc())
                        .limit(PERIODES_COMPAREES)
                    )
                ).scalars()
            )
            bulletins_voisins: dict[int, dict[int, tuple[Any, ...]]] = {}
            if autres_periodes:
                for b in (
                    await session.execute(
                        select(
                            Paie.periode,
                            Paie.employee_id,
                            Paie.nombre_jours_travailles,
                            Paie.jours_recuperation_ouvrable,
                            Paie.jours_recuperation_dimanche,
                            Paie.salaire_mensuel,
                            Paie.prime_roulage_ordinaire,
                            Paie.prime_roulage_dimanche,
                            Paie.salaire_total,
                            Paie.observation,
                        ).where(Paie.periode.in_(autres_periodes))
                    )
                ).all():
                    bulletins_voisins.setdefault(b[0], {})[b[1]] = signature_ligne([None, None, None, *b[2:]])
            equipes_par_id = {x.id: x.code for x in equipes_lues}
            en_poste = {x.id for x in employees.values() if x.statut == EmployeeStatut.ACTIF}
            absences = await reprises(session, periode, en_poste)
        # La lecture du classeur occupe le processeur : dans un fil, la boucle d'événements reste libre (KAN-233).
        lignes = await asyncio.to_thread(lire_lignes_paie, contenu)
        for numero, ligne in lignes:
            nom = str(ligne[0]).strip() if len(ligne) > 0 and ligne[0] is not None else None
            fonction = str(ligne[1]).strip() if len(ligne) > 1 and ligne[1] is not None else None
            cin = str(ligne[2]).strip() if len(ligne) > 2 and ligne[2] is not None else None
            chantier = str(ligne[11]).strip() if len(ligne) > 11 and ligne[11] is not None else None
            equipe = str(ligne[12]).strip() if len(ligne) > 12 and ligne[12] is not None else None
            observation = str(ligne[10]) if len(ligne) > 10 and ligne[10] is not None else None
            for champ, valeur, limite in (
                ("nomPrenom", nom, 150),
                ("cin", cin, 30),
                ("fonction", fonction, 100),
                ("observation", observation, 255),
            ):
                if valeur is not None and len(valeur) > limite:
                    erreurs.append(
                        PaieImportErreur(
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom,
                            champ=champ,
                            valeur=valeur,
                            raison=f"longueur maximale de {limite} caractères dépassée",
                        )
                    )
            if cin and not cin_valide(cin):
                # Valeur abîmée (notation scientifique d'Excel, ponctuation) : jamais une nouvelle fiche (KAN-319).
                erreurs.append(
                    PaieImportErreur(
                        numero_ligne=numero, cin=cin, nom_prenom=nom, champ="cin", valeur=cin, raison=CIN_REGLE
                    )
                )
                cin = None
            elif cin is None or cin.upper() not in employees:
                if not cin:  # un CIN renseigné mais inconnu n'est pas une erreur : il rejoint `cinInconnus`
                    erreurs.append(
                        PaieImportErreur(
                            numero_ligne=numero, cin=cin, nom_prenom=nom, champ="cin", valeur=cin, raison="CIN inconnu"
                        )
                    )
                if cin:
                    salaire_inconnu = montant_ligne(ligne, 6)
                    cin_inconnus.append(
                        PaieImportCinInconnu(
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom,
                            fonction=fonction,
                            chantier=chantier,
                            equipe=equipe,
                            salaire=salaire_inconnu,
                        )
                    )
            if cin:
                cle_cin = cin.upper()
                if cle_cin in cins_vus:
                    erreurs.append(
                        PaieImportErreur(
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom,
                            champ="cin",
                            valeur=cin,
                            raison="CIN en doublon dans le fichier",
                        )
                    )
                cins_vus.add(cle_cin)
            if cin and cin.upper() in employees and employees[cin.upper()].id in employes_avec_bulletin:
                lignes_existantes += 1  # signalé une seule fois pour le mois (MOIS_DEJA_IMPORTE), pas ligne par ligne
            if fonction and fonction.upper() not in fonctions and creer_fonctions and len(fonction) <= 100:
                a_creer = fonctions_a_creer.setdefault(
                    fonction.upper(), PaieImportFonctionACreer(abreviation=fonction, lignes=[])
                )
                a_creer.lignes.append(numero)
            elif fonction and fonction.upper() not in fonctions and len(fonction) <= 100:
                erreurs.append(
                    PaieImportErreur(
                        numero_ligne=numero,
                        cin=cin,
                        nom_prenom=nom,
                        champ="fonction",
                        valeur=fonction,
                        raison="fonction introuvable",
                    )
                )
            if chantier and chantier.upper() not in chantiers:
                erreurs.append(
                    PaieImportErreur(
                        numero_ligne=numero,
                        cin=cin,
                        nom_prenom=nom,
                        champ="chantier",
                        valeur=chantier,
                        raison="chantier introuvable",
                    )
                )
            elif chantier and not chantiers[chantier.upper()].actif:
                chantier_entite = chantiers[chantier.upper()]
                cible = chantiers_a_rouvrir if rouvrir_chantiers else clotures
                if chantier_entite.id not in cible:
                    cible[chantier_entite.id] = PaieImportChantierCloture(
                        chantier_id=chantier_entite.id,
                        code=chantier_entite.code,
                        designation=chantier_entite.designation,
                        lignes=[],
                    )
                cible[chantier_entite.id].lignes.append(numero)
                if not rouvrir_chantiers:
                    erreurs.append(
                        PaieImportErreur(
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom,
                            champ="chantier",
                            valeur=chantier,
                            raison="chantier clôturé : rouvrir le chantier avant l'import",
                        )
                    )
            if equipe and equipe.upper() not in equipes:
                erreurs.append(
                    PaieImportErreur(
                        numero_ligne=numero,
                        cin=cin,
                        nom_prenom=nom,
                        champ="equipe",
                        valeur=equipe,
                        raison="équipe introuvable",
                    )
                )
            if cin and cin.upper() in employees:
                employe = employees[cin.upper()]
                embauche = embauche_attendue(
                    periode,
                    embauche=employe.date_embauche,
                    actif=employe.statut == EmployeeStatut.ACTIF,
                    departs=departs_connus.get(employe.id, []),
                )
                if embauche is not None:
                    erreurs.append(
                        PaieImportErreur(
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom,
                            champ="dateEmbauche",
                            valeur=f"{embauche:%d/%m/%Y}",
                            raison=raison_avant_embauche(periode, embauche),
                        )
                    )
                champs: list[PaieImportChamp] = []
                # Nom, fonction, chantier et équipe du fichier s'appliquent seuls à l'import (la fiche suit le dernier
                # bulletin) : aucune confirmation. Seule une révision de salaire demande un choix.
                actif = employe.statut != EmployeeStatut.INACTIF  # un retour est réactivé par l'import
                if actif and not equipe and employe.equipe_id is not None:
                    avertissements.append(
                        PaieImportErreur(
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom,
                            champ="equipe",
                            valeur=None,
                            raison=(
                                f"équipe vide dans le fichier alors que la fiche porte "
                                f"« {equipes_par_id.get(employe.equipe_id)} » : conserver ou vider ?"
                            ),
                            avertissement=True,
                            code_avertissement="EQUIPE_VIDE",
                            employe_id=employe.id,
                        )
                    )
                salaire_fichier = salaire_pour_la_fiche(ligne)
                if salaire_fichier is not None and employe.salaire != salaire_fichier:
                    champs.append(
                        PaieImportChamp(
                            champ="salaire", base=str(employe.salaire), fichier=str(float(salaire_fichier))
                        )  # représentation décimale la plus courte
                    )
                if champs:
                    ecarts.append(
                        PaieImportEcart(
                            employe_id=employe.id,
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom or employe.nom_prenom,
                            champs=champs,
                        )
                    )
            for index, champ in (
                (1, "fonction"),
                (3, "nombreJoursTravailles"),
                (6, "salaireMensuel"),
                (9, "salaireTotal"),
                (11, "chantier"),
            ):
                valeur_obligatoire = ligne[index] if len(ligne) > index else None
                if valeur_obligatoire is None or not str(valeur_obligatoire).strip():
                    erreurs.append(
                        PaieImportErreur(
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom,
                            champ=champ,
                            valeur=None,
                            raison="champ obligatoire absent",
                        )
                    )
            for index, champ in (
                (3, "nombreJoursTravailles"),
                (4, "joursRecuperationOuvrable"),
                (5, "joursRecuperationDimanche"),
            ):
                valeur = ligne[index] if len(ligne) > index else None
                if valeur is None:
                    continue
                try:
                    nombre = Decimal(str(valeur).strip())
                except InvalidOperation, ValueError:
                    nombre = None
                if nombre is None or not nombre.is_finite() or nombre < 0 or arrondir_montant(nombre) > Decimal("1000"):
                    erreurs.append(
                        PaieImportErreur(
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom,
                            champ=champ,
                            valeur=str(valeur),
                            raison="jours attendus entre 0 et 1 000, arrondis à l'entier",
                        )
                    )
            for index, champ in (
                (6, "salaireMensuel"),
                (7, "primeRoulageOrdinaire"),
                (8, "primeRoulageDimanche"),
                (9, "salaireTotal"),
            ):
                valeur = ligne[index] if len(ligne) > index else None
                if valeur is None:
                    continue
                try:
                    nombre = Decimal(str(valeur).strip())
                except InvalidOperation, ValueError:
                    erreurs.append(
                        PaieImportErreur(
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom,
                            champ=champ,
                            valeur=str(valeur),
                            raison="valeur non numérique",
                        )
                    )
                    continue
                hors_limites = not nombre.is_finite() or nombre < 0 or nombre >= Decimal("99999999.995")
                if hors_limites:
                    erreurs.append(
                        PaieImportErreur(
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom,
                            champ=champ,
                            valeur=str(valeur),
                            raison="montant attendu entre 0 et 9 999 999 999",
                        )
                    )
                    continue
                nombre = arrondir_montant(nombre)  # règle commune : entier de dirham, arrondi automatique
                # 0 se confirme pour le bulletin ; la fiche garde son salaire, il n'y a donc rien à y aligner (KAN-363).
                if champ == "salaireMensuel" and nombre == 0:
                    avertissements.append(
                        PaieImportErreur(
                            numero_ligne=numero,
                            cin=cin,
                            nom_prenom=nom,
                            champ=champ,
                            valeur="0",
                            raison="salaire nul : cliquer sur « Ignorer et conserver 0 »",
                            avertissement=True,
                            code_avertissement="SALAIRE_ZERO",
                        )
                    )
                if champ == "salaireMensuel" and cin and cin.upper() in employees:
                    employe = employees[cin.upper()]
                    if nombre and employe.salaire != nombre:
                        avertissements.append(
                            PaieImportErreur(
                                numero_ligne=numero,
                                cin=cin,
                                nom_prenom=nom,
                                champ=champ,
                                valeur=str(valeur),
                                raison=(
                                    f"salaire différent de la dernière paie (ancien salaire : {employe.salaire}) : "
                                    "confirmation wizard requise"
                                ),
                                avertissement=True,
                                code_avertissement="SALAIRE_DIFFERENT",
                                employe_id=employe.id,
                                salaire_actuel=str(employe.salaire),
                            )
                        )
        reprises_du_mois: dict[int, PaieImportReprise] = {}
        for numero, ligne in lignes:
            employe = employees.get(cin_canonique(str(ligne[2]))) if len(ligne) > 2 and ligne[2] is not None else None
            if employe is not None and employe.id in absences:
                reprises_du_mois[employe.id] = PaieImportReprise(
                    employe_id=employe.id,
                    numero_ligne=numero,
                    cin=employe.cin,
                    nom_prenom=employe.nom_prenom,
                    mois_sans_paie=absences[employe.id],
                )
        nouveaux_cins = {cin_canonique(x.cin): (x.numero_ligne, x.nom_prenom) for x in cin_inconnus}
        for inconnu in cin_inconnus:
            inconnu.fiches_proches = fiches_proches(inconnu.cin, employees.values(), nouveaux_cins)
        departs, retours = departs_et_retours(
            lignes,
            employees,
            {erreur.numero_ligne for erreur in erreurs},
            sortis_ce_mois,
            periode,
            derniers_departs,
            payes_le_mois_precedent,
        )
        controles_periode: list[PaieImportControlePeriode] = []
        controle_calendrier = self._controle_calendrier(periode, derniere_periode)
        if controle_calendrier is not None:
            controles_periode.append(controle_calendrier)
        controle_doublon = self._controle_doublon(lignes, employees, bulletins_voisins)
        if controle_doublon is not None:
            controles_periode.append(controle_doublon)
        blocage = self._blocage_mois(periode, derniere_periode, lignes_existantes)
        blocages_periode = [blocage] if blocage is not None else []
        return PaieImportAnalyse(
            periode=periode,
            total_lignes=len(lignes),
            erreurs=erreurs,
            avertissements=avertissements,
            chantiers_clotures=list(clotures.values()),
            fonctions_a_creer=list(fonctions_a_creer.values()),
            chantiers_a_rouvrir=list(chantiers_a_rouvrir.values()),
            cin_inconnus=cin_inconnus,
            ecarts=ecarts,
            departs=departs,
            retours=retours,
            reprises=list(reprises_du_mois.values()),
            controles_periode=controles_periode,
            blocages_periode=blocages_periode,
            pret=not erreurs and not avertissements and not ecarts and not controles_periode and not blocages_periode,
        )

    async def importer(
        self,
        session: AsyncSession,
        contenu: bytes,
        periode: int,
        ignorer_salaires_zero: bool,
        departs_confirmes: PaieImportDeparts,
        decisions_equipe: PaieImportDecisionsEquipe | None = None,
        periode_confirmee: bool = False,
        *,
        droits: DroitsEmploye = SANS_DROITS,
        rouvrir_chantiers: bool = False,
        creer_fonctions: bool = False,
    ) -> PaieImportResult:
        analyse = await self.analyser(
            session, contenu, periode, rouvrir_chantiers=rouvrir_chantiers, creer_fonctions=creer_fonctions
        )
        decisions = {d.employe_id: d.action for d in (decisions_equipe or PaieImportDecisionsEquipe()).decisions}
        avertissements_non_confirmes = [
            avertissement
            for avertissement in analyse.avertissements
            if not (
                (avertissement.code_avertissement == "SALAIRE_ZERO" and ignorer_salaires_zero)
                or (avertissement.code_avertissement == "EQUIPE_VIDE" and avertissement.employe_id in decisions)
            )
        ]
        if analyse.blocages_periode:
            raise ErreurImportPaie(
                "Le mois ne peut pas être importé : " + " ".join(b.message for b in analyse.blocages_periode)
            )
        if analyse.erreurs or analyse.ecarts or analyse.cin_inconnus or analyse.chantiers_clotures:
            raise ErreurImportPaie(
                f"Le fichier n'est pas prêt : {len(analyse.erreurs)} erreur(s), {len(analyse.chantiers_clotures)} "
                f"chantier(s) clôturé(s), {len(analyse.cin_inconnus)} CIN inconnu(s), {len(analyse.ecarts)} "
                "écart(s) avec les fiches. Réanalysez-le."
            )
        if avertissements_non_confirmes:
            raise ErreurImportPaie("L'analyse n'est pas prête : confirmez les avertissements.")
        if analyse.controles_periode and not periode_confirmee:
            raise ErreurImportPaie(
                "La période demande confirmation : " + " ".join(c.message for c in analyse.controles_periode)
            )
        proposes = {depart.employe_id: depart for depart in analyse.departs}
        # Le responsable paie confirme chaque départ (STC ou Abandon), un par un ou en lot ; le motif vient du fichier.
        motifs: dict[int, str] = {}
        for depart in departs_confirmes.departs:
            propose = proposes.get(depart.employe_id)
            if propose is None:
                raise ErreurImportPaie(
                    f"Ce départ n'a pas été proposé par l'analyse du fichier : employé {depart.employe_id}"
                )
            saisi = depart.motif.strip()
            if saisi and saisi not in MOTIFS_SORTIE:
                raise ErreurImportPaie(
                    f"Le motif du départ de l'employé {depart.employe_id} est « STC » ou « Abandon »."
                )
            motifs[depart.employe_id] = propose.motif  # le motif vient du fichier : il ne se choisit pas ici
        dates_retour = self._dates_retour(analyse.retours, departs_confirmes, periode)
        if motifs:
            autoriser_sortie(droits)
        if analyse.retours:
            autoriser_retour(droits, ())
        # La lecture du classeur occupe le processeur : dans un fil, la boucle d'événements reste libre (KAN-233).
        lignes = await asyncio.to_thread(lire_lignes_paie, contenu)
        action = self._auditeur.auditer(session, "PAIE_IMPORT", TypeOperation.CREATE, "Paie")
        async with session.begin(), action as audit_import:
            employees = {x.cin.strip().upper(): x for x in (await session.execute(select(Employee))).scalars()}
            fonctions = {
                x.abreviation.strip().upper(): x.id for x in (await session.execute(select(Fonction))).scalars()
            }
            chantiers = {x.code.strip().upper(): x.id for x in (await session.execute(select(Chantier))).scalars()}
            equipes = {x.code.strip().upper(): x.id for x in (await session.execute(select(Equipe))).scalars()}
            await self._preparer_referentiels(
                session, analyse.fonctions_a_creer, analyse.chantiers_a_rouvrir, fonctions
            )
            employes_mis_a_jour = 0
            retours_cins = {retour.cin.strip().upper() for retour in analyse.retours}
            # Un import n'écrase jamais un bulletin (l'analyse l'a refusé : ceci couvre un import concurrent).
            deja_importes = set(
                (await session.execute(select(Paie.employee_id).where(Paie.periode == periode))).scalars()
            )
            for _, ligne in lignes:
                if employees[str(ligne[2]).strip().upper()].id in deja_importes:
                    raise ErreurImportPaie(
                        f"La paie de {afficher_periode(periode)} existe déjà : un import n'écrase jamais un bulletin."
                    )
            for _, ligne in lignes:
                cin = str(ligne[2]).strip().upper()
                employe = employees[cin]
                equipe = equipes.get(str(ligne[12]).strip().upper()) if len(ligne) > 12 and ligne[12] else None
                fonction_id = fonctions[str(ligne[1]).strip().upper()]
                chantier_id = chantiers[str(ligne[11]).strip().upper()]
                nom = str(ligne[0]).strip() if ligne[0] is not None else ""
                changement = False
                if cin in retours_cins:  # statut et affectations changent sans requête intercalée (contrainte V33)
                    # Réembauche confirmée : nouvelle date d'embauche, salaire et affectation de la ligne.
                    employe.date_embauche = dates_retour[employe.id]
                    salaire = salaire_pour_la_fiche(ligne, employe.salaire)
                    if employe.salaire != salaire:
                        autoriser_retour(droits, (Groupe.REMUNERATION,))
                    employe.salaire = salaire
                    employe.statut = EmployeeStatut.ACTIF
                if nom and employe.nom_prenom != nom:
                    employe.nom_prenom = nom
                    changement = True
                if employe.fonction_id != fonction_id:
                    employe.fonction_id = fonction_id
                    changement = True
                if employe.statut == EmployeeStatut.INACTIF and cin not in retours_cins:
                    # Sorti au mois importé : son dernier salaire s'enregistre, la fiche reste sans affectation. Le
                    # bulletin porte le motif de la sortie, sinon le modifier ensuite la déferait (KAN-369).
                    if changement:
                        employes_mis_a_jour += 1
                    bulletin = self._bulletin(employe.id, periode, fonction_id, chantier_id, equipe, ligne)
                    if not est_sortie(bulletin.observation):
                        motif = await motif_du_depart(session, employe.id, periode)
                        bulletin.observation = motif or bulletin.observation
                    session.add(bulletin)
                    continue
                if employe.chantier_id != chantier_id:
                    employe.chantier_id = chantier_id
                    changement = True
                if equipe is not None and employe.equipe_id != equipe:
                    employe.equipe_id = equipe
                    changement = True
                elif equipe is None and decisions.get(employe.id) == "VIDER" and employe.equipe_id is not None:
                    employe.equipe_id = None
                    changement = True
                if changement:
                    employes_mis_a_jour += 1
                session.add(self._bulletin(employe.id, periode, fonction_id, chantier_id, equipe, ligne))
            par_id = {x.id: x for x in employees.values()}
            for employe_id in motifs:
                employe = par_id[employe_id]
                existe = (
                    await session.execute(
                        select(EmployeeSortie.id).where(
                            EmployeeSortie.employee_id == employe.id, EmployeeSortie.periode == periode
                        )
                    )
                ).scalar_one_or_none()
                if existe is not None:
                    raise ErreurImportPaie(
                        f"Un départ est déjà enregistré pour cet employé ce mois-ci : {afficher_periode(periode)}"
                    )
                session.add(
                    EmployeeSortie(
                        employee_id=employe.id,
                        periode=periode,
                        motif=motifs[employe_id],
                        date_embauche=employe.date_embauche,
                        chantier_id=employe.chantier_id,
                        equipe_id=employe.equipe_id,
                        import_paie=True,
                    )
                )
                employe.statut = EmployeeStatut.INACTIF
                employe.chantier_id = None
                employe.equipe_id = None
            if self._comptes is not None:
                # Comme une sortie à la main : les comptes de connexion d'un employé sorti sont désactivés.
                for employe_id in motifs:
                    await self._comptes.desactiver_comptes_employe(session, employe_id)
            audit_import.nombre_elements = len(lignes)
            audit_import.perimetre["employes_mis_a_jour"] = employes_mis_a_jour
            audit_import.perimetre["departs"] = len(motifs)
            audit_import.perimetre["retours"] = len(analyse.retours)
            audit_import.perimetre["fonctions_creees"] = [f.abreviation for f in analyse.fonctions_a_creer]
            audit_import.perimetre["chantiers_rouverts"] = [c.code for c in analyse.chantiers_a_rouvrir]
            await session.flush()
        return PaieImportResult(
            periode=afficher_periode(periode),
            crees=len(lignes),
            departs=len(motifs),
            retours=len(analyse.retours),
            fonctions_creees=len(analyse.fonctions_a_creer),
            chantiers_rouverts=len(analyse.chantiers_a_rouvrir),
        )

    @staticmethod
    def _dates_retour(retours: list[PaieImportRetour], confirmes: PaieImportDeparts, periode: int) -> dict[int, date]:
        """Chaque retour doit être confirmé avec sa nouvelle date d'embauche : après la sortie, au plus tard dans le
        mois importé, jamais future. Un retour non confirmé refuse l'import : sa ligne est à retirer du fichier."""
        dates = {r.employe_id: r.date_embauche for r in confirmes.retours}
        proposes = {r.employe_id for r in retours}
        for employe_id in dates.keys() - proposes:
            raise ErreurImportPaie(f"Ce retour n'a pas été proposé par l'analyse du fichier : employé {employe_id}")
        for retour in retours:
            embauche = dates.get(retour.employe_id)
            if embauche is None:
                raise ErreurImportPaie(
                    f"Le retour de {retour.nom_prenom} demande une nouvelle date d'embauche ; sinon retirez sa ligne "
                    "du fichier."
                )
            mois_embauche = embauche.year * 100 + embauche.month
            if embauche > date.today():
                raise ErreurImportPaie(f"{retour.nom_prenom} : la date d'embauche ne peut pas être future.")
            if retour.periode_sortie is not None and mois_embauche <= retour.periode_sortie:
                raise ErreurImportPaie(
                    f"{retour.nom_prenom} : la nouvelle date d'embauche doit suivre la sortie de "
                    f"{afficher_periode(retour.periode_sortie)}."
                )
            if mois_embauche > periode:
                raise ErreurImportPaie(
                    f"{retour.nom_prenom} : la nouvelle date d'embauche ne peut pas dépasser "
                    f"{afficher_periode(periode)}."
                )
        return dates

    async def _preparer_referentiels(
        self,
        session: AsyncSession,
        fonctions_a_creer: list[PaieImportFonctionACreer],
        chantiers_a_rouvrir: list[PaieImportChantierCloture],
        fonctions: dict[str, int],
    ) -> None:
        """Crée les fonctions inconnues et rouvre les chantiers clôturés annoncés par l'analyse (même transaction)."""
        for a_creer in fonctions_a_creer:
            fonction = Fonction(abreviation=a_creer.abreviation)
            session.add(fonction)
            await session.flush()
            fonctions[a_creer.abreviation.strip().upper()] = fonction.id
        if chantiers_a_rouvrir:
            ids = [c.chantier_id for c in chantiers_a_rouvrir]
            for chantier in (await session.execute(select(Chantier).where(Chantier.id.in_(ids)))).scalars():
                chantier.actif = True
            await session.flush()

    async def corriger_et_reanalyser(
        self,
        session: AsyncSession,
        contenu: bytes,
        periode: int,
        corrections: PaieImportCorrections,
        droits: DroitsEmploye,
        *,
        rouvrir_chantiers: bool = False,
        creer_fonctions: bool = False,
    ) -> PaieImportAnalyse:
        """Aligne les fiches citées par le fichier joint, puis recalcule l'analyse."""
        analyse = await self.analyser(
            session, contenu, periode, rouvrir_chantiers=rouvrir_chantiers, creer_fonctions=creer_fonctions
        )
        # La lecture du classeur occupe le processeur : dans un fil, la boucle d'événements reste libre (KAN-233).
        lignes = await asyncio.to_thread(lire_lignes_paie, contenu)
        par_cin = {
            str(ligne[2]).strip().upper(): ligne
            for _, ligne in lignes
            if len(ligne) > 2 and ligne[2] is not None and str(ligne[2]).strip()
        }
        ids = [correction.employe_id for correction in corrections.aligner]
        lignes_ecarts = {ecart.employe_id: ecart.numero_ligne for ecart in analyse.ecarts}
        employes_proposes = set(lignes_ecarts)
        proches = {inconnu.numero_ligne: inconnu.fiches_proches for inconnu in analyse.cin_inconnus}
        lignes_proposees = set(proches)
        lignes_creees = {correction.numero_ligne for correction in corrections.creer}
        lignes_alignees = {lignes_ecarts[identifiant] for identifiant in ids if identifiant in lignes_ecarts}
        for numero in lignes_alignees | lignes_creees:
            autres_erreurs = [
                erreur
                for erreur in analyse.erreurs
                if erreur.numero_ligne == numero and not (erreur.champ == "cin" and erreur.raison == "CIN inconnu")
            ]
            if autres_erreurs:
                raise ErreurImportPaie(f"La ligne Excel {numero} contient des erreurs à corriger avant le wizard.")
        async with session.begin():
            employees = {x.cin.strip().upper(): x for x in (await session.execute(select(Employee))).scalars()}
            fonctions = {
                x.abreviation.strip().upper(): x.id for x in (await session.execute(select(Fonction))).scalars()
            }
            chantiers = {x.code.strip().upper(): x.id for x in (await session.execute(select(Chantier))).scalars()}
            equipes = {x.code.strip().upper(): x.id for x in (await session.execute(select(Equipe))).scalars()}
            citees = lignes_alignees | lignes_creees
            a_creer = [f for f in analyse.fonctions_a_creer if citees & set(f.lignes)]
            a_rouvrir = [c for c in analyse.chantiers_a_rouvrir if citees & set(c.lignes)]
            if a_creer or a_rouvrir:
                audit_referentiels = self._auditeur.auditer(
                    session, "PAIE_IMPORT_REFERENTIELS", TypeOperation.UPDATE, "Referentiel"
                )
                async with audit_referentiels as journal_referentiels:
                    await self._preparer_referentiels(session, a_creer, a_rouvrir, fonctions)
                    journal_referentiels.nombre_elements = len(a_creer) + len(a_rouvrir)
                    journal_referentiels.perimetre["fonctions_creees"] = [f.abreviation for f in a_creer]
                    journal_referentiels.perimetre["chantiers_rouverts"] = [c.code for c in a_rouvrir]
            par_id = {employe.id: (cin, ligne) for cin, ligne in par_cin.items() if (employe := employees.get(cin))}
            if len(ids) != len(set(ids)) or any(
                identifiant not in par_id or identifiant not in employes_proposes for identifiant in ids
            ):
                raise ErreurImportPaie(
                    "Chaque correction doit viser une fiche proposée par l'analyse du fichier joint."
                )
            par_numero = {numero: ligne for numero, ligne in lignes}
            numeros_crees = [correction.numero_ligne for correction in corrections.creer]
            if len(numeros_crees) != len(set(numeros_crees)):
                raise ErreurImportPaie("Une seule création est permise par ligne proposée par l'analyse.")
            if any(numero not in lignes_proposees for numero in numeros_crees):
                raise ErreurImportPaie(
                    "Chaque création doit viser un CIN inconnu proposé par l'analyse du fichier joint."
                )
            if corrections.aligner:
                action = self._auditeur.auditer(session, "PAIE_IMPORT_CORRECTION", TypeOperation.UPDATE, "Employee")
                async with action as journal:
                    for correction in corrections.aligner:
                        cin, ligne = par_id[correction.employe_id]
                        employe = employees[cin]
                        fonction = fonctions.get(str(ligne[1]).strip().upper()) if ligne[1] else None
                        chantier = (
                            chantiers.get(str(ligne[11]).strip().upper()) if len(ligne) > 11 and ligne[11] else None
                        )
                        equipe = equipes.get(str(ligne[12]).strip().upper()) if len(ligne) > 12 and ligne[12] else None
                        if fonction is None or chantier is None or (len(ligne) > 12 and ligne[12] and equipe is None):
                            raise ErreurImportPaie(
                                "La correction référence une Fonction, un Chantier ou une Équipe absente."
                            )
                        nom = str(ligne[0]).strip()
                        salaire = salaire_pour_la_fiche(ligne, employe.salaire)
                        affectation_change = employe.fonction_id != fonction or (
                            employe.statut == EmployeeStatut.ACTIF
                            and (
                                employe.chantier_id != chantier or (equipe is not None and employe.equipe_id != equipe)
                            )
                        )
                        changes = (
                            (Groupe.IDENTITE, employe.nom_prenom != nom),
                            (Groupe.EMPLOI, affectation_change),
                            (Groupe.REMUNERATION, employe.salaire != salaire),
                        )
                        autoriser_mise_a_jour(droits, [groupe for groupe, change in changes if change])
                        employe.nom_prenom = nom
                        employe.fonction_id = fonction
                        # Un inactif n'a ni chantier ni équipe (contrainte d'affectation) : son retour passe par la
                        # réembauche, jamais par l'alignement de la fiche (KAN-340).
                        if employe.statut == EmployeeStatut.ACTIF:
                            employe.chantier_id = chantier
                            if equipe is not None:
                                employe.equipe_id = equipe
                        if employe.salaire != salaire:
                            employe.salaire = salaire  # le type se déduit du montant (modèle Employee)
                    journal.nombre_elements = len(corrections.aligner)
            if corrections.creer:
                action = self._auditeur.auditer(
                    session, "PAIE_IMPORT_CREATION_EMPLOYE", TypeOperation.CREATE, "Employee"
                )
                async with action as journal:
                    for correction in corrections.creer:
                        ligne = par_numero.get(correction.numero_ligne)
                        if ligne is None or len(ligne) <= 12:
                            raise ErreurImportPaie(
                                "La création doit viser une ligne proposée par l'analyse du fichier joint."
                            )
                        cin = str(ligne[2]).strip()
                        if cin.upper() in employees:
                            raise ErreurImportPaie("Le CIN de cette ligne n'est plus inconnu.")
                        fonction = fonctions.get(str(ligne[1]).strip().upper()) if ligne[1] else None
                        chantier = chantiers.get(str(ligne[11]).strip().upper()) if ligne[11] else None
                        equipe = equipes.get(str(ligne[12]).strip().upper()) if ligne[12] else None
                        if fonction is None or chantier is None or (ligne[12] and equipe is None):
                            raise ErreurImportPaie(
                                "La création référence une Fonction, un Chantier ou une Équipe absente."
                            )
                        if mois_du_jour(correction.date_embauche) > periode:
                            raise ErreurImportPaie(
                                f"Ligne {correction.numero_ligne} : la date d'embauche ne peut pas dépasser "
                                f"{afficher_periode(periode)}, le mois importé."
                            )
                        autoriser_creation(
                            droits,
                            cin,
                            correction.date_naissance,
                            correction.date_embauche,
                            mineur_confirme=correction.confirmer_mineur,
                            proches=proches[correction.numero_ligne],
                            doublon_confirme=correction.confirmer_doublon,
                        )
                        employe = Employee(
                            nom_prenom=str(ligne[0]).strip(),
                            cin=cin,
                            date_naissance=correction.date_naissance,
                            date_embauche=correction.date_embauche,
                            fonction_id=fonction,
                            chantier_id=chantier,
                            equipe_id=equipe,
                            salaire=salaire_pour_la_fiche(ligne),
                        )
                        session.add(employe)
                        employees[cin.upper()] = employe
                    journal.nombre_elements = len(corrections.creer)
            await session.flush()
        return await self.analyser(session, contenu, periode)
