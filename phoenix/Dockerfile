# Image staport-intelligence-phoenix : traces OpenTelemetry et observabilité de l'IA (site/docs/ia, T18). Arize Phoenix officiel,
# épinglé par version et digest ; un seul conteneur, traces dans la base `phoenix` du PostgreSQL de l'ERP (sauvegardée avec lui).
FROM arizephoenix/phoenix:version-23.4.0@sha256:0c984da94a6a911261c0fd644119c942f2174c07edc93a905b30131daf9a6ee8
# Aucune télémétrie vers Arize ; /data ne sert qu'aux exports. Conservation SANS LIMITE (0 = aucune purge automatique) :
# les traces servent à analyser ce qui s'est passé et à améliorer l'agent ; seul le propriétaire les supprime, depuis l'interface.
ENV PHOENIX_TELEMETRY_ENABLED=false \
    PHOENIX_WORKING_DIR=/data \
    PHOENIX_DEFAULT_RETENTION_POLICY_DAYS=0 \
    PHOENIX_ENABLE_AUTH=true \
    PHOENIX_DISABLE_AGENT_ASSISTANT=true
# Sain quand le serveur répond : les services qui envoient des traces attendent ce signal (docker-compose.yml) au lieu de
# perdre leurs premiers lots. L'image n'a pas de shell : le contrôle passe par son Python.
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --start-interval=3s --retries=3 \
  CMD ["/usr/bin/python3.13", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:6006/healthz', timeout=4)"]
