---
name: gke-container-cache
description: Deploy the NVCF container cache (nvcf-container-cache chart) on GKE so node image pulls from nvcr.io go through an in-cluster pull-through cache. Uses GKE node-pool containerd registryHosts, a private Cloud DNS name, an internal load balancer and the cache CA in Secret Manager instead of the chart's node-editing DaemonSet. Use after the foundation (gcp-infra) and gar-mirror; optional post-foundation stage.
version: "1.0.0"
author: NVIDIA Omniverse Streaming
tags: ["gcp", "gke", "container-cache", "nvcf", "containerd"]
tools: ["Shell", "Read", "Write"]
metadata:
  author: "NVIDIA Omniverse Streaming"
---

<!-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved. -->
<!-- SPDX-License-Identifier: CC-BY-4.0 AND Apache-2.0 -->

# NVCF Container Cache On GKE

## What This Skill Produces

- Terraform (same root module as `gcp-infra`) for: a fixed internal IP, a private
  Cloud DNS zone and record, the cache CA in Secret Manager, and node service account
  access to it.
- `generated/<cluster>-container-cache.sh`: installs the NVCF container-cache chart
  **without its node-config DaemonSet**, plus an internal LoadBalancer Service on the
  fixed IP.
- `generated/<cluster>-containerd-registryhosts.yaml`: the node-pool containerd
  config applied with `gcloud container node-pools update --containerd-config-from-file`.
- A validation procedure that proves node pulls traverse the cache (MISS then HIT).

## Why The Chart's DaemonSet Does Not Work On GKE

The chart routes node pulls by having a DaemonSet write
`/etc/containerd/certs.d/<registry>/hosts.toml` on every node. That only works where
containerd already reads `config_path = /etc/containerd/certs.d`:

| Platform | Node containerd | Chart DaemonSet result |
|---|---|---|
| EKS (AL2023) | `config_path = "/etc/containerd/certs.d"` | Works (cache HITs observed from containerd) |
| RKE2 | Own path under `/var/lib/rancher/rke2/...` | Does not route (known integration limit) |
| GKE (COS) | GKE-managed `config.toml`, inline `registry.mirrors`, no `certs.d`; regenerated on node upgrade/repair | Does not route; edits are unsupported and reverted |

GKE's supported equivalent is node-pool containerd **`registryHosts`**
(GKE `>= 1.34.1-gke.2980000`). With it, GKE sets
`config_path = '/etc/containerd/hosts.d'` and writes `hosts.d/<registry>/hosts.toml`
itself, so this skill removes the DaemonSet and configures node routing through GKE.

## Design Constraints (Verified On A Live Cluster)

1. **TLS is SNI-based.** The cache issues a short-lived leaf certificate per
   handshake from the TLS SNI hostname, signed by the CA bundled in
   `nvcf-proxy-tls-certs` (`nvcf-intermediate-ca` → `nvcf-root-ca`). A client that
   connects to an IP sends no SNI and gets a certificate for the pod address, which
   cannot be verified. GKE `registryHosts` has **no skip-verify**, so the mirror must
   be a **hostname**: a private Cloud DNS record that points at a fixed internal LB IP.
2. **Port 13128 is TLS-only.** The cache has no plain-HTTP registry listener
   (13129 is health only), so `http://` mirrors are not an option.
3. **Nodes trust the CA, not a leaf.** Store the root + intermediate CA bundle (public
   certificates only) in Secret Manager.
4. **The node service account needs two roles on the CA secret:**
   `roles/secretmanager.secretAccessor` **and** `roles/secretmanager.viewer`. With
   only `secretAccessor`, GKE's node agent logs
   `gsm.go ... IAM_PERMISSION_DENIED` at boot and writes the mirror **without** a
   `ca =` line; containerd then fails TLS to the cache and **silently falls back** to
   `nvcr.io`. Pulls still succeed, so a successful pull proves nothing.
5. **The CA is fetched only at node boot.** Changing IAM after nodes boot requires
   re-creating those nodes.
6. **Only list registries the cluster pulls from.** Default: `nvcr.io`. Add
   `stg.nvcr.io` (the chart default also lists it) only for NGC staging images.
   Artifact Registry is not routed through the cache: platform images already come
   from in-region GAR via the node service account.

## Inputs

| Input | Default | Notes |
|---|---|---|
| `CLUSTER_NAME`, `GCP_PROJECT_ID`, `GCP_REGION` | required | |
| `CC_HOSTNAME` / `CC_DNS_DOMAIN` | `nvcf-cache` / `kas.internal` | Private name nodes use. |
| `CC_IP` | required | Free IP inside the node subnet, e.g. the top of the range. |
| `CC_REGISTRIES` | `nvcr.io` | Comma-separated; `stg.nvcr.io` is opt-in. |
| `CC_CHART_VERSION` | from the manifest (`helm-nvcf-container-cache`) | Chart and images mirrored to GAR by `gar-mirror` (`INCLUDE_GROUPS=container_cache`). |
| `CC_NODE_POOLS` | `compute` | Pools to route; add GPU pools after reading **Rollout**. |

## Agent Checkpoints (Ask The User First)

This skill handles GKE end to end; the NVCF chart is used as shipped, with no
change requested from the NVCF component. The agent must stop and ask the user
before each step below, naming the exact cluster, node pool and impact:

| Checkpoint | What to tell the user |
|---|---|
| Install the cache server | Namespace `container-caching`, two PVCs (size and StorageClass), chart version, registries to cache. |
| Terraform for IP, DNS, secret and IAM | The `terraform plan` summary; confirm it adds only these resources. Never apply a plan that also changes a node pool. |
| `registryHosts` on a pool with running nodes | Nodes will be re-created (surge upgrade); which workloads restart (for example OVDC, LLS, NVCA). Start with CPU pools. |
| `registryHosts` on a GPU pool with running nodes | Same, plus GPU capacity risk; confirm surge settings keep the old GPU node until the new one is Ready, and that the function worker will restart. |
| Re-creating nodes without a config change | Drain plus MIG `recreate-instances`, one node at a time; name each node. |
| Adding registries beyond `nvcr.io` | Which images need them (for example `stg.nvcr.io` for NGC staging). |

Read-only checks (rendering, DNS/TLS probes, node `hosts.toml`, cache logs) need no
confirmation.

## Stage Order

1. `gar-mirror` with `INCLUDE_GROUPS=container_cache`: chart plus
   `nvcf-container-cache` and `nvcf-proxy-tls-certs` images.
2. Install the cache server (chart without the DaemonSet) and the internal LB Service.
3. Extract the CA bundle from the cache's served chain (see **CA Bundle**).
4. Terraform: IP, DNS zone and record, Secret Manager secret and version, IAM (both roles).
5. **Wait for IAM and a serving cache**, then apply `registryHosts` to the node pools
   (re-creates nodes). Gate: the ILB Service has the reserved IP and the CA check
   passes. Do not route a pool to the cache before it serves: with nothing behind the
   reserved IP, connections to it hang (no TCP reset), pulls time out with
   `context canceled` instead of falling back to `server`, and every new node on that
   pool fails its `nvcr.io` pulls (for example the GPU Operator's
   `driver-validation` init container). On a fresh cluster this means the cache is
   installed (its images come from Artifact Registry, not `nvcr.io`) before
   `registryHosts`, even when the pools are empty.
6. Validate: node `hosts.toml` has a `ca =` line and a two-node pull shows MISS then HIT.

## Cache Server Install

Install the chart from GAR with a post-renderer that drops the DaemonSet, and pass
`targetHost` as the registries list. Use `kas-hyperdisk` for both PVCs and set
`images.secrets: []` (nodes pull GAR with the node service account).

```bash
# post-render-drop-daemonset.sh (bash 3.2 safe, mikefarah yq v4)
#!/bin/bash
set -euo pipefail
yq eval 'select(.kind != "DaemonSet")' -
```

```bash
helm upgrade --install nvcf-container-cache \
  oci://${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/${GAR_REPOSITORY}/charts/helm-nvcf-container-cache \
  --version "$CC_CHART_VERSION" -n container-caching --create-namespace \
  -f values-gke.yaml \
  --set-string "targetHost=${CC_REGISTRIES//,/\\,}" \
  --set-string images.server=${GAR_PREFIX}/nvcf-container-cache:<tag> \
  --set-string images.certificates=${GAR_PREFIX}/nvcf-proxy-tls-certs:<tag> \
  --post-renderer ./post-render-drop-daemonset.sh --wait
```

Internal LB on the fixed IP (TCP passthrough, port 13128):

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nvcf-container-cache-ilb
  namespace: container-caching
  annotations:
    networking.gke.io/load-balancer-type: "Internal"
spec:
  type: LoadBalancer
  loadBalancerIP: <CC_IP>
  selector:
    app.kubernetes.io/instance: nvcf-container-cache
    app.kubernetes.io/name: nvcf-container-cache
  ports:
    - name: registry-tls
      protocol: TCP
      port: 13128
      targetPort: 13128
```

## CA Bundle

The cache image is distroless. Get the chain from a short-lived pod using the
`nvcf-proxy-tls-certs` image (it has `sh` and `openssl`), connecting with the planned
hostname as SNI. Keep only the CA certificates (drop the leaf):

```bash
openssl s_client -connect <cache-pod-ip>:13128 -servername nvcf-cache.kas.internal -showcerts </dev/null
# chain: [0] leaf CN=nvcf-cache.kas.internal  [1] nvcf-intermediate-ca  [2] nvcf-root-ca
# cache-ca-bundle.pem = [2] root + [1] intermediate
```

Verify before any node change (expect `Verify return code: 0 (ok)`):

```bash
openssl s_client -connect nvcf-cache.kas.internal:13128 -servername nvcf-cache.kas.internal \
  -CAfile cache-ca-bundle.pem -verify_hostname nvcf-cache.kas.internal </dev/null
```

## Terraform Shape

Add to the cluster root module (see `gcp-tf-conventions`):

```hcl
resource "google_compute_address" "container_cache" {
  name         = "${var.cluster_name}-nvcf-cache"
  region       = var.gcp_region
  subnetwork   = google_compute_subnetwork.nodes.id
  address_type = "INTERNAL"
  address      = var.container_cache_ip
  purpose      = "GCE_ENDPOINT"
}

resource "google_dns_managed_zone" "container_cache" {
  name       = "${var.cluster_name}-kas-internal"
  dns_name   = "kas.internal."
  visibility = "private"
  private_visibility_config {
    networks { network_url = google_compute_network.this.id }
  }
}

resource "google_dns_record_set" "container_cache" {
  managed_zone = google_dns_managed_zone.container_cache.name
  name         = "nvcf-cache.kas.internal."
  type         = "A"
  ttl          = 300
  rrdatas      = [google_compute_address.container_cache.address]
}

resource "google_secret_manager_secret" "container_cache_ca" {
  secret_id = "${var.cluster_name}-nvcf-cache-ca"
  replication {
    auto {}
  }
}

# Public CA certificates only (no private key); safe in Terraform state.
resource "google_secret_manager_secret_version" "container_cache_ca" {
  secret      = google_secret_manager_secret.container_cache_ca.id
  secret_data = file(var.container_cache_ca_bundle_file)
}

resource "google_secret_manager_secret_iam_member" "container_cache_ca_accessor" {
  secret_id = google_secret_manager_secret.container_cache_ca.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.gke_nodes.email}"
}

# Required: the GKE node agent reads secret metadata before the content.
resource "google_secret_manager_secret_iam_member" "container_cache_ca_viewer" {
  secret_id = google_secret_manager_secret.container_cache_ca.id
  role      = "roles/secretmanager.viewer"
  member    = "serviceAccount:${google_service_account.gke_nodes.email}"
}
```

Enable `dns.googleapis.com` and `secretmanager.googleapis.com` with
`disable_on_destroy = false`. Every node pool that gets `registryHosts` through
`gcloud` must ignore the field in Terraform, or a later apply records it as removed:

```hcl
lifecycle {
  ignore_changes = [initial_node_count, node_config[0].containerd_config]
}
```

## Node Pool Containerd Config

```yaml
registryHosts:
- server: nvcr.io
  hosts:
  - host: https://nvcf-cache.kas.internal:13128
    capabilities:
    - HOST_CAPABILITY_PULL
    - HOST_CAPABILITY_RESOLVE
    ca:
    - gcpSecretManagerSecretUri: projects/<PROJECT_NUMBER>/secrets/<cluster>-nvcf-cache-ca/versions/<N>
```

`server` stays the upstream fallback. Reference the secret version by number.

```bash
gcloud container node-pools update <pool> --cluster "$CLUSTER_NAME" \
  --region "$GCP_REGION" --project "$GCP_PROJECT_ID" \
  --containerd-config-from-file=containerd-registryhosts.yaml
```

## Rollout

- Applying or changing `registryHosts` **re-creates the pool's nodes** (surge
  upgrade). Pools at 0 nodes update in seconds.
- Apply to CPU pools first and validate before GPU pools.
- GPU pools: with the default surge settings (`maxSurge=1`, `maxUnavailable=0`) the
  replacement GPU node must be Ready before the old one drains, so a stockout stalls
  the update instead of removing the only GPU. Expect the function worker to restart.
  Observed on a live T4 pool during a stockout: the update failed with
  `ZONE_RESOURCE_POOL_EXHAUSTED`, the old GPU node and its worker kept running, the
  pool status became `ERROR`, and `registryHosts` was **not** applied to it. Terraform
  showed no changes (the pool is not tainted). Retry the update when capacity returns;
  until then that pool keeps pulling directly from upstream.
- To re-create nodes **without** a config change (for example after fixing IAM), a
  same-version `gcloud container clusters upgrade --node-pool` is a no-op when the
  nodes are already at that version. Drain each node, then
  `gcloud compute instance-groups managed recreate-instances <mig> --instances=<node>`,
  one at a time, and `kubectl uncordon` when it rejoins.

## Validation

1. Node config (read with a `kubectl debug node/<node> --profile=sysadmin` pod):

```bash
cat /host/etc/containerd/hosts.d/nvcr.io/hosts.toml
# must contain: ca = ['/etc/containerd/certs.d/projects/.../ca.crt']
chroot /host journalctl -b | grep gsm.go
# must show: Successfully fetched secret "projects/.../versions/N"
```

2. Pull test: run a small `nvcr.io` image with `imagePullPolicy: Always` pinned to
   node A, then node B, and read the cache log since the start time. Expect blobs
   `MISS` from node A's IP and `HIT` from node B's IP (`http_user_agent` is
   `containerd/...`). 401/`BYPASS` on manifests are normal auth challenges.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Pulls succeed, cache log shows no node requests | Mirror has no `ca =` line; containerd fell back to upstream | Check `gsm.go` in the node journal; grant both secret roles; re-create the nodes. |
| `gsm.go ... IAM_PERMISSION_DENIED` | Missing `roles/secretmanager.viewer` (or accessor) on the secret | Add both roles at secret level, then re-create nodes. |
| `certificate is valid for <pod-ip>` | Mirror addressed by IP (no SNI) | Use the private DNS hostname. |
| Terraform plan wants to change a node pool after `gcloud` update | `containerd_config` drift | Add it to `ignore_changes`; never apply that diff. |
| Same-version node pool upgrade does nothing | Nodes already at that version | Drain plus MIG `recreate-instances` per node. |
| `nvcr.io` pulls fail with `context canceled` / `ImagePullBackOff` on routed pools | `registryHosts` applied before the cache and its ILB serve; the reserved IP blackholes connections, so containerd never reaches the `server` fallback | Install the cache and ILB (Stage Order 2); pending pulls recover on retry. Delete `ImagePullBackOff` pods to retry immediately. |

## Destroy

`helm uninstall` the chart, delete the ILB Service, set `registryHosts: []` on each
routed pool (re-creates nodes), then `terraform destroy` removes the IP, DNS zone,
secret and IAM. No node files need manual cleanup; GKE owns `hosts.d`.

## Validation Checklist

- [ ] Chart rendered and installed without the DaemonSet; images and chart from GAR.
- [ ] Internal LB on the fixed IP; private DNS name resolves to it from nodes.
- [ ] CA bundle (root + intermediate only) in Secret Manager; hostname verification passes.
- [ ] Node SA has `secretAccessor` **and** `viewer` on the secret before nodes boot.
- [ ] Routed pools ignore `containerd_config` in Terraform.
- [ ] Every routed node's `hosts.toml` has a `ca =` line.
- [ ] Two-node pull test shows MISS then HIT from the node IPs.
- [ ] GPU pools changed only with surge settings that keep the old node until the new one is Ready.
