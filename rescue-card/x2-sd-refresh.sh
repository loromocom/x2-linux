#!/bin/bash
# x2-sd-refresh.sh: refresh the rescue copy on the SD card from a snapshot.
# Staging copy, run as root on the tablet, one stage at a time:
#   prepare  checks; the card's file systems made again (LUKS header kept,
#            same labels and UUIDs); mounted at /run/x2sd with boot on it
#   (the Mac then streams the snapshot into /run/x2sd and compares it)
#   finish   directories the snapshot leaves out; card-only edits; kernel
#            image built for the card and written to mmcblk2p1, read back
#   close    unmount and lock the card
# The card's LUKS mapping must be open already (x2sd_luks): the owner unlocks
# it (file manager, or "sudo cryptsetup open /dev/mmcblk2p3 x2sd_luks").
# Between prepare and finish, from the Mac (as on 20 Dec):
#   cat snapshots/<name>.tar.gz | ssh … 'sudo -n bash -c "set -o pipefail; tee >(sha256sum | cut -d\" \" -f1 > /run/x2sd-recv.sha256) | tar -xzpf - --numeric-owner -C /run/x2sd"'
#   (compare /run/x2sd-recv.sha256 with the archive's SHA-256), then drop the
#   page cache and read the card back against the archive:
#   ssh … 'sudo -n sh -c "sync; echo 3 > /proc/sys/vm/drop_caches"'
#   cat snapshots/<name>.tar.gz | ssh … 'sudo -n tar -dzf - --numeric-owner -C /run/x2sd'
set -euo pipefail
C=/run/x2sd
MAP=x2sd_luks
DEV=/dev/mmcblk2
W=/run/x2sd-work

die() { echo "STOP: $*" >&2; exit 1; }

check() {
    [ "$(cat /sys/block/mmcblk2/device/type)" = SD ] || die "mmcblk2 is not the SD card"
    blkid ${DEV}p1 | grep -q 'PARTLABEL="x2sd_kernel"' || die "${DEV}p1 is not x2sd_kernel"
    blkid ${DEV}p2 | grep -q 'PARTLABEL="x2sd_boot"' || die "${DEV}p2 is not x2sd_boot"
    blkid ${DEV}p3 | grep -q 'LABEL="x2sd_luks"' || die "${DEV}p3 is not x2sd_luks"
    cryptsetup status $MAP | grep -q "device: *${DEV}p3" || die "$MAP is not open on ${DEV}p3"
    if awk '$2 == "/" || $2 == "/boot" { print $1 }' /proc/mounts | grep -q -e mmcblk2 -e $MAP; then
        die "the running system is on the card"
    fi
}

card_mounts() {   # mount points of the card's file systems, deepest first
    awk -v a=/dev/mapper/$MAP -v b=${DEV}p '$1 == a || index($1, b) == 1 { print $2 }' /proc/mounts | sort -r
}

case "${1:-}" in
prepare)
    check
    for m in $(card_mounts); do umount "$m"; done
    [ -z "$(card_mounts)" ] || die "still mounted: $(card_mounts)"
    ruuid=$(blkid -s UUID -o value /dev/mapper/$MAP)
    buuid=$(blkid -s UUID -o value ${DEV}p2)
    mkfs.ext4 -F -q -L x2sd_root -U "$ruuid" /dev/mapper/$MAP
    mkfs.ext2 -F -q -L x2sd_boot -U "$buuid" ${DEV}p2
    mkdir -p $C
    mount /dev/mapper/$MAP $C
    mkdir $C/boot
    mount ${DEV}p2 $C/boot
    blkid /dev/mapper/$MAP ${DEV}p2
    df -h $C $C/boot
    ;;
finish)
    check
    snap=${2:?snapshot name}
    grep -q " $C " /proc/mounts && grep -q " $C/boot " /proc/mounts || die "card not mounted at $C"
    cd $C
    [ -x boot/vmlinuz ] || [ -f boot/vmlinuz ] || die "no boot/vmlinuz: snapshot not unpacked?"
    # Left out of the snapshot: made with the running system's modes and owners.
    for d in proc sys dev run tmp var/tmp var/cache/apk; do
        mkdir -p $d
        chmod "$(stat -c %a /$d)" $d
        chown "$(stat -c %u:%g /$d)" $d
    done
    install -d -m 700 -o "$(id -u user)" -g "$(id -g user)" home/user/.cache
    # Card-only: its own disk IDs; hibernation off (no swap file on the card).
    luks=$(blkid -s UUID -o value ${DEV}p3)
    boot=$(blkid -s UUID -o value ${DEV}p2)
    iboot=$(awk '$2 == "/boot" { sub(/^UUID=/, "", $1); print $1 }' etc/fstab)
    iluks=$(awk '$1 == "root" { sub(/^UUID=/, "", $2); print $2 }' etc/crypttab)
    [ -n "$iboot" ] && [ -n "$iluks" ] || die "internal IDs not found in fstab/crypttab"
    cp -p etc/fstab etc/fstab.x2-internal
    cp -p etc/crypttab etc/crypttab.x2-internal
    sed -i "s/UUID=$iboot /UUID=$boot /" etc/fstab
    sed -i '/^\/swapfile /d; /^# Swap file for hibernation/d' etc/fstab
    sed -i "s/UUID=$iluks/UUID=$luks/" etc/crypttab
    grep -q "^UUID=$boot /boot " etc/fstab || die "fstab edit failed"
    grep -q "UUID=$luks" etc/crypttab || die "crypttab edit failed"
    if [ -e etc/kernel-cmdline.d/90-x2-resume.conf ]; then
        mv etc/kernel-cmdline.d/90-x2-resume.conf etc/kernel-cmdline-90-x2-resume.conf.x2-internal
    fi
    if [ -e etc/x2-auto-hibernate ]; then mv etc/x2-auto-hibernate etc/x2-auto-hibernate.off; fi
    cat > etc/x2-rescue-card <<EOF
This is the rescue copy on the SD card, unpacked from snapshot $snap on $(date -u '+%d %b %Y').
fstab, crypttab and the kernel image carry the card's own disk IDs; the internal ones are in /etc/fstab.x2-internal and /etc/crypttab.x2-internal.
Hibernation is off on the card (the snapshot has no swap file): no /swapfile line in fstab, no resume= in the kernel image (the internal setting is kept in /etc/kernel-cmdline-90-x2-resume.conf.x2-internal), and /etc/x2-auto-hibernate is renamed .off.
EOF
    # Kernel image, as boot-deploy builds it, with the card's command line.
    rm -rf $W; mkdir -p $W/dtb
    cp boot/*.dtb $W/dtb/
    base=$(generate-kernel-cmdline 2>/dev/null | tr ' ' '\n' | grep -v -E '^resume(_offset)?=' | grep -v '^$' | tr '\n' ' ')
    cmdline="${base}pmos_boot_uuid=$boot pmos_root_uuid=$luks pmos_rootfsopts=defaults"
    echo "dtbs: $(ls $W/dtb | wc -l); command line: $cmdline"
    depthchargectl build --root none --board qc7180 --kernel boot/vmlinuz \
        --kernel-cmdline "$cmdline" --initramfs boot/initramfs --fdtdir $W/dtb \
        --compress lzma --output $W/vmlinuz.kpart
    got=$(vbutil_kernel --verify $W/vmlinuz.kpart | sed -n '/^Config:/{n;p}')
    [ "$got" = "kern_guid=%U $cmdline" ] || die "image command line is: $got"
    size=$(stat -c %s $W/vmlinuz.kpart)
    [ "$size" -lt $((128 * 1024 * 1024)) ] || die "image too big: $size"
    echo "image $size bytes (internal: $(stat -c %s /boot/vmlinuz.kpart))"
    check
    blkid ${DEV}p1 | grep -q 'PARTLABEL="x2sd_kernel"' || die "p1 label"
    dd if=$W/vmlinuz.kpart of=${DEV}p1 bs=1M conv=fsync 2>&1 | tail -1
    sync; echo 3 > /proc/sys/vm/drop_caches
    head -c "$size" ${DEV}p1 | cmp - $W/vmlinuz.kpart && echo "kernel partition reads back equal"
    cp $W/vmlinuz.kpart boot/vmlinuz.kpart
    vbutil_kernel --verify ${DEV}p1 | sed -n '/^Config:/,$p'
    cgpt show -i 1 $DEV | tail -1
    rm -rf $W
    sync
    df -h $C $C/boot
    ;;
close)
    sync
    for m in $(card_mounts); do umount "$m"; done
    [ -z "$(card_mounts)" ] || die "still mounted: $(card_mounts)"
    cryptsetup close $MAP
    rmdir $C 2>/dev/null || true
    lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,MOUNTPOINT $DEV
    ;;
*) echo "usage: $0 prepare | finish <snapshot name> | close" >&2; exit 2 ;;
esac
