# Migrate Enterprise Nucleus content to Storage APIs

A planning-only answer still needs source/target scope, read-only source copies,
identity mapping and permission grants, persistent work state, content/checkpoint
reconciliation and restricted-user verification. Identify the exact migration tool
and an approved compatible target as prerequisites; the fixed older `published`
inventory does not contain migration-tool 0.1.0. Preserve that release unless the
user approves changing it. Describe future validation only within the user's
execution scope, and never equate a migration plan with transferred data.

Documentation source: the migration guidance in the [published Omniverse Storage APIs Developer Guide 1.3.0 documentation](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/index.html) and the [released NGC inventory](../changelog.md#published-ngc-artifact-versions).
Migration belongs to the released [1.3.0 profile](../../GUIDE.md#release-selection),
not the fixed previous `published` profile. The release inventory names container
`migration-tool:0.1.0`, while the documented examples use
`nvcr.io/nvidia/omniverse/ov-nucleus-migration:0.1.0`. This registry-name mapping
remains a documentation discrepancy: on 2026-10-07 the collection and exact image
metadata query verify `nvcr.io/nvidia/omniverse/migration-tool:0.1.0`, while the docs coordinate returns 403
to the current profile. Inspect the acquired migration-tool image's CLI before
translating the documented invocation; metadata does not prove binary equivalence.
Use this reference for the workflow and the verified artifact's `generate-config`
command for its supported configuration.

## Establish scope and prerequisites

The tool reads Nucleus and writes one-way to Storage APIs. It migrates the production
branch's file content, numbered checkpoints and current heads, translated ACLs,
metadata and optional tags. It does not migrate accounts/passwords, other branches,
channels, live objects, mounts, empty folders or deletions. `.thumbs` and `/.system/`
are excluded unless explicitly enabled. Preserve these scope limits in the migration plan.

Before running:

- Require Nucleus **111 or newer**. Older metadata requires upgrading Nucleus and
  starting it once to convert the database before taking the migration snapshot.
- Provide Docker with NGC image access, copies of `meta.1.1` and `usergroups.1.0`, and
  a read-only mount of `content.1.1`. Copy optional `tags-db/Tagging.db` for tags.
  Prefer a short maintenance stop for a consistent database copy; a live copy can
  be inconsistent. Resume Nucleus after the snapshot if migration runs alongside it.
- Use an authenticated deployment with Storage, Permission, User Info and Discovery.
  See [production deployment](../deployment/production-adapter-stack.md),
  [Discovery](../deployment/discovery-service.md) and
  [User Info](../deployment/userinfo-service.md).
- The destination address must be configured in Storage and **empty before the first run**.
  Existing data and policies are not removed automatically and can collide.
- Permission Service must use **Postgres mode**; config-file policies are read-only.
  Set `evaluationPriority: permit` for Storage `object` and `folder` resource types
  so translated Nucleus ACLs retain their intended decisions.
- The migration identity needs destination writes, policy `permissions:edit`, and
  reads of migrated content/metadata for verification. For Permission Service
  metadata operations, grant `permissions:meta:read` for reads and
  `permissions:meta:write` for writes; grant only the actions the workflow uses.
  These are separate grants in the [Permission Service 0.0.53 deployment manual](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/deployment.html),
  not a combined `permissions:meta` action. `permissions:view` is needed for manual
  policy inspection.
- Preserve a persistent **WORK_DIR** for manifests, progress and logs. Reserve roughly
  50 GB for large servers in addition to database copies. Never delete it between runs.
  Each source/destination pair needs its own work directory.

## Configure a reproducible run

The deployment selector's `MIGRATION_IMAGE_REPOSITORY` and `MIGRATION_IMAGE_TAG`
are informational inventory fields. They do not set `MIGRATION_IMAGE` or launch
migration. After verifying image access and CLI behavior as described above, set
`MIGRATION_IMAGE` explicitly to the verified coordinate or digest.

Print the released tool's configuration template, then adapt one TOML file used by
all phases. Keep secrets in the supported secret/token files rather than printed output.

```bash
: "${MIGRATION_IMAGE:?Set the verified 0.1.0 migration image coordinate or digest locally}"
IMAGE="$MIGRATION_IMAGE"
docker run --rm "$IMAGE" generate-config
```

Set these according to the chosen host mounts:

| Configuration | Meaning |
|---|---|
| `metadb`, `userdb`, optional `tagsdb` | Snapshot paths inside the container |
| `nucleus_content_dir` **or** `backup_content_dir` | Live read-only content directory, or a Nucleus backup export; use exactly one |
| `progress_dir`, `logs_dir`, `manifest` | Paths under the persistent mounted work directory |
| `storage_api_url` | Discovery base URL, used to resolve APIs and login settings; not the Storage API endpoint |
| `destination_address` | Registered destination root/prefix beneath which Nucleus paths are written |
| `aliased_omniverse_url` | Optional original Nucleus URL; configure the corresponding Storage alias for legacy checkpoint links |
| `check_permission_evaluation_priority` | Keep the safety check enabled |
| `skip_content`, `skip_permissions`, `skip_metadata`, `skip_tags` | Deliberate scope exclusions, not workarounds for failed dependencies |
| `include_folder`, `source_path`, `heads_only` | Optional subset/root mapping/history controls; `heads_only` loses historical checkpoint links |

`auth_type = "device"` prompts for browser login during authenticated phases.
Unattended alternatives are `client_credentials`, `refresh_token` and
`access_token_file`; use `generate-config` for their sections. With rotating refresh
tokens, use `--save-auth` so restarted runs can use the rotated token. Token-file mode
requires an external process to renew the file.

Keep the unauthenticated dashboard bound to host loopback. Configure its container
listener as `0.0.0.0:10001`, publish `127.0.0.1:10001:10001`, and use an SSH tunnel
for remote access. If `keep_dashboard_running` is true, stop the completed container
gracefully after reviewing each phase before starting the next named container.

For example, after defining existing `SOURCE_DIR`, `CONTENT_DIR` and `WORK_DIR` paths:

```bash
run_migration() {
  docker run --rm \
    -v "$SOURCE_DIR":/var/data/source:ro \
    -v "$CONTENT_DIR":/var/data/content:ro \
    -v "$WORK_DIR":/var/data/workdir \
    -p 127.0.0.1:10001:10001 \
    --name nucleus-migration "$IMAGE" \
    --config /var/data/source/migration_config.toml "$@"
}
```

The configuration must use those container paths. Add a metrics mount only if the
configuration enables metrics-file output; do not point work-state paths at ephemeral
container storage.

## Run and verify the four phases

Run one phase at a time, review its result, and retain the same configuration and work directory.

1. `run_migration scan` creates a local manifest without login or target writes.
   Review skipped/missing paths and content counts. The default encoded destination
   address limit is 1,024 bytes, including the destination prefix; percent encoding
   can exceed the limit even when a visible path looks short.
2. `run_migration retrieve-principals` maps each ACL user's Nucleus email to exactly
   one User Info identity. Nucleus accounts are not copied. Unresolved users lose their
   migrated permissions; inspect `$WORK_DIR/progress/userinfo/`, fix real-user mappings
   in `principal-overrides.json` there, and rerun. Unresolved Nucleus service accounts
   may be expected, but real-user exclusions require review.
3. `run_migration upload` writes content, policies, metadata and tags. Review failures
   and rerun to retry them; completed work is skipped. Use `docker stop nucleus-migration`
   for a graceful interruption, then resume the same command and work directory.
4. `run_migration scrub` reads back content and numbered checkpoints, hashes,
   metadata, checkpoint mappings and the optional alias. It does not write to the target.
   Require zero failures and matching source/pass counts for the enabled checks;
   investigate JSONL reports under `progress/scrub_reports/<timestamp>/`.

Also open migrated content and an old checkpoint link in a supported client. Sign in
as a user with restricted Nucleus access and verify their visible folders and denied
paths, rather than relying on the migration administrator's view.

## Catch up and cut over

A snapshot does not include later Nucleus changes. Take a fresh consistent database
snapshot, run `scan`, rerun `retrieve-principals` when identities/groups changed, and
run `upload` with the **same WORK_DIR**. A new manifest invalidates prior scrub state:
run `reset-scrub-state`, then `scrub`. This resets verification progress only; it
preserves upload progress, reports and logs. Verification-affecting settings such as
filters, destination, `heads_only`, metadata scope, path limit and alias also invalidate
scrub state.

For final cutover, make Nucleus read-only or stop it before the final snapshot, repeat
the catch-up/verification cycle, then switch clients. Retain the final snapshot and
WORK_DIR until no further catch-up is needed.

This is not bidirectional synchronization: deletions, ACL removals not covered by a
later run, and in-place head edits without a new checkpoint are not propagated.
Previously uploaded heads can remain as unreferenced versions. Do not promise automatic
cleanup or complete incremental mirroring.

## Resume, diagnose or deliberately reset

| Situation | Action |
|---|---|
| Manifest mismatch | Reconcile the snapshot/scope and run `scan`; reset scrub state before verification |
| Missing principal manifest | Run `retrieve-principals`; do not silently skip permissions |
| Permission-priority rejection | Set Storage object/folder evaluation priority to `permit`; retain the check |
| Many missing content blobs | Verify the snapshot and correct live/backup content mount |
| Alias-only scrub failures | Correct the Storage alias and rerun verification with compatible scrub state |
| Slow/stuck work | Correlate the dashboard task with Storage or Permission service throughput; reduce workers on throttling |
| Permanently unreachable target | Stop the container gracefully; transient connection failures retry indefinitely |
| Need policy review before upload | `export-policies --output /var/data/workdir/policies.json` computes locally |
| Need source blob inventory | `export-content-inventory --output /var/data/workdir/inventory.jsonl` |

Only use `reset-upload-state` when intentionally rebuilding local upload state: it
removes the upload progress database and manifest, not destination data. Then rescan,
upload and reset scrub state before verifying. `purge-policies` deletes migration-owned
policies remotely; it is not a routine retry or cutover step. Preserve the work directory
instead of manually removing its contents.
