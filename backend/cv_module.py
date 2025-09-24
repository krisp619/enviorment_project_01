import cv2
import numpy as np
from typing import Dict, Any, Tuple, Optional
import logging
from datetime import datetime
from collections import deque
import threading

logger = logging.getLogger(__name__)

class FrameBuffer:
    """Thread-safe buffer for storing previous frames for motion analysis"""
    def __init__(self, max_frames: int = 5):
        self._buffer = deque(maxlen=max_frames)
        self._lock = threading.Lock()

    def add_frame(self, frame: np.ndarray):
        with self._lock:
            self._buffer.append(frame)

    def get_frames(self) -> list:
        with self._lock:
            return list(self._buffer)

class ImageProcessor:
    def __init__(self):
        self.frame_buffer = FrameBuffer()
        self._previous_results = {}
        self._last_process_time = {}

    def detect_sun_exposure(self, frame: np.ndarray) -> float:
        """
        Enhanced sun exposure detection using multiple color spaces
        and histogram analysis
        """
        try:
            # Convert to HSV color space for better brightness analysis
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            
            # Calculate brightness from V channel
            v_channel = hsv[:, :, 2]
            brightness = np.mean(v_channel) / 255.0

            # Analyze sky region (upper third of image)
            sky_region = frame[0:frame.shape[0]//3, :]
            sky_hsv = cv2.cvtColor(sky_region, cv2.COLOR_BGR2HSV)
            sky_brightness = np.mean(sky_hsv[:, :, 2]) / 255.0

            # Detect overexposed areas
            overexposed = np.mean(v_channel > 240) * 100

            # Combine metrics with weights
            sun_exposure = (0.5 * brightness + 0.3 * sky_brightness + 0.2 * (1 - overexposed))
            return float(np.clip(sun_exposure, 0, 1))

        except Exception as e:
            logger.error(f"Error in sun exposure detection: {str(e)}")
            return 0.5

    def detect_wetness(self, frame: np.ndarray) -> float:
        """
        Enhanced wetness detection using multiple features:
        - Reflection detection
        - Dark channel prior
        - Local contrast analysis
        """
        try:
            # Convert to different color spaces
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)

            # Calculate dark channel
            dark_channel = np.min(frame, axis=2)
            dark_ratio = np.mean(dark_channel < 30) * 100

            # Detect reflections using local contrast
            kernel_size = (15, 15)
            local_contrast = cv2.Laplacian(gray, cv2.CV_64F).var()
            normalized_contrast = np.clip(local_contrast / 500.0, 0, 1)

            # Analyze color distribution in LAB space
            l_channel = lab[:, :, 0]
            l_variance = np.std(l_channel) / 128.0

            # Combine metrics
            wetness = (0.4 * normalized_contrast + 
                      0.3 * l_variance +
                      0.3 * (dark_ratio / 100))

            return float(np.clip(wetness, 0, 1))

        except Exception as e:
            logger.error(f"Error in wetness detection: {str(e)}")
            return 0.5

    def detect_wind(self, current_frame: np.ndarray) -> float:
        """
        Enhanced wind detection using optical flow and motion analysis
        """
        try:
            self.frame_buffer.add_frame(current_frame)
            frames = self.frame_buffer.get_frames()
            
            if len(frames) < 2:
                return 0.5

            # Convert frames to grayscale
            prev_gray = cv2.cvtColor(frames[-2], cv2.COLOR_BGR2GRAY)
            curr_gray = cv2.cvtColor(frames[-1], cv2.COLOR_BGR2GRAY)

            # Calculate optical flow
            flow = cv2.calcOpticalFlowFarneback(
                prev_gray, curr_gray, None, 0.5, 3, 15, 3, 5, 1.2, 0
            )

            # Calculate magnitude and angle of flow vectors
            magnitude, angle = cv2.cartToPolar(flow[..., 0], flow[..., 1])

            # Analyze motion patterns
            mean_magnitude = np.mean(magnitude)
            max_magnitude = np.max(magnitude)
            
            # Calculate coherence of motion
            angle_hist = np.histogram(angle, bins=8)[0]
            angle_coherence = np.max(angle_hist) / np.sum(angle_hist)

            # Combine metrics
            wind_level = (0.5 * (mean_magnitude / 10.0) + 
                         0.3 * (max_magnitude / 20.0) + 
                         0.2 * angle_coherence)

            return float(np.clip(wind_level, 0, 1))

        except Exception as e:
            logger.error(f"Error in wind detection: {str(e)}")
            return 0.5

    def analyze_image_quality(self, frame: np.ndarray) -> Dict[str, float]:
        """
        Analyze image quality metrics to validate results
        """
        try:
            # Check brightness
            brightness = np.mean(frame) / 255.0
            
            # Check contrast
            contrast = frame.std()
            
            # Check blur level
            laplacian = cv2.Laplacian(frame, cv2.CV_64F).var()
            
            return {
                'brightness': float(brightness),
                'contrast': float(contrast / 255.0),
                'sharpness': float(np.clip(laplacian / 500.0, 0, 1))
            }
        except Exception as e:
            logger.error(f"Error in image quality analysis: {str(e)}")
            return {'brightness': 0.5, 'contrast': 0.5, 'sharpness': 0.5}

def process_image(image: bytes, camera_id: int = 1) -> Dict[str, Any]:
    """
    Process webcam image to detect environmental conditions with enhanced accuracy
    """
    try:
        # Initialize processor if not exists
        if not hasattr(process_image, '_processor'):
            process_image._processor = ImageProcessor()

        # Decode image
        frame = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("Failed to decode image")

        # Get camera info from utils
        from utils import webcam_config
        camera_info = webcam_config.get_camera_info(camera_id)

        # Process image
        processor = process_image._processor
        quality = processor.analyze_image_quality(frame)

        # Only process if image quality is acceptable
        if quality['brightness'] > 0.1 and quality['sharpness'] > 0.2:
            sun_exposure = processor.detect_sun_exposure(frame)
            wetness = processor.detect_wetness(frame)
            wind = processor.detect_wind(frame)
        else:
            logger.warning(f"Poor image quality detected for camera {camera_id}")
            sun_exposure = wetness = wind = 0.5

        # Prepare result
        result = {
            "camera_id": camera_id,
            "timestamp": datetime.now().isoformat(),
            "sun_exposure": float(sun_exposure),
            "wetness": float(wetness),
            "wind": float(wind),
            "lat": camera_info['lat'],
            "lng": camera_info['lng'],
            "quality_metrics": quality
        }

        logger.info(f"Processed image from camera {camera_id}")
        return result

    except Exception as e:
        logger.error(f"Error processing image: {str(e)}")
        return {
            "camera_id": camera_id,
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
            "sun_exposure": 0.5,
            "wetness": 0.5,
            "wind": 0.5,
            "lat": 19.076,
            "lng": 72.877,
            "quality_metrics": {'brightness': 0, 'contrast': 0, 'sharpness': 0}
        }