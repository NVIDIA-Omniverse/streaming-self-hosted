# Architecture

Clients discover endpoint capabilities, then call the selected Storage, Notifications,
Permission, User Info, Live Edit or Thumbnail service. Deployable implementations
connect those APIs to backend storage, queues, identity and databases. The API
contracts and service implementations are independently versioned.

For more detailed documentation on each API and service adapter, refer to the [overview](overview.md#api-and-service-adapter-breakdown) section of this guide.

This architecture is designed for flexibility: you can replace or extend compatible service implementations with your own custom service adapters or infrastructure components to best fit your deployment needs.

> **Cluster-agnostic:** This architecture can be deployed on any Kubernetes distribution including MicroK8s, EKS, AKS, GKE, or bare metal clusters. The choice of cluster target is independent of which services you deploy.

> **Authorization:** The NVIDIA-provided **Permission Service** sits alongside the other service adapters as an optional, independently deployable component. Other services call it (gRPC 3010 / REST 3000) to answer PARC authorization questions — *can Principal P perform Action A on Resource R?* — evaluated against Cedar policies stored in a config file (read-only) or PostgreSQL (read-write). It reads authorization policy; it does not manage the identity provider. See `references/deployment/production-adapter-stack.md` (Permission Service section) and `references/apis/permissions-api.md`.

> **Identity:** Alongside storage, NVIDIA ships the **Microsoft Graph User Info Service** — a read-only identity service that serves a synchronized replica of Microsoft Entra ID over the User Info API (REST + gRPC), so other services and UIs (e.g. Permissions UI, Storage Navigator) can resolve users, groups, and memberships and search directory names from one place. It registers with Discovery under the `userinfo` service type like any other component. See `references/deployment/userinfo-service.md` and `references/apis/userinfo-api.md`.

For deployment walkthroughs, see `references/deployment/`.
