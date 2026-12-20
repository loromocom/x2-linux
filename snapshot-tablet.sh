#!/bin/sh
# snapshot-tablet.sh: copy the tablet's files to this Mac as one dated archive.
# Run on the Mac, with the tablet on, unlocked and on the network:
#     ./snapshot-tablet.sh agent@address      (or X2_TABLET=agent@address)
# It needs passwordless sudo on the tablet (the setup rule) to read every file.
#
# The archive holds everything on the internal install (system, /boot, home),
# NOT encrypted: Wi-Fi password, SSH host keys, the touch passcode and any
# saved logins are readable in it. Keep it on this Mac, out of cloud sync.
# It is a copy of files, not a disk image: restoring means a fresh install of
# the same release and then unpacking this over it (see PLAN.md).
set -eu

HOST="${1:-${X2_TABLET:?usage: snapshot-tablet.sh agent@address}}"
KEY="$HOME/.ssh/x2"
DIR="$(cd "$(dirname "$0")" && pwd)/snapshots"
NAME="x2-11-$(date +%Y%m%d-%H%M)"
OUT="$DIR/$NAME.tar.gz"

ssh_tablet() { ssh -i "$KEY" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=15 "$HOST" "$@"; }

umask 077
mkdir -p "$DIR"

echo "== 1. facts about the install (partitions, release, packages)"
ssh_tablet 'echo "# taken: $(date -u +%FT%TZ)"; echo "# host: $(hostname)"; echo; echo "## os-release"; cat /etc/os-release; echo; echo "## kernel"; uname -a; echo; echo "## lsblk"; lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT; echo; echo "## blkid"; sudo -n blkid; echo; echo "## fstab"; cat /etc/fstab; echo; echo "## crypttab"; cat /etc/crypttab 2>/dev/null; echo; echo "## apk world"; cat /etc/apk/world; echo; echo "## all packages"; apk info -v | sort' > "$DIR/$NAME.info.txt"

echo "== 2. archive (a few minutes)"
# Pseudo filesystems, temporary files and download caches are left out.
# tar ends with status 1 when a file changed while it was being read (the
# system journal usually does): the archive is complete, so only a status
# above 1 counts as a failure.
ssh_tablet 'sudo -n bash -c "set -o pipefail; { tar -C / -czf - \
  --exclude=./proc --exclude=./sys --exclude=./dev --exclude=./run --exclude=./tmp \
  --exclude=./var/cache/apk --exclude=./var/tmp --exclude=./home/*/.cache \
  --exclude=./lost+found --exclude=./swapfile . ; rc=\$?; [ \$rc -le 1 ] || exit \$rc; } | tee >(sha256sum | cut -d\" \" -f1 > /run/x2-snapshot.sha256)"' > "$OUT"

echo "== 3. check the copy"
sent=$(ssh_tablet 'sleep 1; cat /run/x2-snapshot.sha256; sudo -n rm -f /run/x2-snapshot.sha256')
got=$(shasum -a 256 "$OUT" | cut -d' ' -f1)
if [ "$sent" != "$got" ]; then
    echo "CHECKSUM MISMATCH: tablet sent $sent, Mac received $got" >&2
    exit 1
fi
gzip -t "$OUT"
files=$(tar -tzf "$OUT" | wc -l | tr -d ' ')
echo "$got  $NAME.tar.gz" > "$DIR/$NAME.sha256"

echo
echo "Snapshot: $OUT"
echo "Size:     $(du -h "$OUT" | cut -f1), $files entries"
echo "SHA-256:  $got (matches what the tablet sent)"
