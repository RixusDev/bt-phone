# BT Phone

[🇺🇸 English](README.md) | [🇧🇷 Português (BR)](README.pt-BR.md) | [🇪🇸 Español](README.es.md)

Una aplicación ligera para escritorio Linux que permite **contestar, rechazar y realizar llamadas telefónicas normales desde tu PC** por Bluetooth, usando el micrófono y los altavoces/auriculares de tu computadora.

Se conecta de forma nativa al servicio **PipeWire Telephony** (`org.pipewire.Telephony` / Bluetooth HFP) y a **BlueZ OBEX** (`org.bluez.obex` / Bluetooth PBAP) — sin `oFono`, sin root en el teléfono y sin instalar ninguna app adicional en Android o iOS.

---

## Capturas de pantalla

| Marcador | Contactos (en memoria) | Recientes (en memoria) |
| :---: | :---: | :---: |
| ![Marcador](screenshots/es/dialer.png) | ![Contactos](screenshots/es/contacts.png) | ![Recientes](screenshots/es/recents.png) |

**Ventana emergente de llamada entrante y activa (con cambio rápido PC ↔ Teléfono):**

![Popup de llamada](screenshots/es/call-popup.png)

---

## Transparencia y aviso sobre IA

- **Desarrollado con ayuda de IA:** Este proyecto (código, script de empaquetado y documentación — incluida esta traducción inicial al español) fue creado con asistencia de inteligencia artificial para resolver una necesidad real en Linux. Las correcciones de traducción de hablantes nativos son muy bienvenidas.
- **Fácil de auditar:** Toda la aplicación vive en un único archivo Python legible ([`bt_phone.py`](bt_phone.py)). Sin código ofuscado ni telemetría. Las únicas peticiones de red son consultar GitHub Releases (`api.github.com/repos/RixusDev/bt-phone/releases/latest`) y descargar la actualización cuando haces clic en **Actualizar**.
- **Privacidad por diseño:** Contactos e historial se leen directamente del teléfono por Bluetooth PBAP, se mantienen **solo en memoria RAM** y se borran automáticamente al desconectar. Solo tus preferencias opcionales (tono, volumen, idioma, pestaña KDE Connect) se guardan en `~/.config/bt-phone/settings.json` cuando las cambias.
- **Provisto "tal cual":** Publicado bajo la [Licencia MIT](LICENSE), sin garantías.

---

## Funciones

- **Siempre activo en la bandeja del sistema** (soporta `--minimized` y activación directa de inicio automático en **Configuración `⚙`**).
- **Popup de llamada entrante + aviso persistente de llamada perdida:** ventana siempre visible con nombre/número, **Contestar / Rechazar**, temporizador, **Silenciar**, teclado **DTMF**, notificación persistente y contador en RAM en la pestaña **Recientes**.
- **Batería en la barra superior, selector de teléfono y reconexión automática:** muestra la batería por Bluetooth (`org.bluez.Battery1`) si está disponible, permite elegir entre varios teléfonos conectados y se recupera automáticamente tras desconexiones o suspensión (con botón **Reconectar**).
- **Audio inteligente (`RejectSCO`):**
  - Contestas en el **teléfono** → el audio se queda en el teléfono.
  - Contestas o llamas desde el **PC** → el audio pasa automáticamente al PC.
  - Botón en vivo durante la llamada para cambiar **PC ↔ Teléfono** en cualquier momento.
- **Marcador práctico:** limpia automáticamente números pegados con formato (ej. `+55 (11) 99999-1234`) y permite pulsar **Enter** para llamar.
- **Pestaña KDE Connect opcional:** abrir SMS, hacer sonar el teléfono, enviar ping, enviar varios archivos a la vez y enviar texto/enlaces desde el portapapeles.
- **Atajos globales Wayland opcionales:** desactivados por defecto (`Ctrl+Alt+A` / `Ctrl+Alt+R`) mediante el portal XDG `GlobalShortcuts` cuando el compositor lo soporta.
- **Contactos y Recientes 100% en memoria:** carga contactos y últimas 50 llamadas por Bluetooth PBAP y limpia todo al desconectar.
- **Actualizador integrado con SHA-256:** busca nuevas versiones en GitHub Releases, valida el checksum **SHA-256** y actualiza en 1 clic.
- **Interfaz en 3 idiomas (Inglés, Portugués y Español):** detecta automáticamente el idioma del sistema (`pt_*` → Portugués, `es_*` → Español, resto → Inglés), con cambio en vivo desde la bandeja (o `--lang=es`, `--lang=en`, `--lang=pt`).
- **Ayuda y Diagnóstico (`?`):** prueba PipeWire Telephony, Bluetooth/HFP, teléfono conectado, BlueZ OBEX, permisos PBAP, herramientas de audio y KDE Connect, con botón **Copiar diagnóstico** (sin datos personales) para reportar problemas.
- **Configuración (`⚙`) y Tono opcional en el PC:** 4 tonos integrados + archivo propio (`.wav`/`.ogg`/`.mp3`/`.flac`), control de volumen, pestaña opcional **KDE Connect**, inicio automático y botones separados para **Limpiar temporales**, **Restaurar valores** o **Desinstalar y borrar todo**.
- **Ligero:** ~40 MB de RAM y ~0 MB de VRAM (PyQt6 `QWidget` puro).

## Requisitos

- Linux con **PipeWire 1.4+**, **WirePlumber 0.5+** (con `org.pipewire.Telephony` activo) y **BlueZ** (`obexd`).
- Adaptador Bluetooth en el PC (y micrófono/salida de audio).
- **Dependencias Python del sistema** *(el AppImage pesa ~1 MB porque usa el Python/Qt del sistema)*:
  ```bash
  # Arch / CachyOS / EndeavourOS
  sudo pacman -S python-pyqt6 python-dbus fuse2

  # Debian 13 (Trixie) / Raspberry Pi OS (ARM64) — ejecutar desde código fuente
  sudo apt install python3-pyqt6 python3-dbus bluez pipewire wireplumber
  python3 bt_phone.py
  ```
  > **Nota para Debian / Raspberry Pi:** Se requiere **PipeWire 1.4+** (como en Debian 13 Trixie o superior) para el servicio nativo `org.pipewire.Telephony`. Como el AppImage actual es `x86_64`, en Raspberry Pi (ARM64) ejecuta directamente `python3 bt_phone.py`.

## Compatibilidad verificada

| Distro / Entorno | Arquitectura | Teléfono | Auriculares / Audio | Resultado |
| :--- | :--- | :--- | :--- | :--- |
| CachyOS / KDE Plasma 6 (Wayland) | x86_64 | Samsung Galaxy S23 FE (Android) | Micrófono + audio del PC | ✅ Verificado (llamadas, audio PC ↔ teléfono, contactos, recientes, KDE Connect) |

*¿Probaste en otra distro, escritorio, iPhone o Raspberry Pi? ¡Abre un issue o PR para añadir tu reporte a la tabla!*

## Cómo usar

1. Descarga `BT-Phone-x86_64.AppImage` desde [Releases](https://github.com/RixusDev/bt-phone/releases) (o ejecuta `python3 bt_phone.py`).
2. Dale permiso de ejecución y ábrelo:
   ```bash
   chmod +x BT-Phone-x86_64.AppImage
   ./BT-Phone-x86_64.AppImage
   ```
3. Empareja tu teléfono por Bluetooth y configura los permisos:
   - **Android:** **Ajustes → Bluetooth** → engranaje junto a tu PC → **Llamadas telefónicas: ON**, **Acceso a contactos: ON**, **Audio multimedia: OFF** *(opcional)*.
   - **iPhone (iOS):** **Ajustes → Bluetooth** → **`(i)`** junto a tu PC → **Sincronizar contactos: ON**.
4. Usa **`⚙`** para activar el inicio automático o personalizar el tono, y **`?`** para ejecutar el diagnóstico en vivo.

## Desinstalación

Abre **Configuración (`⚙`)** y haz clic en **Desinstalar y borrar todo (incluye AppImage)** para cerrar el app de forma segura y eliminar archivos temporales, `~/.config/bt-phone/`, accesos directos, icono y el propio `.AppImage`. También puedes limpiar solo temporales o restaurar los valores predeterminados sin desinstalar.

## Licencia

[MIT](LICENSE)
