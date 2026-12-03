# Security model

[Architecture](architecture.md) · [Denial tests](../tests/security/test_authorization.py)

## Separate identities

The [IAM template](../infrastructure/iam/g1-roles.template.json) retains the policy design with placeholders for the account and Identity Center role suffix. It reflects one lab's Identity Center region and permission set. Review the full operator principal for your own environment before any deployment. The private deployment plan and provisioning utility are excluded.

| Identity | Intended authority in the default project in us-east-1 |
| --- | --- |
| `SentinelBMAClientRole` | Create, get and delete sessions, post events, list events and items. Pass only the named session role to the Mantle service. |
| `SentinelBMASessionRole` | Mantle service trust constrained by source account and regional ARN. Create inference only for `openai.gpt-5.6-luna`. |
| `SentinelBMAConnectionRole` | Register and connect environments. No session management or diagnostic reads. |

Only the trusted operator assumes the client and connection roles. The service assumes the session role. Prior live checks verified the three roles and successful STS assumption of the two operator-facing roles. Model discovery used a separate operator identity. The restricted session actions and model entitlement still need live verification.

## What enforces scope

The parser rejects unknown tools, unexpected keys, invalid IDs and unbounded requests. A caller cannot supply an account, region, role or approval flag. Empty scope denies reads. Discovery preserves the whole allowlist even when a filter contains instructions. Health and metrics narrow it to one authorized ID. The injected backend remains trusted and must enforce that scope. No tool can reboot or delete an instance.

## Worker isolation and limits

The offline probe uses Linux namespaces, a restricted filesystem, private temporary storage, loopback networking, cleared environment, dropped capabilities and no-new-privileges. A synthetic provider consumes one record name for registration and one for upgrade. The managed child checks for remaining inputs, AWS variables, host mounts and accessible provider sockets after initialization.

These checks do not establish isolation of process memory, pre-initialization access, credential refresh or live reconnects. Keep the worker away from host SSO caches, operator profiles and shared credentials. Never supply real credentials to this fixture. A future live worker needs a separately validated short-lived connection identity and restricted egress.

## Handling evidence

Keep only sanitized outcomes and usage counts. Exclude account details, session IDs, signed headers, raw logs and local IAM plans. Report suspected credential exposure privately, revoke affected access through the owner and review history before publishing.
