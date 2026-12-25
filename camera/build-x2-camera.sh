#!/bin/sh
# Builds the camera modules for the running kernel and installs them into
# /lib/modules/<release>/updates/x2-camera, with the loader (x2-camera) and its
# service. See README.md beside this file. The kernel package and the boot image
# stay as they are.
#
# To be run again after every kernel update. It fetches the kernel's source
# (about 150 MB, kernel.org, checked against the published sha256) and the
# package's settings (Nura's pmaports).
#
# Check before anything is installed: the kernel's own camera driver, built
# here without the patches, must have the same code and data as the one in the
# package. That shows that settings and compiler fit. A module that does not fit
# can take the system down (this kernel checks indirect calls, kCFI).
#
# Usage: build-x2-camera.sh            (run as the normal user; uses sudo)
#   X2CAM_KEEP_BUILD_DEPS=1  leave the build packages installed
#   X2CAM_NO_INSTALL=1       build only; the modules stay in the work folder, out/
#   X2CAM_ANY_COMPILER=1     go on although the check failed (for a compiler that
#                            is newer than the one that built the kernel)
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${XDG_CACHE_HOME:-$HOME/.cache}/x2-camera
SUDO=${SUDO-sudo}
REL=${X2CAM_RELEASE:-$(uname -r)}
PKG=device/community/linux-postmarketos-qcom-sc7180
PMAPORTS=https://gitlab.nura.eco/nura/pmaports.git
. /etc/os-release
BRANCH=${X2CAM_BRANCH:-$VERSION_ID}
VER=${REL%%-*}
CAMSS=drivers/media/platform/qcom/camss
SHIPPED=/lib/modules/$REL/kernel/$CAMSS/qcom-camss.ko.zst
[ -e "$SHIPPED" ] || { echo "$SHIPPED is missing: is the running kernel the installed one? Restart first." >&2; exit 1; }

[ "${X2CAM_KEEP_BUILD_DEPS:-0}" = 1 ] || trap '$SUDO apk del -q .x2-camera-build' EXIT
$SUDO apk add -q -t .x2-camera-build clang lld llvm make bison flex perl python3 \
    openssl-dev openssl elfutils-dev linux-headers musl-dev gcc pahole xz zstd \
    findutils bash diffutils patch git curl

mkdir -p "$WORK"
cd "$WORK"
TAR=linux-$VER.tar.xz
SITE=https://cdn.kernel.org/pub/linux/kernel/v${VER%%.*}.x
[ -f "$TAR" ] || { rm -f linux-*.tar.xz; curl -fsSL -o "$TAR.part" "$SITE/$TAR"; mv "$TAR.part" "$TAR"; }
curl -fsSL "$SITE/sha256sums.asc" | grep "  $TAR\$" | sha256sum -c - || { rm -f "$TAR"; exit 1; }

rm -rf pmaports
GIT_TERMINAL_PROMPT=0 git clone -q --depth 1 --filter=blob:none --no-checkout -b "$BRANCH" "$PMAPORTS" pmaports
git -C pmaports sparse-checkout set --no-cone "/$PKG/"
git -C pmaports checkout -q

echo "unpacking and preparing $VER (a few minutes)"
K=$WORK/linux-$VER
rm -rf "$K" out mod
tar xf "$TAR"
for p in pmaports/$PKG/*.patch; do [ -e "$p" ] && patch -s -d "$K" -p1 <"$p"; done
cp pmaports/$PKG/config-postmarketos-qcom-sc7180.aarch64 "$K/.config"
mk() { make -s -C "$K" -j"$(nproc)" ARCH=arm64 LLVM=1 KBUILD_MODPOST_WARN=1 "$@" >>"$WORK/build.log" 2>&1 || { grep -E 'error|Error' "$WORK/build.log" | head -20; exit 1; }; }
: >build.log
mk olddefconfig
# A suffix in the release name (another build of the package) must be in ours too.
[ "$REL" = "$VER" ] || "$K/scripts/config" --file "$K/.config" --set-str LOCALVERSION "${REL#"$VER"}"
mk modules_prepare
[ "$(cat "$K/include/config/kernel.release")" = "$REL" ] || { echo "the source calls itself $(cat "$K/include/config/kernel.release"), not $REL" >&2; exit 1; }

echo "check: the unpatched driver against the one in the package"
mk M=$CAMSS modules
zstd -dqf "$SHIPPED" -o shipped.ko
same=1
for s in .text .data .rodata; do
    llvm-objcopy -O binary --only-section=$s shipped.ko a.bin
    llvm-objcopy -O binary --only-section=$s "$K/$CAMSS/qcom-camss.ko" b.bin
    cmp -s a.bin b.bin || { same=0; echo "  $s differs"; }
done
rm -f a.bin b.bin shipped.ko
if [ $same = 1 ]; then echo "  the same"
elif [ "${X2CAM_ANY_COMPILER:-0}" != 1 ]; then
    echo "not the same as the package's: not going on (compiler here: $(clang --version | head -1); kernel: $(cat /proc/version))" >&2
    exit 1
fi

echo "building the camera modules"
for p in "$HERE"/patches/*.patch; do patch -s -d "$K" -p1 <"$p"; done
mkdir mod out
cp "$HERE/Kbuild" "$HERE/x2-camera-dt.c" "$K/drivers/media/i2c/ov5675.c" "$K/drivers/media/i2c/ov8856.c" mod/
clang -E -P -nostdinc -undef -D__DTS__ -x assembler-with-cpp -I"$K/include" \
    -I"$K/scripts/dtc/include-prefixes" "$HERE/x2-camera-dt.dts" -o mod/nodes.dts
"$K/scripts/dtc/dtc" -q -I dts -O dtb -o mod/nodes.dtb mod/nodes.dts
{
    echo 'static const unsigned char x2_camera_dtb[] __aligned(8) = {'
    od -An -v -tx1 mod/nodes.dtb | sed 's/ \([0-9a-f][0-9a-f]\)/0x\1,/g'
    echo '};'
} >mod/x2-camera-dtb.h
mk M="$WORK/mod" modules
mk M=$CAMSS modules
for m in mod/x2-camera-dt.ko mod/ov5675.ko mod/ov8856.ko "$K/$CAMSS/qcom-camss.ko"; do
    llvm-objcopy --strip-debug "$m" "out/$(basename "$m")"
done
cp /proc/version out/built-for
ls -l out
rm -rf "$K" mod pmaports
if [ "${X2CAM_NO_INSTALL:-0}" = 1 ]; then echo "built, not installed: $WORK/out"; exit 0; fi

D=/lib/modules/$REL/updates/x2-camera
$SUDO rm -rf "$D"
$SUDO install -d "$D"
$SUDO install -m644 out/* "$D/"
$SUDO depmod "$REL"
$SUDO install -m755 "$HERE/x2-camera" /usr/local/sbin/x2-camera
$SUDO install -m644 "$HERE/x2-camera.conf" /etc/modprobe.d/x2-camera.conf
$SUDO install -m644 "$HERE/x2-camera.service" /etc/systemd/system/x2-camera.service
$SUDO systemctl daemon-reload
$SUDO systemctl enable x2-camera
echo "installed; the cameras are there from the next start on"
