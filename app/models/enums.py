import enum


class Role(str, enum.Enum):
    ADMIN_GENERAL = "ADMIN_GENERAL"   # Publicación libre y directa
    DIRECTIVA = "DIRECTIVA"           # Panel de analítica de la directiva + moderación
    COLABORADOR = "COLABORADOR"       # Publica con aprobación de un clic y firma nominal
    INGENIERIA = "INGENIERIA"         # Panel técnico (SEO / marketing digital)


class NoteStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING = "pending"        # enviada, a la espera de aprobación
    PUBLISHED = "published"
    REJECTED = "rejected"


class CommentStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    HIDDEN = "hidden"


# Grupos de permisos reutilizables en rutas
AUTHOR_ROLES = (Role.ADMIN_GENERAL, Role.COLABORADOR, Role.DIRECTIVA)
MODERATOR_ROLES = (Role.ADMIN_GENERAL, Role.DIRECTIVA)
DIRECTIVA_PANEL_ROLES = (Role.ADMIN_GENERAL, Role.DIRECTIVA)
ENGINEERING_PANEL_ROLES = (Role.ADMIN_GENERAL, Role.INGENIERIA)
