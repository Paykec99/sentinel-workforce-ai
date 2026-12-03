"""Windows offline entry point. No AWS SDK, profile lookup or external endpoint."""
import json
import os
from pathlib import Path
import secrets
import subprocess


def main() -> None:
    base = Path(__file__).resolve().parent
    if len(base.drive) != 2 or not base.drive[0].isalpha():
        raise ValueError("Use a local Windows drive mounted under /mnt in WSL")
    linux_path = "/mnt/" + base.drive[0].lower() + base.as_posix()[2:]
    fixture = {
        "AccessKeyId": "OFFLINEFIXTURE",
        "SecretAccessKey": "synthetic-" + secrets.token_hex(24),
        "SessionToken": "synthetic-" + secrets.token_hex(24),
    }
    # Only the two reviewed probe files are staged. No host bind reaches the worker.
    stage = """
set -eu
umask 077
export HOME="$PWD"
test "$(id -u)" != 0
test -x "$HOME/.local/bin/codex"
run=$(mktemp -d "$HOME/sentinel-g1.XXXXXXXX")
cd "$run"
mkdir probe root workspace workspace/skills
trap 'rm -f probe/check_worker.sh probe/direct_fixture.py && rmdir probe root workspace/skills workspace "$run"' EXIT
for file in check_worker.sh direct_fixture.py; do
    tr -d '\\r' < "$1/$file" > "probe/$file"
done
timeout -k 3 40 bash probe/check_worker.sh
"""
    subprocess.run(
        ["wsl.exe", "-d", os.environ.get("SENTINEL_WSL_DISTRO", "Ubuntu"), "--cd", "~",
         "--exec", "/usr/bin/env", "-i",
         "PATH=/usr/sbin:/usr/bin:/bin", "/bin/bash", "--noprofile", "--norc",
         "-c", stage, "fixture", linux_path],
        input=json.dumps(fixture).encode(), check=True, timeout=55,
    )


if __name__ == "__main__":
    main()
