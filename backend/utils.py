import aiohttp
import asyncio
import logging
from typing import Optional, Dict, Any, Generator
from datetime import datetime
import os
from dotenv import load_dotenv
from sqlalchemy.orm import Session
from contextlib import contextmanager
from database import SessionLocal, engine, Base

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Database connection management
@contextmanager
def get_db() -> Generator[Session, None, None]:
    """
    Context manager for database sessions.
    Usage:
        with get_db() as db:
            db.query(...)
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db() -> None:
    """Initialize the database and create all tables"""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        raise

def check_db_connection() -> bool:
    """Check if database connection is working"""
    try:
        from sqlalchemy import text
        with get_db() as db:
            db.execute(text("SELECT 1"))
            logger.info("Database connection successful")
            return True
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        return False

# Load environment variables
load_dotenv()

class WebcamConfig:
    """Configuration for webcam sources"""
    def __init__(self):
        self.cameras = [
            {
                'id': 1,
                'url': os.getenv('WEBCAM_URL_1', 'https://example.com/webcam1.jpg'),
                'lat': float(os.getenv('WEBCAM_LAT_1', '19.076')),
                'lng': float(os.getenv('WEBCAM_LNG_1', '72.877')),
                'name': os.getenv('WEBCAM_NAME_1', 'Camera 1')
            },
            # Add more cameras as needed
        ]

    def get_camera_info(self, camera_id: int) -> Dict[str, Any]:
        """Get camera configuration by ID"""
        try:
            return next(cam for cam in self.cameras if cam['id'] == camera_id)
        except StopIteration:
            raise ValueError(f"No configuration found for camera ID {camera_id}")

class ImageCache:
    """Simple in-memory cache for webcam images"""
    def __init__(self, cache_duration: int = 30):
        self._cache = {}
        self._cache_duration = cache_duration  # seconds

    def get(self, url: str) -> Optional[bytes]:
        """Get cached image if not expired"""
        if url in self._cache:
            timestamp, image = self._cache[url]
            if (datetime.now() - timestamp).seconds < self._cache_duration:
                return image
            del self._cache[url]
        return None

    def set(self, url: str, image: bytes):
        """Cache new image with current timestamp"""
        self._cache[url] = (datetime.now(), image)

# Initialize global instances
webcam_config = WebcamConfig()
image_cache = ImageCache()

async def fetch_webcam_image(camera_id: int = 1) -> Optional[bytes]:
    """
    Fetch image from webcam URL with caching
    Args:
        camera_id: ID of the camera to fetch from
    Returns:
        bytes: Image data if successful, None otherwise
    """
    try:
        camera = webcam_config.get_camera_info(camera_id)
        url = camera['url']

        # Check cache first
        cached_image = image_cache.get(url)
        if cached_image:
            logger.debug(f"Returned cached image for camera {camera_id}")
            return cached_image

        # Fetch new image
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 200:
                    image_data = await response.read()
                    image_cache.set(url, image_data)
                    logger.info(f"Successfully fetched new image from camera {camera_id}")
                    return image_data
                else:
                    logger.error(f"Failed to fetch image from camera {camera_id}: HTTP {response.status}")
                    return None

    except aiohttp.ClientError as e:
        logger.error(f"Network error fetching image from camera {camera_id}: {str(e)}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error fetching image from camera {camera_id}: {str(e)}")
        return None