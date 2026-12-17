# Informe técnico — StreamFlix

> Borrador de informe para completar con los datos académicos, enlace GitHub y capturas reales antes de convertirlo al formato PDF institucional de la ESPE. No se han inventado credenciales, resultados de ejecución ni evidencias.

## Portada y repositorio

- Institución/carrera/asignatura: completar según formato ESPE.
- Estudiante: completar.
- Docente: completar.
- Fecha: 17 de diciembre de 2026.
- Repositorio público: pegar aquí el enlace cuando el autor lo publique.

## 1. Introducción y objetivo

StreamFlix implementa una plataforma web para consultar y administrar películas, series y temporadas de NetflixDB. Integra operaciones CRUD, persistencia relacional, control de acceso mediante Auth0/JWT, transacciones, manejo centralizado de errores y logs estructurados destinados a Grafana/Loki.

## 2. Tecnologías y arquitectura

Se seleccionaron Python 3.12, FastAPI, SQLAlchemy 2, PostgreSQL 16, Auth0 (OAuth 2.0/OIDC), Grafana 11 y Loki 3. La interfaz HTML/CSS/JavaScript consume la API REST. Docker Compose levanta los servicios y Promtail reenvía logs de contenedores a Loki.

La separación de responsabilidades aparece en `app/main.py` (rutas HTTP), `app/services.py` (consultas, reglas CRUD y transacción), `app/auth.py` (validación JWT y permisos) y `app/observability.py` (eventos y middleware). Los detalles para reproducir se encuentran en `README.md`.

## 3. Base de datos

El servicio PostgreSQL está preparado para recibir `netflixdb-postgres.sql`. Se conservan movie, tv_show, season y view_summary, así como las claves foráneas existentes. No se alteró el esquema, por lo que no se requiere migración adicional. La importación es una operación inicial que crea el esquema e inserta el catálogo.

La eliminación usa la conducta restrictiva implícita de las FK: si temporadas o estadísticas referencian un registro, PostgreSQL rechaza el borrado y la API responde 409. Esto preserva integridad referencial.

## 4. Implementación funcional

La pantalla principal ofrece búsqueda por título, catálogo de películas y series, detalles con temporadas asociadas, sección de popularidad calculada desde view_summary y panel CRUD de películas, series y temporadas. Las rutas de API admiten registrar, consultar, editar y eliminar. La UI refleja cada operación tras guardarla.

**Evidencias pendientes de captura real:** catálogo y búsqueda; detalle de serie con temporadas; creación/edición/borrado de cada entidad; consulta de estadísticas. Capturar luego de ejecutar la aplicación con la base importada.

## 5. Seguridad y autenticación

El navegador usa Auth0 SPA SDK, que realiza Authorization Code con PKCE y OIDC. Auth0 autentica a través de una conexión social habilitada por el propietario del tenant. El backend valida los access tokens con JWKS (firma RS256, issuer y audience), revisa expiración a través de la biblioteca JWT y exige `catalog:read` para consultas y `catalog:write` para mutaciones.

Configurar RBAC en Auth0, habilitar permisos en access tokens y asignar `catalog:read` a lectores; para administradores asignar además `catalog:write`. Sin credencial se responde 401, con token inválido/caducado 401 y con permiso insuficiente 403. `DEV_AUTH=true` ofrece un modo local de demostración y no debe habilitarse en producción.

**Evidencias pendientes:** login con proveedor social; consulta autorizada; request sin bearer; token alterado/caducado; lector intentando mutar y recibiendo 403. Usar Postman o DevTools sin mostrar tokens en el informe.

## 6. SOLID y patrones

- **SRP:** las rutas HTTP están separadas de la lógica de persistencia y de autenticación, por lo que cada módulo tiene una responsabilidad principal.
- **DIP:** los handlers dependen de dependencias de autorización y servicios de dominio, en vez de implementar validación JWT o SQL en cada ruta.
- **Proxy:** `require(permission)` actúa como guardia ante las operaciones protegidas; exige el permiso antes de entregar control al handler.
- **Observer:** middleware emite eventos de inicio y fin de cada solicitud; la salida JSON se recoge por Promtail y se consulta en Loki/Grafana.

## 7. Transacciones ACID y excepciones

`POST /api/shows-with-season` inserta la serie y su primera temporada dentro de `SessionLocal.begin()`. El contexto confirma ambas escrituras si todas finalizan y ejecuta rollback en una excepción. PostgreSQL preserva atomicidad y consistencia mediante la FK; el aislamiento y durabilidad dependen de la transacción del motor.

Los errores comunes usan 400 (validación), 401 (autenticación), 403 (autorización), 404 (ausencia), 409 (integridad/conflicto), 500 (fallo interno) y 503 (base no disponible/no importada). No se devuelven credenciales ni cadenas de conexión.

**Evidencias pendientes:** llamada exitosa al endpoint transaccional, consulta de ambas filas; llamada con serie duplicada para provocar conflicto y comprobar rollback; comprobación SQL de que no quedó la serie parcial.

## 8. Observabilidad

La aplicación emite una línea JSON por evento con timestamp, nivel, servicio, operación, request_id y, en finalización HTTP, resultado, código y duración. Registra autenticación aceptada/rechazada, autorización denegada, CRUD, conflictos y fallos de transacción. Grafana se provisiona con datasource Loki; Promtail recoge los logs de Docker.

**Evidencias pendientes:** Grafana Explore con `{job="app"}`, búsqueda por `request_id`, operación CRUD y error/denegación correlacionados. Las capturas deben proceder de la ejecución del proyecto.

## 9. Pruebas y resultados

Completar esta tabla después de ejecutar el proyecto y guardar evidencia verificable:

| Caso | Resultado esperado | Resultado observado |
|---|---|---|
| CRUD película, serie y temporada | Persistencia y reflejo en UI | Pendiente de ejecución |
| Lector consulta / lector modifica | 200 / 403 | Pendiente de ejecución |
| Sin token y token inválido | 401 | Pendiente de ejecución |
| Serie y temporada en transacción | Commit conjunto | Pendiente de ejecución |
| Conflicto en transacción | Rollback completo | Pendiente de ejecución |
| Logs de solicitud en Loki | Consulta por operación/request ID | Pendiente de ejecución |

## 10. Conclusiones

La solución implementa los componentes técnicos solicitados y ofrece una ruta reproducible basada en contenedores. La demostración final requiere configurar el tenant de Auth0, importar el dump, ejecutar los casos descritos, capturar evidencias reales y completar los datos académicos y la URL del repositorio.
