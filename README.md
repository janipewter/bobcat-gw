<h1 align="center">📡 bobcat-gw</h1>

<p align="center"><b>Turn a retired Bobcat 300 G285 Helium miner into a general-purpose LoRaWAN gateway, with a web UI.</b></p>

<p align="center">
  <img alt="Hardware: Bobcat 300 G285" src="https://img.shields.io/badge/Hardware-Bobcat%20300%20G285-1f6feb?labelColor=555">
  <img alt="SoC: RK3566 and SX1302" src="https://img.shields.io/badge/SoC-RK3566%20%7C%20SX1302-1f6feb?labelColor=555">
  <img alt="OS: Armbian" src="https://img.shields.io/badge/OS-Armbian-f1592a?logo=linux&logoColor=white&labelColor=555">
  <img alt="Python: standard library only" src="https://img.shields.io/badge/Python-stdlib%20only-3776ab?logo=python&logoColor=white&labelColor=555">
  <br>
  <img alt="LoRaWAN: The Things Stack" src="https://img.shields.io/badge/LoRaWAN-The%20Things%20Stack-0d83d0?labelColor=555">
  <img alt="LoRaWAN: ChirpStack" src="https://img.shields.io/badge/LoRaWAN-ChirpStack-0d83d0?labelColor=555">
  <img alt="Backends: Basics Station, packet forwarder, MQTT" src="https://img.shields.io/badge/Backends-Basics%20Station%20%7C%20Packet%20Forwarder%20%7C%20MQTT-2ea44f?labelColor=555">
  <img alt="Remote access: Tailscale" src="https://img.shields.io/badge/Remote%20access-Tailscale-242424?logo=tailscale&logoColor=white&labelColor=555">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-yellow?labelColor=555"></a>
</p>

> [!WARNING]
> **This project is ✨entirely vibes✨.** The code, the installer and this README were written by an AI coding assistant, directed and tested by a human on three Bobcat 300 G285 miners, where it runs without problems. It has not been reviewed line by line, and it has not been tested on other boards or setups. Use it at your own risk, and read `install.sh` before running it as root.

> [!NOTE]
> bobcat-gw is inspired by **[AdvdLaar/Bobcat300-TTN](https://github.com/AdvdLaar/Bobcat300-TTN)**, which first turned the Bobcat 300 into a The Things Network gateway with the Semtech UDP packet forwarder. bobcat-gw uses its G285 concentrator reset sequence, can import its settings, and builds on its approach of running everything from the microSD card.

## Features

- **A full 8-channel LoRaWAN gateway**, not a single-channel one. The Bobcat's SX1302 concentrator listens on 8 LoRa channels at once, each decoding every spreading factor (SF7–SF12) at the same time, plus a 250/500 kHz LoRa channel and an FSK channel. That covers the whole EU868 channel plan; on US915 and AU915 it covers one sub-band (8 of the 64 uplink channels), chosen on the LNS tab.
- **Three ways to reach your network server**
  - LoRa Basics Station (recommended): LNS or CUPS over TLS, with API key/token or client certificate authentication
  - Semtech UDP packet forwarder: unencrypted and unauthenticated, but supported almost everywhere
  - MQTT, through the ChirpStack MQTT Forwarder
- **Works with any network server** that speaks one of those: The Things Network / The Things Stack, ChirpStack, and others. The web UI has presets for TTN (eu1, nam1, au1) and ChirpStack.
- **Monitor only mode**: receive and show packets (device address, frame counter, RSSI, SNR) without forwarding anything, to check the antenna and coverage before registering the gateway.
- **Web UI** with live statistics:
  - LNS connection state and region
  - uplink and downlink counts since boot and in total, and how many devices the uplinks came from
  - a 24-hour packets-per-hour chart
  - recent packets with full ISO timestamps, RSSI and SNR
  - service logs, system health, time sync status, and the gateway's time zone
- **Password-protected**: one password for the web UI and root, and SSH stays off until you turn it on.
- **Ethernet or WiFi**: the built-in WiFi works, set up from the web UI, including hidden networks and WPA2/WPA3-Enterprise (802.1X: PEAP or TTLS). With both connected, Ethernet is used and WiFi takes over if it goes down.
- **Remote access** through Tailscale, set up from the web UI, optionally with HTTPS for the web UI (a real certificate at `https://<name>.<tailnet>.ts.net`, through Tailscale Serve).
- **Updates from GitHub**: the web UI tells you when a new release is out, and installs it with one click when you choose (or `bobcat-gw-update` over SSH), keeping your settings.
- **Boot protection**: the kernel, device tree and U-Boot packages are held, so `apt upgrade` can't replace them with versions that don't boot on the Bobcat.
- **Nothing on the eMMC is touched.** Everything runs from the microSD card; remove the card and the Bobcat boots its original Helium firmware.

## Requirements

- A **Bobcat 300 G285** and a **microSD card** of 8 GB or more.
- **Ethernet or WiFi** (2.4 GHz). For the first setup, Ethernet is easiest; the ready-made image can also join a WiFi network from the first boot. See [WiFi](#wifi).
- Only if you use the installer instead of the ready-made image: Armbian on the microSD card. Flash the G285 image from [sicXnull/Bobcat-Armbian](https://github.com/sicXnull/Bobcat-Armbian) and follow its "G285 – SD Card Boot" and "First Boot" steps.

## Ready-made image

The quickest way: flash a ready-made SD card image and boot straight into the gateway.

[![Flash with Etcher](https://balena.io/flash-with-etcher.png)](https://efp.balena.io/open-image-url?imageUrl=https://github.com/janipewter/bobcat-gw/releases/download/v0.2.0/bobcat-gw-0.2.0-g285.img.xz)

With [Balena Etcher](https://etcher.balena.io/) installed, the button opens it with the latest image (0.2.0) selected: pick your microSD card and flash. Then continue at step 2.

1. Download `bobcat-gw-<version>-g285.img.xz` from the [releases page](https://github.com/janipewter/bobcat-gw/releases) and flash it to a microSD card (8 GB or more) with [Balena Etcher](https://etcher.balena.io/) or `dd`. The `.sha256` file next to it lets you check the download.
2. Put the card in the Bobcat, connect Ethernet, and power it on. No Ethernet? Before you put the card in, open its boot partition on your computer and fill in `bobcat-gw/wifi.txt` with your WiFi network's name and password (open or WPA2/WPA3 Personal networks; see [WiFi](#wifi)).
3. Wait a few minutes while it sets itself up on first boot, then open **http://bobcat-285.local/** (or the IP address your router gave it) and sign in with the default password **bobcat**. You'll be asked to choose a new one straight away.

The image is the [Bobcat-Armbian](https://github.com/sicXnull/Bobcat-Armbian) G285 image with bobcat-gw added. On first boot it grows to fill the card and runs the installer below, unattended (log: `/var/log/bobcat-gw-install.log`). The web UI password is also root's password: changing one changes both. SSH is off until you turn it on with **Enable SSH** on the System tab (after the default password has been changed). To have SSH from the first boot, put your public key in `bobcat-gw/authorized_keys` on the card's boot partition before the first boot. The first boot works without internet; only the `.local` name and Tailscale need it.

To build the image yourself (Linux or WSL2, as root):

```bash
sudo tools/build-image.sh BobcatArmbian285.img.xz
```

This writes `build/bobcat-gw-<version>-g285.img.xz`. The build only changes files in the image; everything that needs the hardware runs on the gateway's first boot.

## Installation

To install on a Bobcat that already runs Bobcat-Armbian: on the gateway, as root (or with `sudo`):

```bash
curl -fsSL https://raw.githubusercontent.com/janipewter/bobcat-gw/main/install.sh | sudo bash
```

`wget -qO- <same URL> | sudo bash` works too. The script downloads the rest of the repository into `/tmp` and runs the installer from there. To pass options, add `-s --`:

```bash
curl -fsSL https://raw.githubusercontent.com/janipewter/bobcat-gw/main/install.sh | sudo bash -s -- --no-tailscale
```

Or clone the repository and run the installer from it:

```bash
git clone https://github.com/janipewter/bobcat-gw.git
cd bobcat-gw
sudo ./install.sh
```

The installer:

1. checks that the board is a G285 and has the concentrator's SPI device, `/dev/spidev1.0`;
2. holds and pins the `linux-image-*`, `linux-dtb-*`, `linux-u-boot-*` and `armbian-bsp-cli-*` packages (see [Boot protection](#boot-protection));
3. stops any old packet forwarder or Helium Docker containers that would compete for the concentrator;
4. installs the prebuilt Basics Station and packet forwarder from `prebuilt/aarch64/`, downloads the ChirpStack MQTT Forwarder, and installs Tailscale from its official repository;
5. installs the web UI, its services, and the `bobcat-gw-update` command;
6. installs the device tree that makes the built-in WiFi work (see [WiFi](#wifi)), or keeps the WiFi off where it can't;
7. keeps logs in RAM to spare the SD card (see [SD card wear](#sd-card-wear));
8. sets up chrony to keep the clock tightly synced (see [Time sync](#time-sync));
9. makes the gateway reachable as `http://<hostname>.local/` (avahi), if the package can be installed;
10. reads the gateway EUI from the concentrator, sets the password for the web UI and root, and prints the web UI address.

It takes a few minutes. On a first install without `--password` or `--default-password`, it asks for a password (8 characters or more) first. It then re-runs itself in the background, so a dropped SSH session can't interrupt it; the log is in `/var/log/bobcat-gw-install.log`. It is safe to run again: settings and the password are kept.

Options:

| Option | Effect |
|---|---|
| `--password <pw>` | Set the password without prompting (for the web UI and root, which share it) |
| `--default-password` | Use the default password `bobcat` (web UI and root); the web UI asks for a new one on first login |
| `--no-tailscale` | Don't install Tailscale |
| `--wifi-ssid <name>` | Save this WiFi network (open or WPA2/WPA3 Personal). The password is asked for, or taken from the `WIFI_PASSWORD` environment variable, so it never shows up in the process list. Enterprise WiFi is set up in the web UI. |
| `--wifi-hidden` | With `--wifi-ssid`: the network is hidden (doesn't broadcast its name) |
| `--build-on-device` | Compile the packet forwarder and Basics Station on the gateway instead of using the prebuilt binaries (very slow) |
| `--force` | Install on a board that isn't a G285 (also set `SPI_DEV=`) |

The one-line install downloads `janipewter/bobcat-gw` at `main`; set `BOBCAT_GW_REPO=you/your-fork` or `BOBCAT_GW_REF=<branch or tag>` (for example `curl ... | sudo BOBCAT_GW_REF=v0.1.0 bash`) to install something else.

**Coming from Bobcat300-TTN?** Its server address and region are imported. Its gateway EUI is not (see [Gateway EUI](#gateway-eui)), so register the gateway again with the new EUI.

## Using the web UI

Open `http://<gateway-ip>/` (or `http://<hostname>.local/`) and sign in.

| Tab | What it's for |
|---|---|
| **Dashboard** | Connection state, packet counters, the 24-hour chart, and recent packets |
| **LNS** | Connection method (or monitor only), preset, region, for US915/AU915 the sub-band, and the gateway's location. Keys and certificates can be pasted or loaded from a file. Saving restarts the backend with the new settings. |
| **Network** | The interfaces, WiFi (scan, connect, forget), and Tailscale (including **Tailscale HTTPS** for this web UI) |
| **System** | Health, the hostname, updates, boot protection status, time sync and time zone, service logs, restarting the services, rebooting, SSH on/off, and the password (for the web UI and root) |

### The Things Network

| Method | In the TTN console | In bobcat-gw |
|---|---|---|
| Basics Station (LNS), recommended | Create an API key with *Link as Gateway to a Gateway Server for traffic exchange*, plus *View gateway information* and *Edit basic gateway settings* if bobcat-gw should set the gateway's location. | URI `wss://eu1.cloud.thethings.network:8887`, auth *API key* |
| Basics Station (CUPS) | Create a CUPS API key with *View gateway information*, *Edit basic gateway settings* and *Retrieve secrets associated with a gateway*. Save the LNS API key in the gateway's settings too: TTN hands it to the gateway over CUPS. | URI `https://eu1.cloud.thethings.network:443`, auth *API key* |
| Semtech UDP | Register the gateway EUI. | Server `eu1.cloud.thethings.network`, ports 1700 |

Use the gateway EUI shown in the web UI, and the cluster (`eu1`, `nam1`, `au1`) you registered on. TTN doesn't accept gateways over MQTT; use MQTT with ChirpStack.

**Location:** with Basics Station, saving the LNS tab with a location also sets it on the TTN gateway through TTN's API, using the gateway's API key. The key needs *Edit basic gateway settings* for that (and *View gateway information*); the save message says whether it worked. Without that right, set the location in the TTN console: TTN only takes locations from status messages over authenticated connections, not from UDP gateways, and Basics Station has no way to send one. (With MQTT or UDP, the location does go into the status messages, which ChirpStack can use.) With Basics Station, the gateway reports its version to TTN as `bobcat-gw <version>`.

### ChirpStack over MQTT

Point the forwarder at your ChirpStack MQTT broker and set the topic prefix to the ChirpStack region ID (`eu868`, `us915_1`, ...). The gateway publishes to `<prefix>/gateway/<eui>/event/up` like any other ChirpStack gateway.

## Updating

The gateway checks GitHub for a newer release (the highest `vX.Y.Z` tag of this repository) a couple of minutes after it starts and then once a day. When there is one, the web UI's header shows **Update available**; nothing is installed until you choose to. On the System tab, **Update to vX.Y.Z** downloads it and runs its installer in the background, with the progress shown in a window. Settings, the password, the packet counters and the gateway EUI are kept. LoRa traffic stops for a minute or so while the services restart, and the page reloads when the update is done. There's no need to reflash the SD card.

Over SSH, the same thing:

```bash
bobcat-gw-update --check   # just check
bobcat-gw-update           # update to the newest release
```

The update's log is `/var/log/bobcat-gw-update.log`. After installing, the updater checks that the new version works: the web UI must answer and the LoRa backend that was running before must come back and stay up. If the installer fails or that check does, it reinstalls the previous version from `/opt/bobcat-gw-src` and says so, so the gateway carries on. The check is done by the version you update from, so it protects updates from 0.1.5 onwards. An update doesn't add Tailscale if it isn't installed already.

## Gateway EUI

The gateway EUI is the SX1302 chip's own EUI-64, for example `0016C001F1501019`. Semtech assigns it, so it is globally unique, and it is fixed to the hardware: it can't be changed in the web UI or the API, so a typo or a copied EUI can never clash with another gateway.

The Bobcat's Ethernet MAC is a locally administered address, so an EUI derived from it isn't guaranteed to be unique. bobcat-gw only falls back to it if the installer couldn't read the concentrator.

## WiFi

The Bobcat's built-in WiFi is a BCM43430 (2.4 GHz only, driver `brcmfmac`). Set it up on the web UI's **Network** tab: **Scan**, pick a network (or type the name of a hidden one), choose the security, and **Save and connect**. The gateway reconnects by itself after reboots and access point outages. With Ethernet and WiFi both connected, traffic goes over Ethernet, and WiFi takes over if Ethernet goes down.

- **Personal**: WPA2/WPA3 Personal (the usual home network), WPA3 Personal only, or an open network.
- **Enterprise (802.1X)**: PEAP or TTLS with a username and password, inner authentication MSCHAPv2, PAP, GTC and others. The RADIUS server's certificate is checked against the public CAs or against your own CA certificate (pasted or uploaded); set the server domain too, so that only your server's certificate is accepted. Because the Bobcat has no clock battery and starts in 2017 until it reaches a time server, the certificate's validity dates aren't checked (the certificate itself is). EAP-TLS (client certificates) isn't supported.
- **Before the first boot**: the ready-made image has `bobcat-gw/wifi.txt` on its boot partition (FAT, readable on any computer). Fill in `SSID=` and `PASSWORD=` (and `HIDDEN=yes` for a hidden network) and the first boot joins that network. The file is deleted once the network is saved, as it holds the password.
- **When installing**: `sudo ./install.sh --wifi-ssid "My network"` asks for the password (or reads `WIFI_PASSWORD`). Add `--wifi-hidden` for a hidden network.

The network is saved as the NetworkManager profile `bobcat-gw-wifi` (`/etc/NetworkManager/system-connections/`, readable by root only). Profiles made by hand with `nmcli` keep working; the web UI shows them and can forget them.

### The device tree fix

On the device tree that Bobcat-Armbian ships, the WiFi used to hang the board. When the driver starts the chip, it downloads the chip's firmware over the SDIO bus. If the microSD card is busy at the same moment, which it always is during boot, the SDIO bus jammed: NetworkManager and everything else that touches the network blocked, and only a power cycle brought the gateway back. Before 0.2.0, bobcat-gw kept the driver switched off for that reason.

The fix, from [sicXnull](https://github.com/sicXnull/Bobcat-Armbian), describes the WiFi chip for the mainline driver, with its out-of-band host-wake interrupt on GPIO2_B2, and stops Rockchip's vendor WiFi node from claiming that pin. bobcat-gw ships it as [files/dtb/rk3566-bobcat.dts](files/dtb/rk3566-bobcat.dts). The installer (and the image build) puts the compiled file in place of `/boot/dtb/rockchip/rk3566-bobcat.dtb`, the device tree Bobcat-Armbian's boot script loads, and keeps the original in `/boot/bobcat-gw/rk3566-bobcat.dtb.orig`. It only replaces the exact device tree of the Bobcat-Armbian image the fix was tested with (checked by its SHA-256), so a gateway with any other device tree can't be left unbootable: one that already has the fix (a newer Bobcat-Armbian image) is left as it is, and on any other the WiFi driver stays blocked (`/etc/modprobe.d/bobcat-gw-no-wifi.conf`). Updates from the web UI install the fix too, since an update never changes a gateway's Bobcat-Armbian base; WiFi then turns on at the next reboot. With the fixed device tree, a test G285 came through 13 warm reboots and 3 power cuts in a row with WiFi connected, and through WiFi downloads while the SD card was writing. It then ran for two weeks on WiFi alone, with no Ethernet cable and an enterprise (TTLS) network, without a hang.

The same device tree also switches off Energy-Efficient Ethernet (EEE, `eee-broken-100tx` on the Ethernet PHY). With EEE, the Bobcat's Ethernet link drops and comes back every few seconds on switches that use it ([sicXnull/Bobcat-Armbian#5](https://github.com/sicXnull/Bobcat-Armbian/issues/5)), and on some 2.5G switch ports (a TP-Link SG3428X-M2) it never links at all. Without EEE, the test G285 linked at 100 Mbit/s full duplex on that switch, with EEE switched on at the port, and moved 93 Mbit/s both ways under iperf3 without a link drop. A gateway with bobcat-gw's earlier WiFi-only device tree gets this one on its next update; a device tree that bobcat-gw didn't ship is never replaced.

To go back to the original device tree, copy `bobcat-gw/rk3566-bobcat.dtb.orig` over `dtb/rockchip/rk3566-bobcat.dtb` on the boot partition (it is FAT, so any computer can do it), and remove the WiFi profile first so the driver isn't left running on the old device tree.

## SD card wear

Logging used to be the gateway's biggest SD card writer: about 2 GB a day of small writes, mostly the systemd journal. The installer keeps the journal in RAM (`/etc/systemd/journald.conf.d/bobcat-gw.conf`, at most 30 MB) and turns on Armbian's ramlog, which holds `/var/log` in RAM and copies it to the card only now and then. The trade-off: logs don't survive a reboot or power cut. The packet totals are kept in their own small file, written every 5 minutes.

## Time sync

The Bobcat has no battery-backed clock, so after a power cut it starts in 2017. LoRa packet timestamps and the TLS connection to the network server both need the right time, so the installer configures chrony (replacing `systemd-timesyncd` if the image uses that) to sync only with `time.cloudflare.com` and `time.google.com`, polling every 64 seconds at first and backing off to about hourly once the clock is stable, and to step the clock straight away whenever it is more than 100 ms off. The System tab shows the sync status, the server in use, and the offset.

Google smears leap seconds over a day while Cloudflare doesn't, and mixing the two is not ideal during a leap second. None is scheduled, and they are due to be abolished by 2035.

## Boot protection

The Bobcat 300 isn't supported by mainline Armbian, and an upgraded kernel, device tree or U-Boot package can leave it unable to boot. The installer runs `apt-mark hold` on those packages and adds `/etc/apt/preferences.d/bobcat-gw-boot-hold`, which pins them so `apt full-upgrade` leaves them alone too. Everything else can be upgraded normally, and the System tab warns if a hold is removed.

## How it works

| Mode | Data path |
|---|---|
| Basics Station | `station` → network server, WebSocket |
| Semtech UDP | `lora_pkt_fwd` → network server, UDP 1700 |
| MQTT | `lora_pkt_fwd` → 127.0.0.1:1700 → `chirpstack-mqtt-forwarder` → MQTT broker |

- Everything runs natively under systemd as `bobcat-gw-station`, `bobcat-gw-pktfwd`, `bobcat-gw-mqtt` and `bobcat-gw-web`. There is no Docker.
- The SX1302 is powered and reset by `/opt/bobcat-gw/bin/reset_lgw.sh` (GPIOs 125 and 122 for power, 149 for reset; the pins and timing were worked out by Bobcat300-TTN). The pin numbers can be overridden in `/etc/bobcat-gw/hw.env`.
- The Bobcat has no STTS751 temperature sensor, which makes the stock Semtech HAL refuse to start. `files/patch_hal_tempsensor.py` patches the HAL to use a fixed 25 °C instead.
- The web UI, `/opt/bobcat-gw/web/bobcat_gw.py`, is a single Python program using only the standard library. It writes the backend configuration, starts and stops the services, and reads statistics from their journal.

| Path | Contents |
|---|---|
| `/etc/bobcat-gw/config.json` | Configuration (mode 600, contains keys) |
| `/etc/bobcat-gw/hw.json` | Hardware details found by the installer |
| `/var/lib/bobcat-gw/` | Generated backend configs, and the packet totals |
| `/opt/bobcat-gw/` | Binaries and the web UI |
| `/opt/bobcat-gw-src/` | Source of the installed version (on the ready-made image, and after an update) |
| `/var/log/bobcat-gw-install.log`, `/var/log/bobcat-gw-update.log` | Installer and updater logs |

Logs: `journalctl -u bobcat-gw-station -f` (or `-pktfwd`, `-mqtt`, `-web`).

### Rebuilding the binaries

`prebuilt/aarch64/` holds Basics Station (`station`) and the packet forwarder (`lora_pkt_fwd`, `chip_id`), cross-compiled on a PC and patched for the missing temperature sensor. To rebuild them on Debian or Ubuntu x86-64:

```bash
sudo tools/build-binaries.sh
```

The script links against Debian 12's libc, so the binaries run on the gateway even if the build machine's libc is newer, and it refuses to finish if a binary needs a newer glibc than Debian 12 has. `prebuilt/aarch64/BUILDINFO` records the versions and checksums.

### Tests

Every push runs the **Checks** workflow (`.github/workflows/ci.yml`): `bash -n` and ShellCheck on the shell scripts, a syntax check of the Python and of the web page's JavaScript, and the tests in `tests/`. The tests run on any Linux machine, with no Bobcat and no root: they render the backend configs for every region, parse real Basics Station log lines, and start the web UI to check that it serves its page. Run them with:

```bash
python3 -m unittest discover -s tests -v
```

### Older base images

A gateway keeps the Bobcat-Armbian base system it was flashed with: updates only rerun `install.sh` on it, and there is no safe way to replace the base system of a running gateway. So every release has to work on every base image any release has shipped on, and `tools/test-base-images.sh` checks that. It mounts each base listed in [image/SHIPPED_BASES](image/SHIPPED_BASES) read-only and runs the base's own programs under qemu (`apt install qemu-user-static`; Linux or WSL2, as root):

- the tests in `tests/` with the base's Python;
- every command `install.sh` and the web UI need is there, and `install.sh` won't need apt;
- the shell scripts parse with the base's bash;
- the device tree fix either installs cleanly or leaves the device tree untouched;
- the base's NetworkManager accepts every kind of WiFi profile the web UI writes, and understands every setting in it.

```bash
sudo tools/test-base-images.sh
```

Upstream replaces its images in place, so each base is kept twice: as a local copy (found by checksum in `../bobcat-armbian`, or set `BOBCAT_GW_IMAGES`) and as the newest bobcat-gw release image built on it, which the script downloads if there's no local copy. When `image/BASE_IMAGE` changes, add the new base to `image/SHIPPED_BASES`, and never remove a line.

### Making a release

The updater offers the highest `vX.Y.Z` tag, so a release is:

1. Run `tools/check-upstream.sh`. Each release ships the newest upstream versions of the Bobcat-Armbian base image, sx1302_hal, Basics Station and the ChirpStack MQTT Forwarder (Tailscale is installed fresh from its stable repo on first boot). For anything newer it reports, bump the pin as it says, test it on a gateway and commit it. A new base image from [sicXnull/Bobcat-Armbian](https://github.com/sicXnull/Bobcat-Armbian) goes into `image/BASE_IMAGE`; a new sx1302_hal or Basics Station needs `prebuilt/aarch64/` rebuilt with `tools/build-binaries.sh`.
2. Run `sudo tools/test-base-images.sh` (see [Older base images](#older-base-images)). Every base image must pass: gateways in the field run all of them.
3. Set the new version in both `install.sh` (`VERSION="X.Y.Z"`) and `web/bobcat_gw.py` (`VERSION = "X.Y.Z"`), commit, push main, and wait for the **Checks** workflow to pass (`gh run watch`).
4. Tag the commit and push the tag: `git tag vX.Y.Z && git push origin vX.Y.Z`. Gateways see it within a day, or straight away with **Check now**.
5. Build the image from the tag (`tools/build-image.sh`, in a fresh clone of the tag) and attach it with its `.sha256` to a GitHub release for the tag (a full release, not a pre-release). Every release gets an image.
6. Publishing the release runs the `Etcher button` workflow, which points the **Flash with Etcher** button in [Ready-made image](#ready-made-image) at the new image and commits that to main. Pull before your next change.

The **What's new** link on the System tab opens the tag's page, with or without a GitHub release.

## Limitations

- Tested on three G285s. The G280 (SX1301) isn't supported; the G29x uses a different SPI device and is untested.
- The packet forwarder channel plans cover EU868, US915, AU915, AS923-1 and KR920. With Basics Station the network server sends the channel plan.
- WiFi is 2.4 GHz only (the BCM43430 has no 5 GHz), and enterprise WiFi doesn't support EAP-TLS (client certificates).
- No GPS, so no Class B beacons and no fine timestamps.
- The web UI is plain HTTP on the local network. Don't expose port 80 to the internet; use Tailscale for remote access. Over Tailscale it can also be HTTPS: tick **Tailscale HTTPS** on the Network tab, after turning on MagicDNS and HTTPS Certificates on the DNS page of the Tailscale admin console. The certificate's name (`<name>.<tailnet>.ts.net`) is published in public Certificate Transparency logs, as for every Let's Encrypt certificate; the gateway itself stays reachable only from your tailnet.

## Credits

- **[AdvdLaar/Bobcat300-TTN](https://github.com/AdvdLaar/Bobcat300-TTN)**: the inspiration for this project, the original Bobcat 300 TTN conversion, and the G285 reset sequence.
- [sicXnull/Bobcat-Armbian](https://github.com/sicXnull/Bobcat-Armbian): Armbian for the Bobcat 300, and the device tree fix that makes its WiFi work.
- [metrafonic/Bobcat300-DebianMinimalDocker](https://github.com/metrafonic/Bobcat300-DebianMinimalDocker) and r00t1ng: earlier work on the concentrator reset.
- [Basics Station](https://github.com/lorabasics/basicstation), Semtech [sx1302_hal](https://github.com/Lora-net/sx1302_hal), and the [ChirpStack MQTT Forwarder](https://github.com/chirpstack/chirpstack-mqtt-forwarder). Their licences are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- [Claude Opus](https://claude.com/claude-code): wrote the code.

## License

bobcat-gw is released under the [MIT License](LICENSE). The binaries and software it bundles or installs keep their own licences; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
