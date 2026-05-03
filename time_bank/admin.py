from django.contrib import admin
from .models import (
    TimeAccount, TimeTransaction, ExchangeItem,
    ExchangeRecord, TimeGift
)


@admin.register(TimeAccount)
class TimeAccountAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user', 'balance', 'total_earned', 'total_spent',
        'is_active', 'last_transaction_at', 'created_at'
    ]
    list_filter = ['is_active', 'created_at']
    search_fields = ['user__username', 'user__email']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['user']
    
    actions = ['activate_accounts', 'deactivate_accounts']
    
    def activate_accounts(self, request, queryset):
        queryset.update(is_active=True)
        self.message_user(request, f'已激活 {queryset.count()} 个账户')
    activate_accounts.short_description = '激活选中的账户'
    
    def deactivate_accounts(self, request, queryset):
        queryset.update(is_active=False)
        self.message_user(request, f'已停用 {queryset.count()} 个账户')
    deactivate_accounts.short_description = '停用选中的账户'


@admin.register(TimeTransaction)
class TimeTransactionAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'from_user', 'to_user', 'hours', 'transaction_type',
        'status', 'created_at'
    ]
    list_filter = ['transaction_type', 'status', 'created_at']
    search_fields = ['description', 'from_user__username', 'to_user__username']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at']
    raw_id_fields = ['from_user', 'to_user', 'related_request', 'related_exchange']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('交易信息', {
            'fields': ('from_user', 'to_user', 'hours', 'transaction_type', 'description')
        }),
        ('关联信息', {
            'fields': ('related_request', 'related_exchange')
        }),
        ('状态信息', {
            'fields': ('status',)
        }),
        ('系统信息', {
            'fields': ('id', 'created_at')
        }),
    )


@admin.register(ExchangeItem)
class ExchangeItemAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'name', 'category', 'cost_hours', 'stock',
        'is_active', 'sort_order', 'is_available', 'created_at'
    ]
    list_filter = ['category', 'is_active', 'created_at']
    search_fields = ['name', 'description']
    ordering = ['sort_order', '-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    prepopulated_fields = {}
    
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'category', 'description', 'image')
        }),
        ('价格库存', {
            'fields': ('cost_hours', 'stock', 'max_per_user')
        }),
        ('状态设置', {
            'fields': ('is_active', 'sort_order', 'valid_from', 'valid_until')
        }),
        ('系统信息', {
            'fields': ('id', 'created_at', 'updated_at')
        }),
    )
    
    def is_available(self, obj):
        return obj.is_available()
    is_available.short_description = '是否可用'
    is_available.boolean = True


@admin.register(ExchangeRecord)
class ExchangeRecordAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user', 'item', 'quantity', 'total_hours',
        'status', 'created_at'
    ]
    list_filter = ['status', 'created_at']
    search_fields = ['item__name', 'user__username', 'notes', 'tracking_number']
    ordering = ['-created_at']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['user', 'item']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('兑换信息', {
            'fields': ('user', 'item', 'quantity', 'total_hours')
        }),
        ('配送信息', {
            'fields': ('shipping_address', 'contact_name', 'contact_phone', 'tracking_number', 'shipping_company')
        }),
        ('状态信息', {
            'fields': ('status', 'notes', 'admin_notes')
        }),
        ('系统信息', {
            'fields': ('id', 'created_at', 'updated_at')
        }),
    )
    
    actions = ['mark_shipped', 'mark_delivered', 'mark_completed']
    
    def mark_shipped(self, request, queryset):
        queryset.update(status='shipped')
        self.message_user(request, f'已将 {queryset.count()} 条记录标记为已发货')
    mark_shipped.short_description = '标记为已发货'
    
    def mark_delivered(self, request, queryset):
        queryset.update(status='delivered')
        self.message_user(request, f'已将 {queryset.count()} 条记录标记为已送达')
    mark_delivered.short_description = '标记为已送达'
    
    def mark_completed(self, request, queryset):
        queryset.update(status='completed')
        self.message_user(request, f'已将 {queryset.count()} 条记录标记为已完成')
    mark_completed.short_description = '标记为已完成'


@admin.register(TimeGift)
class TimeGiftAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'from_user', 'to_user', 'hours', 'claim_code',
        'status', 'expires_at', 'created_at'
    ]
    list_filter = ['status', 'created_at']
    search_fields = ['from_user__username', 'to_user__username', 'claim_code', 'message']
    ordering = ['-created_at']
    readonly_fields = ['id', 'claim_code', 'created_at']
    raw_id_fields = ['from_user', 'to_user']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('赠送信息', {
            'fields': ('from_user', 'to_user', 'hours', 'message')
        }),
        ('领取信息', {
            'fields': ('claim_code', 'status', 'claimed_at', 'expires_at')
        }),
        ('系统信息', {
            'fields': ('id', 'created_at')
        }),
    )
