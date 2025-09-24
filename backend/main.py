from fastapi import FastAPI, WebSocket, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.responses import JSONResponse
import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import jwt
from pydantic import BaseModel, Field
import os
from dotenv import load_dotenv

from cv_module import process_image
from utils import fetch_webcam_image, webcam_config, WebcamConfig

# Load environment variables
load_dotenv()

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

# JWT Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-secret-key")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# FastAPI app initialization
app = FastAPI(
    title="Micro-Climate Monitoring API",
    description="Real-time environmental conditions monitoring using computer vision",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=json.loads(os.getenv("ALLOWED_ORIGINS", '["http://localhost:3000"]')),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check endpoint
@app.get("/api/health")
async def health_check():
    return {"status": "ok", "message": "Backend is running"}
)

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

# Models
class Token(BaseModel):
    access_token: str
    token_type: str

class User(BaseModel):
    username: str
    disabled: Optional[bool] = None

class CameraData(BaseModel):
    camera_id: int
    timestamp: str
    sun_exposure: float = Field(..., ge=0, le=1)
    wetness: float = Field(..., ge=0, le=1)
    wind: float = Field(..., ge=0, le=1)
    lat: float
    lng: float
    quality_metrics: Dict[str, float]

# In-memory storage (replace with database in production)
class DataStore:
    def __init__(self):
        self.connected_clients: set[WebSocket] = set()
        self.historical_data: Dict[int, List[CameraData]] = {}
        self.camera_status: Dict[int, Dict] = {}

data_store = DataStore()

# Authentication functions
def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        return User(username=username)
    except jwt.JWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

# Routes
@app.post("/token")
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    # Simple authentication (replace with database check in production)
    if form_data.username != "admin" or form_data.password != "password":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(data={"sub": form_data.username})
    return Token(access_token=access_token, token_type="bearer")

@app.get("/cameras")
async def get_cameras(_: User = Depends(get_current_user)):
    """Get list of all available cameras"""
    return webcam_config.cameras

@app.get("/camera/{camera_id}/status")
async def get_camera_status(camera_id: int, _: User = Depends(get_current_user)):
    """Get current status of a specific camera"""
    if camera_id not in data_store.camera_status:
        raise HTTPException(status_code=404, detail="Camera not found")
    return data_store.camera_status[camera_id]

@app.get("/camera/{camera_id}/history")
async def get_camera_history(
    camera_id: int,
    limit: int = 100,
    _: User = Depends(get_current_user)
):
    """Get historical data for a specific camera"""
    if camera_id not in data_store.historical_data:
        return []
    return data_store.historical_data[camera_id][-limit:]

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    data_store.connected_clients.add(websocket)
    try:
        while True:
            for camera in webcam_config.cameras:
                camera_id = camera['id']
                try:
                    # Fetch and process image
                    image = await fetch_webcam_image(camera_id)
                    if image is not None:
                        # Process image
                        results = process_image(image, camera_id)
                        
                        # Update status and historical data
                        data_store.camera_status[camera_id] = results
                        if camera_id not in data_store.historical_data:
                            data_store.historical_data[camera_id] = []
                        data_store.historical_data[camera_id].append(results)
                        
                        # Keep only last 1000 records per camera
                        if len(data_store.historical_data[camera_id]) > 1000:
                            data_store.historical_data[camera_id] = data_store.historical_data[camera_id][-1000:]
                        
                        # Broadcast to all clients
                        message = json.dumps(results)
                        await websocket.send_text(message)
                    
                except Exception as e:
                    logger.error(f"Error processing camera {camera_id}: {str(e)}")
                    continue
                
            # Wait before next update
            await asyncio.sleep(5)
    except Exception as e:
        logger.error(f"WebSocket error: {str(e)}")
    finally:
        data_store.connected_clients.remove(websocket)

@app.get("/")
async def read_root():
    """API health check endpoint"""
    return {
        "status": "running",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    }

# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(_, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )

@app.exception_handler(Exception)
async def general_exception_handler(_, exc):
    logger.error(f"Unhandled exception: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)