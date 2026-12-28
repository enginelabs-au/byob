#!/bin/sh
# Run as root in a disposable Fedora container on a standard hosted runner.
set -eu
version=$(awk '$2 ~ /^byob-linux-.*\.rpm$/ {print $2}' verification/SHA256SUMS.txt | sed 's/^byob-linux-//;s/\.rpm$//')
file="byob-linux-$version.rpm"
curl -fsSL --proto '=https' --proto-redir '=https' --retry 2 \
  "https://github.com/enginelabs-au/byob/releases/download/v$version/$file" -o "/tmp/$file"
awk -v file="$file" '$2 == file {print $1, " /tmp/" file}' verification/SHA256SUMS.txt | sha256sum -c -
rpmkeys --import verification/byob-public.asc
rpmkeys -Kv "/tmp/$file"
dnf install -q -y --setopt=install_weak_deps=False "/tmp/$file" \
  xorg-x11-server-Xvfb xorg-x11-xauth dbus-daemon shadow-utils util-linux
rpm -V byob-digital
useradd -m desktop
runuser -u desktop -- dbus-run-session -- xvfb-run -a python3 -u -c '
from pathlib import Path
import sys
sys.path.insert(0, "tests")
from desktop import first_chat
first_chat(Path("/usr/lib/byob-digital/byob-linux.sh"), Path.home()/".local/share/byob-digital")
'
dnf remove -q -y byob-digital
test ! -e /usr/lib/byob-digital/byob-linux.sh
echo "Fedora desktop check passed"
