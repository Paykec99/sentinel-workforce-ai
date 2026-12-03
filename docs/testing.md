# Test guide

Run from the checkout root after [setup](setup.md). On Windows use `.\.venv\Scripts\python.exe` in place of `python` if the environment is inactive.

```sh
python -m pytest -q
python -m pytest -q tests/security
python -m pytest -q tests/unit/test_contracts.py
python -m pytest -q tests/unit/test_bma_client.py
```

The [network guard](../tests/conftest.py) blocks common Python socket connection, datagram and DNS calls during pytest. The default marker filter excludes live AWS tests. The [session fixtures](../tests/unit/test_bma_client.py) use synthetic credentials and injected HTTP responses. They exercise signing scope, request bodies, pagination, event streams and error handling. The [contract tests](../tests/unit/test_contracts.py) cover input limits and the [security tests](../tests/security/test_authorization.py) verify denials before dispatch.

## Optional Windows and WSL2 probe

The tested layout uses an x86-64 Ubuntu 22.04 WSL2 distribution, a non-root default user, and a local Windows checkout accessible through the default WSL drive mount. Set `SENTINEL_WSL_DISTRO` to the installed distribution name if different from `Ubuntu`.

The Linux user needs the standalone Codex 0.154.0 executable at `$HOME/.local/bin/codex` matching the SHA-256 pinned in [check_worker.sh](../infrastructure/check_worker.sh). The probe also requires Bash, Python 3, coreutils, findutils, awk, iproute2, util-linux, chroot, the listed x86-64 shared libraries and permission to create unprivileged user, mount, network, IPC, UTS and PID namespaces. Do not relax host controls to force a pass.

```powershell
.\.venv\Scripts\python.exe infrastructure/check_direct.py
```

The [launcher](../infrastructure/check_direct.py) creates a private temporary tree under the Linux home and stages only the shell and Python probes. The child has no Windows drive mounts. The launcher removes the staged files and empty directories on normal exit. If interrupted, inspect the specific temporary tree before removing it.

A successful run verifies the binary digest, loopback-only networking, rejection of direct forwarding, termination after a mock 403, signed upgrade and initialization, managed-child checks and clean SIGINT exit. The fixture checks signing scope and token headers without recomputing the signature. No real TLS endpoint or AWS session participates. A missing prerequisite leaves this integration unverified even when pytest passes.
