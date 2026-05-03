import cv2
import numpy as np
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime
import os
from django.conf import settings


@dataclass
class BehaviorResult:
    behavior_code: str
    confidence: float
    duration_seconds: float
    bounding_box: Tuple[int, int, int, int]
    timestamp: datetime
    metadata: Dict = None


class CatBehaviorRecognizer:
    BEHAVIOR_MAP = {
        'sleeping': {'name': '睡觉', 'category': 'activity', 'severity': 'low'},
        'resting': {'name': '休息', 'category': 'activity', 'severity': 'low'},
        'walking': {'name': '走路', 'category': 'activity', 'severity': 'low'},
        'running': {'name': '奔跑', 'category': 'activity', 'severity': 'low'},
        'jumping': {'name': '跳跃', 'category': 'activity', 'severity': 'low'},
        'playing': {'name': '玩耍', 'category': 'activity', 'severity': 'low'},
        'grooming': {'name': '理毛', 'category': 'activity', 'severity': 'low'},
        'eating': {'name': '进食', 'category': 'activity', 'severity': 'low'},
        'drinking': {'name': '饮水', 'category': 'activity', 'severity': 'low'},
        
        'scratching': {'name': '抓挠', 'category': 'normal', 'severity': 'low'},
        'stretching': {'name': '伸展', 'category': 'normal', 'severity': 'low'},
        'yawning': {'name': '打哈欠', 'category': 'normal', 'severity': 'low'},
        'purring': {'name': '咕噜声', 'category': 'emotion', 'severity': 'low'},
        'kneading': {'name': '踩奶', 'category': 'emotion', 'severity': 'low'},
        
        'hissing': {'name': '嘶嘶声', 'category': 'emotion', 'severity': 'medium'},
        'growling': {'name': '低吼', 'category': 'emotion', 'severity': 'medium'},
        'tail_flicking': {'name': '摇尾巴', 'category': 'emotion', 'severity': 'medium'},
        'ear_flattening': {'name': '耳朵向后', 'category': 'emotion', 'severity': 'medium'},
        
        'vomiting': {'name': '呕吐', 'category': 'abnormal', 'severity': 'high'},
        'diarrhea': {'name': '腹泻', 'category': 'abnormal', 'severity': 'high'},
        'sneezing': {'name': '频繁打喷嚏', 'category': 'abnormal', 'severity': 'medium'},
        'coughing': {'name': '咳嗽', 'category': 'abnormal', 'severity': 'medium'},
        'limping': {'name': '跛行', 'category': 'abnormal', 'severity': 'high'},
        'seizure': {'name': '抽搐', 'category': 'abnormal', 'severity': 'critical'},
        
        'hiding': {'name': '躲藏', 'category': 'abnormal', 'severity': 'medium'},
        'aggression': {'name': '攻击性', 'category': 'abnormal', 'severity': 'high'},
        'excessive_meowing': {'name': '过度叫', 'category': 'abnormal', 'severity': 'medium'},
        'loss_of_appetite': {'name': '食欲不振', 'category': 'abnormal', 'severity': 'high'},
        'excessive_grooming': {'name': '过度理毛', 'category': 'abnormal', 'severity': 'medium'},
    }
    
    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path
        self.face_cascade = None
        self.body_cascade = None
        self.motion_detector = None
        
        self._load_classifiers()
        self._init_motion_detector()
    
    def _load_classifiers(self):
        try:
            self.face_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + 'haarcascade_frontalcatface.xml'
            )
            self.body_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + 'haarcascade_fullbody.xml'
            )
        except Exception as e:
            print(f"Warning: Could not load cascades: {e}")
    
    def _init_motion_detector(self):
        self.motion_detector = cv2.createBackgroundSubtractorMOG2(
            history=500,
            varThreshold=16,
            detectShadows=True
        )
    
    def detect_cat(self, frame: np.ndarray) -> List[Tuple[int, int, int, int]]:
        if frame is None:
            return []
        
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        cats = []
        
        if self.face_cascade:
            faces = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(30, 30)
            )
            cats.extend(faces)
        
        blurred = cv2.GaussianBlur(gray, (21, 21), 0)
        _, thresh = cv2.threshold(blurred, 50, 255, cv2.THRESH_BINARY)
        
        contours, _ = cv2.findContours(
            thresh.copy(),
            cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE
        )
        
        for contour in contours:
            if cv2.contourArea(contour) < 500:
                continue
            x, y, w, h = cv2.boundingRect(contour)
            if 0.5 < w/h < 2.0:
                cats.append((x, y, w, h))
        
        return self._non_max_suppression(cats)
    
    def _non_max_suppression(self, boxes: List[Tuple], overlap_thresh: float = 0.3) -> List:
        if len(boxes) == 0:
            return []
        
        boxes = np.array(boxes)
        pick = []
        
        x1 = boxes[:, 0]
        y1 = boxes[:, 1]
        x2 = boxes[:, 0] + boxes[:, 2]
        y2 = boxes[:, 1] + boxes[:, 3]
        area = (x2 - x1 + 1) * (y2 - y1 + 1)
        
        idxs = np.argsort(y2)
        
        while len(idxs) > 0:
            last = len(idxs) - 1
            i = idxs[last]
            pick.append(i)
            
            xx1 = np.maximum(x1[i], x1[idxs[:last]])
            yy1 = np.maximum(y1[i], y1[idxs[:last]])
            xx2 = np.minimum(x2[i], x2[idxs[:last]])
            yy2 = np.minimum(y2[i], y2[idxs[:last]])
            
            w = np.maximum(0, xx2 - xx1 + 1)
            h = np.maximum(0, yy2 - yy1 + 1)
            
            overlap = (w * h) / area[idxs[:last]]
            
            idxs = np.delete(idxs, np.concatenate(([last], np.where(overlap > overlap_thresh)[0])))
        
        return [tuple(boxes[i].astype(int)) for i in pick]
    
    def detect_motion(self, frame: np.ndarray) -> Tuple[bool, float, List[Tuple]]:
        if frame is None or self.motion_detector is None:
            return False, 0.0, []
        
        fg_mask = self.motion_detector.apply(frame)
        
        _, thresh = cv2.threshold(fg_mask, 244, 255, cv2.THRESH_BINARY)
        kernel = np.ones((5, 5), np.uint8)
        thresh = cv2.dilate(thresh, kernel, iterations=2)
        
        contours, _ = cv2.findContours(
            thresh.copy(),
            cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE
        )
        
        motion_regions = []
        total_area = 0
        
        for contour in contours:
            if cv2.contourArea(contour) < 500:
                continue
            x, y, w, h = cv2.boundingRect(contour)
            motion_regions.append((x, y, w, h))
            total_area += cv2.contourArea(contour)
        
        frame_area = frame.shape[0] * frame.shape[1]
        motion_ratio = total_area / frame_area if frame_area > 0 else 0
        
        has_motion = len(motion_regions) > 0 and motion_ratio > 0.01
        
        return has_motion, motion_ratio, motion_regions
    
    def analyze_activity_level(self, motion_ratio: float, duration: float) -> Dict:
        if motion_ratio < 0.01:
            return {
                'activity': 'sleeping' if duration > 300 else 'resting',
                'confidence': 0.7 + motion_ratio,
                'description': '猫咪正在休息或睡觉'
            }
        elif motion_ratio < 0.05:
            return {
                'activity': 'walking',
                'confidence': 0.6 + motion_ratio,
                'description': '猫咪正在缓慢活动'
            }
        elif motion_ratio < 0.15:
            return {
                'activity': 'playing',
                'confidence': 0.5 + motion_ratio,
                'description': '猫咪正在玩耍或活跃活动'
            }
        else:
            return {
                'activity': 'running',
                'confidence': 0.4 + motion_ratio,
                'description': '猫咪正在快速奔跑'
            }
    
    def analyze_posture(self, frame: np.ndarray, bbox: Tuple[int, int, int, int]) -> Dict:
        if frame is None or bbox is None:
            return {'posture': 'unknown', 'confidence': 0.0}
        
        x, y, w, h = bbox
        
        aspect_ratio = w / h if h > 0 else 1.0
        
        roi = frame[y:y+h, x:x+w]
        if roi.size == 0:
            return {'posture': 'unknown', 'confidence': 0.0}
        
        gray_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        
        _, binary = cv2.threshold(gray_roi, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        white_pixels = cv2.countNonZero(binary)
        total_pixels = binary.size
        fill_ratio = white_pixels / total_pixels if total_pixels > 0 else 0.5
        
        if aspect_ratio > 2.0:
            return {
                'posture': 'stretching',
                'confidence': 0.7,
                'description': '猫咪可能在伸展身体'
            }
        elif aspect_ratio < 0.8:
            return {
                'posture': 'sitting',
                'confidence': 0.6,
                'description': '猫咪可能坐着'
            }
        elif fill_ratio > 0.7:
            return {
                'posture': 'lying',
                'confidence': 0.7,
                'description': '猫咪可能躺着'
            }
        else:
            return {
                'posture': 'standing',
                'confidence': 0.5,
                'description': '猫咪可能站着'
            }
    
    def detect_abnormal_behavior(self, frame: np.ndarray, motion_ratio: float, 
                                  previous_activities: List[str]) -> Dict:
        abnormal_behaviors = []
        
        if motion_ratio > 0.4:
            abnormal_behaviors.append({
                'behavior': 'agitation',
                'confidence': 0.5 + motion_ratio,
                'description': '猫咪可能处于焦虑或激动状态',
                'severity': 'medium'
            })
        
        if len(previous_activities) >= 10:
            recent_activities = previous_activities[-10:]
            if all(a in ['sleeping', 'resting'] for a in recent_activities):
                abnormal_behaviors.append({
                    'behavior': 'lethargy',
                    'confidence': 0.6,
                    'description': '猫咪长时间不活动，可能存在健康问题',
                    'severity': 'medium'
                })
        
        if frame is not None:
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            
            lower_red1 = np.array([0, 50, 50])
            upper_red1 = np.array([10, 255, 255])
            lower_red2 = np.array([170, 50, 50])
            upper_red2 = np.array([180, 255, 255])
            
            mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
            mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
            red_mask = mask1 + mask2
            
            red_pixels = cv2.countNonZero(red_mask)
            total_pixels = frame.shape[0] * frame.shape[1]
            red_ratio = red_pixels / total_pixels if total_pixels > 0 else 0
            
            if red_ratio > 0.005:
                abnormal_behaviors.append({
                    'behavior': 'possible_blood',
                    'confidence': 0.4 + red_ratio * 10,
                    'description': '检测到红色区域，可能存在出血',
                    'severity': 'critical'
                })
        
        return abnormal_behaviors
    
    def analyze_frame(self, frame: np.ndarray, 
                       previous_activities: List[str] = None) -> List[BehaviorResult]:
        if previous_activities is None:
            previous_activities = []
        
        results = []
        
        has_motion, motion_ratio, motion_regions = self.detect_motion(frame)
        cats = self.detect_cat(frame)
        
        activity = self.analyze_activity_level(motion_ratio, len(previous_activities) * 0.1)
        
        result = BehaviorResult(
            behavior_code=activity['activity'],
            confidence=activity['confidence'],
            duration_seconds=0.1,
            bounding_box=(0, 0, frame.shape[1], frame.shape[0]) if frame is not None else (0, 0, 0, 0),
            timestamp=datetime.now(),
            metadata={'motion_ratio': motion_ratio, 'has_motion': has_motion}
        )
        results.append(result)
        
        for bbox in cats:
            posture = self.analyze_posture(frame, bbox)
            if posture['confidence'] > 0.3:
                results.append(BehaviorResult(
                    behavior_code=posture['posture'],
                    confidence=posture['confidence'],
                    duration_seconds=0.1,
                    bounding_box=bbox,
                    timestamp=datetime.now(),
                    metadata={'posture': posture}
                ))
        
        abnormal_behaviors = self.detect_abnormal_behavior(frame, motion_ratio, previous_activities)
        for ab in abnormal_behaviors:
            results.append(BehaviorResult(
                behavior_code=ab['behavior'],
                confidence=ab['confidence'],
                duration_seconds=0.1,
                bounding_box=(0, 0, frame.shape[1], frame.shape[0]) if frame is not None else (0, 0, 0, 0),
                timestamp=datetime.now(),
                metadata={
                    'description': ab['description'],
                    'severity': ab['severity']
                }
            ))
        
        return results
    
    def analyze_video(self, video_path: str, 
                      output_callback=None) -> Dict:
        if not os.path.exists(video_path):
            return {'error': 'Video file not found', 'status': 'failed'}
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return {'error': 'Could not open video', 'status': 'failed'}
        
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = frame_count / fps if fps > 0 else 0
        
        results = []
        activities = []
        frame_index = 0
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            if frame_index % max(1, int(fps / 2)) == 0:
                frame_results = self.analyze_frame(frame, activities)
                for r in frame_results:
                    r.timestamp = datetime.now()
                results.extend(frame_results)
                
                if frame_results:
                    activities.append(frame_results[0].behavior_code)
            
            frame_index += 1
            
            if output_callback:
                progress = int((frame_index / frame_count) * 100) if frame_count > 0 else 0
                output_callback(progress, frame_index)
        
        cap.release()
        
        behavior_summary = {}
        for result in results:
            code = result.behavior_code
            if code not in behavior_summary:
                behavior_summary[code] = {
                    'count': 0,
                    'total_confidence': 0.0,
                    'behavior_info': self.BEHAVIOR_MAP.get(code, {
                        'name': code,
                        'category': 'unknown',
                        'severity': 'low'
                    })
                }
            behavior_summary[code]['count'] += 1
            behavior_summary[code]['total_confidence'] += result.confidence
        
        for code, data in behavior_summary.items():
            data['avg_confidence'] = data['total_confidence'] / data['count'] if data['count'] > 0 else 0
        
        alerts = []
        for result in results:
            behavior_info = self.BEHAVIOR_MAP.get(result.behavior_code, {})
            if behavior_info.get('severity') in ['high', 'critical']:
                alerts.append({
                    'behavior_code': result.behavior_code,
                    'behavior_name': behavior_info.get('name', result.behavior_code),
                    'confidence': result.confidence,
                    'severity': behavior_info.get('severity', 'low'),
                    'timestamp': result.timestamp.isoformat() if result.timestamp else None
                })
        
        return {
            'status': 'completed',
            'total_frames': frame_count,
            'duration_seconds': duration,
            'behavior_summary': behavior_summary,
            'alerts': alerts,
            'total_results': len(results)
        }
    
    def analyze_image(self, image_path: str) -> Dict:
        if not os.path.exists(image_path):
            return {'error': 'Image file not found', 'status': 'failed'}
        
        frame = cv2.imread(image_path)
        if frame is None:
            return {'error': 'Could not read image', 'status': 'failed'}
        
        results = self.analyze_frame(frame)
        
        behavior_summary = {}
        for result in results:
            code = result.behavior_code
            if code not in behavior_summary:
                behavior_summary[code] = {
                    'count': 0,
                    'total_confidence': 0.0,
                    'behavior_info': self.BEHAVIOR_MAP.get(code, {
                        'name': code,
                        'category': 'unknown',
                        'severity': 'low'
                    })
                }
            behavior_summary[code]['count'] += 1
            behavior_summary[code]['total_confidence'] += result.confidence
        
        for code, data in behavior_summary.items():
            data['avg_confidence'] = data['total_confidence'] / data['count'] if data['count'] > 0 else 0
        
        alerts = []
        for result in results:
            behavior_info = self.BEHAVIOR_MAP.get(result.behavior_code, {})
            if behavior_info.get('severity') in ['high', 'critical']:
                alerts.append({
                    'behavior_code': result.behavior_code,
                    'behavior_name': behavior_info.get('name', result.behavior_code),
                    'confidence': result.confidence,
                    'severity': behavior_info.get('severity', 'low'),
                    'timestamp': result.timestamp.isoformat() if result.timestamp else None
                })
        
        return {
            'status': 'completed',
            'behavior_summary': behavior_summary,
            'alerts': alerts,
            'total_results': len(results)
        }


recognizer = CatBehaviorRecognizer()
