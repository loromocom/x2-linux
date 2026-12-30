#!/bin/sh
# take.sh: the pictures of the desktop in this folder, taken anew. Run on the
# other machine (macOS: sips makes the JPEGs), not on the tablet:
#   X2_HOST=agent@<tablet> sh screenshots/take.sh         all pictures, about 3 minutes
#   sh screenshots/take.sh check                          are they out of date? (exit 1: yes)
# X2_SSH replaces the ssh command ("ssh -i ~/.ssh/x2").
#
# The pictures show what is installed on the tablet, so install a change first.
# They are taken in a hidden test desktop of the agent account (desk.sh), with
# made-up files and a fixed clock: nothing personal is in them, the owner's
# screen is not touched. Most pictures come out the same to the byte when nothing
# changed ("programs" shows the free disk space, "software" other programs each day). Needs passwordless sudo for agent, to read the desktop
# configuration of the owner's account.
#
# "check" compares a checksum of the files that make the look (list below) with
# the one noted at the last run (taken-from.sha1).
set -e
cd "$(dirname "$0")/.."
sum() {
    git ls-files -co --exclude-standard look panel settings squeekboard labwc appmenu setup-lxqt.sh \
        battery/x2_battery.py battery/x2_battery_chart.py battery/example.log 'quick/*.[ch]' quick/stand-in.py screenshots/desk.sh screenshots/ptr.py | grep -v test | LC_ALL=C sort | tr '\n' '\0' | xargs -0 cat | shasum | cut -d' ' -f1
}
if [ "$1" = check ]; then
    if [ "$(sum)" = "$(cat screenshots/taken-from.sha1 2>/dev/null)" ]; then
        echo "screenshots: up to date"; exit 0
    fi
    echo "screenshots: the look's files changed since they were taken; run screenshots/take.sh"; exit 1
fi
: "${X2_HOST:?set X2_HOST=agent@<tablet>}"
ssh=${X2_SSH:-ssh -i $HOME/.ssh/x2}
new=$(mktemp -d); trap 'rm -rf "$new"' EXIT
$ssh "$X2_HOST" 'mkdir -p x2-setup/screenshots && cat > x2-setup/screenshots/desk.sh' < screenshots/desk.sh
$ssh "$X2_HOST" 'cat > x2-setup/screenshots/ptr.py' < screenshots/ptr.py
$ssh "$X2_HOST" 'cat > x2-setup/screenshots/example.log' < battery/example.log
$ssh "$X2_HOST" 'cat > x2-setup/screenshots/stand-in.py' < quick/stand-in.py
$ssh "$X2_HOST" 'sh x2-setup/screenshots/desk.sh dark && sh x2-setup/screenshots/desk.sh light'
$ssh "$X2_HOST" 'cd x2-setup/screenshots/shots && tar cf - *.png' | tar xf - -C "$new"
[ "$(ls "$new"/*.png | wc -l)" -eq 32 ] || { echo "not all 32 pictures came; nothing replaced"; exit 1; }
for f in "$new"/*.png; do
    sips -s format jpeg -s formatOptions 85 "$f" --out "screenshots/$(basename "$f" .png).jpg" >/dev/null
done
sum > screenshots/taken-from.sha1
git status --short screenshots
echo "Look at every changed picture before committing: the repository is public."
