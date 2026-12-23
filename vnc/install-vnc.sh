#!/bin/sh
# install-vnc.sh: screen sharing (x2-vnc). Run on the tablet as the
# normal user; setup-lxqt.sh (step 8l) calls it. Safe to run again.
# It installs; "x2-vnc on" switches it on, now and at every login.
# Off switch:  x2-vnc off
# Remove:      rm ~/.config/systemd/user/x2-vnc.service
#              sudo rm /usr/local/bin/x2-vnc /etc/nftables.d/60_x2_vnc.nft
#              sudo rm /usr/local/sbin/x2-vnc-networks /etc/x2-vnc-networks
#              sudo rm /etc/NetworkManager/dispatcher.d/50-x2-vnc \
#                  /etc/NetworkManager/dispatcher.d/pre-*.d/50-x2-vnc
#              sudo apk del wayvnc; rm -r ~/.config/x2-vnc
#              rm ~/.local/share/applications/x2-vnc.desktop
#              (the firewall rule goes at the next restart)
set -eu
here=$(dirname "$0")

sudo apk add wayvnc
sudo install -m755 "$here/x2-vnc" /usr/local/bin/x2-vnc
sudo install -m755 "$here/x2-vnc-networks" /usr/local/sbin/x2-vnc-networks

# The firewall drops what no rule accepts. Loaded by itself, not with a reload
# of nftables: that starts with "flush ruleset" and takes Tailscale's own
# rules away too. The rules of an earlier version (they carry "x2: VNC" as
# their comment) go in the same step as the new ones come.
rule=/etc/nftables.d/60_x2_vnc.nft
if ! cmp -s "$here/60_x2_vnc.nft" "$rule"; then
    step=$(mktemp)
    sudo nft -a list chain inet filter input |
        sed -n 's/.*comment "x2: VNC.* # handle \([0-9]*\)$/delete rule inet filter input handle \1/p' > "$step"
    cat "$here/60_x2_vnc.nft" >> "$step"
    sudo nft -c -f "$step"
    sudo install -m644 "$here/60_x2_vnc.nft" "$rule"
    sudo nft -f "$step"
    rm -f "$step"
fi
# Which networks: x2-vnc-networks, called by NetworkManager as they come and go.
d=/etc/NetworkManager/dispatcher.d
sudo install -m755 -o root -g root "$here/50-x2-vnc" $d/50-x2-vnc
sudo ln -sf ../50-x2-vnc $d/pre-up.d/50-x2-vnc
sudo ln -sf ../50-x2-vnc $d/pre-down.d/50-x2-vnc
sudo /usr/local/sbin/x2-vnc-networks sync
# --- end of the system part

mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/x2-vnc.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Share screen (VNC)
Comment=Switch on or off: see and control this tablet from another computer
Exec=qterminal -e "/usr/local/bin/x2-vnc toggle"
Icon=krfb
Categories=Network;RemoteAccess;
EOF
# Started by the desktop session (x2-graphical-session.target, look/install-look.sh).
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/x2-vnc.service" <<'EOF'
[Unit]
Description=Screen sharing over VNC (x2-vnc)
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=/usr/local/bin/x2-vnc serve
Restart=on-failure
RestartSec=5

[Install]
WantedBy=graphical-session.target
EOF
systemctl --user daemon-reload || true
echo "Installed. Switch it on with: x2-vnc on"
echo "It works over Tailscale; for this Wi-Fi too: \"Share on this network\" in Tablet settings, tab Setup."
