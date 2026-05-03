from django.contrib import admin
from .models import (
    ServiceType, ServiceRequest, ServiceOffer,
    ServiceRating, ServiceReport, ServiceCategory
)


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'icon', 'sort_order', 'is_active', 'created_at']
    list_filter = ['is_active']
    search_fields = ['name', 'description']
    ordering = ['sort_order', 'name']


@admin.register(ServiceType)
class ServiceTypeAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'name', 'icon', 'default_duration_hours',
        'default_time_credit', 'is_active', 'sort_order'
    ]
    list_filter = ['is_active']
    search_fields = ['name', 'description']
    filter_horizontal = ['required_skills']
    ordering = ['sort_order', 'name']


class ServiceOfferInline(admin.TabularInline):
    model = ServiceOffer
    extra = 0
    fields = ['provider', 'message', 'proposed_time_credit', 'status', 'created_at']
    raw_id_fields = ['provider']
    readonly_fields = ['created_at']


class ServiceRatingInline(admin.StackedInline):
    model = ServiceRating
    can_delete = False
    extra = 0
    readonly_fields = ['created_at', 'updated_at']


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    inlines = [ServiceOfferInline, ServiceRatingInline]
    
    list_display = [
        'id', 'title', 'requester', 'service_type', 'status', 'urgency',
        'time_credit_offered', 'scheduled_start', 'accepted_provider', 'created_at'
    ]
    list_filter = ['status', 'urgency', 'service_type', 'scheduled_start', 'created_at']
    search_fields = ['title', 'description', 'address', 'requester__username']
    ordering = ['-created_at', 'urgency']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['requester', 'service_type', 'cat', 'accepted_provider']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('基本信息', {
            'fields': ('requester', 'service_type', 'title', 'description', 'cat')
        }),
        ('位置信息', {
            'fields': ('latitude', 'longitude', 'address')
        }),
        ('时间安排', {
            'fields': ('scheduled_start', 'scheduled_end', 'duration_hours')
        }),
        ('状态信息', {
            'fields': ('status', 'urgency', 'time_credit_offered', 'accepted_provider')
        }),
        ('其他信息', {
            'fields': ('additional_notes',)
        }),
        ('系统信息', {
            'fields': ('id', 'created_at', 'updated_at')
        }),
    )


@admin.register(ServiceOffer)
class ServiceOfferAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'service_request', 'provider', 'proposed_time_credit',
        'estimated_arrival_minutes', 'status', 'created_at'
    ]
    list_filter = ['status', 'created_at']
    search_fields = ['message', 'additional_services', 'provider__username', 'service_request__title']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['service_request', 'provider']
    date_hierarchy = 'created_at'


@admin.register(ServiceRating)
class ServiceRatingAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'service_request', 'rating_by_requester', 'rating_by_provider',
        'get_average_rating', 'created_at'
    ]
    list_filter = ['created_at']
    search_fields = ['comment_by_requester', 'comment_by_provider']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['service_request']
    
    def get_average_rating(self, obj):
        return obj.get_average_rating()
    get_average_rating.short_description = '平均评分'


@admin.register(ServiceReport)
class ServiceReportAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'service_request', 'reporter', 'report_type',
        'status', 'created_at'
    ]
    list_filter = ['report_type', 'status', 'created_at']
    search_fields = ['description', 'admin_notes']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['service_request', 'reporter']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('报告信息', {
            'fields': ('service_request', 'reporter', 'report_type', 'description', 'evidence')
        }),
        ('处理状态', {
            'fields': ('status', 'admin_notes')
        }),
        ('系统信息', {
            'fields': ('id', 'created_at', 'updated_at')
        }),
    )
