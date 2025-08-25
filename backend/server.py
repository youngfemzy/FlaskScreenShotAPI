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
    """Create a realistic device mockup with proper device frames"""
    try:
        # Open the screenshot
        screenshot = Image.open(screenshot_path)
        
        if device_type == "mobile":
            # Create realistic iPhone mockup
            device_width = screenshot.width + 80
            device_height = screenshot.height + 160
            
            # Create device background with rounded corners
            mockup = Image.new('RGBA', (device_width + 40, device_height + 40), (0, 0, 0, 0))
            
            # Device body (black rounded rectangle)
            draw = ImageDraw.Draw(mockup)
            device_x, device_y = 20, 20
            
            # Main device body with rounded corners
            draw.rounded_rectangle(
                [device_x, device_y, device_x + device_width, device_y + device_height],
                radius=35, fill="#1a1a1a"
            )
            
            # Screen bezel (slightly smaller rounded rectangle)
            screen_padding = 15
            screen_x = device_x + screen_padding
            screen_y = device_y + 60  # Leave space for notch area
            screen_width = device_width - (screen_padding * 2)
            screen_height = device_height - 100  # Leave space for top and bottom
            
            draw.rounded_rectangle(
                [screen_x, screen_y, screen_x + screen_width, screen_y + screen_height],
                radius=25, fill="#000000"
            )
            
            # Paste screenshot (resize to fit screen area)
            screenshot_resized = screenshot.resize((screen_width - 6, screen_height - 6))
            mockup.paste(screenshot_resized, (screen_x + 3, screen_y + 3))
            
            # Add iPhone elements
            # Notch
            notch_width = 140
            notch_height = 25
            notch_x = device_x + (device_width - notch_width) // 2
            notch_y = device_y + 20
            draw.rounded_rectangle(
                [notch_x, notch_y, notch_x + notch_width, notch_y + notch_height],
                radius=12, fill="#000000"
            )
            
            # Home indicator
            indicator_width = 134
            indicator_height = 5
            indicator_x = device_x + (device_width - indicator_width) // 2
            indicator_y = device_y + device_height - 20
            draw.rounded_rectangle(
                [indicator_x, indicator_y, indicator_x + indicator_width, indicator_y + indicator_height],
                radius=3, fill="#666666"
            )
            
            # Add subtle shadow
            shadow = Image.new('RGBA', mockup.size, (0, 0, 0, 0))
            shadow_draw = ImageDraw.Draw(shadow)
            shadow_draw.rounded_rectangle(
                [device_x + 3, device_y + 3, device_x + device_width + 3, device_y + device_height + 3],
                radius=35, fill=(0, 0, 0, 30)
            )
            
            # Composite shadow with device
            final_mockup = Image.alpha_composite(shadow, mockup)
            
        elif device_type == "tablet":
            # Create realistic iPad mockup
            device_width = screenshot.width + 60
            device_height = screenshot.height + 80
            
            mockup = Image.new('RGBA', (device_width + 40, device_height + 40), (0, 0, 0, 0))
            draw = ImageDraw.Draw(mockup)
            device_x, device_y = 20, 20
            
            # Main device body
            draw.rounded_rectangle(
                [device_x, device_y, device_x + device_width, device_y + device_height],
                radius=20, fill="#e5e5e5"
            )
            
            # Screen area
            screen_padding = 20
            screen_x = device_x + screen_padding
            screen_y = device_y + screen_padding
            screen_width = device_width - (screen_padding * 2)
            screen_height = device_height - (screen_padding * 2)
            
            draw.rounded_rectangle(
                [screen_x, screen_y, screen_x + screen_width, screen_y + screen_height],
                radius=10, fill="#000000"
            )
            
            # Paste screenshot
            screenshot_resized = screenshot.resize((screen_width - 4, screen_height - 4))
            mockup.paste(screenshot_resized, (screen_x + 2, screen_y + 2))
            
            # Home button
            button_size = 12
            button_x = device_x + (device_width - button_size) // 2
            button_y = device_y + device_height - 35
            draw.ellipse(
                [button_x, button_y, button_x + button_size, button_y + button_size],
                fill="#cccccc", outline="#aaaaaa", width=1
            )
            
            final_mockup = mockup
            
        elif device_type == "laptop":
            # Create realistic MacBook mockup
            device_width = screenshot.width + 80
            device_height = screenshot.height + 120
            keyboard_height = 60
            
            mockup = Image.new('RGBA', (device_width + 40, device_height + keyboard_height + 40), (0, 0, 0, 0))
            draw = ImageDraw.Draw(mockup)
            
            # Screen part
            screen_x, screen_y = 20, 20
            screen_thickness = 8
            
            # Screen back (silver)
            draw.rounded_rectangle(
                [screen_x, screen_y, screen_x + device_width, screen_y + device_height],
                radius=12, fill="#c0c0c0"
            )
            
            # Screen bezel
            bezel_padding = 25
            bezel_x = screen_x + bezel_padding
            bezel_y = screen_y + bezel_padding
            bezel_width = device_width - (bezel_padding * 2)
            bezel_height = device_height - (bezel_padding * 2)
            
            draw.rounded_rectangle(
                [bezel_x, bezel_y, bezel_x + bezel_width, bezel_y + bezel_height],
                radius=8, fill="#1a1a1a"
            )
            
            # Paste screenshot
            screenshot_resized = screenshot.resize((bezel_width - 6, bezel_height - 6))
            mockup.paste(screenshot_resized, (bezel_x + 3, bezel_y + 3))
            
            # Keyboard base
            keyboard_y = screen_y + device_height - 5
            draw.rounded_rectangle(
                [screen_x, keyboard_y, screen_x + device_width, keyboard_y + keyboard_height],
                radius=12, fill="#d4d4d4"
            )
            
            # Trackpad
            trackpad_width = 80
            trackpad_height = 50
            trackpad_x = screen_x + (device_width - trackpad_width) // 2
            trackpad_y = keyboard_y + 15
            draw.rounded_rectangle(
                [trackpad_x, trackpad_y, trackpad_x + trackpad_width, trackpad_y + trackpad_height],
                radius=6, fill="#b8b8b8", outline="#a0a0a0", width=1
            )
            
            final_mockup = mockup
            
        elif device_type == "desktop":
            # Create realistic monitor mockup
            device_width = screenshot.width + 60
            device_height = screenshot.height + 80
            stand_height = 40
            
            mockup = Image.new('RGBA', (device_width + 40, device_height + stand_height + 40), (0, 0, 0, 0))
            draw = ImageDraw.Draw(mockup)
            
            # Monitor frame
            monitor_x, monitor_y = 20, 20
            
            draw.rounded_rectangle(
                [monitor_x, monitor_y, monitor_x + device_width, monitor_y + device_height],
                radius=8, fill="#2a2a2a"
            )
            
            # Screen area
            screen_padding = 20
            screen_x = monitor_x + screen_padding
            screen_y = monitor_y + screen_padding
            screen_width = device_width - (screen_padding * 2)
            screen_height = device_height - (screen_padding * 2)
            
            draw.rounded_rectangle(
                [screen_x, screen_y, screen_x + screen_width, screen_y + screen_height],
                radius=4, fill="#000000"
            )
            
            # Paste screenshot
            screenshot_resized = screenshot.resize((screen_width - 4, screen_height - 4))
            mockup.paste(screenshot_resized, (screen_x + 2, screen_y + 2))
            
            # Monitor stand
            stand_width = 60
            stand_x = monitor_x + (device_width - stand_width) // 2
            stand_y = monitor_y + device_height
            
            # Stand pole
            draw.rectangle(
                [stand_x + 20, stand_y, stand_x + 40, stand_y + 30],
                fill="#666666"
            )
            
            # Stand base
            draw.ellipse(
                [stand_x, stand_y + 25, stand_x + stand_width, stand_y + 40],
                fill="#888888"
            )
            
            final_mockup = mockup
            
        else:  # mobile_landscape
            # Create landscape phone mockup
            device_width = screenshot.width + 160  # More width for landscape
            device_height = screenshot.height + 80
            
            mockup = Image.new('RGBA', (device_width + 40, device_height + 40), (0, 0, 0, 0))
            draw = ImageDraw.Draw(mockup)
            device_x, device_y = 20, 20
            
            # Main device body
            draw.rounded_rectangle(
                [device_x, device_y, device_x + device_width, device_y + device_height],
                radius=25, fill="#1a1a1a"
            )
            
            # Screen area
            screen_padding = 15
            screen_x = device_x + 60  # More padding on sides for landscape
            screen_y = device_y + screen_padding
            screen_width = device_width - 120  # Account for side bezels
            screen_height = device_height - (screen_padding * 2)
            
            draw.rounded_rectangle(
                [screen_x, screen_y, screen_x + screen_width, screen_y + screen_height],
                radius=15, fill="#000000"
            )
            
            # Paste screenshot
            screenshot_resized = screenshot.resize((screen_width - 6, screen_height - 6))
            mockup.paste(screenshot_resized, (screen_x + 3, screen_y + 3))
            
            final_mockup = mockup
        
        # Convert to RGB for PNG saving
        if final_mockup.mode == 'RGBA':
            # Create white background
            background = Image.new('RGB', final_mockup.size, (255, 255, 255))
            background.paste(final_mockup, mask=final_mockup.split()[-1])  # Use alpha as mask
            final_mockup = background
        
        # Save the mockup
        final_mockup.save(output_path, 'PNG')
        return True
        
    except Exception as e:
        logging.error(f"Error creating mockup: {e}")
        import traceback
        logging.error(traceback.format_exc())
        return False

async def take_screenshot(url: str, device_config: dict, output_path: str) -> bool:
    """Take a screenshot of a website using Playwright with proper delays for animations"""
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            
            # Set viewport size
            await page.set_viewport_size({
                'width': device_config['width'], 
                'height': device_config['height']
            })
            
            # Navigate to URL with extended timeout
            await page.goto(url, wait_until='networkidle', timeout=60000)
            
            # Wait for initial page load and any immediate animations
            await asyncio.sleep(3)
            
            # Wait for common loading indicators to disappear
            try:
                # Wait for common loading selectors to be hidden (with timeout)
                await page.wait_for_function(
                    """() => {
                        const loadingSelectors = [
                            '.loading', '.loader', '.spinner', '.preloader',
                            '[data-loading="true"]', '.skeleton', '.shimmer'
                        ];
                        return loadingSelectors.every(selector => {
                            const elements = document.querySelectorAll(selector);
                            return elements.length === 0 || 
                                   Array.from(elements).every(el => 
                                       getComputedStyle(el).display === 'none' || 
                                       getComputedStyle(el).visibility === 'hidden' ||
                                       getComputedStyle(el).opacity === '0'
                                   );
                        });
                    }""",
                    timeout=10000
                )
            except:
                # Continue if loading indicators check fails
                pass
            
            # Wait for images to load
            try:
                await page.wait_for_function(
                    """() => {
                        const images = Array.from(document.querySelectorAll('img'));
                        return images.length === 0 || images.every(img => img.complete && img.naturalWidth > 0);
                    }""",
                    timeout=15000
                )
            except:
                # Continue if image loading check fails
                pass
            
            # Wait for CSS animations and transitions to complete
            await page.wait_for_function(
                """() => {
                    const animatedElements = document.querySelectorAll('*');
                    return Array.from(animatedElements).every(element => {
                        const computedStyle = getComputedStyle(element);
                        const animationDuration = parseFloat(computedStyle.animationDuration);
                        const transitionDuration = parseFloat(computedStyle.transitionDuration);
                        return (animationDuration === 0 || isNaN(animationDuration)) && 
                               (transitionDuration === 0 || isNaN(transitionDuration));
                    });
                }""",
                timeout=5000
            )
            
            # Additional wait for lazy loaded content
            await asyncio.sleep(2)
            
            # Scroll to trigger any lazy loading, then scroll back to top
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
            await asyncio.sleep(1)
            await page.evaluate('window.scrollTo(0, 0)')
            await asyncio.sleep(2)
            
            # Final wait for any remaining animations
            await asyncio.sleep(3)
            
            # Take screenshot with high quality
            await page.screenshot(
                path=output_path, 
                full_page=True,
                type='png',
                quality=100 if output_path.endswith('.jpg') else None
            )
            
            await browser.close()
            return True
            
    except Exception as e:
        logging.error(f"Error taking screenshot: {e}")
        import traceback
        logging.error(traceback.format_exc())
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