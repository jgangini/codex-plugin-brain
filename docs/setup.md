# Configurar Brain

## Conectar una biblioteca compartida

Instala el [plugin para Codex](../README.md#inicio-rápido). Acepta la invitación a la red privada si corresponde. El dueño te indica la URL de Brain por HTTPS terminada en `/mcp` y te entrega por separado un token de lectura.

En Windows, usa PowerShell. Si aún no tienes una copia local, ejecuta `git clone https://github.com/jgangini/codex-plugin-brain.git` y `cd codex-plugin-brain`. El script te pide el token en un campo oculto y abre Codex con el token en el entorno del proceso. Repite el comando al iniciar una nueva sesión. El parámetro `-Name` permite dar un nombre distinto a cada conexión.

```powershell
.\scripts\connect-brain.ps1 -Endpoint 'https://brain.example.com/mcp' -OpenCodex
```

En macOS o Linux, usa Bash. Registra la conexión una vez y vuelve a introducir el token al abrir una sesión posterior.

```bash
read -rs -p 'Brain access token: ' BRAIN_TOKEN_BRAIN
printf '\n'
export BRAIN_TOKEN_BRAIN
codex mcp add brain --url https://brain.example.com/mcp --bearer-token-env-var BRAIN_TOKEN_BRAIN
codex
unset BRAIN_TOKEN_BRAIN
```

Si la política de variables del shell de Codex está personalizada, agrega `BRAIN_TOKEN_*` a las exclusiones existentes. Guarda el token en tu gestor de credenciales y escríbelo solo en la terminal al conectarte. Para una instancia en el mismo equipo, puedes usar `http://127.0.0.1:8765/mcp`.

## Alojar tu biblioteca

En el host que va a guardar las fuentes, instala Docker con Compose v2.24 o posterior. Desde una copia del repositorio:

```sh
docker compose up -d --build
docker compose exec brain python -m brain.admin create "Referencias"
docker compose exec brain python -m brain.admin libraries
```

Usa el ID devuelto en el lugar de `LIBRARY_ID`. El importador admite archivos Markdown, texto y HTML UTF-8 de hasta 1 MiB, y URLs públicas HTTPS. La URL raíz de un repositorio público de GitHub importa su README.

```sh
docker compose exec brain python -m brain.admin add LIBRARY_ID "MarkItDown" --url https://github.com/microsoft/markitdown
docker compose exec brain python -m brain.admin sources LIBRARY_ID
```

Para importar Markdown o texto local, usa la entrada estándar. En Bash puedes ejecutar `docker compose exec -T brain python -m brain.admin add LIBRARY_ID "Mis notas" --stdin < notas.md`. En PowerShell 7, lee el archivo con `Get-Content -Raw -Encoding utf8 .\notas.md` y pasa el texto por la tubería al mismo comando. Para extraer el texto de HTML local, usa `--file` con una ruta accesible al contenedor que conserve la extensión `.html`, o usa `--url` si la página es pública por HTTPS.

## Compartir y revocar acceso

El servicio escucha inicialmente en `127.0.0.1` en el host. Para compartir entre equipos, configura HTTPS en una red privada autenticada, como la de tu organización o Tailscale Serve. Limita el acceso al puerto HTTPS del MCP, añade su autoridad exacta a `BRAIN_ALLOWED_HOSTS` en `.env` y recrea el servicio con `docker compose up -d`.

Emite un token individual y limitado a la biblioteca desde tu terminal interactiva. Usa el ID de asignación, no el token, para revocarlo. El comando `tokens` lista los metadatos de acceso.

```sh
docker compose exec brain python -m brain.admin issue LIBRARY_ID "Invitado" --days 7
docker compose exec brain python -m brain.admin tokens --library LIBRARY_ID
docker compose exec brain python -m brain.admin revoke TOKEN_ID
```

Envía el token por un canal seguro separado de la URL. Al revocarlo se bloquean nuevas consultas y lecturas. El invitado puede conservar los fragmentos que ya recibió. Consulta los [controles de seguridad](../SECURITY.md).

## Activar Cognee

La búsqueda por texto funciona con la configuración inicial. Para habilitar recuperación semántica, define `BRAIN_COGNEE_ENABLED=1` en `.env`. Configura el proveedor y el modelo en `secrets/cognee.env`. Si tu proveedor usa `LLM_PROVIDER`, `LLM_MODEL` y `LLM_API_KEY`, guárdalos allí con permisos restringidos al operador. Los vectores se calculan con BGE Small en CPU. El proveedor configurado puede recibir texto de tus fuentes.

```sh
docker compose up -d
docker compose exec brain python -m brain.admin reindex LIBRARY_ID
```

Vuelve a indexar cuando agregues o retires fuentes. Consulta el [estado de recuperación](architecture.md) en las respuestas de búsqueda. El volumen `brain-data` persiste entre reinicios. Protege el volumen y sus copias de seguridad.
