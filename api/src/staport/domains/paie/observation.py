MOTIF_STC = "STC"
MOTIF_ABANDON = "Abandon"
MOTIFS_SORTIE = (MOTIF_STC, MOTIF_ABANDON)


def est_stc_ou_sortie(observation: str | None) -> bool:
    """Règle STC : exactement « STC » ou « sortie », sans casse ni espaces superflus."""
    return observation is not None and observation.strip().lower() in {"stc", "sortie"}


def motif_de_observation(observation: str | None) -> str | None:
    """Le motif de départ que pose l'observation du bulletin : « STC » donne STC, « sortie » donne Abandon."""
    if not est_stc_ou_sortie(observation):
        return None
    return MOTIF_STC if (observation or "").strip().lower() == "stc" else MOTIF_ABANDON
