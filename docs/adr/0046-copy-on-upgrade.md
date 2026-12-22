# ADR 0046 — Offline copy-on-upgrade for the restricted Docker preview

Status: accepted.

## Discovery

The launcher rejected changed image digests. Replacing its environment can accidentally lose project identity or downgrade an already migrated database. Users need an explicit upgrade with predictable rollback, without introducing a mutable latest tag or production updater.

## Delivery

Accept a reviewed extracted quickstart artifact with valid pinned image references and byte-identical Compose topology. For default-project local installations, stage a unique stopped Compose project, pull before downtime, establish distinct named volumes from actual API/worker mounts, stop writers, verify no running container uses either volume, and stream a verified offline SQLite snapshot using the installed pinned backend. SQLite opens the source database in read-only mode; the mount allows WAL/SHM bookkeeping. Restore to the empty candidate volume using the same maintenance contract. Preserve token and original release files. Switch a local selector atomically only after restoration, then health-wait the new stack. Never overwrite or remove the prior volume. Rollback requires explicit acknowledgement that the previous snapshot will be visible instead of newer changes. Retain every project and backup; there is no silent fallback or automatic prune. Mutating launcher commands share an exclusive local directory lock.

## Postmortem / evidence

Shell syntax and launcher fake-Docker regression tests cover success, isolated project selection, token preservation, rollback, pull/backup/restore/start errors, active volume and lock guards, and rejection of topology changes. CI Compose smoke additionally exercises the offline copy against real named volumes and verifies the restored synthetic agent. That smoke and managed launcher/platform acceptance have not been run locally. Deployment, runtime, data and supply-chain gates remain open. Digest checks are not artifact authentication; only reviewed artifacts are supported. Residual risks include host/daemon loss during cutover, disk exhaustion, SQLite WAL/SHM bookkeeping constraints, retained credentials and snapshots, an operator starting another project manually, and rollback exposing older data. No HA, in-place topology migration, automatic forward recovery or real-provider support. Use the offline runbook for ambiguous state.
