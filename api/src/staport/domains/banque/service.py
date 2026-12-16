from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.common.audit_contexte import Auditeur, TypeOperation
from staport.domains.common.optimiste import verifier_version
from staport.domains.common.pagination import Pagination
from staport.domains.common.schemas import Page, creer_page

from . import repository
from .exceptions import BanqueDejaExistante, BanqueIntrouvable, BanqueUtilisee
from .models import Banque
from .schemas import BanqueCreationRequete, BanqueModificationRequete, BanqueRecherche, BanqueReponse


def _reponse(banque: Banque, effectif: int = 0) -> BanqueReponse:
    return BanqueReponse(
        id=banque.id,
        version=banque.version,
        nom=banque.nom,
        sigle=banque.sigle,
        genre_directeur=banque.genre_directeur,
        effectif=effectif,
    )


class ServiceBanque:
    def __init__(self, auditeur: Auditeur) -> None:
        self._auditeur = auditeur

    async def rechercher(
        self, session: AsyncSession, criteres: BanqueRecherche | None, page: Pagination
    ) -> Page[BanqueReponse]:
        async with session.begin():
            lignes, total = await repository.rechercher(session, (criteres or BanqueRecherche()).recherche, page)
            effectifs = await repository.effectifs(session, [ligne.id for ligne in lignes])
            contenu = [_reponse(ligne, effectifs.get(ligne.id, 0)) for ligne in lignes]
        return creer_page(contenu, page.taille, page.page, total)

    async def lire(self, session: AsyncSession, identifiant: int) -> BanqueReponse:
        async with session.begin():
            ligne = await self._obtenir(session, identifiant)
            return _reponse(ligne, (await repository.effectifs(session, [identifiant])).get(identifiant, 0))

    async def creer(self, session: AsyncSession, requete: BanqueCreationRequete) -> BanqueReponse:
        action = self._auditeur.auditer(session, "BANQUE_CREATION", TypeOperation.CREATE, "Bank")
        async with session.begin(), action as cible:
            if await repository.existe(session, requete.nom, requete.sigle):
                raise BanqueDejaExistante(f"{requete.nom} / {requete.sigle}")
            ligne = Banque(nom=requete.nom, sigle=requete.sigle, genre_directeur=requete.genre_directeur)
            session.add(ligne)
            await session.flush()
            cible.identifiant = ligne.id
            return _reponse(ligne)

    async def modifier(
        self, session: AsyncSession, identifiant: int, requete: BanqueModificationRequete
    ) -> BanqueReponse:
        action = self._auditeur.auditer(session, "BANQUE_MODIFICATION", TypeOperation.UPDATE, "Bank", identifiant)
        async with session.begin(), action:
            ligne = await self._obtenir(session, identifiant)
            verifier_version(requete.version, ligne.version)
            if await repository.existe(session, requete.nom, requete.sigle, identifiant):
                raise BanqueDejaExistante(f"{requete.nom} / {requete.sigle}")
            ligne.nom = requete.nom
            ligne.sigle = requete.sigle
            ligne.genre_directeur = requete.genre_directeur
            await session.flush()
            return _reponse(ligne, (await repository.effectifs(session, [identifiant])).get(identifiant, 0))

    async def supprimer(self, session: AsyncSession, identifiant: int) -> None:
        action = self._auditeur.auditer(session, "BANQUE_SUPPRESSION", TypeOperation.DELETE, "Bank", identifiant)
        async with session.begin(), action:
            ligne = await self._obtenir(session, identifiant)
            await session.delete(ligne)
            try:
                await session.flush()
            except IntegrityError as erreur:
                raise BanqueUtilisee from erreur

    @staticmethod
    async def _obtenir(session: AsyncSession, identifiant: int) -> Banque:
        ligne = await repository.par_id(session, identifiant)
        if ligne is None:
            raise BanqueIntrouvable(identifiant)
        return ligne
