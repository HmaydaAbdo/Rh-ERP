from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.auth.dependencies import Contexte, exiger
from staport.domains.common.pagination import Pagination, pagination
from staport.platform.base_de_donnees import session_requete

from .schemas import BanqueCreationRequete, BanqueModificationRequete, BanqueRecherche, BanqueReponse

Session = Annotated[AsyncSession, Depends(session_requete)]
PageBanques = Annotated[Pagination, Depends(pagination("nom", frozenset({"id", "nom", "sigle", "genre_directeur"})))]
banques = APIRouter(prefix="/banks", tags=["Banques"])


@banques.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(exiger("BANQUE_WRITE"))])
async def creer(corps: BanqueCreationRequete, session: Session, contexte: Contexte) -> BanqueReponse:
    return await contexte.banques.creer(session, corps)


@banques.put("/{identifiant}", dependencies=[Depends(exiger("BANQUE_WRITE"))])
async def modifier(
    identifiant: int, corps: BanqueModificationRequete, session: Session, contexte: Contexte
) -> BanqueReponse:
    return await contexte.banques.modifier(session, identifiant, corps)


@banques.get("/{identifiant}", dependencies=[Depends(exiger("BANQUE_READ"))])
async def lire(identifiant: int, session: Session, contexte: Contexte) -> BanqueReponse:
    return await contexte.banques.lire(session, identifiant)


@banques.post("/search", dependencies=[Depends(exiger("BANQUE_READ"))])
async def rechercher(page: PageBanques, session: Session, contexte: Contexte, corps: BanqueRecherche | None = None):
    return await contexte.banques.rechercher(session, corps, page)


@banques.delete(
    "/{identifiant}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    dependencies=[Depends(exiger("BANQUE_DELETE"))],
)
async def supprimer(identifiant: int, session: Session, contexte: Contexte) -> None:
    await contexte.banques.supprimer(session, identifiant)
