# Seguridad de Brain

## Límites de acceso

- El dueño administra bibliotecas, ingesta y tokens desde la consola del host. El MCP solo acepta consultas, metadatos de la biblioteca y lectura de pasajes.
- Un token aleatorio pertenece a una biblioteca. Brain conserva su digest, vencimiento y revocación en SQLite. Las consultas y citas aplican el mismo alcance.
- Compose publica el puerto en loopback. Para acceso remoto, el operador configura HTTPS y una red privada autenticada. Usa un nombre de host permitido que coincida con esa conexión.
- Las URLs de fuentes las agrega el dueño. El importador admite HTTPS público, resuelve el destino, rechaza direcciones privadas y limita la lectura. Las fuentes pasan como datos al modelo que las consulta.
- Los volúmenes persistentes contienen las fuentes e índices. Protege los accesos de Docker y las copias de seguridad. Revisa el proveedor de modelos de Cognee según la sensibilidad del contenido que vas a indexar.
- Los invitados reciben pasajes como parte de sus consultas. Revocar un token bloquea nuevas consultas y nuevas lecturas de citas.

## Verificación reproducible

Con Python 3.11 y las dependencias de transporte instaladas, ejecuta `python -m unittest discover -s tests`. Las pruebas usan datos sintéticos y comprueban aislamiento entre bibliotecas, vencimiento, revocación, citas UTF-8, validación de solicitudes e importación de fuentes. Los archivos de requisitos fijan versiones y hashes para las instalaciones Docker.

Reporta problemas de seguridad de forma privada al mantenedor. Incluye la versión y el alcance observado. Conserva los tokens, pasajes privados y credenciales fuera del reporte.
