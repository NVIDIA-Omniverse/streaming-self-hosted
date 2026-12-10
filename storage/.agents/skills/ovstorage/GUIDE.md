# Omniverse Storage APIs: choose and complete the user's task

Skill package **1.2.0** uses the [Omniverse Storage APIs Developer Guide](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/index.html),
version **1.3.0**, and the [NVIDIA Omniverse Storage APIs](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/collections/storage_apis) NGC collection.
The [released artifact versions](references/changelog.md#published-ngc-artifact-versions)
include Auto Discovery **1.1.1** and Live Edit **0.1.1**.
Skill, documentation, container, chart and API resource versions are independent.

## Architecture and deployment choices

For an app or end-to-end demo, start with [connect, deploy, or extend a stack](references/deployment/client-workflow.md#choose-the-starting-point).
The app host, service cluster and object-store backend are separate choices.
Use the workflow's acceptance sequence for a two-client upload, notification,
readback and authorization scenario; adapter selection below is the next decision.

For a new-user overview, distinguish the contracts from their implementations.
[Storage](references/apis/storage-api.md),
[Notifications](references/apis/notifications-api.md) and
[Permissions](references/apis/permissions-api.md) are separate API specifications;
[User Info](references/apis/userinfo-api.md) supplies the identity lookup contract.
The deployable services implement those contracts and can be combined as needed.
Authentication and authorization are separate, composable additions. An isolated
prototype can add them later; establish both required boundaries before exposing
real data or a team/production endpoint. Notifications and UIs can also be added
independently as the user's task requires.

| Starting point | Minimum stack | Intended use |
|---|---|---|
| Example adapter | Python **filesystem reference implementation** plus Discovery | Learning and custom-adapter development; not a production backend |
| Production adapter | NVIDIA pre-built **S3/Azure Storage Service** plus Discovery | Real object-store backends, with notifications, identity, authorization and UIs added as needed |

Both deployment paths work on conformant Kubernetes distributions, including
MicroK8s, EKS, AKS, GKE and bare metal; they are not tied to one cloud. MicroK8s
is the concrete local option used in the example walkthrough. Keep the user's
chosen adapter and cluster; do not substitute the filesystem tutorial for S3/Azure.

When adding an Omniverse API service, check its rendered Kubernetes **Service
annotations** and advertised capabilities so the selected Auto Discovery operator
registers it. Installing the Helm release alone does not prove catalog membership
or client reachability. Follow the Discovery task route below.

## Release selection

The `1.3.0` deployment-script profile selects the NGC inventory accompanying
Omniverse Storage APIs Developer Guide **1.3.0**. It names the documentation version, not a shared version
for containers, charts or API resources. The skill package version is **1.2.0**.
A request using the former release name `26.09.0` maps to profile `1.3.0` for the
published NGC inventory; older staging pins still require reconciliation.

Reuse the user's selected release or running deployment's version inventory. For a
new installation requesting the current release without a version, select profile **`1.3.0`**.
Do not infer service versions from the skill package version.

- **`published`** remains the fixed **previous-release snapshot** below for backward
  compatibility with existing deployment scripts. It is not an alias for latest.
  Use the selected older charts' schema and version-specific component references;
  do not apply options introduced by newer services to an older deployment.
- **`1.3.0`** selects the released NGC artifact inventory below, including
  Live Edit 0.1.1. Follow the [public deployment guide](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/index.html)
  and the selected component's versioned documentation. Check versions on `latest`
  pages because that URL can advance independently of an existing deployment.
- For another version set, inspect its matching documentation and artifact metadata.
  Upgrading requires the selected services' migration and compatibility checks;
  replacing version strings is not a migration procedure.

Keep profiles separate. Diagnose a failed download using the exact artifact coordinate,
public catalog and customer's local authentication; do not label this released inventory
as awaiting publication or silently downgrade it. Registry access, chart acquisition,
image pulls and successful service behavior are separate checks. An employee account's
access does not establish customer access. Never request a token in chat.

Live Edit, Thumbnail and Migration are absent from the previous snapshot. Use profile `1.3.0`
when the requested task selects those capabilities. Legacy Discovery uses a static
catalog; Auto Discovery uses an operator and Service annotations. Changing chart names
alone does not convert the installation or registration configuration.

### Migrate an earlier script profile

Earlier staging scripts used `26.09.0` as a profile identifier. New scripts use
`1.3.0`; the earlier identifier is not an accepted script value. Preserve the old deployment
folder and generate the new scripts in a separate folder. Set
`STORAGE_RELEASE_PROFILE=1.3.0` in that folder's `.env`, review values against
the selected charts, and fetch the verified archives into `charts/1.3.0/`.
Do not rename or reuse `charts/26.09.0/` as proof that its archives or values
match the current inventory. Leave `published` and `charts/published/` unchanged
for deployments deliberately using the previous snapshot. Changing this selector
does not upgrade a running service; follow its migration and compatibility guidance.

## Documentation lookup

Use a known component route directly for focused work. Use the
[task index](references/task-index.md#choose-the-task) for an unclear route,
cross-component workflow or explicit documentation-root override. Read only the
selected task and unresolved prerequisites. The index identifies sources; the
references below retain workflow decisions and executable examples that need
local validation.

## Start with the task

Read the relevant installed reference before generating configuration or API calls.
Use existing user answers and deployment context. For execution, establish the cluster/context, namespace, selected components, backend address and identity, network exposure, and desired outcome. Ask only for missing parameters; never request secret values in chat. NGC registry credentials are separate from storage and application credentials. Workload identity is a supported alternative to static storage keys.

Start with Storage and the selected release's Discovery implementation; add independent services as the task requires. The Python filesystem example supports learning and adapter development; choose the production adapter for S3/Azure workloads. Either runs on the user's Kubernetes distribution. Reuse existing services and deployment files. For automated deployment, prepare reproducible scripts in the user's deployment workspace, inspect values, then execute within their authorization. A conceptual answer needs no deployment or generated files.

| User task | Read |
|---|---|
| Connect an app, plan a reference app, or deploy and validate a two-client workflow | [Deployment-to-client workflow](references/deployment/client-workflow.md) |
| Learn using the filesystem example | [Example stack](references/deployment/example-adapter-stack.md) |
| Deploy S3, Azure, or an S3-compatible endpoint | [Production stack](references/deployment/production-adapter-stack.md) |
| Register services, configure OIDC discovery, upgrade a Discovery client | [Auto Discovery](references/deployment/discovery-service.md) |
| Generate repeatable deployment scripts | [Script templates](references/deployment/script-templates.md) |
| Deploy or debug notifications, durable queues, DLQ and capacity | [Notifications operations](references/operations/notifications.md) |
| Configure authentication, permissions, Permission UI or Navigator | [Production stack](references/deployment/production-adapter-stack.md) |
| Deploy Microsoft Graph User Info | [User Info service](references/deployment/userinfo-service.md) |
| Deploy collaborative live editing | [Live Edit deployment](references/deployment/live-edit-service.md) |
| Implement or debug live collaboration | [Live Edit API](references/apis/live-edit-api.md), [operations](references/operations/live-edit.md) |
| Deploy thumbnail generation and troubleshoot workers | [Thumbnail Service](references/deployment/thumbnail-service.md) |
| Migrate Nucleus content and permissions | [Migration](references/operations/migration.md) |
| Investigate incidents, secrets, certificates, databases or rollback | [Operator runbooks](references/operations/runbooks.md) |
| Validate interactions among installed services | [Integration tests](references/operations/integration-tests.md) |
| Use OVCC, OVDC, Hub or WRAPP | [Companion utilities](references/additional-utilities.md) |
| Understand the stack and choose an integration | [Overview](references/overview.md), [architecture](references/architecture.md), [quickstart](references/quickstart.md) |
| Scale, instrument or understand limitations | [Scalability](references/operations/scalability.md), [monitoring](references/operations/monitoring.md), [known issues](references/operations/known-issues.md) |
| Use Storage, Notifications, Permissions or User Info APIs | [Storage](references/apis/storage-api.md), [Notifications](references/apis/notifications-api.md), [Permissions](references/apis/permissions-api.md), [User Info](references/apis/userinfo-api.md) |
| Implement a custom storage, notification or permission adapter | [Storage adapter](references/development/custom-storage-adapter.md), [notification adapter](references/development/custom-notifications-adapter.md), [permission adapter](references/development/custom-permissions-adapter.md) |

Cache deployment skills are optional companions, not bundled with this package.
Use the [companion utilities reference](references/additional-utilities.md) for exact
chart/image selection, applicable workload/platform scope, and component documentation
when the cache skills are unavailable.

## Release pins

Use one column pair consistently. The previous `published` profile comes from the release
owner's previously shipped NGC inventory; the current versions follow the published
Omniverse Storage APIs Developer Guide 1.3.0 and the owner's released NGC inventory. A dash means the artifact is not part of that
profile or is not that artifact type. RabbitMQ and Permission UI carry forward
unchanged in the [published NGC inventory](references/changelog.md#published-ngc-artifact-versions),
even though the documentation changelog lists only changed components.

| Artifact name (chart / image when different) | Previous (`published`) chart | Previous (`published`) image | Current chart | Current image |
|---|---|---|---|---|
| `storage-service` | 1.2.0 | 1.2.0 | 1.2.3 | 1.2.3 |
| `discovery-service` | 2.3.11 | — | — | — |
| `simple-nginx` (legacy/example Discovery image) | — | 1.1.0 | — | 1.1.0 |
| `auto-discovery-service` | — | — | 1.1.1 | 1.1.1 |
| `event-aggregation-service` | 1.5.6 | 1.5.6 | 1.6.0 | 1.6.0 |
| `event-consumer-service` | 1.10.0 | 1.10.0 | 1.11.0 | 1.11.0 |
| `rabbitmq` | 99.3.0 | 4.1.3-debian-12-r1 | 99.3.0 | 4.1.3-debian-12-r1 |
| `envoy-auth-extension` / `envoy-auth-ext` | 2.3.3 | 2.3.3 | 2.4.0 | 2.4.0 |
| `permission-service` | 0.0.52 | 0.0.52 | 0.0.53 | 0.0.53 |
| `microsoft-graph-userinfo-service` | 0.0.7 | 0.0.7 | 0.0.8 | 0.0.8 |
| `storage-navigator` | 1.0.3 | 1.0.3 | 1.0.4 | 1.0.4 |
| `permission-ui` | 0.0.22 | 0.0.22 | 0.0.22 | 0.0.22 |
| `storage-api-integration-tests` / `integration-tests` | 1.0.18 | 1.0.18 | 1.0.23 | 1.0.23 |
| `smoke-test-base` | — | 1.0.7 | — | 1.0.9 |
| `live-edit-service` | — | — | 0.1.1 | 0.1.1 |
| `thumbnail-service` | — | — | 0.1.0 | 0.1.0 |
| `migration-tool` | — | — | — | 0.1.0 |

The previous-profile Storage, legacy Discovery, Aggregation and Consumer charts default
their smoke-test image to 1.0.1. When enabling those tests for the previous `published`
inventory, set their documented `smokeTest.image.tag` to **1.0.7**. Inspect the
selected released charts before applying their **1.0.9** smoke-test pin. Chart `appVersion`
is not an image lock: published RabbitMQ advertises appVersion 4.0.1 while its
actual default image tag is **4.1.3-debian-12-r1**. Inspect values and rendered images.

RabbitMQ 99.3.0 also defaults to a staging repository prefix. Set `image.registry`,
`image.repositoryPrefix`, `image.repository` and `image.tag` to the intended,
customer-entitled image, as shown in the [RabbitMQ deployment values](references/deployment/production-adapter-stack.md).
Check `global.imageRegistry` and `global.imageRepositoryPrefix` for overrides and
inspect every rendered init/container image. Confirm image pull access separately;
successful chart downloads do not establish it. Helm test hooks can introduce
additional images beyond the service inventory.

The previous `published` resource inventory includes `storage-api:1.0.0-beta.4`,
`notifications-aggregation-api:1.0.0-beta.2`,
`notifications-consumer-api:1.0.0-beta.2`, `permission-api:1.0.0-beta.1` and
`userinfo-api:1.0.0-alpha.1`. Its `ovstorage-skills:1.0.0` resource is the older
skill package; it does not set the service versions used by this 1.2.0 package.
Storage's published HTML documentation version is independently `1.0.0-beta.3`.
The released NGC collection supplies `notifications-aggregation-api` and
`notifications-consumer-api` **1.0.0-beta.3**, and `permission-api` **1.0.0-beta.1**.
The Permission API NGC resource and
[HTML documentation](https://docs.omniverse.nvidia.com/ovstorage/permission-api/1.0.0-beta.1/index.html)
both use **1.0.0-beta.1**. Notification HTML documentation and resource versions
can differ; use the [contract guidance](references/apis/notifications-api.md#overview)
and acquired definitions before generating clients. See the complete
[NGC resource inventory](references/changelog.md#api-resources).

The docs release manifest references Client Library 2.72; this package's client
examples target **2.74** and require a Kit/runtime that actually includes it.
Read the [installed Client Library skill](../omni-client-library/SKILL.md) and check
the runtime. Download contracts from the [Storage APIs collection](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/collections/storage_apis);
confirm the selected contract version before generating code.

## Access to release references

Use the selected released inventory and the public NGC collection. Confirm exact
names and versions before acquisition. An unauthenticated 403 is an access
observation; check the documented customer entitlement and local authentication
without requesting secrets. Do not describe the released NGC inventory selected by profile `1.3.0` as
awaiting publication. Wrong names, versions and routes remain defects.

Installed references work without private source checkouts. Verify external page
content and version; HTTP 200 on a catalog page does not prove archive acquisition,
image pulls or working services. Use the [local authentication guidance](references/quickstart.md#accessing-the-ngc-catalog).
An unavailable exact artifact blocks only dependent checks; continue independent
configuration preparation and state what remains unverified.

## Source conflicts and validation boundaries

- **Published inventory versus documentation:** the NGC collection retrieved on
  2026-10-07 supplies Auto Discovery **1.1.1**, while the [Omniverse Storage APIs Developer Guide 1.3.0 changelog](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/changelog.html)
  still lists **1.1.0**. Current acquisition uses the verified 1.1.1 archive; inspect
  its values rather than silently equating those versions. Live Edit is **0.1.1**
  in both the published changelog and NGC, superseding the preparation pin 0.1.0.

- Some guide examples still describe the older static nginx Discovery. Follow the installed Auto Discovery reference for the selected operator chart; its values schema is not interchangeable with the static chart.
- Operator discovery uses `/api/v2/services` and `schema-version: 2`; guide runbooks using `/v2alpha/services` on Storage describe a different or stale route.
- RabbitMQ's release image is 4.1.3, whereas notification operations recommends 4.1.5 or newer for a policy-repair defect. Report the discrepancy; a broker upgrade requires its own validation.
- Live Edit release guidance says excess subscriptions wait for capacity. Do not describe this as immediate saturation refusal.
- The guide compatibility table stops at Storage APIs 1.2.x. It does not certify Kit compatibility with the NGC inventory documented by the Omniverse Storage APIs Developer Guide 1.3.0.
- Public documentation access and NGC release publication are separate. Access to the Omniverse Storage APIs Developer Guide 1.3.0 does not establish that the selected released charts/images are published, entitled or deployable.
- The new-release inventory names the migration image `migration-tool`; earlier migration examples used `ov-nucleus-migration` (see the [published migration guidance](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/dev-journey/migration.html)). Verify the exact registry coordinate before pulling or running it; see [migration prerequisites](references/operations/migration.md). The Thumbnail chart also references a worker image not separately named in that inventory; verify its exact dependency before deployment.
- The docs manifest's Client Library 2.72 pin is retained as release provenance. Client examples intentionally use 2.74 APIs and authentication behavior. The observed Kit build `110.4.0+feature.379084.fb2ab997.gl` loads Client `2.74.0-release.7316+gl.ec99a64b`; native file operations and localhost registration passed scoped smoke tests. This does not certify other Kit builds or authenticated compatibility with the NGC inventory documented by the Omniverse Storage APIs Developer Guide 1.3.0. Check the actual runtime; 2.75 prerelease source changes are not evidence for 2.74.
- Thumbnail Service deployment is public. Its separately maintained API specification and implementation guidance remain internal.

Validate outcomes, not just process exit codes: advertised URLs from the client's network; read/write permissions with the intended identity; event publish/receive and recovery; two-client Live Edit; generated, readable thumbnails. Record skipped and deselected integration tests. Unavailable charts, specifications or test environments are unresolved prerequisites, not successful checks.
