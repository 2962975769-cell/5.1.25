from django.db import models
from django.conf import settings
from django.utils import timezone
from users.models import Skill


class ServiceType(models.Model):
    name = models.CharField('服务类型名称', max_length=100, unique=True)
    icon = models.CharField('图标', max_length=50, default='handshake')
    description = models.TextField('服务描述', blank=True, null=True)
    
    default_duration_hours = models.FloatField('默认时长(小时)', default=1.0)
    default_time_credit = models.FloatField('默认时长积分(小时)', default=1.0)
    
    required_skills = models.ManyToManyField(
        Skill,
        verbose_name='所需技能',
        blank=True,
        related_name='service_types'
    )
    
    is_active = models.BooleanField('是否启用', default=True)
    sort_order = models.IntegerField('排序', default=0)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '服务类型'
        verbose_name_plural = '服务类型'
        ordering = ['sort_order', 'name']
    
    def __str__(self):
        return self.name


class ServiceRequest(models.Model):
    STATUS_CHOICES = (
        ('draft', '草稿'),
        ('published', '已发布'),
        ('matched', '已匹配'),
        ('in_progress', '进行中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
        ('expired', '已过期'),
    )
    
    URGENCY_CHOICES = (
        ('low', '低'),
        ('medium', '中'),
        ('high', '高'),
        ('urgent', '紧急'),
    )
    
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='requested_services',
        verbose_name='请求者'
    )
    service_type = models.ForeignKey(
        ServiceType,
        on_delete=models.PROTECT,
        related_name='requests',
        verbose_name='服务类型'
    )
    
    title = models.CharField('标题', max_length=200)
    description = models.TextField('详细描述')
    
    cat = models.ForeignKey(
        'cats.Cat',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='service_requests',
        verbose_name='关联猫咪'
    )
    
    latitude = models.FloatField('纬度', blank=True, null=True)
    longitude = models.FloatField('经度', blank=True, null=True)
    address = models.CharField('服务地址', max_length=200, blank=True, null=True)
    
    scheduled_start = models.DateTimeField('预约开始时间')
    scheduled_end = models.DateTimeField('预约结束时间', blank=True, null=True)
    duration_hours = models.FloatField('服务时长(小时)', default=1.0)
    
    urgency = models.CharField('紧急程度', max_length=20, choices=URGENCY_CHOICES, default='medium')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='draft')
    
    time_credit_offered = models.FloatField('提供时长积分(小时)', default=1.0)
    additional_notes = models.TextField('附加说明', blank=True, null=True)
    
    accepted_provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='accepted_services',
        verbose_name='接受的服务提供者'
    )
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '服务需求'
        verbose_name_plural = '服务需求'
        ordering = ['-created_at', 'urgency']
        indexes = [
            models.Index(fields=['status', 'urgency']),
            models.Index(fields=['scheduled_start']),
        ]
    
    def __str__(self):
        return f"{self.title} - {self.requester.username}"
    
    def get_duration_display(self):
        if self.scheduled_end and self.scheduled_start:
            duration = self.scheduled_end - self.scheduled_start
            hours = duration.total_seconds() / 3600
            return f"{hours:.1f} 小时"
        return f"{self.duration_hours} 小时"


class ServiceOffer(models.Model):
    STATUS_CHOICES = (
        ('pending', '待审核'),
        ('accepted', '已接受'),
        ('rejected', '已拒绝'),
        ('withdrawn', '已撤回'),
    )
    
    service_request = models.ForeignKey(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name='offers',
        verbose_name='服务需求'
    )
    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='service_offers',
        verbose_name='服务提供者'
    )
    
    message = models.TextField('留言', blank=True, null=True)
    proposed_time_credit = models.FloatField('建议时长积分(小时)', blank=True, null=True)
    
    latitude = models.FloatField('提供者纬度', blank=True, null=True)
    longitude = models.FloatField('提供者经度', blank=True, null=True)
    
    estimated_arrival_minutes = models.IntegerField('预计到达时间(分钟)', blank=True, null=True)
    additional_services = models.TextField('附加服务说明', blank=True, null=True)
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    rejected_reason = models.TextField('拒绝原因', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '服务报价'
        verbose_name_plural = '服务报价'
        ordering = ['-created_at']
        unique_together = ['service_request', 'provider']
    
    def __str__(self):
        return f"{self.provider.username} 对 {self.service_request.title} 的报价"
    
    def get_distance_km(self):
        if (self.latitude and self.longitude and 
            self.service_request.latitude and self.service_request.longitude):
            try:
                from geopy.distance import distance
                provider_loc = (self.latitude, self.longitude)
                request_loc = (self.service_request.latitude, self.service_request.longitude)
                return distance(provider_loc, request_loc).km
            except ImportError:
                return None
        return None


class ServiceRating(models.Model):
    service_request = models.OneToOneField(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name='rating',
        verbose_name='服务需求'
    )
    
    rating_by_requester = models.IntegerField(
        '请求者评分',
        choices=[(i, str(i)) for i in range(1, 6)],
        blank=True,
        null=True
    )
    comment_by_requester = models.TextField('请求者评价', blank=True, null=True)
    
    rating_by_provider = models.IntegerField(
        '提供者评分',
        choices=[(i, str(i)) for i in range(1, 6)],
        blank=True,
        null=True
    )
    comment_by_provider = models.TextField('提供者评价', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '服务评价'
        verbose_name_plural = '服务评价'
    
    def __str__(self):
        return f"{self.service_request.title} 的评价"
    
    def get_average_rating(self):
        ratings = []
        if self.rating_by_requester:
            ratings.append(self.rating_by_requester)
        if self.rating_by_provider:
            ratings.append(self.rating_by_provider)
        if ratings:
            return sum(ratings) / len(ratings)
        return None


class ServiceReport(models.Model):
    service_request = models.ForeignKey(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name='reports',
        verbose_name='服务需求'
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='service_reports',
        verbose_name='报告人'
    )
    
    REPORT_TYPE_CHOICES = (
        ('no_show', '未到场'),
        ('late', '迟到'),
        ('poor_service', '服务质量差'),
        ('safety_issue', '安全问题'),
        ('damage', '物品损坏'),
        ('other', '其他'),
    )
    
    report_type = models.CharField('报告类型', max_length=30, choices=REPORT_TYPE_CHOICES)
    description = models.TextField('详细描述')
    evidence = models.FileField('证据', upload_to='service_reports/', blank=True, null=True)
    
    STATUS_CHOICES = (
        ('pending', '待处理'),
        ('investigating', '调查中'),
        ('resolved', '已解决'),
        ('dismissed', '已驳回'),
    )
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    admin_notes = models.TextField('管理员备注', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '服务投诉'
        verbose_name_plural = '服务投诉'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.reporter.username} 对 {self.service_request.title} 的投诉"


class ServiceCategory(models.Model):
    name = models.CharField('分类名称', max_length=100, unique=True)
    icon = models.CharField('图标', max_length=50, default='category')
    description = models.TextField('分类描述', blank=True, null=True)
    sort_order = models.IntegerField('排序', default=0)
    is_active = models.BooleanField('是否启用', default=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    
    class Meta:
        verbose_name = '服务分类'
        verbose_name_plural = '服务分类'
        ordering = ['sort_order', 'name']
    
    def __str__(self):
        return self.name
