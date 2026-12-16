"""RIB marocain : 24 chiffres (code banque 3, code ville 3, numéro de compte 16, clé 2).

La clé est celle de la norme : 97 - ((les 22 premiers chiffres x 100) modulo 97). La base applique la même règle
(`ck_employe_rib_cle`) : un RIB faux n'entre jamais dans une fiche, par aucun écran ni import."""

LONGUEUR_RIB = 24
RIB_REGLE = "Le RIB compte 24 chiffres, la clé (les deux derniers) doit être juste."


def rib_canonique(valeur: object) -> str:
    """Le RIB tel qu'enregistré : sans espaces ; un nombre lu d'Excel (flottant entier) redevient entier."""
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)
    return "".join(str(valeur or "").split())


def rib_valide(rib: str) -> bool:
    if not (len(rib) == LONGUEUR_RIB and rib.isascii() and rib.isdigit()):
        return False
    return 97 - (int(rib[:22]) * 100) % 97 == int(rib[22:])


def rib_masque(rib: str) -> str:
    """Pour l'assistant IA et les messages : seuls les quatre derniers chiffres se lisent."""
    return f"{'*' * (len(rib) - 4)}{rib[-4:]}"
