# BT Phone

[🇺🇸 English](README.md) | [🇧🇷 Português (BR)](README.pt-BR.md) | [🇪🇸 Español](README.es.md)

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
- **Código em arquivo único:** Todo o aplicativo está em um único arquivo Python ([`bt_phone.py`](bt_phone.py)), sem etapa de build e com tudo em um lugar só, o que facilita ler e modificar o código. Não há código ofuscado nem telemetria. As únicas requisições de rede são consultar as Releases do GitHub (`api.github.com/repos/RixusDev/bt-phone/releases/latest`) e baixar a atualização quando você clicar em **Atualizar**.
- **Privacidade por padrão:** Contatos e histórico de chamadas são lidos direto do celular via Bluetooth PBAP, mantidos **apenas em memória RAM** e limpos automaticamente assim que o celular desconecta. Apenas preferências opcionais do app (toque, volume, idioma, aba KDE Connect) são salvas em `~/.config/bt-phone/settings.json` quando alteradas, e podem ser apagadas em 1 clique em **Configurações (`⚙`)**.
- **Fornecido "como está":** Distribuído sob a [Licença MIT](LICENSE), sem garantias. Testado principalmente no **CachyOS / KDE Plasma (Wayland)** com **PipeWire 1.6** e Android (Samsung). Sugestões, relatos de bugs e contribuições são muito bem-vindos.

---

## Recursos

- **Sempre ativo na bandeja + Não perturbe:** roda discretamente na bandeja (suporta `--minimized`, autostart em **Configurações `⚙`** e modo **Não perturbe** no menu da bandeja para pausar popup e toque durante reuniões ou jogos).
- **Popup flutuante + notificações interativas do KDE:** mostra nome/número do contato, botões **Atender / Recusar** tanto no popup quanto direto na notificação nativa do desktop, cronômetro, **Mudo**, teclado **DTMF**, notificação persistente de chamada perdida com botão **Retornar ligação** e contador em RAM na aba **Recentes**.
- **Bateria no topo, seletor de celular e reconexão automática:** exibe a bateria do celular via Bluetooth (`org.bluez.Battery1`) quando disponível, permite alternar entre vários celulares conectados e se recupera automaticamente de quedas do Bluetooth ou suspensão do PC (com botão **Reconectar**).
- **Roteamento inteligente de áudio (`RejectSCO`):**
  - Atendeu no **celular** → o áudio permanece no celular.
  - Atendeu ou ligou pelo **PC** → o áudio vai automaticamente para o PC.
  - Botão dinâmico durante a chamada para alternar **PC ↔ Celular** a qualquer momento.
- **Discador completo** com teclado numérico, suporte a teclado físico, limpeza automática ao colar números formatados (ex.: `(11) 99999-1234`) e **Enter** para ligar.
- **Integração opcional com KDE Connect:** ativada automaticamente se o KDE Connect estiver rodando (e pode ser ligada/desligada em **Configurações (`⚙`)** ou pela bandeja). Mostra a bateria do celular e atalhos rápidos para **SMS** (`kdeconnect-sms`), **Tocar celular**, **Enviar Ping**, **Enviar vários arquivos** e **Enviar texto/links** da área de transferência.
- **Atalhos globais Wayland opcionais:** desligados por padrão (`Ctrl+Alt+A` / `Ctrl+Alt+R`), via portal XDG `GlobalShortcuts` quando suportado pelo compositor.
- **Contatos e Recentes 100% em memória:** busca contatos e últimas 50 chamadas direto do celular via Bluetooth PBAP e limpa tudo automaticamente ao desconectar.
- **Atualizador integrado ao GitHub:** verifica novas releases usando cache `ETag` (pode ser desativado em **Configurações `⚙`** para uso 100% offline), escolhe o AppImage pela arquitetura do PC, mostra o botão **Novidades** com o changelog, checa permissão de escrita antes de baixar, valida o **checksum SHA-256** (ou sintaxe Python no modo código-fonte) e pede confirmação antes de reiniciar em chamada ativa.
- **Interface em 3 idiomas (Português, Inglês e Espanhol):** detecta automaticamente o idioma do sistema (`pt_*` → Português, `es_*` → Espanhol, demais idiomas → Inglês), com opção de trocar ao vivo pelo menu da bandeja (ou `--lang=pt`, `--lang=en`, `--lang=es`).
- **Ajuda, Atalhos e Diagnóstico integrados (botão `?`):** traz uma aba dedicada de **Atalhos** e testa automaticamente PipeWire Telephony, adaptador Bluetooth/HFP, celular conectado, BlueZ OBEX, permissão de Contatos (PBAP), controles de áudio (`wpctl`/`pactl`), KDE Connect opcional e portal `GlobalShortcuts`, com botão **Copiar diagnóstico** (anônimo, sem dados pessoais) para relatos de bugs.
- **Configurações (botão `⚙`) e Toque no PC opcional:** ative ou desative o toque no PC ao receber ligações (4 toques embutidos + escolha de arquivo `.wav`/`.ogg`/`.mp3`/`.flac` próprio, controle de volume e botão testar), ligue/desligue KDE Connect, autostart, busca automática de atualizações e atalhos Wayland, e gerencie dados com botões separados para **Limpar temporários**, **Restaurar padrões** ou **Desinstalar e apagar tudo (inclui o AppImage)**.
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

  # Debian 13 (Trixie) / Raspberry Pi OS (ARM64) — rodar direto pelo código-fonte
  sudo apt install python3-pyqt6 python3-dbus bluez pipewire wireplumber
  python3 bt_phone.py
  ```
  > **Nota para Debian / Raspberry Pi:** É necessário **PipeWire 1.4+** (como no Debian 13 Trixie ou superior) para o serviço nativo `org.pipewire.Telephony`. Como o AppImage atual é `x86_64`, no Raspberry Pi (ARM64) basta rodar direto com `python3 bt_phone.py`.

## Compatibilidade verificada

| Distro / Ambiente | Arquitetura | Celular | Headset / Áudio | Resultado |
| :--- | :--- | :--- | :--- | :--- |
| CachyOS / KDE Plasma 6 (Wayland) | x86_64 | Samsung Galaxy S23 FE (Android) | Microfone + áudio do PC | ✅ Verificado (ligações, áudio PC ↔ celular, contatos, recentes, KDE Connect) |

*Testou em outra distro, ambiente gráfico, iPhone ou Raspberry Pi? Abra uma issue ou PR para entrarmos seu relato na tabela!*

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

### Iniciar automaticamente com o PC

Abra **Configurações (`⚙`)** e marque **Iniciar minimizado na bandeja ao ligar o PC** (cria automaticamente `~/.config/autostart/bt-phone.desktop` com `--minimized`). Se preferir, também pode adicionar manualmente em **Configurações do Sistema → Inicialização automática**.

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

Abra **Configurações (`⚙`)** e clique em **Desinstalar e apagar tudo (inclui o AppImage)** — ele encerra o BT Phone com segurança e remove arquivos temporários, `~/.config/bt-phone/`, atalhos do menu/autostart, ícone e o próprio arquivo `.AppImage`. Você também pode apenas limpar temporários ou restaurar os padrões separadamente sem desinstalar.

## Como gerar o AppImage

```bash
chmod +x build-appimage.sh
./build-appimage.sh
```

## Licença

[MIT](LICENSE)
