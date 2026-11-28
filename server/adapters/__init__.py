from server.adapters import demo
from server.adapters.limits import RateLimiter, TTLCache
from server.ports import Adapters


def build(settings) -> Adapters:
    if settings.adapters == "demo":
        return Adapters(demo.DemoSurveyIndex(), demo.DemoLand(), demo.DemoRevenue(), demo.LogMessaging())
    from server.adapters import public
    limiter, cache = RateLimiter(settings.portal_rate), TTLCache(86400)
    return Adapters(public.PublicSurveyIndex(settings.survey_db or "data/karnataka_lands_full.db", limiter, cache),
                    public.PublicLand(limiter, cache), public.PublicRevenue(limiter, cache), demo.LogMessaging())
