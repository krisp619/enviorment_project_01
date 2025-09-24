from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
from database.models import Camera, MicroclimateData

class CameraRepository:
    @staticmethod
    def create_camera(db: Session, name: str, location: str) -> Camera:
        camera = Camera(name=name, location=location)
        db.add(camera)
        db.commit()
        db.refresh(camera)
        return camera

    @staticmethod
    def get_camera(db: Session, camera_id: int) -> Optional[Camera]:
        return db.query(Camera).filter(Camera.id == camera_id).first()

    @staticmethod
    def get_all_cameras(db: Session) -> List[Camera]:
        return db.query(Camera).filter(Camera.is_active == True).all()

    @staticmethod
    def update_camera(db: Session, camera_id: int, name: str = None, location: str = None) -> Optional[Camera]:
        camera = db.query(Camera).filter(Camera.id == camera_id).first()
        if camera:
            if name:
                camera.name = name
            if location:
                camera.location = location
            camera.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(camera)
        return camera

    @staticmethod
    def delete_camera(db: Session, camera_id: int) -> bool:
        camera = db.query(Camera).filter(Camera.id == camera_id).first()
        if camera:
            camera.is_active = False
            camera.updated_at = datetime.utcnow()
            db.commit()
            return True
        return False

class MicroclimateDataRepository:
    @staticmethod
    def create_measurement(
        db: Session, 
        camera_id: int, 
        temperature: float, 
        humidity: float,
        image_path: str
    ) -> MicroclimateData:
        data = MicroclimateData(
            camera_id=camera_id,
            temperature=temperature,
            humidity=humidity,
            image_path=image_path
        )
        db.add(data)
        db.commit()
        db.refresh(data)
        return data

    @staticmethod
    def get_measurements(
        db: Session, 
        camera_id: Optional[int] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[MicroclimateData]:
        query = db.query(MicroclimateData)
        
        if camera_id:
            query = query.filter(MicroclimateData.camera_id == camera_id)
        if start_date:
            query = query.filter(MicroclimateData.timestamp >= start_date)
        if end_date:
            query = query.filter(MicroclimateData.timestamp <= end_date)
            
        return query.order_by(MicroclimateData.timestamp.desc()).all()

    @staticmethod
    def get_latest_measurement(db: Session, camera_id: int) -> Optional[MicroclimateData]:
        return db.query(MicroclimateData)\
                .filter(MicroclimateData.camera_id == camera_id)\
                .order_by(MicroclimateData.timestamp.desc())\
                .first()