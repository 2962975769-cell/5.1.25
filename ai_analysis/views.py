from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db.models import Q, Count, Sum
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from datetime import timedelta
import json
import os

from .models import (
    CameraDevice, BehaviorType, BehaviorAnalysis,
    Alert, HealthReport, AnalysisSession
)
from .serializers import (
    CameraDeviceSerializer, BehaviorTypeSerializer, BehaviorAnalysisSerializer,
    AlertSerializer, AlertActionSerializer, HealthReportSerializer,
    AnalysisSessionSerializer, ImageAnalysisSerializer, VideoAnalysisSerializer
)
from .behavior_recognition import recognizer


class CameraDeviceViewSet(viewsets.ModelViewSet):
    queryset = CameraDevice.objects.all()
    serializer_class = CameraDeviceSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status', 'analysis_enabled', 'alert_enabled']
    search_fields = ['name', 'device_id', 'location', 'ip_address']
    ordering_fields = ['created_at', 'last_online_at', 'name']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(user=user)
    
    @action(detail=True, methods=['post'])
    def toggle_analysis(self, request, pk=None):
        camera = self.get_object()
        camera.analysis_enabled = not camera.analysis_enabled
        camera.save()
        return Response({
            'status': 'success',
            'analysis_enabled': camera.analysis_enabled,
            'message': f"行为分析已{'开启' if camera.analysis_enabled else '关闭'}"
        })
    
    @action(detail=True, methods=['post'])
    def toggle_alerts(self, request, pk=None):
        camera = self.get_object()
        camera.alert_enabled = not camera.alert_enabled
        camera.save()
        return Response({
            'status': 'success',
            'alert_enabled': camera.alert_enabled,
            'message': f"告警推送已{'开启' if camera.alert_enabled else '关闭'}"
        })
    
    @action(detail=True, methods=['post'])
    def ping(self, request, pk=None):
        camera = self.get_object()
        camera.status = 'active'
        camera.last_online_at = timezone.now()
        camera.save()
        return Response({
            'status': 'success',
            'device_status': 'active',
            'last_online_at': camera.last_online_at
        })


class BehaviorTypeViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = BehaviorType.objects.filter(is_active=True)
    serializer_class = BehaviorTypeSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [DjangoFilterBackend, SearchFilter]
    filterset_fields = ['category', 'severity', 'requires_alert']
    search_fields = ['name', 'code', 'description']
    pagination_class = None


class BehaviorAnalysisViewSet(viewsets.ModelViewSet):
    queryset = BehaviorAnalysis.objects.all()
    serializer_class = BehaviorAnalysisSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['behavior_type', 'is_alert_triggered', 'user_verified', 'detection_mode']
    search_fields = ['notes', 'metadata']
    ordering_fields = ['analyzed_at', 'created_at', 'confidence', 'duration_seconds']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(user=user)
    
    @action(detail=False, methods=['get'])
    def my_analyses(self, request):
        queryset = self.get_queryset().filter(user=request.user)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def verify(self, request, pk=None):
        analysis = self.get_object()
        note = request.data.get('note', '')
        analysis.user_verified = True
        analysis.verification_note = note
        analysis.save()
        return Response({
            'status': 'verified',
            'message': '分析记录已验证'
        })


class AlertViewSet(viewsets.ModelViewSet):
    queryset = Alert.objects.all()
    serializer_class = AlertSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status', 'severity', 'behavior_type']
    search_fields = ['title', 'message', 'response_note']
    ordering_fields = ['created_at', 'severity', 'status']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(user=user)
    
    @action(detail=False, methods=['get'])
    def unread(self, request):
        queryset = self.get_queryset().filter(status='new')
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def acknowledge(self, request, pk=None):
        alert = self.get_object()
        alert.status = 'acknowledged'
        alert.acknowledged_at = timezone.now()
        alert.response_note = request.data.get('note', '')
        alert.save()
        return Response({
            'status': 'acknowledged',
            'message': '告警已确认'
        })
    
    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        alert = self.get_object()
        alert.status = 'resolved'
        alert.resolved_at = timezone.now()
        alert.response_note = request.data.get('note', '')
        alert.save()
        return Response({
            'status': 'resolved',
            'message': '告警已解决'
        })
    
    @action(detail=True, methods=['post'])
    def dismiss(self, request, pk=None):
        alert = self.get_object()
        alert.status = 'dismissed'
        alert.response_note = request.data.get('note', '')
        alert.save()
        return Response({
            'status': 'dismissed',
            'message': '告警已忽略'
        })
    
    @action(detail=True, methods=['post'])
    def mark_false(self, request, pk=None):
        alert = self.get_object()
        alert.status = 'false_alarm'
        alert.response_note = request.data.get('note', '')
        alert.save()
        return Response({
            'status': 'false_alarm',
            'message': '已标记为误报'
        })


class HealthReportViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = HealthReport.objects.all()
    serializer_class = HealthReportSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['frequency', 'is_read', 'cat']
    search_fields = ['behavior_summary', 'abnormal_activities', 'recommendations', 'warnings']
    ordering_fields = ['report_date', 'created_at', 'health_score', 'mood_score']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(user=user)
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        report = self.get_object()
        if not report.is_read:
            report.is_read = True
            report.read_at = timezone.now()
            report.save()
        return Response({
            'status': 'success',
            'is_read': True,
            'read_at': report.read_at
        })
    
    @action(detail=False, methods=['get'])
    def unread(self, request):
        queryset = self.get_queryset().filter(is_read=False)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class AnalysisSessionViewSet(viewsets.ModelViewSet):
    queryset = AnalysisSession.objects.all()
    serializer_class = AnalysisSessionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status', 'cat', 'camera']
    search_fields = ['error_message']
    ordering_fields = ['created_at', 'started_at', 'completed_at', 'status']
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return super().get_queryset()
        return super().get_queryset().filter(user=user)
    
    @action(detail=False, methods=['post'])
    def analyze_image(self, request):
        serializer = ImageAnalysisSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            image_file = serializer.validated_data['image']
            cat_id = serializer.validated_data.get('cat_id')
            camera_id = serializer.validated_data.get('camera_id')
            
            import os
            from django.conf import settings
            from django.utils import timezone
            
            session = AnalysisSession.objects.create(
                user=request.user,
                status='processing',
                progress=0,
                started_at=timezone.now()
            )
            
            if cat_id:
                from cats.models import Cat
                try:
                    session.cat = Cat.objects.get(id=cat_id, owner=request.user)
                except Cat.DoesNotExist:
                    pass
            
            if camera_id:
                try:
                    session.camera = CameraDevice.objects.get(id=camera_id, user=request.user)
                except CameraDevice.DoesNotExist:
                    pass
            
            image_path = os.path.join(settings.MEDIA_ROOT, 'analysis_sessions', 'images', f"{session.id}_{image_file.name}")
            os.makedirs(os.path.dirname(image_path), exist_ok=True)
            
            with open(image_path, 'wb+') as f:
                for chunk in image_file.chunks():
                    f.write(chunk)
            
            session.source_image = f"analysis_sessions/images/{session.id}_{image_file.name}"
            session.save()
            
            try:
                results = recognizer.analyze_image(image_path)
                
                session.progress = 100
                session.status = 'completed'
                session.completed_at = timezone.now()
                session.results = results
                session.detection_count = results.get('total_results', 0)
                session.alert_count = len(results.get('alerts', []))
                session.save()
                
                self._save_analysis_results(session, results)
                
                return Response({
                    'session_id': session.id,
                    'status': 'completed',
                    'results': results
                })
                
            except Exception as e:
                session.status = 'failed'
                session.error_message = str(e)
                session.save()
                return Response({
                    'error': str(e),
                    'session_id': session.id
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['post'])
    def analyze_video(self, request):
        serializer = VideoAnalysisSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            video_file = serializer.validated_data['video']
            cat_id = serializer.validated_data.get('cat_id')
            camera_id = serializer.validated_data.get('camera_id')
            
            import os
            from django.conf import settings
            from django.utils import timezone
            
            session = AnalysisSession.objects.create(
                user=request.user,
                status='queued',
                progress=0
            )
            
            if cat_id:
                from cats.models import Cat
                try:
                    session.cat = Cat.objects.get(id=cat_id, owner=request.user)
                except Cat.DoesNotExist:
                    pass
            
            if camera_id:
                try:
                    session.camera = CameraDevice.objects.get(id=camera_id, user=request.user)
                except CameraDevice.DoesNotExist:
                    pass
            
            video_path = os.path.join(settings.MEDIA_ROOT, 'analysis_sessions', 'videos', f"{session.id}_{video_file.name}")
            os.makedirs(os.path.dirname(video_path), exist_ok=True)
            
            with open(video_path, 'wb+') as f:
                for chunk in video_file.chunks():
                    f.write(chunk)
            
            session.source_video = f"analysis_sessions/videos/{session.id}_{video_file.name}"
            session.status = 'processing'
            session.started_at = timezone.now()
            session.save()
            
            try:
                def progress_callback(progress, frame):
                    session.progress = progress
                    session.save(update_fields=['progress'])
                
                results = recognizer.analyze_video(video_path, progress_callback)
                
                session.progress = 100
                session.status = 'completed'
                session.completed_at = timezone.now()
                session.results = results
                session.detection_count = results.get('total_results', 0)
                session.alert_count = len(results.get('alerts', []))
                session.save()
                
                self._save_analysis_results(session, results)
                
                return Response({
                    'session_id': session.id,
                    'status': 'completed',
                    'results': results
                })
                
            except Exception as e:
                session.status = 'failed'
                session.error_message = str(e)
                session.save()
                return Response({
                    'error': str(e),
                    'session_id': session.id
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def _save_analysis_results(self, session, results):
        from django.utils import timezone
        
        behavior_summary = results.get('behavior_summary', {})
        for behavior_code, data in behavior_summary.items():
            try:
                behavior_type, created = BehaviorType.objects.get_or_create(
                    code=behavior_code,
                    defaults={
                        'name': data.get('behavior_info', {}).get('name', behavior_code),
                        'category': data.get('behavior_info', {}).get('category', 'normal'),
                        'severity': data.get('behavior_info', {}).get('severity', 'low'),
                        'requires_alert': data.get('behavior_info', {}).get('severity') in ['high', 'critical']
                    }
                )
                
                analysis = BehaviorAnalysis.objects.create(
                    user=session.user,
                    cat=session.cat,
                    camera=session.camera,
                    behavior_type=behavior_type,
                    confidence=data.get('avg_confidence', 0.5),
                    duration_seconds=results.get('duration_seconds', 0) / max(1, data.get('count', 1)),
                    detection_mode='manual' if session.source_image else 'manual',
                    is_alert_triggered=behavior_type.requires_alert
                )
                
            except Exception as e:
                print(f"Error saving analysis: {e}")
        
        for alert_data in results.get('alerts', []):
            try:
                behavior_code = alert_data.get('behavior_code', 'unknown')
                behavior_type = None
                
                try:
                    behavior_type = BehaviorType.objects.get(code=behavior_code)
                except BehaviorType.DoesNotExist:
                    pass
                
                Alert.objects.create(
                    user=session.user,
                    cat=session.cat,
                    camera=session.camera,
                    behavior_type=behavior_type,
                    title=f"行为告警: {alert_data.get('behavior_name', 'Unknown')}",
                    message=alert_data.get('behavior_name', '检测到潜在异常行为'),
                    severity=alert_data.get('severity', 'medium')
                )
            except Exception as e:
                print(f"Error saving alert: {e}")


class AIDashboardViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def overview(self, request):
        user = request.user
        
        now = timezone.now()
        week_ago = now - timedelta(days=7)
        
        total_analyses = BehaviorAnalysis.objects.filter(user=user).count()
        total_alerts = Alert.objects.filter(user=user).count()
        unread_alerts = Alert.objects.filter(user=user, status='new').count()
        unread_reports = HealthReport.objects.filter(user=user, is_read=False).count()
        
        active_cameras = CameraDevice.objects.filter(user=user, status='active').count()
        total_cameras = CameraDevice.objects.filter(user=user).count()
        
        behavior_distribution = {}
        analyses = BehaviorAnalysis.objects.filter(user=user, analyzed_at__gte=week_ago)
        for analysis in analyses:
            name = analysis.behavior_type.name if analysis.behavior_type else 'Unknown'
            behavior_distribution[name] = behavior_distribution.get(name, 0) + 1
        
        recent_alerts = Alert.objects.filter(user=user)[:5]
        recent_analyses = BehaviorAnalysis.objects.filter(user=user)[:10]
        
        weekly_activity = {}
        for i in range(7):
            day = now - timedelta(days=i)
            day_str = day.strftime('%Y-%m-%d')
            day_analyses = BehaviorAnalysis.objects.filter(
                user=user,
                analyzed_at__date=day.date()
            ).aggregate(total_duration=Sum('duration_seconds'))
            weekly_activity[day_str] = (day_analyses['total_duration'] or 0) / 3600
        
        return Response({
            'statistics': {
                'total_analyses': total_analyses,
                'total_alerts': total_alerts,
                'unread_alerts': unread_alerts,
                'unread_reports': unread_reports,
                'active_cameras': active_cameras,
                'total_cameras': total_cameras,
            },
            'behavior_distribution': behavior_distribution,
            'weekly_activity': weekly_activity,
            'recent_alerts': AlertSerializer(recent_alerts, many=True).data,
            'recent_analyses': BehaviorAnalysisSerializer(recent_analyses, many=True).data,
        })
    
    @action(detail=False, methods=['get'])
    def health_summary(self, request):
        user = request.user
        cat_id = request.query_params.get('cat_id')
        days = int(request.query_params.get('days', 7))
        
        now = timezone.now()
        start_date = now - timedelta(days=days)
        
        analyses = BehaviorAnalysis.objects.filter(
            user=user,
            analyzed_at__gte=start_date
        )
        
        if cat_id:
            analyses = analyses.filter(cat_id=cat_id)
        
        total_duration = analyses.aggregate(total=Sum('duration_seconds'))['total'] or 0
        total_hours = total_duration / 3600
        
        normal_count = analyses.filter(
            behavior_type__category__in=['normal', 'activity', 'emotion']
        ).count()
        abnormal_count = analyses.filter(
            behavior_type__category='abnormal'
        ).count()
        
        alerts = Alert.objects.filter(
            user=user,
            created_at__gte=start_date
        )
        if cat_id:
            alerts = alerts.filter(cat_id=cat_id)
        
        return Response({
            'period_days': days,
            'total_analyses': analyses.count(),
            'total_activity_hours': round(total_hours, 2),
            'normal_behaviors': normal_count,
            'abnormal_behaviors': abnormal_count,
            'alert_count': alerts.count(),
            'critical_alerts': alerts.filter(severity='critical').count(),
        })
