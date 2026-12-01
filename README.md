# dev_ops_edisson_prieto

API REST en Python/Flask con PostgreSQL, pensada para desplegarse en un PaaS de nube pública.

## Stack
Flask · Flask-SQLAlchemy · Flask-RESTful · Flask-Marshmallow · Flask-JWT-Extended · Werkzeug · PostgreSQL

## Estructura
```
app/
  __init__.py      # create_app(): app factory, registra extensiones y recursos
  config.py        # configuración por variables de entorno
  extensions.py    # db, ma, jwt
  models/          # modelos SQLAlchemy
  schemas/         # esquemas Marshmallow
  resources/       # recursos Flask-RESTful (endpoints)
  static/openapi.json  # spec OpenAPI 3, servido en /docs con Swagger UI
tests/             # pytest (SQLite en memoria)
postman/           # colección y environments de Postman (escenarios de prueba)
wsgi.py            # punto de entrada (gunicorn wsgi:app)
Dockerfile         # imagen del contenedor (gunicorn en :8000)
buildspec.yml      # CodeBuild: tests y build/push de la imagen a ECR
appspec.yaml       # CodeDeploy (blue/green en ECS Fargate)
taskdef.json       # definición de tarea de ECS
docker-compose.yml # PostgreSQL local
```

## Ejecución local
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
docker compose up -d db
flask run
pytest -q
```

## Endpoints
| Método | Ruta      | Descripción              |
|--------|-----------|--------------------------|
| GET    | `/health` | Estado de la app y la BD, versión desplegada (`VERSION`) e instancia que responde |
| POST   | `/blacklists` | Agrega un email a la lista negra global (Bearer token) |
| GET    | `/blacklists/<email>` | Indica si un email está en la lista negra y el motivo (Bearer token) |

Documentación interactiva (Swagger UI) en **`/docs`**; el spec OpenAPI 3 está en `/static/openapi.json`
(`app/static/openapi.json`). Usa el botón **Authorize** con el valor de `API_TOKEN` para probar los endpoints.

Autorización: token estático `Authorization: Bearer <API_TOKEN>`, definido por la variable de entorno
`API_TOKEN` (en local por defecto `dev-static-token`). Sin token o con uno distinto la API responde `401`.

### POST `/blacklists`
```json
{ "email": "user@example.com", "app_uuid": "3fa85f64-5717-4562-b3fc-2c963f66afa6", "blocked_reason": "spam" }
```
- `email` y `app_uuid` (UUID) son obligatorios; `blocked_reason` es opcional (máx. 255).
- Se guardan además la IP de origen y la fecha/hora (UTC) de la solicitud.
- Respuestas: `201` creado · `400` datos inválidos · `401` sin token / token inválido · `409` el email ya existe.

```bash
curl -X POST localhost:5000/blacklists -H "Authorization: Bearer dev-static-token" \
  -H "Content-Type: application/json" -d '{"email":"user@example.com","app_uuid":"3fa85f64-5717-4562-b3fc-2c963f66afa6"}'
```

### GET `/blacklists/<email>`
```bash
curl localhost:5000/blacklists/user@example.com -H "Authorization: Bearer dev-static-token"
```
Responde `200` con `blacklisted: false` y `blocked_reason: null` si el email no está en la lista.

## Pruebas con Postman
`postman/` contiene la colección `blacklist.postman_collection.json` y dos environments:
`local.postman_environment.json` (`http://localhost:5000`, token `dev-static-token`) y
`aws.postman_environment.json` (URL del ALB de Fargate; el `api_token` va vacío y se completa en Postman,
nunca en el repo).

La colección tiene 15 escenarios con tests y un ejemplo de respuesta guardado en cada uno:
- **Health:** `GET /health`.
- **POST `/blacklists`:** agregar con y sin motivo (`201`), duplicado (`409`), email inválido, `app_uuid`
  inválido, campos ausentes y motivo de más de 255 caracteres (`400`), sin token y token inválido (`401`).
- **GET `/blacklists/:email`:** email en la lista con y sin motivo (`true`), email que no está (`false`),
  sin token y token inválido (`401`).

Córrela completa y en orden: los GET consultan los emails que crean los POST (se generan con un timestamp,
así que se puede correr varias veces).

```bash
npx newman run postman/blacklist.postman_collection.json -e postman/local.postman_environment.json
npx newman run postman/blacklist.postman_collection.json -e postman/aws.postman_environment.json \
  --env-var api_token=<API_TOKEN>
```

Documentación publicada en Postman: https://documenter.getpostman.com/view/14888456/2sBYHSxg4g

## Despliegue en AWS (ECS Fargate)
La imagen se construye en CodeBuild, se publica en ECR y CodePipeline la despliega en ECS Fargate detrás de un ALB
con CodeDeploy (blue/green). La infraestructura (RDS, ALB, ECS, pipeline y parámetros SSM) está definida con Terraform.
La app lee `DATABASE_URL`, `SECRET_KEY`, `JWT_SECRET_KEY`, `API_TOKEN` y `NEW_RELIC_LICENSE_KEY` desde SSM
(`/devops-flask/*`, ver `taskdef.json`). Las URLs `postgres://` se normalizan a `postgresql://`.

## Observabilidad (New Relic)
La app arranca con el agente de Python (`newrelic-admin run-program gunicorn ...`, en el `Dockerfile`).
Se configura solo con variables de entorno: `NEW_RELIC_LICENSE_KEY` (sin ella el agente no reporta, la app funciona igual)
y `NEW_RELIC_APP_NAME` (`devops-flask-local` por defecto; `taskdef.json` usa `devops-flask-fargate`, así
los datos de local y de la nube no se mezclan en New Relic).
- Crear el parámetro SSM `/devops-flask/NEW_RELIC_LICENSE_KEY` (SecureString); `taskdef.json` lo inyecta como secreto.
  Si el parámetro no existe, la tarea no arranca.

## Integración continua (AWS CodeBuild)
`buildspec.yml` ejecuta los tests, construye la imagen y la publica en ECR, y entrega `imageDetail.json`, `taskdef.json` y `appspec.yaml` a CodeDeploy. El rol de CodeBuild
necesita permisos de S3 sobre el bucket de artefactos y de CloudWatch Logs para publicar los logs.
