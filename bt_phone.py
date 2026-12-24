#!/usr/bin/env python3
"""
BT Phone - Discador e gerenciador de chamadas Bluetooth (HFP + PBAP) para PipeWire.
Conecta-se nativamente ao serviço D-Bus org.pipewire.Telephony (WirePlumber/PipeWire)
e busca contatos + histórico de chamadas em memória via org.bluez.obex (PBAP)
enquanto o celular está conectado — sem gravar dados pessoais no disco.
"""

import hashlib
import hmac
import json
import os
import quopri
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import dbus
import dbus.mainloop.glib
from PyQt6.QtCore import QByteArray, QObject, QPointF, QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QPushButton,
    QSizePolicy,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "BT Phone"
APP_VERSION = "1.2.0"
GITHUB_REPO = "RixusDev/bt-phone"
GITHUB_API_LATEST = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
SERVER_NAME = "bt-phone-single-instance-v1"
TELEPHONY_BUS_NAME = "org.pipewire.Telephony"
TELEPHONY_ROOT_PATH = "/org/pipewire/Telephony"
IFACE_OBJ_MGR = "org.freedesktop.DBus.ObjectManager"
IFACE_PROPS = "org.freedesktop.DBus.Properties"
IFACE_AG = "org.pipewire.Telephony.AudioGateway1"
IFACE_AG_TRANSPORT = "org.pipewire.Telephony.AudioGatewayTransport1"
IFACE_CALL = "org.pipewire.Telephony.Call1"


DARK_STYLESHEET = """
QWidget {
    background-color: #1b1e24;
    color: #eff1f5;
    font-family: "Noto Sans", "Inter", "Sans Serif";
    font-size: 13px;
}
QMainWindow, QDialog {
    background-color: #1b1e24;
}
QFrame#card {
    background-color: #242832;
    border: 1px solid #323846;
    border-radius: 12px;
}
QFrame#statusBar {
    background-color: #242832;
    border: 1px solid #323846;
    border-radius: 10px;
}
QFrame#updateBar {
    background-color: #172554;
    border: 1px solid #2563eb;
    border-radius: 10px;
}
QFrame#updateDoneBar {
    background-color: #14532d;
    border: 1px solid #22c55e;
    border-radius: 10px;
}
QLineEdit#numberInput {
    background-color: #14171c;
    border: 1px solid #323846;
    border-radius: 10px;
    padding: 10px 14px;
    font-size: 22px;
    font-weight: 600;
    color: #ffffff;
    selection-background-color: #1e88e5;
}
QLineEdit#numberInput:focus {
    border: 1px solid #3b82f6;
}
QLineEdit#searchInput {
    background-color: #14171c;
    border: 1px solid #323846;
    border-radius: 8px;
    padding: 7px 10px;
    font-size: 13px;
    color: #ffffff;
}
QLineEdit#searchInput:focus {
    border: 1px solid #3b82f6;
}
QPushButton {
    background-color: #2b303c;
    color: #eff1f5;
    border: 1px solid #3a4152;
    border-radius: 10px;
    padding: 8px 12px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #353c4a;
}
QPushButton:pressed {
    background-color: #222630;
}
QPushButton:disabled {
    background-color: #20232b;
    color: #6b7280;
    border-color: #2a2f3a;
}
QPushButton#digitBtn {
    background-color: #252a34;
    border: 1px solid #343b4a;
    border-radius: 12px;
    font-size: 19px;
    font-weight: 600;
    min-height: 48px;
}
QPushButton#digitBtn:hover {
    background-color: #303746;
    border-color: #465066;
}
QPushButton#digitBtn:pressed {
    background-color: #1e88e5;
    color: #ffffff;
}
QPushButton#callBtn {
    background-color: #22c55e;
    color: #052e16;
    border: none;
    border-radius: 12px;
    font-size: 15px;
    font-weight: 700;
    min-height: 44px;
}
QPushButton#callBtn:hover {
    background-color: #16a34a;
    color: #ffffff;
}
QPushButton#callBtn:disabled {
    background-color: #1f3327;
    color: #527962;
}
QPushButton#hangupBtn {
    background-color: #ef4444;
    color: #ffffff;
    border: none;
    border-radius: 12px;
    font-size: 15px;
    font-weight: 700;
    min-height: 44px;
}
QPushButton#hangupBtn:hover {
    background-color: #dc2626;
}
QPushButton#muteBtnActive {
    background-color: #f59e0b;
    color: #1c1917;
    border: none;
    border-radius: 10px;
    font-weight: 700;
}
QPushButton#linkBtn {
    background-color: #1e3a5f;
    color: #93c5fd;
    border: 1px solid #2563eb;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 12px;
}
QPushButton#linkBtn:hover {
    background-color: #2563eb;
    color: #ffffff;
}
QTabWidget::pane {
    border: none;
    background: transparent;
}
QTabBar::tab {
    background-color: #242832;
    color: #9ca3af;
    padding: 8px 14px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    margin-right: 4px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #2f3644;
    color: #ffffff;
}
QListWidget {
    background-color: #14171c;
    border: 1px solid #323846;
    border-radius: 10px;
    padding: 4px;
}
QListWidget::item {
    padding: 8px 10px;
    border-radius: 6px;
}
QListWidget::item:hover {
    background-color: #242832;
}
QListWidget::item:selected {
    background-color: #1e3a5f;
    color: #ffffff;
}
"""


def make_phone_icon(color_hex: str = "#1e88e5", badge_hex: str | None = None) -> QIcon:
    """Gera um ícone limpo em memória (usado na bandeja e na janela)."""
    app_dir = Path(__file__).resolve().parent
    svg_path = app_dir / "icon.svg"
    if badge_hex is None and svg_path.exists():
        icon = QIcon(str(svg_path))
        if not icon.isNull():
            return icon

    size = 64
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    p.setBrush(QColor(color_hex))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(4, 4, size - 8, size - 8, 16, 16)

    p.setPen(QColor("#ffffff"))
    font = QFont("Sans Serif", 28, QFont.Weight.Bold)
    p.setFont(font)
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, "📞")

    if badge_hex:
        p.setBrush(QColor(badge_hex))
        p.setPen(QColor("#1b1e24"))
        p.drawEllipse(size - 20, 4, 16, 16)

    p.end()
    return QIcon(pm)


def make_backspace_icon(color_hex: str = "#eff1f5") -> QIcon:
    """Desenha um ícone vetorial nítido de apagar (backspace) sem depender de fonte."""
    size = 32
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    pen = QPen(QColor(color_hex), 2.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    poly = QPolygonF([
        QPointF(11.0, 8.0),
        QPointF(27.0, 8.0),
        QPointF(27.0, 24.0),
        QPointF(11.0, 24.0),
        QPointF(4.5, 16.0),
    ])
    p.drawPolygon(poly)

    # X interno centralizado
    p.drawLine(QPointF(15.5, 12.5), QPointF(22.5, 19.5))
    p.drawLine(QPointF(22.5, 12.5), QPointF(15.5, 19.5))
    p.end()
    return QIcon(pm)


def parse_version(tag: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", tag or "")
    return tuple(int(n) for n in nums) if nums else (0,)


def parse_sha256_text(text: str, expected_filename: str = "") -> str:
    """Extrai um hash SHA-256 (64 hex) de um arquivo .sha256 ou SHA256SUMS."""
    fallback = ""
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([0-9a-fA-F]{64})(?:\s+\*?(.+))?$", line)
        if not m:
            continue
        digest = m.group(1).lower()
        fname = (m.group(2) or "").strip()
        if expected_filename and fname:
            if os.path.basename(fname) == os.path.basename(expected_filename):
                return digest
        if not fallback:
            fallback = digest
    return fallback


class UpdateCheckerThread(QThread):
    """Verifica no GitHub se existe uma release mais recente que APP_VERSION."""

    update_available = pyqtSignal(str, str, str, str)  # (tag, download_url, sha256_url, html_url)
    up_to_date = pyqtSignal(str)
    check_failed = pyqtSignal(str)

    def run(self) -> None:
        try:
            req = urllib.request.Request(
                GITHUB_API_LATEST,
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": f"BT-Phone/{APP_VERSION}",
                },
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))

            tag = str(data.get("tag_name") or "").strip()
            html_url = str(data.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases")
            if not tag:
                self.up_to_date.emit(APP_VERSION)
                return

            if parse_version(tag) > parse_version(APP_VERSION):
                download_url = ""
                sha256_url = ""
                for asset in data.get("assets") or []:
                    name = str(asset.get("name") or "")
                    low = name.lower()
                    url = str(asset.get("browser_download_url") or "")
                    if low.endswith(".appimage"):
                        download_url = url
                    elif low.endswith(".sha256") or "sha256" in low:
                        sha256_url = url
                self.update_available.emit(tag, download_url, sha256_url, html_url)
            else:
                self.up_to_date.emit(APP_VERSION)
        except Exception as e:
            self.check_failed.emit(str(e))


class UpdateDownloaderThread(QThread):
    """Baixa a nova versão do GitHub, valida SHA-256 e substitui o AppImage atomicamente."""

    progress = pyqtSignal(int)
    finished_ok = pyqtSignal(str)  # tag_name
    finished_err = pyqtSignal(str)

    def __init__(self, tag_name: str, download_url: str, sha256_url: str = "", parent=None):
        super().__init__(parent)
        self.tag_name = tag_name
        self.download_url = download_url
        self.sha256_url = sha256_url

    def _fetch_expected_sha256(self, expected_filename: str) -> str:
        if not self.sha256_url:
            return ""
        req = urllib.request.Request(
            self.sha256_url,
            headers={"User-Agent": f"BT-Phone/{APP_VERSION}"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            txt = resp.read().decode("utf-8", errors="replace")
        return parse_sha256_text(txt, expected_filename)

    def run(self) -> None:
        appimage_path = os.environ.get("APPIMAGE")
        tmp_target = None
        try:
            if appimage_path and self.download_url:
                target = Path(appimage_path).resolve()
                url = self.download_url
                expect_elf = True
                expected_name = os.path.basename(url.split("?", 1)[0])
                expected_sha = self._fetch_expected_sha256(expected_name)
                if not expected_sha:
                    raise RuntimeError(
                        "Checksum SHA-256 não encontrado nesta release. Atualização cancelada por segurança."
                    )
            else:
                target = Path(__file__).resolve()
                url = f"https://raw.githubusercontent.com/{GITHUB_REPO}/{self.tag_name}/bt_phone.py"
                expect_elf = False
                expected_sha = ""

            tmp_target = target.with_name(target.name + ".update.tmp")
            req = urllib.request.Request(
                url,
                headers={"User-Agent": f"BT-Phone/{APP_VERSION}"},
            )
            hasher = hashlib.sha256()
            with urllib.request.urlopen(req, timeout=60) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                downloaded = 0
                with open(tmp_target, "wb") as out:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)
                        hasher.update(chunk)
                        downloaded += len(chunk)
                        if total > 0:
                            self.progress.emit(min(99, int(downloaded * 100 / total)))

            if expect_elf:
                with open(tmp_target, "rb") as f:
                    magic = f.read(4)
                if magic != b"\x7fELF":
                    raise RuntimeError("Arquivo baixado não é um AppImage válido.")
                actual_sha = hasher.hexdigest().lower()
                if not hmac.compare_digest(actual_sha, expected_sha):
                    raise RuntimeError(
                        "Verificação SHA-256 falhou! O arquivo baixado não confere com a release."
                    )
            else:
                if tmp_target.stat().st_size < 1000:
                    raise RuntimeError("Arquivo bt_phone.py baixado parece incompleto.")

            os.chmod(tmp_target, 0o755)
            os.replace(tmp_target, target)
            tmp_target = None
            self.progress.emit(100)
            self.finished_ok.emit(self.tag_name)
        except Exception as e:
            if tmp_target:
                try:
                    tmp_target.unlink(missing_ok=True)
                except Exception:
                    pass
            self.finished_err.emit(f"Falha ao atualizar: {e}")


def normalize_phone_key(number: str) -> str:
    """Extrai os últimos 8-9 dígitos para casar números com/sem DDI/DDD."""
    digits = re.sub(r"\D", "", number or "")
    if len(digits) >= 9:
        return digits[-9:]
    return digits


def decode_vcard_value(params: str, value: str) -> str:
    """Decodifica valores vCard 2.1/3.0 incluindo QUOTED-PRINTABLE UTF-8."""
    upper_params = params.upper()
    if "QUOTED-PRINTABLE" in upper_params:
        try:
            raw = quopri.decodestring(value.encode("latin-1", errors="ignore"))
            return raw.decode("utf-8", errors="replace").strip()
        except Exception:
            return value.strip()
    return value.replace(r"\,", ",").replace(r"\;", ";").replace(r"\n", " ").strip()


def _unfold_vcard_lines(vcf_text: str) -> list[str]:
    raw_lines = vcf_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    lines: list[str] = []
    for line in raw_lines:
        if not lines:
            lines.append(line)
            continue
        if line.startswith((" ", "\t")):
            lines[-1] += line[1:]
        elif lines[-1].endswith("=") and "QUOTED-PRINTABLE" in lines[-1].upper():
            lines[-1] = lines[-1][:-1] + line
        else:
            lines.append(line)
    return lines


def parse_vcards(vcf_text: str) -> list[dict]:
    """Faz parse de vCard PBAP (pb) em uma lista de {'name': ..., 'number': ...}."""
    lines = _unfold_vcard_lines(vcf_text)
    contacts: list[dict] = []
    seen: set[tuple[str, str]] = set()
    in_card = False
    fn_name = ""
    n_name = ""
    numbers: list[str] = []

    for line in lines:
        up = line.upper().strip()
        if up == "BEGIN:VCARD":
            in_card = True
            fn_name = ""
            n_name = ""
            numbers = []
            continue
        if up == "END:VCARD":
            if in_card:
                display_name = fn_name or n_name
                for num in numbers:
                    clean_num = num.strip()
                    if not clean_num:
                        continue
                    label_name = display_name or clean_num
                    key = (label_name.lower(), re.sub(r"\D", "", clean_num))
                    if key not in seen:
                        seen.add(key)
                        contacts.append({"name": label_name, "number": clean_num})
            in_card = False
            continue
        if not in_card or ":" not in line:
            continue

        header, value = line.split(":", 1)
        prop_parts = header.split(";")
        prop_name = prop_parts[0].upper().strip()
        params = ";".join(prop_parts[1:])

        if prop_name == "FN":
            decoded = decode_vcard_value(params, value)
            if decoded:
                fn_name = decoded
        elif prop_name == "N" and not n_name:
            decoded = decode_vcard_value(params, value)
            parts = [p.strip() for p in decoded.split(";") if p.strip()]
            if len(parts) >= 2:
                n_name = f"{parts[1]} {parts[0]}".strip()
            elif parts:
                n_name = parts[0]
        elif prop_name == "TEL":
            tel = decode_vcard_value(params, value)
            tel = re.sub(r"[^0-9+*#()\- ]", "", tel).strip()
            if tel:
                numbers.append(tel)

    contacts.sort(key=lambda c: (c["name"].lower(), c["number"]))
    return contacts


def parse_call_history_vcards(vcf_text: str) -> list[dict]:
    """Faz parse de vCard PBAP (cch) em lista de chamadas recentes do celular."""
    lines = _unfold_vcard_lines(vcf_text)
    entries: list[dict] = []
    in_card = False
    fn_name = ""
    n_name = ""
    number = ""
    direction = "Chamada"
    call_time = ""

    for line in lines:
        up = line.upper().strip()
        if up == "BEGIN:VCARD":
            in_card = True
            fn_name = ""
            n_name = ""
            number = ""
            direction = "Chamada"
            call_time = ""
            continue
        if up == "END:VCARD":
            if in_card and (number or fn_name or n_name):
                entries.append(
                    {
                        "name": fn_name or n_name,
                        "number": number,
                        "direction": direction,
                        "time": call_time,
                    }
                )
            in_card = False
            continue
        if not in_card or ":" not in line:
            continue

        header, value = line.split(":", 1)
        prop_parts = header.split(";")
        prop_name = prop_parts[0].upper().strip()
        params = ";".join(prop_parts[1:])

        if prop_name == "FN":
            decoded = decode_vcard_value(params, value)
            if decoded:
                fn_name = decoded
        elif prop_name == "N" and not n_name:
            decoded = decode_vcard_value(params, value)
            parts = [p.strip() for p in decoded.split(";") if p.strip()]
            if len(parts) >= 2:
                n_name = f"{parts[1]} {parts[0]}".strip()
            elif parts:
                n_name = parts[0]
        elif prop_name == "TEL" and not number:
            tel = decode_vcard_value(params, value)
            tel = re.sub(r"[^0-9+*#()\- ]", "", tel).strip()
            if tel:
                number = tel
        elif prop_name == "X-IRMC-CALL-DATETIME":
            up_params = params.upper()
            if "DIALED" in up_params:
                direction = "Efetuada"
            elif "RECEIVED" in up_params:
                direction = "Recebida"
            elif "MISSED" in up_params:
                direction = "Perdida"
            raw_dt = value.strip()
            try:
                dt = datetime.strptime(raw_dt[:15], "%Y%m%dT%H%M%S")
                call_time = dt.strftime("%d/%m %H:%M")
            except Exception:
                call_time = raw_dt

    return entries


def _wait_obex_transfer(bus, transfer_path, initial_status: str) -> str:
    t_obj = bus.get_object("org.bluez.obex", transfer_path)
    t_props = dbus.Interface(t_obj, IFACE_PROPS)
    status = initial_status
    deadline = time.time() + 30
    while status in ("queued", "active") and time.time() < deadline:
        time.sleep(0.12)
        try:
            status = str(t_props.Get("org.bluez.obex.Transfer1", "Status"))
        except Exception:
            break
    return status


def fetch_pbap_sync(address: str) -> dict:
    """Executa em subprocesso isolado (sem threads/Qt) para evitar deadlock no libdbus."""
    bus = None
    client = None
    session_path = None
    try:
        bus = dbus.SessionBus()
        obex_obj = bus.get_object("org.bluez.obex", "/org/bluez/obex")
        client = dbus.Interface(obex_obj, "org.bluez.obex.Client1")
        session_path = client.CreateSession(
            dbus.String(address),
            dbus.Dictionary({"Target": dbus.String("pbap")}, signature="sv"),
            timeout=25,
        )
        pbap_obj = bus.get_object("org.bluez.obex", session_path)
        pbap = dbus.Interface(pbap_obj, "org.bluez.obex.PhonebookAccess1")

        contacts: list[dict] = []
        history: list[dict] = []

        with tempfile.TemporaryDirectory(prefix="bt-phone-pbap-") as tmpdir:
            # 1) Contatos (pb)
            pbap.Select(dbus.String("int"), dbus.String("pb"), timeout=15)
            pb_file = os.path.join(tmpdir, "contacts.vcf")
            tp, tprops = pbap.PullAll(
                dbus.String(pb_file),
                dbus.Dictionary(
                    {
                        "Format": dbus.String("vcard30"),
                        "Fields": dbus.Array(["FN", "N", "TEL"], signature="s"),
                    },
                    signature="sv",
                ),
                timeout=30,
            )
            status = _wait_obex_transfer(
                bus, tp, str(tprops.get("Status", "queued"))
            )
            if status == "error":
                raise RuntimeError("Falha ao transferir contatos do celular.")
            if os.path.exists(pb_file):
                contacts = parse_vcards(
                    Path(pb_file).read_text(encoding="utf-8", errors="replace")
                )

            # 2) Histórico combinado de chamadas (cch — últimas 50)
            try:
                pbap.Select(dbus.String("int"), dbus.String("cch"), timeout=15)
                cch_file = os.path.join(tmpdir, "history.vcf")
                tp2, tprops2 = pbap.PullAll(
                    dbus.String(cch_file),
                    dbus.Dictionary(
                        {
                            "Format": dbus.String("vcard30"),
                            "MaxListCount": dbus.UInt16(50),
                        },
                        signature="sv",
                    ),
                    timeout=30,
                )
                status2 = _wait_obex_transfer(
                    bus, tp2, str(tprops2.get("Status", "queued"))
                )
                if status2 != "error" and os.path.exists(cch_file):
                    history = parse_call_history_vcards(
                        Path(cch_file).read_text(encoding="utf-8", errors="replace")
                    )
            except Exception:
                history = []

        return {"ok": True, "contacts": contacts, "history": history}
    except Exception as e:
        msg = str(e)
        if (
            "Timed out" in msg
            or "NoReply" in msg
            or "Forbidden" in msg
            or "NotAuthorized" in msg
        ):
            host_name = socket.gethostname() or "seu PC"
            friendly = (
                "Acesso aos contatos não autorizado no celular.\n"
                f"No celular, abra Bluetooth → engrenagem de '{host_name}' → ative 'Acesso a contatos' e clique em Atualizar."
            )
        else:
            friendly = f"Não foi possível carregar dados do celular: {msg}"
        return {"ok": False, "error": friendly}
    finally:
        if client and session_path:
            try:
                client.RemoveSession(session_path)
            except Exception:
                pass


class PhonebookLoaderThread(QThread):
    """Dispara o subprocesso --pbap-fetch sem tocar no libdbus a partir de uma thread."""

    finished_ok = pyqtSignal(str, list, list)  # (address, contacts, history)
    finished_err = pyqtSignal(str, str)  # (address, error_msg)

    def __init__(self, address: str, parent=None):
        super().__init__(parent)
        self.address = address

    def run(self) -> None:
        try:
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--pbap-fetch", self.address],
                capture_output=True,
                text=True,
                timeout=65,
            )
            data = json.loads(proc.stdout.strip()) if proc.stdout.strip() else {}
            if data.get("ok"):
                self.finished_ok.emit(
                    self.address,
                    data.get("contacts", []),
                    data.get("history", []),
                )
            else:
                self.finished_err.emit(
                    self.address,
                    data.get("error") or "Não foi possível carregar dados do celular.",
                )
        except subprocess.TimeoutExpired:
            self.finished_err.emit(
                self.address,
                "Tempo esgotado ao ler contatos do celular. Clique em Atualizar para tentar novamente.",
            )
        except Exception as e:
            self.finished_err.emit(
                self.address,
                f"Não foi possível carregar dados do celular: {e}",
            )


def send_desktop_notification(title: str, body: str, urgency: int = 2) -> None:
    """Envia notificação nativa do KDE via org.freedesktop.Notifications."""
    try:
        bus = dbus.SessionBus()
        obj = bus.get_object(
            "org.freedesktop.Notifications", "/org/freedesktop/Notifications"
        )
        iface = dbus.Interface(obj, "org.freedesktop.Notifications")
        iface.Notify(
            APP_NAME,
            dbus.UInt32(0),
            "call-start",
            title,
            body,
            dbus.Array([], signature="s"),
            dbus.Dictionary({"urgency": dbus.Byte(urgency)}, signature="sv"),
            dbus.Int32(15000 if urgency == 2 else 5000),
        )
    except Exception:
        pass


def get_mic_muted() -> bool:
    try:
        out = subprocess.check_output(
            ["wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@"],
            text=True,
            timeout=2,
        )
        return "[MUTED]" in out
    except Exception:
        return False


def toggle_mic_mute() -> bool:
    try:
        subprocess.run(
            ["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"],
            check=False,
            timeout=2,
        )
    except Exception:
        pass
    return get_mic_muted()


def open_bluetooth_settings() -> None:
    for cmd in (
        ["kcmshell6", "kcm_bluetooth"],
        ["systemsettings", "kcm_bluetooth"],
        ["blueman-manager"],
    ):
        try:
            subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            return
        except FileNotFoundError:
            continue


class TelephonyBackend(QObject):
    """Gerencia a conexão D-Bus com org.pipewire.Telephony + contatos/histórico em memória."""

    gateways_changed = pyqtSignal(dict)
    calls_changed = pyqtSignal(dict)
    incoming_call = pyqtSignal(str, dict)
    error_occurred = pyqtSignal(str)
    contacts_changed = pyqtSignal(list, str)  # (contacts_list, status_message)
    history_changed = pyqtSignal(list, str)  # (history_list, status_message)
    transport_state_changed = pyqtSignal(str)  # "idle", "pending", "active"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.bus = dbus.SessionBus()
        self.sys_bus = None
        try:
            self.sys_bus = dbus.SystemBus()
        except Exception:
            pass

        self.gateways: dict[str, dict] = {}
        self.calls: dict[str, dict] = {}
        self._seen_incoming: set[str] = set()
        self.transport_state: str = "idle"
        self._pc_audio_requested: bool = False

        # Contatos e histórico 100% em memória (limpos ao desconectar)
        self.contacts: list[dict] = []
        self.history: list[dict] = []
        self._contacts_by_key: dict[str, str] = {}
        self._pbap_address: str | None = None
        self._pbap_thread: PhonebookLoaderThread | None = None

        self._setup_dbus_watchers()
        self.refresh_all()

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(5000)
        self._poll_timer.timeout.connect(self._soft_refresh)
        self._poll_timer.start()

    def _setup_dbus_watchers(self) -> None:
        self.bus.add_signal_receiver(
            self._on_interfaces_added,
            dbus_interface=IFACE_OBJ_MGR,
            signal_name="InterfacesAdded",
            bus_name=TELEPHONY_BUS_NAME,
            path_keyword="sender_path",
        )
        self.bus.add_signal_receiver(
            self._on_interfaces_removed,
            dbus_interface=IFACE_OBJ_MGR,
            signal_name="InterfacesRemoved",
            bus_name=TELEPHONY_BUS_NAME,
            path_keyword="sender_path",
        )
        self.bus.add_signal_receiver(
            self._on_properties_changed,
            dbus_interface=IFACE_PROPS,
            signal_name="PropertiesChanged",
            bus_name=TELEPHONY_BUS_NAME,
            path_keyword="obj_path",
        )
        self.bus.add_signal_receiver(
            self._on_name_owner_changed,
            dbus_interface="org.freedesktop.DBus",
            signal_name="NameOwnerChanged",
            arg0=TELEPHONY_BUS_NAME,
        )

    def _on_name_owner_changed(self, name, old_owner, new_owner) -> None:
        if new_owner:
            QTimer.singleShot(500, self.refresh_all)
        else:
            self.gateways.clear()
            self.calls.clear()
            self.clear_phonebook_data()
            self.gateways_changed.emit(dict(self.gateways))
            self.calls_changed.emit(dict(self.calls))

    def _lookup_bt_name(self, address: str) -> str:
        if not address or not self.sys_bus:
            return address or "Celular Bluetooth"
        try:
            obj = self.sys_bus.get_object("org.bluez", "/")
            mgr = dbus.Interface(obj, IFACE_OBJ_MGR)
            objects = mgr.GetManagedObjects()
            addr_up = address.upper()
            for _, ifaces in objects.items():
                dev = ifaces.get("org.bluez.Device1")
                if dev and str(dev.get("Address", "")).upper() == addr_up:
                    alias = str(dev.get("Alias") or dev.get("Name") or "")
                    if alias:
                        return alias
        except Exception:
            pass
        return address

    def lookup_contact_name(self, number: str) -> str:
        key = normalize_phone_key(number)
        if key and key in self._contacts_by_key:
            return self._contacts_by_key[key]
        return ""

    def clear_phonebook_data(
        self,
        contacts_msg: str = "Conecte um celular para ver os contatos.",
        history_msg: str = "Conecte um celular para ver o histórico de chamadas.",
    ) -> None:
        self.contacts = []
        self.history = []
        self._contacts_by_key = {}
        self._pbap_address = None
        self.contacts_changed.emit([], contacts_msg)
        self.history_changed.emit([], history_msg)

    def sync_phonebook(self, force: bool = False) -> None:
        gw_path = self.primary_gateway()
        if not gw_path:
            self.clear_phonebook_data()
            return
        address = self.gateways[gw_path].get("address", "")
        if not address:
            self.clear_phonebook_data()
            return

        if not force and self._pbap_address == address and (self.contacts or self.history):
            return

        if self._pbap_thread and self._pbap_thread.isRunning():
            return

        self._pbap_address = address
        self.contacts_changed.emit(self.contacts, "Carregando contatos do celular...")
        self.history_changed.emit(self.history, "Carregando histórico do celular...")

        thread = PhonebookLoaderThread(address, self)
        thread.finished_ok.connect(self._on_pbap_loaded)
        thread.finished_err.connect(self._on_pbap_error)
        self._pbap_thread = thread
        thread.start()

    def _on_pbap_loaded(self, address: str, contacts: list, history: list) -> None:
        gw_path = self.primary_gateway()
        if not gw_path or self.gateways[gw_path].get("address") != address:
            self.clear_phonebook_data()
            return

        self.contacts = contacts
        self._contacts_by_key = {}
        for c in contacts:
            key = normalize_phone_key(c.get("number", ""))
            if key and key not in self._contacts_by_key:
                self._contacts_by_key[key] = c.get("name", "")

        # Completa nomes faltantes no histórico usando os contatos carregados
        enriched_history = []
        for h in history:
            entry = dict(h)
            if not entry.get("name") and entry.get("number"):
                entry["name"] = self.lookup_contact_name(entry["number"])
            enriched_history.append(entry)
        self.history = enriched_history

        c_status = (
            f"{len(self.contacts)} contato(s) em memória"
            if self.contacts
            else "Nenhum contato encontrado no celular."
        )
        h_status = (
            f"{len(self.history)} chamada(s) recente(s) do celular em memória"
            if self.history
            else "Nenhuma chamada recente encontrada no celular."
        )
        self.contacts_changed.emit(list(self.contacts), c_status)
        self.history_changed.emit(list(self.history), h_status)

    def _on_pbap_error(self, address: str, err_msg: str) -> None:
        gw_path = self.primary_gateway()
        if not gw_path or self.gateways[gw_path].get("address") != address:
            self.clear_phonebook_data()
            return
        self.contacts = []
        self.history = []
        self._contacts_by_key = {}
        self.contacts_changed.emit([], err_msg)
        self.history_changed.emit([], err_msg)

    def _handle_gateway_change_for_pbap(self) -> None:
        gw_path = self.primary_gateway()
        if not gw_path:
            if self.contacts or self.history or self._pbap_address is not None:
                self.clear_phonebook_data()
            return
        addr = self.gateways[gw_path].get("address", "")
        if addr != self._pbap_address:
            self.clear_phonebook_data(
                "Carregando contatos do celular...",
                "Carregando histórico do celular...",
            )
            QTimer.singleShot(800, lambda: self.sync_phonebook(force=True))

    def _soft_refresh(self) -> None:
        try:
            self.refresh_all(emit_if_same=False)
        except Exception:
            pass

    def refresh_all(self, emit_if_same: bool = True) -> None:
        prev_gw = dict(self.gateways)
        prev_calls = dict(self.calls)
        new_gw: dict[str, dict] = {}
        new_calls: dict[str, dict] = {}

        try:
            root = self.bus.get_object(TELEPHONY_BUS_NAME, TELEPHONY_ROOT_PATH)
            mgr = dbus.Interface(root, IFACE_OBJ_MGR)
            managed = mgr.GetManagedObjects()
        except Exception:
            if emit_if_same or prev_gw or prev_calls:
                self.gateways.clear()
                self.calls.clear()
                self.clear_phonebook_data()
                self.gateways_changed.emit({})
                self.calls_changed.emit({})
            return

        for path, ifaces in managed.items():
            path_str = str(path)
            if IFACE_AG in ifaces:
                props = ifaces[IFACE_AG]
                addr = str(props.get("Address", ""))
                t_props = ifaces.get(IFACE_AG_TRANSPORT, {})
                t_state = str(t_props.get("State", "idle"))
                new_gw[path_str] = {
                    "address": addr,
                    "name": self._lookup_bt_name(addr),
                    "has_transport": IFACE_AG_TRANSPORT in ifaces,
                    "transport_state": t_state,
                }
                if not self._pc_audio_requested and not self.calls:
                    self._set_reject_sco(path_str, True)
            if IFACE_CALL in ifaces:
                new_calls[path_str] = self._parse_call_props(
                    path_str, ifaces[IFACE_CALL]
                )

        for gw_path in list(new_gw.keys()):
            try:
                gw_obj = self.bus.get_object(TELEPHONY_BUS_NAME, gw_path)
                gw_mgr = dbus.Interface(gw_obj, IFACE_OBJ_MGR)
                gw_managed = gw_mgr.GetManagedObjects()
                for c_path, c_ifaces in gw_managed.items():
                    c_path_str = str(c_path)
                    if IFACE_CALL in c_ifaces:
                        new_calls[c_path_str] = self._parse_call_props(
                            c_path_str, c_ifaces[IFACE_CALL]
                        )
            except Exception:
                pass

        self.gateways = new_gw
        self.calls = new_calls

        gw_primary = self.primary_gateway()
        new_t_state = (
            self.gateways[gw_primary].get("transport_state", "idle")
            if gw_primary
            else "idle"
        )
        if new_t_state != self.transport_state:
            self.transport_state = new_t_state
            self.transport_state_changed.emit(self.transport_state)

        if emit_if_same or self.gateways != prev_gw:
            self.gateways_changed.emit(dict(self.gateways))
            self._handle_gateway_change_for_pbap()
        if emit_if_same or self.calls != prev_calls:
            self.calls_changed.emit(dict(self.calls))
            if prev_calls and not self.calls and self.primary_gateway():
                self._on_all_calls_ended()
                QTimer.singleShot(2500, lambda: self.sync_phonebook(force=True))

        for c_path, c_info in self.calls.items():
            if c_info.get("state") in ("incoming", "waiting"):
                if c_path not in self._seen_incoming:
                    self._seen_incoming.add(c_path)
                    self.incoming_call.emit(c_path, c_info)

    def _parse_call_props(self, path: str, props: dict) -> dict:
        existing = self.calls.get(path, {})
        number = str(
            props.get(
                "LineIdentification",
                props.get("IncomingLine", existing.get("number", "")),
            )
        )
        name = str(props.get("Name", existing.get("name", "")))
        if not name and number:
            name = self.lookup_contact_name(number)
        return {
            "path": path,
            "number": number,
            "name": name,
            "state": str(props.get("State", existing.get("state", "unknown"))),
            "multiparty": bool(
                props.get("Multiparty", existing.get("multiparty", False))
            ),
            "started_at": existing.get("started_at"),
        }

    def _set_reject_sco(self, gw_path: str, reject: bool) -> None:
        try:
            obj = self.bus.get_object(TELEPHONY_BUS_NAME, gw_path)
            props = dbus.Interface(obj, IFACE_PROPS)
            current = bool(props.Get(IFACE_AG_TRANSPORT, "RejectSCO"))
            if current != reject:
                props.Set(IFACE_AG_TRANSPORT, "RejectSCO", dbus.Boolean(reject))
        except Exception:
            pass

    def _set_bt_card_profile(self, gw_path: str, profile: str) -> None:
        gw = self.gateways.get(gw_path)
        if not gw:
            return
        addr = gw.get("address", "")
        if not addr:
            return
        card_name = "bluez_card." + addr.upper().replace(":", "_")
        try:
            subprocess.run(
                ["pactl", "set-card-profile", card_name, profile],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=3,
            )
        except Exception:
            pass

    def route_audio_to_pc(self) -> None:
        """Libera SCO e puxa o áudio da chamada para o PC."""
        gw = self.primary_gateway()
        if not gw:
            return
        self._pc_audio_requested = True
        self._set_reject_sco(gw, False)
        self._set_bt_card_profile(gw, "audio-gateway")
        try:
            obj = self.bus.get_object(TELEPHONY_BUS_NAME, gw)
            transport = dbus.Interface(obj, IFACE_AG_TRANSPORT)
            transport.Activate()
        except Exception:
            pass
        QTimer.singleShot(400, lambda: self._retry_activate_if_needed(gw))

    def _retry_activate_if_needed(self, gw_path: str) -> None:
        if not self._pc_audio_requested or gw_path not in self.gateways:
            return
        if self.transport_state == "active":
            return
        try:
            self._set_reject_sco(gw_path, False)
            obj = self.bus.get_object(TELEPHONY_BUS_NAME, gw_path)
            transport = dbus.Interface(obj, IFACE_AG_TRANSPORT)
            transport.Activate()
        except Exception:
            pass

    def route_audio_to_phone(self) -> None:
        """Envia o áudio da chamada de volta para o celular, mantendo a ligação ativa."""
        gw = self.primary_gateway()
        if not gw:
            return
        self._pc_audio_requested = False
        self._set_reject_sco(gw, True)
        # Alterna rapidamente o perfil da placa para encerrar o SCO sem derrubar o HFP
        self._set_bt_card_profile(gw, "off")
        QTimer.singleShot(450, lambda: self._restore_gateway_profile_rejected(gw))

    def _restore_gateway_profile_rejected(self, gw_path: str) -> None:
        if gw_path not in self.gateways:
            return
        if not self._pc_audio_requested:
            self._set_reject_sco(gw_path, True)
        self._set_bt_card_profile(gw_path, "audio-gateway")

    def toggle_audio_route(self) -> None:
        if self.transport_state == "active":
            self.route_audio_to_phone()
        else:
            self.route_audio_to_pc()

    def _on_all_calls_ended(self) -> None:
        self._pc_audio_requested = False
        gw = self.primary_gateway()
        if gw:
            self._set_reject_sco(gw, True)
            self._set_bt_card_profile(gw, "audio-gateway")

    def _on_interfaces_added(self, obj_path, interfaces, sender_path=None) -> None:
        path_str = str(obj_path)
        if IFACE_AG in interfaces:
            props = interfaces[IFACE_AG]
            addr = str(props.get("Address", ""))
            t_props = interfaces.get(IFACE_AG_TRANSPORT, {})
            t_state = str(t_props.get("State", "idle"))
            self.gateways[path_str] = {
                "address": addr,
                "name": self._lookup_bt_name(addr),
                "has_transport": IFACE_AG_TRANSPORT in interfaces,
                "transport_state": t_state,
            }
            self._set_reject_sco(path_str, not self._pc_audio_requested)
            self.transport_state = t_state
            self.transport_state_changed.emit(t_state)
            self.gateways_changed.emit(dict(self.gateways))
            self._handle_gateway_change_for_pbap()

        if IFACE_CALL in interfaces:
            info = self._parse_call_props(path_str, interfaces[IFACE_CALL])
            if info["state"] == "active":
                info["started_at"] = time.time()
            self.calls[path_str] = info
            self.calls_changed.emit(dict(self.calls))
            if info["state"] in ("incoming", "waiting"):
                self._seen_incoming.add(path_str)
                self.incoming_call.emit(path_str, info)

    def _on_interfaces_removed(self, obj_path, interfaces, sender_path=None) -> None:
        path_str = str(obj_path)
        ifaces_list = [str(i) for i in interfaces]
        if IFACE_AG in ifaces_list and path_str in self.gateways:
            self.gateways.pop(path_str, None)
            self.gateways_changed.emit(dict(self.gateways))
            self._handle_gateway_change_for_pbap()
        if IFACE_CALL in ifaces_list and path_str in self.calls:
            self.calls.pop(path_str, None)
            self._seen_incoming.discard(path_str)
            self.calls_changed.emit(dict(self.calls))
            if not self.calls and self.primary_gateway():
                self._on_all_calls_ended()
                QTimer.singleShot(2500, lambda: self.sync_phonebook(force=True))

    def _on_properties_changed(
        self, interface, changed, invalidated, obj_path=None
    ) -> None:
        path_str = str(obj_path)
        iface_str = str(interface)
        if iface_str == IFACE_AG_TRANSPORT:
            if "State" in changed:
                t_state = str(changed["State"])
                if path_str in self.gateways:
                    self.gateways[path_str]["transport_state"] = t_state
                if t_state != self.transport_state:
                    self.transport_state = t_state
                    self.transport_state_changed.emit(t_state)
        elif iface_str == IFACE_CALL:
            info = self._parse_call_props(path_str, changed)
            if info["state"] == "active" and not info.get("started_at"):
                info["started_at"] = time.time()
            if info["state"] == "disconnected":
                self.calls.pop(path_str, None)
                self._seen_incoming.discard(path_str)
                if not self.calls and self.primary_gateway():
                    self._on_all_calls_ended()
                    QTimer.singleShot(2500, lambda: self.sync_phonebook(force=True))
            else:
                self.calls[path_str] = info
                if (
                    info["state"] in ("incoming", "waiting")
                    and path_str not in self._seen_incoming
                ):
                    self._seen_incoming.add(path_str)
                    self.incoming_call.emit(path_str, info)
            self.calls_changed.emit(dict(self.calls))

    def primary_gateway(self) -> str | None:
        if not self.gateways:
            return None
        return next(iter(self.gateways.keys()))

    def dial(self, number: str) -> bool:
        gw = self.primary_gateway()
        if not gw:
            self.error_occurred.emit(
                "Nenhum celular conectado via Bluetooth (perfil Chamadas/HFP)."
            )
            return False
        clean = "".join(c for c in number.strip() if c in "0123456789+*#")
        if not clean:
            return False
        try:
            self._pc_audio_requested = True
            self._set_reject_sco(gw, False)
            self._set_bt_card_profile(gw, "audio-gateway")
            obj = self.bus.get_object(TELEPHONY_BUS_NAME, gw)
            ag = dbus.Interface(obj, IFACE_AG)
            ag.Dial(dbus.String(clean))
            QTimer.singleShot(500, self.route_audio_to_pc)
            QTimer.singleShot(900, self.refresh_all)
            return True
        except Exception as e:
            self._pc_audio_requested = False
            self._set_reject_sco(gw, True)
            self.error_occurred.emit(f"Erro ao discar: {e}")
            return False

    def answer(self, call_path: str) -> None:
        gw = self.primary_gateway()
        try:
            self._pc_audio_requested = True
            if gw:
                self._set_reject_sco(gw, False)
                self._set_bt_card_profile(gw, "audio-gateway")
            obj = self.bus.get_object(TELEPHONY_BUS_NAME, call_path)
            call = dbus.Interface(obj, IFACE_CALL)
            call.Answer()
            QTimer.singleShot(300, self.route_audio_to_pc)
        except Exception as e:
            self.error_occurred.emit(f"Erro ao atender: {e}")

    def hangup(self, call_path: str) -> None:
        try:
            obj = self.bus.get_object(TELEPHONY_BUS_NAME, call_path)
            call = dbus.Interface(obj, IFACE_CALL)
            call.Hangup()
        except Exception:
            self.hangup_all()

    def hangup_all(self) -> None:
        gw = self.primary_gateway()
        if not gw:
            return
        try:
            obj = self.bus.get_object(TELEPHONY_BUS_NAME, gw)
            ag = dbus.Interface(obj, IFACE_AG)
            ag.HangupAll()
        except Exception as e:
            self.error_occurred.emit(f"Erro ao desligar: {e}")

    def send_tones(self, tones: str) -> None:
        gw = self.primary_gateway()
        if not gw or not tones:
            return
        try:
            obj = self.bus.get_object(TELEPHONY_BUS_NAME, gw)
            ag = dbus.Interface(obj, IFACE_AG)
            ag.SendTones(dbus.String(tones))
        except Exception:
            pass


class CallPopupWindow(QWidget):
    """Janela flutuante sempre no topo para atender/gerenciar chamadas."""

    def __init__(self, backend: TelephonyBackend):
        super().__init__(
            None,
            Qt.WindowType.Window
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool,
        )
        self.backend = backend
        self.current_call_path: str | None = None
        self.current_call: dict = {}

        self.setWindowTitle(f"{APP_NAME} — Chamada")
        self.setWindowIcon(make_phone_icon("#22c55e"))
        self.setFixedWidth(360)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 16, 16, 16)
        cl.setSpacing(10)

        self.state_label = QLabel("Chamada recebida")
        self.state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.state_label.setStyleSheet(
            "color: #4ade80; font-weight: 700; font-size: 13px; background: transparent;"
        )
        cl.addWidget(self.state_label)

        self.caller_label = QLabel("Desconhecido")
        self.caller_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.caller_label.setWordWrap(True)
        self.caller_label.setStyleSheet(
            "color: #ffffff; font-weight: 700; font-size: 21px; background: transparent;"
        )
        cl.addWidget(self.caller_label)

        self.number_label = QLabel("")
        self.number_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.number_label.setStyleSheet(
            "color: #9ca3af; font-size: 14px; background: transparent;"
        )
        cl.addWidget(self.number_label)

        self.audio_status_label = QLabel("")
        self.audio_status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.audio_status_label.setStyleSheet(
            "color: #93c5fd; font-size: 12px; font-weight: 600; background: transparent;"
        )
        self.audio_status_label.setVisible(False)
        cl.addWidget(self.audio_status_label)

        self.incoming_row = QHBoxLayout()
        self.incoming_row.setSpacing(10)
        self.btn_answer = QPushButton("Atender")
        self.btn_answer.setObjectName("callBtn")
        self.btn_answer.clicked.connect(self._on_answer)
        self.btn_reject = QPushButton("Recusar")
        self.btn_reject.setObjectName("hangupBtn")
        self.btn_reject.clicked.connect(self._on_hangup)
        self.incoming_row.addWidget(self.btn_answer)
        self.incoming_row.addWidget(self.btn_reject)
        cl.addLayout(self.incoming_row)

        self.active_row = QHBoxLayout()
        self.active_row.setSpacing(8)
        self.btn_mute = QPushButton("Mudo")
        self.btn_mute.clicked.connect(self._on_toggle_mute)
        self.btn_dtmf_toggle = QPushButton("Teclado")
        self.btn_dtmf_toggle.clicked.connect(self._toggle_dtmf_pad)
        self.btn_hangup_active = QPushButton("Desligar")
        self.btn_hangup_active.setObjectName("hangupBtn")
        self.btn_hangup_active.clicked.connect(self._on_hangup)
        self.active_row.addWidget(self.btn_mute)
        self.active_row.addWidget(self.btn_dtmf_toggle)
        self.active_row.addWidget(self.btn_hangup_active)
        cl.addLayout(self.active_row)

        self.btn_audio_route = QPushButton("🖥️  Puxar áudio pro PC")
        self.btn_audio_route.setObjectName("linkBtn")
        self.btn_audio_route.setMinimumHeight(38)
        self.btn_audio_route.clicked.connect(self.backend.toggle_audio_route)
        self.btn_audio_route.setVisible(False)
        cl.addWidget(self.btn_audio_route)

        self.dtmf_widget = QWidget()
        dtmf_grid = QGridLayout(self.dtmf_widget)
        dtmf_grid.setContentsMargins(0, 4, 0, 0)
        dtmf_grid.setSpacing(6)
        keys = [
            "1", "2", "3",
            "4", "5", "6",
            "7", "8", "9",
            "*", "0", "#",
        ]
        for idx, k in enumerate(keys):
            b = QPushButton(k)
            b.setMinimumHeight(36)
            b.clicked.connect(lambda _, tone=k: self.backend.send_tones(tone))
            dtmf_grid.addWidget(b, idx // 3, idx % 3)
        self.dtmf_widget.setVisible(False)
        cl.addWidget(self.dtmf_widget)

        root.addWidget(card)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._update_duration)

    def update_call(self, calls: dict) -> None:
        if not calls:
            self.current_call_path = None
            self.current_call = {}
            self._timer.stop()
            self.dtmf_widget.setVisible(False)
            self.hide()
            return

        priority = {"incoming": 0, "waiting": 1, "active": 2, "dialing": 3, "alerting": 4, "held": 5}
        chosen_path, chosen = min(
            calls.items(),
            key=lambda kv: priority.get(kv[1].get("state", ""), 99),
        )
        self.current_call_path = chosen_path
        self.current_call = chosen

        number = chosen.get("number") or "Número oculto"
        name = chosen.get("name") or self.backend.lookup_contact_name(number)
        state = chosen.get("state", "")

        if name:
            self.caller_label.setText(name)
            self.number_label.setText(number)
            self.number_label.setVisible(True)
        else:
            self.caller_label.setText(number)
            self.number_label.setVisible(False)

        is_incoming = state in ("incoming", "waiting")
        self.btn_answer.setVisible(is_incoming)
        self.btn_reject.setVisible(is_incoming)
        self.btn_mute.setVisible(not is_incoming)
        self.btn_dtmf_toggle.setVisible(not is_incoming)
        self.btn_hangup_active.setVisible(not is_incoming)
        self.btn_audio_route.setVisible(not is_incoming)
        self.audio_status_label.setVisible(not is_incoming)
        if not is_incoming:
            self.update_audio_route_ui(self.backend.transport_state)

        if state in ("incoming", "waiting"):
            self.state_label.setText("📞 Chamada recebida...")
            self.state_label.setStyleSheet(
                "color: #4ade80; font-weight: 700; font-size: 13px; background: transparent;"
            )
            self._timer.stop()
        elif state == "dialing":
            self.state_label.setText("Discando...")
            self.state_label.setStyleSheet(
                "color: #60a5fa; font-weight: 700; font-size: 13px; background: transparent;"
            )
            self._timer.stop()
        elif state == "alerting":
            self.state_label.setText("Chamando...")
            self.state_label.setStyleSheet(
                "color: #60a5fa; font-weight: 700; font-size: 13px; background: transparent;"
            )
            self._timer.stop()
        elif state == "active":
            self._refresh_mute_button()
            self._update_duration()
            if not self._timer.isActive():
                self._timer.start()
        else:
            self.state_label.setText(f"Estado: {state}")

        self.adjustSize()
        if not self.isVisible():
            screen = QApplication.primaryScreen()
            if screen:
                geo = screen.availableGeometry()
                self.move(
                    geo.right() - self.width() - 24,
                    geo.top() + 48,
                )
            self.show()
        self.raise_()
        self.activateWindow()

    def _update_duration(self) -> None:
        started = self.current_call.get("started_at")
        if started:
            secs = max(0, int(time.time() - started))
            mins, rem = divmod(secs, 60)
            self.state_label.setText(f"🟢 Em ligação • {mins:02d}:{rem:02d}")
        else:
            self.state_label.setText("🟢 Em ligação")
        self.state_label.setStyleSheet(
            "color: #4ade80; font-weight: 700; font-size: 13px; background: transparent;"
        )

    def _refresh_mute_button(self) -> None:
        muted = get_mic_muted()
        if muted:
            self.btn_mute.setText("Mutado")
            self.btn_mute.setObjectName("muteBtnActive")
        else:
            self.btn_mute.setText("Mudo")
            self.btn_mute.setObjectName("")
        self.btn_mute.style().unpolish(self.btn_mute)
        self.btn_mute.style().polish(self.btn_mute)

    def update_audio_route_ui(self, transport_state: str) -> None:
        if transport_state == "active":
            self.audio_status_label.setText("🔊 Áudio atual: PC")
            self.audio_status_label.setStyleSheet(
                "color: #4ade80; font-size: 12px; font-weight: 600; background: transparent;"
            )
            self.btn_audio_route.setText("📱  Passar áudio pro celular")
        else:
            self.audio_status_label.setText("📱 Áudio atual: Celular")
            self.audio_status_label.setStyleSheet(
                "color: #93c5fd; font-size: 12px; font-weight: 600; background: transparent;"
            )
            self.btn_audio_route.setText("🖥️  Puxar áudio pro PC")

    def _on_toggle_mute(self) -> None:
        toggle_mic_mute()
        self._refresh_mute_button()

    def _toggle_dtmf_pad(self) -> None:
        self.dtmf_widget.setVisible(not self.dtmf_widget.isVisible())
        self.adjustSize()

    def _on_answer(self) -> None:
        if self.current_call_path:
            self.backend.answer(self.current_call_path)

    def _on_hangup(self) -> None:
        if self.current_call_path:
            self.backend.hangup(self.current_call_path)
        else:
            self.backend.hangup_all()


class DialerWindow(QMainWindow):
    """Janela principal: discador + contatos em memória + recentes do celular em memória."""

    update_requested = pyqtSignal()
    restart_requested = pyqtSignal()

    def __init__(self, backend: TelephonyBackend):
        super().__init__()
        self.backend = backend
        self.force_quit = False
        self._all_contacts: list[dict] = []
        self._all_history: list[dict] = []

        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.setWindowIcon(make_phone_icon())
        self.setFixedWidth(370)
        self.setMinimumHeight(575)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        # Barra de status do celular Bluetooth
        status_frame = QFrame()
        status_frame.setObjectName("statusBar")
        sl = QHBoxLayout(status_frame)
        sl.setContentsMargins(12, 8, 10, 8)
        sl.setSpacing(8)

        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("color: #f59e0b; font-size: 14px; background: transparent;")
        sl.addWidget(self.status_dot)

        self.status_text = QLabel("Aguardando celular Bluetooth...")
        self.status_text.setStyleSheet("font-weight: 600; background: transparent;")
        self.status_text.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        sl.addWidget(self.status_text)

        self.btn_bt = QPushButton("Bluetooth")
        self.btn_bt.setObjectName("linkBtn")
        self.btn_bt.clicked.connect(open_bluetooth_settings)
        sl.addWidget(self.btn_bt)

        layout.addWidget(status_frame)

        # Banner de atualização do GitHub (só aparece quando há atualização ou após atualizar)
        self.update_frame = QFrame()
        self.update_frame.setObjectName("updateBar")
        ul = QHBoxLayout(self.update_frame)
        ul.setContentsMargins(10, 8, 10, 8)
        ul.setSpacing(8)

        self.update_label = QLabel("")
        self.update_label.setWordWrap(True)
        self.update_label.setStyleSheet(
            "color: #dbeafe; font-size: 12px; font-weight: 600; background: transparent;"
        )
        self.update_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        ul.addWidget(self.update_label)

        self.btn_update = QPushButton("Atualizar")
        self.btn_update.setObjectName("linkBtn")
        self.btn_update.clicked.connect(self.update_requested.emit)
        ul.addWidget(self.btn_update)

        self.btn_restart = QPushButton("Reiniciar")
        self.btn_restart.setObjectName("callBtn")
        self.btn_restart.setMinimumHeight(30)
        self.btn_restart.setStyleSheet("font-size: 12px; padding: 4px 10px;")
        self.btn_restart.clicked.connect(self.restart_requested.emit)
        self.btn_restart.setVisible(False)
        ul.addWidget(self.btn_restart)

        self.update_frame.setVisible(False)
        layout.addWidget(self.update_frame)

        # Mensagem de feedback/erro
        self.feedback_label = QLabel("")
        self.feedback_label.setWordWrap(True)
        self.feedback_label.setStyleSheet("color: #fca5a5; font-size: 12px;")
        self.feedback_label.setVisible(False)
        layout.addWidget(self.feedback_label)

        # Abas: Discador, Contatos e Recentes
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # --- Aba 1: Discador ---
        dial_tab = QWidget()
        dl = QVBoxLayout(dial_tab)
        dl.setContentsMargins(4, 10, 4, 4)
        dl.setSpacing(10)

        input_row = QHBoxLayout()
        input_row.setSpacing(6)
        self.number_input = QLineEdit()
        self.number_input.setObjectName("numberInput")
        self.number_input.setPlaceholderText("Digite o número...")
        self.number_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.number_input.returnPressed.connect(self._on_call_clicked)
        input_row.addWidget(self.number_input)

        btn_back = QPushButton()
        btn_back.setIcon(make_backspace_icon())
        btn_back.setIconSize(QSize(22, 22))
        btn_back.setToolTip("Apagar")
        btn_back.setFixedSize(46, 48)
        btn_back.clicked.connect(self._on_backspace)
        input_row.addWidget(btn_back)
        dl.addLayout(input_row)

        grid = QGridLayout()
        grid.setSpacing(8)
        digits = [
            ("1", ""), ("2", "ABC"), ("3", "DEF"),
            ("4", "GHI"), ("5", "JKL"), ("6", "MNO"),
            ("7", "PQRS"), ("8", "TUV"), ("9", "WXYZ"),
            ("*", ""), ("0", "+"), ("#", ""),
        ]
        for idx, (d, sub) in enumerate(digits):
            label = f"{d}\n{sub}" if sub else d
            btn = QPushButton(d)
            btn.setObjectName("digitBtn")
            btn.setToolTip(label)
            btn.clicked.connect(lambda _, ch=d: self._on_digit(ch))
            grid.addWidget(btn, idx // 3, idx % 3)
        dl.addLayout(grid)

        extra_row = QHBoxLayout()
        extra_row.setSpacing(8)
        btn_plus = QPushButton("+ (DDI)")
        btn_plus.clicked.connect(lambda: self._on_digit("+"))
        btn_clear = QPushButton("Limpar")
        btn_clear.clicked.connect(self.number_input.clear)
        extra_row.addWidget(btn_plus)
        extra_row.addWidget(btn_clear)
        dl.addLayout(extra_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.btn_call = QPushButton("📞  Ligar")
        self.btn_call.setObjectName("callBtn")
        self.btn_call.clicked.connect(self._on_call_clicked)
        action_row.addWidget(self.btn_call)

        self.btn_hangup = QPushButton("Desligar")
        self.btn_hangup.setObjectName("hangupBtn")
        self.btn_hangup.clicked.connect(self.backend.hangup_all)
        self.btn_hangup.setVisible(False)
        action_row.addWidget(self.btn_hangup)
        dl.addLayout(action_row)

        self.tabs.addTab(dial_tab, "Discador")

        # --- Aba 2: Contatos ---
        contacts_tab = QWidget()
        cl = QVBoxLayout(contacts_tab)
        cl.setContentsMargins(4, 10, 4, 4)
        cl.setSpacing(8)

        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        self.contact_search = QLineEdit()
        self.contact_search.setObjectName("searchInput")
        self.contact_search.setPlaceholderText("Buscar contato ou número...")
        self.contact_search.textChanged.connect(self._render_contacts)
        search_row.addWidget(self.contact_search)

        self.btn_sync_contacts = QPushButton("Atualizar")
        self.btn_sync_contacts.setObjectName("linkBtn")
        self.btn_sync_contacts.clicked.connect(
            lambda: self.backend.sync_phonebook(force=True)
        )
        search_row.addWidget(self.btn_sync_contacts)
        cl.addLayout(search_row)

        self.contacts_status = QLabel("Conecte um celular para ver os contatos.")
        self.contacts_status.setWordWrap(True)
        self.contacts_status.setStyleSheet("color: #9ca3af; font-size: 11px;")
        cl.addWidget(self.contacts_status)

        self.contacts_list = QListWidget()
        self.contacts_list.itemDoubleClicked.connect(self._on_contact_double_clicked)
        cl.addWidget(self.contacts_list)

        self.btn_call_contact = QPushButton("📞  Ligar para contato selecionado")
        self.btn_call_contact.setObjectName("callBtn")
        self.btn_call_contact.setEnabled(False)
        self.btn_call_contact.clicked.connect(self._on_call_selected_contact)
        self.contacts_list.itemSelectionChanged.connect(
            self._update_contact_call_btn
        )
        cl.addWidget(self.btn_call_contact)

        self.tabs.addTab(contacts_tab, "Contatos")

        # --- Aba 3: Recentes (direto do celular, só em memória) ---
        hist_tab = QWidget()
        hl = QVBoxLayout(hist_tab)
        hl.setContentsMargins(4, 10, 4, 4)
        hl.setSpacing(8)

        hist_top = QHBoxLayout()
        hist_top.setSpacing(6)
        self.history_status = QLabel(
            "Conecte um celular para ver o histórico de chamadas."
        )
        self.history_status.setWordWrap(True)
        self.history_status.setStyleSheet("color: #9ca3af; font-size: 11px;")
        self.history_status.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        hist_top.addWidget(self.history_status)

        self.btn_sync_history = QPushButton("Atualizar")
        self.btn_sync_history.setObjectName("linkBtn")
        self.btn_sync_history.clicked.connect(
            lambda: self.backend.sync_phonebook(force=True)
        )
        hist_top.addWidget(self.btn_sync_history)
        hl.addLayout(hist_top)

        self.history_list = QListWidget()
        self.history_list.itemDoubleClicked.connect(self._on_history_double_clicked)
        hl.addWidget(self.history_list)

        self.btn_call_history = QPushButton("📞  Retornar ligação selecionada")
        self.btn_call_history.setObjectName("callBtn")
        self.btn_call_history.setEnabled(False)
        self.btn_call_history.clicked.connect(self._on_call_selected_history)
        self.history_list.itemSelectionChanged.connect(
            self._update_history_call_btn
        )
        hl.addWidget(self.btn_call_history)

        self.tabs.addTab(hist_tab, "Recentes")
        self.tabs.currentChanged.connect(self._on_tab_changed)

        footer = QLabel(f"v{APP_VERSION} • Fica ativo na bandeja do sistema ao fechar")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.setStyleSheet("color: #6b7280; font-size: 11px;")
        layout.addWidget(footer)

    def show_update_available(self, tag: str) -> None:
        self.update_frame.setObjectName("updateBar")
        self.update_frame.style().unpolish(self.update_frame)
        self.update_frame.style().polish(self.update_frame)
        self.update_label.setText(f"Nova versão disponível: {tag}")
        self.update_label.setStyleSheet(
            "color: #dbeafe; font-size: 12px; font-weight: 600; background: transparent;"
        )
        self.btn_update.setText("Atualizar")
        self.btn_update.setEnabled(True)
        self.btn_update.setVisible(True)
        self.btn_restart.setVisible(False)
        self.update_frame.setVisible(True)

    def show_update_progress(self, percent: int) -> None:
        self.btn_update.setEnabled(False)
        self.btn_update.setText(f"{percent}%")
        self.update_label.setText(f"Baixando atualização... {percent}%")

    def show_update_done(self, tag: str) -> None:
        self.update_frame.setObjectName("updateDoneBar")
        self.update_frame.style().unpolish(self.update_frame)
        self.update_frame.style().polish(self.update_frame)
        self.update_label.setText(
            f"Atualizado para {tag}! Reinicie o app para aplicar."
        )
        self.update_label.setStyleSheet(
            "color: #dcfce7; font-size: 12px; font-weight: 600; background: transparent;"
        )
        self.btn_update.setVisible(False)
        self.btn_restart.setVisible(True)
        self.update_frame.setVisible(True)

    def show_update_error(self, msg: str) -> None:
        self.btn_update.setEnabled(True)
        self.btn_update.setText("Atualizar")
        self.show_error(msg)

    def _on_tab_changed(self, idx: int) -> None:
        if idx in (1, 2) and self.backend.primary_gateway():
            if not self._all_contacts and not self._all_history:
                self.backend.sync_phonebook(force=False)

    def update_contacts(self, contacts: list, status_msg: str) -> None:
        self._all_contacts = contacts
        self.contacts_status.setText(status_msg)
        self._render_contacts()

    def _render_contacts(self) -> None:
        query = self.contact_search.text().strip().lower()
        self.contacts_list.clear()
        if not self._all_contacts:
            self._update_contact_call_btn()
            return

        shown = 0
        for c in self._all_contacts:
            name = c.get("name", "")
            number = c.get("number", "")
            if query and query not in name.lower() and query not in number.lower():
                continue
            item = QListWidgetItem(f"{name}\n{number}")
            item.setData(Qt.ItemDataRole.UserRole, c)
            self.contacts_list.addItem(item)
            shown += 1

        if shown == 0 and query:
            empty = QListWidgetItem("Nenhum contato encontrado para a busca.")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.contacts_list.addItem(empty)
        self._update_contact_call_btn()

    def _update_contact_call_btn(self) -> None:
        items = self.contacts_list.selectedItems()
        has_sel = bool(items and items[0].data(Qt.ItemDataRole.UserRole))
        self.btn_call_contact.setEnabled(
            has_sel and bool(self.backend.primary_gateway())
        )

    def _on_call_selected_contact(self) -> None:
        items = self.contacts_list.selectedItems()
        if not items:
            return
        data = items[0].data(Qt.ItemDataRole.UserRole)
        if data:
            self.backend.dial(data.get("number", ""))

    def _on_contact_double_clicked(self, item: QListWidgetItem) -> None:
        data = item.data(Qt.ItemDataRole.UserRole)
        if data:
            self.backend.dial(data.get("number", ""))

    def update_history(self, history: list, status_msg: str) -> None:
        self._all_history = history
        self.history_status.setText(status_msg)
        self.history_list.clear()
        for entry in history:
            direction = entry.get("direction", "")
            if direction == "Efetuada":
                icon_txt = "↗"
            elif direction == "Perdida":
                icon_txt = "✕ Perdida"
            elif direction == "Recebida":
                icon_txt = "↙"
            else:
                icon_txt = "•"
            num = entry.get("number", "")
            name = entry.get("name", "")
            when = entry.get("time", "")
            title = name if name else (num or "Número oculto")
            sub_parts = [p for p in (num if name else "", icon_txt, when) if p]
            item = QListWidgetItem(f"{title}\n{' • '.join(sub_parts)}")
            item.setData(Qt.ItemDataRole.UserRole, num)
            self.history_list.addItem(item)
        self._update_history_call_btn()

    def _update_history_call_btn(self) -> None:
        items = self.history_list.selectedItems()
        has_num = bool(items and items[0].data(Qt.ItemDataRole.UserRole))
        self.btn_call_history.setEnabled(
            has_num and bool(self.backend.primary_gateway())
        )

    def _on_call_selected_history(self) -> None:
        items = self.history_list.selectedItems()
        if not items:
            return
        num = items[0].data(Qt.ItemDataRole.UserRole)
        if num:
            self.backend.dial(str(num))

    def _on_history_double_clicked(self, item: QListWidgetItem) -> None:
        num = item.data(Qt.ItemDataRole.UserRole)
        if num:
            self.backend.dial(str(num))

    def _on_digit(self, ch: str) -> None:
        self.number_input.insert(ch)
        if self.backend.calls:
            self.backend.send_tones(ch)

    def _on_backspace(self) -> None:
        txt = self.number_input.text()
        if txt:
            self.number_input.setText(txt[:-1])

    def _on_call_clicked(self) -> None:
        self.feedback_label.setVisible(False)
        num = self.number_input.text().strip()
        if num:
            self.backend.dial(num)

    def update_gateways(self, gateways: dict) -> None:
        if gateways:
            first = next(iter(gateways.values()))
            name = first.get("name") or first.get("address") or "Celular"
            self.status_dot.setStyleSheet(
                "color: #22c55e; font-size: 14px; background: transparent;"
            )
            self.status_text.setText(f"Conectado: {name}")
            self.btn_call.setEnabled(True)
            self.btn_sync_contacts.setEnabled(True)
            self.btn_sync_history.setEnabled(True)
            self.feedback_label.setVisible(False)
        else:
            self.status_dot.setStyleSheet(
                "color: #f59e0b; font-size: 14px; background: transparent;"
            )
            self.status_text.setText("Conecte o celular no Bluetooth")
            self.btn_call.setEnabled(False)
            self.btn_sync_contacts.setEnabled(False)
            self.btn_sync_history.setEnabled(False)
        self._update_contact_call_btn()
        self._update_history_call_btn()

    def update_calls(self, calls: dict) -> None:
        has_calls = bool(calls)
        self.btn_hangup.setVisible(has_calls)
        self.btn_call.setVisible(not has_calls)

    def show_error(self, msg: str) -> None:
        self.feedback_label.setText(msg)
        self.feedback_label.setVisible(True)

    def closeEvent(self, event) -> None:
        if self.force_quit:
            event.accept()
        else:
            event.ignore()
            self.hide()


class BTPhoneApp:
    def __init__(self, start_minimized: bool = False):
        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)

        self.app = QApplication(sys.argv)
        self.app.setApplicationName(APP_NAME)
        self.app.setDesktopFileName("bt-phone")
        self.app.setQuitOnLastWindowClosed(False)
        self.app.setStyleSheet(DARK_STYLESHEET)

        probe = QLocalSocket()
        probe.connectToServer(SERVER_NAME)
        if probe.waitForConnected(200):
            probe.write(QByteArray(b"SHOW"))
            probe.waitForBytesWritten(200)
            probe.disconnectFromServer()
            sys.exit(0)

        QLocalServer.removeServer(SERVER_NAME)
        self.ipc_server = QLocalServer()
        self.ipc_server.listen(SERVER_NAME)
        self.ipc_server.newConnection.connect(self._on_ipc_message)

        self.backend = TelephonyBackend()
        self.dialer = DialerWindow(self.backend)
        self.popup = CallPopupWindow(self.backend)

        self._setup_tray()

        self.backend.gateways_changed.connect(self._on_gateways_changed)
        self.backend.calls_changed.connect(self._on_calls_changed)
        self.backend.incoming_call.connect(self._on_incoming_call)
        self.backend.contacts_changed.connect(self.dialer.update_contacts)
        self.backend.history_changed.connect(self.dialer.update_history)
        self.backend.transport_state_changed.connect(self.popup.update_audio_route_ui)
        self.backend.error_occurred.connect(self.dialer.show_error)

        self.dialer.update_requested.connect(self._start_update_download)
        self.dialer.restart_requested.connect(self.restart_app)

        self._latest_tag: str = ""
        self._latest_download_url: str = ""
        self._latest_sha256_url: str = ""
        self._notified_tag: str = ""
        self._update_checker: UpdateCheckerThread | None = None
        self._update_downloader: UpdateDownloaderThread | None = None

        self._on_gateways_changed(self.backend.gateways)
        self._on_calls_changed(self.backend.calls)
        if self.backend.primary_gateway():
            QTimer.singleShot(800, lambda: self.backend.sync_phonebook(force=True))

        # Verifica atualizações no GitHub 3s após abrir e a cada 6 horas
        QTimer.singleShot(3000, lambda: self.check_for_updates(manual=False))
        self._update_timer = QTimer(self.app)
        self._update_timer.setInterval(6 * 60 * 60 * 1000)
        self._update_timer.timeout.connect(lambda: self.check_for_updates(manual=False))
        self._update_timer.start()

        if not start_minimized:
            self.dialer.show()

    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(make_phone_icon("#1e88e5"), self.app)
        self.tray.setToolTip(f"{APP_NAME} — Aguardando celular Bluetooth")
        self.tray.activated.connect(self._on_tray_activated)

        menu = QMenu()
        act_open = QAction("Abrir Discador", menu)
        act_open.triggered.connect(self.show_dialer)
        menu.addAction(act_open)

        act_bt = QAction("Configurações Bluetooth", menu)
        act_bt.triggered.connect(open_bluetooth_settings)
        menu.addAction(act_bt)

        act_refresh = QAction("Atualizar conexão", menu)
        act_refresh.triggered.connect(lambda: self.backend.refresh_all(True))
        menu.addAction(act_refresh)

        act_check_upd = QAction("Verificar atualizações", menu)
        act_check_upd.triggered.connect(lambda: self.check_for_updates(manual=True))
        menu.addAction(act_check_upd)

        menu.addSeparator()

        act_quit = QAction("Sair", menu)
        act_quit.triggered.connect(self.quit_app)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.show()

    def check_for_updates(self, manual: bool = False) -> None:
        if self._update_checker and self._update_checker.isRunning():
            return
        checker = UpdateCheckerThread(self.app)
        checker.update_available.connect(
            lambda tag, dl_url, sha_url, html_url: self._on_update_available(
                tag, dl_url, sha_url, manual
            )
        )
        if manual:
            checker.up_to_date.connect(
                lambda ver: send_desktop_notification(
                    APP_NAME, f"Você já está na versão mais recente (v{ver}).", urgency=1
                )
            )
            checker.check_failed.connect(
                lambda err: self.dialer.show_error(f"Erro ao verificar atualizações: {err}")
            )
        self._update_checker = checker
        checker.start()

    def _on_update_available(
        self, tag: str, download_url: str, sha256_url: str, manual: bool
    ) -> None:
        self._latest_tag = tag
        self._latest_download_url = download_url
        self._latest_sha256_url = sha256_url
        self.dialer.show_update_available(tag)
        if manual or self._notified_tag != tag:
            self._notified_tag = tag
            send_desktop_notification(
                f"{APP_NAME} — Atualização disponível",
                f"A versão {tag} está disponível no GitHub. Abra o BT Phone para atualizar.",
                urgency=1,
            )

    def _start_update_download(self) -> None:
        if not self._latest_tag:
            return
        if self._update_downloader and self._update_downloader.isRunning():
            return
        self.dialer.show_update_progress(0)
        dl = UpdateDownloaderThread(
            self._latest_tag,
            self._latest_download_url,
            self._latest_sha256_url,
            self.app,
        )
        dl.progress.connect(self.dialer.show_update_progress)
        dl.finished_ok.connect(self._on_update_downloaded)
        dl.finished_err.connect(self.dialer.show_update_error)
        self._update_downloader = dl
        dl.start()

    def _on_update_downloaded(self, tag: str) -> None:
        self.dialer.show_update_done(tag)
        send_desktop_notification(
            f"{APP_NAME} atualizado para {tag}",
            "Reinicie o BT Phone para aplicar a atualização.",
            urgency=1,
        )

    def restart_app(self) -> None:
        """Encerra a instância atual e abre a versão recém-atualizada."""
        self.ipc_server.close()
        QLocalServer.removeServer(SERVER_NAME)
        appimage_path = os.environ.get("APPIMAGE")
        cmd = [appimage_path] if appimage_path else [sys.executable, str(Path(__file__).resolve())]
        try:
            subprocess.Popen(
                cmd,
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass
        self.quit_app()

    def _on_tray_activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.dialer.isVisible():
                self.dialer.hide()
            else:
                self.show_dialer()

    def _on_ipc_message(self) -> None:
        sock = self.ipc_server.nextPendingConnection()
        if sock:
            sock.waitForReadyRead(200)
            sock.close()
        self.show_dialer()

    def _on_gateways_changed(self, gateways: dict) -> None:
        self.dialer.update_gateways(gateways)
        if gateways:
            first = next(iter(gateways.values()))
            name = first.get("name") or first.get("address")
            self.tray.setIcon(make_phone_icon("#1e88e5", "#22c55e"))
            self.tray.setToolTip(f"{APP_NAME} — Conectado: {name}")
        else:
            self.tray.setIcon(make_phone_icon("#475569", "#f59e0b"))
            self.tray.setToolTip(f"{APP_NAME} — Nenhum celular Bluetooth conectado")

    def _on_calls_changed(self, calls: dict) -> None:
        self.dialer.update_calls(calls)
        self.popup.update_call(calls)
        if calls:
            self.tray.setIcon(make_phone_icon("#22c55e"))

    def _on_incoming_call(self, call_path: str, info: dict) -> None:
        number = info.get("number") or ""
        caller = (
            info.get("name")
            or self.backend.lookup_contact_name(number)
            or number
            or "Número desconhecido"
        )
        send_desktop_notification(
            "Chamada recebida",
            f"{caller} está ligando para o seu celular.",
            urgency=2,
        )

    def show_dialer(self) -> None:
        self.dialer.showNormal()
        self.dialer.raise_()
        self.dialer.activateWindow()

    def quit_app(self) -> None:
        self.dialer.force_quit = True
        self.tray.hide()
        self.app.quit()

    def run(self) -> int:
        return self.app.exec()


def main() -> int:
    if len(sys.argv) >= 3 and sys.argv[1] == "--pbap-fetch":
        result = fetch_pbap_sync(sys.argv[2])
        print(json.dumps(result, ensure_ascii=False))
        return 0
    minimized = "--minimized" in sys.argv or "--tray" in sys.argv
    return BTPhoneApp(start_minimized=minimized).run()


if __name__ == "__main__":
    sys.exit(main())
