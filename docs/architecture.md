# Arquitectura de Brain

El **plugin Brain** se instala en **Codex** y aporta los skills de configuración y consulta. Codex usa esos skills para conectarse al **servidor Brain**, que se ejecuta en Docker y guarda las bibliotecas. MCP es el protocolo que Codex usa para buscar pasajes y volver a leerlos antes de citarlos.

| Si quieres… | ¿Dónde corre Codex con el plugin? | ¿Dónde corre Docker? | ¿Cómo se conecta? |
| --- | --- | --- | --- |
| Consultar tus fuentes en el mismo equipo | En tu equipo | En tu equipo | HTTP local en `127.0.0.1` |
| Consultar desde otro equipo o compartir tu biblioteca | En el equipo de quien consulta | En el VPS o equipo del dueño | HTTPS sobre una red privada, con un token de lectura |
| Consultar el conocimiento de un proyecto desde Whiteboard | En AI Assistant, dentro de Whiteboard | El Docker `vps-brain` de Whiteboard atiende a su backend | Whiteboard usa su integración interna de Brain |

## 1. Brain local en el mismo equipo

![En el mismo equipo, Codex con el plugin consulta al servidor Brain por loopback. El dueño importa las fuentes desde la consola.](assets/brain-local.png)

1. El dueño arranca el servicio `brain` con [Docker Compose](../compose.yaml). El puerto publicado del host escucha en `127.0.0.1`.
2. En ese mismo equipo, configura el plugin y la conexión de Codex con `http://127.0.0.1:8765/mcp` y un token para su biblioteca.
3. Codex consulta el servidor y recibe títulos y pasajes. Los archivos, el índice y los permisos persisten en el volumen `brain-data`.

Si el equipo está apagado, deja de responder a consultas. Para acceder desde otro equipo, usa el recorrido por HTTPS descrito abajo.

## 2. Servidor del plugin en un VPS con Docker

![El plugin está en el equipo que consulta. El HTTPS privado termina en el VPS y reenvía al servidor MCP dentro de Docker. El servidor lee el volumen y el dueño administra fuentes y permisos.](assets/brain-vps.png)

| Parte | Qué hace |
| --- | --- |
| **Equipo de quien consulta** | Puede ser el dueño o un invitado. Ejecuta Codex con el [plugin Brain](../plugins/codex-plugin-brain/plugin.json). Usa la URL privada del MCP y el token de su biblioteca. |
| **Entrada HTTPS del VPS** | Una red autenticada, como Tailscale Serve, permite llegar al MCP sin abrir el puerto del contenedor a Internet. La entrada reenvía `/mcp` al puerto local del VPS. Añade a `BRAIN_ALLOWED_HOSTS` el nombre exacto con el que se conecta Codex. |
| **Contenedor `brain`** | [Compose](../compose.yaml) publica el puerto `8765` en loopback del **VPS**. El [servidor Python](../brain/server.py) comprueba host, origen y token. Corre con un [usuario sin privilegios](../Dockerfile) y un sistema de archivos raíz de solo lectura. |
| **Volumen `brain-data`** | Se monta en `/data`. `library.sqlite3` conserva documentos, pasajes e índice de texto. `tokens.sqlite3` guarda el resumen criptográfico y la vigencia de cada permiso. Si Cognee está habilitado, los datos de su índice también residen bajo `/data`. |
| **Consola del dueño** | Desde el VPS ejecuta `docker compose exec brain python -m brain.admin` para importar fuentes, emitir un token por invitado o revocarlo. El invitado consulta su biblioteca y puede leer sus citas. |

La búsqueda por texto funciona al iniciar. Con [Cognee activado](setup.md#activar-cognee) e índice vigente, Brain intenta recuperación semántica, valida los candidatos contra SQLite y devuelve el pasaje original. Si el índice está deshabilitado, pendiente o no disponible, usa búsqueda por texto. Revisa el alcance de datos que recibe cualquier proveedor externo de modelos que configures. [Controles de seguridad](../SECURITY.md)

## 3. De dónde sale el conocimiento

| Origen | Cómo llega a una respuesta |
| --- | --- |
| Archivo Markdown, texto o HTML | El dueño lo importa en una biblioteca concreta. Brain guarda el texto y lo divide en pasajes que Codex puede recuperar con una cita. |
| Página web o repositorio público de GitHub | El dueño importa la URL por HTTPS. La URL raíz de un repositorio de GitHub importa el README. Las consultas posteriores buscan en la copia guardada. |
| Biblioteca alojada por otra persona | El dueño comparte su URL privada y concede un token individual. Configura otra conexión con nombre propio en Codex y selecciona esa biblioteca al preguntar. Cada conexión queda acotada al alcance de su token. |
| Fuentes de un proyecto de Whiteboard | En AI Assistant se consultan mediante Brain de Whiteboard. Si quieres consultarlas desde este plugin en Codex, exporta el Markdown e impórtalo en una biblioteca del servidor MCP. |

`brain_library` indica qué biblioteca está conectada. `brain_search` recupera evidencia de esa biblioteca. `brain_read` vuelve a abrir el pasaje con el mismo permiso. Las referencias identifican el documento y el intervalo exacto del texto en UTF-8. [Tutorial de consulta con citas](tutorial.md)

## 4. Qué hace el Docker vps-brain de Whiteboard

Cuando ves el contenedor **`vps-brain` de Whiteboard**, estás viendo el indexador que usa **Whiteboard**. Whiteboard registra las fuentes y conserva los originales y sus revisiones por proyecto. Su backend envía el Markdown al contenedor y usa su API interna para indexar, buscar y construir el grafo. Cognee y las representaciones vectoriales operan del lado de ese contenedor.

El servidor Docker de este repositorio expone **`/mcp`** a Codex y guarda sus propias bibliotecas en **`brain-data`**. La API interna de `vps-brain` atiende a Whiteboard. Para reutilizar las mismas fuentes con el plugin, exporta e importa el Markdown. Si un propietario ya ejecuta Docker en un VPS, puede alojar ahí el servicio MCP de este repositorio como un servicio separado, con su propio volumen y su puerto local.

El icono del plugin procede de Vector Foundry. La portada del README es una ilustración. [Archivo original del icono](https://github.com/jgangini/codex-plugin-vector-foundry/blob/4771d136fed56335bc3b2d16aae708c0bd41c8a0/plugins/codex-plugin-vector-foundry/assets/icon.png) · [Licencia del icono](../plugins/codex-plugin-brain/assets/VECTOR-FOUNDRY-LICENSE.txt)
