"""Port vers les comptes de connexion : le domaine Employés ne touche pas aux tables d'authentification.

Implémenté par `ServiceUtilisateur` ; appelé dans la transaction de la sortie, de son annulation, de la réembauche
ou de la suppression."""

from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession


class ComptesEmploye(Protocol):
    async def desactiver_comptes_employe(self, session: AsyncSession, employee_id: int) -> list[str]:
        """Désactive les comptes liés et coupe leurs sessions ; renvoie les noms d'utilisateur touchés."""
        ...

    async def reactiver_comptes_employe(self, session: AsyncSession, employee_id: int) -> list[str]:
        """Réactive les comptes liés désactivés ; renvoie les noms d'utilisateur touchés."""
        ...

    async def comptes_desactives_employe(self, session: AsyncSession, employee_id: int) -> list[str]:
        """Les noms d'utilisateur des comptes liés désactivés (proposés à la réactivation)."""
        ...

    async def comptes_lies_employe(self, session: AsyncSession, employee_id: int) -> list[str]:
        """Les noms d'utilisateur de tous les comptes liés, actifs ou non."""
        ...

    async def detacher_comptes_employe(self, session: AsyncSession, employee_id: int) -> list[str]:
        """Détache les comptes liés de la fiche (ils restent, sans employé) ; renvoie les noms d'utilisateur touchés."""
        ...
