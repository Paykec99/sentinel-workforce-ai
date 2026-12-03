# Sentinel Workforce AI

**Hackathon project brief · work in progress**

An on-call engineer needs an answer about one EC2 instance. Giving an agent a general cloud shell makes the question much more powerful than intended. Sentinel puts a deterministic decision between the proposed tool call and the backend. The operator selects the account, region and instances. The model can eventually request a narrow diagnostic within that scope.

## Engineering contribution

The prototype separates three questions that are easy to conflate. Can the client form signed session requests? Can a real self-hosted worker negotiate the direct protocol? Can a tool request expand its own authority? Each has an independent, reproducible [test path](testing.md). This lets reviewers inspect a denied operation without granting cloud access.

## Evidence for reviewers

- Live AWS preflight returned 63 model IDs including Luna, verified three restricted IAM roles and confirmed both client and connection role assumptions.
- Offline fixtures exercise the session lifecycle and a scripted assistant reply. The real Codex 0.154.0 worker completed a local signed WebSocket exchange and managed-child checks.
- The [demo](demo.md) shows both a permitted read against a mock and attempts rejected before dispatch.

The isolated worker has no external route. Real BMA inference, an MCP connection and live EC2 or CloudWatch diagnosis remain outstanding. The [roadmap](roadmap.md) describes the evidence required next. This brief makes no claim of hackathon submission, eligibility or completion.
