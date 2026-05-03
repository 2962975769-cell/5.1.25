from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Q, Sum
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from django.utils import timezone

from .models import (
    TimeAccount, TimeTransaction, ExchangeItem,
    ExchangeRecord, TimeGift
)
from .serializers import (
    TimeAccountSerializer, TimeTransactionSerializer,
    ExchangeItemSerializer, ExchangeRecordSerializer,
    TimeGiftSerializer, TimeGiftClaimSerializer, TransferSerializer
)


class TimeAccountViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = TimeAccount.objects.all()
    serializer_class = TimeAccountSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(user=user)
    
    @action(detail=False, methods=['get'])
    def my_account(self, request):
        account, created = TimeAccount.objects.get_or_create(user=request.user)
        serializer = self.get_serializer(account)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        account, created = TimeAccount.objects.get_or_create(user=request.user)
        
        transactions = account.transactions.filter(status='completed')
        this_month = timezone.now().replace(day=1, hour=0, minute=0, second=0)
        
        monthly_earned = transactions.filter(
            created_at__gte=this_month,
            transaction_type__in=['service_earned', 'gift_received', 'transfer_in']
        ).aggregate(total=Sum('hours'))['total'] or 0
        
        monthly_spent = transactions.filter(
            created_at__gte=this_month,
            transaction_type__in=['service_paid', 'exchange', 'transfer_out', 'gift_sent']
        ).aggregate(total=Sum('hours'))['total'] or 0
        
        statistics = {
            'balance': account.balance,
            'total_earned': account.total_earned,
            'total_spent': account.total_spent,
            'monthly_earned': monthly_earned,
            'monthly_spent': monthly_spent,
            'net_monthly': monthly_earned - monthly_spent,
        }
        
        return Response(statistics)


class TimeTransactionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = TimeTransaction.objects.all()
    serializer_class = TimeTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['transaction_type', 'status']
    search_fields = ['description']
    ordering_fields = ['created_at', 'hours']
    
    def get_queryset(self):
        user = self.request.user
        queryset = super().get_queryset()
        return queryset.filter(Q(from_user=user) | Q(to_user=user))
    
    @action(detail=False, methods=['get'])
    def my_transactions(self, request):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class ExchangeItemViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ExchangeItem.objects.filter(is_active=True)
    serializer_class = ExchangeItemSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['category', 'is_active']
    search_fields = ['name', 'description']
    ordering_fields = ['sort_order', 'cost_hours', 'created_at']
    
    def get_queryset(self):
        queryset = super().get_queryset()
        now = timezone.now()
        queryset = queryset.filter(
            Q(valid_from__isnull=True) | Q(valid_from__lte=now),
            Q(valid_until__isnull=True) | Q(valid_until__gte=now)
        )
        
        available = self.request.query_params.get('available')
        if available:
            queryset = [item for item in queryset if item.is_available()]
        
        return queryset


class ExchangeRecordViewSet(viewsets.ModelViewSet):
    queryset = ExchangeRecord.objects.all()
    serializer_class = ExchangeRecordSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status']
    search_fields = ['item__name', 'notes']
    ordering_fields = ['created_at', 'total_hours']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(user=user)
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        record = self.get_object()
        if record.user != request.user:
            return Response({'error': '无权限操作'}, status=status.HTTP_403_FORBIDDEN)
        
        if record.cancel():
            return Response({'status': 'cancelled', 'message': '兑换已取消，时长已退回'})
        return Response({'error': '当前状态无法取消'}, status=status.HTTP_400_BAD_REQUEST)


class TimeGiftViewSet(viewsets.ModelViewSet):
    queryset = TimeGift.objects.all()
    serializer_class = TimeGiftSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status']
    search_fields = ['message', 'claim_code']
    ordering_fields = ['created_at', 'hours']
    
    def get_queryset(self):
        user = self.request.user
        queryset = super().get_queryset()
        return queryset.filter(Q(from_user=user) | Q(to_user=user))
    
    @action(detail=False, methods=['post'])
    def claim(self, request):
        serializer = TimeGiftClaimSerializer(data=request.data)
        if serializer.is_valid():
            claim_code = serializer.validated_data['claim_code']
            try:
                gift = TimeGift.objects.get(claim_code=claim_code.upper())
            except TimeGift.DoesNotExist:
                return Response({'error': '无效的领取码'}, status=status.HTTP_400_BAD_REQUEST)
            
            success, message = gift.claim(request.user)
            if success:
                return Response({'status': 'claimed', 'message': message, 'hours': gift.hours})
            return Response({'error': message}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        gift = self.get_object()
        if gift.from_user != request.user:
            return Response({'error': '无权限操作'}, status=status.HTTP_403_FORBIDDEN)
        if gift.status != 'pending':
            return Response({'error': '只能取消待领取的赠送'}, status=status.HTTP_400_BAD_REQUEST)
        
        from .models import TimeTransaction
        TimeTransaction.objects.create(
            from_user=None,
            to_user=gift.from_user,
            hours=gift.hours,
            transaction_type='refund',
            description=f'取消时间赠送退款',
            status='completed'
        )
        
        gift.status = 'cancelled'
        gift.save()
        return Response({'status': 'cancelled', 'message': '赠送已取消，时长已退回'})
    
    @action(detail=False, methods=['get'])
    def my_sent(self, request):
        queryset = self.get_queryset().filter(from_user=request.user)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def my_received(self, request):
        queryset = self.get_queryset().filter(to_user=request.user)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class TimeBankViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]
    
    @action(detail=False, methods=['post'])
    def transfer(self, request):
        serializer = TransferSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            to_user_id = serializer.validated_data['to_user_id']
            hours = serializer.validated_data['hours']
            message = serializer.validated_data.get('message', '')
            
            from users.models import User
            to_user = User.objects.get(id=to_user_id)
            
            from .models import TimeTransaction
            TimeTransaction.objects.create(
                from_user=request.user,
                to_user=to_user,
                hours=hours,
                transaction_type='transfer_out',
                description=f'转账给 {to_user.username}: {message}' if message else f'转账给 {to_user.username}',
                status='completed'
            )
            
            TimeTransaction.objects.create(
                from_user=request.user,
                to_user=to_user,
                hours=hours,
                transaction_type='transfer_in',
                description=f'收到 {request.user.username} 的转账',
                status='completed'
            )
            
            return Response({
                'status': 'completed',
                'message': f'成功转账 {hours} 小时给 {to_user.username}',
                'to_user': {'id': to_user.id, 'username': to_user.username},
                'hours': hours
            })
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
