from django.db import models
from django.conf import settings
from django.utils import timezone


class CatBreed(models.Model):
    name = models.CharField('品种名称', max_length=100, unique=True)
    origin = models.CharField('原产地', max_length=100, blank=True, null=True)
    life_span = models.CharField('寿命', max_length=50, blank=True, null=True)
    weight_range = models.CharField('体重范围', max_length=50, blank=True, null=True)
    temperament = models.TextField('性格特点', blank=True, null=True)
    care_tips = models.TextField('养护建议', blank=True, null=True)
    image = models.ImageField('品种图片', upload_to='breeds/', blank=True, null=True)
    
    class Meta:
        verbose_name = '猫咪品种'
        verbose_name_plural = '猫咪品种'
        ordering = ['name']
    
    def __str__(self):
        return self.name


class Cat(models.Model):
    GENDER_CHOICES = (
        ('M', '公'),
        ('F', '母'),
        ('U', '未知'),
    )
    
    COLOR_CHOICES = (
        ('black', '黑色'),
        ('white', '白色'),
        ('gray', '灰色'),
        ('orange', '橘色'),
        ('calico', '三花猫'),
        ('tabby', '虎斑'),
        ('siamese', '暹罗色'),
        ('other', '其他'),
    )
    
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='cats',
        verbose_name='主人'
    )
    name = models.CharField('猫咪名字', max_length=100)
    breed = models.ForeignKey(CatBreed, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='品种')
    other_breed = models.CharField('其他品种', max_length=100, blank=True, null=True)
    
    gender = models.CharField('性别', max_length=1, choices=GENDER_CHOICES, default='U')
    color = models.CharField('毛色', max_length=20, choices=COLOR_CHOICES, default='other')
    birth_date = models.DateField('出生日期', blank=True, null=True)
    weight = models.FloatField('当前体重(kg)', blank=True, null=True)
    
    is_neutered = models.BooleanField('是否绝育', default=False)
    neutered_date = models.DateField('绝育日期', blank=True, null=True)
    microchip_id = models.CharField('芯片编号', max_length=50, blank=True, null=True)
    
    avatar = models.ImageField('猫咪头像', upload_to='cats/avatars/', blank=True, null=True)
    description = models.TextField('猫咪简介', blank=True, null=True)
    special_needs = models.TextField('特殊需求', blank=True, null=True)
    
    health_status = models.CharField(
        '健康状态',
        max_length=20,
        choices=[
            ('excellent', '优秀'),
            ('good', '良好'),
            ('fair', '一般'),
            ('poor', '较差'),
        ],
        default='good'
    )
    
    is_active = models.BooleanField('是否活跃', default=True)
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '猫咪档案'
        verbose_name_plural = '猫咪档案'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} ({self.get_gender_display()})"
    
    def get_age(self):
        if not self.birth_date:
            return None
        today = timezone.now().date()
        years = today.year - self.birth_date.year
        months = today.month - self.birth_date.month
        if months < 0:
            years -= 1
            months += 12
        if years == 0:
            return f"{months}个月"
        if months == 0:
            return f"{years}岁"
        return f"{years}岁{months}个月"
    
    def get_breed_name(self):
        if self.breed:
            return self.breed.name
        return self.other_breed or '未知品种'


class VaccineType(models.Model):
    name = models.CharField('疫苗名称', max_length=100, unique=True)
    description = models.TextField('疫苗说明', blank=True, null=True)
    default_duration_months = models.IntegerField('默认有效期(月)', default=12)
    is_required = models.BooleanField('是否必需', default=True)
    
    class Meta:
        verbose_name = '疫苗类型'
        verbose_name_plural = '疫苗类型'
        ordering = ['name']
    
    def __str__(self):
        return self.name


class VaccineRecord(models.Model):
    STATUS_CHOICES = (
        ('upcoming', '待接种'),
        ('completed', '已完成'),
        ('missed', '已错过'),
        ('cancelled', '已取消'),
    )
    
    cat = models.ForeignKey(
        Cat,
        on_delete=models.CASCADE,
        related_name='vaccine_records',
        verbose_name='猫咪'
    )
    vaccine_type = models.ForeignKey(
        VaccineType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='疫苗类型'
    )
    custom_vaccine_name = models.CharField('自定义疫苗名称', max_length=100, blank=True, null=True)
    
    clinic_name = models.CharField('接种医院', max_length=200, blank=True, null=True)
    veterinarian = models.CharField('兽医', max_length=100, blank=True, null=True)
    
    scheduled_date = models.DateField('预约日期', blank=True, null=True)
    administered_date = models.DateField('实际接种日期', blank=True, null=True)
    expiration_date = models.DateField('过期日期', blank=True, null=True)
    
    batch_number = models.CharField('批号', max_length=50, blank=True, null=True)
    dose = models.CharField('剂量', max_length=50, blank=True, null=True)
    site = models.CharField('接种部位', max_length=50, blank=True, null=True)
    
    reaction = models.TextField('不良反应', blank=True, null=True)
    notes = models.TextField('备注', blank=True, null=True)
    certificate = models.FileField('接种证明', upload_to='vaccines/', blank=True, null=True)
    
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='upcoming')
    reminder_sent = models.BooleanField('提醒已发送', default=False)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '疫苗记录'
        verbose_name_plural = '疫苗记录'
        ordering = ['-administered_date', '-scheduled_date']
    
    def __str__(self):
        vaccine_name = self.vaccine_type.name if self.vaccine_type else self.custom_vaccine_name
        return f"{self.cat.name} - {vaccine_name}"
    
    def get_vaccine_name(self):
        if self.vaccine_type:
            return self.vaccine_type.name
        return self.custom_vaccine_name or '未知疫苗'


class FoodType(models.Model):
    name = models.CharField('食物类型', max_length=100)
    brand = models.CharField('品牌', max_length=100, blank=True, null=True)
    category = models.CharField(
        '分类',
        max_length=20,
        choices=[
            ('dry', '干粮'),
            ('wet', '湿粮'),
            ('snack', '零食'),
            ('supplement', '营养品'),
            ('other', '其他'),
        ],
        default='dry'
    )
    description = models.TextField('说明', blank=True, null=True)
    calories_per_100g = models.FloatField('每100g卡路里', blank=True, null=True)
    
    class Meta:
        verbose_name = '食物类型'
        verbose_name_plural = '食物类型'
        unique_together = ['name', 'brand']
        ordering = ['name']
    
    def __str__(self):
        return f"{self.brand or ''} {self.name}"


class DietRecord(models.Model):
    MEAL_TYPE_CHOICES = (
        ('breakfast', '早餐'),
        ('lunch', '午餐'),
        ('dinner', '晚餐'),
        ('snack', '加餐/零食'),
        ('water', '饮水'),
    )
    
    cat = models.ForeignKey(
        Cat,
        on_delete=models.CASCADE,
        related_name='diet_records',
        verbose_name='猫咪'
    )
    food_type = models.ForeignKey(
        FoodType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='食物类型'
    )
    custom_food_name = models.CharField('自定义食物名称', max_length=100, blank=True, null=True)
    
    meal_type = models.CharField('餐次类型', max_length=20, choices=MEAL_TYPE_CHOICES, default='breakfast')
    amount = models.FloatField('食量', blank=True, null=True)
    unit = models.CharField('单位', max_length=20, default='g')
    
    fed_at = models.DateTimeField('喂食时间', default=timezone.now)
    notes = models.TextField('备注', blank=True, null=True)
    appetite = models.CharField(
        '食欲',
        max_length=20,
        choices=[
            ('excellent', '非常好'),
            ('good', '良好'),
            ('fair', '一般'),
            ('poor', '较差'),
            ('refused', '拒绝'),
        ],
        default='good'
    )
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    
    class Meta:
        verbose_name = '饮食记录'
        verbose_name_plural = '饮食记录'
        ordering = ['-fed_at']
    
    def __str__(self):
        food_name = self.food_type.name if self.food_type else self.custom_food_name
        return f"{self.cat.name} - {food_name} ({self.get_meal_type_display()})"
    
    def get_food_name(self):
        if self.food_type:
            return str(self.food_type)
        return self.custom_food_name or '未知食物'


class HealthRecord(models.Model):
    cat = models.ForeignKey(
        Cat,
        on_delete=models.CASCADE,
        related_name='health_records',
        verbose_name='猫咪'
    )
    
    weight = models.FloatField('体重(kg)', blank=True, null=True)
    body_temperature = models.FloatField('体温(°C)', blank=True, null=True)
    heart_rate = models.IntegerField('心率(次/分)', blank=True, null=True)
    respiratory_rate = models.IntegerField('呼吸频率(次/分)', blank=True, null=True)
    
    symptoms = models.TextField('症状', blank=True, null=True)
    diagnosis = models.TextField('诊断结果', blank=True, null=True)
    treatment = models.TextField('治疗方案', blank=True, null=True)
    
    clinic_name = models.CharField('就诊医院', max_length=200, blank=True, null=True)
    veterinarian = models.CharField('兽医', max_length=100, blank=True, null=True)
    visit_date = models.DateField('就诊日期', blank=True, null=True)
    
    prescription = models.TextField('处方', blank=True, null=True)
    follow_up_date = models.DateField('复诊日期', blank=True, null=True)
    reports = models.FileField('检查报告', upload_to='health/reports/', blank=True, null=True)
    
    notes = models.TextField('备注', blank=True, null=True)
    is_emergency = models.BooleanField('是否急诊', default=False)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '健康记录'
        verbose_name_plural = '健康记录'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.cat.name} - 健康记录 ({self.created_at.strftime('%Y-%m-%d')})"


class Medication(models.Model):
    name = models.CharField('药物名称', max_length=100)
    brand = models.CharField('品牌', max_length=100, blank=True, null=True)
    category = models.CharField(
        '分类',
        max_length=20,
        choices=[
            ('antibiotic', '抗生素'),
            ('painkiller', '止痛药'),
            ('vitamin', '维生素'),
            ('deworming', '驱虫药'),
            ('topical', '外用药'),
            ('other', '其他'),
        ],
        default='other'
    )
    description = models.TextField('说明', blank=True, null=True)
    
    class Meta:
        verbose_name = '药物'
        verbose_name_plural = '药物'
        ordering = ['name']
    
    def __str__(self):
        return f"{self.brand or ''} {self.name}"


class MedicationSchedule(models.Model):
    FREQUENCY_CHOICES = (
        ('once', '一次'),
        ('daily', '每天'),
        ('twice_daily', '每天两次'),
        ('three_times_daily', '每天三次'),
        ('weekly', '每周'),
        ('monthly', '每月'),
    )
    
    cat = models.ForeignKey(
        Cat,
        on_delete=models.CASCADE,
        related_name='medication_schedules',
        verbose_name='猫咪'
    )
    medication = models.ForeignKey(
        Medication,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='药物'
    )
    custom_medication_name = models.CharField('自定义药物名称', max_length=100, blank=True, null=True)
    
    dosage = models.CharField('剂量', max_length=100)
    frequency = models.CharField('频率', max_length=20, choices=FREQUENCY_CHOICES, default='daily')
    administration_method = models.CharField('给药方式', max_length=100, blank=True, null=True)
    
    start_date = models.DateField('开始日期')
    end_date = models.DateField('结束日期', blank=True, null=True)
    is_continuous = models.BooleanField('是否长期用药', default=False)
    
    instructions = models.TextField('用药说明', blank=True, null=True)
    side_effects = models.TextField('可能的副作用', blank=True, null=True)
    prescribed_by = models.CharField('开具医生', max_length=100, blank=True, null=True)
    
    is_active = models.BooleanField('是否有效', default=True)
    reminder_enabled = models.BooleanField('开启提醒', default=True)
    
    created_at = models.DateTimeField('创建时间', default=timezone.now)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    
    class Meta:
        verbose_name = '用药计划'
        verbose_name_plural = '用药计划'
        ordering = ['-created_at']
    
    def __str__(self):
        med_name = self.medication.name if self.medication else self.custom_medication_name
        return f"{self.cat.name} - {med_name}"
    
    def get_medication_name(self):
        if self.medication:
            return str(self.medication)
        return self.custom_medication_name or '未知药物'
