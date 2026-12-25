#!/bin/bash
# snapshot-image.sh: make a Docker image of the tablet's system from a snapshot.
# Run on the Mac (arm64, Docker running):
#     ./snapshot-image.sh                      (newest snapshot)
#     ./snapshot-image.sh x2-11-YYYYMMDD-HHMM  (that one)
# Result: x2-tablet:YYYYMMDD-HHMM, also tagged x2-tablet:latest. Use:
#     docker run --rm -it -v "$PWD":/work -w /work x2-tablet
#
# The system files as they are on the tablet, for builds and for tests without
# a screen. Not the tablet's kernel or hardware, and systemd does not run.
# Left out before anything reaches Docker: homes, root's home, Wi-Fi, SSH and
# Bluetooth keys, fingerprints, Tailscale's state, password hashes, logs. Keep
# the image local all the same: never push it to a registry.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)/snapshots"
if [ $# -gt 0 ]; then
    NAME=$1
else
    NAME=$(cd "$DIR" && ls x2-11-*.tar.gz | sort | tail -1)
fi
NAME=$(basename "$NAME" .tar.gz)
TAR="$DIR/$NAME.tar.gz"
STAMP=${NAME#x2-11-}
BASE="x2-tablet-base:$STAMP"
IMAGE="x2-tablet:$STAMP"

die() { echo "STOP: $*" >&2; exit 1; }
[ -f "$TAR" ] || die "no $TAR"
docker info >/dev/null 2>&1 || die "Docker is not running"

W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT

echo "== 1. checksum of $NAME"
(cd "$DIR" && shasum -a 256 -c "$NAME.sha256") || die "checksum"

echo "== 2. import, without the private parts"
# "^" ties a pattern to the start of the path; "?*" keeps the directory itself.
cat > "$W/exclude" <<'EOF'
^./home/?*
^./root/?*
^./etc/shadow*
^./etc/gshadow*
^./etc/machine-id*
^./etc/ssh/ssh_host_*
^./etc/NetworkManager/system-connections/?*
^./etc/credstore/?*
^./etc/credstore.encrypted/?*
^./etc/ssl/private/?*
^./etc/sudoers.d/99-x2-setup*
^./var/lib/NetworkManager/?*
^./var/lib/bluetooth/?*
^./var/lib/fprint/?*
^./var/lib/tailscale/?*
^./var/lib/systemd/?*
^./var/lib/chrony/?*
^./var/lib/private/?*
^./var/lib/upower/?*
^./var/lib/udisks2/?*
^./var/log/?*
^./var/cache/tailscale/?*
^./var/cache/private/?*
^./var/mail/?*
EOF
bsdtar -cf - -X "$W/exclude" "@$TAR" | docker import --platform linux/arm64 \
    -c 'ENV PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin' \
    -m "tablet snapshot $STAMP, no homes, no secrets" - "$BASE" >/dev/null

echo "== 3. locked accounts, empty homes, the directories a snapshot leaves out"
docker build -q -t "$IMAGE" -t x2-tablet:latest - <<EOF
FROM $BASE
RUN awk -F: '{print \$1":!:20000:0:99999:7:::"}' /etc/passwd > /etc/shadow \\
 && chgrp shadow /etc/shadow && chmod 640 /etc/shadow \\
 && awk -F: '\$6 ~ "^/home/" {print \$3, \$4, \$6}' /etc/passwd | while read u g h; do install -d -m 700 -o "\$u" -g "\$g" "\$h"; done \\
 && mkdir -p /run /tmp /var/tmp /var/cache/apk && chmod 1777 /tmp /var/tmp
CMD ["/bin/bash"]
EOF
docker rmi "$BASE" >/dev/null

echo "== 4. check"
sed -n '/^## all packages/,$p' "$DIR/$NAME.info.txt" | sed '1d;/^$/d' | LC_ALL=C sort > "$W/want"
docker run --rm "$IMAGE" sh -c 'apk info -v 2>/dev/null' | LC_ALL=C sort > "$W/got"
[ -s "$W/want" ] && diff "$W/want" "$W/got" || die "packages differ from the tablet's list"
left=$(docker run --rm "$IMAGE" sh -c '
    find /home/*/ /root /etc/NetworkManager/system-connections /etc/credstore* /etc/ssl/private \
        /var/log /var/lib/bluetooth /var/lib/fprint /var/lib/tailscale /var/lib/NetworkManager \
        /var/lib/systemd -mindepth 1
    find / -xdev \( -name "*.nmconnection*" -o -name "ssh_host_*" -o -name passcode -o -name 99-x2-setup \)
    awk -F: "\$2 != \"!\" { print \"password hash:\", \$1 }" /etc/shadow')
[ -z "$left" ] || { docker rmi "$IMAGE" x2-tablet:latest >/dev/null; die "private files in the image, removed again: $left"; }

echo
echo "Image:    $IMAGE (also x2-tablet:latest), $(wc -l < "$W/got" | tr -d ' ') packages as on the tablet"
