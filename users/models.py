from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone


class Skill(models.Model):
    name = models.CharField('技能名称', max_length=50, unique=True)
    description = models.TextField('技能描述', blank=True, null=True)
    icon = models.CharField('图标', max_length=50, default='star')
    
    class Meta:
        verbose_name = '技能'
        verbose_name_plural = '技能列表'
    
    def __str__(self):
        return self.name


class User(AbstractUser):
    GENDER_CHOICES = (
        ('M', '男'),
        ('F', '女'),
        ('U', '未知'),
    )
    
    phone = models.CharField('手机号', max_length=20, blank=True, null=True)
    avatar = models.ImageField('头像', upload_to='avatars/', blank=True, null=True)
    gender = models.CharField('性别', max_length=1, choices=GENDER_CHOICES, default='U')
    bio = models.TextField('个人简介', blank=True, null=True)
    
    latitude = models.FloatField('纬度', blank=True, null=True)
    longitude = models.FloatField('经度', blank=True, null=True)
    address = models.CharField('详细地址', max_length=200, blank=True, null=True)
    
    skills = models.ManyToManyField(Skill, verbose_name='技能标签', blank=True, related_name='users')
    rating = models.FloatField('综合评分', default=5.0)
    completed_services = models.PositiveIntegerField('完成服务次数', default=0)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户列表'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.username
    
    def get_full_address(self):
        return self.address or '未设置地址'
    
    def update_rating(self, new_rating):
        if self.completed_services == 0:
            self.rating = new_rating
        else:
            total_rating = self.rating * self.completed_services
            self.rating = (total_rating + new_rating) / (self.completed_services + 1)
        self.save()


class UserPreference(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='preferences', verbose_name='用户')
    
    notification_enabled = models.BooleanField('开启通知', default=True)
    email_notification = models.BooleanField('邮件通知', default=True)
    sms_notification = models.BooleanField('短信通知', default=False)
    
    service_radius = models.FloatField('服务搜索半径(公里)', default=5.0)
    
    ai_analysis_enabled = models.BooleanField('开启AI行为分析', default=True)
    health_report_frequency = models.CharField(
        '健康报告频率',
        max_length=20,
        choices=[
            ('daily', '每日'),
            ('weekly', '每周'),
            ('monthly', '每月'),
        ],
        default='weekly'
    )
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '用户偏好设置'
        verbose_name_plural = '用户偏好设置'
    
    def __str__(self):
        return f"{self.user.username}的偏好设置"
