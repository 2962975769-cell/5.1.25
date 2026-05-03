from rest_framework import serializers
from django.utils import timezone
from .models import (
    TimeAccount, TimeTransaction, ExchangeItem,
    ExchangeRecord, TimeGift
)
from users.serializers import UserSerializer


class TimeAccountSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = TimeAccount
        fields = [
            'id', 'user', 'balance', 'total_earned', 'total_spent',
            'is_active', 'last_transaction_at', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'balance', 'total_earned', 'total_spent', 'created_at', 'updated_at']


class TimeTransactionSerializer(serializers.ModelSerializer):
    from_user = UserSerializer(read_only=True)
    to_user = UserSerializer(read_only=True)
    transaction_type_display = serializers.CharField(source='get_transaction_type_display', read_only=True)
    
    class Meta:
        model = TimeTransaction
        fields = [
            'id', 'from_user', 'to_user', 'hours', 'transaction_type',
            'transaction_type_display', 'description', 'related_request',
            'related_exchange', 'status', 'created_at'
        ]
        read_only_fields = ['id', 'from_user', 'to_user', 'created_at']


class ExchangeItemSerializer(serializers.ModelSerializer):
    is_available = serializers.SerializerMethodField()
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    
    class Meta:
        model = ExchangeItem
        fields = [
            'id', 'name', 'category', 'category_display', 'description',
            'image', 'cost_hours', 'stock', 'max_per_user', 'is_active',
            'sort_order', 'valid_from', 'valid_until', 'is_available',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'is_available', 'created_at', 'updated_at']
    
    def get_is_available(self, obj):
        return obj.is_available()


class ExchangeRecordSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    item = ExchangeItemSerializer(read_only=True)
    item_id = serializers.IntegerField(write_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = ExchangeRecord
        fields = [
            'id', 'user', 'item', 'item_id', 'quantity', 'total_hours',
            'status', 'status_display', 'shipping_address', 'contact_name',
            'contact_phone', 'tracking_number', 'shipping_company',
            'notes', 'admin_notes', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'user', 'item', 'total_hours', 'status', 'status_display',
            'admin_notes', 'created_at', 'updated_at'
        ]
    
    def validate(self, data):
        try:
            item = ExchangeItem.objects.get(id=data.get('item_id'))
        except ExchangeItem.DoesNotExist:
            raise serializers.ValidationError({'item_id': '无效的商品ID'})
        
        if not item.is_available():
            raise serializers.ValidationError('该商品暂不可兑换')
        
        quantity = data.get('quantity', 1)
        if item.stock > 0 and item.stock < quantity:
            raise serializers.ValidationError({'quantity': f'库存不足，当前库存: {item.stock}'})
        
        if item.max_per_user > 0:
            user_exchanged = ExchangeRecord.objects.filter(
                user=self.context['request'].user,
                item=item,
                status__in=['pending', 'processing', 'shipped', 'delivered', 'completed']
            ).count()
            if user_exchanged + quantity > item.max_per_user:
                raise serializers.ValidationError({'quantity': f'每人最多兑换 {item.max_per_user} 份'})
        
        total_hours = item.cost_hours * quantity
        try:
            account = TimeAccount.objects.get(user=self.context['request'].user)
            if not account.can_spend(total_hours):
                raise serializers.ValidationError(f'时间余额不足，需要 {total_hours} 小时，当前余额: {account.balance} 小时')
        except TimeAccount.DoesNotExist:
            raise serializers.ValidationError('时间账户不存在')
        
        return data
    
    def create(self, validated_data):
        item_id = validated_data.pop('item_id')
        item = ExchangeItem.objects.get(id=item_id)
        quantity = validated_data.get('quantity', 1)
        total_hours = item.cost_hours * quantity
        
        exchange_record = ExchangeRecord.objects.create(
            user=self.context['request'].user,
            item=item,
            total_hours=total_hours,
            **validated_data
        )
        
        TimeTransaction.objects.create(
            from_user=self.context['request'].user,
            to_user=None,
            hours=total_hours,
            transaction_type='exchange',
            description=f'兑换商品: {item.name}',
            related_exchange=exchange_record,
            status='completed'
        )
        
        if item.stock > 0:
            item.stock -= quantity
            item.save()
        
        return exchange_record


class TimeGiftSerializer(serializers.ModelSerializer):
    from_user = UserSerializer(read_only=True)
    to_user = UserSerializer(read_only=True)
    to_user_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = TimeGift
        fields = [
            'id', 'from_user', 'to_user', 'to_user_id', 'hours', 'message',
            'claim_code', 'status', 'status_display', 'claimed_at',
            'expires_at', 'created_at'
        ]
        read_only_fields = [
            'id', 'from_user', 'to_user', 'claim_code', 'status',
            'status_display', 'claimed_at', 'created_at'
        ]
    
    def validate(self, data):
        hours = data.get('hours', 0)
        if hours <= 0:
            raise serializers.ValidationError({'hours': '赠送时长必须大于0'})
        
        try:
            account = TimeAccount.objects.get(user=self.context['request'].user)
            if not account.can_spend(hours):
                raise serializers.ValidationError(f'时间余额不足，需要 {hours} 小时，当前余额: {account.balance} 小时')
        except TimeAccount.DoesNotExist:
            raise serializers.ValidationError('时间账户不存在')
        
        return data
    
    def create(self, validated_data):
        to_user_id = validated_data.pop('to_user_id', None)
        hours = validated_data.get('hours')
        
        from users.models import User
        if to_user_id:
            try:
                validated_data['to_user'] = User.objects.get(id=to_user_id)
            except User.DoesNotExist:
                raise serializers.ValidationError({'to_user_id': '无效的用户ID'})
        
        gift = TimeGift.objects.create(
            from_user=self.context['request'].user,
            **validated_data
        )
        
        TimeTransaction.objects.create(
            from_user=self.context['request'].user,
            to_user=gift.to_user,
            hours=hours,
            transaction_type='gift_sent',
            description=f'送出时间赠送: {hours}小时',
            status='completed'
        )
        
        return gift


class TimeGiftClaimSerializer(serializers.Serializer):
    claim_code = serializers.CharField(max_length=50)
    
    def validate_claim_code(self, value):
        try:
            gift = TimeGift.objects.get(claim_code=value.upper())
        except TimeGift.DoesNotExist:
            raise serializers.ValidationError('无效的领取码')
        return value


class TransferSerializer(serializers.Serializer):
    to_user_id = serializers.IntegerField()
    hours = serializers.FloatField(min_value=0.01)
    message = serializers.CharField(max_length=500, required=False, allow_blank=True)
    
    def validate(self, data):
        hours = data.get('hours')
        
        try:
            account = TimeAccount.objects.get(user=self.context['request'].user)
            if not account.can_spend(hours):
                raise serializers.ValidationError({'hours': f'时间余额不足，需要 {hours} 小时，当前余额: {account.balance} 小时'})
        except TimeAccount.DoesNotExist:
            raise serializers.ValidationError('时间账户不存在')
        
        from users.models import User
        try:
            to_user = User.objects.get(id=data.get('to_user_id'))
            if to_user == self.context['request'].user:
                raise serializers.ValidationError('不能给自己转账')
        except User.DoesNotExist:
            raise serializers.ValidationError({'to_user_id': '无效的用户ID'})
        
        return data
