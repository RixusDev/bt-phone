"""Unit tests for BT Phone pure functions (no Bluetooth/GUI hardware required)."""

import sys
import types
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def _install_stubs_if_missing() -> None:
    """Allows running pure-function tests in headless CI without dbus/PyQt6."""
    if "dbus" not in sys.modules:
        try:
            import dbus  # noqa: F401
        except ImportError:
            dbus_mod = types.ModuleType("dbus")
            dbus_ml = types.ModuleType("dbus.mainloop")
            dbus_glib = types.ModuleType("dbus.mainloop.glib")
            dbus_glib.DBusGMainLoop = lambda *a, **kw: None
            dbus_mod.mainloop = dbus_ml
            sys.modules["dbus"] = dbus_mod
            sys.modules["dbus.mainloop"] = dbus_ml
            sys.modules["dbus.mainloop.glib"] = dbus_glib

    if "PyQt6" not in sys.modules:
        try:
            import PyQt6  # noqa: F401
        except ImportError:
            class _DummyBase:
                def __init__(self, *a, **kw):
                    pass

            pyqt6 = types.ModuleType("PyQt6")
            qtcore = types.ModuleType("PyQt6.QtCore")
            qtgui = types.ModuleType("PyQt6.QtGui")
            qtnet = types.ModuleType("PyQt6.QtNetwork")
            qtwidgets = types.ModuleType("PyQt6.QtWidgets")

            for name in ("QByteArray", "QObject", "QPointF", "QSize", "Qt", "QThread", "QTimer", "QUrl"):
                setattr(qtcore, name, _DummyBase)
            qtcore.pyqtSignal = lambda *a, **kw: None

            for name in ("QAction", "QColor", "QFont", "QIcon", "QPainter", "QPen", "QPixmap", "QPolygonF"):
                setattr(qtgui, name, _DummyBase)

            for name in ("QLocalServer", "QLocalSocket"):
                setattr(qtnet, name, _DummyBase)

            for name in (
                "QApplication", "QCheckBox", "QComboBox", "QDialog", "QFileDialog", "QFrame",
                "QGridLayout", "QHBoxLayout", "QInputDialog", "QLabel", "QLineEdit", "QListWidget",
                "QListWidgetItem", "QMainWindow", "QMenu", "QMessageBox", "QPlainTextEdit", "QPushButton",
                "QScrollArea", "QSizePolicy", "QSlider", "QSystemTrayIcon",
                "QTabWidget", "QVBoxLayout", "QWidget",
            ):
                setattr(qtwidgets, name, _DummyBase)

            sys.modules["PyQt6"] = pyqt6
            sys.modules["PyQt6.QtCore"] = qtcore
            sys.modules["PyQt6.QtGui"] = qtgui
            sys.modules["PyQt6.QtNetwork"] = qtnet
            sys.modules["PyQt6.QtWidgets"] = qtwidgets


_install_stubs_if_missing()
import bt_phone  # noqa: E402


class TestNormalizePhoneKey(unittest.TestCase):
    def test_matches_country_and_area_code_variants(self):
        self.assertEqual(bt_phone.normalize_phone_key("+55 11 98765-4321"), "987654321")
        self.assertEqual(bt_phone.normalize_phone_key("011987654321"), "987654321")
        self.assertEqual(bt_phone.normalize_phone_key("98765-4321"), "987654321")

    def test_short_and_empty_numbers(self):
        self.assertEqual(bt_phone.normalize_phone_key("192"), "192")
        self.assertEqual(bt_phone.normalize_phone_key(""), "")
        self.assertEqual(bt_phone.normalize_phone_key("abc"), "")


class TestParseVersion(unittest.TestCase):
    def test_semantic_comparison(self):
        self.assertGreater(bt_phone.parse_version("v1.2.0"), bt_phone.parse_version("1.1.0"))
        self.assertGreater(bt_phone.parse_version("v1.10.0"), bt_phone.parse_version("v1.2.0"))
        self.assertEqual(bt_phone.parse_version("v1.2.0"), bt_phone.parse_version("1.2.0"))
        self.assertEqual(bt_phone.parse_version(""), (0,))
        self.assertEqual(bt_phone.parse_version("beta"), (0,))


class TestParseSha256Text(unittest.TestCase):
    VALID_A = "a" * 64
    VALID_B = "b" * 64

    def test_standard_sha256sum_line(self):
        txt = f"{self.VALID_A}  BT-Phone-x86_64.AppImage\n"
        self.assertEqual(
            bt_phone.parse_sha256_text(txt, "BT-Phone-x86_64.AppImage"),
            self.VALID_A,
        )

    def test_multiline_matches_expected_filename(self):
        txt = (
            f"{self.VALID_A}  other-file.tar.gz\n"
            f"{self.VALID_B} *BT-Phone-x86_64.AppImage\n"
        )
        self.assertEqual(
            bt_phone.parse_sha256_text(txt, "BT-Phone-x86_64.AppImage"),
            self.VALID_B,
        )

    def test_bare_hash_and_invalid_text(self):
        self.assertEqual(bt_phone.parse_sha256_text(self.VALID_A.upper()), self.VALID_A)
        self.assertEqual(bt_phone.parse_sha256_text("not-a-hash"), "")
        self.assertEqual(bt_phone.parse_sha256_text("abc123  BT-Phone-x86_64.AppImage"), "")


class TestParseVcards(unittest.TestCase):
    def test_quoted_printable_utf8_and_n_fallback(self):
        vcf = (
            "BEGIN:VCARD\r\n"
            "VERSION:2.1\r\n"
            "FN;CHARSET=UTF-8;ENCODING=QUOTED-PRINTABLE:Jo=C3=A3o da Silva\r\n"
            "TEL;CELL:+55 11 98765-4321\r\n"
            "END:VCARD\r\n"
            "BEGIN:VCARD\r\n"
            "VERSION:3.0\r\n"
            "N:Mendes;Carla;;;\r\n"
            "TEL;TYPE=CELL:+55 21 99999-0202\r\n"
            "TEL;TYPE=HOME:2133334444\r\n"
            "END:VCARD\r\n"
        )
        contacts = bt_phone.parse_vcards(vcf)
        self.assertEqual(len(contacts), 3)
        self.assertEqual(contacts[0]["name"], "Carla Mendes")
        self.assertEqual(contacts[2]["name"], "João da Silva")
        self.assertEqual(contacts[2]["number"], "+55 11 98765-4321")

    def test_folded_lines_and_deduplication(self):
        vcf = (
            "BEGIN:VCARD\n"
            "VERSION:3.0\n"
            "FN:AmorSaúde\n"
            "  Odontologia\n"
            "TEL:+5528999749755\n"
            "TEL:+55 28 99974-9755\n"
            "END:VCARD\n"
        )
        contacts = bt_phone.parse_vcards(vcf)
        self.assertEqual(len(contacts), 1)
        self.assertEqual(contacts[0]["name"], "AmorSaúde Odontologia")


class TestParseCallHistoryVcards(unittest.TestCase):
    def test_dialed_received_and_missed(self):
        vcf = (
            "BEGIN:VCARD\n"
            "VERSION:3.0\n"
            "FN:Alex Silva\n"
            "TEL:+5511999990101\n"
            "X-IRMC-CALL-DATETIME;TYPE=DIALED:20261209T220349\n"
            "END:VCARD\n"
            "BEGIN:VCARD\n"
            "VERSION:3.0\n"
            "N:Costa;Bruno;;;\n"
            "TEL:+5511999990102\n"
            "X-IRMC-CALL-DATETIME;TYPE=RECEIVED:20261209T154025\n"
            "END:VCARD\n"
            "BEGIN:VCARD\n"
            "VERSION:3.0\n"
            "TEL:+5511999990999\n"
            "X-IRMC-CALL-DATETIME;TYPE=MISSED:20261207T201125\n"
            "END:VCARD\n"
        )
        entries = bt_phone.parse_call_history_vcards(vcf)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0]["direction"], "Efetuada")
        self.assertEqual(entries[0]["time"], "09/12 22:03")
        self.assertEqual(entries[1]["name"], "Bruno Costa")
        self.assertEqual(entries[1]["direction"], "Recebida")
        self.assertEqual(entries[2]["name"], "")
        self.assertEqual(entries[2]["direction"], "Perdida")
        self.assertEqual(entries[2]["time"], "07/12 20:11")


class TestI18n(unittest.TestCase):
    def test_pt_en_es_have_identical_keys(self):
        pt_keys = set(bt_phone.TRANSLATIONS["pt"].keys())
        en_keys = set(bt_phone.TRANSLATIONS["en"].keys())
        es_keys = set(bt_phone.TRANSLATIONS["es"].keys())
        self.assertEqual(pt_keys, en_keys)
        self.assertEqual(pt_keys, es_keys)
        for lang in ("pt", "en", "es"):
            for key in pt_keys:
                self.assertTrue(
                    bt_phone.TRANSLATIONS[lang][key].strip(),
                    f"Empty {lang} key: {key}",
                )

    def test_detect_language(self):
        self.assertEqual(bt_phone.detect_language([], {"LANG": "pt_BR.UTF-8"}), "pt")
        self.assertEqual(bt_phone.detect_language([], {"LANG": "en_US.UTF-8"}), "en")
        self.assertEqual(bt_phone.detect_language([], {"LANG": "es_ES.UTF-8"}), "es")
        self.assertEqual(bt_phone.detect_language([], {"LANG": "es_MX.UTF-8"}), "es")
        self.assertEqual(bt_phone.detect_language([], {"LANG": "de_DE.UTF-8"}), "en")
        self.assertEqual(bt_phone.detect_language(["--lang=en"], {"LANG": "pt_BR.UTF-8"}), "en")
        self.assertEqual(bt_phone.detect_language(["--lang=es"], {"LANG": "pt_BR.UTF-8"}), "es")
        self.assertEqual(bt_phone.detect_language(["--lang", "pt"], {"LANG": "en_US.UTF-8"}), "pt")


class TestRingtoneAndSettings(unittest.TestCase):
    def test_generate_builtin_ringtone_wav(self):
        import tempfile
        import wave

        with tempfile.TemporaryDirectory() as td:
            for preset in ("classic", "gentle", "modern", "digital"):
                wav_path = Path(td) / f"{preset}.wav"
                bt_phone.generate_builtin_ringtone_wav(preset, wav_path)
                self.assertTrue(wav_path.exists())
                with wave.open(str(wav_path), "rb") as wf:
                    self.assertEqual(wf.getnchannels(), 1)
                    self.assertGreater(wf.getnframes(), 1000)

    def test_clear_temp_reset_and_uninstall(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            cfg_dir = Path(td) / "cfg"
            legacy_dir = Path(td) / "legacy"
            tmp_dir = Path(td) / "tmp"
            menu_file = Path(td) / "bt-phone.desktop"
            autostart_file = Path(td) / "autostart.desktop"
            icon_file = Path(td) / "bt-phone.svg"
            cfg_file = cfg_dir / "settings.json"

            legacy_dir.mkdir()
            tmp_dir.mkdir()
            wav_tmp = tmp_dir / "bt-phone-ringtone-classic.wav"
            pbap_tmp = tmp_dir / "bt-phone-pbap-123"
            pbap_tmp.mkdir()
            wav_tmp.write_bytes(b"RIFF")
            menu_file.write_text("[Desktop Entry]\n", encoding="utf-8")
            autostart_file.write_text("[Desktop Entry]\n", encoding="utf-8")
            icon_file.write_text("<svg/>", encoding="utf-8")

            bt_phone.save_settings({"ringtone_enabled": False, "ringtone_volume": 55}, cfg_file)
            loaded = bt_phone.load_settings(cfg_file)
            self.assertFalse(loaded["ringtone_enabled"])
            self.assertEqual(loaded["ringtone_volume"], 55)

            # 1) Limpar apenas temporários deve preservar configurações
            tmp_removed = bt_phone.clear_temp_files(tmp_dir=tmp_dir, appimage_path="")
            self.assertEqual(len(tmp_removed), 2)
            self.assertFalse(wav_tmp.exists())
            self.assertFalse(pbap_tmp.exists())
            self.assertTrue(cfg_file.exists())

            # 2) Reset de configurações apaga cfg/legacy mas preserva atalhos
            cfg_removed = bt_phone.reset_settings_data(cfg_dir, legacy_dir)
            self.assertEqual(len(cfg_removed), 2)
            self.assertFalse(cfg_dir.exists())
            self.assertFalse(legacy_dir.exists())
            self.assertTrue(menu_file.exists())

            # 3) Desinstalação completa apaga tudo (temporários, cfg, atalhos e ícone)
            bt_phone.save_settings({"ringtone_volume": 70}, cfg_file)
            wav_tmp.write_bytes(b"RIFF")
            uninst_removed = bt_phone.uninstall_app_files(
                settings_dir=cfg_dir,
                legacy_dir=legacy_dir,
                tmp_dir=tmp_dir,
                extra_files=[menu_file, autostart_file, icon_file],
                appimage_path="",
            )
            self.assertGreaterEqual(len(uninst_removed), 5)
            self.assertFalse(cfg_dir.exists())
            self.assertFalse(wav_tmp.exists())
            self.assertFalse(menu_file.exists())
            self.assertFalse(autostart_file.exists())
            self.assertFalse(icon_file.exists())

    def test_clear_temp_skips_symlinks_and_safe_appimage_check(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            victim = td_path / "important.txt"
            victim.write_text("keep me", encoding="utf-8")
            symlink_wav = td_path / "bt-phone-ringtone-evil.wav"
            os.symlink(victim, symlink_wav)

            removed = bt_phone.clear_temp_files(tmp_dir=td_path, appimage_path="")
            self.assertEqual(removed, [])
            self.assertTrue(victim.exists())
            self.assertTrue(symlink_wav.is_symlink())

            # get_safe_appimage_path checks
            fake_txt = td_path / "BT-Phone.AppImage"
            fake_txt.write_text("not elf", encoding="utf-8")
            self.assertIsNone(bt_phone.get_safe_appimage_path(str(fake_txt)))

            real_elf = td_path / "BT-Phone-x86_64.AppImage"
            real_elf.write_bytes(b"\x7fELF" + b"\x00" * 32)
            self.assertEqual(
                bt_phone.get_safe_appimage_path(str(real_elf)),
                real_elf.resolve(),
            )

            symlink_ai = td_path / "link.AppImage"
            os.symlink(real_elf, symlink_ai)
            self.assertIsNone(bt_phone.get_safe_appimage_path(str(symlink_ai)))
            self.assertIsNone(bt_phone.get_safe_appimage_path(""))

    def test_autostart_and_diagnostics_report(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            desktop = Path(td) / "bt-phone.desktop"
            self.assertFalse(bt_phone.is_autostart_enabled(desktop))
            bt_phone.set_autostart_enabled(True, desktop, exec_cmd="/usr/bin/bt-phone --minimized")
            self.assertTrue(bt_phone.is_autostart_enabled(desktop))
            content = desktop.read_text(encoding="utf-8")
            self.assertIn("--minimized", content)
            bt_phone.set_autostart_enabled(False, desktop)
            self.assertFalse(bt_phone.is_autostart_enabled(desktop))

        report = bt_phone.format_diagnostics_report([
            {"name": "PipeWire Telephony", "status": "ok", "detail": "PrivatePhoneName", "fix": ""},
            {"name": "BlueZ OBEX", "status": "warn", "detail": "+5511999990000", "fix": ""},
        ])
        self.assertIn(f"BT Phone: v{bt_phone.APP_VERSION}", report)
        self.assertIn("[OK] Check #1: PipeWire Telephony", report)
        self.assertIn("[WARN] Check #2: BlueZ OBEX", report)
        self.assertNotIn("PrivatePhoneName", report)
        self.assertNotIn("+5511999990000", report)


class TestV170FeaturesAndRegressions(unittest.TestCase):
    def test_sanitize_dial_number(self):
        self.assertEqual(bt_phone.sanitize_dial_number("+55 (11) 99999-1234"), "+5511999991234")
        self.assertEqual(bt_phone.sanitize_dial_number("Tel: 0800.123.4567 *1#"), "08001234567*1#")
        self.assertEqual(bt_phone.sanitize_dial_number("abc ---"), "")
        self.assertEqual(bt_phone.sanitize_dial_number(""), "")

    def test_format_status_connected_with_and_without_battery(self):
        bt_phone.set_language("pt")
        self.assertEqual(
            bt_phone.format_status_connected("Galaxy S23 FE", 82),
            "Galaxy S23 FE • 🔋 82%",
        )
        self.assertEqual(
            bt_phone.format_status_connected("Galaxy S23 FE", None),
            "Conectado: Galaxy S23 FE",
        )
        self.assertEqual(
            bt_phone.format_status_connected("Galaxy S23 FE", -1),
            "Conectado: Galaxy S23 FE",
        )

    def test_kdeconnect_ping_passes_string_argument_regression(self):
        """Regression: KDE Connect overloads sendPing() / sendPing(s); must pass 1 string arg."""
        calls = []

        class FakeBus:
            def get_object(self, bus_name, obj_path):
                return (bus_name, obj_path)

        class FakeInterface:
            def __init__(self, obj, iface):
                self.obj = obj
                self.iface = iface

            def sendPing(self, *args):
                calls.append((self.iface, args))

            def shareText(self, *args):
                calls.append((self.iface, "shareText", args))

            def shareUrl(self, *args):
                calls.append((self.iface, "shareUrl", args))

        orig_iface = getattr(bt_phone.dbus, "Interface", None)
        orig_str = getattr(bt_phone.dbus, "String", None)
        bt_phone.dbus.Interface = FakeInterface
        bt_phone.dbus.String = lambda s: f"DBUS_STR:{s}"
        try:
            client = bt_phone.KDEConnectClient(FakeBus())
            client.ping("dev123")
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][0], "org.kde.kdeconnect.device.ping")
            self.assertEqual(len(calls[0][1]), 1)
            self.assertEqual(calls[0][1][0], "DBUS_STR:Ping!")

            client.share_text("dev123", "https://example.com")
            self.assertEqual(calls[1], ("org.kde.kdeconnect.device.share", "shareText", ("DBUS_STR:https://example.com",)))
        finally:
            if orig_iface is not None:
                bt_phone.dbus.Interface = orig_iface
            if orig_str is not None:
                bt_phone.dbus.String = orig_str

    def test_primary_gateway_multi_phone_selection(self):
        backend = bt_phone.TelephonyBackend.__new__(bt_phone.TelephonyBackend)
        backend.gateways = {
            "/gw/1": {"address": "AA:BB:CC:DD:EE:01", "name": "Phone A"},
            "/gw/2": {"address": "AA:BB:CC:DD:EE:02", "name": "Phone B"},
        }
        backend._selected_gateway = None
        self.assertEqual(backend.primary_gateway(), "/gw/1")
        backend._selected_gateway = "/gw/2"
        self.assertEqual(backend.primary_gateway(), "/gw/2")
        # Se o selecionado desconectar, cai para o restante
        backend.gateways.pop("/gw/2")
        self.assertEqual(backend.primary_gateway(), "/gw/1")

    def test_global_shortcuts_default_disabled(self):
        self.assertFalse(bt_phone.DEFAULT_SETTINGS["global_shortcuts_enabled"])

    def test_auto_check_updates_default_enabled(self):
        self.assertTrue(bt_phone.DEFAULT_SETTINGS["auto_check_updates"])

    def test_select_release_assets_by_architecture(self):
        assets = [
            {
                "name": "BT-Phone-aarch64.AppImage",
                "browser_download_url": "https://example.com/BT-Phone-aarch64.AppImage",
            },
            {
                "name": "BT-Phone-aarch64.AppImage.sha256",
                "browser_download_url": "https://example.com/BT-Phone-aarch64.AppImage.sha256",
            },
            {
                "name": "BT-Phone-x86_64.AppImage",
                "browser_download_url": "https://example.com/BT-Phone-x86_64.AppImage",
            },
            {
                "name": "BT-Phone-x86_64.AppImage.sha256",
                "browser_download_url": "https://example.com/BT-Phone-x86_64.AppImage.sha256",
            },
        ]
        url_x64, sha_x64 = bt_phone.select_release_assets(assets, arch="x86_64")
        self.assertTrue(url_x64.endswith("BT-Phone-x86_64.AppImage"))
        self.assertTrue(sha_x64.endswith("BT-Phone-x86_64.AppImage.sha256"))

        url_arm, sha_arm = bt_phone.select_release_assets(assets, arch="arm64")
        self.assertTrue(url_arm.endswith("BT-Phone-aarch64.AppImage"))
        self.assertTrue(sha_arm.endswith("BT-Phone-aarch64.AppImage.sha256"))

        # Não deve escolher binário x86_64 num sistema aarch64 se só houver x86_64
        only_x64 = assets[2:]
        url_mismatch, _ = bt_phone.select_release_assets(only_x64, arch="aarch64")
        self.assertEqual(url_mismatch, "")

    def test_notification_actions_dispatch(self):
        actions_called = []

        class FakeBackend:
            def answer(self, path):
                actions_called.append(("answer", path))

            def hangup(self, path):
                actions_called.append(("hangup", path))

            def dial(self, number):
                actions_called.append(("dial", number))

        app = bt_phone.BTPhoneApp.__new__(bt_phone.BTPhoneApp)
        app.backend = FakeBackend()
        app._notif_actions = {}
        app._incoming_notif_ids = {}

        app._remember_notif_action(10, "incoming", "/call/1")
        app._incoming_notif_ids["/call/1"] = 10
        app._on_notification_action(10, "answer")
        self.assertEqual(actions_called[-1], ("answer", "/call/1"))
        self.assertNotIn("/call/1", app._incoming_notif_ids)

        app._remember_notif_action(11, "incoming", "/call/2")
        app._on_notification_action(11, "reject")
        self.assertEqual(actions_called[-1], ("hangup", "/call/2"))

        app._remember_notif_action(12, "missed", "+5511999990101")
        app._on_notification_action(12, "callback")
        self.assertEqual(actions_called[-1], ("dial", "+5511999990101"))


if __name__ == "__main__":
    unittest.main()
