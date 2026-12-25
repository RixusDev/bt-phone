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
                "QGridLayout", "QHBoxLayout", "QLabel", "QLineEdit", "QListWidget",
                "QListWidgetItem", "QMainWindow", "QMenu", "QMessageBox", "QPushButton",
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
    def test_pt_and_en_have_identical_keys(self):
        pt_keys = set(bt_phone.TRANSLATIONS["pt"].keys())
        en_keys = set(bt_phone.TRANSLATIONS["en"].keys())
        self.assertEqual(pt_keys, en_keys)
        for key in pt_keys:
            self.assertTrue(bt_phone.TRANSLATIONS["pt"][key].strip(), f"Empty pt key: {key}")
            self.assertTrue(bt_phone.TRANSLATIONS["en"][key].strip(), f"Empty en key: {key}")

    def test_detect_language(self):
        self.assertEqual(bt_phone.detect_language([], {"LANG": "pt_BR.UTF-8"}), "pt")
        self.assertEqual(bt_phone.detect_language([], {"LANG": "en_US.UTF-8"}), "en")
        self.assertEqual(bt_phone.detect_language([], {"LANG": "de_DE.UTF-8"}), "en")
        self.assertEqual(bt_phone.detect_language(["--lang=en"], {"LANG": "pt_BR.UTF-8"}), "en")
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

    def test_settings_save_load_and_wipe(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            cfg_dir = Path(td) / "cfg"
            legacy_dir = Path(td) / "legacy"
            tmp_dir = Path(td) / "tmp"
            cfg_file = cfg_dir / "settings.json"
            legacy_dir.mkdir()
            tmp_dir.mkdir()
            (tmp_dir / "bt-phone-ringtone-classic.wav").write_bytes(b"RIFF")

            bt_phone.save_settings({"ringtone_enabled": False, "ringtone_volume": 55}, cfg_file)
            loaded = bt_phone.load_settings(cfg_file)
            self.assertFalse(loaded["ringtone_enabled"])
            self.assertEqual(loaded["ringtone_volume"], 55)

            removed = bt_phone.wipe_app_data(cfg_dir, legacy_dir, tmp_dir)
            self.assertGreaterEqual(len(removed), 3)
            self.assertFalse(cfg_dir.exists())
            self.assertFalse(legacy_dir.exists())
            self.assertFalse((tmp_dir / "bt-phone-ringtone-classic.wav").exists())


if __name__ == "__main__":
    unittest.main()
