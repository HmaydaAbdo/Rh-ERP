"""Le vocabulaire des sorties : deux motifs seulement, « STC » et « Abandon ».

L'observation d'un bulletin porte ce motif tant que l'employé est sorti à ce mois ; elle n'est que le reflet de la
sortie (`employe_sortie`), qui reste la vérité. « sortie » n'existe plus : un fichier ou un écran qui l'envoie encore
est rangé sous « Abandon » dès l'entrée, et la base ne le contient plus (migration 0023)."""

MOTIF_STC = "STC"
MOTIF_ABANDON = "Abandon"
MOTIFS_SORTIE = (MOTIF_STC, MOTIF_ABANDON)

# Les mêmes motifs, tels que la base les compare (minuscules, sans espaces) : une seule définition pour tout le SQL.
MARQUEURS_SQL = tuple(motif.casefold() for motif in MOTIFS_SORTIE)

# Ce que les fichiers anciens écrivent encore pour dire « Abandon ».
_ANCIENS_MOTS = {"sortie": MOTIF_ABANDON}


def motif_de_observation(observation: str | None) -> str | None:
    """Le motif de sortie que pose l'observation, sans casse ni espaces superflus ; `None` si elle n'en pose aucun."""
    cle = (observation or "").strip().casefold()
    for motif in MOTIFS_SORTIE:
        if cle == motif.casefold():
            return motif
    return _ANCIENS_MOTS.get(cle)


def est_sortie(observation: str | None) -> bool:
    return motif_de_observation(observation) is not None


def normaliser_observation(observation: str | None) -> str | None:
    """À l'entrée (écran, fichier) : un marqueur de sortie prend sa forme officielle, le reste est inchangé."""
    return motif_de_observation(observation) or observation
