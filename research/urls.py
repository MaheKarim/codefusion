from rest_framework.routers import DefaultRouter

from research.views import RepositoryViewSet, ResearchSessionViewSet

router = DefaultRouter()
router.register("repositories", RepositoryViewSet, basename="repository")
router.register("research-sessions", ResearchSessionViewSet, basename="research-session")

urlpatterns = router.urls
