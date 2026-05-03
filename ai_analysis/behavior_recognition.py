import cv2
import numpy as np
from typing import Dict, List, Tuple, Optional, Deque
from dataclasses import dataclass, field
from datetime import datetime
import os
from django.conf import settings
from collections import deque


@dataclass
class OpticalFlowFeatures:
    magnitude_mean: float = 0.0
    magnitude_std: float = 0.0
    angle_mean: float = 0.0
    angle_std: float = 0.0
    dominant_direction: float = 0.0
    motion_intensity: float = 0.0
    cyclic_pattern_score: float = 0.0
    local_motion_regions: List[Tuple[int, int, int, int]] = field(default_factory=list)
    flow_vectors: np.ndarray = None


@dataclass 
class HOGFeatures:
    descriptor: np.ndarray = None
    gradient_magnitude_mean: float = 0.0
    dominant_orientation: float = 0.0
    texture_complexity: float = 0.0
    shape_compactness: float = 0.0
    aspect_ratio: float = 0.0
    edge_density: float = 0.0


@dataclass
class BehaviorResult:
    behavior_code: str
    confidence: float
    duration_seconds: float
    bounding_box: Tuple[int, int, int, int]
    timestamp: datetime
    metadata: Dict = None


@dataclass
class TrackedObject:
    id: int
    bbox: Tuple[int, int, int, int]
    centroid: Tuple[float, float]
    history: Deque[Tuple[int, int, int, int]] = None
    motion_history: Deque[OpticalFlowFeatures] = None
    age: int = 0
    missed_frames: int = 0
    
    def __post_init__(self):
        if self.history is None:
            self.history = deque(maxlen=30)
        if self.motion_history is None:
            self.motion_history = deque(maxlen=30)


class AdvancedCatBehaviorRecognizer:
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
        
        'agitation': {'name': '烦躁不安', 'category': 'abnormal', 'severity': 'medium'},
        'lethargy': {'name': '嗜睡', 'category': 'abnormal', 'severity': 'medium'},
    }
    
    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path
        self.face_cascade = None
        self.body_cascade = None
        self.motion_detector = None
        
        self.prev_gray = None
        self.prev_flow = None
        
        self.tracked_objects: Dict[int, TrackedObject] = {}
        self.next_object_id = 0
        
        self.frame_buffer: Deque[np.ndarray] = deque(maxlen=10)
        self.flow_buffer: Deque[np.ndarray] = deque(maxlen=10)
        
        self.hog_descriptor = None
        
        self._load_classifiers()
        self._init_motion_detector()
        self._init_hog()
    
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
    
    def _init_hog(self):
        win_size = (64, 128)
        block_size = (16, 16)
        block_stride = (8, 8)
        cell_size = (8, 8)
        nbins = 9
        
        self.hog_descriptor = cv2.HOGDescriptor(
            win_size, block_size, block_stride, cell_size, nbins
        )
    
    def extract_optical_flow(self, current_frame: np.ndarray, 
                              prev_frame: Optional[np.ndarray] = None) -> Tuple[OpticalFlowFeatures, np.ndarray]:
        if current_frame is None:
            return OpticalFlowFeatures(), None
        
        current_gray = cv2.cvtColor(current_frame, cv2.COLOR_BGR2GRAY)
        
        if prev_frame is None:
            if self.prev_gray is None:
                self.prev_gray = current_gray.copy()
                return OpticalFlowFeatures(), None
            prev_gray = self.prev_gray
        else:
            prev_gray = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)
        
        try:
            flow = cv2.calcOpticalFlowFarneback(
                prev_gray, current_gray,
                None,
                pyr_scale=0.5,
                levels=3,
                winsize=15,
                iterations=3,
                poly_n=5,
                poly_sigma=1.2,
                flags=0
            )
            
            self.prev_gray = current_gray.copy()
            self.prev_flow = flow
            
            magnitude, angle = cv2.cartToPolar(flow[..., 0], flow[..., 1])
            
            magnitude_mean = np.mean(magnitude)
            magnitude_std = np.std(magnitude)
            angle_mean = np.mean(angle)
            angle_std = np.std(angle)
            
            hist, bins = np.histogram(angle.flatten(), bins=36, range=(0, 2*np.pi))
            dominant_direction = bins[np.argmax(hist)]
            
            motion_intensity = magnitude_mean * (1 + magnitude_std)
            
            cyclic_pattern_score = self._analyze_cyclic_motion(magnitude, angle)
            
            local_motion_regions = self._detect_local_motion_regions(magnitude, threshold=1.0)
            
            features = OpticalFlowFeatures(
                magnitude_mean=magnitude_mean,
                magnitude_std=magnitude_std,
                angle_mean=angle_mean,
                angle_std=angle_std,
                dominant_direction=float(dominant_direction),
                motion_intensity=float(motion_intensity),
                cyclic_pattern_score=float(cyclic_pattern_score),
                local_motion_regions=local_motion_regions,
                flow_vectors=flow
            )
            
            return features, flow
            
        except Exception as e:
            print(f"Optical flow calculation error: {e}")
            return OpticalFlowFeatures(), None
    
    def _analyze_cyclic_motion(self, magnitude: np.ndarray, angle: np.ndarray) -> float:
        if magnitude is None or magnitude.size == 0:
            return 0.0
        
        if len(self.flow_buffer) < 3:
            return 0.0
        
        cyclic_score = 0.0
        
        non_zero_mag = magnitude[magnitude > 0.1]
        if len(non_zero_mag) > 100:
            mag_std = np.std(non_zero_mag)
            mag_mean = np.mean(non_zero_mag)
            
            if mag_mean > 0:
                cv = mag_std / mag_mean
                
                if 0.3 < cv < 0.8:
                    cyclic_score += 0.3
        
        angle_diff = np.abs(np.diff(angle.flatten()))
        angle_diff = angle_diff[angle_diff > 0.1]
        if len(angle_diff) > 10:
            angle_pattern = np.std(angle_diff)
            if 0.5 < angle_pattern < 2.0:
                cyclic_score += 0.2
        
        if len(self.flow_buffer) >= 5:
            recent_flows = list(self.flow_buffer)[-5:]
            mag_means = [np.mean(np.abs(f)) for f in recent_flows if f is not None]
            
            if len(mag_means) >= 3:
                mag_means = np.array(mag_means)
                peaks = (mag_means[1:-1] > mag_means[:-2]) & (mag_means[1:-1] > mag_means[2:])
                if np.sum(peaks) >= 2:
                    cyclic_score += 0.3
        
        return min(1.0, cyclic_score)
    
    def _detect_local_motion_regions(self, magnitude: np.ndarray, 
                                        threshold: float = 1.0) -> List[Tuple[int, int, int, int]]:
        regions = []
        
        if magnitude is None or magnitude.size == 0:
            return regions
        
        _, binary = cv2.threshold(magnitude, threshold, 255, cv2.THRESH_BINARY)
        binary = binary.astype(np.uint8)
        
        kernel = np.ones((5, 5), np.uint8)
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
        
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            if cv2.contourArea(contour) > 100:
                x, y, w, h = cv2.boundingRect(contour)
                regions.append((x, y, w, h))
        
        return regions
    
    def extract_hog_features(self, image: np.ndarray, 
                              bbox: Optional[Tuple[int, int, int, int]] = None) -> HOGFeatures:
        if image is None or image.size == 0:
            return HOGFeatures()
        
        if bbox is not None:
            x, y, w, h = bbox
            if x >= 0 and y >= 0 and x + w <= image.shape[1] and y + h <= image.shape[0]:
                roi = image[y:y+h, x:x+w]
            else:
                roi = image
        else:
            roi = image
        
        if roi.size == 0:
            return HOGFeatures()
        
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        
        resized = cv2.resize(gray, (64, 128))
        
        try:
            descriptor = self.hog_descriptor.compute(resized)
        except Exception as e:
            descriptor = np.zeros(3780)
            print(f"HOG computation error: {e}")
        
        grad_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
        grad_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
        
        grad_mag = np.sqrt(grad_x**2 + grad_y**2)
        grad_angle = np.arctan2(grad_y, grad_x)
        
        gradient_magnitude_mean = float(np.mean(grad_mag))
        
        angle_hist, _ = np.histogram(grad_angle.flatten(), bins=9, range=(-np.pi, np.pi))
        dominant_orientation = float(np.argmax(angle_hist) * (2 * np.pi / 9) - np.pi)
        
        texture_complexity = float(np.std(grad_mag) / (np.mean(grad_mag) + 1e-6))
        
        h, w = gray.shape[:2]
        aspect_ratio = float(w / h) if h > 0 else 1.0
        
        edges = cv2.Canny(gray, 50, 150)
        edge_density = float(np.sum(edges > 0) / edges.size)
        
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        shape_compactness = 0.5
        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest_contour)
            perimeter = cv2.arcLength(largest_contour, True)
            if perimeter > 0:
                shape_compactness = float(4 * np.pi * area / (perimeter ** 2))
        
        return HOGFeatures(
            descriptor=descriptor,
            gradient_magnitude_mean=gradient_magnitude_mean,
            dominant_orientation=dominant_orientation,
            texture_complexity=texture_complexity,
            shape_compactness=shape_compactness,
            aspect_ratio=aspect_ratio,
            edge_density=edge_density
        )
    
    def _non_max_suppression(self, boxes: List[Tuple], 
                              scores: Optional[List[float]] = None,
                              overlap_thresh: float = 0.3,
                              use_area_weighted: bool = True) -> List[Tuple]:
        if len(boxes) == 0:
            return []
        
        boxes = np.array(boxes)
        
        if scores is None:
            scores = [1.0] * len(boxes)
        scores = np.array(scores)
        
        x1 = boxes[:, 0]
        y1 = boxes[:, 1]
        x2 = boxes[:, 0] + boxes[:, 2]
        y2 = boxes[:, 1] + boxes[:, 3]
        
        area = (x2 - x1 + 1) * (y2 - y1 + 1)
        
        if use_area_weighted:
            normalized_scores = scores * (1 + np.log(area + 1) / 10)
            idxs = np.argsort(normalized_scores)
        else:
            idxs = np.argsort(scores)
        
        pick = []
        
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
            
            intersection = w * h
            
            iou = intersection / (area[i] + area[idxs[:last]] - intersection)
            
            min_area = np.minimum(area[i], area[idxs[:last]])
            iom = intersection / min_area
            
            aspect_ratios_i = (x2[i] - x1[i]) / (y2[i] - y1[i] + 1e-6)
            aspect_ratios_others = (x2[idxs[:last]] - x1[idxs[:last]]) / (y2[idxs[:last]] - y1[idxs[:last]] + 1e-6)
            aspect_ratio_diff = np.abs(aspect_ratios_i - aspect_ratios_others)
            
            similar_aspect = aspect_ratio_diff < 0.5
            
            to_remove = (iou > overlap_thresh) | (iom > 0.5) | (similar_aspect & (iou > 0.2))
            
            idxs = np.delete(idxs, np.concatenate(([last], np.where(to_remove)[0])))
        
        return [tuple(boxes[i].astype(int)) for i in pick]
    
    def _weighted_box_fusion(self, boxes: List[Tuple], 
                              scores: List[float],
                              iou_threshold: float = 0.5) -> List[Tuple]:
        if len(boxes) == 0:
            return []
        
        boxes = np.array(boxes)
        scores = np.array(scores)
        
        x1 = boxes[:, 0]
        y1 = boxes[:, 1]
        x2 = boxes[:, 0] + boxes[:, 2]
        y2 = boxes[:, 1] + boxes[:, 3]
        
        area = (x2 - x1 + 1) * (y2 - y1 + 1)
        
        idxs = np.argsort(scores)[::-1]
        
        fused_boxes = []
        
        while len(idxs) > 0:
            i = idxs[0]
            
            xx1 = np.maximum(x1[i], x1[idxs])
            yy1 = np.maximum(y1[i], y1[idxs])
            xx2 = np.minimum(x2[i], x2[idxs])
            yy2 = np.minimum(y2[i], y2[idxs])
            
            w = np.maximum(0, xx2 - xx1 + 1)
            h = np.maximum(0, yy2 - yy1 + 1)
            
            iou = (w * h) / (area[i] + area[idxs] - w * h + 1e-6)
            
            matched = idxs[iou > iou_threshold]
            
            if len(matched) > 1:
                matched_scores = scores[matched]
                total_score = np.sum(matched_scores)
                
                weighted_x1 = np.sum(x1[matched] * matched_scores) / total_score
                weighted_y1 = np.sum(y1[matched] * matched_scores) / total_score
                weighted_x2 = np.sum(x2[matched] * matched_scores) / total_score
                weighted_y2 = np.sum(y2[matched] * matched_scores) / total_score
                
                fused_box = (
                    int(weighted_x1),
                    int(weighted_y1),
                    int(weighted_x2 - weighted_x1),
                    int(weighted_y2 - weighted_y1)
                )
            else:
                fused_box = tuple(boxes[i].astype(int))
            
            fused_boxes.append(fused_box)
            
            idxs = idxs[iou <= iou_threshold]
        
        return fused_boxes
    
    def detect_cat(self, frame: np.ndarray) -> List[Tuple[int, int, int, int]]:
        if frame is None:
            return []
        
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        all_detections = []
        detection_scores = []
        
        if self.face_cascade:
            faces = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(30, 30)
            )
            for (x, y, w, h) in faces:
                all_detections.append((x, y, w, h))
                detection_scores.append(0.9)
        
        blurred = cv2.GaussianBlur(gray, (21, 21), 0)
        
        _, binary_otsu = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        
        kernel = np.ones((7, 7), np.uint8)
        binary_otsu = cv2.morphologyEx(binary_otsu, cv2.MORPH_CLOSE, kernel)
        binary_otsu = cv2.morphologyEx(binary_otsu, cv2.MORPH_OPEN, kernel)
        
        contours, _ = cv2.findContours(
            binary_otsu.copy(),
            cv2.RETR_EXTERNAL,
            cv2.CHAIN_APPROX_SIMPLE
        )
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < 500:
                continue
            
            x, y, w, h = cv2.boundingRect(contour)
            
            aspect_ratio = w / h
            if 0.3 < aspect_ratio < 3.0:
                hull = cv2.convexHull(contour)
                hull_area = cv2.contourArea(hull)
                solidity = area / hull_area if hull_area > 0 else 0
                
                if solidity > 0.5:
                    all_detections.append((x, y, w, h))
                    
                    score = 0.5 + solidity * 0.3
                    if 0.8 < aspect_ratio < 1.5:
                        score += 0.1
                    detection_scores.append(score)
        
        if self.motion_detector:
            fg_mask = self.motion_detector.apply(frame)
            _, motion_binary = cv2.threshold(fg_mask, 244, 255, cv2.THRESH_BINARY)
            motion_binary = cv2.dilate(motion_binary, np.ones((5, 5), np.uint8), iterations=2)
            
            motion_contours, _ = cv2.findContours(
                motion_binary.copy(),
                cv2.RETR_EXTERNAL,
                cv2.CHAIN_APPROX_SIMPLE
            )
            
            for contour in motion_contours:
                area = cv2.contourArea(contour)
                if area < 800:
                    continue
                
                x, y, w, h = cv2.boundingRect(contour)
                all_detections.append((x, y, w, h))
                detection_scores.append(0.7)
        
        if len(all_detections) > 0:
            nms_boxes = self._non_max_suppression(
                all_detections, 
                detection_scores,
                overlap_thresh=0.3,
                use_area_weighted=True
            )
            
            fused_boxes = self._weighted_box_fusion(
                nms_boxes,
                [1.0] * len(nms_boxes),
                iou_threshold=0.4
            )
            
            return fused_boxes
        
        return []
    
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
        
        has_motion = len(motion_regions) > 0 and motion_ratio > 0.005
        
        return has_motion, motion_ratio, motion_regions
    
    def analyze_posture(self, frame: np.ndarray, 
                        bbox: Tuple[int, int, int, int],
                        flow_features: Optional[OpticalFlowFeatures] = None,
                        hog_features: Optional[HOGFeatures] = None) -> Dict:
        if frame is None or bbox is None:
            return {'posture': 'unknown', 'confidence': 0.0, 'description': '无法分析'}
        
        if hog_features is None:
            hog_features = self.extract_hog_features(frame, bbox)
        
        if flow_features is None:
            flow_features = OpticalFlowFeatures()
        
        x, y, w, h = bbox
        aspect_ratio = w / h if h > 0 else 1.0
        
        is_moving = flow_features.motion_intensity > 0.5
        has_cyclic_motion = flow_features.cyclic_pattern_score > 0.4
        
        posture_scores = {
            'standing': 0.0,
            'sitting': 0.0,
            'lying': 0.0,
            'stretching': 0.0,
            'crouching': 0.0,
        }
        
        if 0.8 <= aspect_ratio <= 1.5:
            posture_scores['standing'] += 0.3
            posture_scores['sitting'] += 0.2
        
        if aspect_ratio < 0.8:
            posture_scores['sitting'] += 0.4
            posture_scores['crouching'] += 0.3
        
        if aspect_ratio > 1.5:
            posture_scores['lying'] += 0.4
            posture_scores['stretching'] += 0.3
        
        if hog_features.edge_density < 0.05:
            posture_scores['lying'] += 0.2
        
        if 0.05 <= hog_features.edge_density <= 0.15:
            posture_scores['standing'] += 0.15
            posture_scores['sitting'] += 0.15
        
        if hog_features.edge_density > 0.15:
            posture_scores['crouching'] += 0.2
        
        if 0.2 <= hog_features.shape_compactness <= 0.6:
            posture_scores['lying'] += 0.15
        
        if hog_features.shape_compactness > 0.6:
            posture_scores['crouching'] += 0.2
            posture_scores['sitting'] += 0.1
        
        if is_moving:
            if aspect_ratio > 1.2:
                posture_scores['stretching'] += 0.3
            elif flow_features.magnitude_std < 2.0:
                posture_scores['standing'] += 0.1
        else:
            posture_scores['lying'] += 0.25
            posture_scores['sitting'] += 0.2
        
        if has_cyclic_motion and flow_features.magnitude_mean < 3.0:
            posture_scores['sitting'] += 0.1
            posture_scores['lying'] += 0.1
        
        best_posture = max(posture_scores, key=posture_scores.get)
        best_score = posture_scores[best_posture]
        
        total_score = sum(posture_scores.values())
        if total_score > 0:
            confidence = best_score / total_score
        else:
            confidence = 0.3
        
        descriptions = {
            'standing': '猫咪正站着',
            'sitting': '猫咪正坐着',
            'lying': '猫咪正躺着',
            'stretching': '猫咪正在伸展身体',
            'crouching': '猫咪正蹲伏着',
        }
        
        return {
            'posture': best_posture,
            'confidence': min(1.0, confidence + 0.2),
            'description': descriptions.get(best_posture, '未知姿势'),
            'scores': posture_scores,
            'hog_features': {
                'aspect_ratio': aspect_ratio,
                'edge_density': hog_features.edge_density,
                'shape_compactness': hog_features.shape_compactness,
            },
            'flow_features': {
                'is_moving': is_moving,
                'motion_intensity': flow_features.motion_intensity,
                'cyclic_pattern': flow_features.cyclic_pattern_score,
            }
        }
    
    def _recognize_specific_behavior(self, frame: np.ndarray,
                                      bbox: Tuple[int, int, int, int],
                                      flow_features: OpticalFlowFeatures,
                                      hog_features: HOGFeatures,
                                      historical_flows: Deque[OpticalFlowFeatures]) -> List[Dict]:
        detected_behaviors = []
        
        is_moving = flow_features.motion_intensity > 0.3
        has_cyclic_motion = flow_features.cyclic_pattern_score > 0.3
        
        local_motion_count = len(flow_features.local_motion_regions)
        
        if has_cyclic_motion and 0.5 < flow_features.magnitude_mean < 5.0:
            if local_motion_count >= 1 and local_motion_count <= 3:
                if len(historical_flows) >= 5:
                    recent_cyclic = sum(1 for f in historical_flows if f.cyclic_pattern_score > 0.3)
                    
                    if recent_cyclic >= 3:
                        if flow_features.magnitude_std < 1.5:
                            detected_behaviors.append({
                                'behavior': 'grooming',
                                'confidence': 0.6 + min(0.2, flow_features.cyclic_pattern_score),
                                'description': '猫咪可能正在理毛',
                                'evidence': {
                                    'cyclic_score': flow_features.cyclic_pattern_score,
                                    'motion_magnitude': flow_features.magnitude_mean,
                                    'consistent_frames': recent_cyclic,
                                }
                            })
                        
                        elif flow_features.magnitude_std > 1.0 and flow_features.magnitude_mean < 2.0:
                            detected_behaviors.append({
                                'behavior': 'kneading',
                                'confidence': 0.55 + min(0.2, flow_features.cyclic_pattern_score),
                                'description': '猫咪可能正在踩奶',
                                'evidence': {
                                    'cyclic_score': flow_features.cyclic_pattern_score,
                                    'motion_magnitude': flow_features.magnitude_mean,
                                    'consistent_frames': recent_cyclic,
                                }
                            })
        
        if is_moving and flow_features.magnitude_mean > 2.0:
            if flow_features.magnitude_std > 1.0:
                detected_behaviors.append({
                    'behavior': 'scratching',
                    'confidence': 0.5 + min(0.2, flow_features.magnitude_mean / 10),
                    'description': '猫咪可能正在抓挠',
                    'evidence': {
                        'motion_intensity': flow_features.motion_intensity,
                        'local_regions': local_motion_count,
                    }
                })
        
        if flow_features.magnitude_mean > 5.0:
            if len(historical_flows) >= 3:
                increasing = True
                for i in range(1, min(3, len(historical_flows))):
                    if historical_flows[-i].magnitude_mean <= historical_flows[-i-1].magnitude_mean:
                        increasing = False
                        break
                
                if increasing or flow_features.magnitude_mean > 10.0:
                    detected_behaviors.append({
                        'behavior': 'running',
                        'confidence': min(0.9, 0.4 + flow_features.magnitude_mean / 20),
                        'description': '猫咪正在快速移动',
                        'evidence': {
                            'motion_magnitude': flow_features.magnitude_mean,
                            'increasing': increasing,
                        }
                    })
        
        if flow_features.magnitude_mean < 0.3 and len(historical_flows) >= 10:
            low_motion_count = sum(1 for f in historical_flows if f.magnitude_mean < 0.5)
            
            if low_motion_count >= 8:
                detected_behaviors.append({
                    'behavior': 'sleeping' if low_motion_count >= 10 else 'resting',
                    'confidence': 0.6 + min(0.3, low_motion_count / 15),
                    'description': '猫咪正在休息或睡觉',
                    'evidence': {
                        'consecutive_low_motion': low_motion_count,
                        'current_magnitude': flow_features.magnitude_mean,
                    }
                })
        
        if is_moving and flow_features.angle_std > 1.0:
            if local_motion_count >= 2:
                detected_behaviors.append({
                    'behavior': 'playing',
                    'confidence': 0.5 + min(0.25, flow_features.motion_intensity / 5),
                    'description': '猫咪可能正在玩耍',
                    'evidence': {
                        'motion_intensity': flow_features.motion_intensity,
                        'angle_variation': flow_features.angle_std,
                        'local_regions': local_motion_count,
                    }
                })
        
        return detected_behaviors
    
    def detect_abnormal_behavior(self, frame: np.ndarray, 
                                   flow_features: OpticalFlowFeatures,
                                   previous_activities: List[str],
                                   historical_flows: Deque[OpticalFlowFeatures]) -> List[Dict]:
        abnormal_behaviors = []
        
        if flow_features.magnitude_mean > 8.0 and flow_features.magnitude_std > 3.0:
            if len(historical_flows) >= 3:
                sudden_spike = True
                for f in list(historical_flows)[-3:]:
                    if f.magnitude_mean > 5.0:
                        sudden_spike = False
                        break
                
                if sudden_spike:
                    abnormal_behaviors.append({
                        'behavior': 'agitation',
                        'confidence': min(0.85, 0.5 + flow_features.magnitude_mean / 20),
                        'description': '猫咪表现出突然的烦躁不安',
                        'severity': 'medium',
                        'evidence': {
                            'motion_magnitude': flow_features.magnitude_mean,
                            'motion_std': flow_features.magnitude_std,
                            'sudden_spike': sudden_spike,
                        }
                    })
        
        if len(previous_activities) >= 15:
            recent_activities = previous_activities[-15:]
            inactive_count = sum(1 for a in recent_activities if a in ['sleeping', 'resting', 'lying'])
            
            if inactive_count >= 12:
                abnormal_behaviors.append({
                    'behavior': 'lethargy',
                    'confidence': 0.5 + min(0.25, inactive_count / 20),
                    'description': '猫咪长时间不活动，可能存在嗜睡问题',
                    'severity': 'medium',
                    'evidence': {
                        'inactive_frame_count': inactive_count,
                        'total_frames': len(recent_activities),
                    }
                })
        
        if flow_features.cyclic_pattern_score > 0.5:
            if len(historical_flows) >= 20:
                excessive_cyclic = sum(1 for f in historical_flows if f.cyclic_pattern_score > 0.4)
                
                if excessive_cyclic >= 15:
                    if flow_features.magnitude_mean < 3.0:
                        abnormal_behaviors.append({
                            'behavior': 'excessive_grooming',
                            'confidence': 0.5 + min(0.3, excessive_cyclic / 25),
                            'description': '猫咪可能正在过度理毛',
                            'severity': 'medium',
                            'evidence': {
                                'cyclic_frame_count': excessive_cyclic,
                                'motion_magnitude': flow_features.magnitude_mean,
                            }
                        })
        
        if len(historical_flows) >= 10:
            erratic_count = 0
            for i in range(1, len(historical_flows)):
                prev = historical_flows[i-1]
                curr = historical_flows[i]
                if abs(curr.magnitude_mean - prev.magnitude_mean) > 5.0:
                    erratic_count += 1
            
            if erratic_count >= 5:
                abnormal_behaviors.append({
                    'behavior': 'agitation',
                    'confidence': 0.55 + min(0.25, erratic_count / 10),
                    'description': '猫咪运动模式不稳定，可能处于焦虑状态',
                    'severity': 'medium',
                    'evidence': {
                        'erratic_transitions': erratic_count,
                    }
                })
        
        if len(historical_flows) >= 5:
            motion_decreasing = True
            for i in range(1, min(5, len(historical_flows))):
                if historical_flows[-i].magnitude_mean < historical_flows[-i-1].magnitude_mean:
                    motion_decreasing = False
                    break
            
            if motion_decreasing and flow_features.magnitude_mean < 0.1:
                if len(previous_activities) >= 5:
                    was_active = any(a in ['walking', 'running', 'playing'] for a in previous_activities[-5:])
                    
                    if was_active:
                        abnormal_behaviors.append({
                            'behavior': 'loss_of_appetite',
                            'confidence': 0.45,
                            'description': '猫咪从活跃突然变得不活动，需要关注',
                            'severity': 'high',
                            'evidence': {
                                'was_active': was_active,
                                'current_magnitude': flow_features.magnitude_mean,
                            }
                        })
        
        return abnormal_behaviors
    
    def analyze_frame(self, frame: np.ndarray, 
                       previous_activities: List[str] = None) -> List[BehaviorResult]:
        if previous_activities is None:
            previous_activities = []
        
        results = []
        
        has_motion, motion_ratio, motion_regions = self.detect_motion(frame)
        
        flow_features, flow = self.extract_optical_flow(frame)
        
        if flow is not None:
            self.flow_buffer.append(flow)
        
        cats = self.detect_cat(frame)
        
        activity = self.analyze_activity_level(flow_features, len(previous_activities) * 0.1)
        
        result = BehaviorResult(
            behavior_code=activity['activity'],
            confidence=activity['confidence'],
            duration_seconds=0.1,
            bounding_box=(0, 0, frame.shape[1], frame.shape[0]) if frame is not None else (0, 0, 0, 0),
            timestamp=datetime.now(),
            metadata={
                'motion_ratio': motion_ratio,
                'has_motion': has_motion,
                'flow_features': {
                    'magnitude_mean': flow_features.magnitude_mean,
                    'magnitude_std': flow_features.magnitude_std,
                    'motion_intensity': flow_features.motion_intensity,
                    'cyclic_pattern_score': flow_features.cyclic_pattern_score,
                }
            }
        )
        results.append(result)
        
        for bbox in cats:
            hog_features = self.extract_hog_features(frame, bbox)
            
            posture = self.analyze_posture(
                frame, bbox, 
                flow_features=flow_features,
                hog_features=hog_features
            )
            
            if posture['confidence'] > 0.4:
                results.append(BehaviorResult(
                    behavior_code=posture['posture'],
                    confidence=posture['confidence'],
                    duration_seconds=0.1,
                    bounding_box=bbox,
                    timestamp=datetime.now(),
                    metadata={'posture': posture}
                ))
            
            historical_flows: Deque[OpticalFlowFeatures] = deque(maxlen=30)
            for cat_id, tracked in self.tracked_objects.items():
                if tracked.bbox == bbox:
                    historical_flows = tracked.motion_history
                    break
            
            specific_behaviors = self._recognize_specific_behavior(
                frame, bbox, flow_features, hog_features, historical_flows
            )
            
            for behavior in specific_behaviors:
                results.append(BehaviorResult(
                    behavior_code=behavior['behavior'],
                    confidence=behavior['confidence'],
                    duration_seconds=0.1,
                    bounding_box=bbox,
                    timestamp=datetime.now(),
                    metadata={
                        'description': behavior['description'],
                        'evidence': behavior.get('evidence', {}),
                    }
                ))
        
        historical_flows_global: Deque[OpticalFlowFeatures] = deque(maxlen=30)
        
        abnormal_behaviors = self.detect_abnormal_behavior(
            frame, flow_features, previous_activities, historical_flows_global
        )
        
        for ab in abnormal_behaviors:
            results.append(BehaviorResult(
                behavior_code=ab['behavior'],
                confidence=ab['confidence'],
                duration_seconds=0.1,
                bounding_box=(0, 0, frame.shape[1], frame.shape[0]) if frame is not None else (0, 0, 0, 0),
                timestamp=datetime.now(),
                metadata={
                    'description': ab['description'],
                    'severity': ab['severity'],
                    'evidence': ab.get('evidence', {}),
                }
            ))
        
        return results
    
    def analyze_activity_level(self, flow_features: OpticalFlowFeatures, duration: float) -> Dict:
        magnitude = flow_features.magnitude_mean
        cyclic_score = flow_features.cyclic_pattern_score
        
        if magnitude < 0.2:
            if cyclic_score > 0.2:
                return {
                    'activity': 'grooming',
                    'confidence': 0.55 + cyclic_score * 0.2,
                    'description': '猫咪可能正在理毛或进行轻微活动'
                }
            elif duration > 300:
                return {
                    'activity': 'sleeping',
                    'confidence': 0.7,
                    'description': '猫咪正在睡觉'
                }
            else:
                return {
                    'activity': 'resting',
                    'confidence': 0.65,
                    'description': '猫咪正在休息'
                }
        elif magnitude < 1.0:
            if cyclic_score > 0.3:
                return {
                    'activity': 'kneading',
                    'confidence': 0.5 + cyclic_score * 0.3,
                    'description': '猫咪可能正在踩奶'
                }
            else:
                return {
                    'activity': 'walking',
                    'confidence': 0.55 + magnitude * 0.1,
                    'description': '猫咪正在缓慢活动'
                }
        elif magnitude < 3.0:
            if flow_features.magnitude_std > 1.0:
                return {
                    'activity': 'playing',
                    'confidence': 0.55 + min(0.2, magnitude / 10),
                    'description': '猫咪正在玩耍或活跃活动'
                }
            else:
                return {
                    'activity': 'walking',
                    'confidence': 0.6,
                    'description': '猫咪正在走动'
                }
        elif magnitude < 8.0:
            return {
                'activity': 'running',
                'confidence': 0.5 + min(0.3, magnitude / 20),
                'description': '猫咪正在快速奔跑'
            }
        else:
            return {
                'activity': 'playing',
                'confidence': 0.6,
                'description': '猫咪正在高度活跃地玩耍'
            }
    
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
        
        self.prev_gray = None
        self.flow_buffer.clear()
        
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
        
        self.prev_gray = None
        self.flow_buffer.clear()
        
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


recognizer = AdvancedCatBehaviorRecognizer()
