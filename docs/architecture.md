# Arquitectura de Brain

Brain tiene dos entradas. El dueño importa fuentes y administra el acceso desde una consola en el host que ejecuta Docker. Codex consulta la biblioteca mediante MCP, el protocolo que le permite invocar las herramientas de Brain. Un token vincula todas las consultas a una biblioteca.

![Codex consulta el MCP de Brain con un token. El dueño administra fuentes y accesos por consola. La biblioteca usa SQLite y puede consultar Cognee.](assets/brain-arquitectura.png)

El camino superior muestra la lectura. La consola del dueño escribe los documentos y permisos en el servicio alojado localmente. Cognee participa cuando la biblioteca tiene un índice vigente y la recuperación semántica está habilitada.

| Componente | Responsabilidad |
| --- | --- |
| [Plugin de Codex](../plugins/codex-plugin-brain/plugin.json) | Incluye los skills de configuración y consulta. Codex usa una conexión MCP configurada con la URL privada y el nombre de la variable de entorno del token. |
| [Servicio MCP](../brain/server.py) | Recibe peticiones en `/mcp`, comprueba origen, host y token y aplica el permiso al consultar y al leer una cita. |
| [Consola del dueño](../brain/admin.py) | Crea bibliotecas, importa o retira fuentes y administra tokens desde el host. |
| [Biblioteca](../brain/store.py) y [permisos](../brain/auth.py) | SQLite conserva fuentes, fragmentos, referencias y el registro de permisos. Brain guarda el resumen criptográfico de cada token. |
| [Cognee](../brain/store.py) | Ordena candidatos cuando su índice está listo. Brain filtra los candidatos y obtiene los pasajes originales de la biblioteca autorizada. |

`brain_library` identifica la biblioteca de la conexión. `brain_search` devuelve el título, el fragmento, la referencia y la URL cuando existe. `brain_read` verifica el pasaje exacto con el mismo alcance. Las citas conservan el desplazamiento y la longitud en bytes UTF-8. El resultado de la búsqueda indica `cognee` o `lexical` y el estado del índice.

Docker Compose enlaza el puerto con la interfaz local del host y conserva los datos en el volumen `brain-data`. Para acceso entre equipos, el dueño configura una red privada autenticada y HTTPS. Si activa Cognee con un proveedor externo, la indexación puede enviarle contenido de la biblioteca. Consulta la [configuración](setup.md) y los [límites de seguridad](../SECURITY.md).

El icono del plugin se reutiliza de Vector Foundry sin modificaciones. La portada del README es una ilustración. [Archivo original del icono](https://github.com/jgangini/codex-plugin-vector-foundry/blob/4771d136fed56335bc3b2d16aae708c0bd41c8a0/plugins/codex-plugin-vector-foundry/assets/icon.png) · [Licencia del icono](../plugins/codex-plugin-brain/assets/VECTOR-FOUNDRY-LICENSE.txt)
