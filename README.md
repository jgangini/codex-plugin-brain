<p align="center">
  <img src="docs/assets/brain-portada.png" alt="Una lámpara ilumina un pasaje resaltado sobre una pila de libros" width="224">
</p>

<h3 align="center">Brain</h3>

<p align="center">Consulta bibliotecas privadas desde Codex y cita el pasaje exacto de cada fuente.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/Licencia-MIT-165D63?style=flat-square" alt="Licencia MIT"></a>
  <a href="https://github.com/jgangini/codex-plugin-brain/releases/tag/v0.1.2"><img src="https://img.shields.io/badge/Brain-v0.1.2-165D63?style=flat-square" alt="Versión 0.1.2"></a>
</p>

<p align="center"><strong>Tecnologías</strong></p>

<p align="center">
  <a href="docs/architecture.md"><img src="https://img.shields.io/badge/Protocolo-MCP-165D63?style=flat-square" alt="Protocolo MCP"></a>
  <a href="docs/setup.md"><img src="https://img.shields.io/badge/Servidor-Docker_Compose-165D63?style=flat-square" alt="Servidor con Docker Compose"></a>
  <a href="docs/setup.md#activar-cognee"><img src="https://img.shields.io/badge/Búsqueda_opcional-Cognee-165D63?style=flat-square" alt="Búsqueda opcional con Cognee"></a>
</p>

<p align="center">
  <a href="#inicio-rápido">Inicio rápido</a> ·
  <a href="docs/architecture.md">Arquitectura</a> ·
  <a href="docs/testing.md">Pruebas</a> ·
  <a href="docs/tutorial.md">Tutorial</a>
</p>

## Inicio rápido

**Si ya te compartieron una biblioteca**, necesitas Codex local, acceso a la red de la biblioteca, la URL de Brain terminada en `/mcp` y tu token de lectura. Docker solo se usa donde se aloja la biblioteca. Instala el plugin desde tu terminal.

```sh
codex plugin marketplace add https://github.com/jgangini/codex-plugin-brain.git --ref v0.1.2
codex plugin add codex-plugin-brain@brain
```

Abre el skill **setup-brain** o sigue la [guía de conexión](docs/setup.md#conectar-una-biblioteca-compartida). En un chat de Codex local, pide «Consulta Brain y cita el pasaje que respalda la respuesta». El resultado esperado es una respuesta con el nombre de la fuente y una referencia al pasaje leído.

**Si quieres alojar tu biblioteca**, usa [Docker Compose en tu equipo o VPS](docs/setup.md#alojar-tu-biblioteca). Puedes importar Markdown, texto, HTML y páginas públicas por HTTPS. Brain usa búsqueda por texto desde el inicio y admite recuperación semántica con Cognee cuando configuras un proveedor e indexas la biblioteca.

## Setup

[Conecta una biblioteca](docs/setup.md#conectar-una-biblioteca-compartida), [aloja tu instancia](docs/setup.md#alojar-tu-biblioteca) o [comparte acceso por una red privada](docs/setup.md#compartir-y-revocar-acceso).

En Whiteboard, la ficha del plugin aparece en **AI Assistant → Plugins → Brain**. El servicio independiente usa las bibliotecas que creaste en su propio volumen. Para compartir fuentes de un proyecto de Whiteboard, exporta su Markdown e impórtalo en Brain.

## Documentación

- [Conexión, alojamiento y uso compartido](docs/setup.md). Configura el acceso privado y emite o revoca tokens.
- [Tutorial de consultas con citas](docs/tutorial.md). Recupera un pasaje de una política de ejemplo y verifica su origen.
- [Arquitectura](docs/architecture.md). Sigue una consulta desde Codex hasta el pasaje original.
- [Pruebas](docs/testing.md). Ejecuta las comprobaciones del servidor y del paquete.
- [Seguridad](SECURITY.md). Consulta los límites de acceso y el canal para reportar problemas.
