# Consultar y citar una política interna

En este ejercicio, Codex busca un plazo dentro de una biblioteca de prueba y cita la línea que lo establece. Necesitas el [plugin instalado](../README.md#inicio-rápido) y una [conexión local a Brain](setup.md#conectar-una-biblioteca-compartida). Si otra persona aloja Brain, pídele que prepare el documento de ejemplo y te conceda lectura a su biblioteca de prueba.

## Preparar el ejemplo

Si administras la instancia, crea una biblioteca llamada `Políticas de prueba` con `brain.admin create` y guarda el ID. Usa un archivo UTF-8 `accesos.md` con este contenido.

```markdown
# Política de accesos de prueba

Todo acceso de proveedor se revisa cada 45 dias.
```

Impórtalo desde la terminal del host. Sustituye `LIBRARY_ID` por el ID que devolvió el comando de creación.

```bash
docker compose exec -T brain python -m brain.admin add LIBRARY_ID "Política de accesos" --stdin < accesos.md
```

Si usas PowerShell, sigue la [alternativa para importar un archivo local](setup.md#alojar-tu-biblioteca).

Emite un token para esta biblioteca y conéctalo en Codex siguiendo la [guía de configuración](setup.md). Quien solo consulta puede empezar en el siguiente paso.

## Hacer y comprobar la consulta

1. Abre un chat de Codex local con la conexión a `Políticas de prueba`.
2. Pregunta «Consulta Brain. ¿Cada cuántos días se revisa el acceso de proveedor? Cita el pasaje exacto de la política».
3. Comprueba que la respuesta indique **cada 45 días**, que la cita identifique **Política de accesos** y que el texto citado contenga el plazo. Si Codex dice que la consulta no devolvió evidencia, confirma primero el nombre de la biblioteca y que `sources` liste el documento.

Codex usa `brain_search` para recuperar coincidencias y `brain_read` para confirmar el pasaje. El servicio resuelve ambas solicitudes con el permiso de la conexión. Una fuente importada desde un archivo tiene referencia de pasaje, aunque carezca de URL pública. La [arquitectura](architecture.md) describe la ruta completa.
