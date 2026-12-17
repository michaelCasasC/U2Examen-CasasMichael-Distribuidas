# StreamFlix — examen práctico

Plataforma web para administrar y consultar NetflixDB. Backend FastAPI, SQLAlchemy y PostgreSQL; frontend HTML/CSS/JS servido por FastAPI; autenticación Auth0 mediante OAuth 2.0/OIDC y JWT; logs JSON consultables en Grafana/Loki.

## Ejecución

1. Copiar `.env.example` a `.env` y completar `AUTH0_DOMAIN`, `AUTH0_AUDIENCE` y `AUTH0_CLIENT_ID` de una aplicación Auth0 tipo SPA. Habilitar Google o GitHub como conexión social en Auth0. Configurar callback `http://localhost:8000/` y logout `http://localhost:8000`.
2. `docker compose up --build`
3. Importar el dump docente en PostgreSQL: `docker compose exec -T db psql -U netflix -d netflix < netflixdb-postgres.sql` (solo una vez). El dump crea las tablas y carga los datos.
4. Abrir http://localhost:8000. Grafana: http://localhost:3000 (admin/admin; cambiar en entorno real). Loki: http://localhost:3100.

Para asignar permisos en Auth0, incluir `permissions` en el access token y definir `catalog:read` para lectores y `catalog:write` para administradores. El audience debe coincidir con el API de Auth0. El cliente UI obtiene y renueva tokens con Auth0 SPA SDK y los mantiene en memoria. Para revisar la interfaz local sin Auth0, dejar vacías sus tres variables y cambiar `DEV_AUTH=true`; esta opción simula rol admin/lector y solo sirve para desarrollo.

### Token de solo lectura para Postman

Para obtener rápidamente un token M2M de Auth0 (no requiere copiar uno desde el navegador), crea en Auth0 una aplicación **Machine to Machine**, autorízala para este API y concédele solamente `catalog:read`. En la pestaña Settings copia su Client ID y Client Secret a `AUTH0_M2M_CLIENT_ID` y `AUTH0_M2M_CLIENT_SECRET` en `.env`; conserva `AUTH0_DOMAIN` y `AUTH0_AUDIENCE` de la SPA/API. No publiques `.env`. Ejecuta `docker compose run --rm reader-token`; el comando imprime únicamente el access token. Pégalo en Postman → Authorization → Bearer Token. Para demostrar el 403, envía `POST http://localhost:8000/api/movies` con JSON `{"title":"Prueba de acceso denegado"}`. El helper rechaza la ejecución si el token trae `catalog:write` o no trae `catalog:read`.

## API

`GET /api/catalog`, `/api/search?q=`, `/api/movies/{id}`, `/api/shows/{id}`, `/api/shows/{id}/seasons`, `/api/stats/top`; CRUD completo en `/api/movies`, `/api/shows`, `/api/seasons`. `POST /api/shows-with-season` registra serie y temporada en una transacción ACID. En desarrollo sin Auth0 configurado, `DEV_AUTH=true` habilita usuario demo (admin); desactivarlo en producción.

## Diseño

`app/main.py` contiene API y capa de rutas; `app/services.py` concentra reglas CRUD y transacciones (SRP); `app/auth.py` valida firma, emisor, audiencia y permisos JWT (Proxy de autorización); `app/observability.py` emite eventos estructurados con correlation ID y duración (Observer por middleware). Las FK de NetflixDB usan RESTRICT/NO ACTION: se conserva la integridad y se responde 409 al intentar borrar contenido con resúmenes o temporadas relacionados. Las excepciones se transforman a HTTP controlado y se registran sin credenciales.

## Pruebas manuales

Con Auth0: lector puede consultar y recibe 403 al mutar; admin puede CRUD; sin token/expirado recibe 401; transacción puede probarse con un número de temporada inválido y verificar que no quedó la serie. Sin credenciales Auth0, `DEV_AUTH=true` permite probar la UI local; `X-Role: reader` en este modo simula el permiso de solo lectura. Ver eventos en Grafana Explore con `{container="promtail"}` o `{job="app"}`.

Repositorio público e informe PDF institucional deben agregarse por el estudiante: esta carpeta no incluye datos académicos ni acceso a su cuenta GitHub/Moodle. No publicar secretos.
