# Pruebas de Brain

## Suite local

Desde un entorno virtual con Python 3.11, instala las dependencias fijadas de transporte y ejecuta la suite desde la raíz. Los casos usan bibliotecas y tokens de prueba.

```sh
python -m pip install --require-hashes -r requirements-transport.txt
python -m unittest discover -s tests
```

| Suite | Comprueba |
| --- | --- |
| [MCP](../tests/test_mcp.py) | Inicio del protocolo, catálogo de herramientas de lectura, reglas de host y origen, aislamiento, citas y revocación. |
| [Biblioteca y permisos](../tests/test_store.py) | Creación de bibliotecas, conservación de pasajes UTF-8, vencimiento, importación y selección de evidencia. |
| [Paquete](../tests/test_package.py) | Coherencia de manifiestos, skills, ruta del icono y enlace local de Docker Compose. |

## Comprobación de uso

Ejecuta el [tutorial de la política](tutorial.md) con una biblioteca de prueba. Antes de compartir una biblioteca real, confirma que el token puede leer el pasaje esperado. Después de revocarlo, comprueba que una nueva consulta pide autorización.

Las pruebas de búsqueda semántica usan un adaptador controlado para comprobar que Brain devuelve pasajes válidos de la biblioteca. El arranque de Cognee se comprobó en Docker. Una consulta semántica con un proveedor real y el acceso por Tailscale entre dos equipos requieren su propia comprobación.
