[README.md](https://github.com/user-attachments/files/37000364/README.md)
# Ceibo Store

Tienda gráfica para Linux que reúne en una sola búsqueda los repositorios de tu distro, Flatpak y otros orígenes.
No tiene repositorios propios: por detrás ejecuta los gestores que ya existen y muestra su progreso.

## Probar e instalar

```sh
./ceibo-store     # abrir sin instalar (la versión portátil ya trae todo; si no, necesita PySide6 y pyte)
./install.sh      # instalar para tu usuario, sin root
./uninstall.sh    # quitarla del menú; indica qué carpeta borrar
```

Requiere Python 3.10 o posterior. Si falta Qt, `install.sh` lo descarga.
`tools/package.py` crea en `dist/` las versiones para otros PC, con Python y Qt incluidos: una carpeta con su `.tar.gz`
y una AppImage. Las versiones anteriores se conservan.

La AppImage se abre con doble clic después de darle permiso de ejecución. Si el sistema no tiene FUSE:
`./CeiboStore-VERSIÓN-x86_64.AppImage --appimage-extract-and-run`.

## Apariencia

Dos estilos (Clásico y Compacto) y cuatro modos: Claro, Oscuro, OLED (negro puro) y Catppuccin, que al elegirlo muestra
sus variantes (Latte, Frappé, Macchiato, Mocha) y sus 14 colores. Los colores están en `qml/Theme.qml` y `qml/Palettes.js`.

## Idioma

Español, inglés, portugués, francés, alemán, italiano, polaco, sueco, noruego, finés, ruso, japonés, chino
simplificado, coreano, hindi y árabe (de derecha a izquierda). Códigos: `es en pt fr de it pl sv nb fi ru ja zh ko hi ar` (también vale `es_AR.UTF-8`).

En Ajustes viene puesto «Idioma del sistema», que se decide así:

1. La distro: variable `CEIBO_LANG` o, si no existe, el archivo `/etc/ceibo-store/language`.
2. El escritorio: KDE Plasma o GNOME.
3. Si no hay ninguno, la primera vez se pregunta con una lista de idiomas.

Si la persona elige un idioma a mano, ese manda y lo que cambie el sistema se ignora.

### Para quien arma una distro

```sh
echo es | sudo tee /etc/ceibo-store/language     # recomendado: con la app abierta, cambia en unos 3 segundos
CEIBO_LANG=es                                    # en /etc/environment: cambia al volver a iniciar sesión
```

Usa uno solo: si están los dos, manda la variable. Para volver a KDE/GNOME, borra el archivo.

### Agregar un idioma

Crea `ceibo/i18n/CÓDIGO.json` con las mismas claves que los demás, súmalo a `LANGUAGES` en `ceibo/core/i18n.py` y agrega
su bandera en `tools/flags.py`. `tests/test_i18n.py` avisa si falta algún texto.

## Orígenes

| Tipo | Gestores | Al empezar |
|---|---|---|
| Tu distro | pacman, apt, dnf, zypper, xbps, eopkg, emerge, apk | Activado el tuyo |
| Universales | Flatpak | Activado |
| Universales | Snap | Desactivado |
| Comunidad | AUR, Copr, RPM Fusion | Desactivados, con un aviso breve |
| Otras distros | Estratos de Bedrock Linux | Desactivados, con aviso |

Si falta un gestor o una herramienta, se instala al elegir algo que lo necesite, nunca antes.

## Dónde deja las cosas

- AppImage: `~/Applications`
- Programas comprimidos y compilados: `~/.local/opt/ceibo/NOMBRE`, con enlaces en `~/.local/bin`
- Lanzadores: `~/.local/share/applications/ceibo-*.desktop`
- Registro para desinstalar: `~/.local/share/ceibo-store/registry.json`

## Código

- `ceibo/backends/`: un gestor por clase; cada uno solo devuelve comandos
- `ceibo/installers/`: AppImage, archivos, código fuente y scripts web
- `ceibo/core/`: catálogo, cola de trabajos con terminal, ajustes
- `qml/`: interfaz. `Theme.qml` define los dos estilos

Para agregar un gestor: crea una clase en `backends/native.py` y súmala a `NATIVE`.

## Pruebas

Nada de esto toca el sistema: usan un HOME falso y distros aisladas dentro de `.sandbox/`.

```sh
.venv/bin/python tests/test_jobs.py          # también test_installers.py, test_catalog.py, test_filters.py y test_i18n.py
.venv/bin/python tests/e2e.py local          # también flatpak, origins, ui, language y stress
python3 tools/sandbox.py get debian
python3 tools/sandbox.py run debian -- python3 /ceibo/tools/check_backend.py
```

## Logo

`data/ceibo-store.png` es provisional: una foto encontrada en Internet, sin licencia comprobada. Hay que reemplazarla
antes de publicar la app; basta con guardar otra imagen cuadrada de 256×256 con el mismo nombre.
El dibujo anterior, hecho para este proyecto, está en `tools/logo-anterior.svg`.

## Licencia

Ceibo Store es software libre con licencia GNU GPL versión 3 (`LICENSE`).
No cubre el logo provisional ni los componentes de terceros, que conservan su licencia (`tools/licencias/LEEME.txt`).
