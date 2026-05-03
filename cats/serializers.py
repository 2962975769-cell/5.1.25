from rest_framework import serializers
from .models import (
    CatBreed, Cat, VaccineType, VaccineRecord,
    FoodType, DietRecord, HealthRecord, Medication, MedicationSchedule
)


class CatBreedSerializer(serializers.ModelSerializer):
    class Meta:
        model = CatBreed
        fields = [
            'id', 'name', 'origin', 'life_span', 'weight_range',
            'temperament', 'care_tips', 'image'
        ]


class CatSerializer(serializers.ModelSerializer):
    breed_name = serializers.SerializerMethodField()
    age = serializers.SerializerMethodField()
    owner_name = serializers.ReadOnlyField(source='owner.username')
    
    class Meta:
        model = Cat
        fields = [
            'id', 'owner', 'owner_name', 'name', 'breed', 'breed_name',
            'other_breed', 'gender', 'color', 'birth_date', 'weight',
            'is_neutered', 'neutered_date', 'microchip_id', 'avatar',
            'description', 'special_needs', 'health_status', 'is_active',
            'age', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'owner', 'created_at', 'updated_at']
    
    def get_breed_name(self, obj):
        return obj.get_breed_name()
    
    def get_age(self, obj):
        return obj.get_age()
    
    def create(self, validated_data):
        validated_data['owner'] = self.context['request'].user
        return super().create(validated_data)


class VaccineTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = VaccineType
        fields = ['id', 'name', 'description', 'default_duration_months', 'is_required']


class VaccineRecordSerializer(serializers.ModelSerializer):
    vaccine_name = serializers.SerializerMethodField()
    cat_name = serializers.ReadOnlyField(source='cat.name')
    
    class Meta:
        model = VaccineRecord
        fields = [
            'id', 'cat', 'cat_name', 'vaccine_type', 'vaccine_name',
            'custom_vaccine_name', 'clinic_name', 'veterinarian',
            'scheduled_date', 'administered_date', 'expiration_date',
            'batch_number', 'dose', 'site', 'reaction', 'notes',
            'certificate', 'status', 'reminder_sent', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_vaccine_name(self, obj):
        return obj.get_vaccine_name()
    
    def validate(self, data):
        if not data.get('vaccine_type') and not data.get('custom_vaccine_name'):
            raise serializers.ValidationError('请选择疫苗类型或输入自定义疫苗名称')
        return data


class FoodTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodType
        fields = [
            'id', 'name', 'brand', 'category', 'description',
            'calories_per_100g'
        ]


class DietRecordSerializer(serializers.ModelSerializer):
    food_name = serializers.SerializerMethodField()
    cat_name = serializers.ReadOnlyField(source='cat.name')
    
    class Meta:
        model = DietRecord
        fields = [
            'id', 'cat', 'cat_name', 'food_type', 'food_name',
            'custom_food_name', 'meal_type', 'amount', 'unit',
            'fed_at', 'notes', 'appetite', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
    
    def get_food_name(self, obj):
        return obj.get_food_name()
    
    def validate(self, data):
        if not data.get('food_type') and not data.get('custom_food_name'):
            raise serializers.ValidationError('请选择食物类型或输入自定义食物名称')
        return data


class MedicationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Medication
        fields = ['id', 'name', 'brand', 'category', 'description']


class MedicationScheduleSerializer(serializers.ModelSerializer):
    medication_name = serializers.SerializerMethodField()
    cat_name = serializers.ReadOnlyField(source='cat.name')
    
    class Meta:
        model = MedicationSchedule
        fields = [
            'id', 'cat', 'cat_name', 'medication', 'medication_name',
            'custom_medication_name', 'dosage', 'frequency',
            'administration_method', 'start_date', 'end_date',
            'is_continuous', 'instructions', 'side_effects',
            'prescribed_by', 'is_active', 'reminder_enabled',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_medication_name(self, obj):
        return obj.get_medication_name()
    
    def validate(self, data):
        if not data.get('medication') and not data.get('custom_medication_name'):
            raise serializers.ValidationError('请选择药物或输入自定义药物名称')
        if not data.get('is_continuous') and not data.get('end_date'):
            raise serializers.ValidationError('非长期用药需要设置结束日期')
        return data


class HealthRecordSerializer(serializers.ModelSerializer):
    cat_name = serializers.ReadOnlyField(source='cat.name')
    
    class Meta:
        model = HealthRecord
        fields = [
            'id', 'cat', 'cat_name', 'weight', 'body_temperature',
            'heart_rate', 'respiratory_rate', 'symptoms', 'diagnosis',
            'treatment', 'clinic_name', 'veterinarian', 'visit_date',
            'prescription', 'follow_up_date', 'reports', 'notes',
            'is_emergency', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class CatDetailSerializer(CatSerializer):
    vaccine_records = VaccineRecordSerializer(many=True, read_only=True)
    diet_records = DietRecordSerializer(many=True, read_only=True)
    health_records = HealthRecordSerializer(many=True, read_only=True)
    medication_schedules = MedicationScheduleSerializer(many=True, read_only=True)
    
    class Meta(CatSerializer.Meta):
        fields = CatSerializer.Meta.fields + [
            'vaccine_records', 'diet_records', 'health_records', 'medication_schedules'
        ]
