# User Info API Reference

> **Deployment info** (Helm chart, writer/reader roles, PostgreSQL, Microsoft Entra
> credentials) for the NVIDIA reference implementation is in
> `references/deployment/userinfo-service.md`. This file covers the **API specification** —
> the REST and gRPC contract for looking up users, groups, and memberships.

---

## Overview

The **User Info API** is a read-only identity contract for the Omniverse platform. It gives
every other service a single place to answer "who is this user?", "what groups do they belong
to?", and "which user or group matches this name?" — without each service integrating with the
organization's identity provider on its own.

The API is provider-agnostic: it defines the request/response surface, not how a directory is
sourced. NVIDIA ships a concrete implementation — the **Microsoft Graph User Info Service** —
that serves a synchronized replica of Microsoft Entra ID. Any organization can implement the
same contract against a different identity provider and validate it with the published
conformance test. See `references/deployment/userinfo-service.md` for the NVIDIA implementation.

When explaining a lookup, state both boundaries: the contract is provider-agnostic,
and Microsoft Graph User Info 0.0.8 exposes read-only directory lookup. Its writer
synchronizes a local replica; it does not make this API a directory-management or
password-update API. Choose the requested transport and cite its operation definitions
separately from implementation synchronization and authorization behavior.

**API version:** `v1alpha`

**Authentication:** Bearer token (JWT from the identity provider)
- REST: `Authorization: Bearer <accessToken>`
- gRPC: `authorization` metadata key

Both transports (REST and gRPC) accept the same inputs and return the same information, so
behavior is identical regardless of which a caller uses.

---

## Common Use Cases

- **Stable identifiers for authorization** — resolve mutable references (email addresses,
  group display names) to the immutable identifiers assigned by the identity provider, so
  authorization policies and migrated metadata survive name changes and domain migrations.
- **Human-readable display and autocomplete** — resolve opaque identifiers back into display
  names, emails, and job titles, and power prefix/substring name search in UIs such as the
  Permissions UI and Storage Navigator.
- **Current-user resolution** — identify the signed-in caller from their access token.

---

## Response Models

**User** — a user account in the organization's directory.

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | string | yes | Unique identifier of the user in the identity provider. |
| `display_name` | string | yes | Full display name (e.g. "Jane Doe"). |
| `given_name` | string | no | First/given name. |
| `family_name` | string | no | Last/family name. |
| `email` | string | no | Primary email address. |
| `username` | string | yes | Login username (user principal name). |
| `active` | boolean | no | Whether the account is enabled in the directory. |
| `job_title` | string | no | Job title as recorded in the directory. |

**Group** — a security or distribution group in the organization's directory.

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | string | yes | Unique identifier of the group in the identity provider. |
| `display_name` | string | yes | Display name of the group. |
| `description` | string | no | Human-readable description of the group's purpose. |

List responses wrap results in `{ "items": [...], "next_cursor": <string|null> }` (REST) or
`{ <repeated>, "next_page_token": <string> }` (gRPC).

---

## Pagination

List operations are paginated. Callers request up to `limit` / `page_size` results (default 20,
**capped at 100 server-side**) and follow the opaque `next_cursor` / `next_page_token` token
until it is null/empty.

## Name Filtering

`display_name` filters accept a trailing `*` for **prefix** matching (e.g. `Jan*`); without the
`*` they perform a **substring** search. `email` filters are always exact match.

---

## REST Endpoints (`/api/v1alpha`)

All endpoints are `GET`, return JSON, and require a bearer token.

| Endpoint | Description |
|---|---|
| `/users/me` | Current authenticated user (identity taken from the token). |
| `/users` | List/search users. Query: `email`, `display_name`, `limit`, `cursor`. |
| `/users/{userId}` | Get a user by identifier. |
| `/users/{userId}/groups` | List groups the user is a **direct** member of. |
| `/users/{userId}/groups/{groupId}` | Check membership; returns the **group** or `404`. |
| `/groups` | List/search groups. Query: `display_name`, `limit`, `cursor`. |
| `/groups/{groupId}` | Get a group by identifier. |
| `/groups/{groupId}/users` | List **direct** members of a group. Query: `email`, `display_name`, `limit`, `cursor`. |
| `/groups/{groupId}/users/{userId}` | Check membership; returns the **user** or `404`. |

Error responses share a consistent body: `{ "error": <code>, "message": <text> }`.

### REST Error Codes

| Status | Error code | Condition |
|---|---|---|
| `401` | `unauthorized` | Missing or invalid bearer token. |
| `403` | `forbidden` | Caller lacks permission for the operation. |
| `404` | `not_found` | User/group does not exist, or membership check failed. |
| `429` | `rate_limited` | Identity provider rate limit exceeded (`Retry-After` header set). |
| `502` | `bad_gateway` | Identity provider returned an unexpected error. |
| `500` | `internal_error` | Unexpected internal error. |

### Example — resolve an email to a user ID

```
GET /api/v1alpha/users?email=jane.doe@example.com
Authorization: Bearer eyJhbG...
```

```json
{
  "items": [
    { "id": "a1b2c3d4-...", "display_name": "Jane Doe", "email": "jane.doe@example.com" }
  ],
  "next_cursor": null
}
```

---

## gRPC Service — `UserInfoService`

Package `nvidia.omniverse.userinfo.v1alpha`. The gRPC surface mirrors REST one-for-one:

| RPC | Request → Response | REST equivalent |
|---|---|---|
| `GetCurrentUser` | `GetCurrentUserRequest` → `User` | `GET /users/me` |
| `ListUsers` | `ListUsersRequest` → `ListUsersResponse` | `GET /users` |
| `GetUser` | `GetUserRequest` → `User` | `GET /users/{userId}` |
| `ListUserGroups` | `ListUserGroupsRequest` → `ListUserGroupsResponse` | `GET /users/{userId}/groups` |
| `GetUserGroup` | `GetUserGroupRequest` → `Group` | `GET /users/{userId}/groups/{groupId}` |
| `ListGroups` | `ListGroupsRequest` → `ListGroupsResponse` | `GET /groups` |
| `GetGroup` | `GetGroupRequest` → `Group` | `GET /groups/{groupId}` |
| `ListGroupMembers` | `ListGroupMembersRequest` → `ListGroupMembersResponse` | `GET /groups/{groupId}/users` |
| `GetGroupMember` | `GetGroupMemberRequest` → `User` | `GET /groups/{groupId}/users/{userId}` |

List requests carry `page_size` + `page_token`; responses carry `next_page_token`.

### gRPC Status Mapping

| gRPC status | REST equivalent |
|---|---|
| `UNAUTHENTICATED` | `401` |
| `PERMISSION_DENIED` | `403` |
| `NOT_FOUND` | `404` |
| `RESOURCE_EXHAUSTED` | `429` |
| `UNAVAILABLE` | `502` |
| `INTERNAL` | `500` |

### Discovery integration

A User Info implementation also serves the Omniverse discovery `CapabilitiesService`
(`nvidia.omniverse.discovery.capabilities.v2alpha`) so discovery clients scanning by the
`userinfo` service type can enumerate the APIs it exposes. `CapabilitiesService.ListServices`
is unauthenticated by design and advertises the gRPC service
`nvidia.omniverse.userinfo.v1alpha.UserInfoService` and the REST endpoint at version `v1alpha`,
path `/api/v1alpha/`.

---

## Authorization (Optional)

The contract itself is authentication-only (bearer token). An implementation MAY additionally
integrate the **Permission Service** to authorize each request against a named action before it
runs, and to filter list results per item so callers only see users and groups they are
permitted to see. Health, readiness, and current-user requests are exempt. See
`references/apis/permissions-api.md`.

---

## Conformance

Implementations are validated against the published contract with a conformance test that
checks paths, status codes, response shapes, filter semantics, pagination, and error mapping
over both REST and gRPC. It validates the **contract only** — it does not assert that any
specific user or group exists in a given directory.
