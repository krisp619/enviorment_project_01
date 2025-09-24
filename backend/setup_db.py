from database import Base, engine
from database.models import Camera, MicroclimateData
from utils import init_db, check_db_connection
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def setup_database():
    try:
        # Initialize database
        init_db()
        
        # Check connection
        if check_db_connection():
            logger.info("Database setup completed successfully!")
        else:
            logger.error("Database connection check failed!")
    except Exception as e:
        logger.error(f"Error during database setup: {e}")

if __name__ == "__main__":
    setup_database()