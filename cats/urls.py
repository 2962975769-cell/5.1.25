from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    CatBreedViewSet, CatViewSet, VaccineTypeViewSet, VaccineRecordViewSet,
    FoodTypeViewSet, DietRecordViewSet, MedicationViewSet,
    MedicationScheduleViewSet, HealthRecordViewSet
)

router = DefaultRouter()
router.register(r'breeds', CatBreedViewSet, basename='cat-breed')
router.register(r'cats', CatViewSet, basename='cat')
router.register(r'vaccine-types', VaccineTypeViewSet, basename='vaccine-type')
router.register(r'vaccine-records', VaccineRecordViewSet, basename='vaccine-record')
router.register(r'food-types', FoodTypeViewSet, basename='food-type')
router.register(r'diet-records', DietRecordViewSet, basename='diet-record')
router.register(r'medications', MedicationViewSet, basename='medication')
router.register(r'medication-schedules', MedicationScheduleViewSet, basename='medication-schedule')
router.register(r'health-records', HealthRecordViewSet, basename='health-record')

urlpatterns = [
    path('', include(router.urls)),
]
