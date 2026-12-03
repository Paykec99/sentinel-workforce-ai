# Roadmap and operating limits

| Milestone | Evidence or exit condition |
| --- | --- |
| Foundation | Python package, input contracts, authorization and offline regression suite implemented |
| BMA preflight | Live model catalog and IAM checks completed. Direct transport tested locally. |
| First live turn | Blocked. The isolated worker only has loopback and cannot resolve or reach Mantle. |
| Read-only investigation | Build an MCP adapter and a separately authorized EC2 and CloudWatch backend. Verify scoped results against real observations. |
| Operational validation | Exercise adversarial prompts, sanitized audit records, conversation continuity and cleanup. |
| Later work | Human approvals, dashboard and durable state after the read-only workflow is proven |

## First live gate

Validate an isolated disposable runtime with restricted DNS, HTTPS and WebSocket egress. Demonstrate that the child cannot obtain operator or connection credentials. Keep host shares disabled. Recheck the exact account and restricted role identities. Obtain approval covering one session, one short turn and cleanup before starting.

Use the returned environment ID for direct attachment. Verify readiness, send one message, and record completed assistant content and usage if available. Stop on ambiguous creation or submission and reconcile state before retrying.

## Cost and cleanup

The development target is $25 total. Offline tests consume local compute only. Before a live run, review current regional model pricing and any session or compute charges. Estimate token cost by multiplying input and output counts by their respective per-token rates. Include any additional fees separately. The budget target does not enforce a limit.

For an authorized live run, delete only the recorded test session and verify its removal. Stop the worker, discard temporary credentials and remove its disposable storage. Record any failed cleanup for manual reconciliation. Review persistent IAM roles separately with the account owner. Offline tests have no AWS cleanup step.
