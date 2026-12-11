# Deploy Discovery and consume its catalog

Choose the [release profile](../../GUIDE.md#release-selection) before generating
values or client catalog parsing. New current-release deployments select profile `1.3.0`;
retain `published` only for the fixed previous inventory. The two charts have
different configuration models.

## Previous profile: Discovery 2.3.11 and simple-nginx 1.1.0

Use `discovery-service-2.3.11.tgz` with image
`nvcr.io/nvidia/omniverse/simple-nginx:1.1.0`. The chart version is not the image
tag. Acquire the archive through the user's existing local NGC authentication or
their exact local inventory; never request credentials in chat.

Follow the [published Discovery deployment guide](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/dev-journey/full-deployment/discovery-service.html)
and inspect `helm show values` for this exact chart. Its static
`discovery.services` entries identify each service with `id`, `name`, `type` and
the selected REST/gRPC endpoint's `host`, `port` and `tls`. Include only deployed
services and addresses reachable from the intended clients. Set `image.repository`
to `nvcr.io/nvidia/omniverse/simple-nginx`, `image.tag` to `1.1.0`, and the existing
NGC pull Secret using the chart's values schema. Confirm the rendered image and
service URLs before installation.

Verify `GET /api/v1/services` on the Discovery Service's port 8080 returns
`schema-version: 1`; then verify the advertised services from the client's network.
This static chart does not watch Kubernetes Service annotations. Do not introduce
the operator's `config.kubeNamespace`, RBAC or v2-only client assumptions into this
profile. If the published page changes, reconcile it with the selected archive
rather than inferring a new released inventory from its navigation.

## Current profile `1.3.0`: Auto Discovery 1.1.1

The released NGC collection supplies **auto-discovery-service 1.1.1**.
The [Omniverse Storage APIs Developer Guide 1.3.0 changelog](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/changelog.html)
still lists **1.1.0**. Retain that discrepancy and inspect the acquired **1.1.1**
chart schema; documentation for an earlier revision does not prove the released binary.
It watches Kubernetes Services; it is not the former static nginx or Envoy catalog.
Do not carry forward `discovery.services`, `services200.json`, or a separate Envoy image.

## Install and register services

Obtain `auto-discovery-service-1.1.1.tgz` from the public NGC collection using
local authentication if required, or verify an exact local archive. Inspect
`helm show values` before deployment. The image is
`nvcr.io/nvidia/omniverse/auto-discovery-service:1.1.1`. A retrieval failure blocks
that check; do not replace the chart with `discovery-service-1.1.0` or silently
fall back to the previous static catalog.

Core overrides, after choosing a namespace and image pull Secret:

```yaml
image:
  repository: nvcr.io/nvidia/omniverse/auto-discovery-service
  tag: "1.1.1"
  pullSecrets:
    - name: regcred
serviceAccount:
  create: true
  automount: true
rbac:
  create: true
config:
  kubeNamespace: ""  # defaults to the pod namespace
  reconcileInterval: 30
service:
  ports:
    internal: 8080
    external: 8081
```

Grant the service account list/watch access to Services in the watched namespace.
Keep the internal catalog on the cluster network. Annotate each target Kubernetes
Service (not just its Pod) using the chart's supported service-annotation override:

```yaml
metadata:
  annotations:
    discovery.omniverse.nvidia.com/enabled: "true"
    discovery.omniverse.nvidia.com/visibility: "both"
```

The component also recognizes `discovery.omniverse.nvidia.com/grpc-port`,
`discovery.omniverse.nvidia.com/base-path`,
`discovery.omniverse.nvidia.com/external-rest-endpoint` and
`discovery.omniverse.nvidia.com/external-grpc-endpoint`.
Use the actual Service gRPC port and configured API base path. External endpoints
must be real client-reachable ingress endpoints; never advertise cluster DNS to
external clients. Choose `internal`, `external` or `both` visibility deliberately.
Discoverability does not grant API permission or create an ingress route.

For OIDC discovery, set `openId.enabled`, the real `openId.openIdConfigurationUri`,
and `openId.clientRegistrations` entries with `name`, `clientId` and `scope`.
`/api/v1/auth-config` advertises authentication configuration; it does not validate
application access tokens. Configure ingress authentication separately.

The chart's `httpProxy` supports endpoints, FQDN and optional `authExtension`.
Inspect its values for the selected ingress controller before enabling it. Reuse
the user's existing ingress and authentication configuration.

## Authentication bootstrap and client configuration

With `openId.enabled: true`, Discovery serves `/api/v1/auth-config` so a client can
learn how to authenticate. This bootstrap route must be reachable without a bearer
token; it is separate from the protected service APIs. Check its ingress routing
if it returns 401, and do not remove authentication from the service routes.
The [Omniverse Storage APIs Developer Guide 1.3.0 authentication response](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/dev-journey/full-deployment/authentication.html)
has a `clients` object keyed by client type; each entry supplies `client_id` and
`scope`, alongside the top-level `openid_configuration` URL. For example:

```json
{
  "clients": {"client_library": {"client_id": "YOUR_CLIENT_ID", "scope": "YOUR_REGISTERED_SCOPE"}},
  "openid_configuration": "https://idp.example.com/.well-known/openid-configuration"
}
```

These are response fields, not Helm value names. Validate the populated response
against the actual OIDC registration. Select a protected URL from the rendered
HTTPProxy/auth-extension rules, rather than testing the public bootstrap or health
route. Make an unauthenticated request to that configured URL and expect 401, then
verify the intended authenticated client path. For Discovery, check the selected
operator's `/api/v2/services` route and its actual ingress policy; do not assume
every catalog is protected. Do not use the bootstrap response as proof that token
validation or authorization succeeds.

For a Client Library integration, configure `OMNI_STORAGE_DISCOVERY` with the
Discovery **base URL**, without `/api/v1/services` or `/api/v2/services`. Verify the
loaded client version has Storage Discovery support; see the [Client Library map](../../../omni-client-library/SKILL.md).
The operator watches annotated Kubernetes Services, then queries component
`nvidia.omniverse.discovery.capabilities.v2alpha.CapabilitiesService/ListServices`
for advertised APIs. Service annotations, advertised capabilities and a client
consuming the resulting catalog are three separate parts of discovery.

## Verify and migrate clients

Port-forward the actual release Service's internal port 8080 for diagnosis, then
request `GET /api/v2/services`. For an endpoint reachable with the intended access
policy, a client-side check is:

```bash
# DISCOVERY_BASE_URL is the configured client-reachable base URL.
curl --fail --silent --show-error "${DISCOVERY_BASE_URL%/}/api/v2/services"
```

Include the authorized bearer header if that ingress policy requires it; do not
send service credentials to an unverified host. Inspect the JSON body and require
`schema-version` equal to 2, the expected API services and reachable advertised
endpoints. A status code without this body check is insufficient. Verify the
external catalog on port 8081 and through the real ingress from a client network.
Readiness and liveness use `/api/v2/services` on the internal port.

A v2 service has `name`, `capability_source`, and optional `rest` and `grpc`
transports. Select by capabilities and supported transport, not array position.
REST has `url` plus `endpoints`: select an endpoint name and supported version,
then combine `rest.url` with that version's `path`. gRPC has `url` plus endpoint
`service` names; connect to `grpc.url` using the advertised fully qualified service.
Do not invent a missing path or require both transports. Carry this selected
capability, transport and version through to the actual client request: a catalog
check followed by an unrelated manually supplied Storage URL does not validate the
advertised route. Preserve the selected REST version/path or gRPC service in the
prepared client check and report an unsupported route instead of forcing REST.

The legacy `/api/v1/services` compatibility route remains enabled by
`config.v1Endpoints.enabled`; v1 `id`/`type` assumptions must not be imposed on v2.
Test old clients explicitly before removing compatibility. A successful HTTP
response alone does not prove that advertised services are reachable or authorized.

If registration is missing, inspect operator logs, RBAC, the watched namespace,
Service annotations and actual target capability responses before restarting pods.
The [published Discovery deployment examples](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/dev-journey/full-deployment/discovery-service.html)
still describe static Discovery; [operator runbook](https://docs.omniverse.nvidia.com/ovstorage/ovstorage-guide/latest/runbooks/index.html)
commands using `/v2alpha/services` also conflict with the selected operator. They describe a different
configuration model; they do not override the published profile's valid static
chart or establish a successful Auto Discovery deployment.
