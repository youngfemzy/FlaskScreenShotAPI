from fastapi import FastAPI, APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime, timezone
import asyncio
import aiofiles
from PIL import Image, ImageDraw
import json

# Screenshot generation
from playwright.async_api import async_playwright

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI(title="Screenshot Generation API", version="1.0.0")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Define device configurations
DEVICE_CONFIGS = {
    "mobile": {"width": 375, "height": 812, "name": "iPhone 13"},
    "tablet": {"width": 820, "height": 1180, "name": "iPad Pro"},
    "laptop": {"width": 1366, "height": 768, "name": "Laptop"},
    "desktop": {"width": 1920, "height": 1080, "name": "Desktop"},
    "mobile_landscape": {"width": 812, "height": 375, "name": "Mobile Landscape"}
}

# Create screenshots directory
SCREENSHOTS_BASE_DIR = Path("/app/screenshots")
SCREENSHOTS_BASE_DIR.mkdir(exist_ok=True)

# Define Models
class ScreenshotRequest(BaseModel):
    username: str
    project_name: str
    website_url: str
    devices: Optional[List[str]] = ["mobile", "tablet", "laptop", "desktop"]
    
class ScreenshotProject(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: str
    project_name: str
    website_url: str
    devices: List[str]
    status: str = "pending"  # pending, processing, completed, failed
    screenshots: dict = Field(default_factory=dict)
    mockups: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None

class ProjectListResponse(BaseModel):
    projects: List[ScreenshotProject]
    total: int

def create_device_mockup(screenshot_path: str, device_type: str, output_path: str):
    """Create a device mockup by adding device frame around screenshot"""
    try:
        # Open the screenshot
        screenshot = Image.open(screenshot_path)
        
        # Define mockup dimensions and frames based on device type
        if device_type == "mobile":
            # Create iPhone-like frame
            frame_width = screenshot.width + 60
            frame_height = screenshot.height + 120
            frame_color = "#000000"
            border_radius = 30
        elif device_type == "tablet":
            # Create iPad-like frame
            frame_width = screenshot.width + 80
            frame_height = screenshot.height + 100
            frame_color = "#1a1a1a"
            border_radius = 20
        elif device_type in ["laptop", "desktop"]:
            # Create laptop/monitor frame
            frame_width = screenshot.width + 100
            frame_height = screenshot.height + 200
            frame_color = "#2d2d2d"
            border_radius = 10
        else:
            # Default frame
            frame_width = screenshot.width + 60
            frame_height = screenshot.height + 120
            frame_color = "#333333"
            border_radius = 20
        
        # Create new image with frame
        mockup = Image.new('RGB', (frame_width, frame_height), frame_color)
        
        # Calculate position to center the screenshot
        x_pos = (frame_width - screenshot.width) // 2
        y_pos = (frame_height - screenshot.height) // 2
        
        # For mobile and tablet, add some top padding for "notch" effect
        if device_type == "mobile":
            y_pos = 60
        elif device_type == "tablet":
            y_pos = 50
        elif device_type in ["laptop", "desktop"]:
            y_pos = 50  # Leave space for "screen bezel"
        
        # Paste screenshot onto mockup
        mockup.paste(screenshot, (x_pos, y_pos))
        
        # Add some device-specific elements
        draw = ImageDraw.Draw(mockup)
        
        if device_type == "mobile":
            # Add home indicator
            indicator_width = 60
            indicator_height = 4
            indicator_x = (frame_width - indicator_width) // 2
            indicator_y = frame_height - 20
            draw.rounded_rectangle(
                [indicator_x, indicator_y, indicator_x + indicator_width, indicator_y + indicator_height],
                radius=2, fill="#ffffff"
            )
        
        # Save the mockup
        mockup.save(output_path, 'PNG')
        return True
    except Exception as e:
        logging.error(f"Error creating mockup: {e}")
        return False

async def take_screenshot(url: str, device_config: dict, output_path: str) -> bool:
    """Take a screenshot of a website using Playwright"""
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            
            # Set viewport size
            await page.set_viewport_size({
                'width': device_config['width'], 
                'height': device_config['height']
            })
            
            # Navigate to URL
            await page.goto(url, wait_until='networkidle', timeout=30000)
            
            # Wait a bit for any dynamic content
            await asyncio.sleep(2)
            
            # Take screenshot
            await page.screenshot(path=output_path, full_page=True)
            
            await browser.close()
            return True
    except Exception as e:
        logging.error(f"Error taking screenshot: {e}")
        return False

async def generate_screenshots_task(project_id: str, request: ScreenshotRequest):
    """Background task to generate screenshots"""
    try:
        logging.info(f"Starting screenshot generation for project {project_id}")
        
        # Update status to processing
        await db.screenshot_projects.update_one(
            {"id": project_id},
            {"$set": {"status": "processing"}}
        )
        
        # Create folder structure
        user_dir = SCREENSHOTS_BASE_DIR / request.username
        project_dir = user_dir / request.project_name
        screenshots_dir = project_dir / "screenshots"
        mockups_dir = project_dir / "mockups"
        
        # Create directories
        screenshots_dir.mkdir(parents=True, exist_ok=True)
        mockups_dir.mkdir(parents=True, exist_ok=True)
        
        logging.info(f"Created directories: {screenshots_dir}, {mockups_dir}")
        
        screenshots_data = {}
        mockups_data = {}
        
        # Generate screenshots for each device
        for device in request.devices:
            if device not in DEVICE_CONFIGS:
                logging.warning(f"Unknown device type: {device}")
                continue
                
            device_config = DEVICE_CONFIGS[device]
            logging.info(f"Processing device: {device} with config: {device_config}")
            
            # Screenshot paths
            screenshot_filename = f"{device}_{project_id}.png"
            mockup_filename = f"{device}_mockup_{project_id}.png"
            
            screenshot_path = screenshots_dir / screenshot_filename
            mockup_path = mockups_dir / mockup_filename
            
            logging.info(f"Screenshot path: {screenshot_path}")
            
            # Take screenshot
            success = await take_screenshot(
                request.website_url,
                device_config,
                str(screenshot_path)
            )
            
            logging.info(f"Screenshot success for {device}: {success}")
            
            if success:
                # Verify file was created
                if screenshot_path.exists():
                    logging.info(f"Screenshot file confirmed: {screenshot_path}")
                    
                    # Create mockup
                    mockup_success = create_device_mockup(
                        str(screenshot_path),
                        device,
                        str(mockup_path)
                    )
                    
                    logging.info(f"Mockup success for {device}: {mockup_success}")
                    
                    # Store file paths
                    screenshots_data[device] = {
                        "filename": screenshot_filename,
                        "path": str(screenshot_path),
                        "device_name": device_config["name"],
                        "dimensions": f"{device_config['width']}x{device_config['height']}"
                    }
                    
                    if mockup_success and mockup_path.exists():
                        mockups_data[device] = {
                            "filename": mockup_filename,
                            "path": str(mockup_path),
                            "device_name": device_config["name"]
                        }
                else:
                    logging.error(f"Screenshot file not found after generation: {screenshot_path}")
            else:
                logging.error(f"Failed to take screenshot for device {device}")
        
        logging.info(f"Final screenshots_data: {screenshots_data}")
        logging.info(f"Final mockups_data: {mockups_data}")
        
        # Update project with results
        result = await db.screenshot_projects.update_one(
            {"id": project_id},
            {
                "$set": {
                    "status": "completed",
                    "screenshots": screenshots_data,
                    "mockups": mockups_data,
                    "completed_at": datetime.now(timezone.utc)
                }
            }
        )
        
        logging.info(f"Database update result: {result.modified_count} documents modified")
        
    except Exception as e:
        logging.error(f"Error in screenshot generation task: {e}")
        import traceback
        logging.error(traceback.format_exc())
        # Update status to failed
        await db.screenshot_projects.update_one(
            {"id": project_id},
            {
                "$set": {
                    "status": "failed",
                    "error_message": str(e)
                }
            }
        )

# API Routes
@api_router.post("/screenshots/generate", response_model=ScreenshotProject)
async def generate_screenshots(request: ScreenshotRequest, background_tasks: BackgroundTasks):
    """Generate screenshots for a website across multiple devices"""
    
    # Validate devices
    valid_devices = [d for d in request.devices if d in DEVICE_CONFIGS]
    if not valid_devices:
        raise HTTPException(status_code=400, detail="No valid devices specified")
    
    # Create project record
    project = ScreenshotProject(
        username=request.username,
        project_name=request.project_name,
        website_url=request.website_url,
        devices=valid_devices
    )
    
    # Save to database
    await db.screenshot_projects.insert_one(project.dict())
    
    # Start background task
    background_tasks.add_task(generate_screenshots_task, project.id, request)
    
    return project

@api_router.get("/screenshots/project/{project_id}", response_model=ScreenshotProject)
async def get_project(project_id: str):
    """Get project details and status"""
    project = await db.screenshot_projects.find_one({"id": project_id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return ScreenshotProject(**project)

@api_router.get("/screenshots/user/{username}", response_model=ProjectListResponse)
async def get_user_projects(username: str, limit: int = 50, skip: int = 0):
    """Get all projects for a user"""
    projects_cursor = db.screenshot_projects.find({"username": username}).skip(skip).limit(limit)
    projects = await projects_cursor.to_list(length=limit)
    total = await db.screenshot_projects.count_documents({"username": username})
    
    return ProjectListResponse(
        projects=[ScreenshotProject(**p) for p in projects],
        total=total
    )

@api_router.get("/screenshots/download/{project_id}/{device}/{file_type}")
async def download_screenshot(project_id: str, device: str, file_type: str):
    """Download a screenshot or mockup file"""
    # Validate file_type
    if file_type not in ["screenshot", "mockup"]:
        raise HTTPException(status_code=400, detail="Invalid file type. Use 'screenshot' or 'mockup'")
    
    # Get project
    project = await db.screenshot_projects.find_one({"id": project_id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_obj = ScreenshotProject(**project)
    
    # Get file path
    if file_type == "screenshot":
        if device not in project_obj.screenshots:
            raise HTTPException(status_code=404, detail="Screenshot not found for this device")
        file_path = project_obj.screenshots[device]["path"]
    else:  # mockup
        if device not in project_obj.mockups:
            raise HTTPException(status_code=404, detail="Mockup not found for this device")
        file_path = project_obj.mockups[device]["path"]
    
    # Check if file exists
    if not Path(file_path).exists():
        raise HTTPException(status_code=404, detail="File not found on disk")
    
    return FileResponse(
        path=file_path,
        filename=f"{project_obj.project_name}_{device}_{file_type}.png",
        media_type="image/png"
    )

@api_router.delete("/screenshots/project/{project_id}")
async def delete_project(project_id: str):
    """Delete a project and its files"""
    project = await db.screenshot_projects.find_one({"id": project_id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project_obj = ScreenshotProject(**project)
    
    # Delete files
    try:
        user_dir = SCREENSHOTS_BASE_DIR / project_obj.username
        project_dir = user_dir / project_obj.project_name
        
        # Delete all files in project directory
        if project_dir.exists():
            import shutil
            shutil.rmtree(project_dir)
    except Exception as e:
        logging.error(f"Error deleting files: {e}")
    
    # Delete from database
    await db.screenshot_projects.delete_one({"id": project_id})
    
    return {"message": "Project deleted successfully"}

@api_router.get("/devices")
async def get_available_devices():
    """Get list of available device configurations"""
    return {
        "devices": DEVICE_CONFIGS,
        "device_names": list(DEVICE_CONFIGS.keys())
    }

@api_router.get("/")
async def root():
    return {
        "message": "Screenshot Generation API",
        "version": "1.0.0",
        "endpoints": {
            "generate": "POST /api/screenshots/generate",
            "get_project": "GET /api/screenshots/project/{project_id}",
            "get_user_projects": "GET /api/screenshots/user/{username}",
            "download": "GET /api/screenshots/download/{project_id}/{device}/{file_type}",
            "delete_project": "DELETE /api/screenshots/project/{project_id}",
            "devices": "GET /api/devices"
        }
    }

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()