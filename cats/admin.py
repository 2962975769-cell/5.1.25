from django.contrib import admin
from .models import (
    CatBreed, Cat, VaccineType, VaccineRecord,
    FoodType, DietRecord, HealthRecord, Medication, MedicationSchedule
)


@admin.register(CatBreed)
class CatBreedAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'origin', 'life_span', 'weight_range']
    search_fields = ['name', 'origin', 'temperament']
    list_filter = ['origin']
    readonly_fields = ['id']


@admin.register(VaccineType)
class VaccineTypeAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'default_duration_months', 'is_required']
    search_fields = ['name', 'description']
    list_filter = ['is_required']


@admin.register(FoodType)
class FoodTypeAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'brand', 'category', 'calories_per_100g']
    search_fields = ['name', 'brand', 'description']
    list_filter = ['category']


@admin.register(Medication)
class MedicationAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'brand', 'category']
    search_fields = ['name', 'brand', 'description']
    list_filter = ['category']


class VaccineRecordInline(admin.TabularInline):
    model = VaccineRecord
    extra = 0
    fields = ['vaccine_type', 'custom_vaccine_name', 'scheduled_date', 'administered_date', 'status']


class DietRecordInline(admin.TabularInline):
    model = DietRecord
    extra = 0
    fields = ['food_type', 'custom_food_name', 'meal_type', 'fed_at', 'appetite']


class HealthRecordInline(admin.TabularInline):
    model = HealthRecord
    extra = 0
    fields = ['visit_date', 'symptoms', 'diagnosis', 'is_emergency']


class MedicationScheduleInline(admin.TabularInline):
    model = MedicationSchedule
    extra = 0
    fields = ['medication', 'custom_medication_name', 'dosage', 'frequency', 'is_active']


@admin.register(Cat)
class CatAdmin(admin.ModelAdmin):
    inlines = [VaccineRecordInline, DietRecordInline, HealthRecordInline, MedicationScheduleInline]
    
    list_display = [
        'id', 'name', 'owner', 'get_breed_name', 'gender', 'birth_date',
        'weight', 'is_neutered', 'health_status', 'is_active', 'created_at'
    ]
    list_filter = ['gender', 'color', 'is_neutered', 'health_status', 'is_active', 'created_at']
    search_fields = ['name', 'other_breed', 'microchip_id', 'description', 'owner__username']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['owner', 'breed']
    fieldsets = (
        ('基本信息', {
            'fields': ('owner', 'name', 'breed', 'other_breed', 'gender', 'color', 'birth_date')
        }),
        ('健康信息', {
            'fields': ('weight', 'is_neutered', 'neutered_date', 'microchip_id', 'health_status')
        }),
        ('其他信息', {
            'fields': ('avatar', 'description', 'special_needs', 'is_active')
        }),
        ('系统信息', {
            'fields': ('id', 'created_at', 'updated_at')
        }),
    )
    
    def get_breed_name(self, obj):
        return obj.get_breed_name()
    get_breed_name.short_description = '品种'


@admin.register(VaccineRecord)
class VaccineRecordAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'cat', 'get_vaccine_name', 'scheduled_date', 'administered_date',
        'expiration_date', 'status', 'clinic_name'
    ]
    list_filter = ['status', 'vaccine_type', 'administered_date']
    search_fields = ['custom_vaccine_name', 'cat__name', 'clinic_name', 'veterinarian']
    ordering = ['-administered_date', '-scheduled_date']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['cat', 'vaccine_type']
    date_hierarchy = 'administered_date'
    
    def get_vaccine_name(self, obj):
        return obj.get_vaccine_name()
    get_vaccine_name.short_description = '疫苗名称'


@admin.register(DietRecord)
class DietRecordAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'cat', 'get_food_name', 'meal_type', 'amount', 'unit',
        'fed_at', 'appetite'
    ]
    list_filter = ['meal_type', 'appetite', 'fed_at']
    search_fields = ['custom_food_name', 'cat__name', 'notes']
    ordering = ['-fed_at']
    readonly_fields = ['id', 'created_at']
    raw_id_fields = ['cat', 'food_type']
    date_hierarchy = 'fed_at'
    
    def get_food_name(self, obj):
        return obj.get_food_name()
    get_food_name.short_description = '食物名称'


@admin.register(MedicationSchedule)
class MedicationScheduleAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'cat', 'get_medication_name', 'dosage', 'frequency',
        'start_date', 'end_date', 'is_active', 'is_continuous'
    ]
    list_filter = ['frequency', 'is_active', 'is_continuous', 'start_date']
    search_fields = ['custom_medication_name', 'cat__name', 'instructions']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['cat', 'medication']
    
    def get_medication_name(self, obj):
        return obj.get_medication_name()
    get_medication_name.short_description = '药物名称'


@admin.register(HealthRecord)
class HealthRecordAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'cat', 'visit_date', 'weight', 'body_temperature',
        'clinic_name', 'is_emergency', 'created_at'
    ]
    list_filter = ['is_emergency', 'visit_date', 'created_at']
    search_fields = ['cat__name', 'symptoms', 'diagnosis', 'treatment', 'clinic_name', 'veterinarian']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['cat']
    date_hierarchy = 'visit_date'
