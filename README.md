# Real-time Urban Micro-Climate Map

This project creates a real-time micro-climate monitoring system that collects images from public webcams, analyzes them using Computer Vision techniques, and displays the detected environmental conditions on an interactive live map.

## Project Structure

```
/project-02-microclimate
│── /backend
│    ├── main.py (FastAPI + WebSocket server)
│    ├── cv_module.py (OpenCV detection logic)
│    └── utils.py (webcam fetch + helpers)
│
│── /frontend
│    ├── src/
│    │   ├── App.js
│    │   ├── components/MapView.js
│    │   └── services/WebSocketService.js
```

## Setup Instructions

### Backend Setup

1. Install Python dependencies:
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

2. Start the FastAPI server:
   ```bash
   uvicorn main:app --reload
   ```

### Frontend Setup

1. Install Node.js dependencies:
   ```bash
   cd frontend
   npm install
   ```

2. Start the React development server:
   ```bash
   npm start
   ```

## Features

- Real-time webcam image processing
- Sun exposure detection
- Wetness detection
- Wind level estimation
- Interactive map with live updates
- WebSocket communication

## Tech Stack

- Backend: Python, FastAPI, OpenCV, WebSockets
- Frontend: React.js, Leaflet.js
- Data Processing: NumPy, Computer Vision algorithms

## Development Timeline

- Day 1: Backend Setup ✓
- Day 2: Computer Vision Implementation
- Day 3: Frontend Development
- Day 4: Integration
- Day 5: Testing & Deployment

## API Documentation

### WebSocket Endpoint

- URL: `ws://localhost:8000/ws`
- Data Format:
  ```json
  {
    "camera_id": 1,
    "sun_exposure": 0.75,
    "wetness": 0.20,
    "wind": 0.45,
    "lat": 19.076,
    "lng": 72.877
  }
  ```