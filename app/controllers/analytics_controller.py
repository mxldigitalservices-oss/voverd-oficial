from app.services.analytics_service import AnalyticsService


class AnalyticsController:
    @staticmethod
    async def directiva(days: int) -> dict:
        return await AnalyticsService().directiva_summary(days)

    @staticmethod
    async def traffic(days: int) -> dict:
        return await AnalyticsService().engineering_traffic(days)

    @staticmethod
    async def seo() -> dict:
        return await AnalyticsService().engineering_seo()

    @staticmethod
    async def performance(days: int) -> dict:
        return await AnalyticsService().engineering_performance(days)
