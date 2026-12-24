# BT Phone

[🇺🇸 English](README.md) | [🇧🇷 Português (BR)](README.pt-BR.md)

Aplicativo leve para Linux que permite **atender, recusar e fazer ligações telefônicas normais do seu celular diretamente pelo PC** via Bluetooth, usando o microfone e o áudio do computador.

Conecta-se nativamente ao serviço **PipeWire Telephony** (`org.pipewire.Telephony` / Bluetooth HFP) e ao **BlueZ OBEX** (`org.bluez.obex` / Bluetooth PBAP) — sem precisar de `oFono`, sem root no celular e sem instalar nenhum app adicional no Android.

---

## Telas do aplicativo

| Discador | Contatos (em memória) | Recentes (em memória) |
| :---: | :---: | :---: |
| ![Discador](screenshots/dialer.png) | ![Contatos](screenshots/contacts.png) | ![Recentes](screenshots/recents.png) |

**Popup de chamada recebida e ativa (com troca rápida de áudio PC ↔ Celular):**

![Popup de chamada](screenshots/call-popup.png)

---

## Transparência e Aviso sobre IA

- **Feito com auxílio de IA:** Este projeto (código, script de empacotamento e documentação) foi criado com ajuda de inteligência artificial para resolver uma necessidade real do dia a dia no Linux e está sendo compartilhado abertamente na esperança de ajudar outras pessoas.
- **Fácil de auditar:** Todo o aplicativo está em um único arquivo Python legível ([`bt_phone.py`](bt_phone.py)). Não há código ofuscado nem telemetria. O único acesso à internet é uma consulta pública às Releases do GitHub (`api.github.com/repos/RixusDev/bt-phone/releases/latest`) para avisar e permitir atualizar em 1 clique.
- **Privacidade por padrão:** Contatos e histórico de chamadas são lidos direto do celular via Bluetooth PBAP, mantidos **apenas em memória RAM** e limpos automaticamente assim que o celular desconecta. Nada é gravado no disco.
- **Fornecido "como está":** Distribuído sob a [Licença MIT](LICENSE), sem garantias. Testado principalmente no **CachyOS / KDE Plasma (Wayland)** com **PipeWire 1.6** e Android (Samsung). Sugestões, relatos de bugs e contribuições são muito bem-vindos.

---

## Recursos

- **Sempre ativo na bandeja do sistema** (suporta `--minimized` para iniciar com o PC).
- **Popup flutuante ao receber ligação** com nome/número do contato, botões **Atender / Recusar**, cronômetro, **Mudo** e teclado **DTMF**.
- **Roteamento inteligente de áudio (`RejectSCO`):**
  - Atendeu no **celular** → o áudio permanece no celular.
  - Atendeu ou ligou pelo **PC** → o áudio vai automaticamente para o PC.
  - Botão dinâmico durante a chamada para alternar **PC ↔ Celular** a qualquer momento.
- **Discador completo** com teclado numérico e suporte a teclado físico.
- **Contatos e Recentes 100% em memória:** busca contatos e últimas 50 chamadas direto do celular via Bluetooth PBAP e limpa tudo automaticamente ao desconectar.
- **Atualizador integrado ao GitHub:** verifica automaticamente novas releases e permite atualizar o AppImage em 1 clique com aviso para reiniciar.
- **Leve:** ~40 MB de RAM e ~0 MB de VRAM (interface em PyQt6 `QWidget`, sem Electron/WebEngine).

## Requisitos

- Linux com **PipeWire 1.4+**, **WirePlumber 0.5+** (com `org.pipewire.Telephony` ativo) e **BlueZ** (`obexd`) — funciona de fábrica no **CachyOS**, **Arch Linux**, **EndeavourOS** e distros modernas equivalentes.
- Adaptador Bluetooth no PC.
- Python 3 com `PyQt6` e `dbus-python`:
  ```bash
  # Arch / CachyOS
  sudo pacman -S python-pyqt6 python-dbus fuse2
  ```

## Como usar

1. Baixe o `BT-Phone-x86_64.AppImage` na aba [Releases](https://github.com/RixusDev/bt-phone/releases) (ou rode `python3 bt_phone.py` direto do código-fonte).
2. Dê permissão de execução ao AppImage:
   ```bash
   chmod +x BT-Phone-x86_64.AppImage
   ./BT-Phone-x86_64.AppImage
   ```
3. Pareie o seu celular no Bluetooth do PC.
4. No celular, abra as configurações Bluetooth do seu PC e deixe:
   - **Chamadas telefônicas:** ATIVADO
   - **Acesso a contatos:** ATIVADO *(para abas Contatos e Recentes)*
   - **Áudio de mídia:** DESATIVADO *(opcional, para continuar ouvindo vídeos e músicas no celular)*

### Iniciar automaticamente com o PC (KDE Plasma)

Em **Configurações do Sistema → Inicialização automática**, adicione o `BT-Phone-x86_64.AppImage` com o argumento `--minimized`.

## Desinstalação

Como o BT Phone roda como um AppImage portátil e não salva dados pessoais no disco, basta apagar o arquivo `BT-Phone-x86_64.AppImage` (e removê-lo de **Configurações do Sistema → Inicialização automática** e do menu de aplicativos, caso tenha criado atalhos).

## Como gerar o AppImage

```bash
chmod +x build-appimage.sh
./build-appimage.sh
```

## Licença

[MIT](LICENSE)
