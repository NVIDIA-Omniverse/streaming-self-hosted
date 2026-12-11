# Connect or deploy a stack for a client workflow

Use this route for a reference app, browser demo, or deployment-to-client acceptance
workflow. It composes the existing component references; it does not replace their
versioned configuration or API definitions. Select versions using the
[Omniverse Storage APIs Developer Guide release mapping](../../GUIDE.md#release-selection).

## Choose the starting point

Reuse what the user already supplied. Determine the requested outcome and whether
this is planning, file preparation or authorized execution. If the starting point
is unknown, explain both connect and deploy options, ask one focused question,
and continue a useful provisional plan instead of returning only prerequisites.

| Starting point | What to do | Inputs needed for the next step |
|---|---|---|
| Connect to an existing stack | Inspect the supplied inventory and Discovery catalog within authorized access; implement the client checks below. Do not reinstall services. | Discovery URL, supported contracts/client versions, advertised endpoints reachable by the caller, writer/reader identity references and an owned fixture prefix. Ask the operator about missing services or event wiring. |
| Deploy a new stack | Choose a service host/cluster and backend; prepare versioned charts, identity, network and event-source configuration, then deploy and validate when authorized. | Host capabilities or a suitable cluster/context, namespace before execution, artifact access, backend and metadata dependencies, scoped credentials and exposure. |
| Extend a partial stack | Inventory what is present and preserve its versions/configuration. Add only the missing dependencies for the requested outcome. | Existing service endpoints and versions, missing capabilities, change authorization and ownership boundaries. |

A bucket is only the backend, not a Storage APIs deployment. A client-only task does
not automatically need kubectl, cluster administration, registry credentials, a new
namespace or native Client Library installation. Small files reduce fixture size;
they do not remove the services required for notifications or authorization.

## Separate the app host from the service host

For Horde or another managed app host, establish where requests originate: directly
in the browser, in a server-side bridge, or in a native/Kit client. Select the API
transport and authentication for that caller. Verify native SDK versions only when
that implementation uses the SDK; do not assume a browser can load it. Direct
browser calls also require the applicable browser-origin, TLS and cross-origin
configuration. Do not expose backend/admin secrets to the browser.

The service cluster can run separately from the app. Inspect host capabilities only
when authorized; otherwise ask for the missing capability information. Do not
assume a managed host permits nested containers, privileged operations or a local
Kubernetes installation. When local installation is unavailable, offer an existing
reachable deployment or an approved external cluster. If no service target is
available, prepare the app and deployment files and list the exact missing access;
label simulations explicitly and leave real acceptance checks blocked.

For a new cluster, select an appropriate supported Kubernetes distribution using
[deployment prerequisites](../quickstart.md#requirements).
MicroK8s is one documented local option, not a requirement for the app host.
Check advertised endpoints from the actual caller's network, not just inside the
cluster. Follow [Discovery](discovery-service.md) and the selected ingress/auth
routes in the [task index](../task-index.md). Do not open public access or weaken
TLS to work around a connectivity failure.

## Choose the backend and event path

Preserve explicit AWS, Azure or existing-backend choices. If the user says only
S3, explain that it describes an API and ask whether to use AWS or an available
S3-compatible backend. For a small demo, reuse an approved backend where possible;
do not silently provision paid cloud resources or replace requested S3 with the
filesystem teaching example. Offer that example only if its reduced scope fits.

Use [Storage backend configuration](production-adapter-stack.md#choose-your-storage-backend)
and the [non-AWS endpoint route](production-adapter-stack.md#s3-compatible-non-aws-endpoints)
for MinIO, AIStor or another proposed provider. Verify the exact provider/version;
listing an alternative is not certification of its API or notification behavior.
Choose endpoint, addressing, region and credentials from matching definitions.

A full event workflow requires a verified path from the actual storage mutation
through the backend event source and selected Storage subscriber to Aggregation,
RabbitMQ and Consumer. Read the selected Storage Service
[notification configuration](https://docs.omniverse.nvidia.com/ovstorage/storage-service/1.2.3/helm/storage-backend-events.html)
and the [production configuration](production-adapter-stack.md) before choosing it.
The current packaged configuration describes `sqs` and `azureServiceBus` subscribers;
do not infer that an arbitrary S3-compatible notification target is interchangeable.
If a bridge is needed, identify its implementation and compatibility work explicitly.
Manually publishing a matching event tests downstream delivery, not the real
upload-to-event path. If the source integration is unavailable, retain the working
storage checks and mark the event-dependent checks blocked, without calling the
whole workflow complete or silently switching providers.

## Assemble only the required services

For the requested writer/reader, upload/event/read/update/denial journey, account for:

- [Storage Service and metadata/backend dependencies](production-adapter-stack.md),
  plus [Discovery registration and reachable advertised routes](discovery-service.md).
- Distinct caller identities and [Permission policy/enforcement](production-adapter-stack.md#permission-service-optional).
  Verify enforcement in Storage, not just a decision API response. Configure
  authentication for the selected caller; do not conflate NGC or S3 credentials
  with application identities. User Info depends on the selected identity design.
- [Notification services](../operations/notifications.md), broker, backend event
  wiring and scoped permissions to receive the selected resource's events.
- The application's [Storage API calls](../apis/storage-api.md) and
  [notification contract](../apis/notifications-api.md), or the verified native SDK
  if selected. A custom browser app does not require Navigator or Permission UI.

Live Edit, Thumbnail and other optional services are needed only when the requested
workflow selects them. For new installations, use [script templates](script-templates.md)
to connect every selected component to its deployment and outcome validation.
Use exact chart dependencies and rendered configuration; this checklist is not a
replacement for them. Reusing a stack may need only application access and a
scoped test area, not a new Kubernetes namespace. A prefix alone does not enforce
isolation: verify permissions on that prefix and track ownership.

## Run the two-client acceptance sequence

Prepare the same sequence as a plan when execution is not authorized. Use unique
fixture names, bounded waits chosen for the environment, exact bytes and separately
configured writer and reader identities. Retain timestamps, resource IDs and
sanitized evidence; never record tokens.

| Step | Required observation |
|---|---|
| Discover and establish roles | A valid catalog advertises the selected services and compatible routes reachable by the actual caller. Both identities authenticate with their intended permissions. Missing selected services block dependent checks. |
| Subscribe before uploading | The reader's resource-filtered subscription is established before Client A writes; confirm the selected protocol's readiness rather than assuming a fixed sleep is enough. |
| Upload and receive | Client A uploads a known payload through Storage. Receive the corresponding real event and correlate it to this resource and operation using the selected contract. A random event or manual publication is not success. |
| Read through Client B | Client B reads the same resource through the application/Storage path and verifies exact bytes, not just HTTP status or object existence. |
| Update and receive again | Client A writes different known bytes; correlate the next event with the update, avoiding stale/duplicate events, then Client B verifies the new bytes. |
| Deny reader write | Attempt Client B's write to the owned test resource. Confirm an authorization denial and unchanged content; network errors, missing resources and invalid credentials do not prove read-only enforcement. |
| Clean up owned fixtures | Use the authorized writer/owner to remove only this run's objects and subscriptions. Preserve shared services, policies, buckets and namespaces. Record cleanup failures and resources left behind. |

Report each check as passed, failed, blocked or deliberately deselected. Include the
reason and evidence. A required failed or blocked check prevents overall success.
A mocked browser journey, healthy pods, successful rendering or simulated events
cannot establish this end-to-end result. An observed workflow also does not prove
skill effectiveness: compare the same task with and without the skill under the
same model, tools and environment before making a Skill Lift claim.
