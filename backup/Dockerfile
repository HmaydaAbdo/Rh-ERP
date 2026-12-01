FROM postgres:19-alpine@sha256:cac45fb483caee3668946088a1c0532db89d5285c28dbfeac889b4068296e06f

RUN apk add --no-cache age coreutils findutils tar gzip \
    && mkdir -p /backups \
    && chown postgres:postgres /backups

COPY --chmod=0755 backup-postgres.sh /usr/local/bin/backup-postgres
COPY --chmod=0755 backup-scheduler.sh /usr/local/bin/backup-scheduler

USER postgres
ENTRYPOINT ["/usr/local/bin/backup-scheduler"]
