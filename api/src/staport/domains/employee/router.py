from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.auth.dependencies import Authentifie, Contexte, exiger
from staport.domains.common.pagination import Pagination, pagination
from staport.domains.paie.periode import afficher_periode
from staport.platform.base_de_donnees import session_requete

from .attestation import TYPE_DOCX
from .cnss import classeur as classeur_cnss
from .cycles import classeur as classeur_cycles
from .droits import DOCUMENTS_TRAVAIL, GROUPES, GROUPES_EMBAUCHE, Action, Cycles, DroitsEmploye, Groupe, Mouvements
from .export_liste import classeur as classeur_liste
from .import_cnss import SituationModele, importer_cnss, modele_cnss, modele_prerempli
from .import_domiciliation import importer_domiciliations, modele_domiciliation
from .import_statuts import modele_statuts
from .repository import TRIS_PUBLICS
from .schemas import (
    AttestationTravailRequete,
    CertificatTravailRequete,
    CnssImportReponse,
    DeclarationPeriodeRequete,
    DimensionEmployes,
    DomiciliationImportReponse,
    DomiciliationSalaireRequete,
    DossierTravailReponse,
    EmployeeAnalytiqueReponse,
    EmployeeCreationRequete,
    EmployeeCycleReponse,
    EmployeeCyclesRecherche,
    EmployeeDernierMoisReponse,
    EmployeeEntrantsMoisReponse,
    EmployeeEntrantsRecherche,
    EmployeeImportAnalyse,
    EmployeeImportReponse,
    EmployeeModificationRequete,
    EmployeeMouvementsRecherche,
    EmployeePeriodeReponse,
    EmployeeRecherche,
    EmployeeReembauchePreparation,
    EmployeeReembaucheRequete,
    EmployeeRegroupementReponse,
    EmployeeReponse,
    EmployeeSortieAnnulationRequete,
    EmployeeSortieRequete,
    EmployeeSortieResultat,
    EmployeeSortiesMoisReponse,
    EmployeeSortiesRecherche,
    EmployeeStatutsAnalyse,
    EmployeeStatutsImportReponse,
    EmployeeStatutsImportRequete,
    EmployeeSuppressionBilan,
)
from .service import PermisImport

Session = Annotated[AsyncSession, Depends(session_requete)]
employees = APIRouter(prefix="/employees", tags=["Employés"])


def droits_employe(acces: Authentifie) -> DroitsEmploye:
    """Les droits de l'appelant sur Employés, lus dans la déclaration unique (`droits.py`)."""
    return DroitsEmploye.de(acces.permissions | acces.roles)


Droits = Annotated[DroitsEmploye, Depends(droits_employe)]
# Réactiver un compte de connexion à la réembauche : le droit de l'écran Comptes.
GERER_COMPTES = "USER_MANAGE"
PageEmployees = Annotated[Pagination, Depends(pagination("nomPrenom", TRIS_PUBLICS))]


MODIFIER_BANQUES = "BANQUE_WRITE"


def memorise_civilite(droits: DroitsEmploye) -> bool:
    """La civilité choisie pour un document ne reste sur la fiche que pour qui peut la modifier (KAN-356)."""
    return droits.peut(Action.MODIFIER) and droits.ecrit(Groupe.IDENTITE)


def ecrire(*groupes: Groupe) -> list[Any]:
    """Les dépendances qui exigent l'écriture de chaque groupe, donc aussi sa lecture et « Consulter »."""
    codes = {Action.CONSULTER.value} | {code for g in groupes for code in (GROUPES[g].lecture, GROUPES[g].ecriture)}
    return [Depends(exiger(code)) for code in sorted(codes)]


def delivrer(lecture: str) -> list[Any]:
    """La rubrique Documents, « Consulter » et le droit sur ce que le document imprime : la lecture de la banque pour la
    domiciliation (KAN-358), un droit propre pour l'attestation et le certificat de travail, délivrés aussi par qui ne
    voit pas la CNSS ailleurs (décision du 2026-12-22, KAN-368)."""
    return [Depends(exiger(code)) for code in ("DOCUMENT_ADMIN_EDITER", Action.CONSULTER, lecture)]


# Embaucher : Identité, Emploi et Données personnelles modifiables ; sans la Rémunération, la fiche naît sans salaire.
@employees.post(
    "",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(exiger(Action.CREER)), *ecrire(*GROUPES_EMBAUCHE)],
)
async def creer(
    corps: EmployeeCreationRequete, session: Session, contexte: Contexte, droits: Droits
) -> EmployeeReponse:
    return await contexte.employees.creer(
        session, corps, droits, peut_reactiver_chantier="CHANTIER_WRITE" in droits.autorites
    )


@employees.put("/{identifiant}", dependencies=[Depends(exiger(Action.MODIFIER))])
async def modifier(
    identifiant: int, corps: EmployeeModificationRequete, session: Session, contexte: Contexte, droits: Droits
) -> EmployeeReponse:
    return await contexte.employees.modifier(
        session, identifiant, corps, droits, peut_reactiver_chantier="CHANTIER_WRITE" in droits.autorites
    )


@employees.post("/{identifiant}/sortie", dependencies=[Depends(exiger(Action.SORTIE))])
async def sortir(
    identifiant: int, corps: EmployeeSortieRequete, session: Session, contexte: Contexte, droits: Droits
) -> EmployeeSortieResultat:
    return await contexte.employees.sortir(session, identifiant, corps, droits)


@employees.post("/{identifiant}/sortie/annulation", dependencies=[Depends(exiger(Action.SORTIE))])
async def annuler_sortie(
    identifiant: int, corps: EmployeeSortieAnnulationRequete, session: Session, contexte: Contexte, droits: Droits
) -> EmployeeSortieResultat:
    return await contexte.employees.annuler_sortie(
        session, identifiant, corps, droits, peut_reactiver_chantier="CHANTIER_WRITE" in droits.autorites
    )


@employees.get("/{identifiant}/reembauche", dependencies=[Depends(exiger(Action.REEMBAUCHER))])
async def preparer_reembauche(
    identifiant: int, session: Session, contexte: Contexte, droits: Droits
) -> EmployeeReembauchePreparation:
    return await contexte.employees.preparer_reembauche(
        session, identifiant, droits, voit_comptes=GERER_COMPTES in droits.autorites
    )


# Réembaucher : l'action, et l'écriture de l'Emploi (date d'embauche, fonction, chantier, équipe).
@employees.post("/{identifiant}/reembauche", dependencies=[Depends(exiger(Action.REEMBAUCHER)), *ecrire(Groupe.EMPLOI)])
async def reembaucher(
    identifiant: int, corps: EmployeeReembaucheRequete, session: Session, contexte: Contexte, droits: Droits
) -> EmployeeSortieResultat:
    return await contexte.employees.reembaucher(
        session,
        identifiant,
        corps,
        droits,
        peut_reactiver_chantier="CHANTIER_WRITE" in droits.autorites,
        peut_reactiver_comptes=GERER_COMPTES in droits.autorites,
    )


@employees.post("/cycles", dependencies=[Depends(exiger(Cycles.CONSULTER))])
async def cycles(
    corps: EmployeeCyclesRecherche, session: Session, contexte: Contexte, droits: Droits
) -> list[EmployeeCycleReponse]:
    return await contexte.employees.cycles(session, corps, droits)


@employees.post("/cycles/export", dependencies=[Depends(exiger(Cycles.EXPORTER))])
async def exporter_cycles(
    corps: EmployeeCyclesRecherche, session: Session, contexte: Contexte, droits: Droits
) -> StreamingResponse:
    return StreamingResponse(
        classeur_cycles(await contexte.employees.cycles(session, corps, droits)),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Cycles_emploi.xlsx"},
    )


@employees.get("/{identifiant}/periodes", dependencies=[Depends(exiger(Action.CONSULTER))])
async def periodes(
    identifiant: int, session: Session, contexte: Contexte, droits: Droits
) -> list[EmployeePeriodeReponse]:
    return await contexte.employees.periodes(session, identifiant, droits)


@employees.put(
    "/{identifiant}/periodes/declaration-cnss",
    dependencies=[Depends(exiger(Action.MODIFIER)), *ecrire(Groupe.CNSS)],
)
async def modifier_declaration_periode(
    identifiant: int, corps: DeclarationPeriodeRequete, session: Session, contexte: Contexte, droits: Droits
) -> list[EmployeePeriodeReponse]:
    """Début et fin de déclaration CNSS d'une période d'emploi close ; rend toutes les périodes de l'employé."""
    return await contexte.employees.modifier_declaration_periode(session, identifiant, corps, droits)


@employees.get("/{identifiant}", dependencies=[Depends(exiger(Action.CONSULTER))])
async def lire(identifiant: int, session: Session, contexte: Contexte, droits: Droits) -> EmployeeReponse:
    return await contexte.employees.lire(session, identifiant, droits)


@employees.post("/search", dependencies=[Depends(exiger(Action.CONSULTER))])
async def rechercher(
    page: PageEmployees,
    session: Session,
    contexte: Contexte,
    droits: Droits,
    corps: EmployeeRecherche | None = None,
):
    return await contexte.employees.rechercher(session, corps, page, droits)


@employees.post("/export", dependencies=[Depends(exiger(Action.EXPORTER)), Depends(exiger(Action.CONSULTER))])
async def exporter_liste(
    session: Session, contexte: Contexte, droits: Droits, corps: EmployeeRecherche | None = None
) -> StreamingResponse:
    """La liste filtrée en Excel ; rémunération, CNSS, banque et naissance seulement pour qui les lit."""
    return StreamingResponse(
        classeur_liste(await contexte.employees.lister(session, corps, droits), droits),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Employes.xlsx"},
    )


@employees.post(
    "/cnss-a-declarer/export",
    dependencies=[Depends(exiger(Action.EXPORTER)), Depends(exiger(GROUPES[Groupe.CNSS].lecture))],
)
async def exporter_cnss_a_declarer(
    session: Session, contexte: Contexte, droits: Droits, corps: EmployeeRecherche | None = None
) -> StreamingResponse:
    return StreamingResponse(
        classeur_cnss(await contexte.employees.a_declarer_cnss(session, corps, droits)),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=CNSS_a_declarer.xlsx"},
    )


@employees.post("/analytique", dependencies=[Depends(exiger(Action.CONSULTER))])
async def analytique(
    session: Session, contexte: Contexte, droits: Droits, corps: EmployeeRecherche | None = None
) -> EmployeeAnalytiqueReponse:
    return await contexte.employees.analytique(session, corps, droits)


@employees.post("/regroupements", dependencies=[Depends(exiger(Action.CONSULTER))])
async def regroupements(
    dimension: DimensionEmployes,
    session: Session,
    contexte: Contexte,
    droits: Droits,
    corps: EmployeeRecherche | None = None,
) -> list[EmployeeRegroupementReponse]:
    return await contexte.employees.regrouper(session, corps, dimension, droits)


@employees.get(
    "/mouvements-mois/dernier",
    dependencies=[Depends(exiger(Mouvements.SORTIES_CONSULTER, Mouvements.ENTRANTS_CONSULTER, Action.EXPORTER))],
)
async def dernier_mois_mouvements(session: Session, contexte: Contexte) -> EmployeeDernierMoisReponse:
    return EmployeeDernierMoisReponse(periode=await contexte.paies.derniere_periode(session))


@employees.post("/sorties-mois", dependencies=[Depends(exiger(Mouvements.SORTIES_CONSULTER))])
async def sorties_mois(
    corps: EmployeeSortiesRecherche, session: Session, contexte: Contexte, droits: Droits
) -> EmployeeSortiesMoisReponse:
    return await contexte.employees.sorties_mois(
        session, corps.periode, avec_montants=droits.lit(Groupe.REMUNERATION), filtres=corps
    )


@employees.post("/entrants-mois", dependencies=[Depends(exiger(Mouvements.ENTRANTS_CONSULTER))])
async def entrants_mois(
    corps: EmployeeEntrantsRecherche, session: Session, contexte: Contexte, droits: Droits
) -> EmployeeEntrantsMoisReponse:
    return await contexte.employees.entrants_mois(
        session, corps.periode, avec_montants=droits.lit(Groupe.REMUNERATION), filtres=corps
    )


def _pdf(contenu: bytes, nom: str) -> Response:
    return Response(
        contenu, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename={nom}"}
    )


@employees.post("/sorties-mois/pdf", dependencies=[Depends(exiger(Mouvements.SORTIES_EXPORTER))])
async def sorties_mois_pdf(
    corps: EmployeeSortiesRecherche, session: Session, contexte: Contexte, droits: Droits
) -> Response:
    contenu = await contexte.mouvements_pdf.generer(
        session, sorties=corps, avec_montants=droits.lit(Groupe.REMUNERATION)
    )
    return _pdf(contenu, f"Sortants_{afficher_periode(corps.periode)}.pdf")


@employees.post("/entrants-mois/pdf", dependencies=[Depends(exiger(Mouvements.ENTRANTS_EXPORTER))])
async def entrants_mois_pdf(
    corps: EmployeeEntrantsRecherche, session: Session, contexte: Contexte, droits: Droits
) -> Response:
    contenu = await contexte.mouvements_pdf.generer(
        session, entrants=corps, avec_montants=droits.lit(Groupe.REMUNERATION)
    )
    return _pdf(contenu, f"Entrants_{afficher_periode(corps.periode)}.pdf")


@employees.post("/mouvements-mois/pdf", dependencies=[Depends(exiger(Action.EXPORTER))])
async def mouvements_mois_pdf(
    corps: EmployeeMouvementsRecherche, session: Session, contexte: Contexte, droits: Droits
) -> Response:
    commun = corps.model_dump()
    contenu = await contexte.mouvements_pdf.generer(
        session,
        sorties=EmployeeSortiesRecherche.model_validate(commun),
        entrants=EmployeeEntrantsRecherche.model_validate(commun),
        avec_montants=droits.lit(Groupe.REMUNERATION),
    )
    return _pdf(contenu, f"Mouvements_{afficher_periode(corps.periode)}.pdf")


@employees.get("/import/modele", dependencies=[Depends(exiger(Action.IMPORTER))])
async def modele_import(session: Session, contexte: Contexte, droits: Droits) -> StreamingResponse:
    return StreamingResponse(
        await contexte.employees.modele_import(session, droits),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Modele_Import_Employes.xlsx"},
    )


def _permis_import(droits: DroitsEmploye) -> PermisImport:
    """Modifier une fiche, réembaucher, créer une fonction ou un chantier : chacun suit son droit. Réactiver un chantier
    clôturé ne demande que le droit d'importer (KAN-331)."""
    return PermisImport(
        modifier=Action.MODIFIER in droits.autorites,
        reembaucher=Action.REEMBAUCHER in droits.autorites,
        creer_fonctions="FUNCTION_WRITE" in droits.autorites,
        creer_chantiers="CHANTIER_WRITE" in droits.autorites,
    )


@employees.post("/import/analyse", dependencies=[Depends(exiger(Action.IMPORTER)), *ecrire(*GROUPES_EMBAUCHE)])
async def analyser_import(
    session: Session,
    contexte: Contexte,
    droits: Droits,
    file: UploadFile = File(...),  # noqa: B008
) -> EmployeeImportAnalyse:
    """Vérification de l'assistant d'import : ce qui sera créé, réembauché, mis à jour ou ignoré, sans rien écrire."""
    return await contexte.employees.analyser_import(session, await file.read(), droits, _permis_import(droits))


@employees.post("/import", dependencies=[Depends(exiger(Action.IMPORTER)), *ecrire(*GROUPES_EMBAUCHE)])
async def importer(
    session: Session,
    contexte: Contexte,
    droits: Droits,
    file: UploadFile = File(...),  # noqa: B008
    confirmer_mineurs: Annotated[bool, Query(alias="confirmerMineurs")] = False,
    creer_fonctions: Annotated[list[str] | None, Form(alias="creerFonctions")] = None,
    creer_chantiers: Annotated[list[str] | None, Form(alias="creerChantiers")] = None,
    confirmer_doublons: Annotated[list[str] | None, Form(alias="confirmerDoublons")] = None,
) -> EmployeeImportReponse:
    """Les lignes valides sont enregistrées, les autres ignorées avec leur raison (rapport dans la réponse).
    Une fonction ou un chantier inconnu n'est créé que s'il est nommé dans `creerFonctions` ou `creerChantiers` ; un
    CIN nouveau à un caractère près d'un CIN connu, que s'il est nommé dans `confirmerDoublons`."""
    return await contexte.employees.importer(
        session,
        await file.read(),
        droits,
        _permis_import(droits),
        nom_fichier=file.filename,
        confirmer_mineurs=confirmer_mineurs,
        creer_fonctions=creer_fonctions or [],
        creer_chantiers=creer_chantiers or [],
        confirmer_doublons=confirmer_doublons or [],
    )


@employees.get("/import/cnss/modele", dependencies=[Depends(exiger(Action.IMPORTER_CNSS))])
async def modele_import_cnss() -> StreamingResponse:
    return StreamingResponse(
        modele_cnss(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Modele_Import_CNSS.xlsx"},
    )


@employees.get(
    "/import/cnss/modele/prerempli", dependencies=[Depends(exiger(Action.IMPORTER_CNSS)), *ecrire(Groupe.CNSS)]
)
async def modele_import_cnss_prerempli(session: Session, situation: SituationModele) -> StreamingResponse:
    """Le même modèle, avec les employés à compléter : sortis sans début ou sans fin, ou en poste à déclarer."""
    return StreamingResponse(
        await modele_prerempli(session, situation),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Import_CNSS_a_completer.xlsx"},
    )


@employees.post("/import/cnss/analyse", dependencies=[Depends(exiger(Action.IMPORTER_CNSS)), *ecrire(Groupe.CNSS)])
async def analyser_declarations_cnss(
    session: Session,
    contexte: Contexte,
    file: UploadFile = File(...),  # noqa: B008
) -> CnssImportReponse:
    """Vérification de l'assistant d'import des déclarations CNSS : ce qui sera enregistré, remplacé ou ignoré, sans
    rien écrire."""
    return await importer_cnss(contexte.audit, session, file.filename, await file.read(), ecrire=False)


@employees.post("/import/cnss", dependencies=[Depends(exiger(Action.IMPORTER_CNSS)), *ecrire(Groupe.CNSS)])
async def importer_declarations_cnss(
    session: Session,
    contexte: Contexte,
    file: UploadFile = File(...),  # noqa: B008
) -> CnssImportReponse:
    """Déclarations CNSS (matricule, début, fin ; une cellule vide ne change rien) par CIN : les lignes valides sont
    enregistrées, les autres ignorées avec leur raison (CIN inconnu compris)."""
    return await importer_cnss(contexte.audit, session, file.filename, await file.read(), ecrire=True)


@employees.get("/import/domiciliation/modele", dependencies=[Depends(exiger(Action.IMPORTER_BANQUE))])
async def modele_import_domiciliation() -> StreamingResponse:
    return StreamingResponse(
        modele_domiciliation(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Modele_Import_Domiciliations.xlsx"},
    )


@employees.post(
    "/import/domiciliation/analyse", dependencies=[Depends(exiger(Action.IMPORTER_BANQUE)), *ecrire(Groupe.BANQUE)]
)
async def analyser_import_domiciliation(
    session: Session,
    contexte: Contexte,
    file: UploadFile = File(...),  # noqa: B008
    mettre_a_jour: Annotated[bool, Query(alias="mettreAJour")] = False,
) -> DomiciliationImportReponse:
    """Vérification de l'assistant d'import des domiciliations : ce qui sera renseigné, changé ou ignoré, sans rien
    écrire."""
    return await importer_domiciliations(
        contexte.audit, session, file.filename, await file.read(), ecrire=False, mettre_a_jour=mettre_a_jour
    )


@employees.post("/import/domiciliation", dependencies=[Depends(exiger(Action.IMPORTER_BANQUE)), *ecrire(Groupe.BANQUE)])
async def importer_domiciliation(
    session: Session,
    contexte: Contexte,
    file: UploadFile = File(...),  # noqa: B008
    mettre_a_jour: Annotated[bool, Query(alias="mettreAJour")] = False,
) -> DomiciliationImportReponse:
    """Banque et RIB par CIN : les lignes valides sont enregistrées, les autres ignorées avec leur raison. Une
    domiciliation différente de celle de la fiche ne change que si `mettreAJour` est demandé."""
    return await importer_domiciliations(
        contexte.audit, session, file.filename, await file.read(), ecrire=True, mettre_a_jour=mettre_a_jour
    )


@employees.get("/import/statuts/modele", dependencies=[Depends(exiger(Action.SORTIE))])
async def modele_import_statuts() -> StreamingResponse:
    return StreamingResponse(
        modele_statuts(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Modele_Import_Statuts.xlsx"},
    )


@employees.post("/import/statuts/analyse", dependencies=[Depends(exiger(Action.SORTIE))])
async def analyser_import_statuts(
    session: Session,
    contexte: Contexte,
    file: UploadFile = File(...),  # noqa: B008
) -> EmployeeStatutsAnalyse:
    """Statuts de sortie en lot (CIN, Statut « sortie » ou « STC ») : ce que la confirmation fera, sans rien écrire."""
    return await contexte.employees.analyser_statuts(session, await file.read())


@employees.post("/import/statuts", dependencies=[Depends(exiger(Action.SORTIE))])
async def importer_statuts(
    corps: EmployeeStatutsImportRequete, session: Session, contexte: Contexte
) -> EmployeeStatutsImportReponse:
    """Les sorties et corrections de motif confirmées dans l'assistant, au dernier mois de paie importé."""
    return await contexte.employees.importer_statuts(session, corps)


@employees.get("/{identifiant}/dossier-travail", dependencies=delivrer(DOCUMENTS_TRAVAIL))
async def dossier_travail(
    identifiant: int, session: Session, contexte: Contexte, droits: Droits
) -> DossierTravailReponse:
    """Ce que l'attestation ou le certificat imprimera : la fiche et ses périodes, CNSS et sortie comprises."""
    return await contexte.employees.dossier_travail(session, identifiant, droits)


@employees.post("/{identifiant}/attestation-travail", dependencies=delivrer(DOCUMENTS_TRAVAIL))
async def attestation_travail(
    identifiant: int, corps: AttestationTravailRequete, session: Session, contexte: Contexte, droits: Droits
) -> Response:
    """Attestation de travail d'un employé en poste et déclaré à la CNSS, en Word ; la civilité choisie reste sur la
    fiche si l'appelant peut modifier l'Identité."""
    document = await contexte.attestations.generer(
        session, identifiant, corps.civilite, date.today(), memoriser_civilite=memorise_civilite(droits)
    )
    return Response(
        document.contenu, media_type=TYPE_DOCX, headers={"Content-Disposition": f"attachment; filename={document.nom}"}
    )


@employees.post("/{identifiant}/certificat-travail", dependencies=delivrer(DOCUMENTS_TRAVAIL))
async def certificat_travail(
    identifiant: int, corps: CertificatTravailRequete, session: Session, contexte: Contexte, droits: Droits
) -> Response:
    """Certificat de travail d'un employé sorti, en Word, pour la période d'emploi close au mois `sortie` ; la civilité
    choisie reste sur la fiche si l'appelant peut modifier l'Identité."""
    document = await contexte.certificats.generer(
        session,
        identifiant,
        corps.sortie,
        corps.civilite,
        date.today(),
        memoriser_civilite=memorise_civilite(droits),
    )
    return Response(
        document.contenu, media_type=TYPE_DOCX, headers={"Content-Disposition": f"attachment; filename={document.nom}"}
    )


@employees.post("/{identifiant}/domiciliation-salaire", dependencies=delivrer(GROUPES[Groupe.BANQUE].lecture))
async def domiciliation_salaire(
    identifiant: int, corps: DomiciliationSalaireRequete, session: Session, contexte: Contexte, droits: Droits
) -> Response:
    """Lettre de domiciliation irrévocable du salaire d'un employé en poste, avec banque et RIB, en Word ; la civilité
    choisie reste sur la fiche si l'appelant peut modifier l'Identité, le destinataire (directeur ou directrice) sur la
    banque s'il peut modifier les banques (décision du 2026-12-22, KAN-358)."""
    document = await contexte.domiciliations.generer(
        session,
        identifiant,
        corps.civilite,
        date.today(),
        corps.genre_directeur,
        memoriser_civilite=memorise_civilite(droits),
        memoriser_destinataire=MODIFIER_BANQUES in droits.autorites,
    )
    return Response(
        document.contenu, media_type=TYPE_DOCX, headers={"Content-Disposition": f"attachment; filename={document.nom}"}
    )


@employees.delete(
    "/{identifiant}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    dependencies=[Depends(exiger(Action.SUPPRIMER))],
)
async def supprimer(identifiant: int, session: Session, contexte: Contexte, droits: Droits) -> None:
    await contexte.employees.supprimer(session, identifiant, peut_detacher_comptes=GERER_COMPTES in droits.autorites)


@employees.get("/{identifiant}/suppression", dependencies=[Depends(exiger(Action.SUPPRIMER))])
async def bilan_suppression(identifiant: int, session: Session, contexte: Contexte) -> EmployeeSuppressionBilan:
    """Avant la confirmation : l'historique qui interdit la suppression, et les comptes qui seront détachés."""
    return await contexte.employees.bilan_suppression(session, identifiant)
