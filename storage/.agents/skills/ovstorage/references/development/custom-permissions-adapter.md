# Custom Permissions Adapter Development Reference

## Overview

The USD Storage Permission API defines how Omniverse services integrate authentication and authorization. The Permission Service reads from an underlying authorization system managed by the customer -- it does **not** provide APIs for configuring or changing authorization rules.

**NGC Download**: https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/resources/permission-api

> **Full collection** (all services, charts, and API specs): https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/collections/storage_apis

### PARC Model

Every authorization check evaluates four components:

| Component     | Description                                                                                 |
|---------------|---------------------------------------------------------------------------------------------|
| **Principal** | A user or service identity. Must contain the `sub` claim from an ID token issued by the Identity Provider. May include additional token claims. |
| **Action**    | The operation being performed. Contains a `name` (e.g. `read`, `write`) and a `service` (e.g. `storage`, `tags`). |
| **Resource**  | The object being acted upon. Contains an `id` (unique identifier), `type` (classification), and `data` (additional info for policy evaluation). |
| **Context**   | Optional. Extra request metadata such as caller IP address or geolocation.                  |

Example authorization questions:

- Can user *Alice* [PRINCIPAL] *generate a thumbnail* [ACTION] for */Images/Picture.jpg* [RESOURCE]?
- Can user *Bob* [PRINCIPAL] *upload* [ACTION] *a 1GB file* [RESOURCE] to */Projects/* [RESOURCE]?
- Can *USD Search Service* [PRINCIPAL] *read tags* [ACTION] for */Projects/Scene.usd* [RESOURCE]?

### Supported Authorization Models

The Permission Service supports any authorization model that evaluates PARC tuples, including:

| Abbreviation | Model                          |
|-------------|--------------------------------|
| RBAC        | Role-Based Access Control      |
| ABAC        | Attribute-Based Access Control |
| ReBAC       | Relationship-Based Access Control |
| ACL         | Access Control List            |

### Obtaining the Permission API

Download the Permission API resource from NGC:

```
nvidia/omniverse/permission-api:{version}
```

### Key Assumptions

- OpenID Connect is used for authentication by default. Implementations may use other mechanisms.
- Clients should cache authorization results for a limited time. The Permission Service returns the `Cache-Control` header to indicate cache duration.

---

## Authorization Flows

### User Principal (Authorization Code Flow with PKCE)

Applications that make API requests to Omniverse services on behalf of users must integrate with an **Identity Provider** using OpenID Connect (or another authentication mechanism).

**Flow:**

1. The **Customer Application** authenticates the user via Authorization Code Flow with PKCE (RFC 7636).
2. The application receives an ID token from the **Identity Provider**.
3. When calling an **Omniverse Service**, the application passes the token in the request.
4. The **Omniverse Service** calls the **Permission Service** to verify user identity and check authorization.
5. The **Permission Service** retrieves public keys from the **Identity Provider**, validates the token, and evaluates the authorization policy.

### Service Principal (Client Credentials Flow)

Requests from one service to another use the Client Credentials Flow. The caller service must be registered in the Identity Provider, which generates a `client_id` and `client_secret`.

**Token request example:**

```http
POST /token HTTP/1.1
Authorization: Basic QWxhZGRpbjpvcGVuIHNlc2FtZQ==
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

**Response:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
"token_type": "Bearer",
"expires_in": 3599,
"access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiIsIng1dCI6Ik1uQ19WWmNBVGZNNXBP..."
}
```

**Flow:**

1. The **Customer Service** sends credentials to the Identity Provider's `/token` endpoint using Basic Auth (RFC 7617).
2. The Identity Provider returns an access token.
3. The Customer Service passes the access token when calling the **Omniverse Service**.
4. The Omniverse Service calls the **Permission Service** to verify the caller identity and authorization.
5. The Permission Service validates the token and evaluates the policy.

---

## REST API

The Permission Service exposes two REST endpoints:

- `POST /v1beta/authorization/` -- single authorization check
- `POST /v1beta/authorization/batch/` -- batch authorization check

### POST /v1beta/authorization/

Checks if a principal has access to perform an action on a resource.

**Request format:**

```http
POST /v1beta/authorization/ HTTP/1.1
Authorization: Bearer <accessToken>
Content-Type: application/json

{
   "principal": <JSON object with "sub" field>,
   "action": <JSON object with "name" and "service" fields>,
   "resource": <JSON object with "id", "type" and "data" fields>,
   "context": <any valid JSON object>
}
```

**Field descriptions:**

| Field       | Required | Description                                                                                                   |
|-------------|----------|---------------------------------------------------------------------------------------------------------------|
| `principal` | No*      | Identity of the user or service. Must contain `sub`. May be omitted if same as the bearer token payload.       |
| `action`    | Yes      | Must contain `name` (operation name) and `service` (service performing the action).                            |
| `resource`  | Yes      | Must contain `id` (unique identifier), `type` (resource classification), and `data` (info for policy eval).    |
| `context`   | No       | Optional extra request info (e.g. IP, geolocation). Not used by reference implementation but available for customization. |

**Request example:**

```http
POST /v1beta/authorization/ HTTP/1.1
Authorization: Bearer eyJraWQiOiJvYXV0aC1zaWduL[...]cc5IgUXhY66ML-CZVlRw
Content-Type: application/json

{
   "principal": {"sub": "DdxA9xDiqdUbv", "email": "user@test.com", "exp": 1727821346329},
   "action": {
      "name": "read",
      "service": "storage"
   },
   "resource": {
      "id": "/Projects/Scene.usd",
      "type": "File",
      "data": {
         "resourceIdentity": "/Projects/Scene.usd",
         "metadata": {
            "size": 1024
         }
      }
   },
   "context": {
      "ip": "127.0.0.1",
      "location": {"lat": 54.32, "lon": 33.44}
   }
}
```

**Request example (principal omitted -- inferred from bearer token):**

```http
POST /v1beta/authorization/ HTTP/1.1
Authorization: Bearer eyJraWQiOiJvYXV0aC1zaWduL[...]cc5IgUXhY66ML-CZVlRw
Content-Type: application/json

{
   "action": {
      "name": "download",
      "service": "storage"
   },
   "resource": {
      "id": "/Projects/Scene.usd",
      "type": "File",
      "data": {
         "resourceIdentity": "/Projects/Scene.usd",
         "metadata": {
            "size": 1024,
            "timestamp": 1726640120432
         }
      }
   }
}
```

**Success response (allowed):**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
   "decision": "allow"
}
```

**Success response (denied):**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
   "decision": "deny"
}
```

### POST /v1beta/authorization/batch/

Batched variant that checks multiple principals, actions, and resources in one request.

**Request format:**

```http
POST /v1beta/authorization/batch/ HTTP/1.1
Authorization: Bearer <idToken>
Content-Type: application/json

{
  "condition": "none|and|or",
  "batches": [
     {
        "principal": <any valid JSON object>,
        "actions": [<JSON object with "name" and "service">, ...],
        "resource": <JSON object with "id", "type" and "data" fields>,
        "context": <any valid JSON object>
     },
     ...
  ]
}
```

**Condition modes:**

| Condition | Behavior                                                                                                         |
|-----------|------------------------------------------------------------------------------------------------------------------|
| `none`    | Default. Evaluates all requests independently. The `summary` field is omitted from the response.                 |
| `and`     | Checks if **all** actions are allowed. Stops after the first `deny`. Skipped actions get `decision: "skip"`.     |
| `or`      | Checks if **any** action is allowed. Stops after the first `allow`. Skipped actions get `decision: "skip"`.      |

Instead of sending the same resource multiple times, group all actions for a resource into one PARC object.

**Example -- check multiple actions for one resource (no condition):**

```http
POST /v1beta/authorization/batch/ HTTP/1.1
Authorization: Bearer "eyJraWQiOiJvYXV0aC1zaWduL[...]cc5IgUXhY66ML-CZVlRw"
Content-Type: application/json

{
  "batches": [
    {
      "principal": {"sub": "DdxA9xDiqdUbv", "email": "user@test.com", "exp": 1727821346329},
      "actions": [
         {"name": "read", "service": "storage"},
         {"name": "write", "service": "storage"},
         {"name": "set", "service": "tags"},
         {"name": "get", "service": "tags"}
      ],
      "resource": {
         "id": "/Projects/Scene.usd",
         "type": "File",
         "data": {
            "resourceIdentity": "/Projects/Scene.usd",
            "metadata": {
                "size": 1024,
                "timestamp": 1726640120432
            }
        }
      }
    }
  ]
}
```

**Response:**

```json
{
  "decisions": [
    {
      "storage:read": {"decision": "allow"},
      "storage:write": {"decision": "deny"},
      "tags:set": {"decision": "deny", "reason": "Invalid action."},
      "tags:get": {"decision": "allow"}
    }
  ]
}
```

**Example -- `or` condition (check access to any resource):**

```http
POST /v1beta/authorization/batch/ HTTP/1.1
Authorization: Bearer "eyJraWQiOiJvYXV0aC1zaWduL[...]cc5IgUXhY66ML-CZVlRw"
Content-Type: application/json

{
  "condition": "or",
  "batches": [
    {
      "actions": [{"name": "read", "service": "storage"}],
      "resource": {
        "id": "/Projects/Astronaut/Astronaut.usd",
        "type": "File",
        "data": {
          "resourceIdentity": "/Projects/Astronaut/Astronaut.usd",
          "metadata": {
            "size": 28563210,
            "timestamp": 1726640120432
           }
         }
       }
     },
     {
       "actions": [{"name": "read", "service": "storage"}],
       "resource": {
         "id": "/Projects/Marbles/Marbles_Assets.usd",
         "type": "File",
         "data": {
           "resourceIdentity": "/Projects/Marbles/Marbles_Assets.usd",
           "metadata": {
             "size": 47104,
             "timestamp": 1726640120432
           }
         }
       }
     }
   ]
}
```

**Response:**

```json
{
   "summary": {"decision": "allow"},
   "decisions": [
      {"storage:read": {"decision": "allow"}},
      {"storage:read": {"decision": "skip"}}
   ]
}
```

**Example -- `and` condition (require all actions):**

```http
POST /v1beta/authorization/batch/ HTTP/1.1
Authorization: Bearer "eyJraWQiOiJvYXV0aC1zaWduL[...]cc5IgUXhY66ML-CZVlRw"
Content-Type: application/json

{
  "condition": "and",
  "batches": [
    {
      "actions": [
         {"name": "read", "service": "storage"},
         {"name": "write", "service": "storage"},
         {"name": "set", "service": "tags"},
         {"name": "get", "service": "tags"}
      ],
      "resource": {
         "id": "/Projects/Scene.usd",
         "type": "File",
         "data": {
            "resourceIdentity": "/Projects/Scene.usd",
            "metadata": {
                "size": 1024,
                "timestamp": 1726640120432
            }
        }
      }
    }
  ]
}
```

**Response:**

```json
{
  "summary": {"decision": "deny"},
  "decisions": [
    {
      "storage:read": {"decision": "allow"},
      "storage:write": {"decision": "deny"},
      "tags:set": {"decision": "skip"},
      "tags:get": {"decision": "skip"}
    }
  ]
}
```

### REST API Error Codes

| Status | Condition |
|--------|-----------|
| 400 | Parsed payload violates field constraints, including a missing required action |
| 401 | Missing, invalid, or expired authentication credentials |
| 403 | Caller unauthorized to check permissions for the specified payload |
| 429 | Rate limited; the gRPC error table also maps oversized requests to REST 429 |
| 500 | Unexpected server error |

Use the selected contract's `ErrorString` response model from the
[beta.1 REST manual](https://docs.omniverse.nvidia.com/ovstorage/permission-api/1.0.0-beta.1/rest-api.html),
rather than inventing a body or fixed size limit. The
[gRPC error table](https://docs.omniverse.nvidia.com/ovstorage/permission-api/1.0.0-beta.1/grpc.html#permission-api-grpc-error-conditions)
provides the oversized-request mapping; the REST table does not explicitly list it.

---

## gRPC API

### Protobuf Definition

Obtain the protobuf definitions and their imports from the [Permission API
resource on NGC](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/resources/permission-api).
Use `permission-api:1.0.0-beta.1` from the [released NGC resource inventory](../changelog.md#api-resources),
then generate bindings from the acquired resource. The
[Permission API documentation](https://docs.omniverse.nvidia.com/ovstorage/permission-api/1.0.0-beta.1/index.html)
describes the corresponding contract. Keep its license and notices with that resource; the skill package's
license does not relicense it. This reference does not bundle the protocol source.

### gRPC Authentication

Clients should pass authentication via the `Authorization` metadata key in Bearer format. The access token must be a valid token from the Identity Provider (user or service access token). Customers may use different authentication mechanisms (Basic Auth, API Keys, SAML2) and change how authentication is passed.

### gRPC Error Handling

An evaluated policy denial returns `OK` with `DECISION_DENY`. Invalid requests
must be rejected before policy evaluation, including a missing required `action`.
Follow the [beta.1 gRPC error definitions](https://docs.omniverse.nvidia.com/ovstorage/permission-api/1.0.0-beta.1/grpc.html#permission-api-grpc-error-conditions):

| Condition | gRPC status |
|-----------|-------------|
| Malformed request or violated field constraints | `INVALID_ARGUMENT` |
| Missing, invalid, or expired authentication credentials | `UNAUTHENTICATED` |
| Forbidden delegated-principal check when the implementation rejects the call | `PERMISSION_DENIED` |
| Oversized request or rate limit | `RESOURCE_EXHAUSTED` |
| Unexpected server error | `INTERNAL` |

**Documentation conflict:** the REST page requires 403 for a forbidden
delegated-principal check, while the gRPC page permits `OK` with deny as an
alternative and requires transport parity. Resolve this against the selected
contract and implementation; do not treat that exception as permission to accept
malformed requests or claim consistent transport behavior without verification.

---

## Database Configuration

The Permission Service supports two storage backends for policies and metadata.

### Backend Types

| `DATABASE_TYPE` value | Mode       | Description                                                                 |
|-----------------------|------------|-----------------------------------------------------------------------------|
| `postgres`            | Read-write | PostgreSQL backend (default). Full CRUD for policies.                       |
| `config-file`         | Read-only  | YAML files on disk. Auto-reloads on file change. Write operations return "not supported". |

### Configure the NVIDIA implementation separately

Implementing the `permission-api:1.0.0-beta.1` decision contract does not require
copying the NVIDIA service's database layout or management APIs. For deploying
that implementation, follow [Permission Service deployment](../deployment/production-adapter-stack.md#permission-service-optional)
and the versioned [0.0.53 database configuration](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/database-configuration.html).

For policy authoring, read [Cedar entities and policy scopes](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/policy-language.html).
Use the configured service, principal and resource types; do not invent `User` or
`Resource` entity names from generic Cedar examples. Each policy entry contains
one statement. Scope inference controls policy retrieval; it is not the final
authorization decision. Include allowed and denied fixtures and administrator
access checks before broadening policy grants.

The Helm initialization field is `database.init.services`; the standalone metadata
file has a `services` root. They are different inputs. Read their exact formats
before translating between them. Avoid unrestricted starter permits in reusable
production configuration.

The chart uses `database.init.policies` and `database.init.services` to prepare
initialization files mounted at `/etc/permission-config/`, referenced by
`INIT_POLICIES_FILE` and `INIT_METADATA_FILE`. The environment variable name does
not imply a `database.init.metadata` Helm key. Follow the selected chart
[deployment definition](https://docs.omniverse.nvidia.com/ovstorage/permission-service/0.0.53/deployment.html)
for config-file versus Postgres initialization behavior.
