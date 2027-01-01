#!/bin/bash
# Only the Steam content sign-in needs a private interactive terminal.
set -euo pipefail
umask 077
base="${SCRATCH:-/scratch/$USER}/dota-rl"
mkdir -p "$base/installer"
cd "$base/installer"
exec 8>install.lock
flock -n 8 || { echo 'Installation already running'; exit 1; }
if [[ ! -x DepotDownloader ]]; then
    curl -fLsS --retry 2 https://github.com/SteamRE/DepotDownloader/releases/download/DepotDownloader_3.4.0/DepotDownloader-linux-x64.zip -o dd.zip
    echo 'a999dec66b4850fc961bd50366696d23c2d0fad7b18790e6a5647b2f19097a53  dd.zip' | sha256sum -c -
    unzip -oq dd.zip
    chmod u+x DepotDownloader
fi
export DOTNET_PROCESSOR_COUNT=1 DOTNET_BUNDLE_EXTRACT_BASE_DIR="$PWD/dotnet"
if [[ ! -s ../sdk/linux64/steamclient.so ]]; then
    ./DepotDownloader -app 1007 -os linux -dir ../sdk -max-downloads 2
fi
if [[ "${1:-}" = --runtime ]]; then
    ./DepotDownloader -app 570 -depot 373306 -os linux -dir ../dota2 -max-downloads 3
    chmod u+x ../dota2/game/bin/linuxsteamrt64/dota2
    exit
fi
[[ -t 0 && -t 1 ]] || { echo 'Run bash ./install.sh in your own interactive Rorqual terminal'; exit 2; }
echo "Download Linux Dota 2 to $base/dota2 using your own Steam account with Dota 2. Verify the login request on your phone. Keep the QR private."
./DepotDownloader -app 570 -os linux -dir ../dota2 -max-downloads 4 -qr
chmod u+x ../dota2/game/bin/linuxsteamrt64/dota2
for f in dota/gameinfo.gi dota/pak01_dir.vpk core/pak01_dir.vpk dota/bin/linuxsteamrt64/libserver.so; do
    [[ -s ../dota2/game/$f ]] || { echo "Missing game/$f"; exit 1; }
done
echo "Game content present. Run ./submit pilot for the 1/2/3-core benchmark."
