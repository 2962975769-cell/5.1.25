from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Skill, UserPreference


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'icon', 'description']
    search_fields = ['name', 'description']
    list_filter = ['name']


@admin.register(UserPreference)
class UserPreferenceAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user', 'notification_enabled', 'email_notification',
        'service_radius', 'ai_analysis_enabled', 'health_report_frequency'
    ]
    list_filter = ['notification_enabled', 'ai_analysis_enabled', 'health_report_frequency']
    search_fields = ['user__username', 'user__email']
    raw_id_fields = ['user']


class UserPreferenceInline(admin.StackedInline):
    model = UserPreference
    can_delete = False
    verbose_name_plural = '偏好设置'
    fk_name = 'user'


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    inlines = [UserPreferenceInline]
    
    list_display = [
        'id', 'username', 'email', 'phone', 'gender',
        'rating', 'completed_services', 'is_active', 'date_joined'
    ]
    list_filter = ['gender', 'is_active', 'is_staff', 'date_joined']
    search_fields = ['username', 'email', 'phone', 'address', 'bio']
    ordering = ['-date_joined']
    
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('个人信息', {
            'fields': (
                'first_name', 'last_name', 'email', 'phone', 'avatar',
                'gender', 'bio'
            )
        }),
        ('位置信息', {
            'fields': ('latitude', 'longitude', 'address')
        }),
        ('服务信息', {
            'fields': ('skills', 'rating', 'completed_services')
        }),
        ('权限', {
            'fields': (
                'is_active', 'is_staff', 'is_superuser',
                'groups', 'user_permissions'
            )
        }),
        ('重要日期', {
            'fields': ('last_login', 'date_joined')
        }),
    )
    
    filter_horizontal = ('skills', 'groups', 'user_permissions')
    
    readonly_fields = ['rating', 'completed_services', 'last_login', 'date_joined']
