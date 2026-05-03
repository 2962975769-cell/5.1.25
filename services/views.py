from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from geopy.distance import distance
from datetime import datetime, timedelta
from django.utils import timezone

from .models import (
    ServiceType, ServiceRequest, ServiceOffer,
    ServiceRating, ServiceReport, ServiceCategory
)
from .serializers import (
    ServiceCategorySerializer, ServiceTypeSerializer,
    ServiceRequestSerializer, ServiceRequestDetailSerializer,
    ServiceOfferSerializer, ServiceRatingSerializer, ServiceReportSerializer
)


class ServiceCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ServiceCategory.objects.filter(is_active=True)
    serializer_class = ServiceCategorySerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None


class ServiceTypeViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ServiceType.objects.filter(is_active=True)
    serializer_class = ServiceTypeSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [SearchFilter]
    search_fields = ['name', 'description']
    pagination_class = None


class ServiceRequestViewSet(viewsets.ModelViewSet):
    queryset = ServiceRequest.objects.all()
    serializer_class = ServiceRequestSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['service_type', 'status', 'urgency', 'requester', 'accepted_provider']
    search_fields = ['title', 'description', 'address', 'additional_notes']
    ordering_fields = ['created_at', 'scheduled_start', 'urgency', 'time_credit_offered']
    
    def get_serializer_class(self):
        if self.action in ['retrieve']:
            return ServiceRequestDetailSerializer
        return ServiceRequestSerializer
    
    def get_queryset(self):
        user = self.request.user
        queryset = super().get_queryset()
        
        status_filter = self.request.query_params.get('my_status')
        if status_filter:
            if status_filter == 'requested':
                queryset = queryset.filter(requester=user)
            elif status_filter == 'accepted':
                queryset = queryset.filter(accepted_provider=user)
            elif status_filter == 'available':
                queryset = queryset.filter(status='published')
                if user.latitude and user.longitude:
                    nearby_requests = []
                    radius = 5.0
                    if hasattr(user, 'preferences'):
                        radius = user.preferences.service_radius
                    user_location = (user.latitude, user.longitude)
                    for req in queryset:
                        if req.latitude and req.longitude:
                            dist = distance(user_location, (req.latitude, req.longitude)).km
                            if dist <= radius:
                                req.distance = dist
                                nearby_requests.append(req)
                    queryset = nearby_requests
        
        return queryset
    
    def perform_create(self, serializer):
        serializer.save(requester=self.request.user)
    
    @action(detail=True, methods=['post'])
    def publish(self, request, pk=None):
        service_request = self.get_object()
        if service_request.status == 'draft':
            service_request.status = 'published'
            service_request.save()
            return Response({'status': 'published', 'message': '服务需求已发布'})
        return Response({'error': '只能发布草稿状态的需求'}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        service_request = self.get_object()
        if service_request.requester != request.user:
            return Response({'error': '只能取消自己发布的需求'}, status=status.HTTP_403_FORBIDDEN)
        if service_request.status in ['published', 'matched']:
            service_request.status = 'cancelled'
            service_request.save()
            return Response({'status': 'cancelled', 'message': '服务需求已取消'})
        return Response({'error': '当前状态无法取消'}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def accept_offer(self, request, pk=None):
        service_request = self.get_object()
        offer_id = request.data.get('offer_id')
        
        if service_request.requester != request.user:
            return Response({'error': '只有需求发布者可以接受报价'}, status=status.HTTP_403_FORBIDDEN)
        if service_request.status != 'published':
            return Response({'error': '该需求当前无法接受报价'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            offer = ServiceOffer.objects.get(id=offer_id, service_request=service_request, status='pending')
        except ServiceOffer.DoesNotExist:
            return Response({'error': '无效的报价ID'}, status=status.HTTP_400_BAD_REQUEST)
        
        service_request.status = 'matched'
        service_request.accepted_provider = offer.provider
        service_request.save()
        
        offer.status = 'accepted'
        offer.save()
        
        service_request.offers.exclude(id=offer_id).update(status='rejected')
        
        return Response({
            'status': 'matched',
            'message': f'已接受 {offer.provider.username} 的报价',
            'provider_id': offer.provider.id
        })
    
    @action(detail=True, methods=['post'])
    def start_service(self, request, pk=None):
        service_request = self.get_object()
        
        if request.user not in [service_request.requester, service_request.accepted_provider]:
            return Response({'error': '无权限操作'}, status=status.HTTP_403_FORBIDDEN)
        if service_request.status != 'matched':
            return Response({'error': '服务状态不正确'}, status=status.HTTP_400_BAD_REQUEST)
        
        service_request.status = 'in_progress'
        service_request.save()
        
        return Response({'status': 'in_progress', 'message': '服务已开始'})
    
    @action(detail=True, methods=['post'])
    def complete_service(self, request, pk=None):
        service_request = self.get_object()
        
        if request.user not in [service_request.requester, service_request.accepted_provider]:
            return Response({'error': '无权限操作'}, status=status.HTTP_403_FORBIDDEN)
        if service_request.status != 'in_progress':
            return Response({'error': '服务状态不正确'}, status=status.HTTP_400_BAD_REQUEST)
        
        service_request.status = 'completed'
        service_request.save()
        
        if service_request.accepted_provider:
            service_request.accepted_provider.completed_services += 1
            service_request.accepted_provider.save()
        
        try:
            from time_bank.models import TimeTransaction
            if service_request.accepted_provider and service_request.requester:
                TimeTransaction.objects.create(
                    from_user=service_request.requester,
                    to_user=service_request.accepted_provider,
                    hours=service_request.time_credit_offered,
                    transaction_type='service_earned',
                    description=f'服务完成: {service_request.title}',
                    related_request=service_request
                )
        except ImportError:
            pass
        
        return Response({'status': 'completed', 'message': '服务已完成，时间积分已结算'})
    
    @action(detail=True, methods=['post'])
    def rate(self, request, pk=None):
        service_request = self.get_object()
        
        if service_request.status != 'completed':
            return Response({'error': '只有已完成的服务可以评价'}, status=status.HTTP_400_BAD_REQUEST)
        
        rating_obj, created = ServiceRating.objects.get_or_create(service_request=service_request)
        
        rating = request.data.get('rating')
        comment = request.data.get('comment', '')
        
        if request.user == service_request.requester:
            if rating:
                rating_obj.rating_by_requester = rating
            if comment:
                rating_obj.comment_by_requester = comment
        elif request.user == service_request.accepted_provider:
            if rating:
                rating_obj.rating_by_provider = rating
            if comment:
                rating_obj.comment_by_provider = comment
        else:
            return Response({'error': '无权限评价'}, status=status.HTTP_403_FORBIDDEN)
        
        rating_obj.save()
        
        if request.user == service_request.requester and rating:
            service_request.accepted_provider.update_rating(rating)
        
        return Response(ServiceRatingSerializer(rating_obj).data)
    
    @action(detail=False, methods=['get'])
    def nearby(self, request):
        user = request.user
        if not user.latitude or not user.longitude:
            return Response({'error': '请先设置您的位置信息'}, status=status.HTTP_400_BAD_REQUEST)
        
        radius = float(request.query_params.get('radius', 5.0))
        user_location = (user.latitude, user.longitude)
        
        queryset = self.get_queryset().filter(
            status='published',
            latitude__isnull=False,
            longitude__isnull=False
        ).exclude(requester=user)
        
        nearby_requests = []
        for req in queryset:
            dist = distance(user_location, (req.latitude, req.longitude)).km
            if dist <= radius:
                req.distance = dist
                nearby_requests.append(req)
        
        nearby_requests.sort(key=lambda x: x.distance)
        
        page = self.paginate_queryset(nearby_requests)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(nearby_requests, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def my_requests(self, request):
        queryset = self.get_queryset().filter(requester=request.user)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def my_accepted(self, request):
        queryset = self.get_queryset().filter(accepted_provider=request.user)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class ServiceOfferViewSet(viewsets.ModelViewSet):
    queryset = ServiceOffer.objects.all()
    serializer_class = ServiceOfferSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['service_request', 'provider', 'status']
    search_fields = ['message', 'additional_services']
    ordering_fields = ['created_at', 'proposed_time_credit']
    
    def get_queryset(self):
        user = self.request.user
        queryset = super().get_queryset()
        return queryset.filter(
            Q(provider=user) | Q(service_request__requester=user)
        )
    
    @action(detail=True, methods=['post'])
    def withdraw(self, request, pk=None):
        offer = self.get_object()
        if offer.provider != request.user:
            return Response({'error': '只能撤回自己的报价'}, status=status.HTTP_403_FORBIDDEN)
        if offer.status != 'pending':
            return Response({'error': '只能撤回待处理的报价'}, status=status.HTTP_400_BAD_REQUEST)
        
        offer.status = 'withdrawn'
        offer.save()
        return Response({'status': 'withdrawn', 'message': '报价已撤回'})


class ServiceReportViewSet(viewsets.ModelViewSet):
    queryset = ServiceReport.objects.all()
    serializer_class = ServiceReportSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['service_request', 'report_type', 'status']
    search_fields = ['description']
    ordering_fields = ['created_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(reporter=user)
