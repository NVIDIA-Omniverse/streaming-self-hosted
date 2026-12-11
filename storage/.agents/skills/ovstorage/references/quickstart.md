# Quick Start

## Select the release

Read [release selection and exact artifact versions](../GUIDE.md#release-selection).
Use profile `1.3.0` for a new current-release installation. Preserve the fixed `published`
previous snapshot when selected by the user or required by an existing deployment.
A failed download does not authorize a version downgrade or credential rotation.
Exact local artifacts can support explicitly offline validation.

## Accessing the NGC Catalog

To begin your journey, you will need to access the NGC org and team to gain access to the Omniverse Storage APIs specifications, pre-built containers, and helm charts. Follow the [instructions here](https://docs.nvidia.com/ngc/latest/ngc-catalog-user-guide.html) to set up your account.

Once you have access, work with your NVIDIA contact to make sure you are granted access to the **Omniverse Storage API enablement**. This will give you access to the [Omniverse Storage APIs Collection](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/collections/storage_apis) on NGC.

Obtain the API key through your NGC account's supported
[API-key workflow](https://docs.nvidia.com/ngc/latest/ngc-private-registry-user-guide.html#ngc-api-keys),
with the required organization/team permissions. The deployed service process does
not use this key for its API behavior; artifact download tools and the kubelet's
registry pull mechanism use it for acquisition. Backend and caller identities are
separate.

Configure NGC authentication yourself in your terminal using `ngc config set`, or
use your organization's existing authenticated setup. Enter the API key in the
local authentication prompt, not in assistant chat. The assistant may use the
configured CLI profile for authorized downloads; it must not read credential
files, print tokens or request secret values. A public skill package does not
grant NGC entitlement, and successful employee access does not establish customer
access. Follow the [NGC authentication and chart-download instructions](https://docs.nvidia.com/ngc/latest/ngc-private-registry-user-guide.html#ngc-api-keys)
for your account and supported key type.

Chart downloads and Kubernetes image pulls are separate operations. Use an
existing namespace-local `kubernetes.io/dockerconfigjson` registry pull Secret
for **nvcr.io** (for example, `ngcpull-secret`), or your organization's protected secret provisioning mechanism
in the target namespace, then reference that secret through the selected chart's
documented values. Keep NGC authentication separate from S3/Azure backend identity
and service/application tokens. An NGC API key is for chart/resource acquisition
and registry image pulls; it is not a Storage API runtime credential and must not
be configured as an application bearer token. Name the authorized organization/team
(`nvidia/omniverse` for this collection) and the linked catalog when explaining
where customers find artifacts and configure their account. Never embed credentials
in the skill package.

For an online deployment, download only the selected components and their chart
dependencies at the chosen release versions. For offline or prerelease work, use
the supplied exact-version archives and approved image mirror; verify provenance,
archive contents and chart/image versions before rendering. Do not substitute a
catalog HTML page for a downloaded chart, or infer an image name from a chart name.
The [script templates](deployment/script-templates.md) separate release selection
and artifact acquisition from cluster setup. A task blocked on publication can
still produce reviewed configuration without claiming installation succeeded.

## Connect or deploy first

For an existing service deployment, start with its Discovery URL, advertised
endpoints, supported API/client versions and scoped application access; Kubernetes
administration and NGC downloads are not automatic client prerequisites.
For a new or partial deployment, use the [deployment-to-client workflow](deployment/client-workflow.md)
to choose the target and backend before applying the installation requirements below.

## Requirements

- Kubernetes **1.31+**; for a local learning deployment, MicroK8s is the concrete
  option used by the filesystem reference walkthrough. Reuse an existing suitable
  cluster instead of requiring a new one.
- kubectl
- Helm 3.0+

## Choose your Journey

### Example Adapter Stack

Python filesystem reference implementation + Discovery. For learning, development, and testing custom adapters. Deploy on any Kubernetes cluster (MicroK8s, EKS, AKS, GKE, bare metal).

See `references/deployment/example-adapter-stack.md`.

### Production Adapter Stack

NVIDIA pre-built S3/Azure adapter + the selected release's Discovery as the minimum
starting point. The previous `published` profile uses `discovery-service` 2.3.11; released
Profile `1.3.0` uses the `auto-discovery-service` 1.1.1 operator. Read the
[Discovery deployment reference](deployment/discovery-service.md) before configuring
either. Expand with Notifications, Auth (Envoy Auth Extension), Navigator, and
Contour as your needs require. Deploy on any Kubernetes cluster.

See `references/deployment/production-adapter-stack.md`.

### Choose an API contract

Use the [architecture and deployment choices](../GUIDE.md#architecture-and-deployment-choices)
to distinguish contracts from services and select the adapter. Download the chosen
NGC API resource and imports before generating bindings.

### Custom Adapter Development

Build your own storage, notifications, or permissions adapter from the Omniverse Storage API specifications. Implement the gRPC/REST interfaces, integrate with your infrastructure, and validate against any deployment stack.

- Custom storage adapter: `references/development/custom-storage-adapter.md`
- Custom notifications adapter: `references/development/custom-notifications-adapter.md`
- Custom permissions adapter: `references/development/custom-permissions-adapter.md`
