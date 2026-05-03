from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    TimeAccountViewSet, TimeTransactionViewSet,
    ExchangeItemViewSet, ExchangeRecordViewSet,
    TimeGiftViewSet, TimeBankViewSet
)

router = DefaultRouter()
router.register(r'accounts', TimeAccountViewSet, basename='time-account')
router.register(r'transactions', TimeTransactionViewSet, basename='time-transaction')
router.register(r'exchange-items', ExchangeItemViewSet, basename='exchange-item')
router.register(r'exchange-records', ExchangeRecordViewSet, basename='exchange-record')
router.register(r'gifts', TimeGiftViewSet, basename='time-gift')
router.register(r'', TimeBankViewSet, basename='time-bank')

urlpatterns = [
    path('', include(router.urls)),
]
