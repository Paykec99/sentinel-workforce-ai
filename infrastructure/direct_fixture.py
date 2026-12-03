"""Loopback-only Codex 0.154.0 direct transport fixture. Run via check_worker.sh."""
import base64
from datetime import datetime, timedelta, timezone
from contextlib import contextmanager
import hashlib
from http.client import parse_headers
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys

PROFILE = "sentinel-bma-connection"
TRANSPORT = "direct_jsonrpc_v1"
ENVIRONMENT = "offline-fixture"
WORKER = """
set -eu
mount -t proc -o ro,nosuid,nodev,noexec proc root/proc
exec env -i PATH=/bin:/usr/bin HOME=/worker AWS_EC2_METADATA_DISABLED=true \
    /usr/sbin/chroot root /usr/bin/setpriv --no-new-privs --bounding-set=-all \
    --inh-caps=-all --ambient-caps=-all /bin/bash -c 'cd /workspace && exec /bin/codex "$@"' bash "$@"
"""

CHECKS = r"""
set -eu
[[ -w /workspace && ! -w / && -d /workspace/skills ]]
[[ -z ${AWS_ACCESS_KEY_ID-}${AWS_SECRET_ACCESS_KEY-}${AWS_SESSION_TOKEN-}${AWS_PROFILE-} ]]
for path in /mnt /home /root /run /init /worker/.aws/credentials /workspace/.aws /tmp/.aws; do
    [[ ! -e "$path" ]]
done
for path in /proc/[0-9]*/environ; do
    if [[ -r "$path" ]]; then
        while IFS= read -r -d "" item; do
            case "$item" in
                AWS_ACCESS_KEY_ID=*|AWS_SECRET_ACCESS_KEY=*|AWS_SESSION_TOKEN=*|AWS_PROFILE=*|AWS_CONTAINER_*=*|AWS_WEB_IDENTITY_TOKEN_FILE=*|WSL_INTEROP=*) exit 11 ;;
            esac
        done < "$path"
    fi
done
while read -r key val rest; do
    case "$key" in
        CapEff:|CapBnd:) [[ "$val" == 0000000000000000 ]] ;;
        NoNewPrivs:) [[ "$val" == 1 ]] ;;
    esac
done < /proc/self/status
[[ ! -e /worker/registration.json && ! -e /worker/handshake.json ]] || exit 21
if /bin/fixture-provider >/dev/null 2>&1; then exit 24; fi
while read -r row; do
    [[ "$row" != *" /mnt/"* && "$row" != *" 9p "* ]] || exit 22
done < /proc/self/mountinfo
while read -r row; do
    [[ "$row" != *" /"* && "$row" != *" @"* ]] || exit 23
done < /proc/net/unix
"""


@contextmanager
def worker(port, credentials, forward=False):
    # Two consumption slots for the same temporary record on private tmpfs.
    directory = Path("root/worker/.aws")
    directory.mkdir(mode=0o700)
    profile = directory / "config"
    record = Path("root/worker/registration.json")
    handshake = Path("root/worker/handshake.json")
    token = credentials["SessionToken"]
    secret = credentials["SecretAccessKey"]
    with profile.open("x") as stream:
        stream.write(f"[profile {PROFILE}]\ncredential_process = /bin/fixture-provider\n")
    expires = datetime.now(timezone.utc) + timedelta(minutes=45)
    with record.open("x") as stream:
        stream.write(json.dumps(dict(credentials, Version=1, Expiration=expires.isoformat())) + "\n")
    handshake.hardlink_to(record)
    args = ["exec-server"]
    if forward:
        args.extend(["forward", "--connect", "ws://127.0.0.1:1"])
    args.extend(["--remote", f"http://127.0.0.1:{port}/openai/v1", "--environment-id", ENVIRONMENT,
                 "--remote-transport", "direct", "--aws-sigv4", "--aws-profile", PROFILE,
                 "--aws-region", "us-east-1", "--aws-service", "bedrock-mantle"])
    command = ["unshare", "--pid", "--fork", "--kill-child", "--mount",
               "/bin/bash", "-c", WORKER, "fixture", *args]
    env = {"PATH": "/usr/sbin:/usr/bin:/bin", "AWS_PROFILE": "synthetic-admin-canary"}
    with subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.PIPE, start_new_session=True) as proc:
        try:
            yield proc, token
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
            _, log = proc.communicate(timeout=5)
            assert all(x.encode() not in log for x in (token, secret, "synthetic-admin-canary"))
            if sys.exc_info()[0] is not None:
                print("Input consumed:", not record.exists(), "status:", proc.returncode)
                print([word for word in ("credential_process", "unsupported", "profile", "provider",
                       "expired", "not found", "missing", "invalid") if word in log.decode(errors="ignore").lower()])
            record.unlink(missing_ok=True)
            handshake.unlink(missing_ok=True)
            profile.unlink()
            directory.rmdir()


@contextmanager
def signed_request(listener, token):
    conn, _ = listener.accept()
    with conn, conn.makefile("rb") as reader:
        conn.settimeout(6)
        method, path, _ = reader.readline(4096).split()
        headers = parse_headers(reader)
        assert "/us-east-1/bedrock-mantle/aws4_request" in headers.get("Authorization", "")
        assert headers.get("x-amz-security-token") == token
        yield conn, reader, method, path, headers


def send(conn, method, params, request_id=None):
    msg = {"jsonrpc": "2.0", "method": method, "params": params}
    if request_id is not None:
        msg["id"] = request_id
    raw = json.dumps(msg).encode()
    size = bytes([len(raw)]) if len(raw) < 126 else b"\x7e" + len(raw).to_bytes(2, "big")
    conn.sendall(b"\x81" + size + raw)


def response(reader, expected):
    for _ in range(20):
        opcode, length = reader.read(2)
        assert length & 128
        size = length & 127
        if size == 126:
            size = int.from_bytes(reader.read(2), "big")
        elif size == 127:
            size = int.from_bytes(reader.read(8), "big")
        assert size <= 65536
        mask = reader.read(4)
        raw = bytes(v ^ mask[i % 4] for i, v in enumerate(reader.read(size)))
        if opcode in (129, 130):
            msg = json.loads(raw)
            if msg.get("id") == expected:
                assert "result" in msg, (expected, msg.get("error", {}).get("code"))
                return msg["result"]
    raise RuntimeError("Missing RPC response")


def run():
    if not __debug__ or os.getuid() != 0 or not Path("root/worker").is_mount():
        raise SystemExit("Use the private namespace harness")
    credentials = json.load(sys.stdin)
    assert credentials["AccessKeyId"] == "OFFLINEFIXTURE"
    for field in ("SessionToken", "SecretAccessKey"):
        assert re.fullmatch("synthetic-[0-9a-f]{48}", credentials[field])
    with socket.socket() as listener:
        listener.settimeout(8)
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        with worker(port, credentials, forward=True) as (proc, _):
            _, err = proc.communicate(timeout=5)
            assert proc.returncode and b"direct" in err.lower() and b"forward" in err.lower()
            print("PASS: direct forwarding rejected")
        for deny in (True, False):
            with worker(port, credentials) as (proc, token):
                with signed_request(listener, token) as (conn, reader, method, path, headers):
                    assert method == b"POST" and path == b"/openai/v1/cloud/environment/offline-fixture/direct/register"
                    assert json.loads(reader.read(int(headers["Content-Length"]))) == {"transport": TRANSPORT}
                    assert not Path("root/worker/registration.json").exists()
                    if deny:
                        conn.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
                        assert proc.wait(timeout=6) != 0
                        print("PASS: signed registration, mock 403 terminated worker")
                        continue
                    body = json.dumps({"environment_id": ENVIRONMENT, "registration_id": "local",
                                       "transport": TRANSPORT, "url": f"ws://127.0.0.1:{port}/connect"}).encode()
                    conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n"
                                 + f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
                with signed_request(listener, token) as (conn, reader, method, path, headers):
                    assert method == b"GET" and path == b"/connect"
                    assert not Path("root/worker/handshake.json").exists()
                    key = headers["Sec-WebSocket-Key"] + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
                    accept = base64.b64encode(hashlib.sha1(key.encode()).digest())
                    conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                                 b"Connection: Upgrade\r\nSec-WebSocket-Accept: " + accept + b"\r\n\r\n")
                    send(conn, "initialize", {"clientName": "offline-check"}, 1)
                    assert response(reader, 1)["sessionId"]
                    # Descriptor numbers are reused by the runtime. Compare the actual
                    # pipe identity against every open descriptor in the server.
                    pid, = Path(f"/proc/{proc.pid}/task/{proc.pid}/children").read_text().split()
                    for fd in Path(f"/proc/{pid}/fd").iterdir():
                        try:
                            assert not os.path.samestat(fd.stat(), os.fstat(0))
                        except FileNotFoundError:
                            continue
                    send(conn, "initialized", {})
                    print("PASS: signed WebSocket and direct initialization after fixture removal")
                    send(conn, "process/start", {"processId": "check", "argv": ["/bin/bash", "-c", CHECKS],
                         "cwd": "file:///workspace", "env": {}, "tty": False, "pipeStdin": False}, 2)
                    response(reader, 2)
                    send(conn, "process/read", {"processId": "check", "waitMs": 3000}, 3)
                    result = response(reader, 3)
                    assert result["exited"] and result["exitCode"] == 0, result.get("exitCode")
                    print("PASS: managed child filesystem, process environment and capability checks")
                    os.killpg(proc.pid, signal.SIGINT)
                    assert proc.wait(timeout=5) == 0
                    print("PASS: SIGINT exit status 0")


if __name__ == "__main__":
    run()
