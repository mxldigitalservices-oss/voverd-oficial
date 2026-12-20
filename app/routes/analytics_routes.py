from fastapi import APIRouter, Depends, Query

from app.controllers.analytics_controller import AnalyticsController
from app.core.dependencies import require_roles
from app.core.sessions import SessionUser
from app.models.enums import DIRECTIVA_PANEL_ROLES, ENGINEERING_PANEL_ROLES

router = APIRouter(prefix="/analytics", tags=["Analíticas duales"])
directiva_panel = require_roles(*DIRECTIVA_PANEL_ROLES)
engineering_panel = require_roles(*ENGINEERING_PANEL_ROLES)

Days = Query(30, ge=1, le=365, description="Ventana en días")


# ---- Panel de la directiva ----
@router.get("/directiva/summary", summary="Resumen ejecutivo para la directiva")
async def directiva_summary(days: int = Days, _: SessionUser = Depends(directiva_panel)):
    return await AnalyticsController.directiva(days)


# ---- Panel técnico de ingeniería (SEO y marketing digital) ----
@router.get("/engineering/traffic", summary="Fuentes, UTM, dispositivos, países y páginas de entrada")
async def engineering_traffic(days: int = Days, _: SessionUser = Depends(engineering_panel)):
    return await AnalyticsController.traffic(days)


@router.get("/engineering/seo", summary="Auditoría SEO de las notas publicadas")
async def engineering_seo(_: SessionUser = Depends(engineering_panel)):
    return await AnalyticsController.seo()


@router.get("/engineering/performance", summary="Latencia p50/p95/p99 y tasa de errores por ruta")
async def engineering_performance(days: int = Query(1, ge=1, le=7), _: SessionUser = Depends(engineering_panel)):
    return await AnalyticsController.performance(days)
