"""Chaque préfixe d'API doit être relayé par les deux proxys du frontend (écran Banques vide en production, KAN-349)."""

import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
PREFIXES = sorted(
    {
        "/" + prefixe.split("/")[1]
        for fichier in (RACINE / "api" / "src" / "staport").rglob("*.py")
        for prefixe in re.findall(r'APIRouter\(prefix="(/[^"]+)"', fichier.read_text(encoding="utf-8"))
    }
)


@pytest.mark.parametrize("prefixe", PREFIXES)
def test_nginx_relaie_le_prefixe(prefixe: str) -> None:
    configuration = (RACINE / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    blocs = re.split(r"^\s*location\s+", configuration, flags=re.MULTILINE)
    motifs = [bloc.split()[1] for bloc in blocs if bloc.startswith("~ ") and "proxy_pass http://api;" in bloc]

    assert any(re.match(motif, f"{prefixe}/search") for motif in motifs)


@pytest.mark.parametrize("prefixe", PREFIXES)
def test_le_proxy_de_developpement_relaie_le_prefixe(prefixe: str) -> None:
    configuration = (RACINE / "frontend" / "proxy.conf.js").read_text(encoding="utf-8")
    declaration = re.search(r"const apiPaths = \[(.*?)\];", configuration)

    assert declaration is not None
    assert f"'{prefixe}'" in declaration.group(1)
