from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    CameraDeviceViewSet, BehaviorTypeViewSet, BehaviorAnalysisViewSet,
    AlertViewSet, HealthReportViewSet, AnalysisSessionViewSet,
    AIDashboardViewSet
)

router = DefaultRouter()
router.register(r'cameras', CameraDeviceViewSet, basename='camera')
router.register(r'behavior-types', BehaviorTypeViewSet, basename='behavior-type')
router.register(r'analyses', BehaviorAnalysisViewSet, basename='behavior-analysis')
router.register(r'alerts', AlertViewSet, basename='alert')
router.register(r'health-reports', HealthReportViewSet, basename='health-report')
router.register(r'sessions', AnalysisSessionViewSet, basename='analysis-session')
router.register(r'dashboard', AIDashboardViewSet, basename='ai-dashboard')

urlpatterns = [
    path('', include(router.urls)),
]
