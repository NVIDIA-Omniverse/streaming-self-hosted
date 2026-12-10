# Thumbnail Service deployment and operations

For public users, this is the deployment and service-overview route. The internal
Thumbnail API specification is not bundled in the public artifact; distinguish
that boundary when a task needs contract details. Continue supported public
deployment work without inventing inaccessible wire fields or claiming private
reference access.

The released [profile `1.3.0`](../../GUIDE.md#release-selection), documented by the
Omniverse Storage APIs Developer Guide **1.3.0**, includes Thumbnail Service chart and images **0.1.0**. The supplied
previous snapshot does not include Thumbnail. Verify the released chart and both
container images through the public catalog before deployment.
Use the public [service documentation](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/index.html)
for deployment and operations. The separately maintained API specification remains internal.

The `/0.1.0/` documentation path is updated in place by the component's release
pipeline, including prerelease builds. Record the retrieval date and content hash
when using it as evaluation evidence, and reconcile changes with the component source
for the released Thumbnail Service 0.1.0. A matching documentation URL is not proof of the installed
chart or image contents.

**Acquisition gap observed 2026-10-07:** the released chart and public docs reference
`nvcr.io/nvidia/omniverse/thumbnail-task-worker:0.1.0`, but the current NGC profile's
exact image metadata query returns 403. The collection lists the orchestrator image.
Verify customer access to both images before promising generation; a successful
chart download or orchestrator rollout alone is insufficient. Do not infer that
403 proves the worker image is absent.

One chart deploys an orchestrator and, by default, a task-worker. The orchestrator
accepts requests, consumes storage events and maintains associations; the worker
converts images and writes thumbnails through Storage. Setting
`thumbnailWorker.enabled: false` disables the worker. Generation is asynchronous:
acceptance does not prove that an image has been generated.

## Choose the task

| Task | Authoritative service reference |
|---|---|
| Install, upgrade, ingress or rollback | [Deployment](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/deployment.html) |
| Dependency endpoints, runtime limits and chart values | [Configuration](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/configuration.html) |
| Service identity and permissions | [Authentication](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/authentication.html) |
| Destination layout and recursion prevention | [Destination template](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/destination-path-template.html) |
| Missing work, queue provisioning or prefix changes | [Event consumption](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/event-consumption.html) |
| Conversion behavior and resource sizing | [Generation pipeline](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/generation-pipeline.html) |
| Find previews or understand source deletion | [Associations](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/associations.html) |
| Consume association change notifications | [Notifications](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/notifications.html) |
| Monitor or diagnose a deployment | [Observability](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/observability.html), [Troubleshooting](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/troubleshooting.html) |
| Validate the installed service | [Smoke and conformance tests](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/conformance-and-smoke-tests.html) |

## Prepare and install

Reuse the existing namespace, Storage and Notification services. Collect the
Storage gRPC endpoint, Event Consumer and Event Aggregation endpoints, watched
container roots, destination template, sizes, identity mode and external access needs.

Read the deployment and authentication references before producing environment-specific
values. Runtime settings belong at the chart root; `thumbnailService` and
`thumbnailWorker` contain workload settings. There is no `common` wrapper.

The [0.1.0 configuration manual](https://docs.omniverse.nvidia.com/ovstorage/thumbnail-service/0.1.0/configuration.html)
requires plaintext internal gRPC dependency endpoints: use scheme-less or `http://`
addresses; `https://` is rejected at startup. TLS terminates at ingress. Protect
the internal network paths and flag an internal-encryption requirement as a design
gap rather than inventing a TLS chart setting.

- Set nonempty `notifications.eventConsumer.resourcePrefixes` to the source
  container roots, not the thumbnail output path.
- Set `thumbnailPathTemplate` to an absolute registered storage address. It must
  identify the source using `{resource_address_md5}`, or both `{resource_path}`
  and `{resource_filename}`. Verify generated-output recognition prevents recursion.
- Choose exactly one `serviceIdentity` mode. Prefer a configured access-token-file
  provisioner for production; client credentials require an existing Kubernetes
  Secret. The chart does not create that Secret.
- Grant the service identity read access to sources and write/delete access to
  generated destinations, plus the event-publish and durable-queue grants specified
  in the authentication reference.
- Set `image.tag: "0.1.0"` when pinning images explicitly. The orchestrator and
  task-worker repositories are `nvcr.io/nvidia/omniverse/thumbnail-service` and
  `nvcr.io/nvidia/omniverse/thumbnail-task-worker`.
  The release inventory names only `thumbnail-service`; confirm the worker image
  and its tag/digest from the exact chart and registry before enabling generation.
- Keep worker memory consistent with conversion concurrency and peak transformation
  memory. The chart rejects insufficient limits.

Use a locally provisioned, owner-readable NGC netrc file outside the repository. Set `NGC_NETRC_FILE` to its path; its machine entry must be exactly `helm.ngc.nvidia.com`. Keep the API key in that protected file, never in shell arguments, chat or logs. Downloads require HTTPS and do not follow redirects.

```bash
curl -q --fail --show-error --proto '=https' \
  --netrc-file "${NGC_NETRC_FILE:?Path to protected NGC netrc file}" \
  --output "thumbnail-service-0.1.0.tgz" "https://helm.ngc.nvidia.com/nvidia/omniverse/charts/thumbnail-service-0.1.0.tgz"
tar -xvf thumbnail-service-0.1.0.tgz
cd thumbnail-service
helm template thumbnail-service . --namespace storage-apis -f thumbnail-values.yaml
```

Before generating readiness waits or port-forwards, derive the workload name and
Pod selector from the rendered Deployment: check `spec.selector.matchLabels`
against `spec.template.metadata.labels`. A label on the Deployment object alone
does not select its Pods. Verify that the selector identifies only the worker or
orchestrator requested by that step; do not invent a component label.

Install after completing the values and the queue/rollout preparation below:

```bash
helm upgrade --install thumbnail-service . \
  --namespace storage-apis -f thumbnail-values.yaml
```

## Queue and rollout invariants

There are two durable queues: the orchestrator's StorageEventQueue and the
worker's WorkerEventQueue. A storage-event acknowledgement means generation work
was published; a worker acknowledgement means conversion, upload and association
completed.

Confirm WorkerEventQueue exists and is being consumed before introducing an
orchestrator that publishes generation work. A single Helm upgrade starts both
Deployments and does not itself guarantee this ordering. Publishing without a bound
worker queue can silently lose work.

Changing watched prefixes changes both queue IDs. Treat this as a deliberate cutover:
work on superseded queues does not move automatically. During rollback, stop new
orchestrator work, drain worker deliveries, then roll or scale the worker.
Preserve the durable queues.

The chart annotates its Service for Auto Discovery Service 1.1.1 by default.
Verify the advertised endpoints are reachable from the clients' network and check
`/api/v2/services` with schema version 2. See [Discovery deployment](../deployment/discovery-service.md)
for visibility and external endpoint settings.

## Validate the user outcome

The orchestrator serves REST and health on port 3000 and gRPC on 50051.
The worker's port 8080 exposes health and metrics; it serves no client API.
Worker readiness requires an established consume stream.

Check both components, then upload a small supported image into a watched container.
Verify an association becomes visible and its thumbnail is readable. Clients obtain
thumbnail addresses through association lookup; do not derive them from the template.

Run the documented smoke and conformance tests against disposable test resources.
The smoke test checks association create/read/delete. Neither suite proves
asynchronous conversion completed, so retain the separate image-generation check.
Conformance acceptance cases can leave generated thumbnails behind.

When worker recovery is part of the requested validation, prepare a concrete
interruption and recovery check for an owned disposable workload: identify the
supported worker operation, retain the task/queue identity, and check that consuming
resumes and the expected association points to readable output. State the expected
observation and what remains unexecuted. Readiness or rollback instructions alone
do not establish that an interrupted generation task recovered; do not interrupt
a live worker without authorization.
