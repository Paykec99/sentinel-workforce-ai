# Sentinel Workforce AI

**A security-first AWS Cloud Engineer agent in development.** Sentinel is designed to investigate EC2 health using Amazon Bedrock Managed Agents (BMA) while keeping AWS permissions under operator control.

[Run locally](docs/setup.md) · [Mock demo](docs/demo.md) · [Architecture](docs/architecture.md) · [Security](docs/security.md) · [Test evidence](docs/testing.md)

## The problem

An engineer asks, “Why is this instance unhealthy?” A useful answer needs evidence from EC2 and CloudWatch. The question alone cannot establish which account, region or instance the agent may inspect. Sentinel separates those decisions from the conversation. A trusted host supplies scope, and Python validates each request before a backend can receive it.

## What works today

| Evidence | Result |
| --- | --- |
| Live AWS preflight | Signed model discovery returned HTTP 200 and 63 distinct IDs, including `openai.gpt-5.6-luna`. Three IAM roles were verified and STS confirmed both restricted operator profiles. |
| Offline Python | Tests cover SigV4 session requests, response handling, tool contracts and authorization. |
| Offline Linux integration | Real Codex 0.154.0 connected to a loopback WebSocket fixture with synthetic credentials. A managed child ran isolation checks. |
| Pending | First live BMA session and inference, MCP transport, AWS diagnostic adapters and an end-to-end investigation. |

## Architecture

Solid arrows show exercised paths. Dotted arrows show integration work ahead.

```mermaid
flowchart LR
    Client[Python SigV4 client] --> Catalog[AWS model catalog]
    Client --> HTTP[Mock session API]
    Client -.-> BMA[Managed session with Luna]
    BMA -.-> Worker[Codex exec-server]
    Worker --> Local[Loopback protocol fixture]
    Worker -.-> MCP[Planned MCP adapter]
    MCP -.-> Gate[Typed authorization]
    Tests[Tool tests] --> Gate
    Gate --> Fake[Mock backend]
    Gate -.-> AWS[EC2 and CloudWatch reads]
```

The client manages session requests. A separate connection identity is reserved for the self-hosted worker. The model cannot grant itself a larger resource scope through tool arguments. See the [IAM design](docs/security.md) for where enforcement still needs live validation.

## Quick start

Use Python 3.11+ from the repository root. Activate the virtual environment as shown in [setup](docs/setup.md) before installing dependencies.

```sh
python -m venv .venv
# Bash
. .venv/bin/activate
python -m pip install -e ".[test]"
python -m pytest -q
python -m pytest -q -s tests/unit/test_bma_client.py::test_mock_sentinel_reply
```

The demo prints a **MOCKED** reply supplied by a fixture. No AWS profile, model access or Linux worker is needed. The optional [direct transport check](docs/testing.md) runs separately on Windows with WSL2.

## Repository guide

| Location | Purpose |
| --- | --- |
| [Python package](src/sentinel) | Session client, scope, parsing and read authorization |
| [Tests](tests) | Offline API fixtures, contract checks and denial cases |
| [Infrastructure](infrastructure) | Isolated worker check and placeholder IAM template |
| [Roadmap](docs/roadmap.md) | Live integration gates, cost controls and cleanup |
| [Hackathon overview](docs/hackathon-submission.md) | Design rationale, results and demo sequence |

Offline checks incur no AWS charges. The first live turn remains blocked by worker connectivity and credential isolation requirements. The project targets a total AWS development budget of $25, with no automatic spending cap.

Built for the AWS Builder Center Bedrock Managed Agents hackathon. The project uses AWS botocore for request signing, the OpenAI Codex exec-server for direct transport and pytest for reproducible checks.
