from django.db import models
from django.conf import settings
from django.utils import timezone
from django.db.models import Sum


class TimeAccount(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='time_account',
        verbose_name='用户'
    )
    
    balance = models.FloatField('账户余额(小时)', default=0.0)
    total_earned = models.FloatField('累计收入(小时)', default=0.0)
    total_spent = models.FloatField('累计支出(小时)', default=0.0)
    
    is_active = models.BooleanField('账户是否活跃', default=True)
    last_transaction_at = models.DateTimeField('最后交易时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '时间账户'
        verbose_name_plural = '时间账户'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username} 的时间账户"
    
    def update_balance(self):
        from django.db.models import Sum
        transactions = self.transactions.all()
        total_credit = transactions.filter(transaction_type__in=[
            'service_earned', 'gift_received', 'system_bonus', 'transfer_in'
        ]).aggregate(total=Sum('hours'))['total'] or 0
        
        total_debit = transactions.filter(transaction_type__in=[
            'service_paid', 'gift_sent', 'exchange', 'transfer_out'
        ]).aggregate(total=Sum('hours'))['total'] or 0
        
        self.balance = total_credit - total_debit
        self.total_earned = total_credit
        self.total_spent = total_debit
        self.save()
    
    def can_spend(self, hours):
        return self.balance >= hours and self.is_active


class TimeTransaction(models.Model):
    TRANSACTION_TYPES = (
        ('service_earned', '服务收入'),
        ('service_paid', '服务支出'),
        ('gift_sent', '赠送送出'),
        ('gift_received', '赠送收到'),
        ('exchange', '商品兑换'),
        ('transfer_out', '转账转出'),
        ('transfer_in', '转账转入'),
        ('system_bonus', '系统奖励'),
        ('system_deduct', '系统扣除'),
        ('refund', '退款'),
    )
    
    from_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sent_transactions',
        verbose_name='转出用户'
    )
    to_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='received_transactions',
        verbose_name='转入用户'
    )
    
    hours = models.FloatField('交易时长(小时)')
    transaction_type = models.CharField('交易类型', max_length=30, choices=TRANSACTION_TYPES)
    
    description = models.TextField('交易描述', blank=True, null=True)
    
    related_request = models.ForeignKey(
        'services.ServiceRequest',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='time_transactions',
        verbose_name='关联服务需求'
    )
    related_exchange = models.ForeignKey(
        'ExchangeRecord',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='transactions',
        verbose_name='关联兑换记录'
    )
    
    status = models.CharField(
        '状态',
        max_length=20,
        choices=[
            ('pending', '待处理'),
            ('completed', '已完成'),
            ('failed', '失败'),
            ('cancelled', '已取消'),
        ],
        default='completed'
    )
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    
    class Meta:
        verbose_name = '时间交易记录'
        verbose_name_plural = '时间交易记录'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['transaction_type', 'status', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.get_transaction_type_display()} - {self.hours}小时"
    
    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        
        if is_new and self.status == 'completed':
            if self.to_user:
                try:
                    account, created = TimeAccount.objects.get_or_create(user=self.to_user)
                    account.update_balance()
                except TimeAccount.DoesNotExist:
                    pass
            if self.from_user:
                try:
                    account, created = TimeAccount.objects.get_or_create(user=self.from_user)
                    account.update_balance()
                except TimeAccount.DoesNotExist:
                    pass


class ExchangeItem(models.Model):
    CATEGORY_CHOICES = (
        ('cat_supply', '猫咪用品'),
        ('food', '食品'),
        ('service', '服务'),
        ('voucher', '优惠券'),
        ('other', '其他'),
    )
    
    name = models.CharField('商品名称', max_length=200)
    category = models.CharField('分类', max_length=20, choices=CATEGORY_CHOICES, default='other')
    
    description = models.TextField('商品描述', blank=True, null=True)
    image = models.ImageField('商品图片', upload_to='exchange_items/', blank=True, null=True)
    
    cost_hours = models.FloatField('所需时长(小时)')
    stock = models.IntegerField('库存', default=-1)
    max_per_user = models.IntegerField('每人限购数量', default=1)
    
    is_active = models.BooleanField('是否上架', default=True)
    sort_order = models.IntegerField('排序', default=0)
    
    valid_from = models.DateTimeField('生效时间', blank=True, null=True)
    valid_until = models.DateTimeField('失效时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '兑换商品'
        verbose_name_plural = '兑换商品'
        ordering = ['sort_order', '-created_at']
    
    def __str__(self):
        return f"{self.name} - {self.cost_hours}小时"
    
    def is_available(self):
        if not self.is_active:
            return False
        if self.stock == 0:
            return False
        now = timezone.now()
        if self.valid_from and now < self.valid_from:
            return False
        if self.valid_until and now > self.valid_until:
            return False
        return True


class ExchangeRecord(models.Model):
    STATUS_CHOICES = (
        ('pending', '待处理'),
        ('processing', '处理中'),
        ('shipped', '已发货'),
        ('delivered', '已送达'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
        ('refunded', '已退款'),
    )
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='exchange_records',
        verbose_name='兑换用户'
    )
    item = models.ForeignKey(
        ExchangeItem,
        on_delete=models.PROTECT,
        related_name='exchange_records',
        verbose_name='兑换商品'
    )
    
    quantity = models.IntegerField('兑换数量', default=1)
    total_hours = models.FloatField('总时长(小时)')
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    
    shipping_address = models.TextField('收货地址', blank=True, null=True)
    contact_name = models.CharField('联系人姓名', max_length=100, blank=True, null=True)
    contact_phone = models.CharField('联系电话', max_length=20, blank=True, null=True)
    
    tracking_number = models.CharField('物流单号', max_length=100, blank=True, null=True)
    shipping_company = models.CharField('物流公司', max_length=100, blank=True, null=True)
    
    notes = models.TextField('备注', blank=True, null=True)
    admin_notes = models.TextField('管理员备注', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '兑换记录'
        verbose_name_plural = '兑换记录'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username} 兑换 {self.item.name}"
    
    def save(self, *args, **kwargs):
        if not self.total_hours:
            self.total_hours = self.item.cost_hours * self.quantity
        super().save(*args, **kwargs)
    
    def cancel(self, refund=True):
        if self.status not in ['pending', 'processing']:
            return False
        
        self.status = 'cancelled'
        self.save()
        
        if refund:
            TimeTransaction.objects.create(
                from_user=None,
                to_user=self.user,
                hours=self.total_hours,
                transaction_type='refund',
                description=f'取消兑换退款: {self.item.name}',
                related_exchange=self,
                status='completed'
            )
        
        return True


class TimeGift(models.Model):
    STATUS_CHOICES = (
        ('pending', '待领取'),
        ('claimed', '已领取'),
        ('expired', '已过期'),
        ('cancelled', '已取消'),
    )
    
    from_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sent_gifts',
        verbose_name='赠送者'
    )
    to_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='received_gifts',
        verbose_name='接收者'
    )
    
    hours = models.FloatField('赠送时长(小时)')
    message = models.TextField('赠送留言', blank=True, null=True)
    
    claim_code = models.CharField('领取码', max_length=50, unique=True, blank=True, null=True)
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    claimed_at = models.DateTimeField('领取时间', blank=True, null=True)
    
    expires_at = models.DateTimeField('过期时间', blank=True, null=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    
    class Meta:
        verbose_name = '时间赠送'
        verbose_name_plural = '时间赠送'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.from_user.username} 赠送 {self.hours}小时"
    
    def save(self, *args, **kwargs):
        if not self.claim_code and not self.to_user:
            import uuid
            self.claim_code = uuid.uuid4().hex[:12].upper()
        
        if not self.expires_at:
            self.expires_at = timezone.now() + timezone.timedelta(days=7)
        
        super().save(*args, **kwargs)
    
    def claim(self, user):
        if self.status != 'pending':
            return False, '该赠送已被领取或已过期'
        
        if self.expires_at and timezone.now() > self.expires_at:
            self.status = 'expired'
            self.save()
            return False, '该赠送已过期'
        
        if self.to_user and self.to_user != user:
            return False, '该赠送指定了其他接收者'
        
        TimeTransaction.objects.create(
            from_user=self.from_user,
            to_user=user,
            hours=self.hours,
            transaction_type='gift_received',
            description=f'来自 {self.from_user.username} 的时间赠送',
            status='completed'
        )
        
        self.to_user = user
        self.status = 'claimed'
        self.claimed_at = timezone.now()
        self.save()
        
        return True, '领取成功'
