#!/bin/bash
# Offline probe only. The Windows harness supplies a synthetic fixture on stdin.
set -euo pipefail
umask 077
binary="$HOME/.local/bin/codex"
echo "3188814c35471432d4123203e0eb38e5bddc60226e3d7ddf0e59e649ea140022  $binary" | sha256sum -c -
for dir in . root workspace workspace/skills; do
    [[ ! -L "$dir" && $(stat -c '%a:%u' "$dir") == "700:$(id -u)" ]]
done
[[ -z $(find workspace -mindepth 1 ! -path workspace/skills -print -quit) ]]
[[ -z $(find root -mindepth 1 -print -quit) ]]
fixture=$(realpath "$(dirname "$0")/direct_fixture.py")
exec 8<&0
exec unshare --user --map-root-user --mount --net --ipc --uts \
    --propagation private /bin/bash -se -- "$fixture" <<'SANDBOX'
set -euo pipefail
mount -t tmpfs -o size=384m,nosuid,nodev,mode=0755 tmpfs root
mkdir root/workspace root/proc root/tmp root/dev root/worker
mount -t tmpfs -o size=16m,nosuid,nodev,noexec,mode=0700 tmpfs root/worker
mount -t tmpfs -o size=16m,nosuid,nodev,noexec,mode=0700 tmpfs root/tmp
touch root/dev/null
mount --bind /dev/null root/dev/null

mount --bind workspace root/workspace
mount -o remount,bind,nosuid,nodev,noexec root/workspace
cp -L --parents /bin/bash /usr/bin/setpriv /lib64/ld-linux-x86-64.so.2 \
    /lib/x86_64-linux-gnu/{libc.so.6,libtinfo.so.6,libcap-ng.so.0} root/
install -m 500 "$HOME/.local/bin/codex" root/bin/codex
install -m 500 /usr/bin/unlink root/bin/unlink
ln -s bash root/bin/sh
cat >root/bin/fixture-provider <<'PROVIDER'
#!/bin/bash
set -eu
input=/worker/registration.json
if [[ ! -f "$input" ]]; then input=/worker/handshake.json; fi
IFS= read -r record < "$input"
/bin/unlink "$input"
printf '%s\n' "$record"
PROVIDER
chmod 500 root/bin/fixture-provider
echo '3188814c35471432d4123203e0eb38e5bddc60226e3d7ddf0e59e649ea140022  root/bin/codex' | sha256sum -c -
mount -o remount,bind,ro,nosuid,nodev root
ip link set lo up
[[ $(awk -F: 'NR>2 {gsub(/ /,"",$1);print $1}' /proc/net/dev) == lo ]]
echo 'PASS: loopback is the only network interface'
exec env -i PATH=/usr/sbin:/usr/bin:/bin python3 -I "$1" <&8 8<&-
SANDBOX
