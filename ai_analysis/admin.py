from django.contrib import admin
from .models import (
    CameraDevice, BehaviorType, BehaviorAnalysis,
    Alert, HealthReport, AnalysisSession
)


@admin.register(BehaviorType)
class BehaviorTypeAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'name', 'code', 'category', 'severity',
        'requires_alert', 'sort_order', 'is_active'
    ]
    list_filter = ['category', 'severity', 'requires_alert', 'is_active']
    search_fields = ['name', 'code', 'description', 'alert_message']
    ordering = ['sort_order', 'name']
    readonly_fields = ['id']
    
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'code', 'category', 'severity')
        }),
        ('描述信息', {
            'fields': ('description', 'alert_message')
        }),
        ('配置信息', {
            'fields': ('requires_alert', 'icon', 'color', 'sort_order', 'is_active')
        }),
        ('系统信息', {
            'fields': ('id',)
        }),
    )


@admin.register(CameraDevice)
class CameraDeviceAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user', 'name', 'device_id', 'location', 'status',
        'analysis_enabled', 'alert_enabled', 'last_online_at', 'created_at'
    ]
    list_filter = ['status', 'analysis_enabled', 'alert_enabled', 'created_at']
    search_fields = ['name', 'device_id', 'location', 'ip_address', 'user__username']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['user', 'cat']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('基本信息', {
            'fields': ('user', 'cat', 'name', 'device_id', 'location')
        }),
        ('网络配置', {
            'fields': ('ip_address', 'stream_url')
        }),
        ('状态信息', {
            'fields': ('status', 'last_online_at')
        }),
        ('功能配置', {
            'fields': ('analysis_enabled', 'alert_enabled', 'motion_sensitivity')
        }),
        ('系统信息', {
            'fields': ('id', 'created_at', 'updated_at')
        }),
    )


class BehaviorAnalysisInline(admin.TabularInline):
    model = BehaviorAnalysis
    extra = 0
    fields = ['behavior_type', 'confidence', 'duration_seconds', 'is_alert_triggered', 'user_verified', 'analyzed_at']
    readonly_fields = ['analyzed_at']
    raw_id_fields = ['behavior_type']


class AlertInline(admin.TabularInline):
    model = Alert
    extra = 0
    fields = ['title', 'severity', 'status', 'created_at']
    readonly_fields = ['created_at']


@admin.register(BehaviorAnalysis)
class BehaviorAnalysisAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user', 'cat', 'behavior_type', 'confidence',
        'duration_seconds', 'is_alert_triggered', 'user_verified',
        'detection_mode', 'analyzed_at'
    ]
    list_filter = [
        'behavior_type__category', 'behavior_type__severity',
        'is_alert_triggered', 'user_verified', 'detection_mode', 'analyzed_at'
    ]
    search_fields = ['notes', 'user__username', 'behavior_type__name']
    ordering = ['-analyzed_at']
    readonly_fields = ['id', 'created_at']
    raw_id_fields = ['user', 'cat', 'camera', 'behavior_type']
    date_hierarchy = 'analyzed_at'
    
    fieldsets = (
        ('关联信息', {
            'fields': ('user', 'cat', 'camera')
        }),
        ('分析结果', {
            'fields': ('behavior_type', 'confidence', 'duration_seconds')
        }),
        ('检测信息', {
            'fields': ('frame_image', 'video_clip', 'detection_mode', 'metadata', 'notes')
        }),
        ('告警信息', {
            'fields': ('is_alert_triggered', 'user_verified', 'verification_note')
        }),
        ('时间信息', {
            'fields': ('analyzed_at', 'id', 'created_at')
        }),
    )


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user', 'cat', 'title', 'severity', 'status',
        'email_sent', 'sms_sent', 'push_sent', 'created_at'
    ]
    list_filter = ['severity', 'status', 'created_at', 'email_sent', 'sms_sent', 'push_sent']
    search_fields = ['title', 'message', 'response_note', 'user__username']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['user', 'cat', 'camera', 'analysis', 'behavior_type']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('关联信息', {
            'fields': ('user', 'cat', 'camera', 'analysis', 'behavior_type')
        }),
        ('告警内容', {
            'fields': ('title', 'message', 'severity', 'image', 'video')
        }),
        ('状态信息', {
            'fields': ('status', 'response_note')
        }),
        ('通知状态', {
            'fields': ('email_sent', 'sms_sent', 'push_sent')
        }),
        ('时间信息', {
            'fields': ('acknowledged_at', 'resolved_at', 'id', 'created_at', 'updated_at')
        }),
    )
    
    actions = ['mark_acknowledged', 'mark_resolved', 'mark_dismissed']
    
    def mark_acknowledged(self, request, queryset):
        from django.utils import timezone
        queryset.update(status='acknowledged', acknowledged_at=timezone.now())
        self.message_user(request, f'已将 {queryset.count()} 条告警标记为已确认')
    mark_acknowledged.short_description = '标记为已确认'
    
    def mark_resolved(self, request, queryset):
        from django.utils import timezone
        queryset.update(status='resolved', resolved_at=timezone.now())
        self.message_user(request, f'已将 {queryset.count()} 条告警标记为已解决')
    mark_resolved.short_description = '标记为已解决'
    
    def mark_dismissed(self, request, queryset):
        queryset.update(status='dismissed')
        self.message_user(request, f'已忽略 {queryset.count()} 条告警')
    mark_dismissed.short_description = '忽略选中的告警'


@admin.register(HealthReport)
class HealthReportAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user', 'cat', 'frequency', 'report_date',
        'health_score', 'mood_score', 'alert_count', 'is_read', 'created_at'
    ]
    list_filter = ['frequency', 'is_read', 'report_date', 'created_at']
    search_fields = ['behavior_summary', 'abnormal_activities', 'recommendations', 'user__username', 'cat__name']
    ordering = ['-report_date', '-created_at']
    readonly_fields = ['id', 'created_at']
    raw_id_fields = ['user', 'cat']
    date_hierarchy = 'report_date'
    
    fieldsets = (
        ('基本信息', {
            'fields': ('user', 'cat', 'frequency', 'report_date')
        }),
        ('活动数据', {
            'fields': ('activity_hours', 'rest_hours')
        }),
        ('分析数据', {
            'fields': ('behavior_summary', 'abnormal_activities')
        }),
        ('评分数据', {
            'fields': ('mood_score', 'health_score')
        }),
        ('建议数据', {
            'fields': ('recommendations', 'warnings')
        }),
        ('统计数据', {
            'fields': ('total_analyses', 'alert_count', 'report_pdf')
        }),
        ('阅读状态', {
            'fields': ('is_read', 'read_at')
        }),
        ('系统信息', {
            'fields': ('id', 'created_at')
        }),
    )


@admin.register(AnalysisSession)
class AnalysisSessionAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user', 'cat', 'status', 'progress',
        'detection_count', 'alert_count', 'created_at'
    ]
    list_filter = ['status', 'created_at']
    search_fields = ['error_message', 'user__username', 'cat__name']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['user', 'cat', 'camera']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('基本信息', {
            'fields': ('user', 'cat', 'camera')
        }),
        ('源文件', {
            'fields': ('source_video', 'source_image')
        }),
        ('处理状态', {
            'fields': ('status', 'progress', 'error_message')
        }),
        ('结果数据', {
            'fields': ('detection_count', 'alert_count', 'results')
        }),
        ('时间信息', {
            'fields': ('started_at', 'completed_at', 'id', 'created_at', 'updated_at')
        }),
    )
