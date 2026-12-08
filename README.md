# Brain para Codex

<img src="plugins/codex-plugin-brain/assets/icon.png" alt="" width="72">

Consulta bibliotecas privadas y compartidas desde Codex local. Brain devuelve pasajes exactos del documento para que Codex responda con citas. El repositorio contiene el plugin y el servicio que el dueño puede alojar en su equipo o VPS.

## Instalación

En Codex, agrega el repositorio como catálogo, instala **Brain** y abre **Set up Brain**. También puedes usar la CLI.

```sh
codex plugin marketplace add https://github.com/jgangini/codex-plugin-brain.git
codex plugin add codex-plugin-brain@brain
```

En Whiteboard, abre **AI Assistant → Plugins → Brain** para ver la ficha y sus skills. Si tu cliente no abre la guía al instalar, ejecuta el skill **setup-brain** desde Codex.

## Setup

La guía pregunta si vas a **conectar una biblioteca compartida** o **crear la tuya**. Si la alojas, también pregunta **dónde corre Brain** y **quién podrá acceder**.

### Conectar una biblioteca compartida

1. Acepta la invitación a la red privada, si corresponde. El dueño te dará la URL del MCP por HTTPS y tu token de solo lectura.
2. En Windows, ejecuta el siguiente script desde una copia de este repositorio. Te pide el token en un campo oculto, registra la conexión y abre una sesión de Codex que lo recibe en memoria. Repite ese paso al abrir una sesión posterior. Usa un nombre distinto si conectas varias bibliotecas.

```powershell
.\scripts\connect-brain.ps1 -Endpoint 'https://tu-brain.tu-red.ts.net/mcp' -OpenCodex
```

En macOS o Linux, desde Bash:

```bash
read -rs -p 'Brain access token: ' BRAIN_TOKEN_BRAIN
printf '\n'
export BRAIN_TOKEN_BRAIN
codex mcp add brain --url https://tu-brain.tu-red.ts.net/mcp --bearer-token-env-var BRAIN_TOKEN_BRAIN
codex
unset BRAIN_TOKEN_BRAIN
```

Pregunta, por ejemplo, «Consulta Brain y cita el pasaje que respalda la respuesta». Las herramientas **brain_library**, **brain_search** y **brain_read** trabajan dentro de la biblioteca concedida al token. Usa el Codex local de la máquina que tiene acceso a la URL privada. Docker se utiliza en el host dueño de la biblioteca. Si personalizas la política de variables del shell de Codex, agrega `BRAIN_TOKEN_*` a la lista de exclusiones existente.

### Crear y administrar tu biblioteca

Instala Docker con Compose v2.24 o posterior en el equipo o VPS que aloja Brain. Desde una copia de este repositorio:

```sh
docker compose up -d --build
docker compose exec brain python -m brain.admin create "Referencias"
docker compose exec brain python -m brain.admin libraries
```

Copia el ID devuelto. Agrega una URL pública HTTPS, Markdown o texto. Las URLs raíz de repositorios públicos de GitHub importan el README. Para anexos en la máquina anfitriona también puedes usar la entrada estándar. La versión inicial acepta Markdown, texto y HTML UTF-8 de hasta 1 MiB.

```sh
docker compose exec brain python -m brain.admin add LIBRARY_ID "MarkItDown" --url https://github.com/microsoft/markitdown
docker compose exec -T brain python -m brain.admin add LIBRARY_ID "Mis notas" --stdin < notas.md
docker compose exec brain python -m brain.admin sources LIBRARY_ID
```

Configuración inicial. La búsqueda léxica funciona inmediatamente. Para habilitar recuperación con [Cognee](https://docs.cognee.ai/), configura el proveedor y los modelos en el archivo local `secrets/cognee.env`, activa `BRAIN_COGNEE_ENABLED=1` en tu `.env` y recrea el servicio. En ese archivo puedes definir, por ejemplo, `LLM_PROVIDER=openai`, `LLM_MODEL=openai/<modelo>` y `LLM_API_KEY`. Restringe el archivo al usuario que opera Docker. Las representaciones vectoriales usan BGE Small en CPU. Cognee puede enviar texto al proveedor que configures. Después de importar o eliminar fuentes, reindexa la biblioteca.

```sh
docker compose up -d
docker compose exec brain python -m brain.admin reindex LIBRARY_ID
```

La búsqueda informa si sirvió resultados de Cognee o si usó el índice léxico debido al estado de la biblioteca. Los volúmenes de Docker conservan documentos, índices y permisos entre reinicios. Para compartir fuentes ya preparadas en un proyecto local de Whiteboard, descarga sus Markdown e impórtalos en la biblioteca que vas a compartir.

### Compartir por la red privada

La publicación de puertos de Compose empieza en **127.0.0.1**. Si tú eres el dueño y quieres invitar a alguien, usa la red privada autenticada de tu organización o [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve). Permite al invitado acceder solo al servicio MCP. Para usar Tailscale, ambos instalan su cliente, el dueño configura Serve para el puerto local y comparte el equipo aplicando sus reglas de acceso al puerto HTTPS. Usa la URL privada HTTPS terminada en `/mcp`. Configura el nombre DNS exacto en `BRAIN_ALLOWED_HOSTS` y recrea el servicio.

Emite el token en tu propia terminal. Compártelo por un canal seguro separado de la URL.

```sh
docker compose exec brain python -m brain.admin issue LIBRARY_ID "Invitado" --days 7
docker compose exec brain python -m brain.admin tokens --library LIBRARY_ID
docker compose exec brain python -m brain.admin revoke TOKEN_ID
```

El invitado recibe acceso de consulta a la biblioteca seleccionada. Las citas se abren con el mismo permiso. Sus respuestas de Codex pueden conservar los fragmentos que ya consultó.

## Seguridad y procedencia

[Controles y verificación](SECURITY.md). Icono de Joel Gangini reutilizado de Vector Foundry sin modificaciones. [Archivo original](https://github.com/jgangini/codex-plugin-vector-foundry/blob/4771d136fed56335bc3b2d16aae708c0bd41c8a0/plugins/codex-plugin-vector-foundry/assets/icon.png) · [Licencia MIT](plugins/codex-plugin-brain/assets/VECTOR-FOUNDRY-LICENSE.txt).
