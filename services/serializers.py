from rest_framework import serializers
from django.utils import timezone
from geopy.distance import distance
from .models import (
    ServiceType, ServiceRequest, ServiceOffer,
    ServiceRating, ServiceReport, ServiceCategory
)
from users.serializers import UserSerializer, SkillSerializer
from cats.serializers import CatSerializer


class ServiceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceCategory
        fields = ['id', 'name', 'icon', 'description', 'sort_order', 'is_active', 'created_at']


class ServiceTypeSerializer(serializers.ModelSerializer):
    required_skills = SkillSerializer(many=True, read_only=True)
    
    class Meta:
        model = ServiceType
        fields = [
            'id', 'name', 'icon', 'description', 'default_duration_hours',
            'default_time_credit', 'required_skills', 'is_active', 'sort_order',
            'created_at', 'updated_at'
        ]


class ServiceOfferSerializer(serializers.ModelSerializer):
    provider = UserSerializer(read_only=True)
    provider_id = serializers.IntegerField(write_only=True, required=False)
    distance_km = serializers.SerializerMethodField()
    
    class Meta:
        model = ServiceOffer
        fields = [
            'id', 'service_request', 'provider', 'provider_id', 'message',
            'proposed_time_credit', 'latitude', 'longitude',
            'estimated_arrival_minutes', 'additional_services',
            'status', 'rejected_reason', 'distance_km',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'provider', 'status', 'rejected_reason', 'created_at', 'updated_at']
    
    def get_distance_km(self, obj):
        return obj.get_distance_km()
    
    def create(self, validated_data):
        validated_data.pop('provider_id', None)
        validated_data['provider'] = self.context['request'].user
        return super().create(validated_data)
    
    def validate(self, data):
        service_request = data.get('service_request')
        if service_request and service_request.status not in ['published']:
            raise serializers.ValidationError('该服务需求已不接受新的报价')
        return data


class ServiceRatingSerializer(serializers.ModelSerializer):
    average_rating = serializers.SerializerMethodField()
    
    class Meta:
        model = ServiceRating
        fields = [
            'id', 'service_request', 'rating_by_requester', 'comment_by_requester',
            'rating_by_provider', 'comment_by_provider', 'average_rating',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_average_rating(self, obj):
        return obj.get_average_rating()


class ServiceReportSerializer(serializers.ModelSerializer):
    reporter = UserSerializer(read_only=True)
    
    class Meta:
        model = ServiceReport
        fields = [
            'id', 'service_request', 'reporter', 'report_type',
            'description', 'evidence', 'status', 'admin_notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'reporter', 'status', 'admin_notes', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        validated_data['reporter'] = self.context['request'].user
        return super().create(validated_data)


class ServiceRequestSerializer(serializers.ModelSerializer):
    requester = UserSerializer(read_only=True)
    service_type = ServiceTypeSerializer(read_only=True)
    service_type_id = serializers.IntegerField(write_only=True)
    cat = CatSerializer(read_only=True)
    cat_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    accepted_provider = UserSerializer(read_only=True)
    offers = ServiceOfferSerializer(many=True, read_only=True)
    rating = ServiceRatingSerializer(read_only=True)
    duration_display = serializers.SerializerMethodField()
    
    class Meta:
        model = ServiceRequest
        fields = [
            'id', 'requester', 'service_type', 'service_type_id', 'title',
            'description', 'cat', 'cat_id', 'latitude', 'longitude',
            'address', 'scheduled_start', 'scheduled_end', 'duration_hours',
            'urgency', 'status', 'time_credit_offered', 'additional_notes',
            'accepted_provider', 'offers', 'rating', 'duration_display',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'requester', 'accepted_provider', 'offers', 'rating', 'created_at', 'updated_at']
    
    def get_duration_display(self, obj):
        return obj.get_duration_display()
    
    def create(self, validated_data):
        from cats.models import Cat
        from users.models import User
        
        service_type_id = validated_data.pop('service_type_id', None)
        cat_id = validated_data.pop('cat_id', None)
        
        if service_type_id:
            try:
                validated_data['service_type'] = ServiceType.objects.get(id=service_type_id)
            except ServiceType.DoesNotExist:
                raise serializers.ValidationError({'service_type_id': '无效的服务类型'})
        
        if cat_id:
            try:
                validated_data['cat'] = Cat.objects.get(id=cat_id, owner=self.context['request'].user)
            except Cat.DoesNotExist:
                raise serializers.ValidationError({'cat_id': '无效的猫咪ID'})
        
        validated_data['requester'] = self.context['request'].user
        
        if validated_data.get('service_type') and not validated_data.get('time_credit_offered'):
            validated_data['time_credit_offered'] = validated_data['service_type'].default_time_credit
        
        return super().create(validated_data)
    
    def validate(self, data):
        scheduled_start = data.get('scheduled_start')
        scheduled_end = data.get('scheduled_end')
        
        if scheduled_start and scheduled_start < timezone.now():
            raise serializers.ValidationError('预约开始时间不能早于当前时间')
        
        if scheduled_start and scheduled_end and scheduled_end <= scheduled_start:
            raise serializers.ValidationError('预约结束时间必须晚于开始时间')
        
        return data


class ServiceRequestDetailSerializer(ServiceRequestSerializer):
    offers = ServiceOfferSerializer(many=True, read_only=True)
    rating = ServiceRatingSerializer(read_only=True)
    
    class Meta(ServiceRequestSerializer.Meta):
        fields = ServiceRequestSerializer.Meta.fields
