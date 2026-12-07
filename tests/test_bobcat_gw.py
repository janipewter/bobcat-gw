"""Tests for web/bobcat_gw.py that run on any Linux machine (no Bobcat, no root).

    python3 -m unittest discover -s tests -v

The module reads its directories from the environment when it is imported, so they are
pointed at a temporary directory first.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="bobcat-gw-test.")
ENV = {
    "BOBCAT_GW_APP": os.path.join(TMP, "app"),
    "BOBCAT_GW_CONF": os.path.join(TMP, "conf"),
    "BOBCAT_GW_STATE": os.path.join(TMP, "state"),
    "BOBCAT_GW_NM_DIR": os.path.join(TMP, "nm"),
}
os.environ.update(ENV)
sys.path.insert(0, os.path.join(ROOT, "web"))
import bobcat_gw as bg  # noqa: E402

HW = {"board": "bobcat-285", "spi_dev": "/dev/spidev1.0", "mac_eui": "0016C0FFFE001019",
      "chip_eui": "0016C001F1501019"}

# Real Basics Station lines from a G285 (journal MESSAGE field).
ST_UPLINK = ("2026-11-08 14:19:11.681 [S2E:VERB] RX 867.1MHz DR5 SF7/BW125 snr=13.5 rssi=-48 "
             "xtime=0x35000DA6C179AD - updf mhdr=40 DevAddr=260B6C76 FCtrl=80 FCnt=1711 FOpts=[] "
             "088DBED3..89A9 mic=643235132 (25 bytes)")
ST_JOIN = ("2026-11-08 14:31:41.682 [S2E:VERB] RX 868.3MHz DR2 SF10/BW125 snr=-11.8 rssi=-120 "
           "xtime=0x35000DD3756784 - jreq MHdr=00 JoinEui=24e1:24c0:2a:1 DevEui=24e1:2477:3f02:7916 "
           "DevNonce=54804 MIC=-1370893182")
ST_NOISE = [
    "2026-11-08 14:17:30.592 [SYN:VERB] Time sync rejected: quality=470 threshold=468",
    "2026-11-08 14:17:26.390 [SYN:INFO] Time sync qualities: min=196 q90=468 max=541 (previous q90=473)",
    "2026-11-08 14:16:39.128 [SYN:INFO] Mean MCU drift vs SX130X#0: -1.4ppm",
    "2026-11-08 14:48:10.738 [SYN:WARN] Repeated excessive clock drifts between MCU/SX130X#0 "
    "(3 retries): -15.0ppm (threshold 12.9ppm)",
]


def default_cfg():
    return bg.ConfigStore().get()


def station_entry(message, ts=1762611551.0):
    return {"MESSAGE": message, "_SYSTEMD_UNIT": bg.UNITS["station"],
            "__REALTIME_TIMESTAMP": str(int(ts * 1e6))}


class Versions(unittest.TestCase):
    def test_parse_version(self):
        self.assertEqual(bg.parse_version("v0.1.5"), (0, 1, 5))
        self.assertEqual(bg.parse_version("0.10.0"), (0, 10, 0))
        self.assertGreater(bg.parse_version("v0.10.0"), bg.parse_version("v0.9.9"))
        for bad in ("", "v1.2", "latest", "v1.2.3-rc1", None):
            self.assertIsNone(bg.parse_version(bad), bad)

    def test_versions_match(self):
        """install.sh and bobcat_gw.py must carry the same version (see Making a release)."""
        with open(os.path.join(ROOT, "install.sh")) as f:
            sh = f.read()
        self.assertIn(f'VERSION="{bg.VERSION}"', sh)


class Configs(unittest.TestCase):
    def test_station_conf(self):
        cfg = default_cfg()
        cfg["gateway_eui"] = "0016c001f1501019"
        conf = bg.station_conf(cfg, HW)
        json.dumps(conf)
        st = conf["station_conf"]
        self.assertEqual(st["routerid"], "0016C001F1501019")
        self.assertEqual(conf["SX1302_conf"]["device"], HW["spi_dev"])
        # The dashboard reads the RX/TX lines, which Basics Station logs at VERBOSE.
        self.assertEqual(st["log_level"].split(",")[0], "VERBOSE")
        for part in st["log_level"].split(",")[1:]:
            mod, level = part.split(":")
            self.assertEqual(len(mod), 3, part)
            self.assertIn(level[:4], ("XDEB", "DEBU", "VERB", "INFO", "NOTI", "WARN", "ERRO", "CRIT"), part)

    def test_global_conf_every_region(self):
        cfg = default_cfg()
        cfg["gateway_eui"] = "0016C001F1501019"
        for region in bg.REGIONS:
            with self.subTest(region=region):
                cfg["region"] = region
                conf = bg.build_global_conf(cfg, HW, "eu1.cloud.thethings.network", 1700, 1700)
                json.dumps(conf)
                self.assertIn("SX130x_conf", conf)
                self.assertIn("gateway_conf", conf)


class StationLog(unittest.TestCase):
    def setUp(self):
        self.stats = bg.Stats()

    def test_uplink(self):
        self.stats.feed(station_entry(ST_UPLINK))
        self.assertEqual(len(self.stats.packets), 1)
        p = self.stats.packets[0]
        self.assertEqual(p["dir"], "up")
        self.assertEqual(p["freq"], 867.1)
        self.assertEqual(p["datr"], "DR5 SF7/BW125")
        self.assertEqual((p["rssi"], p["snr"]), (-48, 13.5))
        self.assertEqual(p["dev_addr"], "260B6C76")
        self.assertEqual(p["fcnt"], 1711)
        self.assertEqual(p["size"], 25)
        self.assertEqual(self.stats.counters["uplinks"], 1)

    def test_join_request(self):
        self.stats.feed(station_entry(ST_JOIN))
        p = self.stats.packets[0]
        self.assertEqual(p["mtype"], "Join request")
        self.assertEqual(p["dev_eui"], "24E124773F027916")
        self.assertEqual(p["datr"], "DR2 SF10/BW125")

    def test_noise_is_not_a_warning(self):
        for line in ST_NOISE:
            self.stats.feed(station_entry(line))
        self.assertEqual(list(self.stats.events), [])
        self.assertEqual(len(self.stats.packets), 0)

    def start(self, connect_after):
        """A station start (real G285 lines) where DNS isn't ready yet, reaching MUXS
        connect_after seconds after the start."""
        t = 1762731599.0
        lines = [
            (0, "2026-11-09 23:39:59.248 [SYS:INFO] Station Ver : 2.0.6(corecell/std) 2026-10-09 22:40:52"),
            (0, "2026-11-09 23:39:59.257 [SYS:WARN] Station in NO-CUPS mode"),
            (0, "2026-11-09 23:39:59.730 [AIO:ERRO] [-1] WS connect failed: NET - Failed to get an IP address for the given hostname"),
            (0, "2026-11-09 23:39:59.732 [TCE:ERRO] TC connect failed - URI: wss://eu1.cloud.thethings.network:8887"),
            (10, "2026-11-09 23:40:11.120 [TCE:INFO] Infos: 16:c001:f150:1019 muxs-::0 wss://eu1.cloud.thethings.network:8887/traffic/eui-0016C001F1501019"),
            (10, "2026-11-09 23:40:11.120 [AIO:ERRO] Recv failed: SSL - The peer notified us that the connection is going to be closed"),
            (14, "2026-11-09 23:40:19.000 [HAL:ERRO] [lgw_start:1105] no I2C temperature sensor (using fixed 25.0C) on port 0x39"),
            (connect_after, "2026-11-09 23:40:20.000 [TCE:INFO] Connected to MUXS."),
        ]
        for dt, line in lines:
            self.stats.feed(station_entry(line, t + dt))

    def test_routine_start_is_quiet(self):
        self.start(connect_after=20)
        self.assertEqual(list(self.stats.events), [])
        self.assertEqual(self.stats.sources["station"].state, "connected")

    def test_slow_start_keeps_connect_errors(self):
        self.start(connect_after=bg.ST_START_GRACE + 60)
        msgs = [e["msg"] for e in self.stats.events]
        self.assertEqual(len(msgs), 2, msgs)
        self.assertTrue(all(m.startswith(("[AIO] [-1]", "[TCE] TC connect")) for m in msgs), msgs)

    def test_recv_failed_elsewhere_is_an_error(self):
        self.stats.feed(station_entry("2026-11-09 23:50:00.000 [AIO:ERRO] Recv failed: SSL - The peer "
                                      "notified us that the connection is going to be closed"))
        self.assertEqual(len(self.stats.events), 1)

    def test_errors_are_events(self):
        self.stats.feed(station_entry("2026-11-08 15:00:00.000 [TCE:ERRO] Connection to MUXS failed"))
        self.assertEqual(len(self.stats.events), 1)
        self.assertEqual(self.stats.events[0]["level"], "error")


class UpdateStatus(unittest.TestCase):
    def result(self, *lines):
        path = os.path.join(TMP, "update.log")
        with open(path, "w") as f:
            f.write("\n".join(lines) + "\n")
        old, bg.UPDATE_LOG = bg.UPDATE_LOG, path
        try:
            return bg.update_status()["result"]
        finally:
            bg.UPDATE_LOG = old

    def test_results(self):
        self.assertEqual(self.result("Downloading x", "Update to v9.9.9 finished."), "ok")
        self.assertEqual(self.result("Downloading x", "Update failed: no network"), "failed")
        self.assertEqual(self.result("The new version does not work: web UI", "Going back to 0.1.5",
                                     "Back on 0.1.5.", "Update failed: web UI"), "rolled_back")
        self.assertIsNone(self.result("Starting the update to v9.9.9"))


class TtsLocation(unittest.TestCase):
    """Setting the gateway location on The Things Stack, with its API faked."""

    def cfg(self, **kw):
        c = json.loads(json.dumps(bg.DEFAULT_CONFIG))
        c["backend"] = "basicstation"
        c["basicstation"]["token"] = "Authorization: Bearer NNSXS.KEY"
        c["location"] = {"lat": 50.392312, "lon": -4.164734, "alt": None}
        c.update(kw)
        return c

    def run_sync(self, cfg, gateway, rights=("RIGHT_GATEWAY_INFO", "RIGHT_GATEWAY_LINK", "RIGHT_GATEWAY_SETTINGS_BASIC")):
        calls = []

        def fake(host, key, path, body=None):
            calls.append((host, key, path, body))
            if path == "/auth_info":
                return {"api_key": {"entity_ids": {"gateway_ids": {"gateway_id": "gw1"}},
                                    "api_key": {"rights": list(rights)}}}
            if body is None:
                return gateway
            return {}
        old, bg.tts_request = bg.tts_request, fake
        try:
            return bg.sync_tts_location(cfg), calls
        finally:
            bg.tts_request = old

    def test_sets_location_keeping_antenna_gain(self):
        (result, msg), calls = self.run_sync(self.cfg(), {"antennas": [{"gain": 3}]})
        self.assertEqual(result, "ok", msg)
        host, key, path, body = calls[-1]
        self.assertEqual((host, key, path), ("eu1.cloud.thethings.network", "NNSXS.KEY", "/gateways/gw1"))
        self.assertEqual(body["field_mask"], {"paths": ["antennas"]})
        self.assertEqual(body["gateway"]["antennas"], [{"gain": 3, "location": {
            "latitude": 50.392312, "longitude": -4.164734, "altitude": 0, "source": "SOURCE_REGISTRY"}}])

    def test_unchanged_location_is_not_written(self):
        have = {"antennas": [{"location": {"latitude": 50.392312, "longitude": -4.164734, "source": "SOURCE_REGISTRY"}}]}
        (result, _), calls = self.run_sync(self.cfg(), have)
        self.assertEqual(result, "ok")
        self.assertTrue(all(c[3] is None for c in calls))

    def test_key_without_settings_right(self):
        (result, msg), calls = self.run_sync(self.cfg(), {}, rights=("RIGHT_GATEWAY_LINK",))
        self.assertEqual(result, "no_permission")
        self.assertIn("Set it in the console", msg)
        self.assertEqual(len(calls), 1)

    def test_forbidden_by_server(self):
        def fake(host, key, path, body=None):
            raise urllib.error.HTTPError("u", 403, "Forbidden", {}, None)
        old, bg.tts_request = bg.tts_request, fake
        try:
            self.assertEqual(bg.sync_tts_location(self.cfg())[0], "no_permission")
        finally:
            bg.tts_request = old

    def test_nothing_to_do(self):
        self.assertIsNone(self.run_sync(self.cfg(backend="udp"), {})[0])
        self.assertIsNone(self.run_sync(self.cfg(location={"lat": None, "lon": None, "alt": None}), {})[0])


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class WebStartup(unittest.TestCase):
    """The web UI must start and serve its page: a release that can't do this leaves
    gateways without a way to update again."""

    def test_serves_page_and_requires_login(self):
        port = free_port()
        env = dict(os.environ, BOBCAT_GW_PORT=str(port))
        p = subprocess.Popen([sys.executable, os.path.join(ROOT, "web", "bobcat_gw.py")], env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            base = f"http://127.0.0.1:{port}"
            for _ in range(60):
                if p.poll() is not None:
                    self.fail("the web UI exited:\n" + p.stdout.read())
                try:
                    with urllib.request.urlopen(base + "/", timeout=2) as r:
                        page = r.read().decode()
                    break
                except OSError:
                    time.sleep(0.5)
            else:
                self.fail("the web UI did not answer within 30 s")
            self.assertIn('id="eui"', page)
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base + "/api/status", timeout=5)
            self.assertEqual(e.exception.code, 401)
        finally:
            p.terminate()
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            p.stdout.close()


class Wifi(unittest.TestCase):
    ENT = {"ssid": "BadgerNet", "security": "enterprise", "eap": "ttls", "phase2": "pap",
           "identity": "user@example.org", "password": " p\\a;ss=# ", "domain": "radius.example.org",
           "ca": "system"}

    def tearDown(self):
        for p in (bg.WIFI_KEYFILE, bg.WIFI_CA_PATH):
            if os.path.exists(p):
                os.unlink(p)

    def save(self, w):
        os.makedirs(bg.NM_CONN_DIR, exist_ok=True)
        if w.get("ca") == "custom":
            bg.write_file(bg.WIFI_CA_PATH, w["ca_cert"], 0o600)
        bg.write_file(bg.WIFI_KEYFILE, bg.wifi_keyfile(w, "11111111-2222-3333-4444-555555555555"), 0o600)

    def test_personal_hidden_ssid_with_space(self):
        w = bg.clean_wifi({"ssid": "BadgerNet IoT", "hidden": True, "password": "secret123"})
        text = bg.wifi_keyfile(w, "u")
        self.assertIn("ssid=66;97;100;103;101;114;78;101;116;32;73;111;84;", text)
        self.assertIn("hidden=true", text)
        self.assertIn("key-mgmt=wpa-psk", text)
        self.save(w)
        s = bg.wifi_saved()
        self.assertEqual((s["ssid"], s["hidden"], s["security"], s["password"]),
                         ("BadgerNet IoT", True, "psk", "secret123"))
        self.assertEqual(oct(os.stat(bg.WIFI_KEYFILE).st_mode & 0o777), "0o600")

    def test_enterprise_round_trip_and_masked_password(self):
        w = bg.clean_wifi(self.ENT)
        text = bg.wifi_keyfile(w, "u")
        for line in ("key-mgmt=wpa-eap", "eap=ttls;", "phase2-auth=pap", "system-ca-certs=true",
                     "domain-suffix-match=radius.example.org", "phase1-auth-flags=8"):
            self.assertIn(line, text.splitlines())
        self.save(w)
        s = bg.wifi_saved()
        self.assertEqual(s["password"], " p\\a;ss=# ")
        self.assertEqual((s["eap"], s["phase2"], s["identity"], s["ca"]), ("ttls", "pap", "user@example.org", "system"))
        again = bg.clean_wifi(dict(self.ENT, password=bg.SECRET_MASK), s)
        self.assertEqual(again["password"], s["password"])

    def test_custom_ca_and_no_check(self):
        pem = "-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----"
        w = bg.clean_wifi(dict(self.ENT, ca="custom", ca_cert=pem))
        self.assertIn("ca-cert=" + bg.WIFI_CA_PATH, bg.wifi_keyfile(w, "u"))
        self.save(w)
        s = bg.wifi_saved()
        self.assertEqual((s["ca"], s["ca_cert"]), ("custom", pem + "\n"))
        kept = bg.clean_wifi(dict(self.ENT, ca="custom", ca_cert=bg.SECRET_MASK), s)
        self.assertEqual(kept["ca_cert"], pem + "\n")
        none = bg.wifi_keyfile(bg.clean_wifi(dict(self.ENT, ca="none")), "u")
        self.assertNotIn("phase1-auth-flags", none)
        self.assertNotIn("ca-cert", none)

    def test_rejects_bad_input(self):
        for bad in ({"ssid": ""}, {"ssid": "x" * 33}, {"ssid": "a", "password": "short"},
                    {"ssid": "a", "security": "wep"}, {"ssid": "a", "password": "line\nbreak1"},
                    dict(self.ENT, eap="tls"), dict(self.ENT, phase2="gtc"), dict(self.ENT, identity=""),
                    dict(self.ENT, ca="custom", ca_cert="not a cert")):
            with self.assertRaises(ValueError, msg=bad):
                bg.clean_wifi(bad)
        # A masked password with nothing stored is no password
        with self.assertRaises(ValueError):
            bg.clean_wifi({"ssid": "a", "password": bg.SECRET_MASK})

    def test_scan_security(self):
        self.assertEqual([bg.scan_security(f) for f in ("WPA2 802.1X", "WPA3", "WPA2 WPA3", "WPA1 WPA2", "", "--")],
                         ["enterprise", "sae", "psk", "psk", "open", "open"])


class TailscaleServe(unittest.TestCase):
    """ensure_serve against a fake `tailscale serve`: the HTTPS rule for the web UI goes on and
    off with the setting, and nobody else's use of port 443 is touched."""
    NAME = "gw.tail1234.ts.net"
    TARGET = "http://127.0.0.1:%d" % bg.WEB_PORT

    def setUp(self):
        self.calls, self.serve_json = [], {}
        self._run = bg.run

        def fake_run(cmd, timeout=30, check=False):
            self.calls.append(cmd)
            if cmd[:3] == ["tailscale", "serve", "status"]:
                return 0, json.dumps(self.serve_json)
            return 0, ""
        bg.run = fake_run
        self.ts = bg.Tailscale(bg.ConfigStore())
        self.ts.kernel_tun = lambda: True

    def tearDown(self):
        bg.run = self._run

    def ours(self, name=None):
        return {"TCP": {"443": {"HTTPS": True}},
                "Web": {(name or self.NAME) + ":443": {"Handlers": {"/": {"Proxy": self.TARGET}}}}}

    def check(self, https, serve_json, certs=(NAME,)):
        cfg = self.ts.store.get()
        cfg["tailscale"]["https"] = https
        self.ts.store.save(cfg)
        self.serve_json, self.calls = serve_json, []
        self.ts.serve_checked = 0
        self.ts.ensure_serve(self.NAME, certs)
        return [c for c in self.calls if c[:3] != ["tailscale", "serve", "status"]]

    def test_turns_on(self):
        self.assertEqual(self.check(True, {}), [["tailscale", "serve", "--bg", "--https=443", self.TARGET]])
        self.assertEqual(self.ts.https_note, "")

    def test_already_on_does_nothing(self):
        self.assertEqual(self.check(True, self.ours()), [])
        self.assertTrue(self.ts.https_active())

    def test_turns_off_only_ours(self):
        self.assertEqual(self.check(False, self.ours()), [["tailscale", "serve", "--https=443", "off"]])
        other = {"TCP": {"443": {"HTTPS": True}},
                 "Web": {self.NAME + ":443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:3000"}}}}}
        self.assertEqual(self.check(False, other), [])

    def test_leaves_other_use_of_443(self):
        other = {"TCP": {"443": {"TCPForward": "127.0.0.1:8443"}}}
        self.assertEqual(self.check(True, other), [])
        self.assertIn("already used", self.ts.https_note)
        self.assertFalse(self.ts.https_active())

    def test_needs_certificates(self):
        self.assertEqual(self.check(True, {}, certs=()), [])
        self.assertIn("HTTPS Certificates", self.ts.https_note)

    def test_renamed_gateway_moves_rule(self):
        self.assertEqual(self.check(True, self.ours("old-name.tail1234.ts.net")),
                         [["tailscale", "serve", "--https=443", "off"],
                          ["tailscale", "serve", "--bg", "--https=443", self.TARGET]])

    def test_connect_keeps_https_setting(self):
        cfg = self.ts.store.get()
        cfg["tailscale"]["https"] = True
        self.ts.store.save(cfg)
        self.ts.installed = lambda: True
        self.ts.up("gw", False, "tskey-auth-test0123456789")   # an auth key: runs through fake_run
        self.assertTrue(self.ts.store.get()["tailscale"]["https"])


if __name__ == "__main__":
    unittest.main()
