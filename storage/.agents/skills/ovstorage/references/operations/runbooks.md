# Operate and recover a Storage APIs deployment

Documentation source: the operator runbooks in the [published Omniverse Storage APIs Developer Guide 1.3.0 documentation](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/index.html).
Use this reference when a deployed stack worked and a capability has degraded.
For first-deployment limitations use [known issues](known-issues.md); for release
validation use [integration tests](integration-tests.md).

## First response: preserve evidence and locate the failure

Record the failing operation, its resource address, time, affected clients and recent
changes. Inspect pod status/restarts, readiness events and the affected service's logs
before restarting. Compare the same operation through ingress and from inside the
cluster, then distinguish a failed capability from a failed service.

```bash
kubectl -n <namespace> get pods,svc,endpoints
kubectl -n <namespace> describe pod <failing-pod>
kubectl -n <namespace> logs <failing-pod> --since=30m
kubectl -n <namespace> get events --sort-by=.lastTimestamp
```

| Observed behavior | Next task |
|---|---|
| Clients cannot find services | [Inspect Discovery](#inspect-discovery) |
| Stat/read fails or reads become slow | [Isolate the read path](#isolate-the-read-path) |
| Reads work but remote changes remain stale | [Trace notifications](#trace-notifications) |
| Reads work but metadata/history fails; or permissions/identity fail broadly | [Recover database dependencies](#recover-database-dependencies) |
| Access fails after rotation or on a regular expiry interval | [Repair credential delivery](#repair-credential-delivery) |
| External calls fail while in-cluster calls work; certificate errors | [Restore TLS](#restore-tls) |
| DNS errors, refusal, timeout or throttling | [Check connectivity and capacity](#check-connectivity-and-capacity) |
| Non-AWS S3 accepts authentication but rejects some operations | [Validate S3 capabilities](#validate-s3-capabilities) |
| New deployment/configuration fails | [Upgrade or roll back safely](#upgrade-or-roll-back-safely) |

## Inspect Discovery

Use [Auto Discovery Service 1.1.1](../deployment/discovery-service.md), its Kubernetes
Service annotations and schema-version-2 catalog at **`/api/v2/services`**. Compare
advertisements with Services, ready endpoints and operator logs; validate each advertised
endpoint from the client's network. Check the enabled annotation, capability gRPC port,
visibility and external endpoint overrides. Live Edit uses capability port **50001**.
An advertised route is not proof of readiness, access or reachability. Refresh a client's
cached catalog to distinguish stale client state from the current registry.

Source conflict: the release guide's Discovery, triage and certificate runbooks still
show `/v2alpha/services`, sometimes addressed to Storage port 8012. Those examples do
not establish the catalog endpoint for the component pinned by the same release.
Use the pinned operator's `/api/v2/services` route and the actual Discovery Service,
rather than sending a catalog probe to Storage.

## ImagePullBackOff

Use the Pod's sanitized pull-error event to distinguish a missing image, denied
access, Secret wiring, and network/TLS failure. Report all three independent
checks below as verified, failed, or awaiting evidence:

1. **Selected version:** compare the manifest's complete repository and tag/digest
   with the selected release inventory. Do not change versions to bypass the error.
2. **Exact artifact availability:** verify that this exact image reference can be
   resolved in the registry using the customer's authorized local access. A matching
   release-table entry or successful chart download is insufficient. An access denial
   does not prove the image is absent; retain the sanitized registry error and the
   unresolved existence/access distinction. Do not claim this check ran from prose.
3. **Node access:** verify local NGC key validity and org/team entitlement without
   printing it. Confirm the referenced pull Secret exists in the Pod's namespace,
   the Pod uses it, and its registry is **nvcr.io**, not a catalog or Helm hostname.
   Never dump Secret auth values. Keep registry credentials distinct from backend
   and application tokens.

For imported MicroK8s images, use that node's local inventory for the availability
check and match the exact manifest name/tag:

```bash
microk8s ctr images ls
```

Use the documented local-only `imagePullPolicy: Never` only when that image is
present on the scheduled node. An import on one node is not availability on every
node. If the image reference, namespace or error is missing, request those
non-secret details while explaining the checks; do not invent the diagnosis.

## Isolate the read path

1. Stat a known resource with the caller's token, then request its content. A successful
   stat narrows a subsequent failure to transfer; it does not prove the transfer succeeded.
2. Correlate Storage logs with backend access denial, timeout or throttling. Distinguish
   latency that grows with object size from a roughly constant per-request delay.
3. Include cache health and invalidation in the diagnosis even when the symptom
   looks like a network/backend failure. Inspect metadata-cache health and invalidation. A cache outage can degrade reads to
   origin traffic; stale data with successful requests points toward notifications.
4. For a presigned redirect, test the actual object-store destination from the **client's**
   network. Service connectivity does not establish client DNS, firewall or TLS access.
   Keep bearer credentials and presigned URLs out of logs.

Treat the returned transfer destination as a separate credential boundary. Verify
its parsed scheme, host and effective port against the selected backend's allowed
transfer origins; a hostname substring is not an origin check. Use only that
transfer's documented authentication and headers after destination validation.
Never automatically forward the Storage-service bearer token or caller cookies
to another origin, including a later redirect. If the destination cannot be
verified, stop the dependent transfer while continuing independent diagnosis.

For authenticated curl examples, set `API_HEADERS_FILE` to an owner-readable file outside the repository containing the Authorization header supplied by the credential provider. Do not print it, enable tracing, or use curl `-L`: redirects must not forward the caller token to another origin. The argument contains only a file path; retain normal HTTPS certificate verification.

```bash
curl -q --head --silent --show-error --output /dev/null --write-out '%{http_code}\n' \
  --header "@${API_HEADERS_FILE:?Path to protected Authorization header file}" \
  "https://<storage-host>/v1alpha/fileobject/by-address/<url-encoded-address>"
```

Restore the failing dependency, tune concurrency down under throttling, and verify stat
plus complete small/large reads, normal latency distribution and recovered cache behavior.
Use [Storage API behavior](../apis/storage-api.md) and
[production Storage configuration](../deployment/production-adapter-stack.md).

## Trace notifications

Follow the chain: object store -> backend subscription/queue -> Storage event consumer ->
Event Aggregation -> RabbitMQ -> Event Consumer -> subscribed client. Use
[Notifications API](../apis/notifications-api.md) and the
[deployment reference](../deployment/production-adapter-stack.md) for the released services.

- Measure source-queue active/dead-letter counts and growth before scaling. A growing
  backlog is delayed work; over-broad subscriptions can overwhelm otherwise healthy consumers.
- Scope subscriptions to required containers. Check TTL and dead-letter-on-expiration:
  expiry without dead-lettering can turn backlog into silent loss.
- Give independent environments their own queues/subscriptions. Competing consumers on
  one queue each receive only a subset; they are not independent broadcast subscribers.
- Once inflow is correctly scoped, tune receive batch size/workers against measured
  throughput and downstream capacity. Change Terraform/GitOps-owned resources at their source.
- At-least-once delivery permits duplicates. Make consumers idempotent using resource
  address plus version/ETag; investigate processing that succeeds before its acknowledgement
  fails. Do not classify every duplicate as data corruption.
- Review dead-lettered work separately; it does not drain automatically. Re-drive or
  discard only through a deliberate recovery decision, preserving needed events.

Verify queue depth remains near its healthy baseline, dead-letter growth stops, and a real
write becomes visible to a subscribed client within the expected interval. For thumbnail
queues use [Thumbnail operations](../deployment/thumbnail-service.md); for collaborative
state use [Live Edit operations](live-edit.md).

## Recover database dependencies

Determine which database owns the failed capability. Storage metadata failures can leave
plain object access working; a Permission database failure can appear as widespread access
denial; identity lookup failures point toward User Info and its backing dependencies.
Read connection/authentication/pool errors before changing pods.

Check database primary/volume status, service-to-database DNS and TCP connectivity,
credential synchronization, connection count and pool limits. Recover the existing database
first; restarting its consumers during the outage can discard evidence and create crash loops.
Under pool pressure, compare workload and server capacity before raising limits.
Never delete/recreate a persistent database as a restart substitute.

Verify the specific metadata/history, permission or identity operation and normal connection
usage, not just database pod readiness. See [Permission API](../apis/permissions-api.md)
and [User Info deployment](../deployment/userinfo-service.md).

## Repair credential delivery

Identify the rejected credential and action/resource; authentication expiry and missing
permission grants require different fixes. Trace the credential from its issuer/vault to
ExternalSecret, Kubernetes Secret, pod mount/environment and consuming process.

- Confirm ExternalSecret synchronization and source availability without printing secret data.
- Environment-injected Secret values are fixed for a pod's lifetime. Rotate through the
  deployment source, then roll the consuming deployment when required.
- In the answer, distinguish environment replacement from mounted-file reload:
  mounted files only help if the application rereads them. For renewable access-token files,
  inspect the provisioner's health and file freshness; recurring expiry indicates refresh failure.
- For workload identity, confirm the federated trust and ServiceAccount identity still agree.
- Fix the vault/issuer/provider before discarding a last working secret. Do not embed a
  replacement credential directly into a running deployment as the lasting fix.

Verify the operation now and across the next renewal interval. For S3, follow Storage 1.2.3's
explicit nested `credentials` configuration; do not assume omission enables an AWS credential
chain. See [production adapter configuration](../deployment/production-adapter-stack.md).

## Restore TLS

Inspect the certificate actually served, with the requested hostname/SNI. Distinguish expiry,
not-yet-valid dates, missing hostname SAN and unknown trust authority. Compare external and
internal paths to locate ingress versus dependency failure. For cert-manager, inspect
Certificate readiness and CertificateRequest/Order/Challenge errors before forcing renewal.

Fix issuer/challenge or hostname/trust configuration, then verify a valid certificate is
served and callers succeed with normal verification. For OIDC signing-key rollover, establish
that the current JWKS is reachable; only then refresh/restart a consumer that cannot reload it.
Keep deployment-managed TLS changes in its normal release workflow. Verification bypasses
are not a completed repair. Use [ingress and authentication configuration](../deployment/production-adapter-stack.md).

## Check connectivity and capacity

For a proxy task, collect the actual backend destinations, required internal bypass
destinations, proxy endpoint/authentication reference and trust requirements first.
Keep three paths separate: service-to-backend outbound requests, the incoming API
reverse proxy, and client-to-object-store transfers. Prepare a check for each affected
path, including both proxied and bypassed requests; success on one path does not
establish the others. Keep destination and proxy TLS verification enabled.

Read the selected version's [backend endpoint definitions](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend.html)
and [connectivity runbook](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/runbooks/connectivity.html).
The [Contour HTTPProxy reference](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/http-proxy.html)
describes ingress, not an outbound proxy schema. Verify the applicable client/service
parameter definition before emitting proxy variables or `NO_PROXY`; do not invent a
blanket bypass list. If the available source does not define the requested setting,
identify that gap while continuing the separate network-check plan.

Test DNS, then TCP, TLS and authentication from the affected pod/network. Compare another
pod, namespace or node to isolate NetworkPolicy versus node routing/egress. When minimal
service images lack diagnostic tools, use an approved diagnostic environment with equivalent
network placement instead of assuming `curl`, `nc` or a shell exists in the service image.

Add missing dependency/region/identity-provider destinations through infrastructure
configuration; keep required DNS and transfer endpoints reachable. Hard refusal and a black-hole
timeout have different capacity effects: timeouts can exhaust connections while waiting.
For explicit throttling, reduce source concurrency and check backend limits before increasing
load. Recheck redirected transfers from the client's network separately.

Verify the affected user operation plus latency/error recovery. Do not restart healthy
adapters solely because an upstream provider is unavailable.

## Validate S3 capabilities

Successful basic read/write does not certify an S3-compatible endpoint. Explicitly configure
addressing style and actual versioning support; inference from the endpoint string and absent
runtime versioning detection are insufficient. Use the released endpoint schema and credentials
in [production deployment](../deployment/production-adapter-stack.md).
Anonymous credentials are for read-only access, not an authenticated write fallback.

Exercise stat, list, versioned read, conditional write, copy, move, multipart upload and
presigned redirect transfer. Validate that accepted write preconditions are actually enforced.
Treat ETags as opaque validators, not content hashes. Check operation-specific gaps including
bodyless copy returning 411, partial version listings, key-length constraints and checksum/trailer
support. Raise limits only to capabilities the backend really supports. Record the backend/version
and failed capability; disable dependent functionality deliberately if unsupported.

## Upgrade or roll back safely

Before upgrading, retain the deployed chart/image versions, complete ordered values and a
recoverable state backup as appropriate. Read migration notes for **every crossed version**;
renamed/removed properties may be silently ignored. Consult the applicable client/service
compatibility information and record unconfirmed combinations rather than assuming support.

After failure, distinguish startup configuration rejection, readiness/dependency failure and
an applied database/data-format migration. Inspect migration/init logs and compare effective
values. Image rollback does not reverse a schema migration or make new-format data readable.

For an image/configuration change without incompatible state changes, restore the matching
chart/image and values through the original deployment mechanism. For GitOps, change the
repository/pipeline source rather than applying a rollback it will immediately undo.
If state migrated, establish backward compatibility first; otherwise fix forward or restore a
pre-upgrade backup. Restoring that snapshot loses writes made after its recovery
point unless they can be independently recovered and reconciled. State that loss
boundary and obtain the operator's recovery decision before proposing a restore.

Verify rollout/readiness, the originally failed capability and previously healthy capabilities.
Reconcile lasting incident fixes into deployment source and confirm deployed versions match it.
For Nucleus content migration use [the separate migration workflow](migration.md).

