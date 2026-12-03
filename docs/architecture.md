# Architecture

[Overview](../README.md) · [Security controls](security.md)

## Two independent offline paths

The [session client](../src/sentinel/bma_client.py) accepts a temporary credential supplier and an injectable HTTP transport. It signs for `bedrock-mantle` in `us-east-1`. Tests replace HTTP with queued responses while retaining botocore signing. The client supports creation, retrieval, message submission, cancellation, event streaming, item pagination and deletion. It limits JSON responses to 1 MiB and item retrieval to ten pages. A failed create is never automatically replayed.

The [direct fixture](../infrastructure/direct_fixture.py) runs a different exercise. A local listener emulates the service side of registration and direct WebSocket initialization. The real executable starts a managed child. The two test paths share no live session.

```mermaid
sequenceDiagram
    participant H as Windows harness
    participant F as Linux loopback fixture
    participant W as Codex worker
    participant C as Managed child
    H->>F: Synthetic record over stdin
    F->>W: Start isolated direct worker
    W->>F: Signed registration
    F-->>W: Mock registration response
    W->>F: Signed WebSocket upgrade
    F-->>W: Upgrade and initialize
    F->>W: Request child checks
    W->>C: Run isolation assertions
    C-->>W: Exit status
    W-->>F: Process result
    F->>W: SIGINT
```

## Intended live path

A trusted client would create a self-hosted session and obtain its environment ID. The worker would attach outbound using direct SigV4 transport. BMA would coordinate the turn with Luna. The client would retrieve completion evidence and items. Direct forwarding is unsupported in the tested version.

## Diagnostic boundary

[handle_read](../src/sentinel/mcp_server.py) invokes an injected backend only after [authorization](../src/sentinel/authorization.py). The backend receives a frozen request with trusted account, region, allowed IDs and parsed arguments.

| Proposed MCP tool | Implemented input boundary |
| --- | --- |
| `list_ec2_instances` | Optional name filter, limit 1–20, bound to allowed IDs |
| `get_instance_health` | Exactly one approved instance ID |
| `get_instance_metrics` | One approved instance, 1–4 distinct allowed metrics, five-minute period |

The [schema](../src/sentinel/schemas.py) allows CPU utilization, status check failure and network bytes in or out. Lookback choices are 15, 60, 180 and 1,440 minutes. The eventual backend must enforce the bound scope on AWS queries and returned data. No MCP wire server or EC2/CloudWatch backend ships here.
