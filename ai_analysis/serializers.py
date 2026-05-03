from rest_framework import serializers
from django.utils import timezone
from .models import (
    CameraDevice, BehaviorType, BehaviorAnalysis,
    Alert, HealthReport, AnalysisSession
)
from users.serializers import UserSerializer
from cats.serializers import CatSerializer


class CameraDeviceSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    cat = CatSerializer(read_only=True)
    cat_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = CameraDevice
        fields = [
            'id', 'user', 'cat', 'cat_id', 'name', 'device_id', 'location',
            'ip_address', 'stream_url', 'status', 'status_display',
            'last_online_at', 'analysis_enabled', 'alert_enabled',
            'motion_sensitivity', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'status_display', 'last_online_at', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        from cats.models import Cat
        cat_id = validated_data.pop('cat_id', None)
        if cat_id:
            try:
                validated_data['cat'] = Cat.objects.get(id=cat_id, owner=self.context['request'].user)
            except Cat.DoesNotExist:
                raise serializers.ValidationError({'cat_id': '无效的猫咪ID'})
        
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)


class BehaviorTypeSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    severity_display = serializers.CharField(source='get_severity_display', read_only=True)
    
    class Meta:
        model = BehaviorType
        fields = [
            'id', 'name', 'code', 'category', 'category_display',
            'severity', 'severity_display', 'description', 'alert_message',
            'requires_alert', 'icon', 'color', 'sort_order', 'is_active'
        ]


class BehaviorAnalysisSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    cat = CatSerializer(read_only=True)
    cat_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    behavior_type = BehaviorTypeSerializer(read_only=True)
    behavior_type_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    camera_name = serializers.CharField(source='camera.name', read_only=True, default=None)
    
    class Meta:
        model = BehaviorAnalysis
        fields = [
            'id', 'user', 'cat', 'cat_id', 'camera', 'camera_name',
            'behavior_type', 'behavior_type_id', 'confidence', 'duration_seconds',
            'frame_image', 'video_clip', 'detection_mode', 'metadata',
            'notes', 'is_alert_triggered', 'user_verified', 'verification_note',
            'analyzed_at', 'created_at'
        ]
        read_only_fields = ['id', 'user', 'is_alert_triggered', 'analyzed_at', 'created_at']


class AlertSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    cat = CatSerializer(read_only=True)
    behavior_type = BehaviorTypeSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    severity_display = serializers.CharField(source='get_severity_display', read_only=True)
    analysis_id = serializers.IntegerField(source='analysis.id', read_only=True, default=None)
    
    class Meta:
        model = Alert
        fields = [
            'id', 'user', 'cat', 'camera', 'analysis_id', 'behavior_type',
            'title', 'message', 'severity', 'severity_display', 'image', 'video',
            'status', 'status_display', 'response_note', 'email_sent', 'sms_sent',
            'push_sent', 'acknowledged_at', 'resolved_at', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'analysis_id', 'created_at', 'updated_at']


class AlertActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=['acknowledge', 'resolve', 'dismiss', 'mark_false'])
    note = serializers.CharField(max_length=1000, required=False, allow_blank=True)


class HealthReportSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    cat = CatSerializer(read_only=True)
    cat_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    frequency_display = serializers.CharField(source='get_frequency_display', read_only=True)
    
    class Meta:
        model = HealthReport
        fields = [
            'id', 'user', 'cat', 'cat_id', 'frequency', 'frequency_display',
            'report_date', 'activity_hours', 'rest_hours', 'behavior_summary',
            'abnormal_activities', 'mood_score', 'health_score', 'recommendations',
            'warnings', 'total_analyses', 'alert_count', 'report_pdf',
            'is_read', 'read_at', 'created_at'
        ]
        read_only_fields = ['id', 'user', 'created_at']


class AnalysisSessionSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    cat = CatSerializer(read_only=True)
    cat_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    camera_name = serializers.CharField(source='camera.name', read_only=True, default=None)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = AnalysisSession
        fields = [
            'id', 'user', 'cat', 'cat_id', 'camera', 'camera_name',
            'source_video', 'source_image', 'status', 'status_display',
            'progress', 'detection_count', 'alert_count', 'error_message',
            'results', 'started_at', 'completed_at', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'user', 'status_display', 'progress', 'detection_count',
            'alert_count', 'error_message', 'results', 'started_at',
            'completed_at', 'created_at', 'updated_at'
        ]
    
    def create(self, validated_data):
        from cats.models import Cat
        cat_id = validated_data.pop('cat_id', None)
        if cat_id:
            try:
                validated_data['cat'] = Cat.objects.get(id=cat_id, owner=self.context['request'].user)
            except Cat.DoesNotExist:
                raise serializers.ValidationError({'cat_id': '无效的猫咪ID'})
        
        validated_data['user'] = self.context['request'].user
        validated_data['status'] = 'queued'
        return super().create(validated_data)


class BehaviorAnalysisDashboardSerializer(serializers.Serializer):
    total_analyses = serializers.IntegerField()
    total_alerts = serializers.IntegerField()
    behavior_distribution = serializers.DictField(child=serializers.IntegerField())
    recent_alerts = AlertSerializer(many=True)
    recent_analyses = BehaviorAnalysisSerializer(many=True)
    weekly_activity = serializers.DictField(child=serializers.FloatField())


class ImageAnalysisSerializer(serializers.Serializer):
    image = serializers.ImageField()
    cat_id = serializers.IntegerField(required=False, allow_null=True)
    camera_id = serializers.IntegerField(required=False, allow_null=True)


class VideoAnalysisSerializer(serializers.Serializer):
    video = serializers.FileField()
    cat_id = serializers.IntegerField(required=False, allow_null=True)
    camera_id = serializers.IntegerField(required=False, allow_null=True)
