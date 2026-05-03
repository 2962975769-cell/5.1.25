from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from datetime import date

from .models import (
    CatBreed, Cat, VaccineType, VaccineRecord,
    FoodType, DietRecord, HealthRecord, Medication, MedicationSchedule
)
from .serializers import (
    CatBreedSerializer, CatSerializer, CatDetailSerializer,
    VaccineTypeSerializer, VaccineRecordSerializer,
    FoodTypeSerializer, DietRecordSerializer,
    HealthRecordSerializer, MedicationSerializer, MedicationScheduleSerializer
)


class CatBreedViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = CatBreed.objects.all()
    serializer_class = CatBreedSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [SearchFilter]
    search_fields = ['name', 'origin', 'temperament']
    pagination_class = None


class CatViewSet(viewsets.ModelViewSet):
    queryset = Cat.objects.all()
    serializer_class = CatSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['gender', 'color', 'is_neutered', 'health_status', 'is_active']
    search_fields = ['name', 'breed__name', 'other_breed', 'description']
    ordering_fields = ['created_at', 'updated_at', 'birth_date', 'weight']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(owner=user)
    
    def get_serializer_class(self):
        if self.action in ['retrieve', 'me']:
            return CatDetailSerializer
        return CatSerializer
    
    @action(detail=False, methods=['get'])
    def my_cats(self, request):
        queryset = self.get_queryset().filter(owner=request.user)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def vaccine_reminders(self, request, pk=None):
        cat = self.get_object()
        today = date.today()
        reminders = VaccineRecord.objects.filter(
            cat=cat,
            status__in=['upcoming', 'missed'],
            scheduled_date__isnull=False
        ).filter(
            Q(scheduled_date__gte=today) | Q(expiration_date__gte=today)
        ).order_by('scheduled_date', 'expiration_date')
        
        serializer = VaccineRecordSerializer(reminders, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def health_summary(self, request, pk=None):
        cat = self.get_object()
        
        latest_health = cat.health_records.first()
        vaccine_count = cat.vaccine_records.filter(status='completed').count()
        active_medications = cat.medication_schedules.filter(is_active=True).count()
        
        diet_records = cat.diet_records.all()
        recent_diets = diet_records[:5] if diet_records else []
        
        summary = {
            'cat': CatSerializer(cat).data,
            'latest_health': HealthRecordSerializer(latest_health).data if latest_health else None,
            'vaccine_count': vaccine_count,
            'active_medications': active_medications,
            'recent_diets': DietRecordSerializer(recent_diets, many=True).data,
        }
        
        return Response(summary)


class VaccineTypeViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = VaccineType.objects.all()
    serializer_class = VaccineTypeSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None


class VaccineRecordViewSet(viewsets.ModelViewSet):
    queryset = VaccineRecord.objects.all()
    serializer_class = VaccineRecordSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status', 'cat__id']
    search_fields = ['custom_vaccine_name', 'vaccine_type__name', 'clinic_name', 'veterinarian']
    ordering_fields = ['scheduled_date', 'administered_date', 'expiration_date', 'created_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(cat__owner=user)
    
    @action(detail=False, methods=['get'])
    def upcoming(self, request):
        today = date.today()
        queryset = self.get_queryset().filter(
            Q(status='upcoming', scheduled_date__gte=today) |
            Q(expiration_date__gte=today)
        ).order_by('scheduled_date', 'expiration_date')
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class FoodTypeViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = FoodType.objects.all()
    serializer_class = FoodTypeSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, SearchFilter]
    filterset_fields = ['category']
    search_fields = ['name', 'brand', 'description']
    pagination_class = None


class DietRecordViewSet(viewsets.ModelViewSet):
    queryset = DietRecord.objects.all()
    serializer_class = DietRecordSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['meal_type', 'appetite', 'cat__id']
    search_fields = ['custom_food_name', 'food_type__name', 'notes']
    ordering_fields = ['fed_at', 'created_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(cat__owner=user)


class MedicationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Medication.objects.all()
    serializer_class = MedicationSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, SearchFilter]
    filterset_fields = ['category']
    search_fields = ['name', 'brand', 'description']
    pagination_class = None


class MedicationScheduleViewSet(viewsets.ModelViewSet):
    queryset = MedicationSchedule.objects.all()
    serializer_class = MedicationScheduleSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['frequency', 'is_active', 'cat__id']
    search_fields = ['custom_medication_name', 'medication__name', 'instructions']
    ordering_fields = ['start_date', 'created_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(cat__owner=user)
    
    @action(detail=False, methods=['get'])
    def active(self, request):
        queryset = self.get_queryset().filter(is_active=True).order_by('start_date')
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class HealthRecordViewSet(viewsets.ModelViewSet):
    queryset = HealthRecord.objects.all()
    serializer_class = HealthRecordSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['is_emergency', 'cat__id']
    search_fields = ['symptoms', 'diagnosis', 'treatment', 'clinic_name', 'veterinarian']
    ordering_fields = ['visit_date', 'created_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(cat__owner=user)
