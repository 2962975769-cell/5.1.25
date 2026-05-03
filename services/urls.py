from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    ServiceCategoryViewSet, ServiceTypeViewSet,
    ServiceRequestViewSet, ServiceOfferViewSet, ServiceReportViewSet
)

router = DefaultRouter()
router.register(r'categories', ServiceCategoryViewSet, basename='service-category')
router.register(r'types', ServiceTypeViewSet, basename='service-type')
router.register(r'requests', ServiceRequestViewSet, basename='service-request')
router.register(r'offers', ServiceOfferViewSet, basename='service-offer')
router.register(r'reports', ServiceReportViewSet, basename='service-report')

urlpatterns = [
    path('', include(router.urls)),
]
