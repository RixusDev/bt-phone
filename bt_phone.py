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
import math
import os
import platform
import quopri
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import wave
import webbrowser
from datetime import datetime
from pathlib import Path

import dbus
import dbus.mainloop.glib
from PyQt6.QtCore import QByteArray, QObject, QPointF, QSize, Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "BT Phone"
APP_VERSION = "1.8.0"
SETTINGS_DIR = Path.home() / ".config" / "bt-phone"
SETTINGS_FILE = SETTINGS_DIR / "settings.json"
LEGACY_DATA_DIR = Path.home() / ".local" / "share" / "bt-phone"
DESKTOP_MENU_FILE = Path.home() / ".local" / "share" / "applications" / "bt-phone.desktop"
DESKTOP_AUTOSTART_FILE = Path.home() / ".config" / "autostart" / "bt-phone.desktop"
INSTALLED_ICON_FILE = Path.home() / ".local" / "share" / "icons" / "hicolor" / "scalable" / "apps" / "bt-phone.svg"

DEFAULT_SETTINGS: dict = {
    "ringtone_enabled": True,
    "ringtone_preset": "classic",
    "ringtone_custom_path": "",
    "ringtone_volume": 80,
    "kdeconnect_enabled": None,  # None = auto-detect if running
    "language": "",  # "" = auto-detect from system locale
    "global_shortcuts_enabled": False,  # Opt-in XDG GlobalShortcuts (Wayland)
    "auto_check_updates": True,
}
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

TRANSLATIONS: dict[str, dict[str, str]] = {
    "pt": {
        "bt_phone_default": "Celular Bluetooth",
        "your_pc": "seu PC",
        "pbap_denied": (
            "Acesso aos contatos não autorizado no celular.\n"
            "No celular, abra Bluetooth → engrenagem de '{host}' → ative 'Acesso a contatos' e clique em Atualizar."
        ),
        "pbap_transfer_fail": "Falha ao transferir contatos do celular.",
        "pbap_load_err": "Não foi possível carregar dados do celular: {err}",
        "pbap_timeout": "Tempo esgotado ao ler contatos do celular. Clique em Atualizar para tentar novamente.",
        "contacts_disconnected": "Conecte um celular para ver os contatos.",
        "history_disconnected": "Conecte um celular para ver o histórico de chamadas.",
        "contacts_loading": "Carregando contatos do celular...",
        "history_loading": "Carregando histórico do celular...",
        "contacts_loaded": "{count} contato(s) em memória",
        "contacts_empty": "Nenhum contato encontrado no celular.",
        "history_loaded": "{count} chamada(s) recente(s) do celular em memória",
        "history_empty": "Nenhuma chamada recente encontrada no celular.",
        "err_no_phone": "Nenhum celular conectado via Bluetooth (perfil Chamadas/HFP).",
        "err_dial": "Erro ao discar: {err}",
        "err_answer": "Erro ao atender: {err}",
        "err_hangup": "Erro ao desligar: {err}",
        "err_sha_missing": "Checksum SHA-256 não encontrado nesta release. Atualização cancelada por segurança.",
        "err_not_elf": "Arquivo baixado não é um AppImage válido.",
        "err_sha_mismatch": "Verificação SHA-256 falhou! O arquivo baixado não confere com a release.",
        "err_py_incomplete": "Arquivo bt_phone.py baixado parece incompleto.",
        "err_update_failed": "Falha ao atualizar: {err}",
        "err_check_updates": "Erro ao verificar atualizações: {err}",
        "call_window_title": "{app} — Chamada",
        "call_incoming_title": "Chamada recebida",
        "call_unknown": "Desconhecido",
        "call_hidden_number": "Número oculto",
        "btn_answer": "Atender",
        "btn_reject": "Recusar",
        "btn_mute": "Mudo",
        "btn_muted": "Mutado",
        "btn_keypad": "Teclado",
        "btn_hangup": "Desligar",
        "btn_pull_pc": "🖥️  Puxar áudio pro PC",
        "btn_send_phone": "📱  Passar áudio pro celular",
        "audio_pc": "🔊 Áudio atual: PC",
        "audio_phone": "📱 Áudio atual: Celular",
        "state_incoming": "📞 Chamada recebida...",
        "state_dialing": "Discando...",
        "state_alerting": "Chamando...",
        "state_active_timer": "🟢 Em ligação • {mins:02d}:{rem:02d}",
        "state_active": "🟢 Em ligação",
        "state_other": "Estado: {state}",
        "status_waiting": "Aguardando celular Bluetooth...",
        "status_connected": "Conectado: {name}",
        "status_connect_prompt": "Conecte o celular no Bluetooth",
        "btn_bluetooth": "Bluetooth",
        "btn_update": "Atualizar",
        "btn_restart": "Reiniciar",
        "update_available_banner": "Nova versão disponível: {tag}",
        "update_downloading": "Baixando atualização... {pct}%",
        "update_done_banner": "Atualizado para {tag}! Reinicie o app para aplicar.",
        "tab_dialer": "Discador",
        "tab_contacts": "Contatos",
        "tab_recents": "Recentes",
        "placeholder_number": "Digite o número...",
        "tooltip_backspace": "Apagar",
        "btn_plus_ddi": "+ (DDI)",
        "btn_clear": "Limpar",
        "btn_call": "📞  Ligar",
        "placeholder_search": "Buscar contato ou número...",
        "btn_refresh": "Atualizar",
        "btn_call_contact": "📞  Ligar para contato selecionado",
        "btn_call_history": "📞  Retornar ligação selecionada",
        "no_search_match": "Nenhum contato encontrado para a busca.",
        "missed_label": "✕ Perdida",
        "footer_tray": "v{ver} • Fica ativo na bandeja do sistema ao fechar",
        "tray_waiting": "{app} — Aguardando celular Bluetooth",
        "tray_connected": "{app} — Conectado: {name}",
        "tray_disconnected": "{app} — Nenhum celular Bluetooth conectado",
        "tray_open": "Abrir Discador",
        "tray_bt_settings": "Configurações Bluetooth",
        "tray_refresh_conn": "Atualizar conexão",
        "tray_check_updates": "Verificar atualizações",
        "tray_language": "Idioma / Language",
        "tray_quit": "Sair",
        "notif_up_to_date": "Você já está na versão mais recente (v{ver}).",
        "notif_update_title": "{app} — Atualização disponível",
        "notif_update_body": "A versão {tag} está disponível no GitHub. Abra o BT Phone para atualizar.",
        "notif_updated_title": "{app} atualizado para {tag}",
        "notif_updated_body": "Reinicie o BT Phone para aplicar a atualização.",
        "notif_incoming_title": "Chamada recebida",
        "notif_incoming_body": "{caller} está ligando para o seu celular.",
        "notif_missed_title": "Chamada perdida",
        "notif_missed_body": "Você perdeu uma ligação de {caller}.",
        "unknown_number": "Número desconhecido",
        "btn_help_tooltip": "Ajuda e Diagnóstico",
        "tray_help": "Ajuda e Diagnóstico",
        "help_window_title": "{app} — Ajuda e Diagnóstico",
        "help_tab_diag": "Diagnóstico",
        "help_tab_guide": "Como configurar",
        "help_btn_retest": "Testar novamente",
        "help_btn_copy": "📋 Copiar diagnóstico",
        "help_copied": "Diagnóstico copiado! (sem dados pessoais)",
        "help_btn_close": "Fechar",
        "help_summary_ok": "Tudo certo! Todos os requisitos estão funcionando.",
        "help_summary_warn": "Quase pronto — veja os avisos abaixo para liberar tudo.",
        "help_summary_err": "Encontramos {count} problema(s). Veja como resolver abaixo.",
        "diag_pw_name": "Serviço PipeWire Telephony",
        "diag_pw_ok": "Ativo no D-Bus da sessão (org.pipewire.Telephony).",
        "diag_pw_err": "Serviço org.pipewire.Telephony não encontrado.",
        "diag_pw_fix": "Requer PipeWire 1.4+ e WirePlumber 0.5+ com perfil Bluetooth hfp_hf ativo. Tente: systemctl --user restart pipewire wireplumber",
        "diag_bt_name": "Adaptador Bluetooth e perfil Handsfree",
        "diag_bt_ok": "Adaptador ligado e anunciando o perfil Handsfree (HFP).",
        "diag_bt_off": "O adaptador Bluetooth está desligado ou não foi encontrado.",
        "diag_bt_off_fix": "Ligue o Bluetooth nas Configurações do Sistema ou verifique se o adaptador USB Bluetooth está conectado.",
        "diag_bt_nohfp": "Bluetooth ligado, mas o perfil Handsfree (0000111e) não está anunciado.",
        "diag_bt_nohfp_fix": "Reinicie o WirePlumber (systemctl --user restart wireplumber) e confira se o PipeWire 1.4+ está instalado.",
        "diag_phone_name": "Celular conectado (Chamadas HFP)",
        "diag_phone_ok": "Conectado a: {name}.",
        "diag_phone_warn": "Nenhum celular conectado para chamadas no momento.",
        "diag_phone_fix": "Pareie o celular no Bluetooth do PC e ative 'Chamadas telefônicas' nas configurações Bluetooth de '{host}' no celular.",
        "diag_obex_name": "Serviço BlueZ OBEX (Contatos e Recentes)",
        "diag_obex_ok": "Serviço org.bluez.obex ativo.",
        "diag_obex_err": "Serviço org.bluez.obex não está rodando.",
        "diag_obex_fix": "Instale bluez-obex e ative o serviço: systemctl --user enable --now obex",
        "diag_pbap_name": "Permissão de Contatos e Recentes (PBAP)",
        "diag_pbap_ok": "{contacts} contato(s) e {history} chamada(s) recente(s) em memória.",
        "diag_pbap_wait": "Aguardando conectar um celular para testar contatos.",
        "diag_pbap_warn": "Nenhum contato/histórico carregado ainda.",
        "diag_pbap_fix": "No Android: Bluetooth → engrenagem de '{host}' → ative 'Acesso a contatos'. No iPhone: Ajustes → Bluetooth → (i) → ative 'Sincronizar Contatos'. Depois clique em Atualizar.",
        "diag_audio_name": "Controle de áudio (Mudo e troca PC ↔ Celular)",
        "diag_audio_ok": "wpctl e pactl disponíveis.",
        "diag_audio_warn": "Ferramenta(s) ausente(s): {missing}.",
        "diag_audio_fix": "Instale wireplumber (wpctl) e pipewire-pulse / libpulse (pactl) para usar Mudo e alternar áudio PC ↔ Celular.",
        "diag_kdec_name": "KDE Connect (opcional — SMS, bateria e arquivos)",
        "diag_kdec_disabled": "Integração desativada (você pode ativar pelo menu da bandeja).",
        "diag_kdec_ok": "Conectado a {name} via Wi-Fi (bateria: {battery}).",
        "diag_kdec_no_dev": "KDE Connect ativo, mas nenhum celular pareado está acessível no Wi-Fi.",
        "diag_kdec_no_dev_fix": "Abra o app KDE Connect no celular e no PC na mesma rede Wi-Fi para parear.",
        "diag_kdec_err": "Serviço org.kde.kdeconnect não encontrado.",
        "diag_kdec_fix": "Instale o KDE Connect (ex.: sudo pacman -S kdeconnect) e abra o aplicativo para ativar o daemon.",
        "tab_kdeconnect": "KDE Connect",
        "tray_kdec_toggle": "Integração KDE Connect",
        "kdec_title_none": "Nenhum celular no KDE Connect",
        "kdec_sub_offline": "Abra o KDE Connect no celular na mesma rede Wi-Fi.",
        "kdec_sub_missing": "KDE Connect não está rodando neste PC.",
        "kdec_battery_charging": "🔋 {pct}% • Carregando",
        "kdec_battery": "🔋 {pct}%",
        "kdec_battery_unknown": "Conectado via Wi-Fi",
        "kdec_btn_sms": "💬  Abrir SMS",
        "kdec_btn_ring": "🔔  Tocar celular",
        "kdec_btn_file": "📎  Enviar arquivo",
        "kdec_btn_ping": "📡  Enviar Ping",
        "kdec_btn_app": "⚙️  Abrir KDE Connect",
        "kdec_btn_disable": "Desativar esta aba",
        "btn_settings_tooltip": "Configurações",
        "tray_settings": "Configurações",
        "settings_window_title": "{app} — Configurações",
        "settings_sec_ringtone": "Toque no PC",
        "settings_ringtone_enable": "Tocar som no PC ao receber ligação",
        "settings_ringtone_label": "Toque:",
        "preset_classic": "Clássico",
        "preset_gentle": "Suave",
        "preset_modern": "Moderno",
        "preset_digital": "Digital",
        "preset_custom": "Arquivo de áudio personalizado...",
        "settings_btn_choose_audio": "Escolher áudio...",
        "settings_no_custom_file": "Nenhum arquivo escolhido",
        "settings_audio_dialog": "Escolher arquivo de toque",
        "settings_volume_label": "Volume: {vol}%",
        "settings_btn_test": "▶  Testar toque",
        "settings_btn_stop": "⏹  Parar",
        "settings_sec_integrations": "Integrações",
        "settings_kdec_enable": "Ativar aba KDE Connect (SMS, bateria e arquivos)",
        "settings_autostart_enable": "Iniciar minimizado na bandeja ao ligar o PC",
        "settings_auto_updates": "Verificar atualizações automaticamente no GitHub",
        "settings_audio_filter": "Áudio (*.wav *.ogg *.mp3 *.flac *.m4a *.opus);;Todos os arquivos (*)",
        "btn_whats_new": "Novidades",
        "whats_new_title": "{app} — Novidades da {tag}",
        "whats_new_open_gh": "Abrir no GitHub",
        "whats_new_empty": "Nenhuma nota de lançamento disponível.",
        "err_no_write_perm": "Sem permissão de escrita em {path}. Mova o aplicativo para uma pasta do seu usuário (ex.: ~/AppImages).",
        "err_py_syntax": "Arquivo Python baixado está corrompido (erro de sintaxe).",
        "restart_call_title": "Chamada em andamento",
        "restart_call_body": "Há uma ligação ativa agora. Reiniciar o BT Phone pode interromper o controle da chamada no PC.\n\nDeseja reiniciar mesmo assim?",
        "tray_dnd": "Não perturbe (pausar popup e toque)",
        "tray_dnd_tooltip": "{app} — Não perturbe ativo",
        "notif_act_answer": "Atender",
        "notif_act_reject": "Recusar",
        "notif_act_callback": "Retornar ligação",
        "btn_yes": "Sim",
        "btn_no": "Não",
        "settings_shortcuts_enable": "Atalhos globais Wayland (Ctrl+Alt+A / Ctrl+Alt+R)",
        "settings_shortcuts_tooltip": "Ctrl+Alt+A: Atender ligação recebida • Ctrl+Alt+R: Recusar ou desligar",
        "settings_shortcuts_unavail": "Portal XDG GlobalShortcuts indisponível neste compositor/desktop.",
        "help_tab_shortcuts": "Atalhos",
        "shortcuts_status_on": "<span style='color:#4ade80; font-weight:700;'>Ativado</span> (gerencie em Configurações ⚙)",
        "shortcuts_status_off": "<span style='color:#fbbf24; font-weight:700;'>Desativado</span> (ative em Configurações ⚙)",
        "shortcuts_html": (
            "<h3 style='color:#93c5fd; margin-top:0;'>Atalhos globais (Wayland)</h3>"
            "<p>Status atual: {status}</p>"
            "<ul>"
            "<li><b>Ctrl + Alt + A</b> — Atender ligação recebida</li>"
            "<li><b>Ctrl + Alt + R</b> — Recusar ou desligar ligação</li>"
            "</ul>"
            "<p style='color:#9ca3af;'>No KDE Plasma, você também pode personalizar essas teclas em "
            "<b>Configurações do Sistema → Atalhos</b>.</p>"
            "<h3 style='color:#93c5fd;'>Atalhos no Discador</h3>"
            "<ul>"
            "<li><b>Enter</b> — Ligar para o número digitado</li>"
            "<li><b>Ctrl + V</b> — Colar número formatado (remove espaços, parênteses e traços automaticamente)</li>"
            "<li><b>0–9, *, #, +</b> — Digitar número ou enviar tons DTMF durante a chamada</li>"
            "<li><b>Backspace</b> — Apagar último dígito</li>"
            "</ul>"
        ),
        "diag_shortcuts_name": "Atalhos globais Wayland (opcional)",
        "diag_shortcuts_disabled": "Desativado (ative em Configurações ⚙ se desejar).",
        "diag_shortcuts_ok": "Portal XDG GlobalShortcuts disponível (Ctrl+Alt+A / Ctrl+Alt+R).",
        "diag_shortcuts_unavail": "Portal org.freedesktop.portal.GlobalShortcuts indisponível neste compositor.",
        "diag_shortcuts_fix": "No KDE Plasma Wayland, verifique se xdg-desktop-portal-kde está instalado.",
        "shortcut_answer_desc": "Atender ligação recebida no BT Phone",
        "shortcut_reject_desc": "Recusar ou desligar ligação no BT Phone",
        "status_connected_bat": "{name} • 🔋 {pct}%",
        "status_reconnecting": "Reconectando ao celular...",
        "btn_reconnect": "Reconectar",
        "tray_reconnect": "Reconectar celular Bluetooth",
        "phone_selector_label": "Celular ativo:",
        "tab_recents_badge": "Recentes ({count})",
        "kdec_btn_text": "📋  Enviar texto",
        "kdec_text_dialog_title": "Enviar texto ou link",
        "kdec_text_dialog_prompt": "Digite ou cole o texto/link para enviar ao celular:",
        "kdec_msg_text": "Texto enviado para {name}!",
        "kdec_msg_files": "{count} arquivos enviados para {name}!",
        "kdec_device_label": "Celular:",
        "settings_sec_data": "Dados do aplicativo",
        "settings_data_desc": "O BT Phone nunca salva contatos nem histórico de chamadas no disco. Apenas suas preferências ficam em ~/.config/bt-phone/settings.json e os toques gerados ficam em /tmp.",
        "settings_btn_clear_tmp": "🧹  Limpar temporários",
        "settings_btn_reset_cfg": "↺  Restaurar padrões",
        "settings_btn_uninstall": "🗑️  Desinstalar e apagar tudo (inclui o AppImage)",
        "settings_btn_uninstall_src": "🗑️  Remover dados e atalhos (modo código-fonte)",
        "settings_tmp_done": "{count} arquivo(s) temporário(s) removido(s).",
        "settings_tmp_nothing": "Nenhum arquivo temporário encontrado.",
        "settings_reset_confirm_title": "Restaurar configurações?",
        "settings_reset_confirm_body": "Isso vai apagar suas preferências (~/.config/bt-phone) e voltar o BT Phone para os padrões.\n\nO aplicativo (.AppImage) e seus atalhos serão mantidos. Continuar?",
        "settings_reset_done": "Configurações apagadas e restauradas para o padrão.",
        "settings_reset_nothing": "Nenhuma configuração salva encontrada. Padrões restaurados.",
        "settings_uninstall_confirm_title": "Desinstalar BT Phone completamente?",
        "settings_uninstall_confirm_body": "ATENÇÃO: Isso vai encerrar o BT Phone e remover permanentemente:\n\n• Arquivos temporários (/tmp)\n• Configurações (~/.config/bt-phone)\n• Atalhos do menu, autostart e ícone\n• O próprio arquivo AppImage ({appimage})\n\nTem certeza que deseja desinstalar tudo?",
        "settings_uninstall_confirm_body_src": "Isso vai remover permanentemente:\n\n• Arquivos temporários (/tmp)\n• Configurações (~/.config/bt-phone)\n• Atalhos do menu, autostart e ícone\n\n(Como está rodando direto do código-fonte, o bt_phone.py não será apagado.) Continuar?",
        "kdec_msg_ring": "Tocando o celular ({name})...",
        "kdec_msg_ping": "Ping enviado para {name}!",
        "kdec_msg_file": "Arquivo '{fname}' enviado para {name}!",
        "kdec_msg_err": "Erro no KDE Connect: {err}",
        "kdec_file_dialog": "Escolher arquivo para enviar ao celular",
        "guide_html": (
            "<h3 style='color:#93c5fd; margin-top:0;'>1. Permissões no Android</h3>"
            "<p>Pareie o celular com o PC (<b>{host}</b>). Depois, no celular, abra "
            "<b>Configurações → Bluetooth</b>, toque na <b>engrenagem</b> ao lado de <b>{host}</b> e ajuste:</p>"
            "<ul>"
            "<li><b>Chamadas telefônicas:</b> <span style='color:#4ade80;'>ATIVADO</span> (obrigatório para atender e discar)</li>"
            "<li><b>Acesso a contatos:</b> <span style='color:#4ade80;'>ATIVADO</span> (para abas Contatos, Recentes e identificador de chamadas)</li>"
            "<li><b>Áudio de mídia:</b> <span style='color:#fbbf24;'>DESATIVADO</span> (recomendado, para continuar ouvindo vídeos e músicas no celular)</li>"
            "</ul>"
            "<h3 style='color:#93c5fd;'>2. Permissões no iPhone (iOS)</h3>"
            "<p>Pareie o iPhone com <b>{host}</b>. Em <b>Ajustes → Bluetooth</b>, toque no ícone <b>(i)</b> ao lado de <b>{host}</b>:</p>"
            "<ul>"
            "<li><b>Sincronizar Contatos:</b> <span style='color:#4ade80;'>ATIVADO</span> (marque Recentes e Todos os Contatos)</li>"
            "<li>Ligações (HFP) já funcionam automaticamente após o pareamento.</li>"
            "</ul>"
            "<h3 style='color:#93c5fd;'>3. Como funciona o áudio inteligente</h3>"
            "<ul>"
            "<li>Se você <b>atender no celular</b>, o áudio continua no celular.</li>"
            "<li>Se você <b>atender ou ligar pelo PC</b>, o áudio vai para o fone/microfone do PC.</li>"
            "<li>Durante qualquer chamada, use o botão no popup para trocar entre <b>PC ↔ Celular</b>.</li>"
            "</ul>"
            "<h3 style='color:#93c5fd;'>4. Integração opcional com KDE Connect</h3>"
            "<p>Se o <b>KDE Connect</b> estiver instalado e pareado na mesma rede Wi-Fi, a aba <b>KDE Connect</b> "
            "mostra a bateria do celular e dá acesso rápido a <b>SMS, Tocar celular, Enviar arquivo e Ping</b>. "
            "Você pode ativar ou desativar essa aba a qualquer momento pelo menu da bandeja.</p>"
            "<h3 style='color:#93c5fd;'>5. Privacidade e Inicialização</h3>"
            "<p>Contatos e histórico ficam <b>apenas em memória RAM</b> e somem ao desconectar. "
            "Para iniciar minimizado com o PC no KDE Plasma, adicione o AppImage em "
            "<b>Configurações do Sistema → Inicialização automática</b> com o argumento <code>--minimized</code>.</p>"
        ),
    },
    "en": {
        "bt_phone_default": "Bluetooth Phone",
        "your_pc": "your PC",
        "pbap_denied": (
            "Contacts access not authorized on your phone.\n"
            "On your phone, open Bluetooth → gear icon next to '{host}' → enable 'Contact sharing/access' and click Refresh."
        ),
        "pbap_transfer_fail": "Failed to transfer contacts from phone.",
        "pbap_load_err": "Could not load phone data: {err}",
        "pbap_timeout": "Timed out reading contacts from phone. Click Refresh to try again.",
        "contacts_disconnected": "Connect a phone to view contacts.",
        "history_disconnected": "Connect a phone to view call history.",
        "contacts_loading": "Loading contacts from phone...",
        "history_loading": "Loading call history from phone...",
        "contacts_loaded": "{count} contact(s) in memory",
        "contacts_empty": "No contacts found on phone.",
        "history_loaded": "{count} recent call(s) from phone in memory",
        "history_empty": "No recent calls found on phone.",
        "err_no_phone": "No phone connected via Bluetooth (HFP/Calls profile).",
        "err_dial": "Failed to dial: {err}",
        "err_answer": "Failed to answer: {err}",
        "err_hangup": "Failed to hang up: {err}",
        "err_sha_missing": "SHA-256 checksum not found in this release. Update cancelled for safety.",
        "err_not_elf": "Downloaded file is not a valid AppImage.",
        "err_sha_mismatch": "SHA-256 verification failed! Downloaded file does not match release checksum.",
        "err_py_incomplete": "Downloaded bt_phone.py appears incomplete.",
        "err_update_failed": "Update failed: {err}",
        "err_check_updates": "Failed to check for updates: {err}",
        "call_window_title": "{app} — Call",
        "call_incoming_title": "Incoming call",
        "call_unknown": "Unknown",
        "call_hidden_number": "Hidden number",
        "btn_answer": "Answer",
        "btn_reject": "Reject",
        "btn_mute": "Mute",
        "btn_muted": "Muted",
        "btn_keypad": "Keypad",
        "btn_hangup": "Hang up",
        "btn_pull_pc": "🖥️  Pull audio to PC",
        "btn_send_phone": "📱  Switch audio to phone",
        "audio_pc": "🔊 Audio: PC",
        "audio_phone": "📱 Audio: Phone",
        "state_incoming": "📞 Incoming call...",
        "state_dialing": "Dialing...",
        "state_alerting": "Ringing...",
        "state_active_timer": "🟢 In call • {mins:02d}:{rem:02d}",
        "state_active": "🟢 In call",
        "state_other": "State: {state}",
        "status_waiting": "Waiting for Bluetooth phone...",
        "status_connected": "Connected: {name}",
        "status_connect_prompt": "Connect your phone via Bluetooth",
        "btn_bluetooth": "Bluetooth",
        "btn_update": "Update",
        "btn_restart": "Restart",
        "update_available_banner": "New version available: {tag}",
        "update_downloading": "Downloading update... {pct}%",
        "update_done_banner": "Updated to {tag}! Restart the app to apply.",
        "tab_dialer": "Dialer",
        "tab_contacts": "Contacts",
        "tab_recents": "Recents",
        "placeholder_number": "Enter number...",
        "tooltip_backspace": "Backspace",
        "btn_plus_ddi": "+ (Code)",
        "btn_clear": "Clear",
        "btn_call": "📞  Call",
        "placeholder_search": "Search contact or number...",
        "btn_refresh": "Refresh",
        "btn_call_contact": "📞  Call selected contact",
        "btn_call_history": "📞  Call back selected entry",
        "no_search_match": "No contacts match your search.",
        "missed_label": "✕ Missed",
        "footer_tray": "v{ver} • Stays active in system tray when closed",
        "tray_waiting": "{app} — Waiting for Bluetooth phone",
        "tray_connected": "{app} — Connected: {name}",
        "tray_disconnected": "{app} — No Bluetooth phone connected",
        "tray_open": "Open Dialer",
        "tray_bt_settings": "Bluetooth Settings",
        "tray_refresh_conn": "Refresh connection",
        "tray_check_updates": "Check for updates",
        "tray_language": "Language / Idioma",
        "tray_quit": "Quit",
        "notif_up_to_date": "You are already on the latest version (v{ver}).",
        "notif_update_title": "{app} — Update available",
        "notif_update_body": "Version {tag} is available on GitHub. Open BT Phone to update.",
        "notif_updated_title": "{app} updated to {tag}",
        "notif_updated_body": "Restart BT Phone to apply the update.",
        "notif_incoming_title": "Incoming call",
        "notif_incoming_body": "{caller} is calling your phone.",
        "notif_missed_title": "Missed call",
        "notif_missed_body": "You missed a call from {caller}.",
        "unknown_number": "Unknown number",
        "btn_help_tooltip": "Help & Diagnostics",
        "tray_help": "Help & Diagnostics",
        "help_window_title": "{app} — Help & Diagnostics",
        "help_tab_diag": "Diagnostics",
        "help_tab_guide": "Setup Guide",
        "help_btn_retest": "Run checks again",
        "help_btn_copy": "📋 Copy diagnostics",
        "help_copied": "Diagnostics copied! (no personal data)",
        "help_btn_close": "Close",
        "help_summary_ok": "All good! Every requirement is working properly.",
        "help_summary_warn": "Almost ready — check the warnings below to enable everything.",
        "help_summary_err": "Found {count} issue(s). See how to fix them below.",
        "diag_pw_name": "PipeWire Telephony Service",
        "diag_pw_ok": "Active on session D-Bus (org.pipewire.Telephony).",
        "diag_pw_err": "org.pipewire.Telephony service not found.",
        "diag_pw_fix": "Requires PipeWire 1.4+ and WirePlumber 0.5+ with Bluetooth hfp_hf enabled. Try: systemctl --user restart pipewire wireplumber",
        "diag_bt_name": "Bluetooth Adapter & Handsfree Profile",
        "diag_bt_ok": "Adapter is powered on and advertising Handsfree (HFP).",
        "diag_bt_off": "Bluetooth adapter is turned off or not found.",
        "diag_bt_off_fix": "Turn on Bluetooth in System Settings or check your USB Bluetooth dongle.",
        "diag_bt_nohfp": "Bluetooth is on, but Handsfree profile (0000111e) is not advertised.",
        "diag_bt_nohfp_fix": "Restart WirePlumber (systemctl --user restart wireplumber) and verify PipeWire 1.4+ is installed.",
        "diag_phone_name": "Connected Phone (HFP Calls)",
        "diag_phone_ok": "Connected to: {name}.",
        "diag_phone_warn": "No phone connected for calls right now.",
        "diag_phone_fix": "Pair your phone over Bluetooth and enable 'Phone calls' in your phone's Bluetooth settings for '{host}'.",
        "diag_obex_name": "BlueZ OBEX Service (Contacts & Recents)",
        "diag_obex_ok": "org.bluez.obex service is active.",
        "diag_obex_err": "org.bluez.obex service is not running.",
        "diag_obex_fix": "Install bluez-obex and enable the service: systemctl --user enable --now obex",
        "diag_pbap_name": "Contacts & Recents Access (PBAP)",
        "diag_pbap_ok": "{contacts} contact(s) and {history} recent call(s) in memory.",
        "diag_pbap_wait": "Connect a phone first to check contacts access.",
        "diag_pbap_warn": "No contacts or call history loaded yet.",
        "diag_pbap_fix": "Android: Bluetooth → gear next to '{host}' → enable 'Contact sharing/access'. iPhone: Settings → Bluetooth → (i) → enable 'Sync Contacts'. Then click Refresh.",
        "diag_audio_name": "Audio Control (Mute & PC ↔ Phone switch)",
        "diag_audio_ok": "wpctl and pactl are available.",
        "diag_audio_warn": "Missing tool(s): {missing}.",
        "diag_audio_fix": "Install wireplumber (wpctl) and pipewire-pulse / libpulse (pactl) for Mute and PC ↔ Phone audio switching.",
        "diag_kdec_name": "KDE Connect (optional — SMS, battery & files)",
        "diag_kdec_disabled": "Integration disabled (you can enable it from the system tray menu).",
        "diag_kdec_ok": "Connected to {name} over Wi-Fi (battery: {battery}).",
        "diag_kdec_no_dev": "KDE Connect is running, but no paired phone is reachable over Wi-Fi.",
        "diag_kdec_no_dev_fix": "Open the KDE Connect app on your phone and PC on the same Wi-Fi network to pair.",
        "diag_kdec_err": "org.kde.kdeconnect service not found.",
        "diag_kdec_fix": "Install KDE Connect (e.g. sudo pacman -S kdeconnect) and launch it to start the daemon.",
        "tab_kdeconnect": "KDE Connect",
        "tray_kdec_toggle": "KDE Connect Integration",
        "kdec_title_none": "No phone on KDE Connect",
        "kdec_sub_offline": "Open KDE Connect on your phone on the same Wi-Fi network.",
        "kdec_sub_missing": "KDE Connect is not running on this PC.",
        "kdec_battery_charging": "🔋 {pct}% • Charging",
        "kdec_battery": "🔋 {pct}%",
        "kdec_battery_unknown": "Connected via Wi-Fi",
        "kdec_btn_sms": "💬  Open SMS",
        "kdec_btn_ring": "🔔  Ring phone",
        "kdec_btn_file": "📎  Send file",
        "kdec_btn_ping": "📡  Send Ping",
        "kdec_btn_app": "⚙️  Open KDE Connect",
        "kdec_btn_disable": "Disable this tab",
        "btn_settings_tooltip": "Settings",
        "tray_settings": "Settings",
        "settings_window_title": "{app} — Settings",
        "settings_sec_ringtone": "PC Ringtone",
        "settings_ringtone_enable": "Play ringtone on PC for incoming calls",
        "settings_ringtone_label": "Ringtone:",
        "preset_classic": "Classic",
        "preset_gentle": "Gentle",
        "preset_modern": "Modern",
        "preset_digital": "Digital",
        "preset_custom": "Custom audio file...",
        "settings_btn_choose_audio": "Choose audio...",
        "settings_no_custom_file": "No file selected",
        "settings_audio_dialog": "Choose ringtone audio file",
        "settings_volume_label": "Volume: {vol}%",
        "settings_btn_test": "▶  Test ringtone",
        "settings_btn_stop": "⏹  Stop",
        "settings_sec_integrations": "Integrations",
        "settings_kdec_enable": "Enable KDE Connect tab (SMS, battery & files)",
        "settings_autostart_enable": "Start minimized in system tray on login",
        "settings_auto_updates": "Automatically check for updates on GitHub",
        "settings_audio_filter": "Audio (*.wav *.ogg *.mp3 *.flac *.m4a *.opus);;All Files (*)",
        "btn_whats_new": "What's new",
        "whats_new_title": "{app} — What's new in {tag}",
        "whats_new_open_gh": "Open on GitHub",
        "whats_new_empty": "No release notes provided.",
        "err_no_write_perm": "No write permission in {path}. Move the app to a user-writable folder (e.g. ~/AppImages).",
        "err_py_syntax": "Downloaded Python file is corrupted (syntax error).",
        "restart_call_title": "Call in progress",
        "restart_call_body": "There is an active call right now. Restarting BT Phone may interrupt call controls on your PC.\n\nRestart anyway?",
        "tray_dnd": "Do Not Disturb (pause popup & ringtone)",
        "tray_dnd_tooltip": "{app} — Do Not Disturb active",
        "notif_act_answer": "Answer",
        "notif_act_reject": "Reject",
        "notif_act_callback": "Call back",
        "btn_yes": "Yes",
        "btn_no": "No",
        "settings_shortcuts_enable": "Global Wayland shortcuts (Ctrl+Alt+A / Ctrl+Alt+R)",
        "settings_shortcuts_tooltip": "Ctrl+Alt+A: Answer incoming call • Ctrl+Alt+R: Reject or hang up",
        "settings_shortcuts_unavail": "XDG GlobalShortcuts portal is unavailable on this compositor/desktop.",
        "help_tab_shortcuts": "Shortcuts",
        "shortcuts_status_on": "<span style='color:#4ade80; font-weight:700;'>Enabled</span> (manage in Settings ⚙)",
        "shortcuts_status_off": "<span style='color:#fbbf24; font-weight:700;'>Disabled</span> (enable in Settings ⚙)",
        "shortcuts_html": (
            "<h3 style='color:#93c5fd; margin-top:0;'>Global Shortcuts (Wayland)</h3>"
            "<p>Current status: {status}</p>"
            "<ul>"
            "<li><b>Ctrl + Alt + A</b> — Answer incoming call</li>"
            "<li><b>Ctrl + Alt + R</b> — Reject or hang up call</li>"
            "</ul>"
            "<p style='color:#9ca3af;'>On KDE Plasma, you can also customize these keys in "
            "<b>System Settings → Shortcuts</b>.</p>"
            "<h3 style='color:#93c5fd;'>Dialer Shortcuts</h3>"
            "<ul>"
            "<li><b>Enter</b> — Dial the entered number</li>"
            "<li><b>Ctrl + V</b> — Paste a formatted number (automatically strips spaces, dashes, and parentheses)</li>"
            "<li><b>0–9, *, #, +</b> — Type digits or send DTMF tones during an active call</li>"
            "<li><b>Backspace</b> — Delete last digit</li>"
            "</ul>"
        ),
        "diag_shortcuts_name": "Global Wayland shortcuts (optional)",
        "diag_shortcuts_disabled": "Disabled (enable in Settings ⚙ if desired).",
        "diag_shortcuts_ok": "XDG GlobalShortcuts portal available (Ctrl+Alt+A / Ctrl+Alt+R).",
        "diag_shortcuts_unavail": "org.freedesktop.portal.GlobalShortcuts portal unavailable on this compositor.",
        "diag_shortcuts_fix": "On KDE Plasma Wayland, make sure xdg-desktop-portal-kde is installed.",
        "shortcut_answer_desc": "Answer incoming call in BT Phone",
        "shortcut_reject_desc": "Reject or hang up call in BT Phone",
        "status_connected_bat": "{name} • 🔋 {pct}%",
        "status_reconnecting": "Reconnecting to phone...",
        "btn_reconnect": "Reconnect",
        "tray_reconnect": "Reconnect Bluetooth phone",
        "phone_selector_label": "Active phone:",
        "tab_recents_badge": "Recents ({count})",
        "kdec_btn_text": "📋  Send text",
        "kdec_text_dialog_title": "Send text or link",
        "kdec_text_dialog_prompt": "Enter or paste text/link to send to your phone:",
        "kdec_msg_text": "Text sent to {name}!",
        "kdec_msg_files": "{count} files sent to {name}!",
        "kdec_device_label": "Phone:",
        "settings_sec_data": "Application Data",
        "settings_data_desc": "BT Phone never saves contacts or call history to disk. Only your preferences are stored in ~/.config/bt-phone/settings.json and generated ringtones in /tmp.",
        "settings_btn_clear_tmp": "🧹  Clear temp files",
        "settings_btn_reset_cfg": "↺  Reset settings",
        "settings_btn_uninstall": "🗑️  Uninstall & delete everything (includes AppImage)",
        "settings_btn_uninstall_src": "🗑️  Remove data & shortcuts (source mode)",
        "settings_tmp_done": "Removed {count} temporary item(s).",
        "settings_tmp_nothing": "No temporary files found.",
        "settings_reset_confirm_title": "Reset settings?",
        "settings_reset_confirm_body": "This will delete your saved preferences (~/.config/bt-phone) and restore BT Phone defaults.\n\nYour AppImage and shortcuts will not be removed. Continue?",
        "settings_reset_done": "Settings deleted and restored to defaults.",
        "settings_reset_nothing": "No saved settings found. Defaults restored.",
        "settings_uninstall_confirm_title": "Completely uninstall BT Phone?",
        "settings_uninstall_confirm_body": "WARNING: This will close BT Phone and permanently delete:\n\n• Temporary files (/tmp)\n• Saved settings (~/.config/bt-phone)\n• App menu shortcut, autostart entry, and icon\n• The AppImage file itself ({appimage})\n\nAre you sure you want to uninstall everything?",
        "settings_uninstall_confirm_body_src": "This will permanently delete:\n\n• Temporary files (/tmp)\n• Saved settings (~/.config/bt-phone)\n• App menu shortcut, autostart entry, and icon\n\n(Running from source, so bt_phone.py will not be deleted.) Continue?",
        "kdec_msg_ring": "Ringing phone ({name})...",
        "kdec_msg_ping": "Ping sent to {name}!",
        "kdec_msg_file": "File '{fname}' sent to {name}!",
        "kdec_msg_err": "KDE Connect error: {err}",
        "kdec_file_dialog": "Choose file to send to phone",
        "guide_html": (
            "<h3 style='color:#93c5fd; margin-top:0;'>1. Android Permissions</h3>"
            "<p>Pair your phone with your PC (<b>{host}</b>). Then on your phone open "
            "<b>Settings → Bluetooth</b>, tap the <b>gear icon</b> next to <b>{host}</b> and set:</p>"
            "<ul>"
            "<li><b>Phone calls:</b> <span style='color:#4ade80;'>ON</span> (required to answer and place calls)</li>"
            "<li><b>Contact access / sharing:</b> <span style='color:#4ade80;'>ON</span> (for Contacts, Recents, and caller ID)</li>"
            "<li><b>Media audio:</b> <span style='color:#fbbf24;'>OFF</span> (recommended so videos/music keep playing on your phone)</li>"
            "</ul>"
            "<h3 style='color:#93c5fd;'>2. iPhone (iOS) Permissions</h3>"
            "<p>Pair your iPhone with <b>{host}</b>. In <b>Settings → Bluetooth</b>, tap the <b>(i)</b> icon next to <b>{host}</b>:</p>"
            "<ul>"
            "<li><b>Sync Contacts:</b> <span style='color:#4ade80;'>ON</span> (enable Recents and All Contacts)</li>"
            "<li>Phone calls (HFP) work automatically once paired.</li>"
            "</ul>"
            "<h3 style='color:#93c5fd;'>3. Smart Audio Routing</h3>"
            "<ul>"
            "<li>If you <b>answer on your phone</b>, audio stays on your phone.</li>"
            "<li>If you <b>answer or dial from your PC</b>, audio routes to your PC headset/mic.</li>"
            "<li>Mid-call, use the popup button to switch <b>PC ↔ Phone</b> anytime.</li>"
            "</ul>"
            "<h3 style='color:#93c5fd;'>4. Optional KDE Connect Integration</h3>"
            "<p>If <b>KDE Connect</b> is installed and paired on the same Wi-Fi network, the optional <b>KDE Connect</b> "
            "tab shows phone battery and quick actions for <b>SMS, Ring phone, Send file, and Ping</b>. "
            "You can toggle this tab on or off anytime from Settings (⚙) or the system tray menu.</p>"
            "<h3 style='color:#93c5fd;'>5. Privacy & Autostart</h3>"
            "<p>Contacts and call history live <b>in RAM only</b> and are cleared on disconnect. "
            "You can enable autostart directly in <b>Settings (⚙)</b>.</p>"
        ),
    },
    "es": {
        "bt_phone_default": "Teléfono Bluetooth",
        "your_pc": "tu PC",
        "pbap_denied": (
            "Acceso a contactos no autorizado en el teléfono.\n"
            "En tu teléfono, abre Bluetooth → engranaje junto a '{host}' → activa 'Acceso a contactos' y haz clic en Actualizar."
        ),
        "pbap_transfer_fail": "Error al transferir los contactos desde el teléfono.",
        "pbap_load_err": "No se pudieron cargar los datos del teléfono: {err}",
        "pbap_timeout": "Tiempo agotado al leer los contactos del teléfono. Haz clic en Actualizar para intentarlo de nuevo.",
        "contacts_disconnected": "Conecta un teléfono para ver los contactos.",
        "history_disconnected": "Conecta un teléfono para ver el historial de llamadas.",
        "contacts_loading": "Cargando contactos del teléfono...",
        "history_loading": "Cargando historial de llamadas...",
        "contacts_loaded": "{count} contacto(s) en memoria",
        "contacts_empty": "No se encontraron contactos en el teléfono.",
        "history_loaded": "{count} llamada(s) reciente(s) del teléfono en memoria",
        "history_empty": "No se encontraron llamadas recientes en el teléfono.",
        "err_no_phone": "No hay ningún teléfono conectado por Bluetooth (perfil Llamadas/HFP).",
        "err_dial": "Error al marcar: {err}",
        "err_answer": "Error al contestar: {err}",
        "err_hangup": "Error al colgar: {err}",
        "err_sha_missing": "No se encontró el checksum SHA-256 en esta versión. Actualización cancelada por seguridad.",
        "err_not_elf": "El archivo descargado no es un AppImage válido.",
        "err_sha_mismatch": "¡Falló la verificación SHA-256! El archivo descargado no coincide con la versión publicada.",
        "err_py_incomplete": "El archivo bt_phone.py descargado parece incompleto.",
        "err_update_failed": "Error al actualizar: {err}",
        "err_check_updates": "Error al buscar actualizaciones: {err}",
        "call_window_title": "{app} — Llamada",
        "call_incoming_title": "Llamada entrante",
        "call_unknown": "Desconocido",
        "call_hidden_number": "Número oculto",
        "btn_answer": "Contestar",
        "btn_reject": "Rechazar",
        "btn_mute": "Silenciar",
        "btn_muted": "Silenciado",
        "btn_keypad": "Teclado",
        "btn_hangup": "Colgar",
        "btn_pull_pc": "🖥️  Pasar audio al PC",
        "btn_send_phone": "📱  Pasar audio al teléfono",
        "audio_pc": "🔊 Audio actual: PC",
        "audio_phone": "📱 Audio actual: Teléfono",
        "state_incoming": "📞 Llamada entrante...",
        "state_dialing": "Marcando...",
        "state_alerting": "Llamando...",
        "state_active_timer": "🟢 En llamada • {mins:02d}:{rem:02d}",
        "state_active": "🟢 En llamada",
        "state_other": "Estado: {state}",
        "status_waiting": "Esperando teléfono Bluetooth...",
        "status_connected": "Conectado: {name}",
        "status_connect_prompt": "Conecta tu teléfono por Bluetooth",
        "btn_bluetooth": "Bluetooth",
        "btn_update": "Actualizar",
        "btn_restart": "Reiniciar",
        "update_available_banner": "Nueva versión disponible: {tag}",
        "update_downloading": "Descargando actualización... {pct}%",
        "update_done_banner": "¡Actualizado a {tag}! Reinicia la app para aplicar.",
        "tab_dialer": "Marcador",
        "tab_contacts": "Contactos",
        "tab_recents": "Recientes",
        "placeholder_number": "Ingresa el número...",
        "tooltip_backspace": "Borrar",
        "btn_plus_ddi": "+ (Código)",
        "btn_clear": "Limpiar",
        "btn_call": "📞  Llamar",
        "placeholder_search": "Buscar contacto o número...",
        "btn_refresh": "Actualizar",
        "btn_call_contact": "📞  Llamar al contacto seleccionado",
        "btn_call_history": "📞  Devolver llamada seleccionada",
        "no_search_match": "Ningún contacto coincide con la búsqueda.",
        "missed_label": "✕ Perdida",
        "footer_tray": "v{ver} • Sigue activo en la bandeja del sistema al cerrar",
        "tray_waiting": "{app} — Esperando teléfono Bluetooth",
        "tray_connected": "{app} — Conectado: {name}",
        "tray_disconnected": "{app} — Ningún teléfono Bluetooth conectado",
        "tray_open": "Abrir Marcador",
        "tray_bt_settings": "Configuración de Bluetooth",
        "tray_refresh_conn": "Actualizar conexión",
        "tray_check_updates": "Buscar actualizaciones",
        "tray_language": "Idioma / Language",
        "tray_quit": "Salir",
        "notif_up_to_date": "Ya tienes la versión más reciente (v{ver}).",
        "notif_update_title": "{app} — Actualización disponible",
        "notif_update_body": "La versión {tag} está disponible en GitHub. Abre BT Phone para actualizar.",
        "notif_updated_title": "{app} actualizado a {tag}",
        "notif_updated_body": "Reinicia BT Phone para aplicar la actualización.",
        "notif_incoming_title": "Llamada entrante",
        "notif_incoming_body": "{caller} está llamando a tu teléfono.",
        "notif_missed_title": "Llamada perdida",
        "notif_missed_body": "Perdiste una llamada de {caller}.",
        "unknown_number": "Número desconocido",
        "btn_help_tooltip": "Ayuda y Diagnóstico",
        "tray_help": "Ayuda y Diagnóstico",
        "help_window_title": "{app} — Ayuda y Diagnóstico",
        "help_tab_diag": "Diagnóstico",
        "help_tab_guide": "Guía de configuración",
        "help_btn_retest": "Probar de nuevo",
        "help_btn_copy": "📋 Copiar diagnóstico",
        "help_copied": "¡Diagnóstico copiado! (sin datos personales)",
        "help_btn_close": "Cerrar",
        "help_summary_ok": "¡Todo bien! Todos los requisitos funcionan correctamente.",
        "help_summary_warn": "Casi listo — revisa los avisos abajo para activar todo.",
        "help_summary_err": "Se encontraron {count} problema(s). Mira cómo resolverlos abajo.",
        "diag_pw_name": "Servicio PipeWire Telephony",
        "diag_pw_ok": "Activo en el D-Bus de sesión (org.pipewire.Telephony).",
        "diag_pw_err": "No se encontró el servicio org.pipewire.Telephony.",
        "diag_pw_fix": "Requiere PipeWire 1.4+ y WirePlumber 0.5+ con perfil Bluetooth hfp_hf activo. Prueba: systemctl --user restart pipewire wireplumber",
        "diag_bt_name": "Adaptador Bluetooth y perfil Handsfree",
        "diag_bt_ok": "Adaptador encendido y anunciando el perfil Handsfree (HFP).",
        "diag_bt_off": "El adaptador Bluetooth está apagado o no se encontró.",
        "diag_bt_off_fix": "Enciende el Bluetooth en la Configuración del Sistema o revisa tu adaptador USB Bluetooth.",
        "diag_bt_nohfp": "Bluetooth encendido, pero el perfil Handsfree (0000111e) no está anunciado.",
        "diag_bt_nohfp_fix": "Reinicia WirePlumber (systemctl --user restart wireplumber) y verifica que PipeWire 1.4+ esté instalado.",
        "diag_phone_name": "Teléfono conectado (Llamadas HFP)",
        "diag_phone_ok": "Conectado a: {name}.",
        "diag_phone_warn": "Ningún teléfono conectado para llamadas en este momento.",
        "diag_phone_fix": "Empareja tu teléfono por Bluetooth y activa 'Llamadas telefónicas' en la configuración Bluetooth de '{host}' en el teléfono.",
        "diag_obex_name": "Servicio BlueZ OBEX (Contactos y Recientes)",
        "diag_obex_ok": "Servicio org.bluez.obex activo.",
        "diag_obex_err": "El servicio org.bluez.obex no está ejecutándose.",
        "diag_obex_fix": "Instala bluez-obex y activa el servicio: systemctl --user enable --now obex",
        "diag_pbap_name": "Permiso de Contactos y Recientes (PBAP)",
        "diag_pbap_ok": "{contacts} contacto(s) y {history} llamada(s) reciente(s) en memoria.",
        "diag_pbap_wait": "Conecta primero un teléfono para probar el acceso a contactos.",
        "diag_pbap_warn": "Aún no se cargaron contactos ni historial.",
        "diag_pbap_fix": "Android: Bluetooth → engranaje de '{host}' → activa 'Acceso a contactos'. iPhone: Ajustes → Bluetooth → (i) → activa 'Sincronizar contactos'. Luego haz clic en Actualizar.",
        "diag_audio_name": "Control de audio (Silenciar y cambio PC ↔ Teléfono)",
        "diag_audio_ok": "wpctl y pactl disponibles.",
        "diag_audio_warn": "Herramienta(s) faltante(s): {missing}.",
        "diag_audio_fix": "Instala wireplumber (wpctl) y pipewire-pulse / libpulse (pactl) para Silenciar y cambiar audio PC ↔ Teléfono.",
        "diag_kdec_name": "KDE Connect (opcional — SMS, batería y archivos)",
        "diag_kdec_disabled": "Integración desactivada (puedes activarla en Configuración ⚙ o en la bandeja).",
        "diag_kdec_ok": "Conectado a {name} por Wi-Fi (batería: {battery}).",
        "diag_kdec_no_dev": "KDE Connect activo, pero ningún teléfono emparejado es accesible por Wi-Fi.",
        "diag_kdec_no_dev_fix": "Abre la app KDE Connect en tu teléfono y en el PC en la misma red Wi-Fi para emparejar.",
        "diag_kdec_err": "No se encontró el servicio org.kde.kdeconnect.",
        "diag_kdec_fix": "Instala KDE Connect (ej.: sudo pacman -S kdeconnect) y ábrelo para iniciar el demonio.",
        "tab_kdeconnect": "KDE Connect",
        "tray_kdec_toggle": "Integración KDE Connect",
        "kdec_title_none": "Ningún teléfono en KDE Connect",
        "kdec_sub_offline": "Abre KDE Connect en tu teléfono en la misma red Wi-Fi.",
        "kdec_sub_missing": "KDE Connect no está ejecutándose en este PC.",
        "kdec_battery_charging": "🔋 {pct}% • Cargando",
        "kdec_battery": "🔋 {pct}%",
        "kdec_battery_unknown": "Conectado por Wi-Fi",
        "kdec_btn_sms": "💬  Abrir SMS",
        "kdec_btn_ring": "🔔  Hacer sonar",
        "kdec_btn_file": "📎  Enviar archivo",
        "kdec_btn_ping": "📡  Enviar Ping",
        "kdec_btn_app": "⚙️  Abrir KDE Connect",
        "kdec_btn_disable": "Desactivar esta pestaña",
        "btn_settings_tooltip": "Configuración",
        "tray_settings": "Configuración",
        "settings_window_title": "{app} — Configuración",
        "settings_sec_ringtone": "Tono en el PC",
        "settings_ringtone_enable": "Reproducir tono en el PC al recibir llamadas",
        "settings_ringtone_label": "Tono:",
        "preset_classic": "Clásico",
        "preset_gentle": "Suave",
        "preset_modern": "Moderno",
        "preset_digital": "Digital",
        "preset_custom": "Archivo de audio personalizado...",
        "settings_btn_choose_audio": "Elegir audio...",
        "settings_no_custom_file": "Ningún archivo seleccionado",
        "settings_audio_dialog": "Elegir archivo de tono",
        "settings_volume_label": "Volumen: {vol}%",
        "settings_btn_test": "▶  Probar tono",
        "settings_btn_stop": "⏹  Detener",
        "settings_sec_integrations": "Integraciones y Sistema",
        "settings_kdec_enable": "Activar pestaña KDE Connect (SMS, batería y archivos)",
        "settings_autostart_enable": "Iniciar minimizado en la bandeja al encender el PC",
        "settings_auto_updates": "Buscar actualizaciones automáticamente en GitHub",
        "settings_audio_filter": "Audio (*.wav *.ogg *.mp3 *.flac *.m4a *.opus);;Todos los archivos (*)",
        "btn_whats_new": "Novedades",
        "whats_new_title": "{app} — Novedades de {tag}",
        "whats_new_open_gh": "Abrir en GitHub",
        "whats_new_empty": "No se proporcionaron notas de la versión.",
        "err_no_write_perm": "Sin permiso de escritura en {path}. Mueve la app a una carpeta de tu usuario (ej. ~/AppImages).",
        "err_py_syntax": "El archivo Python descargado está dañado (error de sintaxis).",
        "restart_call_title": "Llamada en curso",
        "restart_call_body": "Hay una llamada activa ahora. Reiniciar BT Phone puede interrumpir el control de la llamada en el PC.\n\n¿Reiniciar de todos modos?",
        "tray_dnd": "No molestar (pausar popup y tono)",
        "tray_dnd_tooltip": "{app} — No molestar activo",
        "notif_act_answer": "Contestar",
        "notif_act_reject": "Rechazar",
        "notif_act_callback": "Devolver llamada",
        "btn_yes": "Sí",
        "btn_no": "No",
        "settings_shortcuts_enable": "Atajos globales Wayland (Ctrl+Alt+A / Ctrl+Alt+R)",
        "settings_shortcuts_tooltip": "Ctrl+Alt+A: Contestar llamada entrante • Ctrl+Alt+R: Rechazar o colgar",
        "settings_shortcuts_unavail": "El portal XDG GlobalShortcuts no está disponible en este compositor/escritorio.",
        "help_tab_shortcuts": "Atajos",
        "shortcuts_status_on": "<span style='color:#4ade80; font-weight:700;'>Activado</span> (gestiona en Configuración ⚙)",
        "shortcuts_status_off": "<span style='color:#fbbf24; font-weight:700;'>Desactivado</span> (actívalo en Configuración ⚙)",
        "shortcuts_html": (
            "<h3 style='color:#93c5fd; margin-top:0;'>Atajos globales (Wayland)</h3>"
            "<p>Estado actual: {status}</p>"
            "<ul>"
            "<li><b>Ctrl + Alt + A</b> — Contestar llamada entrante</li>"
            "<li><b>Ctrl + Alt + R</b> — Rechazar o colgar llamada</li>"
            "</ul>"
            "<p style='color:#9ca3af;'>En KDE Plasma también puedes personalizar estas teclas en "
            "<b>Preferencias del sistema → Accesos rápidos</b>.</p>"
            "<h3 style='color:#93c5fd;'>Atajos en el Marcador</h3>"
            "<ul>"
            "<li><b>Enter</b> — Llamar al número escrito</li>"
            "<li><b>Ctrl + V</b> — Pegar número con formato (limpia espacios, paréntesis y guiones automáticamente)</li>"
            "<li><b>0–9, *, #, +</b> — Escribir dígitos o enviar tonos DTMF durante una llamada</li>"
            "<li><b>Retroceso (Backspace)</b> — Borrar el último dígito</li>"
            "</ul>"
        ),
        "diag_shortcuts_name": "Atajos globales Wayland (opcional)",
        "diag_shortcuts_disabled": "Desactivado (actívalo en Configuración ⚙ si lo deseas).",
        "diag_shortcuts_ok": "Portal XDG GlobalShortcuts disponible (Ctrl+Alt+A / Ctrl+Alt+R).",
        "diag_shortcuts_unavail": "Portal org.freedesktop.portal.GlobalShortcuts no disponible en este compositor.",
        "diag_shortcuts_fix": "En KDE Plasma Wayland, verifica que xdg-desktop-portal-kde esté instalado.",
        "shortcut_answer_desc": "Contestar llamada entrante en BT Phone",
        "shortcut_reject_desc": "Rechazar o colgar llamada en BT Phone",
        "status_connected_bat": "{name} • 🔋 {pct}%",
        "status_reconnecting": "Reconectando al teléfono...",
        "btn_reconnect": "Reconectar",
        "tray_reconnect": "Reconectar teléfono Bluetooth",
        "phone_selector_label": "Teléfono activo:",
        "tab_recents_badge": "Recientes ({count})",
        "kdec_btn_text": "📋  Enviar texto",
        "kdec_text_dialog_title": "Enviar texto o enlace",
        "kdec_text_dialog_prompt": "Escribe o pega el texto/enlace para enviar al teléfono:",
        "kdec_msg_text": "¡Texto enviado a {name}!",
        "kdec_msg_files": "¡{count} archivos enviados a {name}!",
        "kdec_device_label": "Teléfono:",
        "settings_sec_data": "Datos de la aplicación",
        "settings_data_desc": "BT Phone nunca guarda contactos ni historial en disco. Solo tus preferencias se guardan en ~/.config/bt-phone/settings.json y los tonos generados en /tmp.",
        "settings_btn_clear_tmp": "🧹  Limpiar temporales",
        "settings_btn_reset_cfg": "↺  Restaurar valores",
        "settings_btn_uninstall": "🗑️  Desinstalar y borrar todo (incluye AppImage)",
        "settings_btn_uninstall_src": "🗑️  Borrar datos y accesos (modo código fuente)",
        "settings_tmp_done": "Se eliminaron {count} elemento(s) temporal(es).",
        "settings_tmp_nothing": "No se encontraron archivos temporales.",
        "settings_reset_confirm_title": "¿Restaurar configuración?",
        "settings_reset_confirm_body": "Esto borrará tus preferencias (~/.config/bt-phone) y volverá BT Phone a los valores predeterminados.\n\nEl AppImage y los accesos directos se mantendrán. ¿Continuar?",
        "settings_reset_done": "Configuración borrada y restaurada a los valores predeterminados.",
        "settings_reset_nothing": "No se encontró configuración guardada. Valores restaurados.",
        "settings_uninstall_confirm_title": "¿Desinstalar BT Phone por completo?",
        "settings_uninstall_confirm_body": "ATENCIÓN: Esto cerrará BT Phone y eliminará permanentemente:\n\n• Archivos temporales (/tmp)\n• Configuración guardada (~/.config/bt-phone)\n• Acceso del menú, inicio automático e icono\n• El propio archivo AppImage ({appimage})\n\n¿Seguro que deseas desinstalar todo?",
        "settings_uninstall_confirm_body_src": "Esto eliminará permanentemente:\n\n• Archivos temporales (/tmp)\n• Configuración guardada (~/.config/bt-phone)\n• Acceso del menú, inicio automático e icono\n\n(Ejecutando desde código fuente, bt_phone.py no será eliminado.) ¿Continuar?",
        "kdec_msg_ring": "Haciendo sonar el teléfono ({name})...",
        "kdec_msg_ping": "¡Ping enviado a {name}!",
        "kdec_msg_file": "¡Archivo '{fname}' enviado a {name}!",
        "kdec_msg_err": "Error de KDE Connect: {err}",
        "kdec_file_dialog": "Elegir archivo para enviar al teléfono",
        "guide_html": (
            "<h3 style='color:#93c5fd; margin-top:0;'>1. Permisos en Android</h3>"
            "<p>Empareja tu teléfono con tu PC (<b>{host}</b>). Luego en tu teléfono abre "
            "<b>Ajustes → Bluetooth</b>, toca el <b>engranaje</b> junto a <b>{host}</b> y configura:</p>"
            "<ul>"
            "<li><b>Llamadas telefónicas:</b> <span style='color:#4ade80;'>ACTIVADO</span> (obligatorio para contestar y marcar)</li>"
            "<li><b>Acceso a contactos:</b> <span style='color:#4ade80;'>ACTIVADO</span> (para Contactos, Recientes e identificador)</li>"
            "<li><b>Audio multimedia:</b> <span style='color:#fbbf24;'>DESACTIVADO</span> (recomendado para seguir escuchando videos y música en el teléfono)</li>"
            "</ul>"
            "<h3 style='color:#93c5fd;'>2. Permisos en iPhone (iOS)</h3>"
            "<p>Empareja tu iPhone con <b>{host}</b>. En <b>Ajustes → Bluetooth</b>, toca el icono <b>(i)</b> junto a <b>{host}</b>:</p>"
            "<ul>"
            "<li><b>Sincronizar contactos:</b> <span style='color:#4ade80;'>ACTIVADO</span> (activa Recientes y Todos los contactos)</li>"
            "<li>Las llamadas (HFP) funcionan automáticamente al emparejar.</li>"
            "</ul>"
            "<h3 style='color:#93c5fd;'>3. Audio inteligente</h3>"
            "<ul>"
            "<li>Si <b>contestas en el teléfono</b>, el audio se queda en el teléfono.</li>"
            "<li>Si <b>contestas o llamas desde el PC</b>, el audio va a tus auriculares/micrófono del PC.</li>"
            "<li>Durante la llamada, usa el botón del popup para cambiar <b>PC ↔ Teléfono</b> cuando quieras.</li>"
            "</ul>"
            "<h3 style='color:#93c5fd;'>4. Integración opcional con KDE Connect</h3>"
            "<p>Si <b>KDE Connect</b> está instalado y emparejado en la misma red Wi-Fi, la pestaña opcional <b>KDE Connect</b> "
            "muestra la batería y accesos rápidos para <b>SMS, Hacer sonar, Enviar archivo y Ping</b>. "
            "Puedes activarla o desactivarla en Configuración (⚙) o desde la bandeja.</p>"
            "<h3 style='color:#93c5fd;'>5. Privacidad e inicio automático</h3>"
            "<p>Contactos e historial viven <b>solo en memoria RAM</b> y se borran al desconectar. "
            "Puedes activar el inicio automático directamente en <b>Configuración (⚙)</b>.</p>"
        ),
    },
}


def detect_language(argv: list[str] | None = None, env: dict[str, str] | None = None) -> str:
    """Detecta idioma por CLI (--lang=en/pt/es) ou locale do sistema (pt* -> pt, es* -> es, resto -> en)."""
    args = sys.argv[1:] if argv is None else argv
    for i, arg in enumerate(args):
        val = ""
        if arg.startswith("--lang="):
            val = arg.split("=", 1)[1].strip().lower()
        elif arg == "--lang" and i + 1 < len(args):
            val = args[i + 1].strip().lower()
        if val.startswith("pt"):
            return "pt"
        if val.startswith("es"):
            return "es"
        if val.startswith("en"):
            return "en"

    environ = os.environ if env is None else env
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        val = (environ.get(var) or "").strip().lower()
        if val and val != "c" and val != "posix":
            if val.startswith("pt"):
                return "pt"
            if val.startswith("es"):
                return "es"
            return "en"
    return "en"


CURRENT_LANG = detect_language()


def set_language(lang: str) -> str:
    global CURRENT_LANG
    low = str(lang).lower()
    if low.startswith("pt"):
        CURRENT_LANG = "pt"
    elif low.startswith("es"):
        CURRENT_LANG = "es"
    else:
        CURRENT_LANG = "en"
    return CURRENT_LANG


def tr(key: str, **kwargs) -> str:
    table = TRANSLATIONS.get(CURRENT_LANG, TRANSLATIONS["en"])
    text = table.get(key) or TRANSLATIONS["en"].get(key) or key
    return text.format(**kwargs) if kwargs else text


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
    padding: 8px 10px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    margin-right: 3px;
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


def load_settings(path: Path | None = None) -> dict:
    """Carrega preferências do usuário (sem criar nenhum arquivo no disco se não existir)."""
    cfg = dict(DEFAULT_SETTINGS)
    target = path or SETTINGS_FILE
    try:
        if target.exists():
            raw = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                cfg.update(raw)
    except Exception:
        pass
    return cfg


def save_settings(cfg: dict, path: Path | None = None) -> None:
    target = path or SETTINGS_FILE
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(cfg, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


def get_safe_appimage_path(env_val: str | None = None) -> Path | None:
    """Retorna o Path do AppImage apenas se for um arquivo regular ELF do usuário atual."""
    raw = os.environ.get("APPIMAGE") if env_val is None else env_val
    if not raw or not isinstance(raw, str):
        return None
    p = Path(raw)
    try:
        if p.is_symlink() or not p.is_file():
            return None
        st = p.lstat()
        if hasattr(os, "getuid") and st.st_uid != os.getuid():
            return None
        if not p.name.lower().endswith(".appimage"):
            return None
        with open(p, "rb") as f:
            if f.read(4) != b"\x7fELF":
                return None
        return p.resolve()
    except OSError:
        return None


def _is_owned_non_symlink(path: Path) -> bool:
    try:
        if path.is_symlink():
            return False
        st = path.lstat()
        if hasattr(os, "getuid") and st.st_uid != os.getuid():
            return False
        return True
    except OSError:
        return False


def clear_temp_files(
    tmp_dir: Path | None = None,
    appimage_path: str | None = None,
) -> list[str]:
    """Apaga apenas arquivos temporários regeneráveis do usuário atual (sem seguir symlinks)."""
    removed: list[str] = []
    tmp_root = tmp_dir or Path(tempfile.gettempdir())
    try:
        for p in tmp_root.glob("bt-phone-ringtone-*.wav"):
            if _is_owned_non_symlink(p) and p.is_file():
                try:
                    p.unlink(missing_ok=True)
                    removed.append(str(p))
                except Exception:
                    pass
        for d in tmp_root.glob("bt-phone-pbap-*"):
            if _is_owned_non_symlink(d) and d.is_dir():
                try:
                    shutil.rmtree(d)
                    removed.append(str(d))
                except Exception:
                    pass
    except Exception:
        pass

    ai = get_safe_appimage_path(appimage_path)
    if ai:
        upd_tmp = ai.with_name(ai.name + ".update.tmp")
        if _is_owned_non_symlink(upd_tmp) and upd_tmp.is_file():
            try:
                upd_tmp.unlink(missing_ok=True)
                removed.append(str(upd_tmp))
            except Exception:
                pass
    return removed


def reset_settings_data(
    settings_dir: Path | None = None,
    legacy_dir: Path | None = None,
) -> list[str]:
    """Apaga apenas as configurações salvas (~/.config/bt-phone e legado), mantendo o app."""
    removed: list[str] = []
    for folder in (settings_dir or SETTINGS_DIR, legacy_dir or LEGACY_DATA_DIR):
        if folder.exists():
            try:
                shutil.rmtree(folder)
                removed.append(str(folder))
            except Exception:
                pass
    return removed


def is_autostart_enabled(autostart_file: Path | None = None) -> bool:
    target = autostart_file or DESKTOP_AUTOSTART_FILE
    return target.exists()


def set_autostart_enabled(
    enabled: bool,
    autostart_file: Path | None = None,
    exec_cmd: str | None = None,
) -> bool:
    """Cria ou remove ~/.config/autostart/bt-phone.desktop com --minimized."""
    target = autostart_file or DESKTOP_AUTOSTART_FILE
    if not enabled:
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass
        return False

    if exec_cmd is None:
        safe_ai = get_safe_appimage_path()
        if safe_ai is not None:
            exec_cmd = f'"{safe_ai}" --minimized'
        else:
            exec_cmd = f'"{sys.executable}" "{Path(__file__).resolve()}" --minimized'

    icon_val = str(INSTALLED_ICON_FILE) if INSTALLED_ICON_FILE.exists() else "bt-phone"
    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "Comment=Bluetooth phone dialer and call manager for Linux\n"
        f"Exec={exec_cmd}\n"
        f"Icon={icon_val}\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n"
        "X-KDE-autostart-after=panel\n"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return True


def _cmd_first_line(cmd: list[str]) -> str:
    try:
        out = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT, timeout=2)
        for line in out.splitlines():
            if line.strip():
                return line.strip()
    except Exception:
        pass
    return "unknown"


def _read_distro_name() -> str:
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return "Linux"


def format_diagnostics_report(checks: list[dict]) -> str:
    """Formata um relatório técnico anônimo (sem contatos, números ou nomes de celular) para issues."""
    desktop = os.environ.get("XDG_CURRENT_DESKTOP") or "unknown"
    session = os.environ.get("XDG_SESSION_TYPE") or "unknown"
    pw_ver = _cmd_first_line(["pipewire", "--version"])
    wp_ver = _cmd_first_line(["wireplumber", "--version"])
    mode = "AppImage" if get_safe_appimage_path() else "Source (python3)"

    lines = [
        f"BT Phone: v{APP_VERSION} ({mode})",
        f"OS: {_read_distro_name()}",
        f"Desktop: {desktop} ({session})",
        f"PipeWire: {pw_ver}",
        f"WirePlumber: {wp_ver}",
        "",
        "Checks:",
    ]
    for idx, c in enumerate(checks, start=1):
        tag = {"ok": "OK", "warn": "WARN", "error": "ERROR"}.get(c.get("status", ""), "INFO")
        # Usa apenas id/nome genérico e status (nunca inclui nome do celular ou contatos)
        lines.append(f"- [{tag}] Check #{idx}: {c.get('name', '')}")
    return "\n".join(lines)


def uninstall_app_files(
    settings_dir: Path | None = None,
    legacy_dir: Path | None = None,
    tmp_dir: Path | None = None,
    extra_files: list[Path] | None = None,
    appimage_path: str | None = None,
) -> list[str]:
    """Remove temporários, configurações, atalhos do menu/autostart e ícone."""
    removed: list[str] = []
    removed.extend(clear_temp_files(tmp_dir=tmp_dir, appimage_path=appimage_path))
    removed.extend(reset_settings_data(settings_dir=settings_dir, legacy_dir=legacy_dir))
    files = (
        extra_files
        if extra_files is not None
        else [DESKTOP_MENU_FILE, DESKTOP_AUTOSTART_FILE, INSTALLED_ICON_FILE]
    )
    for fpath in files:
        if fpath.exists() or fpath.is_symlink():
            try:
                fpath.unlink(missing_ok=True)
                removed.append(str(fpath))
            except Exception:
                pass
    return removed


def generate_builtin_ringtone_wav(preset: str, out_path: Path) -> Path:
    """Gera um arquivo WAV limpo de toque em memória/tmp sem dependências externas."""
    sr = 22050
    samples: list[float] = []

    def add_tone(freqs: list[float], dur_s: float, amp: float = 0.35, decay: float = 0.0) -> None:
        n = int(sr * dur_s)
        fade = max(1, int(sr * 0.012))
        for i in range(n):
            t = i / sr
            env = 1.0
            if i < fade:
                env = i / fade
            elif i > n - fade:
                env = (n - i) / fade
            if decay > 0:
                env *= math.exp(-decay * t)
            val = sum(math.sin(2.0 * math.pi * f * t) for f in freqs) / max(1, len(freqs))
            samples.append(val * amp * env)

    def add_silence(dur_s: float) -> None:
        samples.extend([0.0] * int(sr * dur_s))

    if preset == "gentle":
        for freq in (523.25, 659.25, 783.99, 1046.50):
            add_tone([freq, freq * 2.0], 0.28, amp=0.32, decay=4.5)
            add_silence(0.04)
    elif preset == "modern":
        for freq in (880.0, 1108.73, 1318.51, 880.0, 1318.51):
            add_tone([freq], 0.16, amp=0.34, decay=6.0)
            add_silence(0.05)
    elif preset == "digital":
        for _ in range(3):
            add_tone([880.0], 0.11, amp=0.32)
            add_silence(0.05)
            add_tone([1174.66], 0.11, amp=0.32)
            add_silence(0.14)
    else:  # "classic"
        add_tone([440.0, 480.0], 0.42, amp=0.36)
        add_silence(0.18)
        add_tone([440.0, 480.0], 0.42, amp=0.36)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for s in samples:
            clamped = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(frames))
    return out_path


class RingtonePlayer(QObject):
    """Reproduz o toque no PC (loop para chamadas recebidas ou preview) via PipeWire."""

    stopped = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._proc: subprocess.Popen | None = None
        self._looping: bool = False
        self._current_file: str = ""
        self._current_volume: int = 80
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(200)
        self._poll_timer.timeout.connect(self._check_playback)
        self._gap_timer = QTimer(self)
        self._gap_timer.setSingleShot(True)
        self._gap_timer.setInterval(1100)
        self._gap_timer.timeout.connect(self._spawn_once)

    def _resolve_audio_file(self, settings: dict) -> str:
        preset = str(settings.get("ringtone_preset") or "classic")
        custom = str(settings.get("ringtone_custom_path") or "")
        if preset == "custom" and custom and os.path.isfile(custom):
            return custom
        if preset not in ("classic", "gentle", "modern", "digital"):
            preset = "classic"
        wav_path = Path(tempfile.gettempdir()) / f"bt-phone-ringtone-{preset}.wav"
        if not wav_path.exists():
            generate_builtin_ringtone_wav(preset, wav_path)
        return str(wav_path)

    def _build_command(self, audio_file: str, volume_pct: int) -> list[str] | None:
        vol_pct = max(5, min(100, int(volume_pct)))
        ext = Path(audio_file).suffix.lower()
        if ext in (".wav", ".ogg", ".flac") and shutil.which("pw-play"):
            return ["pw-play", f"--volume={vol_pct / 100.0:.2f}", audio_file]
        if shutil.which("ffplay"):
            return [
                "ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet",
                "-volume", str(vol_pct), audio_file,
            ]
        if shutil.which("mpv"):
            return [
                "mpv", "--no-video", "--really-quiet",
                f"--volume={vol_pct}", audio_file,
            ]
        if shutil.which("pw-play"):
            return ["pw-play", f"--volume={vol_pct / 100.0:.2f}", audio_file]
        if shutil.which("paplay"):
            return ["paplay", f"--volume={int(vol_pct * 655.36)}", audio_file]
        return None

    def is_playing(self) -> bool:
        return self._looping or (self._proc is not None and self._proc.poll() is None)

    def start_loop(self, settings: dict) -> None:
        if not settings.get("ringtone_enabled", True):
            return
        self.stop()
        try:
            self._current_file = self._resolve_audio_file(settings)
            self._current_volume = int(settings.get("ringtone_volume", 80))
            self._looping = True
            self._spawn_once()
        except Exception:
            self.stop()

    def play_preview(self, settings: dict) -> None:
        self.stop()
        try:
            self._current_file = self._resolve_audio_file(settings)
            self._current_volume = int(settings.get("ringtone_volume", 80))
            self._looping = False
            self._spawn_once()
        except Exception:
            self.stop()

    def _spawn_once(self) -> None:
        if not self._current_file:
            return
        cmd = self._build_command(self._current_file, self._current_volume)
        if not cmd:
            self.stop()
            return
        try:
            self._proc = subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            self._poll_timer.start()
        except Exception:
            self.stop()

    def _check_playback(self) -> None:
        if self._proc is None:
            self._poll_timer.stop()
            return
        if self._proc.poll() is not None:
            self._proc = None
            self._poll_timer.stop()
            if self._looping:
                self._gap_timer.start()
            else:
                self.stopped.emit()

    def stop(self) -> None:
        self._looping = False
        self._poll_timer.stop()
        self._gap_timer.stop()
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=0.5)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            self._proc = None
        self.stopped.emit()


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


def normalize_arch_name(arch: str | None = None) -> str:
    """Normaliza nomes de arquitetura (amd64->x86_64, arm64->aarch64)."""
    raw = (arch or platform.machine() or "").strip().lower()
    if raw in ("amd64", "x86_64", "x64"):
        return "x86_64"
    if raw in ("arm64", "aarch64"):
        return "aarch64"
    return raw


def select_release_assets(
    assets: list[dict], arch: str | None = None
) -> tuple[str, str]:
    """Escolhe (appimage_url, sha256_url) compatível com a arquitetura atual."""
    target_arch = normalize_arch_name(arch)
    other_arches = {"x86_64", "aarch64", "armhf", "armv7l", "i686"} - {target_arch}

    appimage_url = ""
    appimage_name = ""
    fallback_url = ""
    fallback_name = ""
    sha_by_name: dict[str, str] = {}
    fallback_sha = ""

    for asset in assets or []:
        name = str(asset.get("name") or "")
        low = name.lower()
        url = str(asset.get("browser_download_url") or "")
        if not url:
            continue
        if low.endswith(".appimage"):
            if target_arch and target_arch in low:
                appimage_url = url
                appimage_name = name
            elif not any(a in low for a in other_arches) and not fallback_url:
                fallback_url = url
                fallback_name = name
        elif low.endswith(".sha256") or "sha256" in low:
            sha_by_name[low] = url
            if not fallback_sha:
                fallback_sha = url

    chosen_url = appimage_url or fallback_url
    chosen_name = appimage_name or fallback_name
    chosen_sha = ""
    if chosen_name:
        chosen_sha = sha_by_name.get(f"{chosen_name.lower()}.sha256", "")
    if not chosen_sha and target_arch:
        for k, u in sha_by_name.items():
            if target_arch in k:
                chosen_sha = u
                break
    if not chosen_sha:
        chosen_sha = fallback_sha
    return (chosen_url, chosen_sha)


class UpdateCheckerThread(QThread):
    """Verifica no GitHub se existe uma release mais recente que APP_VERSION."""

    update_available = pyqtSignal(str, str, str, str, str)  # (tag, dl_url, sha_url, html_url, body)
    up_to_date = pyqtSignal(str)
    check_failed = pyqtSignal(str)
    etag_received = pyqtSignal(str)

    def __init__(self, parent=None, etag: str = ""):
        super().__init__(parent)
        self._etag = etag

    def run(self) -> None:
        try:
            headers = {
                "Accept": "application/vnd.github+json",
                "User-Agent": f"BT-Phone/{APP_VERSION}",
            }
            if self._etag:
                headers["If-None-Match"] = self._etag
            req = urllib.request.Request(GITHUB_API_LATEST, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    new_etag = resp.headers.get("ETag") or ""
                    if new_etag:
                        self.etag_received.emit(new_etag)
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
            except urllib.error.HTTPError as he:
                if he.code == 304:
                    self.up_to_date.emit(APP_VERSION)
                    return
                raise

            tag = str(data.get("tag_name") or "").strip()
            html_url = str(data.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases")
            body = str(data.get("body") or "").strip()
            if not tag:
                self.up_to_date.emit(APP_VERSION)
                return

            if parse_version(tag) > parse_version(APP_VERSION):
                download_url, sha256_url = select_release_assets(data.get("assets") or [])
                self.update_available.emit(tag, download_url, sha256_url, html_url, body)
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
                if not os.access(target.parent, os.W_OK):
                    raise RuntimeError(tr("err_no_write_perm", path=str(target.parent)))
                expected_sha = self._fetch_expected_sha256(expected_name)
                if not expected_sha:
                    raise RuntimeError(tr("err_sha_missing"))
            else:
                target = Path(__file__).resolve()
                url = f"https://raw.githubusercontent.com/{GITHUB_REPO}/{self.tag_name}/bt_phone.py"
                expect_elf = False
                expected_sha = ""
                if not os.access(target.parent, os.W_OK):
                    raise RuntimeError(tr("err_no_write_perm", path=str(target.parent)))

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
                    raise RuntimeError(tr("err_not_elf"))
                actual_sha = hasher.hexdigest().lower()
                if not hmac.compare_digest(actual_sha, expected_sha):
                    raise RuntimeError(tr("err_sha_mismatch"))
            else:
                if tmp_target.stat().st_size < 1000:
                    raise RuntimeError(tr("err_py_incomplete"))
                try:
                    py_src = tmp_target.read_text(encoding="utf-8")
                    compile(py_src, str(target), "exec")
                except Exception:
                    raise RuntimeError(tr("err_py_syntax"))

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
            self.finished_err.emit(tr("err_update_failed", err=e))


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
                raise RuntimeError(tr("pbap_transfer_fail"))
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
            host_name = socket.gethostname() or tr("your_pc")
            friendly = tr("pbap_denied", host=host_name)
        else:
            friendly = tr("pbap_load_err", err=msg)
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
                [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    f"--lang={CURRENT_LANG}",
                    "--pbap-fetch",
                    self.address,
                ],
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
                    data.get("error") or tr("pbap_load_err", err=""),
                )
        except subprocess.TimeoutExpired:
            self.finished_err.emit(self.address, tr("pbap_timeout"))
        except Exception as e:
            self.finished_err.emit(self.address, tr("pbap_load_err", err=e))


def sanitize_dial_number(text: str) -> str:
    """Remove formatação (espaços, parênteses, traços, letras) mantendo apenas dígitos discáveis."""
    if not text:
        return ""
    return "".join(ch for ch in text if ch in "0123456789+*#")


def format_status_connected(name: str, battery: int | None = None) -> str:
    """Formata o texto da barra superior incluindo bateria quando exposta pelo BlueZ."""
    if battery is not None and 0 <= int(battery) <= 100:
        return tr("status_connected_bat", name=name, pct=int(battery))
    return tr("status_connected", name=name)


def send_desktop_notification(
    title: str,
    body: str,
    urgency: int = 2,
    resident: bool = False,
    icon: str = "call-start",
    timeout_ms: int | None = None,
    actions: list[tuple[str, str]] | None = None,
) -> int:
    """Envia notificação nativa do desktop via org.freedesktop.Notifications e retorna o ID."""
    try:
        bus = dbus.SessionBus()
        obj = bus.get_object(
            "org.freedesktop.Notifications", "/org/freedesktop/Notifications"
        )
        iface = dbus.Interface(obj, "org.freedesktop.Notifications")
        hints: dict = {"urgency": dbus.Byte(urgency)}
        if resident:
            hints["resident"] = dbus.Boolean(True)
            hints["transient"] = dbus.Boolean(False)
        if timeout_ms is None:
            expire = 0 if resident else (15000 if urgency == 2 else 5000)
        else:
            expire = int(timeout_ms)
        flat_actions: list[str] = []
        for act_key, act_label in actions or []:
            if act_key and act_label:
                flat_actions.extend([str(act_key), str(act_label)])
        nid = iface.Notify(
            APP_NAME,
            dbus.UInt32(0),
            icon,
            title,
            body,
            dbus.Array(flat_actions, signature="s"),
            dbus.Dictionary(hints, signature="sv"),
            dbus.Int32(expire),
        )
        return int(nid)
    except Exception:
        return 0


def close_desktop_notification(notif_id: int) -> None:
    """Fecha uma notificação ativa do desktop pelo ID."""
    if not notif_id:
        return
    try:
        bus = dbus.SessionBus()
        obj = bus.get_object(
            "org.freedesktop.Notifications", "/org/freedesktop/Notifications"
        )
        dbus.Interface(obj, "org.freedesktop.Notifications").CloseNotification(
            dbus.UInt32(int(notif_id))
        )
    except Exception:
        pass


def ask_confirm(parent, title: str, body: str, warning: bool = False) -> bool:
    """Exibe diálogo de confirmação com botões Sim/Não no idioma selecionado do app."""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(body)
    box.setIcon(
        QMessageBox.Icon.Warning if warning else QMessageBox.Icon.Question
    )
    btn_yes = box.addButton(tr("btn_yes"), QMessageBox.ButtonRole.YesRole)
    btn_no = box.addButton(tr("btn_no"), QMessageBox.ButtonRole.NoRole)
    box.setDefaultButton(btn_no)
    box.exec()
    return box.clickedButton() is btn_yes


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


def open_kdeconnect_app() -> None:
    for cmd in (
        ["kdeconnect-app"],
        ["kcmshell6", "kcm_kdeconnect"],
        ["systemsettings", "kcm_kdeconnect"],
    ):
        try:
            subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            return
        except FileNotFoundError:
            continue


def open_kdeconnect_sms(device_id: str = "") -> None:
    cmd = ["kdeconnect-sms"]
    if device_id:
        cmd += ["--device", device_id]
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except FileNotFoundError:
        open_kdeconnect_app()


class KDEConnectClient:
    """Integração leve e opcional com org.kde.kdeconnect via D-Bus."""

    BUS_NAME = "org.kde.kdeconnect"

    def __init__(self, bus=None):
        self.bus = bus

    def is_running(self) -> bool:
        if not self.bus:
            return False
        try:
            obj = self.bus.get_object("org.freedesktop.DBus", "/org/freedesktop/DBus")
            iface = dbus.Interface(obj, "org.freedesktop.DBus")
            return bool(iface.NameHasOwner(self.BUS_NAME))
        except Exception:
            return False

    def list_devices(self) -> list[dict]:
        if not self.is_running():
            return []
        devices: list[dict] = []
        try:
            daemon = dbus.Interface(
                self.bus.get_object(self.BUS_NAME, "/modules/kdeconnect"),
                "org.kde.kdeconnect.daemon",
            )
            ids = list(daemon.devices(dbus.Boolean(True), dbus.Boolean(True)))
            for raw_id in ids:
                dev_id = str(raw_id)
                try:
                    dev_obj = self.bus.get_object(
                        self.BUS_NAME, f"/modules/kdeconnect/devices/{dev_id}"
                    )
                    props = dbus.Interface(dev_obj, IFACE_PROPS)
                    name = str(props.Get("org.kde.kdeconnect.device", "name"))
                    charge = None
                    charging = False
                    try:
                        bat_obj = self.bus.get_object(
                            self.BUS_NAME, f"/modules/kdeconnect/devices/{dev_id}/battery"
                        )
                        bprops = dbus.Interface(bat_obj, IFACE_PROPS)
                        c_val = int(bprops.Get("org.kde.kdeconnect.device.battery", "charge"))
                        if c_val >= 0:
                            charge = c_val
                        charging = bool(
                            bprops.Get("org.kde.kdeconnect.device.battery", "isCharging")
                        )
                    except Exception:
                        pass
                    devices.append(
                        {
                            "id": dev_id,
                            "name": name,
                            "charge": charge,
                            "charging": charging,
                        }
                    )
                except Exception:
                    continue
        except Exception:
            return []
        return devices

    def get_primary_device(self) -> dict | None:
        devs = self.list_devices()
        return devs[0] if devs else None

    def ring(self, dev_id: str) -> None:
        obj = self.bus.get_object(
            self.BUS_NAME, f"/modules/kdeconnect/devices/{dev_id}/findmyphone"
        )
        dbus.Interface(obj, "org.kde.kdeconnect.device.findmyphone").ring()

    def ping(self, dev_id: str, message: str = "Ping!") -> None:
        obj = self.bus.get_object(
            self.BUS_NAME, f"/modules/kdeconnect/devices/{dev_id}/ping"
        )
        # KDE Connect expõe sendPing() e sendPing(s); passar string evita erro de assinatura no dbus-python
        dbus.Interface(obj, "org.kde.kdeconnect.device.ping").sendPing(
            dbus.String(message)
        )

    def share_file(self, dev_id: str, file_path: str) -> None:
        obj = self.bus.get_object(
            self.BUS_NAME, f"/modules/kdeconnect/devices/{dev_id}/share"
        )
        url = QUrl.fromLocalFile(file_path).toString()
        dbus.Interface(obj, "org.kde.kdeconnect.device.share").shareUrl(
            dbus.String(url)
        )

    def share_files(self, dev_id: str, file_paths: list[str]) -> int:
        sent = 0
        for path in file_paths:
            if path:
                self.share_file(dev_id, path)
                sent += 1
        return sent

    def share_text(self, dev_id: str, text: str) -> None:
        obj = self.bus.get_object(
            self.BUS_NAME, f"/modules/kdeconnect/devices/{dev_id}/share"
        )
        dbus.Interface(obj, "org.kde.kdeconnect.device.share").shareText(
            dbus.String(text)
        )


class GlobalShortcutsManager(QObject):
    """Gerencia atalhos globais opcionais via XDG GlobalShortcuts Portal (Wayland/KDE)."""

    PORTAL_BUS = "org.freedesktop.portal.Desktop"
    PORTAL_PATH = "/org/freedesktop/portal/desktop"
    PORTAL_IFACE = "org.freedesktop.portal.GlobalShortcuts"

    answer_triggered = pyqtSignal()
    reject_triggered = pyqtSignal()

    def __init__(self, bus=None, parent=None):
        super().__init__(parent)
        self.bus = bus
        self._session_handle: str | None = None
        self._enabled = False
        self._signal_connected = False
        self._token_counter = 0

    @classmethod
    def is_portal_available(cls, bus=None) -> bool:
        try:
            b = bus or dbus.SessionBus()
            obj = b.get_object(cls.PORTAL_BUS, cls.PORTAL_PATH)
            introspect = dbus.Interface(obj, "org.freedesktop.DBus.Introspectable")
            xml = str(introspect.Introspect())
            return cls.PORTAL_IFACE in xml
        except Exception:
            return False

    def set_enabled(self, enabled: bool) -> bool:
        want = bool(enabled)
        if want == self._enabled:
            return self._enabled
        if not want:
            self.close()
            self._enabled = False
            return False
        if not self.bus or not self.is_portal_available(self.bus):
            self._enabled = False
            return False
        self._enabled = True
        self._start_session()
        return True

    def _next_token(self, prefix: str) -> str:
        self._token_counter += 1
        return f"bt_phone_{prefix}_{os.getpid()}_{self._token_counter}"

    def _start_session(self) -> None:
        try:
            portal = dbus.Interface(
                self.bus.get_object(self.PORTAL_BUS, self.PORTAL_PATH),
                self.PORTAL_IFACE,
            )
            req_token = self._next_token("req")
            sess_token = self._next_token("sess")
            sender_id = str(self.bus.get_unique_name()).lstrip(":").replace(".", "_")
            req_path = f"/org/freedesktop/portal/desktop/request/{sender_id}/{req_token}"
            self.bus.add_signal_receiver(
                self._on_create_session_response,
                dbus_interface="org.freedesktop.portal.Request",
                signal_name="Response",
                path=req_path,
            )
            portal.CreateSession(
                dbus.Dictionary(
                    {
                        "handle_token": dbus.String(req_token),
                        "session_handle_token": dbus.String(sess_token),
                    },
                    signature="sv",
                )
            )
        except Exception:
            self._enabled = False

    def _on_create_session_response(self, response: int, results: dict) -> None:
        if int(response) != 0 or not self._enabled:
            return
        handle = str(results.get("session_handle", ""))
        if not handle:
            return
        self._session_handle = handle
        if not self._signal_connected:
            try:
                self.bus.add_signal_receiver(
                    self._on_shortcut_activated,
                    dbus_interface=self.PORTAL_IFACE,
                    signal_name="Activated",
                    path=self.PORTAL_PATH,
                )
                self._signal_connected = True
            except Exception:
                pass
        self._bind_shortcuts()

    def _bind_shortcuts(self) -> None:
        if not self._session_handle or not self._enabled:
            return
        try:
            portal = dbus.Interface(
                self.bus.get_object(self.PORTAL_BUS, self.PORTAL_PATH),
                self.PORTAL_IFACE,
            )
            shortcuts = dbus.Array(
                [
                    dbus.Struct(
                        (
                            dbus.String("answer_call"),
                            dbus.Dictionary(
                                {
                                    "description": dbus.String(tr("shortcut_answer_desc")),
                                    "preferred_trigger": dbus.String("CTRL+ALT+a"),
                                },
                                signature="sv",
                            ),
                        ),
                        signature=None,
                    ),
                    dbus.Struct(
                        (
                            dbus.String("reject_call"),
                            dbus.Dictionary(
                                {
                                    "description": dbus.String(tr("shortcut_reject_desc")),
                                    "preferred_trigger": dbus.String("CTRL+ALT+r"),
                                },
                                signature="sv",
                            ),
                        ),
                        signature=None,
                    ),
                ],
                signature="(sa{sv})",
            )
            portal.BindShortcuts(
                dbus.ObjectPath(self._session_handle),
                shortcuts,
                dbus.String(""),
                dbus.Dictionary(
                    {"handle_token": dbus.String(self._next_token("bind"))},
                    signature="sv",
                ),
            )
        except Exception:
            pass

    def _on_shortcut_activated(self, session_handle, shortcut_id, timestamp, options) -> None:
        if not self._enabled or str(session_handle) != str(self._session_handle):
            return
        sid = str(shortcut_id)
        if sid == "answer_call":
            self.answer_triggered.emit()
        elif sid == "reject_call":
            self.reject_triggered.emit()

    def close(self) -> None:
        if self._session_handle and self.bus:
            try:
                sess = self.bus.get_object(self.PORTAL_BUS, self._session_handle)
                dbus.Interface(sess, "org.freedesktop.portal.Session").Close()
            except Exception:
                pass
        self._session_handle = None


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
        self._selected_gateway: str | None = None
        self._last_bt_address: str = ""
        self._last_bt_dev_path: str = ""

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
        if self.sys_bus:
            try:
                self.sys_bus.add_signal_receiver(
                    self._on_bluez_props_changed,
                    dbus_interface=IFACE_PROPS,
                    signal_name="PropertiesChanged",
                    bus_name="org.bluez",
                    path_keyword="obj_path",
                )
                self.sys_bus.add_signal_receiver(
                    self._on_bluez_owner_changed,
                    dbus_interface="org.freedesktop.DBus",
                    signal_name="NameOwnerChanged",
                    arg0="org.bluez",
                )
            except Exception:
                pass

    def _on_name_owner_changed(self, name, old_owner, new_owner) -> None:
        if new_owner:
            QTimer.singleShot(500, lambda: self.refresh_all(True))
            QTimer.singleShot(2000, lambda: self.refresh_all(True))
        else:
            self.gateways.clear()
            self.calls.clear()
            self.clear_phonebook_data()
            self.gateways_changed.emit(dict(self.gateways))
            self.calls_changed.emit(dict(self.calls))

    def _on_bluez_owner_changed(self, name, old_owner, new_owner) -> None:
        if new_owner:
            QTimer.singleShot(800, lambda: self.refresh_all(True))
            QTimer.singleShot(2500, lambda: self.refresh_all(True))

    def _on_bluez_props_changed(self, interface, changed, invalidated, obj_path=None) -> None:
        iface_str = str(interface)
        path_str = str(obj_path or "")
        if iface_str == "org.bluez.Battery1" and "Percentage" in changed:
            pct = int(changed["Percentage"])
            updated = False
            for gw in self.gateways.values():
                if gw.get("bt_path") == path_str and gw.get("battery") != pct:
                    gw["battery"] = pct
                    updated = True
            if updated:
                self.gateways_changed.emit(dict(self.gateways))
        elif iface_str == "org.bluez.Device1" and "Connected" in changed:
            # Quando o celular desconecta e reconecta (ou volta da suspensão), re-sincroniza sem precisar reabrir o app
            QTimer.singleShot(700, lambda: self.refresh_all(True))
            if bool(changed["Connected"]):
                QTimer.singleShot(2200, lambda: self.refresh_all(True))

    def _lookup_bt_info(self, address: str) -> tuple[str, int | None, str]:
        """Retorna (nome, bateria_pct_ou_None, bluez_obj_path) para um endereço Bluetooth."""
        if not address or not self.sys_bus:
            return (address or tr("bt_phone_default"), None, "")
        try:
            obj = self.sys_bus.get_object("org.bluez", "/")
            mgr = dbus.Interface(obj, IFACE_OBJ_MGR)
            objects = mgr.GetManagedObjects()
            addr_up = address.upper()
            for dev_path, ifaces in objects.items():
                dev = ifaces.get("org.bluez.Device1")
                if dev and str(dev.get("Address", "")).upper() == addr_up:
                    alias = str(dev.get("Alias") or dev.get("Name") or "") or address
                    bat_iface = ifaces.get("org.bluez.Battery1")
                    battery = None
                    if bat_iface and "Percentage" in bat_iface:
                        try:
                            pct = int(bat_iface["Percentage"])
                            if 0 <= pct <= 100:
                                battery = pct
                        except Exception:
                            battery = None
                    return (alias, battery, str(dev_path))
        except Exception:
            pass
        return (address, None, "")

    def _lookup_bt_name(self, address: str) -> str:
        return self._lookup_bt_info(address)[0]

    def can_reconnect(self) -> bool:
        return bool(self._last_bt_dev_path or self._last_bt_address)

    def reconnect_last_device(self) -> bool:
        """Tenta reconectar via BlueZ ao último celular pareado conhecido nesta sessão."""
        if not self.sys_bus:
            return False
        dev_path = self._last_bt_dev_path
        if not dev_path and self._last_bt_address:
            _, _, dev_path = self._lookup_bt_info(self._last_bt_address)
        if not dev_path:
            return False
        try:
            dev_obj = self.sys_bus.get_object("org.bluez", dev_path)
            dev_iface = dbus.Interface(dev_obj, "org.bluez.Device1")
            dev_iface.Connect()
            QTimer.singleShot(1000, lambda: self.refresh_all(True))
            QTimer.singleShot(3000, lambda: self.refresh_all(True))
            return True
        except Exception:
            QTimer.singleShot(800, lambda: self.refresh_all(True))
            return False

    def lookup_contact_name(self, number: str) -> str:
        key = normalize_phone_key(number)
        if key and key in self._contacts_by_key:
            return self._contacts_by_key[key]
        return ""

    def clear_phonebook_data(
        self,
        contacts_msg: str | None = None,
        history_msg: str | None = None,
    ) -> None:
        self.contacts = []
        self.history = []
        self._contacts_by_key = {}
        self._pbap_address = None
        self.contacts_changed.emit([], contacts_msg or tr("contacts_disconnected"))
        self.history_changed.emit([], history_msg or tr("history_disconnected"))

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
        self.contacts_changed.emit(self.contacts, tr("contacts_loading"))
        self.history_changed.emit(self.history, tr("history_loading"))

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
            tr("contacts_loaded", count=len(self.contacts))
            if self.contacts
            else tr("contacts_empty")
        )
        h_status = (
            tr("history_loaded", count=len(self.history))
            if self.history
            else tr("history_empty")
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
                tr("contacts_loading"),
                tr("history_loading"),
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
                bt_name, bt_battery, bt_path = self._lookup_bt_info(addr)
                if addr:
                    self._last_bt_address = addr
                if bt_path:
                    self._last_bt_dev_path = bt_path
                new_gw[path_str] = {
                    "address": addr,
                    "name": bt_name,
                    "battery": bt_battery,
                    "bt_path": bt_path,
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
            bt_name, bt_battery, bt_path = self._lookup_bt_info(addr)
            if addr:
                self._last_bt_address = addr
            if bt_path:
                self._last_bt_dev_path = bt_path
            self.gateways[path_str] = {
                "address": addr,
                "name": bt_name,
                "battery": bt_battery,
                "bt_path": bt_path,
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
        if self._selected_gateway and self._selected_gateway in self.gateways:
            return self._selected_gateway
        return next(iter(self.gateways.keys()))

    def set_selected_gateway(self, gw_path: str) -> None:
        if gw_path in self.gateways and gw_path != self._selected_gateway:
            self._selected_gateway = gw_path
            new_t_state = self.gateways[gw_path].get("transport_state", "idle")
            if new_t_state != self.transport_state:
                self.transport_state = new_t_state
                self.transport_state_changed.emit(self.transport_state)
            self.gateways_changed.emit(dict(self.gateways))
            self._handle_gateway_change_for_pbap()

    def dial(self, number: str) -> bool:
        gw = self.primary_gateway()
        if not gw:
            self.error_occurred.emit(tr("err_no_phone"))
            return False
        clean = sanitize_dial_number(number.strip())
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
            self.error_occurred.emit(tr("err_dial", err=e))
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
            self.error_occurred.emit(tr("err_answer", err=e))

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
            self.error_occurred.emit(tr("err_hangup", err=e))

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

        self.setWindowTitle(tr("call_window_title", app=APP_NAME))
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

        self.state_label = QLabel(tr("call_incoming_title"))
        self.state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.state_label.setStyleSheet(
            "color: #4ade80; font-weight: 700; font-size: 13px; background: transparent;"
        )
        cl.addWidget(self.state_label)

        self.caller_label = QLabel(tr("call_unknown"))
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
        self.btn_answer = QPushButton(tr("btn_answer"))
        self.btn_answer.setObjectName("callBtn")
        self.btn_answer.clicked.connect(self._on_answer)
        self.btn_reject = QPushButton(tr("btn_reject"))
        self.btn_reject.setObjectName("hangupBtn")
        self.btn_reject.clicked.connect(self._on_hangup)
        self.incoming_row.addWidget(self.btn_answer)
        self.incoming_row.addWidget(self.btn_reject)
        cl.addLayout(self.incoming_row)

        self.active_row = QHBoxLayout()
        self.active_row.setSpacing(8)
        self.btn_mute = QPushButton(tr("btn_mute"))
        self.btn_mute.clicked.connect(self._on_toggle_mute)
        self.btn_dtmf_toggle = QPushButton(tr("btn_keypad"))
        self.btn_dtmf_toggle.clicked.connect(self._toggle_dtmf_pad)
        self.btn_hangup_active = QPushButton(tr("btn_hangup"))
        self.btn_hangup_active.setObjectName("hangupBtn")
        self.btn_hangup_active.clicked.connect(self._on_hangup)
        self.active_row.addWidget(self.btn_mute)
        self.active_row.addWidget(self.btn_dtmf_toggle)
        self.active_row.addWidget(self.btn_hangup_active)
        cl.addLayout(self.active_row)

        self.btn_audio_route = QPushButton(tr("btn_pull_pc"))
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

        number = chosen.get("number") or tr("call_hidden_number")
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
            self.state_label.setText(tr("state_incoming"))
            self.state_label.setStyleSheet(
                "color: #4ade80; font-weight: 700; font-size: 13px; background: transparent;"
            )
            self._timer.stop()
        elif state == "dialing":
            self.state_label.setText(tr("state_dialing"))
            self.state_label.setStyleSheet(
                "color: #60a5fa; font-weight: 700; font-size: 13px; background: transparent;"
            )
            self._timer.stop()
        elif state == "alerting":
            self.state_label.setText(tr("state_alerting"))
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
            self.state_label.setText(tr("state_other", state=state))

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
            self.state_label.setText(tr("state_active_timer", mins=mins, rem=rem))
        else:
            self.state_label.setText(tr("state_active"))
        self.state_label.setStyleSheet(
            "color: #4ade80; font-weight: 700; font-size: 13px; background: transparent;"
        )

    def _refresh_mute_button(self) -> None:
        muted = get_mic_muted()
        if muted:
            self.btn_mute.setText(tr("btn_muted"))
            self.btn_mute.setObjectName("muteBtnActive")
        else:
            self.btn_mute.setText(tr("btn_mute"))
            self.btn_mute.setObjectName("")
        self.btn_mute.style().unpolish(self.btn_mute)
        self.btn_mute.style().polish(self.btn_mute)

    def update_audio_route_ui(self, transport_state: str) -> None:
        if transport_state == "active":
            self.audio_status_label.setText(tr("audio_pc"))
            self.audio_status_label.setStyleSheet(
                "color: #4ade80; font-size: 12px; font-weight: 600; background: transparent;"
            )
            self.btn_audio_route.setText(tr("btn_send_phone"))
        else:
            self.audio_status_label.setText(tr("audio_phone"))
            self.audio_status_label.setStyleSheet(
                "color: #93c5fd; font-size: 12px; font-weight: 600; background: transparent;"
            )
            self.btn_audio_route.setText(tr("btn_pull_pc"))

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("call_window_title", app=APP_NAME))
        self.btn_answer.setText(tr("btn_answer"))
        self.btn_reject.setText(tr("btn_reject"))
        self.btn_dtmf_toggle.setText(tr("btn_keypad"))
        self.btn_hangup_active.setText(tr("btn_hangup"))
        self._refresh_mute_button()
        self.update_audio_route_ui(self.backend.transport_state)
        if self.backend.calls:
            self.update_call(self.backend.calls)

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


def run_diagnostics(
    backend: TelephonyBackend,
    kdeconnect_enabled: bool = False,
    shortcuts_enabled: bool = False,
) -> list[dict]:
    """Executa verificações ao vivo de PipeWire, BlueZ, HFP, OBEX, PBAP e áudio."""
    results: list[dict] = []
    host = socket.gethostname() or tr("your_pc")

    # 1. PipeWire Telephony D-Bus service
    pw_ok = False
    try:
        dbus_obj = backend.bus.get_object("org.freedesktop.DBus", "/org/freedesktop/DBus")
        dbus_iface = dbus.Interface(dbus_obj, "org.freedesktop.DBus")
        pw_ok = bool(dbus_iface.NameHasOwner(TELEPHONY_BUS_NAME))
    except Exception:
        pw_ok = False
    results.append({
        "name": tr("diag_pw_name"),
        "status": "ok" if pw_ok else "error",
        "detail": tr("diag_pw_ok") if pw_ok else tr("diag_pw_err"),
        "fix": "" if pw_ok else tr("diag_pw_fix"),
    })

    # 2. Bluetooth adapter powered & Handsfree UUID advertised
    bt_powered = False
    bt_hfp = False
    try:
        if backend.sys_bus:
            bz = backend.sys_bus.get_object("org.bluez", "/")
            mgr = dbus.Interface(bz, IFACE_OBJ_MGR)
            objs = mgr.GetManagedObjects()
            for _, ifaces in objs.items():
                adapter = ifaces.get("org.bluez.Adapter1")
                if adapter:
                    if bool(adapter.get("Powered", False)):
                        bt_powered = True
                        uuids = [str(u).lower() for u in (adapter.get("UUIDs") or [])]
                        if any("0000111e" in u for u in uuids):
                            bt_hfp = True
                        break
    except Exception:
        pass
    if bt_powered and bt_hfp:
        results.append({
            "name": tr("diag_bt_name"),
            "status": "ok",
            "detail": tr("diag_bt_ok"),
            "fix": "",
        })
    elif bt_powered:
        results.append({
            "name": tr("diag_bt_name"),
            "status": "error",
            "detail": tr("diag_bt_nohfp"),
            "fix": tr("diag_bt_nohfp_fix"),
        })
    else:
        results.append({
            "name": tr("diag_bt_name"),
            "status": "error",
            "detail": tr("diag_bt_off"),
            "fix": tr("diag_bt_off_fix"),
        })

    # 3. Connected phone (HFP)
    gw = backend.primary_gateway()
    if gw and gw in backend.gateways:
        pname = backend.gateways[gw].get("name") or backend.gateways[gw].get("address") or tr("bt_phone_default")
        results.append({
            "name": tr("diag_phone_name"),
            "status": "ok",
            "detail": tr("diag_phone_ok", name=pname),
            "fix": "",
        })
    else:
        results.append({
            "name": tr("diag_phone_name"),
            "status": "warn",
            "detail": tr("diag_phone_warn"),
            "fix": tr("diag_phone_fix", host=host),
        })

    # 4. BlueZ OBEX (PBAP)
    obex_ok = False
    try:
        dbus_obj = backend.bus.get_object("org.freedesktop.DBus", "/org/freedesktop/DBus")
        dbus_iface = dbus.Interface(dbus_obj, "org.freedesktop.DBus")
        obex_ok = bool(dbus_iface.NameHasOwner("org.bluez.obex"))
        if not obex_ok:
            activatable = [str(n) for n in dbus_iface.ListActivatableNames()]
            obex_ok = "org.bluez.obex" in activatable
    except Exception:
        obex_ok = False
    results.append({
        "name": tr("diag_obex_name"),
        "status": "ok" if obex_ok else "error",
        "detail": tr("diag_obex_ok") if obex_ok else tr("diag_obex_err"),
        "fix": "" if obex_ok else tr("diag_obex_fix"),
    })

    # 5. Contacts & Recents access (PBAP)
    if not gw:
        results.append({
            "name": tr("diag_pbap_name"),
            "status": "warn",
            "detail": tr("diag_pbap_wait"),
            "fix": "",
        })
    elif backend.contacts or backend.history:
        results.append({
            "name": tr("diag_pbap_name"),
            "status": "ok",
            "detail": tr("diag_pbap_ok", contacts=len(backend.contacts), history=len(backend.history)),
            "fix": "",
        })
    else:
        results.append({
            "name": tr("diag_pbap_name"),
            "status": "warn",
            "detail": tr("diag_pbap_warn"),
            "fix": tr("diag_pbap_fix", host=host),
        })

    # 6. Audio control tools (wpctl & pactl)
    missing = [tool for tool in ("wpctl", "pactl") if not shutil.which(tool)]
    if not missing:
        results.append({
            "name": tr("diag_audio_name"),
            "status": "ok",
            "detail": tr("diag_audio_ok"),
            "fix": "",
        })
    else:
        results.append({
            "name": tr("diag_audio_name"),
            "status": "warn",
            "detail": tr("diag_audio_warn", missing=", ".join(missing)),
            "fix": tr("diag_audio_fix"),
        })

    # 7. Optional KDE Connect integration
    if not kdeconnect_enabled:
        results.append({
            "name": tr("diag_kdec_name"),
            "status": "ok",
            "detail": tr("diag_kdec_disabled"),
            "fix": "",
        })
    else:
        kdec = KDEConnectClient(getattr(backend, "bus", None))
        if not kdec.is_running():
            results.append({
                "name": tr("diag_kdec_name"),
                "status": "error",
                "detail": tr("diag_kdec_err"),
                "fix": tr("diag_kdec_fix"),
            })
        else:
            dev = kdec.get_primary_device()
            if dev:
                bat = f"{dev['charge']}%" if dev.get("charge") is not None else "—"
                results.append({
                    "name": tr("diag_kdec_name"),
                    "status": "ok",
                    "detail": tr("diag_kdec_ok", name=dev["name"], battery=bat),
                    "fix": "",
                })
            else:
                results.append({
                    "name": tr("diag_kdec_name"),
                    "status": "warn",
                    "detail": tr("diag_kdec_no_dev"),
                    "fix": tr("diag_kdec_no_dev_fix"),
                })

    # 8. Atalhos globais Wayland (opcional)
    if not shortcuts_enabled:
        results.append({
            "name": tr("diag_shortcuts_name"),
            "status": "ok",
            "detail": tr("diag_shortcuts_disabled"),
            "fix": "",
        })
    elif GlobalShortcutsManager.is_portal_available(getattr(backend, "bus", None)):
        results.append({
            "name": tr("diag_shortcuts_name"),
            "status": "ok",
            "detail": tr("diag_shortcuts_ok"),
            "fix": "",
        })
    else:
        results.append({
            "name": tr("diag_shortcuts_name"),
            "status": "warn",
            "detail": tr("diag_shortcuts_unavail"),
            "fix": tr("diag_shortcuts_fix"),
        })

    return results


class HelpDiagnosticDialog(QDialog):
    """Janela de Ajuda + Atalhos + Diagnóstico automático (PT/EN/ES)."""

    kdeconnect_toggle_requested = pyqtSignal(bool)

    def __init__(
        self,
        backend: TelephonyBackend,
        parent=None,
        kdeconnect_getter=None,
        shortcuts_getter=None,
    ):
        super().__init__(parent)
        self.backend = backend
        self._kdeconnect_getter = kdeconnect_getter or (lambda: False)
        self._shortcuts_getter = shortcuts_getter or (lambda: False)
        self.setWindowIcon(make_phone_icon())
        self.setMinimumSize(460, 520)
        self.resize(480, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        # --- Tab 1: Diagnostics ---
        diag_tab = QWidget()
        dl = QVBoxLayout(diag_tab)
        dl.setContentsMargins(4, 10, 4, 4)
        dl.setSpacing(8)

        self.summary_label = QLabel("")
        self.summary_label.setWordWrap(True)
        self.summary_label.setStyleSheet(
            "padding: 8px 10px; border-radius: 8px; background-color: #242832; font-weight: 600;"
        )
        dl.addWidget(self.summary_label)

        self.diag_scroll = QScrollArea()
        self.diag_scroll.setWidgetResizable(True)
        self.diag_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.diag_container = QWidget()
        self.diag_list_layout = QVBoxLayout(self.diag_container)
        self.diag_list_layout.setContentsMargins(0, 0, 4, 0)
        self.diag_list_layout.setSpacing(8)
        self.diag_scroll.setWidget(self.diag_container)
        dl.addWidget(self.diag_scroll)

        self.tabs.addTab(diag_tab, tr("help_tab_diag"))

        # --- Tab 2: Shortcuts ---
        shortcuts_tab = QWidget()
        shl = QVBoxLayout(shortcuts_tab)
        shl.setContentsMargins(4, 10, 4, 4)

        shortcuts_scroll = QScrollArea()
        shortcuts_scroll.setWidgetResizable(True)
        shortcuts_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.shortcuts_label = QLabel("")
        self.shortcuts_label.setWordWrap(True)
        self.shortcuts_label.setTextFormat(Qt.TextFormat.RichText)
        self.shortcuts_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.shortcuts_label.setStyleSheet(
            "background-color: #242832; border: 1px solid #323846; border-radius: 10px; padding: 14px; line-height: 1.45;"
        )
        shortcuts_scroll.setWidget(self.shortcuts_label)
        shl.addWidget(shortcuts_scroll)

        self.tabs.addTab(shortcuts_tab, tr("help_tab_shortcuts"))

        # --- Tab 3: Setup Guide ---
        guide_tab = QWidget()
        gl = QVBoxLayout(guide_tab)
        gl.setContentsMargins(4, 10, 4, 4)

        guide_scroll = QScrollArea()
        guide_scroll.setWidgetResizable(True)
        guide_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.guide_label = QLabel("")
        self.guide_label.setWordWrap(True)
        self.guide_label.setTextFormat(Qt.TextFormat.RichText)
        self.guide_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.guide_label.setStyleSheet(
            "background-color: #242832; border: 1px solid #323846; border-radius: 10px; padding: 14px; line-height: 1.4;"
        )
        guide_scroll.setWidget(self.guide_label)
        gl.addWidget(guide_scroll)

        self.tabs.addTab(guide_tab, tr("help_tab_guide"))

        # Bottom buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_retest = QPushButton(tr("help_btn_retest"))
        self.btn_retest.setObjectName("linkBtn")
        self.btn_retest.clicked.connect(self.refresh_diagnostics)
        btn_row.addWidget(self.btn_retest)

        self.btn_copy_diag = QPushButton(tr("help_btn_copy"))
        self.btn_copy_diag.clicked.connect(self._on_copy_diagnostics)
        btn_row.addWidget(self.btn_copy_diag)

        btn_row.addStretch()

        self.btn_close = QPushButton(tr("help_btn_close"))
        self.btn_close.clicked.connect(self.accept)
        btn_row.addWidget(self.btn_close)
        layout.addLayout(btn_row)

        self._last_checks: list[dict] = []
        self.retranslate_ui()

    def _on_copy_diagnostics(self) -> None:
        report = format_diagnostics_report(self._last_checks)
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(report)
        self.summary_label.setText(tr("help_copied"))

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("help_window_title", app=APP_NAME))
        self.tabs.setTabText(0, tr("help_tab_diag"))
        self.tabs.setTabText(1, tr("help_tab_shortcuts"))
        self.tabs.setTabText(2, tr("help_tab_guide"))
        self.btn_retest.setText(tr("help_btn_retest"))
        self.btn_copy_diag.setText(tr("help_btn_copy"))
        self.btn_close.setText(tr("help_btn_close"))
        host = socket.gethostname() or tr("your_pc")
        self.guide_label.setText(tr("guide_html", host=host))
        self._refresh_shortcuts_text()
        self.refresh_diagnostics()

    def _refresh_shortcuts_text(self) -> None:
        status_html = (
            tr("shortcuts_status_on")
            if bool(self._shortcuts_getter())
            else tr("shortcuts_status_off")
        )
        self.shortcuts_label.setText(tr("shortcuts_html", status=status_html))

    def refresh_diagnostics(self) -> None:
        self._refresh_shortcuts_text()
        while self.diag_list_layout.count():
            item = self.diag_list_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        checks = run_diagnostics(
            self.backend,
            bool(self._kdeconnect_getter()),
            bool(self._shortcuts_getter()),
        )
        self._last_checks = checks
        err_count = sum(1 for c in checks if c["status"] == "error")
        warn_count = sum(1 for c in checks if c["status"] == "warn")

        if err_count > 0:
            self.summary_label.setText(tr("help_summary_err", count=err_count))
            self.summary_label.setStyleSheet(
                "padding: 8px 10px; border-radius: 8px; background-color: #450a0a; border: 1px solid #ef4444; color: #fecaca; font-weight: 600;"
            )
        elif warn_count > 0:
            self.summary_label.setText(tr("help_summary_warn"))
            self.summary_label.setStyleSheet(
                "padding: 8px 10px; border-radius: 8px; background-color: #451a03; border: 1px solid #f59e0b; color: #fde68a; font-weight: 600;"
            )
        else:
            self.summary_label.setText(tr("help_summary_ok"))
            self.summary_label.setStyleSheet(
                "padding: 8px 10px; border-radius: 8px; background-color: #14532d; border: 1px solid #22c55e; color: #dcfce7; font-weight: 600;"
            )

        for c in checks:
            card = QFrame()
            card.setObjectName("card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(12, 10, 12, 10)
            cl.setSpacing(4)

            if c["status"] == "ok":
                icon_txt, title_color = "✅", "#4ade80"
            elif c["status"] == "warn":
                icon_txt, title_color = "⚠️", "#fbbf24"
            else:
                icon_txt, title_color = "❌", "#f87171"

            title = QLabel(f"{icon_txt}  {c['name']}")
            title.setWordWrap(True)
            title.setStyleSheet(f"color: {title_color}; font-weight: 700; font-size: 13px; background: transparent;")
            cl.addWidget(title)

            detail = QLabel(c["detail"])
            detail.setWordWrap(True)
            detail.setStyleSheet("color: #d1d5db; font-size: 12px; background: transparent;")
            cl.addWidget(detail)

            if c.get("fix"):
                fix = QLabel(c["fix"])
                fix.setWordWrap(True)
                fix.setStyleSheet(
                    "color: #93c5fd; font-size: 11.5px; background: transparent; margin-top: 2px;"
                )
                cl.addWidget(fix)

            self.diag_list_layout.addWidget(card)

        self.diag_list_layout.addStretch()


class SettingsDialog(QDialog):
    """Janela de Configurações (Toque no PC, KDE Connect, Temporários, Reset e Desinstalação)."""

    settings_changed = pyqtSignal(dict)
    kdeconnect_toggled = pyqtSignal(bool)
    clear_temp_requested = pyqtSignal()
    reset_settings_requested = pyqtSignal()
    uninstall_requested = pyqtSignal()

    PRESET_KEYS = ("classic", "gentle", "modern", "digital", "custom")

    def __init__(
        self,
        settings: dict,
        ringtone_player: RingtonePlayer,
        kdeconnect_enabled: bool,
        parent=None,
    ):
        super().__init__(parent)
        self._settings = dict(settings)
        self._player = ringtone_player
        self._kdec_enabled = bool(kdeconnect_enabled)
        self._loading = False

        self.setWindowIcon(make_phone_icon())
        self.setMinimumSize(500, 500)
        self.resize(520, 590)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll_content = QWidget()
        layout = QVBoxLayout(scroll_content)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.setSpacing(12)
        scroll.setWidget(scroll_content)
        outer.addWidget(scroll, 1)

        # --- Card 1: Toque no PC ---
        ring_card = QFrame()
        ring_card.setObjectName("card")
        rl = QVBoxLayout(ring_card)
        rl.setContentsMargins(14, 12, 14, 12)
        rl.setSpacing(8)

        self.sec_ringtone = QLabel("")
        self.sec_ringtone.setStyleSheet(
            "color: #93c5fd; font-weight: 700; font-size: 13px; background: transparent;"
        )
        rl.addWidget(self.sec_ringtone)

        self.chk_ringtone = QCheckBox("")
        self.chk_ringtone.setStyleSheet("background: transparent;")
        self.chk_ringtone.toggled.connect(self._on_ringtone_changed)
        rl.addWidget(self.chk_ringtone)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(8)
        self.lbl_ringtone = QLabel("")
        self.lbl_ringtone.setStyleSheet("background: transparent;")
        preset_row.addWidget(self.lbl_ringtone)

        self.combo_preset = QComboBox()
        self.combo_preset.setStyleSheet(
            "QComboBox { background-color: #14171c; border: 1px solid #323846; border-radius: 8px; padding: 6px 10px; color: #ffffff; }"
            "QComboBox QAbstractItemView { background-color: #1b1e24; color: #eff1f5; selection-background-color: #1e3a5f; }"
        )
        self.combo_preset.currentIndexChanged.connect(self._on_ringtone_changed)
        preset_row.addWidget(self.combo_preset, 1)
        rl.addLayout(preset_row)

        custom_row = QHBoxLayout()
        custom_row.setSpacing(8)
        self.lbl_custom_file = QLabel("")
        self.lbl_custom_file.setStyleSheet("color: #9ca3af; font-size: 12px; background: transparent;")
        self.lbl_custom_file.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        custom_row.addWidget(self.lbl_custom_file)

        self.btn_choose_audio = QPushButton("")
        self.btn_choose_audio.setObjectName("linkBtn")
        self.btn_choose_audio.clicked.connect(self._on_choose_audio)
        custom_row.addWidget(self.btn_choose_audio)
        rl.addLayout(custom_row)

        vol_row = QHBoxLayout()
        vol_row.setSpacing(8)
        self.lbl_volume = QLabel("")
        self.lbl_volume.setStyleSheet("background: transparent; min-width: 90px;")
        vol_row.addWidget(self.lbl_volume)

        self.slider_volume = QSlider(Qt.Orientation.Horizontal)
        self.slider_volume.setRange(10, 100)
        self.slider_volume.valueChanged.connect(self._on_ringtone_changed)
        vol_row.addWidget(self.slider_volume, 1)

        self.btn_test_ring = QPushButton("")
        self.btn_test_ring.setObjectName("linkBtn")
        self.btn_test_ring.clicked.connect(self._on_test_ringtone)
        vol_row.addWidget(self.btn_test_ring)
        rl.addLayout(vol_row)

        layout.addWidget(ring_card)

        # --- Card 2: Integrações ---
        int_card = QFrame()
        int_card.setObjectName("card")
        il = QVBoxLayout(int_card)
        il.setContentsMargins(14, 12, 14, 12)
        il.setSpacing(8)

        self.sec_integrations = QLabel("")
        self.sec_integrations.setStyleSheet(
            "color: #93c5fd; font-weight: 700; font-size: 13px; background: transparent;"
        )
        il.addWidget(self.sec_integrations)

        self.chk_kdeconnect = QCheckBox("")
        self.chk_kdeconnect.setStyleSheet("background: transparent;")
        self.chk_kdeconnect.toggled.connect(self._on_kdec_toggled)
        il.addWidget(self.chk_kdeconnect)

        self.chk_autostart = QCheckBox("")
        self.chk_autostart.setStyleSheet("background: transparent;")
        self.chk_autostart.toggled.connect(self._on_autostart_toggled)
        il.addWidget(self.chk_autostart)

        self.chk_auto_updates = QCheckBox("")
        self.chk_auto_updates.setStyleSheet("background: transparent;")
        self.chk_auto_updates.toggled.connect(self._on_auto_updates_toggled)
        il.addWidget(self.chk_auto_updates)

        self._shortcuts_portal_ok = GlobalShortcutsManager.is_portal_available()
        self.chk_shortcuts = QCheckBox("")
        self.chk_shortcuts.setStyleSheet("background: transparent;")
        self.chk_shortcuts.setEnabled(self._shortcuts_portal_ok)
        self.chk_shortcuts.toggled.connect(self._on_shortcuts_toggled)
        il.addWidget(self.chk_shortcuts)

        self.lbl_shortcuts_hint = QLabel("")
        self.lbl_shortcuts_hint.setWordWrap(True)
        self.lbl_shortcuts_hint.setStyleSheet(
            "color: #9ca3af; font-size: 11px; background: transparent; margin-left: 22px;"
        )
        il.addWidget(self.lbl_shortcuts_hint)

        layout.addWidget(int_card)

        # --- Card 3: Dados do aplicativo ---
        data_card = QFrame()
        data_card.setObjectName("card")
        dl = QVBoxLayout(data_card)
        dl.setContentsMargins(14, 12, 14, 12)
        dl.setSpacing(8)

        self.sec_data = QLabel("")
        self.sec_data.setStyleSheet(
            "color: #93c5fd; font-weight: 700; font-size: 13px; background: transparent;"
        )
        dl.addWidget(self.sec_data)

        self.lbl_data_desc = QLabel("")
        self.lbl_data_desc.setWordWrap(True)
        self.lbl_data_desc.setStyleSheet("color: #9ca3af; font-size: 12px; background: transparent;")
        dl.addWidget(self.lbl_data_desc)

        clean_row = QHBoxLayout()
        clean_row.setSpacing(8)
        self.btn_clear_tmp = QPushButton("")
        self.btn_clear_tmp.setMinimumHeight(36)
        self.btn_clear_tmp.clicked.connect(self._on_clear_tmp_clicked)
        clean_row.addWidget(self.btn_clear_tmp)

        self.btn_reset_cfg = QPushButton("")
        self.btn_reset_cfg.setMinimumHeight(36)
        self.btn_reset_cfg.clicked.connect(self._on_reset_cfg_clicked)
        clean_row.addWidget(self.btn_reset_cfg)
        dl.addLayout(clean_row)

        self.btn_uninstall = QPushButton("")
        self.btn_uninstall.setObjectName("hangupBtn")
        self.btn_uninstall.setMinimumHeight(38)
        self.btn_uninstall.setStyleSheet("font-size: 12.5px;")
        self.btn_uninstall.clicked.connect(self._on_uninstall_clicked)
        dl.addWidget(self.btn_uninstall)

        self.lbl_data_feedback = QLabel("")
        self.lbl_data_feedback.setWordWrap(True)
        self.lbl_data_feedback.setStyleSheet("color: #86efac; font-size: 12px; background: transparent;")
        self.lbl_data_feedback.setVisible(False)
        dl.addWidget(self.lbl_data_feedback)

        layout.addWidget(data_card)
        layout.addStretch()

        # Bottom close button (fixo fora do scroll)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.btn_close = QPushButton("")
        self.btn_close.clicked.connect(self.accept)
        btn_row.addWidget(self.btn_close)
        outer.addLayout(btn_row)

        self._player.stopped.connect(self._refresh_test_btn)
        self.retranslate_ui()
        self.sync_state(self._settings, self._kdec_enabled)

    def sync_state(self, settings: dict, kdeconnect_enabled: bool) -> None:
        self._loading = True
        self._settings = dict(settings)
        self._kdec_enabled = bool(kdeconnect_enabled)
        self.chk_ringtone.setChecked(bool(self._settings.get("ringtone_enabled", True)))
        preset = str(self._settings.get("ringtone_preset") or "classic")
        idx = self.PRESET_KEYS.index(preset) if preset in self.PRESET_KEYS else 0
        self.combo_preset.setCurrentIndex(idx)
        self.slider_volume.setValue(int(self._settings.get("ringtone_volume", 80)))
        self.chk_kdeconnect.setChecked(self._kdec_enabled)
        self.chk_autostart.setChecked(is_autostart_enabled())
        self.chk_auto_updates.setChecked(
            bool(self._settings.get("auto_check_updates", True))
        )
        self.chk_shortcuts.setChecked(
            bool(self._settings.get("global_shortcuts_enabled", False))
            and self._shortcuts_portal_ok
        )
        self._loading = False
        self._update_ringtone_controls()

    def retranslate_ui(self) -> None:
        self._loading = True
        self.setWindowTitle(tr("settings_window_title", app=APP_NAME))
        self.sec_ringtone.setText(tr("settings_sec_ringtone"))
        self.chk_ringtone.setText(tr("settings_ringtone_enable"))
        self.lbl_ringtone.setText(tr("settings_ringtone_label"))

        cur_idx = max(0, self.combo_preset.currentIndex())
        self.combo_preset.clear()
        for key in self.PRESET_KEYS:
            self.combo_preset.addItem(tr(f"preset_{key}"), key)
        self.combo_preset.setCurrentIndex(min(cur_idx, len(self.PRESET_KEYS) - 1))

        self.btn_choose_audio.setText(tr("settings_btn_choose_audio"))
        self.sec_integrations.setText(tr("settings_sec_integrations"))
        self.chk_kdeconnect.setText(tr("settings_kdec_enable"))
        self.chk_autostart.setText(tr("settings_autostart_enable"))
        self.chk_auto_updates.setText(tr("settings_auto_updates"))
        self.chk_shortcuts.setText(tr("settings_shortcuts_enable"))
        self.chk_shortcuts.setToolTip(tr("settings_shortcuts_tooltip"))
        self.lbl_shortcuts_hint.setText(
            tr("settings_shortcuts_tooltip")
            if self._shortcuts_portal_ok
            else tr("settings_shortcuts_unavail")
        )
        self.sec_data.setText(tr("settings_sec_data"))
        self.lbl_data_desc.setText(tr("settings_data_desc"))
        self.btn_clear_tmp.setText(tr("settings_btn_clear_tmp"))
        self.btn_reset_cfg.setText(tr("settings_btn_reset_cfg"))
        has_appimage = get_safe_appimage_path() is not None
        self.btn_uninstall.setText(
            tr("settings_btn_uninstall") if has_appimage else tr("settings_btn_uninstall_src")
        )
        self.btn_close.setText(tr("help_btn_close"))
        self._loading = False
        self._update_ringtone_controls()

    def _update_ringtone_controls(self) -> None:
        enabled = self.chk_ringtone.isChecked()
        preset_key = self.combo_preset.currentData() or "classic"
        is_custom = preset_key == "custom"
        self.combo_preset.setEnabled(enabled)
        self.slider_volume.setEnabled(enabled)
        self.btn_test_ring.setEnabled(enabled)
        self.lbl_custom_file.setVisible(is_custom)
        self.btn_choose_audio.setVisible(is_custom)
        self.btn_choose_audio.setEnabled(enabled)

        custom_path = str(self._settings.get("ringtone_custom_path") or "")
        if custom_path and os.path.isfile(custom_path):
            self.lbl_custom_file.setText(os.path.basename(custom_path))
        else:
            self.lbl_custom_file.setText(tr("settings_no_custom_file"))

        self.lbl_volume.setText(tr("settings_volume_label", vol=self.slider_volume.value()))
        self._refresh_test_btn()

    def _refresh_test_btn(self) -> None:
        if self._player.is_playing():
            self.btn_test_ring.setText(tr("settings_btn_stop"))
        else:
            self.btn_test_ring.setText(tr("settings_btn_test"))

    def _on_ringtone_changed(self, *args) -> None:
        if self._loading:
            return
        self._settings["ringtone_enabled"] = self.chk_ringtone.isChecked()
        self._settings["ringtone_preset"] = self.combo_preset.currentData() or "classic"
        self._settings["ringtone_volume"] = self.slider_volume.value()
        self._update_ringtone_controls()
        self.settings_changed.emit(dict(self._settings))

    def _on_choose_audio(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("settings_audio_dialog"),
            str(Path.home()),
            tr("settings_audio_filter"),
        )
        if not path:
            return
        self._settings["ringtone_custom_path"] = path
        self._settings["ringtone_preset"] = "custom"
        self._update_ringtone_controls()
        self.settings_changed.emit(dict(self._settings))

    def _on_test_ringtone(self) -> None:
        if self._player.is_playing():
            self._player.stop()
        else:
            self._player.play_preview(self._settings)
        self._refresh_test_btn()

    def _on_kdec_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self._kdec_enabled = bool(checked)
        self.kdeconnect_toggled.emit(self._kdec_enabled)

    def _on_autostart_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        set_autostart_enabled(bool(checked))

    def _on_auto_updates_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self._settings["auto_check_updates"] = bool(checked)
        self.settings_changed.emit(dict(self._settings))

    def _on_shortcuts_toggled(self, checked: bool) -> None:
        if self._loading:
            return
        self._settings["global_shortcuts_enabled"] = bool(checked)
        self.settings_changed.emit(dict(self._settings))

    def _on_clear_tmp_clicked(self) -> None:
        self._player.stop()
        self.clear_temp_requested.emit()

    def _on_reset_cfg_clicked(self) -> None:
        if ask_confirm(
            self,
            tr("settings_reset_confirm_title"),
            tr("settings_reset_confirm_body"),
            warning=False,
        ):
            self._player.stop()
            self.reset_settings_requested.emit()

    def _on_uninstall_clicked(self) -> None:
        safe_ai = get_safe_appimage_path()
        if safe_ai is not None:
            body = tr("settings_uninstall_confirm_body", appimage=str(safe_ai))
        else:
            body = tr("settings_uninstall_confirm_body_src")
        if ask_confirm(
            self,
            tr("settings_uninstall_confirm_title"),
            body,
            warning=True,
        ):
            self._player.stop()
            self.uninstall_requested.emit()

    def show_data_feedback(self, msg: str) -> None:
        self.lbl_data_feedback.setText(msg)
        self.lbl_data_feedback.setVisible(True)

    def closeEvent(self, event) -> None:
        self._player.stop()
        super().closeEvent(event)


class DialerWindow(QMainWindow):
    """Janela principal: discador + contatos em memória + recentes do celular em memória."""

    update_requested = pyqtSignal()
    whats_new_requested = pyqtSignal()
    restart_requested = pyqtSignal()
    help_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    kdeconnect_toggle_requested = pyqtSignal(bool)

    def __init__(self, backend: TelephonyBackend):
        super().__init__()
        self.backend = backend
        self.force_quit = False
        self._all_contacts: list[dict] = []
        self._all_history: list[dict] = []
        self._kdec_client = KDEConnectClient(getattr(backend, "bus", None))
        self._kdec_devices: list[dict] = []
        self._kdec_device: dict | None = None
        self._kdec_enabled: bool = False
        self._kdec_msg_gen: int = 0
        self._missed_count: int = 0
        self._updating_phone_combo: bool = False
        self._updating_kdec_combo: bool = False

        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.setWindowIcon(make_phone_icon())
        self.setFixedWidth(415)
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

        self.status_text = QLabel(tr("status_waiting"))
        self.status_text.setStyleSheet("font-weight: 600; background: transparent;")
        self.status_text.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        sl.addWidget(self.status_text)

        self.btn_reconnect = QPushButton(tr("btn_reconnect"))
        self.btn_reconnect.setObjectName("linkBtn")
        self.btn_reconnect.clicked.connect(self._on_reconnect_clicked)
        self.btn_reconnect.setVisible(False)
        sl.addWidget(self.btn_reconnect)

        self.btn_bt = QPushButton(tr("btn_bluetooth"))
        self.btn_bt.setObjectName("linkBtn")
        self.btn_bt.clicked.connect(open_bluetooth_settings)
        sl.addWidget(self.btn_bt)

        self.btn_settings = QPushButton("⚙")
        self.btn_settings.setObjectName("linkBtn")
        self.btn_settings.setFixedWidth(30)
        self.btn_settings.setToolTip(tr("btn_settings_tooltip"))
        self.btn_settings.clicked.connect(self.settings_requested.emit)
        sl.addWidget(self.btn_settings)

        self.btn_help = QPushButton("?")
        self.btn_help.setObjectName("linkBtn")
        self.btn_help.setFixedWidth(30)
        self.btn_help.setToolTip(tr("btn_help_tooltip"))
        self.btn_help.clicked.connect(self.help_requested.emit)
        sl.addWidget(self.btn_help)

        layout.addWidget(status_frame)

        # Seletor de celular Bluetooth (só aparece quando há mais de 1 celular conectado)
        self.phone_selector_frame = QFrame()
        self.phone_selector_frame.setObjectName("card")
        psl = QHBoxLayout(self.phone_selector_frame)
        psl.setContentsMargins(10, 6, 10, 6)
        psl.setSpacing(8)
        self.lbl_phone_selector = QLabel(tr("phone_selector_label"))
        self.lbl_phone_selector.setStyleSheet(
            "color: #9ca3af; font-size: 12px; background: transparent;"
        )
        psl.addWidget(self.lbl_phone_selector)
        self.combo_phone = QComboBox()
        self.combo_phone.setStyleSheet(
            "QComboBox { background-color: #14171c; border: 1px solid #323846; border-radius: 8px; padding: 4px 8px; color: #ffffff; }"
            "QComboBox QAbstractItemView { background-color: #1b1e24; color: #eff1f5; selection-background-color: #1e3a5f; }"
        )
        self.combo_phone.currentIndexChanged.connect(self._on_phone_selected)
        psl.addWidget(self.combo_phone, 1)
        self.phone_selector_frame.setVisible(False)
        layout.addWidget(self.phone_selector_frame)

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

        self.btn_whats_new = QPushButton(tr("btn_whats_new"))
        self.btn_whats_new.setObjectName("linkBtn")
        self.btn_whats_new.clicked.connect(self.whats_new_requested.emit)
        self.btn_whats_new.setVisible(False)
        ul.addWidget(self.btn_whats_new)

        self.btn_update = QPushButton(tr("btn_update"))
        self.btn_update.setObjectName("linkBtn")
        self.btn_update.clicked.connect(self.update_requested.emit)
        ul.addWidget(self.btn_update)

        self.btn_restart = QPushButton(tr("btn_restart"))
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
        self.number_input.setPlaceholderText(tr("placeholder_number"))
        self.number_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.number_input.returnPressed.connect(self._on_call_clicked)
        self.number_input.textEdited.connect(self._on_number_edited)
        input_row.addWidget(self.number_input)

        self.btn_back = QPushButton()
        self.btn_back.setIcon(make_backspace_icon())
        self.btn_back.setIconSize(QSize(22, 22))
        self.btn_back.setToolTip(tr("tooltip_backspace"))
        self.btn_back.setFixedSize(46, 48)
        self.btn_back.clicked.connect(self._on_backspace)
        input_row.addWidget(self.btn_back)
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
        self.btn_plus = QPushButton(tr("btn_plus_ddi"))
        self.btn_plus.clicked.connect(lambda: self._on_digit("+"))
        self.btn_clear = QPushButton(tr("btn_clear"))
        self.btn_clear.clicked.connect(self.number_input.clear)
        extra_row.addWidget(self.btn_plus)
        extra_row.addWidget(self.btn_clear)
        dl.addLayout(extra_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.btn_call = QPushButton(tr("btn_call"))
        self.btn_call.setObjectName("callBtn")
        self.btn_call.clicked.connect(self._on_call_clicked)
        action_row.addWidget(self.btn_call)

        self.btn_hangup = QPushButton(tr("btn_hangup"))
        self.btn_hangup.setObjectName("hangupBtn")
        self.btn_hangup.clicked.connect(self.backend.hangup_all)
        self.btn_hangup.setVisible(False)
        action_row.addWidget(self.btn_hangup)
        dl.addLayout(action_row)

        self.tabs.addTab(dial_tab, tr("tab_dialer"))

        # --- Aba 2: Contatos ---
        contacts_tab = QWidget()
        cl = QVBoxLayout(contacts_tab)
        cl.setContentsMargins(4, 10, 4, 4)
        cl.setSpacing(8)

        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        self.contact_search = QLineEdit()
        self.contact_search.setObjectName("searchInput")
        self.contact_search.setPlaceholderText(tr("placeholder_search"))
        self.contact_search.textChanged.connect(self._render_contacts)
        search_row.addWidget(self.contact_search)

        self.btn_sync_contacts = QPushButton(tr("btn_refresh"))
        self.btn_sync_contacts.setObjectName("linkBtn")
        self.btn_sync_contacts.clicked.connect(
            lambda: self.backend.sync_phonebook(force=True)
        )
        search_row.addWidget(self.btn_sync_contacts)
        cl.addLayout(search_row)

        self.contacts_status = QLabel(tr("contacts_disconnected"))
        self.contacts_status.setWordWrap(True)
        self.contacts_status.setStyleSheet("color: #9ca3af; font-size: 11px;")
        cl.addWidget(self.contacts_status)

        self.contacts_list = QListWidget()
        self.contacts_list.itemDoubleClicked.connect(self._on_contact_double_clicked)
        cl.addWidget(self.contacts_list)

        self.btn_call_contact = QPushButton(tr("btn_call_contact"))
        self.btn_call_contact.setObjectName("callBtn")
        self.btn_call_contact.setEnabled(False)
        self.btn_call_contact.clicked.connect(self._on_call_selected_contact)
        self.contacts_list.itemSelectionChanged.connect(
            self._update_contact_call_btn
        )
        cl.addWidget(self.btn_call_contact)

        self.tabs.addTab(contacts_tab, tr("tab_contacts"))

        # --- Aba 3: Recentes (direto do celular, só em memória) ---
        hist_tab = QWidget()
        hl = QVBoxLayout(hist_tab)
        hl.setContentsMargins(4, 10, 4, 4)
        hl.setSpacing(8)

        hist_top = QHBoxLayout()
        hist_top.setSpacing(6)
        self.history_status = QLabel(tr("history_disconnected"))
        self.history_status.setWordWrap(True)
        self.history_status.setStyleSheet("color: #9ca3af; font-size: 11px;")
        self.history_status.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        hist_top.addWidget(self.history_status)

        self.btn_sync_history = QPushButton(tr("btn_refresh"))
        self.btn_sync_history.setObjectName("linkBtn")
        self.btn_sync_history.clicked.connect(
            lambda: self.backend.sync_phonebook(force=True)
        )
        hist_top.addWidget(self.btn_sync_history)
        hl.addLayout(hist_top)

        self.history_list = QListWidget()
        self.history_list.itemDoubleClicked.connect(self._on_history_double_clicked)
        hl.addWidget(self.history_list)

        self.btn_call_history = QPushButton(tr("btn_call_history"))
        self.btn_call_history.setObjectName("callBtn")
        self.btn_call_history.setEnabled(False)
        self.btn_call_history.clicked.connect(self._on_call_selected_history)
        self.history_list.itemSelectionChanged.connect(
            self._update_history_call_btn
        )
        hl.addWidget(self.btn_call_history)

        self.tabs.addTab(hist_tab, tr("tab_recents"))

        # --- Aba 4 (opcional): KDE Connect ---
        self.kdec_tab = QWidget()
        kl = QVBoxLayout(self.kdec_tab)
        kl.setContentsMargins(4, 10, 4, 4)
        kl.setSpacing(10)

        kdec_card = QFrame()
        kdec_card.setObjectName("card")
        kcl_outer = QVBoxLayout(kdec_card)
        kcl_outer.setContentsMargins(12, 10, 10, 10)
        kcl_outer.setSpacing(6)

        kcl = QHBoxLayout()
        kcl.setSpacing(8)

        kdec_info = QVBoxLayout()
        kdec_info.setSpacing(2)
        self.kdec_name_label = QLabel(tr("kdec_title_none"))
        self.kdec_name_label.setStyleSheet(
            "color: #ffffff; font-weight: 700; font-size: 14px; background: transparent;"
        )
        kdec_info.addWidget(self.kdec_name_label)

        self.kdec_sub_label = QLabel(tr("kdec_sub_offline"))
        self.kdec_sub_label.setWordWrap(True)
        self.kdec_sub_label.setStyleSheet(
            "color: #9ca3af; font-size: 12px; background: transparent;"
        )
        kdec_info.addWidget(self.kdec_sub_label)
        kcl.addLayout(kdec_info, 1)

        self.btn_kdec_refresh = QPushButton(tr("btn_refresh"))
        self.btn_kdec_refresh.setObjectName("linkBtn")
        self.btn_kdec_refresh.clicked.connect(self.refresh_kdeconnect)
        kcl.addWidget(self.btn_kdec_refresh)
        kcl_outer.addLayout(kcl)

        self.kdec_dev_row = QWidget()
        kdr = QHBoxLayout(self.kdec_dev_row)
        kdr.setContentsMargins(0, 2, 0, 0)
        kdr.setSpacing(6)
        self.lbl_kdec_device = QLabel(tr("kdec_device_label"))
        self.lbl_kdec_device.setStyleSheet("color: #9ca3af; font-size: 12px; background: transparent;")
        kdr.addWidget(self.lbl_kdec_device)
        self.kdec_device_combo = QComboBox()
        self.kdec_device_combo.setStyleSheet(
            "QComboBox { background-color: #14171c; border: 1px solid #323846; border-radius: 8px; padding: 4px 8px; color: #ffffff; }"
            "QComboBox QAbstractItemView { background-color: #1b1e24; color: #eff1f5; selection-background-color: #1e3a5f; }"
        )
        self.kdec_device_combo.currentIndexChanged.connect(self._on_kdec_device_selected)
        kdr.addWidget(self.kdec_device_combo, 1)
        self.kdec_dev_row.setVisible(False)
        kcl_outer.addWidget(self.kdec_dev_row)

        kl.addWidget(kdec_card)

        kdec_grid = QGridLayout()
        kdec_grid.setSpacing(8)

        self.btn_kdec_sms = QPushButton(tr("kdec_btn_sms"))
        self.btn_kdec_sms.setMinimumHeight(44)
        self.btn_kdec_sms.clicked.connect(self._on_kdec_sms)
        kdec_grid.addWidget(self.btn_kdec_sms, 0, 0)

        self.btn_kdec_ring = QPushButton(tr("kdec_btn_ring"))
        self.btn_kdec_ring.setMinimumHeight(44)
        self.btn_kdec_ring.clicked.connect(self._on_kdec_ring)
        kdec_grid.addWidget(self.btn_kdec_ring, 0, 1)

        self.btn_kdec_file = QPushButton(tr("kdec_btn_file"))
        self.btn_kdec_file.setMinimumHeight(44)
        self.btn_kdec_file.clicked.connect(self._on_kdec_file)
        kdec_grid.addWidget(self.btn_kdec_file, 1, 0)

        self.btn_kdec_ping = QPushButton(tr("kdec_btn_ping"))
        self.btn_kdec_ping.setMinimumHeight(44)
        self.btn_kdec_ping.clicked.connect(self._on_kdec_ping)
        kdec_grid.addWidget(self.btn_kdec_ping, 1, 1)

        self.btn_kdec_text = QPushButton(tr("kdec_btn_text"))
        self.btn_kdec_text.setMinimumHeight(42)
        self.btn_kdec_text.clicked.connect(self._on_kdec_text)
        kdec_grid.addWidget(self.btn_kdec_text, 2, 0, 1, 2)
        kl.addLayout(kdec_grid)

        self.btn_kdec_app = QPushButton(tr("kdec_btn_app"))
        self.btn_kdec_app.setObjectName("linkBtn")
        self.btn_kdec_app.setMinimumHeight(38)
        self.btn_kdec_app.clicked.connect(open_kdeconnect_app)
        kl.addWidget(self.btn_kdec_app)

        self.kdec_feedback = QLabel("")
        self.kdec_feedback.setWordWrap(True)
        self.kdec_feedback.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.kdec_feedback.setStyleSheet("color: #86efac; font-size: 12px;")
        self.kdec_feedback.setVisible(False)
        kl.addWidget(self.kdec_feedback)

        kl.addStretch()

        self.btn_kdec_disable = QPushButton(tr("kdec_btn_disable"))
        self.btn_kdec_disable.setStyleSheet("color: #9ca3af; font-size: 11.5px; padding: 6px;")
        self.btn_kdec_disable.clicked.connect(
            lambda: self.kdeconnect_toggle_requested.emit(False)
        )
        kl.addWidget(self.btn_kdec_disable)

        self.tabs.currentChanged.connect(self._on_tab_changed)

        self.footer_label = QLabel(tr("footer_tray", ver=APP_VERSION))
        self.footer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.footer_label.setStyleSheet("color: #6b7280; font-size: 11px;")
        layout.addWidget(self.footer_label)

    def set_kdeconnect_enabled(self, enabled: bool) -> None:
        self._kdec_enabled = enabled
        idx = self.tabs.indexOf(self.kdec_tab)
        if enabled and idx == -1:
            self.tabs.addTab(self.kdec_tab, tr("tab_kdeconnect"))
            self.refresh_kdeconnect()
        elif not enabled and idx != -1:
            self.tabs.removeTab(idx)

    def refresh_kdeconnect(self) -> None:
        self.kdec_feedback.setVisible(False)
        action_btns = (
            self.btn_kdec_sms,
            self.btn_kdec_ring,
            self.btn_kdec_file,
            self.btn_kdec_ping,
            self.btn_kdec_text,
        )
        if not self._kdec_client.is_running():
            self._kdec_devices = []
            self._kdec_device = None
            self.kdec_dev_row.setVisible(False)
            self.kdec_name_label.setText(tr("kdec_title_none"))
            self.kdec_sub_label.setText(tr("kdec_sub_missing"))
            for b in action_btns:
                b.setEnabled(False)
            return

        devs = self._kdec_client.list_devices()
        self._kdec_devices = devs
        prev_id = self._kdec_device["id"] if self._kdec_device else None
        self._updating_kdec_combo = True
        self.kdec_device_combo.clear()
        chosen_idx = 0
        for idx, d in enumerate(devs):
            self.kdec_device_combo.addItem(d["name"], d["id"])
            if d["id"] == prev_id:
                chosen_idx = idx
        self.kdec_dev_row.setVisible(len(devs) > 1)
        if devs:
            self.kdec_device_combo.setCurrentIndex(chosen_idx)
        self._updating_kdec_combo = False

        if devs:
            self._apply_kdec_device(devs[chosen_idx])
        else:
            self._kdec_device = None
            self.kdec_name_label.setText(tr("kdec_title_none"))
            self.kdec_sub_label.setText(tr("kdec_sub_offline"))
            for b in action_btns:
                b.setEnabled(False)

    def _apply_kdec_device(self, dev: dict) -> None:
        self._kdec_device = dev
        self.kdec_name_label.setText(dev["name"])
        if dev.get("charge") is not None:
            key = "kdec_battery_charging" if dev.get("charging") else "kdec_battery"
            self.kdec_sub_label.setText(tr(key, pct=dev["charge"]))
        else:
            self.kdec_sub_label.setText(tr("kdec_battery_unknown"))
        for b in (
            self.btn_kdec_sms,
            self.btn_kdec_ring,
            self.btn_kdec_file,
            self.btn_kdec_ping,
            self.btn_kdec_text,
        ):
            b.setEnabled(True)

    def _on_kdec_device_selected(self, idx: int) -> None:
        if self._updating_kdec_combo or idx < 0 or idx >= len(self._kdec_devices):
            return
        self._apply_kdec_device(self._kdec_devices[idx])

    def _show_kdec_msg(self, text: str, is_error: bool = False) -> None:
        self._kdec_msg_gen += 1
        gen = self._kdec_msg_gen
        self.kdec_feedback.setStyleSheet(
            "color: #fca5a5; font-size: 12px;" if is_error else "color: #86efac; font-size: 12px;"
        )
        self.kdec_feedback.setText(text)
        self.kdec_feedback.setVisible(True)
        QTimer.singleShot(5000, lambda: self._clear_kdec_msg_if(gen))

    def _clear_kdec_msg_if(self, gen: int) -> None:
        if gen == self._kdec_msg_gen:
            self.kdec_feedback.setVisible(False)

    def _on_kdec_sms(self) -> None:
        dev_id = self._kdec_device["id"] if self._kdec_device else ""
        open_kdeconnect_sms(dev_id)

    def _on_kdec_ring(self) -> None:
        if not self._kdec_device:
            return
        try:
            self._kdec_client.ring(self._kdec_device["id"])
            self._show_kdec_msg(tr("kdec_msg_ring", name=self._kdec_device["name"]))
        except Exception as e:
            self._show_kdec_msg(tr("kdec_msg_err", err=e), is_error=True)

    def _on_kdec_ping(self) -> None:
        if not self._kdec_device:
            return
        try:
            self._kdec_client.ping(self._kdec_device["id"])
            self._show_kdec_msg(tr("kdec_msg_ping", name=self._kdec_device["name"]))
        except Exception as e:
            self._show_kdec_msg(tr("kdec_msg_err", err=e), is_error=True)

    def _on_kdec_file(self) -> None:
        if not self._kdec_device:
            return
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, tr("kdec_file_dialog"), str(Path.home())
        )
        if not file_paths:
            return
        try:
            count = self._kdec_client.share_files(self._kdec_device["id"], file_paths)
            if count == 1:
                self._show_kdec_msg(
                    tr("kdec_msg_file", fname=os.path.basename(file_paths[0]), name=self._kdec_device["name"])
                )
            elif count > 1:
                self._show_kdec_msg(
                    tr("kdec_msg_files", count=count, name=self._kdec_device["name"])
                )
        except Exception as e:
            self._show_kdec_msg(tr("kdec_msg_err", err=e), is_error=True)

    def _on_kdec_text(self) -> None:
        if not self._kdec_device:
            return
        clip = QApplication.clipboard().text().strip() if QApplication.clipboard() else ""
        text, ok = QInputDialog.getText(
            self,
            tr("kdec_text_dialog_title"),
            tr("kdec_text_dialog_prompt"),
            QLineEdit.EchoMode.Normal,
            clip,
        )
        if not ok or not text.strip():
            return
        try:
            self._kdec_client.share_text(self._kdec_device["id"], text.strip())
            self._show_kdec_msg(tr("kdec_msg_text", name=self._kdec_device["name"]))
        except Exception as e:
            self._show_kdec_msg(tr("kdec_msg_err", err=e), is_error=True)

    def retranslate_ui(self) -> None:
        self.btn_reconnect.setText(tr("btn_reconnect"))
        self.btn_bt.setText(tr("btn_bluetooth"))
        self.btn_settings.setToolTip(tr("btn_settings_tooltip"))
        self.btn_help.setToolTip(tr("btn_help_tooltip"))
        self.lbl_phone_selector.setText(tr("phone_selector_label"))
        self.btn_whats_new.setText(tr("btn_whats_new"))
        self.btn_update.setText(tr("btn_update"))
        self.btn_restart.setText(tr("btn_restart"))
        self.number_input.setPlaceholderText(tr("placeholder_number"))
        self.btn_back.setToolTip(tr("tooltip_backspace"))
        self.btn_plus.setText(tr("btn_plus_ddi"))
        self.btn_clear.setText(tr("btn_clear"))
        self.btn_call.setText(tr("btn_call"))
        self.btn_hangup.setText(tr("btn_hangup"))
        self.tabs.setTabText(0, tr("tab_dialer"))
        self.tabs.setTabText(1, tr("tab_contacts"))
        self._update_recents_tab_title()
        kdec_idx = self.tabs.indexOf(self.kdec_tab)
        if kdec_idx != -1:
            self.tabs.setTabText(kdec_idx, tr("tab_kdeconnect"))
        self.lbl_kdec_device.setText(tr("kdec_device_label"))
        self.btn_kdec_refresh.setText(tr("btn_refresh"))
        self.btn_kdec_sms.setText(tr("kdec_btn_sms"))
        self.btn_kdec_ring.setText(tr("kdec_btn_ring"))
        self.btn_kdec_file.setText(tr("kdec_btn_file"))
        self.btn_kdec_ping.setText(tr("kdec_btn_ping"))
        self.btn_kdec_text.setText(tr("kdec_btn_text"))
        self.btn_kdec_app.setText(tr("kdec_btn_app"))
        self.btn_kdec_disable.setText(tr("kdec_btn_disable"))
        if self._kdec_enabled:
            self.refresh_kdeconnect()
        self.contact_search.setPlaceholderText(tr("placeholder_search"))
        self.btn_sync_contacts.setText(tr("btn_refresh"))
        self.btn_call_contact.setText(tr("btn_call_contact"))
        self.btn_sync_history.setText(tr("btn_refresh"))
        self.btn_call_history.setText(tr("btn_call_history"))
        self.footer_label.setText(tr("footer_tray", ver=APP_VERSION))
        self.update_gateways(self.backend.gateways)
        if self._all_contacts:
            self.contacts_status.setText(tr("contacts_loaded", count=len(self._all_contacts)))
        else:
            self.contacts_status.setText(
                tr("contacts_empty") if self.backend.primary_gateway() else tr("contacts_disconnected")
            )
        if self._all_history:
            self.update_history(self._all_history, tr("history_loaded", count=len(self._all_history)))
        else:
            self.history_status.setText(
                tr("history_empty") if self.backend.primary_gateway() else tr("history_disconnected")
            )
        self._render_contacts()

    def show_update_available(self, tag: str) -> None:
        self.update_frame.setObjectName("updateBar")
        self.update_frame.style().unpolish(self.update_frame)
        self.update_frame.style().polish(self.update_frame)
        self.update_label.setText(tr("update_available_banner", tag=tag))
        self.update_label.setStyleSheet(
            "color: #dbeafe; font-size: 12px; font-weight: 600; background: transparent;"
        )
        self.btn_whats_new.setVisible(True)
        self.btn_update.setText(tr("btn_update"))
        self.btn_update.setEnabled(True)
        self.btn_update.setVisible(True)
        self.btn_restart.setVisible(False)
        self.update_frame.setVisible(True)

    def show_update_progress(self, percent: int) -> None:
        self.btn_update.setEnabled(False)
        self.btn_update.setText(f"{percent}%")
        self.update_label.setText(tr("update_downloading", pct=percent))

    def show_update_done(self, tag: str) -> None:
        self.update_frame.setObjectName("updateDoneBar")
        self.update_frame.style().unpolish(self.update_frame)
        self.update_frame.style().polish(self.update_frame)
        self.update_label.setText(tr("update_done_banner", tag=tag))
        self.update_label.setStyleSheet(
            "color: #dcfce7; font-size: 12px; font-weight: 600; background: transparent;"
        )
        self.btn_whats_new.setVisible(False)
        self.btn_update.setVisible(False)
        self.btn_restart.setVisible(True)
        self.update_frame.setVisible(True)

    def show_update_error(self, msg: str) -> None:
        self.btn_update.setEnabled(True)
        self.btn_update.setText(tr("btn_update"))
        self.show_error(msg)

    def _update_recents_tab_title(self) -> None:
        if self._missed_count > 0:
            self.tabs.setTabText(2, tr("tab_recents_badge", count=self._missed_count))
        else:
            self.tabs.setTabText(2, tr("tab_recents"))

    def record_missed_call(self, caller: str, number: str) -> None:
        """Incrementa contador de chamadas perdidas em RAM e exibe na aba Recentes até ser vista."""
        if self.tabs.currentIndex() != 2 or not self.isVisible():
            self._missed_count += 1
            self._update_recents_tab_title()
        now_str = datetime.now().strftime("%d/%m %H:%M")
        entry = {
            "name": caller if caller != number else "",
            "number": number,
            "direction": "Perdida",
            "time": now_str,
        }
        updated = [entry] + list(self._all_history)
        self.update_history(updated, tr("history_loaded", count=len(updated)))

    def _on_tab_changed(self, idx: int) -> None:
        if idx == 2 and self._missed_count > 0:
            self._missed_count = 0
            self._update_recents_tab_title()
        if idx in (1, 2) and self.backend.primary_gateway():
            if not self._all_contacts and not self._all_history:
                self.backend.sync_phonebook(force=False)
        elif self.tabs.widget(idx) is self.kdec_tab:
            self.refresh_kdeconnect()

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
            empty = QListWidgetItem(tr("no_search_match"))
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
                icon_txt = tr("missed_label")
            elif direction == "Recebida":
                icon_txt = "↙"
            else:
                icon_txt = "•"
            num = entry.get("number", "")
            name = entry.get("name", "")
            when = entry.get("time", "")
            title = name if name else (num or tr("call_hidden_number"))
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

    def _on_number_edited(self, text: str) -> None:
        cleaned = sanitize_dial_number(text)
        if cleaned != text:
            pos = self.number_input.cursorPosition()
            removed = len(text[:pos]) - len(sanitize_dial_number(text[:pos]))
            self.number_input.blockSignals(True)
            self.number_input.setText(cleaned)
            self.number_input.setCursorPosition(max(0, pos - removed))
            self.number_input.blockSignals(False)

    def _on_phone_selected(self, idx: int) -> None:
        if self._updating_phone_combo or idx < 0:
            return
        gw_path = self.combo_phone.itemData(idx)
        if gw_path:
            self.backend.set_selected_gateway(str(gw_path))

    def _on_reconnect_clicked(self) -> None:
        self.status_text.setText(tr("status_reconnecting"))
        self.backend.reconnect_last_device()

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
        self._updating_phone_combo = True
        self.combo_phone.clear()
        primary = self.backend.primary_gateway()
        chosen_idx = 0
        for idx, (gw_path, gw_info) in enumerate(gateways.items()):
            gw_name = gw_info.get("name") or gw_info.get("address") or tr("bt_phone_default")
            self.combo_phone.addItem(gw_name, gw_path)
            if gw_path == primary:
                chosen_idx = idx
        self.phone_selector_frame.setVisible(len(gateways) > 1)
        if gateways:
            self.combo_phone.setCurrentIndex(chosen_idx)
        self._updating_phone_combo = False

        if gateways and primary and primary in gateways:
            active_gw = gateways[primary]
            name = active_gw.get("name") or active_gw.get("address") or tr("bt_phone_default")
            battery = active_gw.get("battery")
            self.status_dot.setStyleSheet(
                "color: #22c55e; font-size: 14px; background: transparent;"
            )
            self.status_text.setText(format_status_connected(name, battery))
            self.btn_reconnect.setVisible(False)
            self.btn_call.setEnabled(True)
            self.btn_sync_contacts.setEnabled(True)
            self.btn_sync_history.setEnabled(True)
            self.feedback_label.setVisible(False)
        else:
            self.status_dot.setStyleSheet(
                "color: #f59e0b; font-size: 14px; background: transparent;"
            )
            self.status_text.setText(tr("status_connect_prompt"))
            self.btn_reconnect.setVisible(self.backend.can_reconnect())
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

        self.settings: dict = load_settings()
        if self.settings.get("language") and not any(
            a.startswith("--lang") for a in sys.argv[1:]
        ):
            set_language(self.settings["language"])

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

        self.ringtone_player = RingtonePlayer(self.app)
        self.shortcuts_mgr = GlobalShortcutsManager(self.backend.bus, self.app)
        self.shortcuts_mgr.answer_triggered.connect(self._on_shortcut_answer)
        self.shortcuts_mgr.reject_triggered.connect(self._on_shortcut_reject)
        if bool(self.settings.get("global_shortcuts_enabled", False)):
            self.shortcuts_mgr.set_enabled(True)

        self.dialer.update_requested.connect(self._start_update_download)
        self.dialer.whats_new_requested.connect(self.show_whats_new_dialog)
        self.dialer.restart_requested.connect(self.restart_app)
        self.dialer.help_requested.connect(self.show_help_dialog)
        self.dialer.settings_requested.connect(self.show_settings_dialog)
        self.dialer.kdeconnect_toggle_requested.connect(self.set_kdeconnect_enabled)
        self._help_dialog: HelpDiagnosticDialog | None = None
        self._settings_dialog: SettingsDialog | None = None

        # Ativa a aba KDE Connect conforme preferência salva ou detecção automática
        saved_kdec = self.settings.get("kdeconnect_enabled")
        if saved_kdec is None:
            self._kdeconnect_enabled = KDEConnectClient(self.backend.bus).is_running()
        else:
            self._kdeconnect_enabled = bool(saved_kdec)
        self.dialer.set_kdeconnect_enabled(self._kdeconnect_enabled)
        self.act_kdec_toggle.setChecked(self._kdeconnect_enabled)

        self._latest_tag: str = ""
        self._latest_download_url: str = ""
        self._latest_sha256_url: str = ""
        self._latest_html_url: str = ""
        self._latest_notes: str = ""
        self._update_etag: str = ""
        self._notified_tag: str = ""
        self._dnd_enabled: bool = False
        self._update_checker: UpdateCheckerThread | None = None
        self._update_downloader: UpdateDownloaderThread | None = None
        self._tracked_incoming: dict[str, dict] = {}
        self._ever_active_calls: set[str] = set()
        self._notif_actions: dict[int, tuple[str, str]] = {}
        self._incoming_notif_ids: dict[str, int] = {}
        self._setup_notification_actions()

        self._on_gateways_changed(self.backend.gateways)
        self._on_calls_changed(self.backend.calls)
        if self.backend.primary_gateway():
            QTimer.singleShot(800, lambda: self.backend.sync_phonebook(force=True))

        # Verifica atualizações no GitHub 3s após abrir e a cada 6 horas (se habilitado nas Configurações)
        QTimer.singleShot(3000, self._auto_check_updates)
        self._update_timer = QTimer(self.app)
        self._update_timer.setInterval(6 * 60 * 60 * 1000)
        self._update_timer.timeout.connect(self._auto_check_updates)
        self._update_timer.start()

        if not start_minimized:
            self.dialer.show()

    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(make_phone_icon("#1e88e5"), self.app)
        self.tray.setToolTip(tr("tray_waiting", app=APP_NAME))
        self.tray.activated.connect(self._on_tray_activated)

        menu = QMenu()
        self.act_open = QAction(tr("tray_open"), menu)
        self.act_open.triggered.connect(self.show_dialer)
        menu.addAction(self.act_open)

        self.act_dnd = QAction(tr("tray_dnd"), menu)
        self.act_dnd.setCheckable(True)
        self.act_dnd.setChecked(False)
        self.act_dnd.triggered.connect(self.set_dnd_enabled)
        menu.addAction(self.act_dnd)

        self.act_bt = QAction(tr("tray_bt_settings"), menu)
        self.act_bt.triggered.connect(open_bluetooth_settings)
        menu.addAction(self.act_bt)

        self.act_refresh = QAction(tr("tray_refresh_conn"), menu)
        self.act_refresh.triggered.connect(lambda: self.backend.refresh_all(True))
        menu.addAction(self.act_refresh)

        self.act_reconnect = QAction(tr("tray_reconnect"), menu)
        self.act_reconnect.triggered.connect(self.backend.reconnect_last_device)
        menu.addAction(self.act_reconnect)

        self.act_check_upd = QAction(tr("tray_check_updates"), menu)
        self.act_check_upd.triggered.connect(lambda: self.check_for_updates(manual=True))
        menu.addAction(self.act_check_upd)

        self.act_settings = QAction(tr("tray_settings"), menu)
        self.act_settings.triggered.connect(self.show_settings_dialog)
        menu.addAction(self.act_settings)

        self.act_help = QAction(tr("tray_help"), menu)
        self.act_help.triggered.connect(self.show_help_dialog)
        menu.addAction(self.act_help)

        self.act_kdec_toggle = QAction(tr("tray_kdec_toggle"), menu)
        self.act_kdec_toggle.setCheckable(True)
        self.act_kdec_toggle.triggered.connect(self.set_kdeconnect_enabled)
        menu.addAction(self.act_kdec_toggle)

        self.lang_menu = QMenu(tr("tray_language"), menu)
        self.act_lang_en = QAction("English", self.lang_menu)
        self.act_lang_en.setCheckable(True)
        self.act_lang_en.setChecked(CURRENT_LANG == "en")
        self.act_lang_en.triggered.connect(lambda: self.switch_language("en"))
        self.lang_menu.addAction(self.act_lang_en)

        self.act_lang_pt = QAction("Português (BR)", self.lang_menu)
        self.act_lang_pt.setCheckable(True)
        self.act_lang_pt.setChecked(CURRENT_LANG == "pt")
        self.act_lang_pt.triggered.connect(lambda: self.switch_language("pt"))
        self.lang_menu.addAction(self.act_lang_pt)

        self.act_lang_es = QAction("Español", self.lang_menu)
        self.act_lang_es.setCheckable(True)
        self.act_lang_es.setChecked(CURRENT_LANG == "es")
        self.act_lang_es.triggered.connect(lambda: self.switch_language("es"))
        self.lang_menu.addAction(self.act_lang_es)
        menu.addMenu(self.lang_menu)

        menu.addSeparator()

        self.act_quit = QAction(tr("tray_quit"), menu)
        self.act_quit.triggered.connect(self.quit_app)
        menu.addAction(self.act_quit)

        self.tray.setContextMenu(menu)
        self.tray.show()

    def _apply_language_ui(self) -> None:
        self.act_lang_en.setChecked(CURRENT_LANG == "en")
        self.act_lang_pt.setChecked(CURRENT_LANG == "pt")
        self.act_lang_es.setChecked(CURRENT_LANG == "es")
        self.act_open.setText(tr("tray_open"))
        self.act_dnd.setText(tr("tray_dnd"))
        self.act_bt.setText(tr("tray_bt_settings"))
        self.act_refresh.setText(tr("tray_refresh_conn"))
        self.act_reconnect.setText(tr("tray_reconnect"))
        self.act_check_upd.setText(tr("tray_check_updates"))
        self.act_settings.setText(tr("tray_settings"))
        self.act_help.setText(tr("tray_help"))
        self.act_kdec_toggle.setText(tr("tray_kdec_toggle"))
        self.lang_menu.setTitle(tr("tray_language"))
        self.act_quit.setText(tr("tray_quit"))
        self.dialer.retranslate_ui()
        self.popup.retranslate_ui()
        if self._help_dialog is not None:
            self._help_dialog.retranslate_ui()
        if self._settings_dialog is not None:
            self._settings_dialog.retranslate_ui()
        self._on_gateways_changed(self.backend.gateways)

    def switch_language(self, lang: str) -> None:
        set_language(lang)
        self.settings["language"] = CURRENT_LANG
        save_settings(self.settings)
        self._apply_language_ui()

    def _on_settings_changed(self, new_settings: dict) -> None:
        self.settings.update(new_settings)
        save_settings(self.settings)
        self.shortcuts_mgr.set_enabled(
            bool(self.settings.get("global_shortcuts_enabled", False))
        )
        if self._help_dialog is not None and self._help_dialog.isVisible():
            self._help_dialog.refresh_diagnostics()

    def _on_shortcut_answer(self) -> None:
        for c_path, c_info in self.backend.calls.items():
            if c_info.get("state") in ("incoming", "waiting"):
                self.backend.answer(c_path)
                return

    def _on_shortcut_reject(self) -> None:
        if not self.backend.calls:
            return
        for c_path, c_info in self.backend.calls.items():
            if c_info.get("state") in ("incoming", "waiting"):
                self.backend.hangup(c_path)
                return
        self.backend.hangup_all()

    def _on_clear_temp_files(self) -> None:
        self.ringtone_player.stop()
        removed = clear_temp_files()
        if self._settings_dialog is not None:
            msg = (
                tr("settings_tmp_done", count=len(removed))
                if removed
                else tr("settings_tmp_nothing")
            )
            self._settings_dialog.show_data_feedback(msg)

    def _on_reset_settings(self) -> None:
        self.ringtone_player.stop()
        removed = reset_settings_data()
        self.settings = dict(DEFAULT_SETTINGS)
        self.shortcuts_mgr.set_enabled(False)
        set_language(detect_language(sys.argv[1:]))
        self._kdeconnect_enabled = KDEConnectClient(self.backend.bus).is_running()
        self.act_kdec_toggle.setChecked(self._kdeconnect_enabled)
        self.dialer.set_kdeconnect_enabled(self._kdeconnect_enabled)
        self._apply_language_ui()
        if self._settings_dialog is not None:
            self._settings_dialog.sync_state(self.settings, self._kdeconnect_enabled)
            msg = tr("settings_reset_done") if removed else tr("settings_reset_nothing")
            self._settings_dialog.show_data_feedback(msg)
        if self._help_dialog is not None and self._help_dialog.isVisible():
            self._help_dialog.refresh_diagnostics()

    def _on_uninstall_everything(self) -> None:
        self.ringtone_player.stop()
        uninstall_app_files()
        self.ipc_server.close()
        QLocalServer.removeServer(SERVER_NAME)

        # Remove o próprio arquivo .AppImage com segurança 1s após encerrar (quando o FUSE desmontar)
        safe_ai = get_safe_appimage_path()
        if safe_ai is not None:
            try:
                subprocess.Popen(
                    ["/bin/sh", "-c", 'sleep 1; rm -f -- "$1"', "_", str(safe_ai)],
                    start_new_session=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                pass
        self.quit_app()

    def set_kdeconnect_enabled(self, enabled: bool) -> None:
        self._kdeconnect_enabled = bool(enabled)
        self.settings["kdeconnect_enabled"] = self._kdeconnect_enabled
        save_settings(self.settings)
        self.act_kdec_toggle.setChecked(self._kdeconnect_enabled)
        self.dialer.set_kdeconnect_enabled(self._kdeconnect_enabled)
        if self._settings_dialog is not None:
            self._settings_dialog.sync_state(self.settings, self._kdeconnect_enabled)
        if self._help_dialog is not None and self._help_dialog.isVisible():
            self._help_dialog.refresh_diagnostics()

    def show_settings_dialog(self) -> None:
        if self._settings_dialog is None:
            self._settings_dialog = SettingsDialog(
                self.settings,
                self.ringtone_player,
                self._kdeconnect_enabled,
                self.dialer,
            )
            self._settings_dialog.settings_changed.connect(self._on_settings_changed)
            self._settings_dialog.kdeconnect_toggled.connect(self.set_kdeconnect_enabled)
            self._settings_dialog.clear_temp_requested.connect(self._on_clear_temp_files)
            self._settings_dialog.reset_settings_requested.connect(self._on_reset_settings)
            self._settings_dialog.uninstall_requested.connect(self._on_uninstall_everything)
        else:
            self._settings_dialog.retranslate_ui()
            self._settings_dialog.sync_state(self.settings, self._kdeconnect_enabled)
        self._settings_dialog.show()
        self._settings_dialog.raise_()
        self._settings_dialog.activateWindow()

    def show_help_dialog(self) -> None:
        if self._help_dialog is None:
            self._help_dialog = HelpDiagnosticDialog(
                self.backend,
                self.dialer,
                kdeconnect_getter=lambda: self._kdeconnect_enabled,
                shortcuts_getter=lambda: bool(self.settings.get("global_shortcuts_enabled", False)),
            )
        else:
            self._help_dialog.retranslate_ui()
        self._help_dialog.show()
        self._help_dialog.raise_()
        self._help_dialog.activateWindow()

    def _auto_check_updates(self) -> None:
        if bool(self.settings.get("auto_check_updates", True)):
            self.check_for_updates(manual=False)

    def _on_etag_received(self, etag: str) -> None:
        self._update_etag = etag

    def check_for_updates(self, manual: bool = False) -> None:
        if self._update_checker and self._update_checker.isRunning():
            return
        checker = UpdateCheckerThread(
            self.app, etag="" if manual else self._update_etag
        )
        checker.etag_received.connect(self._on_etag_received)
        checker.update_available.connect(
            lambda tag, dl_url, sha_url, html_url, body: self._on_update_available(
                tag, dl_url, sha_url, html_url, body, manual
            )
        )
        if manual:
            checker.up_to_date.connect(
                lambda ver: send_desktop_notification(
                    APP_NAME, tr("notif_up_to_date", ver=ver), urgency=1
                )
            )
            checker.check_failed.connect(
                lambda err: self.dialer.show_error(tr("err_check_updates", err=err))
            )
        self._update_checker = checker
        checker.start()

    def _on_update_available(
        self,
        tag: str,
        download_url: str,
        sha256_url: str,
        html_url: str,
        body: str,
        manual: bool,
    ) -> None:
        self._latest_tag = tag
        self._latest_download_url = download_url
        self._latest_sha256_url = sha256_url
        self._latest_html_url = html_url
        self._latest_notes = body
        self.dialer.show_update_available(tag)
        if manual or self._notified_tag != tag:
            self._notified_tag = tag
            send_desktop_notification(
                tr("notif_update_title", app=APP_NAME),
                tr("notif_update_body", tag=tag),
                urgency=1,
            )

    def show_whats_new_dialog(self) -> None:
        if not self._latest_tag:
            return
        dlg = QDialog(self.dialer)
        dlg.setWindowTitle(tr("whats_new_title", app=APP_NAME, tag=self._latest_tag))
        dlg.setWindowIcon(make_phone_icon())
        dlg.resize(520, 460)
        vl = QVBoxLayout(dlg)
        vl.setContentsMargins(14, 14, 14, 14)
        vl.setSpacing(10)

        viewer = QPlainTextEdit()
        viewer.setReadOnly(True)
        viewer.setPlainText(self._latest_notes or tr("whats_new_empty"))
        viewer.setStyleSheet(
            "QPlainTextEdit { background-color: #14171c; color: #eff1f5; "
            "border: 1px solid #323846; border-radius: 8px; padding: 10px; font-size: 12.5px; }"
        )
        vl.addWidget(viewer, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        if self._latest_html_url:
            btn_gh = QPushButton(tr("whats_new_open_gh"))
            btn_gh.setObjectName("linkBtn")
            btn_gh.clicked.connect(lambda: webbrowser.open(self._latest_html_url))
            row.addWidget(btn_gh)
        row.addStretch()
        btn_close = QPushButton(tr("help_btn_close"))
        btn_close.clicked.connect(dlg.accept)
        row.addWidget(btn_close)
        vl.addLayout(row)

        dlg.exec()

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
            tr("notif_updated_title", app=APP_NAME, tag=tag),
            tr("notif_updated_body"),
            urgency=1,
        )

    def restart_app(self) -> None:
        """Encerra a instância atual e abre a versão recém-atualizada."""
        if self.backend.calls:
            if not ask_confirm(
                self.dialer,
                tr("restart_call_title"),
                tr("restart_call_body"),
                warning=False,
            ):
                return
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

    def _setup_notification_actions(self) -> None:
        try:
            self.backend.bus.add_signal_receiver(
                self._on_notification_action,
                dbus_interface="org.freedesktop.Notifications",
                signal_name="ActionInvoked",
            )
            self.backend.bus.add_signal_receiver(
                self._on_notification_closed,
                dbus_interface="org.freedesktop.Notifications",
                signal_name="NotificationClosed",
            )
        except Exception:
            pass

    def _on_notification_action(self, notif_id, action_key) -> None:
        nid = int(notif_id)
        entry = self._notif_actions.pop(nid, None)
        if not entry:
            return
        kind, payload = entry
        key = str(action_key)
        if kind == "incoming":
            self._incoming_notif_ids.pop(payload, None)
            if key == "answer":
                self.backend.answer(payload)
            elif key == "reject":
                self.backend.hangup(payload)
        elif kind == "missed" and key == "callback" and payload:
            self.backend.dial(payload)

    def _on_notification_closed(self, notif_id, reason) -> None:
        nid = int(notif_id)
        entry = self._notif_actions.pop(nid, None)
        if entry and entry[0] == "incoming":
            self._incoming_notif_ids.pop(entry[1], None)

    def _remember_notif_action(self, nid: int, kind: str, payload: str) -> None:
        if not nid:
            return
        if len(self._notif_actions) > 50:
            oldest = next(iter(self._notif_actions))
            self._notif_actions.pop(oldest, None)
        self._notif_actions[nid] = (kind, payload)

    def set_dnd_enabled(self, enabled: bool) -> None:
        self._dnd_enabled = bool(enabled)
        self.act_dnd.setChecked(self._dnd_enabled)
        if self._dnd_enabled:
            self.ringtone_player.stop()
        self._on_gateways_changed(self.backend.gateways)

    def _on_gateways_changed(self, gateways: dict) -> None:
        self.dialer.update_gateways(gateways)
        primary = self.backend.primary_gateway()
        if self._dnd_enabled:
            self.tray.setIcon(make_phone_icon("#475569", "#a855f7"))
            self.tray.setToolTip(tr("tray_dnd_tooltip", app=APP_NAME))
            return
        if gateways and primary and primary in gateways:
            active_gw = gateways[primary]
            name = active_gw.get("name") or active_gw.get("address")
            self.tray.setIcon(make_phone_icon("#1e88e5", "#22c55e"))
            self.tray.setToolTip(tr("tray_connected", app=APP_NAME, name=name))
        else:
            self.tray.setIcon(make_phone_icon("#475569", "#f59e0b"))
            self.tray.setToolTip(tr("tray_disconnected", app=APP_NAME))

    def _on_calls_changed(self, calls: dict) -> None:
        self.dialer.update_calls(calls)
        all_incoming = bool(calls) and all(
            c.get("state") in ("incoming", "waiting") for c in calls.values()
        )
        if not (self._dnd_enabled and all_incoming):
            self.popup.update_call(calls)
        elif not calls:
            self.popup.update_call({})

        # Rastreia chamadas recebidas e ativas em memória para detectar chamadas perdidas
        for path, info in calls.items():
            st = info.get("state")
            if st in ("incoming", "waiting"):
                self._tracked_incoming[path] = dict(info)
            elif st == "active":
                self._ever_active_calls.add(path)

        for path in list(self._tracked_incoming.keys()):
            if path not in calls:
                info = self._tracked_incoming.pop(path)
                was_active = path in self._ever_active_calls
                self._ever_active_calls.discard(path)
                if not was_active:
                    num = info.get("number") or ""
                    caller = (
                        info.get("name")
                        or self.backend.lookup_contact_name(num)
                        or num
                        or tr("unknown_number")
                    )
                    nid = send_desktop_notification(
                        tr("notif_missed_title"),
                        tr("notif_missed_body", caller=caller),
                        urgency=1,
                        resident=True,
                        icon="call-missed",
                        actions=[( "callback", tr("notif_act_callback"))] if num else None,
                    )
                    if num:
                        self._remember_notif_action(nid, "missed", num)
                    self.dialer.record_missed_call(caller, num)
        for path in list(self._ever_active_calls):
            if path not in calls:
                self._ever_active_calls.discard(path)

        # Fecha notificações de chamada recebida assim que a chamada é atendida ou encerrada
        for c_path in list(self._incoming_notif_ids.keys()):
            c_info = calls.get(c_path)
            if not c_info or c_info.get("state") not in ("incoming", "waiting"):
                nid = self._incoming_notif_ids.pop(c_path, 0)
                self._notif_actions.pop(nid, None)
                close_desktop_notification(nid)

        has_incoming = any(
            c.get("state") in ("incoming", "waiting") for c in calls.values()
        )
        if has_incoming and not self._dnd_enabled:
            if not self.ringtone_player.is_playing():
                self.ringtone_player.start_loop(self.settings)
        else:
            self.ringtone_player.stop()
        if calls and not self._dnd_enabled:
            self.tray.setIcon(make_phone_icon("#22c55e"))

    def _on_incoming_call(self, call_path: str, info: dict) -> None:
        if self._dnd_enabled:
            return
        number = info.get("number") or ""
        caller = (
            info.get("name")
            or self.backend.lookup_contact_name(number)
            or number
            or tr("unknown_number")
        )
        nid = send_desktop_notification(
            tr("notif_incoming_title"),
            tr("notif_incoming_body", caller=caller),
            urgency=2,
            actions=[
                ("answer", tr("notif_act_answer")),
                ("reject", tr("notif_act_reject")),
            ],
        )
        if nid:
            self._incoming_notif_ids[call_path] = nid
            self._remember_notif_action(nid, "incoming", call_path)
        if not self.ringtone_player.is_playing():
            self.ringtone_player.start_loop(self.settings)

    def show_dialer(self) -> None:
        self.dialer.showNormal()
        self.dialer.raise_()
        self.dialer.activateWindow()

    def quit_app(self) -> None:
        self.ringtone_player.stop()
        self.shortcuts_mgr.close()
        self.dialer.force_quit = True
        self.tray.hide()
        self.app.quit()

    def run(self) -> int:
        return self.app.exec()


def main() -> int:
    set_language(detect_language(sys.argv[1:]))
    if "--pbap-fetch" in sys.argv:
        idx = sys.argv.index("--pbap-fetch")
        if idx + 1 < len(sys.argv):
            result = fetch_pbap_sync(sys.argv[idx + 1])
            print(json.dumps(result, ensure_ascii=False))
            return 0
    minimized = "--minimized" in sys.argv or "--tray" in sys.argv
    return BTPhoneApp(start_minimized=minimized).run()


if __name__ == "__main__":
    sys.exit(main())
