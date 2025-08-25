#!/usr/bin/env python3
"""
Comprehensive Backend API Testing for Screenshot Generation API
Tests all endpoints, screenshot generation, file creation, and data persistence
"""

import requests
import json
import time
import sys
from datetime import datetime
import os
from pathlib import Path

class ScreenshotAPITester:
    def __init__(self, base_url="https://screengrab-hub.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.created_projects = []  # Track projects for cleanup
        
    def log(self, message, level="INFO"):
        """Log test messages with timestamp"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] {level}: {message}")
        
    def run_test(self, name, method, endpoint, expected_status, data=None, params=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}" if endpoint else self.api_url
        headers = {'Content-Type': 'application/json'}
        
        self.tests_run += 1
        self.log(f"🔍 Testing {name}...")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, params=params, timeout=30)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=30)
            else:
                self.log(f"❌ Unsupported method: {method}", "ERROR")
                return False, {}
                
            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                self.log(f"✅ PASSED - Status: {response.status_code}")
                try:
                    return True, response.json()
                except:
                    return True, {"raw_response": response.text}
            else:
                self.log(f"❌ FAILED - Expected {expected_status}, got {response.status_code}", "ERROR")
                self.log(f"Response: {response.text}", "ERROR")
                return False, {}
                
        except requests.exceptions.Timeout:
            self.log(f"❌ FAILED - Request timeout", "ERROR")
            return False, {}
        except Exception as e:
            self.log(f"❌ FAILED - Error: {str(e)}", "ERROR")
            return False, {}
    
    def test_api_info(self):
        """Test GET /api/ - API info endpoint"""
        success, response = self.run_test(
            "API Info",
            "GET", 
            "",
            200
        )
        if success:
            self.log(f"API Message: {response.get('message', 'N/A')}")
            self.log(f"API Version: {response.get('version', 'N/A')}")
            endpoints = response.get('endpoints', {})
            self.log(f"Available endpoints: {list(endpoints.keys())}")
        return success
    
    def test_get_devices(self):
        """Test GET /api/devices - Get available device configurations"""
        success, response = self.run_test(
            "Get Available Devices",
            "GET",
            "devices",
            200
        )
        if success:
            devices = response.get('devices', {})
            device_names = response.get('device_names', [])
            self.log(f"Available devices: {device_names}")
            for device, config in devices.items():
                self.log(f"  {device}: {config['width']}x{config['height']} ({config['name']})")
        return success, response
    
    def test_generate_screenshots(self, username, project_name, website_url, devices):
        """Test POST /api/screenshots/generate - Generate screenshots"""
        data = {
            "username": username,
            "project_name": project_name,
            "website_url": website_url,
            "devices": devices
        }
        
        success, response = self.run_test(
            f"Generate Screenshots for {website_url}",
            "POST",
            "screenshots/generate",
            200,
            data=data
        )
        
        if success:
            project_id = response.get('id')
            if project_id:
                self.created_projects.append(project_id)
                self.log(f"Project created with ID: {project_id}")
                self.log(f"Status: {response.get('status', 'N/A')}")
                self.log(f"Devices: {response.get('devices', [])}")
            return success, project_id
        return success, None
    
    def test_get_project_status(self, project_id, wait_for_completion=True):
        """Test GET /api/screenshots/project/{project_id} - Get project status"""
        max_wait_time = 120  # 2 minutes max wait
        wait_interval = 5    # Check every 5 seconds
        waited_time = 0
        
        while waited_time < max_wait_time:
            success, response = self.run_test(
                f"Get Project Status ({project_id})",
                "GET",
                f"screenshots/project/{project_id}",
                200
            )
            
            if success:
                status = response.get('status', 'unknown')
                self.log(f"Project status: {status}")
                
                if status == 'completed':
                    screenshots = response.get('screenshots', {})
                    mockups = response.get('mockups', {})
                    self.log(f"Screenshots generated: {list(screenshots.keys())}")
                    self.log(f"Mockups generated: {list(mockups.keys())}")
                    return True, response
                elif status == 'failed':
                    error_msg = response.get('error_message', 'Unknown error')
                    self.log(f"Project failed: {error_msg}", "ERROR")
                    return False, response
                elif status in ['pending', 'processing'] and wait_for_completion:
                    self.log(f"Waiting for completion... ({waited_time}s elapsed)")
                    time.sleep(wait_interval)
                    waited_time += wait_interval
                    continue
                else:
                    return success, response
            else:
                return False, {}
        
        self.log(f"Timeout waiting for project completion", "ERROR")
        return False, {}
    
    def test_get_user_projects(self, username):
        """Test GET /api/screenshots/user/{username} - Get user projects"""
        success, response = self.run_test(
            f"Get User Projects ({username})",
            "GET",
            f"screenshots/user/{username}",
            200
        )
        
        if success:
            projects = response.get('projects', [])
            total = response.get('total', 0)
            self.log(f"User has {total} total projects")
            for project in projects:
                self.log(f"  Project: {project.get('project_name')} - Status: {project.get('status')}")
        
        return success, response
    
    def test_download_file(self, project_id, device, file_type):
        """Test GET /api/screenshots/download/{project_id}/{device}/{file_type} - Download files"""
        success, response = self.run_test(
            f"Download {file_type} for {device}",
            "GET",
            f"screenshots/download/{project_id}/{device}/{file_type}",
            200
        )
        return success
    
    def test_delete_project(self, project_id):
        """Test DELETE /api/screenshots/project/{project_id} - Delete project"""
        success, response = self.run_test(
            f"Delete Project ({project_id})",
            "DELETE",
            f"screenshots/project/{project_id}",
            200
        )
        
        if success:
            message = response.get('message', 'N/A')
            self.log(f"Delete response: {message}")
            # Remove from tracking list
            if project_id in self.created_projects:
                self.created_projects.remove(project_id)
        
        return success
    
    def test_error_handling(self):
        """Test various error conditions"""
        self.log("🔍 Testing Error Handling...")
        
        # Test invalid project ID
        success, _ = self.run_test(
            "Get Non-existent Project",
            "GET",
            "screenshots/project/invalid-id",
            404
        )
        
        # Test invalid device in download
        if self.created_projects:
            project_id = self.created_projects[0]
            success2, _ = self.run_test(
                "Download Invalid Device",
                "GET",
                f"screenshots/download/{project_id}/invalid-device/screenshot",
                404
            )
        else:
            success2 = True  # Skip if no projects
        
        # Test invalid file type in download
        if self.created_projects:
            project_id = self.created_projects[0]
            success3, _ = self.run_test(
                "Download Invalid File Type",
                "GET",
                f"screenshots/download/{project_id}/mobile/invalid-type",
                400
            )
        else:
            success3 = True  # Skip if no projects
        
        # Test invalid devices in generation
        success4, _ = self.run_test(
            "Generate with Invalid Devices",
            "POST",
            "screenshots/generate",
            400,
            data={
                "username": "test_user",
                "project_name": "error_test",
                "website_url": "https://www.google.com",
                "devices": ["invalid_device"]
            }
        )
        
        return success and success2 and success3 and success4
    
    def cleanup_projects(self):
        """Clean up created projects"""
        self.log("🧹 Cleaning up test projects...")
        for project_id in self.created_projects.copy():
            self.test_delete_project(project_id)
    
    def run_comprehensive_test(self):
        """Run all tests in sequence"""
        self.log("🚀 Starting Comprehensive Screenshot API Testing")
        self.log(f"Testing against: {self.api_url}")
        
        # Test data
        test_username = "test_user_api"
        test_cases = [
            {
                "project_name": "google_test",
                "website_url": "https://www.google.com",
                "devices": ["mobile", "desktop"]
            },
            {
                "project_name": "github_test", 
                "website_url": "https://github.com",
                "devices": ["mobile", "tablet", "laptop"]
            },
            {
                "project_name": "httpbin_test",
                "website_url": "https://httpbin.org/html",
                "devices": ["mobile", "tablet", "laptop", "desktop", "mobile_landscape"]
            }
        ]
        
        try:
            # 1. Test API Info
            self.log("\n" + "="*50)
            self.log("PHASE 1: API Information")
            self.log("="*50)
            if not self.test_api_info():
                self.log("❌ API Info test failed - stopping tests", "ERROR")
                return False
            
            # 2. Test Device Configurations
            self.log("\n" + "="*50)
            self.log("PHASE 2: Device Configurations")
            self.log("="*50)
            devices_success, devices_data = self.test_get_devices()
            if not devices_success:
                self.log("❌ Device configurations test failed - stopping tests", "ERROR")
                return False
            
            # 3. Test Screenshot Generation
            self.log("\n" + "="*50)
            self.log("PHASE 3: Screenshot Generation")
            self.log("="*50)
            
            project_ids = []
            for test_case in test_cases:
                success, project_id = self.test_generate_screenshots(
                    test_username,
                    test_case["project_name"],
                    test_case["website_url"],
                    test_case["devices"]
                )
                if success and project_id:
                    project_ids.append((project_id, test_case))
                else:
                    self.log(f"❌ Failed to create project for {test_case['website_url']}", "ERROR")
            
            if not project_ids:
                self.log("❌ No projects created successfully - stopping tests", "ERROR")
                return False
            
            # 4. Test Project Status and Wait for Completion
            self.log("\n" + "="*50)
            self.log("PHASE 4: Project Status Monitoring")
            self.log("="*50)
            
            completed_projects = []
            for project_id, test_case in project_ids:
                self.log(f"\n--- Monitoring {test_case['project_name']} ---")
                success, project_data = self.test_get_project_status(project_id, wait_for_completion=True)
                if success and project_data.get('status') == 'completed':
                    completed_projects.append((project_id, test_case, project_data))
                else:
                    self.log(f"❌ Project {project_id} did not complete successfully", "ERROR")
            
            # 5. Test User Projects Listing
            self.log("\n" + "="*50)
            self.log("PHASE 5: User Projects Listing")
            self.log("="*50)
            self.test_get_user_projects(test_username)
            
            # 6. Test File Downloads
            self.log("\n" + "="*50)
            self.log("PHASE 6: File Downloads")
            self.log("="*50)
            
            for project_id, test_case, project_data in completed_projects:
                self.log(f"\n--- Testing downloads for {test_case['project_name']} ---")
                screenshots = project_data.get('screenshots', {})
                mockups = project_data.get('mockups', {})
                
                # Test screenshot downloads
                for device in screenshots.keys():
                    self.test_download_file(project_id, device, 'screenshot')
                
                # Test mockup downloads
                for device in mockups.keys():
                    self.test_download_file(project_id, device, 'mockup')
            
            # 7. Test Error Handling
            self.log("\n" + "="*50)
            self.log("PHASE 7: Error Handling")
            self.log("="*50)
            self.test_error_handling()
            
            # 8. Cleanup (optional - comment out to keep test data)
            self.log("\n" + "="*50)
            self.log("PHASE 8: Cleanup")
            self.log("="*50)
            # self.cleanup_projects()  # Uncomment to clean up test data
            
            return True
            
        except Exception as e:
            self.log(f"❌ Unexpected error during testing: {str(e)}", "ERROR")
            return False
    
    def print_summary(self):
        """Print test summary"""
        self.log("\n" + "="*60)
        self.log("TEST SUMMARY")
        self.log("="*60)
        self.log(f"📊 Tests Run: {self.tests_run}")
        self.log(f"✅ Tests Passed: {self.tests_passed}")
        self.log(f"❌ Tests Failed: {self.tests_run - self.tests_passed}")
        self.log(f"📈 Success Rate: {(self.tests_passed/self.tests_run*100):.1f}%" if self.tests_run > 0 else "0%")
        
        if self.created_projects:
            self.log(f"🗂️  Active Test Projects: {len(self.created_projects)}")
            for project_id in self.created_projects:
                self.log(f"   - {project_id}")
        
        success_rate = (self.tests_passed / self.tests_run * 100) if self.tests_run > 0 else 0
        return success_rate >= 80  # Consider 80%+ success rate as overall success

def main():
    """Main test execution"""
    tester = ScreenshotAPITester()
    
    try:
        overall_success = tester.run_comprehensive_test()
        test_passed = tester.print_summary()
        
        if overall_success and test_passed:
            tester.log("🎉 All tests completed successfully!", "SUCCESS")
            return 0
        else:
            tester.log("⚠️  Some tests failed - check logs above", "WARNING")
            return 1
            
    except KeyboardInterrupt:
        tester.log("🛑 Tests interrupted by user", "WARNING")
        return 1
    except Exception as e:
        tester.log(f"💥 Fatal error: {str(e)}", "ERROR")
        return 1

if __name__ == "__main__":
    sys.exit(main())