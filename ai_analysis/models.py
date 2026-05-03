from django.db import models
from django.conf import settings
from django.utils import timezone


class CameraDevice(models.Model):
    STATUS_CHOICES = (
        ('active', '在线'),
        ('inactive', '离线'),
        ('maintenance', '维护中'),
        ('error', '故障'),
    )
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='cameras',
        verbose_name='所属用户'
    )
    cat = models.ForeignKey(
        'cats.Cat',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cameras',
        verbose_name='关联猫咪'
    )
    
    name = models.CharField('设备名称', max_length=100)
    device_id = models.CharField('设备编号', max_length=100, unique=True)
    location = models.CharField('安装位置', max_length=200, blank=True, null=True)
    
    ip_address = models.GenericIPAddressField('IP地址', blank=True, null=True)
    stream_url = models.URLField('视频流地址', max_length=500, blank=True, null=True)
    
    status = models.CharField('设备状态', max_length=20, choices=STATUS_CHOICES, default='inactive')
    last_online_at = models.DateTimeField('最后在线时间', blank=True, null=True)
    
    analysis_enabled = models.BooleanField('开启行为分析', default=True)
    alert_enabled = models.BooleanField('开启告警', default=True)
    
    motion_sensitivity = models.IntegerField(
        '运动检测灵敏度',
        choices=[(i, str(i)) for i in range(1, 11)],
        default=5
    )
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '摄像头设备'
        verbose_name_plural = '摄像头设备'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} ({self.device_id})"


class BehaviorType(models.Model):
    name = models.CharField('行为名称', max_length=100, unique=True)
    code = models.CharField('行为编码', max_length=50, unique=True)
    
    CATEGORY_CHOICES = (
        ('normal', '正常行为'),
        ('abnormal', '异常行为'),
        ('emotion', '情绪状态'),
        ('social', '社交行为'),
        ('activity', '活动行为'),
    )
    category = models.CharField('行为分类', max_length=20, choices=CATEGORY_CHOICES, default='normal')
    
    SEVERITY_CHOICES = (
        ('low', '低'),
        ('medium', '中'),
        ('high', '高'),
        ('critical', '紧急'),
    )
    severity = models.CharField('严重程度', max_length=20, choices=SEVERITY_CHOICES, default='low')
    
    description = models.TextField('行为描述', blank=True, null=True)
    alert_message = models.TextField('告警消息模板', blank=True, null=True)
    
    requires_alert = models.BooleanField('是否触发告警', default=False)
    icon = models.CharField('图标', max_length=50, default='activity')
    color = models.CharField('颜色', max_length=20, default='#4CAF50')
    
    sort_order = models.IntegerField('排序', default=0)
    is_active = models.BooleanField('是否启用', default=True)
    
    class Meta:
        verbose_name = '行为类型'
        verbose_name_plural = '行为类型'
        ordering = ['sort_order', 'name']
    
    def __str__(self):
        return self.name


class BehaviorAnalysis(models.Model):
    camera = models.ForeignKey(
        CameraDevice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='analyses',
        verbose_name='摄像头设备'
    )
    cat = models.ForeignKey(
        'cats.Cat',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='behavior_analyses',
        verbose_name='猫咪'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='behavior_analyses',
        verbose_name='用户'
    )
    
    behavior_type = models.ForeignKey(
        BehaviorType,
        on_delete=models.PROTECT,
        related_name='analyses',
        verbose_name='行为类型'
    )
    
    confidence = models.FloatField('置信度', default=0.0)
    duration_seconds = models.FloatField('持续时间(秒)', default=0.0)
    
    frame_image = models.ImageField('检测帧图片', upload_to='ai_analysis/frames/', blank=True, null=True)
    video_clip = models.FileField('视频片段', upload_to='ai_analysis/clips/', blank=True, null=True)
    
    DETECTION_MODE_CHOICES = (
        ('realtime', '实时检测'),
        ('scheduled', '定时检测'),
        ('manual', '人工上传'),
    )
    detection_mode = models.CharField('检测模式', max_length=20, choices=DETECTION_MODE_CHOICES, default='realtime')
    
    metadata = models.JSONField('额外数据', blank=True, null=True)
    notes = models.TextField('备注', blank=True, null=True)
    
    is_alert_triggered = models.BooleanField('是否触发告警', default=False)
    user_verified = models.BooleanField('用户已确认', default=False)
    verification_note = models.TextField('验证备注', blank=True, null=True)
    
    analyzed_at = models.DateTimeField('分析时间', default=timezone.now)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    
    class Meta:
        verbose_name = '行为分析记录'
        verbose_name_plural = '行为分析记录'
        ordering = ['-analyzed_at', '-created_at']
        indexes = [
            models.Index(fields=['behavior_type', 'analyzed_at']),
            models.Index(fields=['is_alert_triggered', 'user_verified']),
        ]
    
    def __str__(self):
        return f"{self.behavior_type.name} - {self.confidence:.2%}"
    
    def save(self, *args, **kwargs):
        if not self.is_alert_triggered and self.behavior_type.requires_alert:
            self.is_alert_triggered = True
        super().save(*args, **kwargs)
        
        if self.is_alert_triggered and not Alert.objects.filter(analysis=self).exists():
            Alert.objects.create(
                user=self.user,
                cat=self.cat,
                camera=self.camera,
                analysis=self,
                behavior_type=self.behavior_type,
                title=f"行为告警: {self.behavior_type.name}",
                message=self.behavior_type.alert_message or f"检测到{self.behavior_type.name}行为",
                severity=self.behavior_type.severity,
            )


class Alert(models.Model):
    STATUS_CHOICES = (
        ('new', '新告警'),
        ('acknowledged', '已确认'),
        ('resolved', '已解决'),
        ('false_alarm', '误报'),
        ('dismissed', '已忽略'),
    )
    
    SEVERITY_CHOICES = (
        ('low', '低'),
        ('medium', '中'),
        ('high', '高'),
        ('critical', '紧急'),
    )
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='alerts',
        verbose_name='用户'
    )
    cat = models.ForeignKey(
        'cats.Cat',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alerts',
        verbose_name='猫咪'
    )
    camera = models.ForeignKey(
        CameraDevice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alerts',
        verbose_name='摄像头'
    )
    analysis = models.ForeignKey(
        BehaviorAnalysis,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alerts',
        verbose_name='行为分析'
    )
    behavior_type = models.ForeignKey(
        BehaviorType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alerts',
        verbose_name='行为类型'
    )
    
    title = models.CharField('告警标题', max_length=200)
    message = models.TextField('告警消息')
    severity = models.CharField('严重程度', max_length=20, choices=SEVERITY_CHOICES, default='medium')
    
    image = models.ImageField('告警图片', upload_to='alerts/images/', blank=True, null=True)
    video = models.FileField('告警视频', upload_to='alerts/videos/', blank=True, null=True)
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='new')
    response_note = models.TextField('处理备注', blank=True, null=True)
    
    email_sent = models.BooleanField('邮件已发送', default=False)
    sms_sent = models.BooleanField('短信已发送', default=False)
    push_sent = models.BooleanField('推送已发送', default=False)
    
    acknowledged_at = models.DateTimeField('确认时间', blank=True, null=True)
    resolved_at = models.DateTimeField('解决时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '告警记录'
        verbose_name_plural = '告警记录'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'severity', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.get_severity_display()} - {self.title}"


class HealthReport(models.Model):
    FREQUENCY_CHOICES = (
        ('daily', '日报'),
        ('weekly', '周报'),
        ('monthly', '月报'),
        ('custom', '自定义'),
    )
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='health_reports',
        verbose_name='用户'
    )
    cat = models.ForeignKey(
        'cats.Cat',
        on_delete=models.CASCADE,
        related_name='health_reports',
        verbose_name='猫咪'
    )
    
    frequency = models.CharField('报告频率', max_length=20, choices=FREQUENCY_CHOICES, default='weekly')
    report_date = models.DateField('报告日期')
    
    activity_hours = models.FloatField('活动时长(小时)', default=0.0)
    rest_hours = models.FloatField('休息时长(小时)', default=0.0)
    
    behavior_summary = models.TextField('行为摘要', blank=True, null=True)
    abnormal_activities = models.TextField('异常活动', blank=True, null=True)
    
    mood_score = models.FloatField('情绪评分(1-10)', default=5.0, blank=True, null=True)
    health_score = models.FloatField('健康评分(1-10)', default=7.0, blank=True, null=True)
    
    recommendations = models.TextField('健康建议', blank=True, null=True)
    warnings = models.TextField('警告事项', blank=True, null=True)
    
    total_analyses = models.IntegerField('分析记录数', default=0)
    alert_count = models.IntegerField('告警次数', default=0)
    
    report_pdf = models.FileField('报告PDF', upload_to='health_reports/', blank=True, null=True)
    
    is_read = models.BooleanField('是否已读', default=False)
    read_at = models.DateTimeField('阅读时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    
    class Meta:
        verbose_name = '健康报告'
        verbose_name_plural = '健康报告'
        ordering = ['-report_date', '-created_at']
        unique_together = ['cat', 'frequency', 'report_date']
    
    def __str__(self):
        return f"{self.cat.name} - {self.get_frequency_display()} ({self.report_date})"


class AnalysisSession(models.Model):
    STATUS_CHOICES = (
        ('queued', '排队中'),
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('failed', '失败'),
        ('cancelled', '已取消'),
    )
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='analysis_sessions',
        verbose_name='用户'
    )
    cat = models.ForeignKey(
        'cats.Cat',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='analysis_sessions',
        verbose_name='猫咪'
    )
    camera = models.ForeignKey(
        CameraDevice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='analysis_sessions',
        verbose_name='摄像头'
    )
    
    source_video = models.FileField('源视频', upload_to='analysis_sessions/videos/', blank=True, null=True)
    source_image = models.ImageField('源图片', upload_to='analysis_sessions/images/', blank=True, null=True)
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='queued')
    progress = models.IntegerField('进度(%)', default=0)
    
    detection_count = models.IntegerField('检测到的行为数', default=0)
    alert_count = models.IntegerField('告警数', default=0)
    
    error_message = models.TextField('错误信息', blank=True, null=True)
    results = models.JSONField('分析结果', blank=True, null=True)
    
    started_at = models.DateTimeField('开始时间', blank=True, null=True)
    completed_at = models.DateTimeField('完成时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '分析会话'
        verbose_name_plural = '分析会话'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"分析会话 #{self.id} - {self.get_status_display()}"
