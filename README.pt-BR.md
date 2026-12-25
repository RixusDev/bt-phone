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
- **Fácil de auditar:** Todo o aplicativo está em um único arquivo Python legível ([`bt_phone.py`](bt_phone.py)). Não há código ofuscado nem telemetria. As únicas requisições de rede são consultar as Releases do GitHub (`api.github.com/repos/RixusDev/bt-phone/releases/latest`) e baixar a atualização quando você clicar em **Atualizar**.
- **Privacidade por padrão:** Contatos e histórico de chamadas são lidos direto do celular via Bluetooth PBAP, mantidos **apenas em memória RAM** e limpos automaticamente assim que o celular desconecta. Apenas preferências opcionais do app (toque, volume, idioma, aba KDE Connect) são salvas em `~/.config/bt-phone/settings.json` quando alteradas, e podem ser apagadas em 1 clique em **Configurações (`⚙`)**.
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
- **Atualizador integrado ao GitHub:** verifica automaticamente novas releases, valida o **checksum SHA-256** e permite atualizar o AppImage em 1 clique com aviso para reiniciar.
- **Interface bilíngue (Português e Inglês):** detecta automaticamente o idioma do sistema (`pt_*` → Português, demais idiomas → Inglês), com opção de trocar ao vivo pelo menu da bandeja (ou `--lang=en` / `--lang=pt`).
- **Ajuda e Diagnóstico integrados (botão `?`):** testa automaticamente PipeWire Telephony, adaptador Bluetooth/HFP, celular conectado, BlueZ OBEX, permissão de Contatos (PBAP), controles de áudio (`wpctl`/`pactl`) e o KDE Connect opcional, mostrando exatamente como resolver qualquer problema.
- **Configurações (botão `⚙`) e Toque no PC opcional:** ative ou desative o toque no PC ao receber ligações (4 toques embutidos + escolha de arquivo `.wav`/`.ogg`/`.mp3`/`.flac` próprio, controle de volume e botão testar), ligue/desligue a aba KDE Connect e apague todos os dados criados pelo app em 1 clique.
- **Integração opcional com KDE Connect:** ativada automaticamente se o KDE Connect estiver rodando (e pode ser ligada/desligada a qualquer momento em **Configurações (`⚙`)** ou pela bandeja). Mostra a bateria do celular e atalhos rápidos para **SMS** (`kdeconnect-sms`), **Tocar celular**, **Enviar arquivo** e **Ping**.
- **Leve:** ~40 MB de RAM e ~0 MB de VRAM (interface em PyQt6 `QWidget`, sem Electron/WebEngine).

## Requisitos

- Linux com **PipeWire 1.4+**, **WirePlumber 0.5+** (com `org.pipewire.Telephony` ativo) e **BlueZ** (`obexd`) — funciona de fábrica no **CachyOS**, **Arch Linux**, **EndeavourOS** e distros modernas equivalentes.
- Adaptador Bluetooth no PC.
- **Dependências Python do sistema** *(o AppImage é mantido super leve com ~1 MB por usar o Python/Qt do sistema em vez de embutir um runtime de ~100 MB)*:
  - Python 3, `PyQt6` e `dbus-python` (necessários tanto para o AppImage quanto para rodar pelo código-fonte)
  - `fuse2` (necessário apenas para executar o `.AppImage`)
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
4. Configure as permissões Bluetooth no seu celular:
   - **Android:** abra **Configurações → Bluetooth** → toque na **engrenagem** ao lado do nome do seu PC:
     - **Chamadas telefônicas:** **ATIVADO** *(obrigatório para atender e discar)*
     - **Acesso a contatos:** **ATIVADO** *(necessário para Contatos, Recentes e identificador de chamadas)*
     - **Áudio de mídia:** **DESATIVADO** *(opcional/recomendado para continuar ouvindo vídeos e músicas no celular)*
   - **iPhone (iOS):** abra **Ajustes → Bluetooth** → toque no ícone **`(i)`** ao lado do nome do seu PC:
     - **Sincronizar Contatos:** **ATIVADO** *(marque Recentes e Todos os Contatos; ligações já funcionam automaticamente via HFP padrão — testes em iOS são bem-vindos)*
5. Clique no botão **`?`** no topo do app (ou em **Ajuda e Diagnóstico** no menu da bandeja) a qualquer momento para rodar um diagnóstico ao vivo e ver como corrigir qualquer pendência.

### Iniciar automaticamente com o PC (KDE Plasma)

Em **Configurações do Sistema → Inicialização automática**, adicione o `BT-Phone-x86_64.AppImage` com o argumento `--minimized`.

## Solução de problemas (Troubleshooting)

- **Celular conectado no Bluetooth, mas o BT Phone não reconhece:**
  - Confira no celular se a opção **Chamadas telefônicas** está ativada nas configurações Bluetooth do seu PC.
  - Verifique se o serviço nativo de telefonia do PipeWire está ativo:
    ```bash
    busctl --user list | grep -i telephony
    bluetoothctl show | grep -i handsfree
    ```
  - Se `org.pipewire.Telephony` não aparecer, sua versão do PipeWire provavelmente é anterior à 1.4 ou o perfil `hfp_hf` não está habilitado no WirePlumber.
- **Contatos ou Recentes vazios / tempo esgotado:**
  - Ative **Acesso a contatos** (ou *Compartilhamento de contatos*) nas opções Bluetooth do seu PC no celular e clique em **Atualizar**.
  - Confira se o serviço OBEX do BlueZ está rodando: `busctl --user list | grep -i obex`.
- **Áudio da chamada indo para o dispositivo errado:**
  - Use o botão de alternar áudio **PC ↔ Celular** diretamente no popup da chamada.
  - Verifique se o seu microfone e fone/caixas desejados estão definidos como padrão nas configurações de áudio do sistema.

## Desinstalação

Você pode clicar em **Apagar tudo criado pelo aplicativo** dentro de **Configurações (`⚙`)** (que remove `~/.config/bt-phone/` e arquivos temporários de toque) e depois apagar o arquivo `BT-Phone-x86_64.AppImage` (além de removê-lo de **Configurações do Sistema → Inicialização automática** e do menu de aplicativos, caso tenha criado atalhos).

## Como gerar o AppImage

```bash
chmod +x build-appimage.sh
./build-appimage.sh
```

## Licença

[MIT](LICENSE)
