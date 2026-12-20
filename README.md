# VOVE RD · Backend oficial

API de la plataforma institucional **Voto Veterano República Dominicana**. FastAPI + PostgreSQL + MongoDB + Redis, con arquitectura por capas.

## Arquitectura

```
Ruta (routes) → Controlador (controllers) → Servicio (services) → Repositorio (repositories) → BD
```

| Carpeta | Responsabilidad |
|---|---|
| `main.py` | Punto de entrada (`uvicorn main:app`) |
| `app/main.py` | Fábrica de la app, ciclo de vida, middlewares, `/health`, `/robots.txt`, `/sitemap.xml` |
| `app/core/` | Config (.env), seguridad, sesiones en Redis, dependencias de roles, excepciones |
| `app/db/` | Conexiones a PostgreSQL, MongoDB y Redis |
| `app/models/sql/` | Tablas: usuarios, tokens, secciones, enlaces sociales, ajustes |
| `app/models/mongo/` | Documentos e índices: notas, comentarios, multimedia, eventos |
| `app/schemas/` | Contratos Pydantic de entrada y salida |
| `app/repositories/` | Acceso a datos (una clase por entidad) |
| `app/services/` | Lógica de negocio |
| `app/controllers/` | Orquestación y mapeo a esquemas |
| `app/routes/` | Endpoints HTTP |
| `app/middleware/` | Rate limit por IP y métricas de latencia |
| `app/utils/` | Slugs, embeds, FFmpeg, serializadores |

### Reparto de datos

- **PostgreSQL**: perfiles, cédulas, teléfonos, roles, posiciones jerárquicas, tokens (solo hash), enlaces sociales fijos, secciones/slugs, interruptor del contador.
- **MongoDB**: notas firmadas, comentarios, metadatos multimedia, eventos cronológicos y agregados diarios.
- **Redis**: sesiones, caché de validación de tokens, rate limit, contadores y eventos en búfer, métricas de latencia.

## Módulos de negocio

- **Tokens nominativos**: `POST /api/v1/admin/users` con el nombre → devuelve el token una sola vez. Solo se guarda su hash HMAC-SHA256. La revocación es inmediata (borra caché y sesiones).
- **Publicación**: Administrador General publica directo (bypass). Colaboradores quedan `pending` y se aprueban con un clic (`POST /notes/{id}/approve`). La firma nominal se toma del perfil del autor y no se puede omitir ni editar.
- **Conteo dual**: cada vista se cuenta siempre (Redis → MongoDB por lotes). `PUT /admin/settings/public-counter` solo controla si la API devuelve `views` al público.
- **Multimedia**: videos ≤ 60 s (validados con ffprobe), recodificados con FFmpeg a H.264/AAC, póster automático y `aspect` (`9/16`, `16/9`, `1/1`) para el contenedor. Imágenes a WebP. Embeds validados de YouTube, Instagram, TikTok, Facebook y X.
- **Analíticas duales**: `/analytics/directiva/*` (ejecutivo) y `/analytics/engineering/*` (tráfico, UTM, auditoría SEO, latencia).
- **Slugs activos**: `/{seccion}/{nota}`. Renombrar una sección o nota publicada deja redirección permanente. `GET /public/resolve?path=` devuelve la ruta canónica.

## Roles

| Rol | Alcance |
|---|---|
| `ADMIN_GENERAL` | Todo, con publicación directa |
| `DIRECTIVA` | Redacta, modera comentarios, ve la cola y el panel de la directiva |
| `COLABORADOR` | Redacta; sus notas requieren aprobación |
| `INGENIERIA` | Panel técnico (SEO y marketing) |

## Despliegue en Railway

1. Crea un proyecto y añade los plugins **PostgreSQL**, **MongoDB** y **Redis**.
2. Añade este repositorio como servicio (usa el `Dockerfile`, que instala FFmpeg).
3. Variables del servicio (ver `.env.example`):
   `DATABASE_URL`, `MONGO_URL`, `REDIS_URL` (referencias a los plugins), `TOKEN_PEPPER` (cadena aleatoria ≥ 32), `PUBLIC_BASE_URL`, `CORS_ORIGINS`, `MEDIA_DIR=/data/media`.
4. Monta un **Volume** en `/data` para que los videos persistan.
5. Primer arranque: si `BOOTSTRAP_ADMIN_TOKEN` está vacío, el token de Juan Fructuoso se imprime **una sola vez** en los logs. Guárdalo y luego emite los demás desde la API.

`TOKEN_PEPPER` no debe cambiarse después: invalidaría todos los tokens emitidos.

## Desarrollo local

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # ajusta URLs y TOKEN_PEPPER
uvicorn main:app --reload   # docs en http://localhost:8000/docs
```
