import React, { useState, useEffect } from 'react';
import { Button } from './components/ui/button';
import { Input } from './components/ui/input';
import { Label } from './components/ui/label';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from './components/ui/card';
import { Badge } from './components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './components/ui/tabs';
import { Checkbox } from './components/ui/checkbox';
import { Alert, AlertDescription } from './components/ui/alert';
import { Progress } from './components/ui/progress';
import { Separator } from './components/ui/separator';
import { toast } from './hooks/use-toast';
import { Toaster } from './components/ui/toaster';
import { 
  Monitor, 
  Smartphone, 
  Tablet, 
  Laptop, 
  Download, 
  Globe, 
  Camera, 
  CheckCircle, 
  Clock, 
  AlertCircle,
  User,
  Folder,
  Image as ImageIcon,
  Trash2,
  ExternalLink
} from 'lucide-react';
import './App.css';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

const deviceIcons = {
  mobile: Smartphone,
  tablet: Tablet,
  laptop: Laptop,
  desktop: Monitor,
  mobile_landscape: Smartphone
};

const deviceLabels = {
  mobile: 'Mobile (375×812)',
  tablet: 'Tablet (820×1180)', 
  laptop: 'Laptop (1366×768)',
  desktop: 'Desktop (1920×1080)',
  mobile_landscape: 'Mobile Landscape (812×375)'
};

function App() {
  const [formData, setFormData] = useState({
    username: '',
    project_name: '',
    website_url: '',
    devices: ['mobile', 'desktop']
  });
  const [availableDevices, setAvailableDevices] = useState([]);
  const [isGenerating, setIsGenerating] = useState(false);
  const [currentProject, setCurrentProject] = useState(null);
  const [userProjects, setUserProjects] = useState([]);
  const [activeTab, setActiveTab] = useState('generate');

  useEffect(() => {
    fetchAvailableDevices();
  }, []);

  useEffect(() => {
    if (formData.username) {
      fetchUserProjects();
    }
  }, [formData.username]);

  const fetchAvailableDevices = async () => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/devices`);
      const data = await response.json();
      setAvailableDevices(data.device_names || []);
    } catch (error) {
      console.error('Error fetching devices:', error);
    }
  };

  const fetchUserProjects = async () => {
    if (!formData.username) return;
    try {
      const response = await fetch(`${BACKEND_URL}/api/screenshots/user/${formData.username}`);
      const data = await response.json();
      setUserProjects(data.projects || []);
    } catch (error) {
      console.error('Error fetching user projects:', error);
    }
  };

  const checkProjectStatus = async (projectId) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/screenshots/project/${projectId}`);
      const data = await response.json();
      
      if (data.status === 'completed') {
        setCurrentProject(data);
        setIsGenerating(false);
        fetchUserProjects();
        toast({
          title: "Screenshots Generated!",
          description: "All screenshots have been successfully generated.",
          duration: 5000,
        });
      } else if (data.status === 'failed') {
        setIsGenerating(false);
        toast({
          title: "Generation Failed",
          description: data.error_message || "Screenshot generation failed.",
          variant: "destructive",
          duration: 5000,
        });
      } else {
        setCurrentProject(data);
        // Continue polling
        setTimeout(() => checkProjectStatus(projectId), 3000);
      }
    } catch (error) {
      console.error('Error checking project status:', error);
      setIsGenerating(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!formData.username || !formData.project_name || !formData.website_url || formData.devices.length === 0) {
      toast({
        title: "Missing Information",
        description: "Please fill in all fields and select at least one device.",
        variant: "destructive",
      });
      return;
    }

    setIsGenerating(true);
    setCurrentProject(null);

    try {
      const response = await fetch(`${BACKEND_URL}/api/screenshots/generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(formData),
      });

      const data = await response.json();
      
      if (response.ok) {
        toast({
          title: "Generation Started",
          description: "Screenshot generation has begun. Please wait...",
        });
        
        setCurrentProject(data);
        // Start polling for status
        setTimeout(() => checkProjectStatus(data.id), 2000);
      } else {
        throw new Error(data.detail || 'Failed to generate screenshots');
      }
    } catch (error) {
      setIsGenerating(false);
      toast({
        title: "Error",
        description: error.message,
        variant: "destructive",
      });
    }
  };

  const handleDeviceChange = (device, checked) => {
    setFormData(prev => ({
      ...prev,
      devices: checked 
        ? [...prev.devices, device]
        : prev.devices.filter(d => d !== device)
    }));
  };

  const downloadFile = async (projectId, device, fileType) => {
    try {
      const response = await fetch(
        `${BACKEND_URL}/api/screenshots/download/${projectId}/${device}/${fileType}`
      );
      
      if (response.ok) {
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = `${device}_${fileType}.png`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        window.URL.revokeObjectURL(url);
        
        toast({
          title: "Download Started",
          description: `${device} ${fileType} is downloading.`,
        });
      }
    } catch (error) {
      toast({
        title: "Download Failed",
        description: "Failed to download file.",
        variant: "destructive",
      });
    }
  };

  const deleteProject = async (projectId) => {
    try {
      const response = await fetch(`${BACKEND_URL}/api/screenshots/project/${projectId}`, {
        method: 'DELETE',
      });
      
      if (response.ok) {
        fetchUserProjects();
        toast({
          title: "Project Deleted",
          description: "Project has been successfully deleted.",
        });
      }
    } catch (error) {
      toast({
        title: "Delete Failed", 
        description: "Failed to delete project.",
        variant: "destructive",
      });
    }
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'completed': return <CheckCircle className="h-4 w-4 text-green-500" />;
      case 'processing': return <Clock className="h-4 w-4 text-blue-500" />;
      case 'pending': return <Clock className="h-4 w-4 text-yellow-500" />;
      case 'failed': return <AlertCircle className="h-4 w-4 text-red-500" />;
      default: return <Clock className="h-4 w-4 text-gray-500" />;
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50">
      {/* Hero Section */}
      <div className="relative overflow-hidden bg-gradient-to-r from-blue-600 via-purple-600 to-indigo-700">
        <div className="absolute inset-0 bg-black/20"></div>
        <div 
          className="absolute inset-0 opacity-30"
          style={{
            backgroundImage: 'url(https://images.unsplash.com/photo-1531297484001-80022131f5a1?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NDQ2MzR8MHwxfHNlYXJjaHwxfHxkZXZpY2UlMjBtb2NrdXBzfGVufDB8fHx8MTc1NjA4MDgzOHww&ixlib=rb-4.1.0&q=85)',
            backgroundSize: 'cover',
            backgroundPosition: 'center'
          }}
        ></div>
        <div className="relative max-w-7xl mx-auto px-4 py-24 sm:px-6 lg:px-8">
          <div className="text-center">
            <div className="flex justify-center mb-6">
              <div className="p-4 bg-white/20 backdrop-blur-sm rounded-2xl">
                <Camera className="h-12 w-12 text-white" />
              </div>
            </div>
            <h1 className="text-5xl font-bold text-white mb-6">
              Website Screenshot Generator
            </h1>
            <p className="text-xl text-blue-100 mb-8 max-w-2xl mx-auto">
              Capture stunning screenshots of any website across multiple devices. 
              Generate professional mockups with device frames instantly.
            </p>
            <div className="flex justify-center space-x-8 text-blue-100">
              <div className="flex items-center space-x-2">
                <Monitor className="h-5 w-5" />
                <span>Desktop</span>
              </div>
              <div className="flex items-center space-x-2">
                <Laptop className="h-5 w-5" />
                <span>Laptop</span>
              </div>
              <div className="flex items-center space-x-2">
                <Tablet className="h-5 w-5" />
                <span>Tablet</span>
              </div>
              <div className="flex items-center space-x-2">
                <Smartphone className="h-5 w-5" />
                <span>Mobile</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="max-w-7xl mx-auto px-4 py-12 sm:px-6 lg:px-8">
        <Tabs value={activeTab} onValueChange={setActiveTab}>
          <TabsList className="grid w-full grid-cols-2 mb-8">
            <TabsTrigger value="generate" className="flex items-center space-x-2">
              <Camera className="h-4 w-4" />
              <span>Generate Screenshots</span>
            </TabsTrigger>
            <TabsTrigger value="projects" className="flex items-center space-x-2">
              <Folder className="h-4 w-4" />
              <span>My Projects</span>
            </TabsTrigger>
          </TabsList>

          {/* Generate Tab */}
          <TabsContent value="generate">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
              {/* Generation Form */}
              <Card className="shadow-xl border-0 bg-white/80 backdrop-blur-sm">
                <CardHeader className="pb-4">
                  <CardTitle className="flex items-center space-x-2 text-2xl">
                    <Globe className="h-6 w-6 text-blue-600" />
                    <span>Website Details</span>
                  </CardTitle>
                  <CardDescription>
                    Enter your project details to generate screenshots
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-6">
                  <form onSubmit={handleSubmit} className="space-y-6">
                    <div className="space-y-2">
                      <Label htmlFor="username" className="flex items-center space-x-2">
                        <User className="h-4 w-4" />
                        <span>Username</span>
                      </Label>
                      <Input
                        id="username"
                        value={formData.username}
                        onChange={(e) => setFormData({...formData, username: e.target.value})}
                        placeholder="Enter your username"
                        disabled={isGenerating}
                      />
                    </div>

                    <div className="space-y-2">
                      <Label htmlFor="project_name">Project Name</Label>
                      <Input
                        id="project_name"
                        value={formData.project_name}
                        onChange={(e) => setFormData({...formData, project_name: e.target.value})}
                        placeholder="Enter project name"
                        disabled={isGenerating}
                      />
                    </div>

                    <div className="space-y-2">
                      <Label htmlFor="website_url">Website URL</Label>
                      <Input
                        id="website_url"
                        type="url"
                        value={formData.website_url}
                        onChange={(e) => setFormData({...formData, website_url: e.target.value})}
                        placeholder="https://example.com"
                        disabled={isGenerating}
                      />
                    </div>

                    <div className="space-y-4">
                      <Label>Select Devices</Label>
                      <div className="grid grid-cols-1 gap-3">
                        {availableDevices.map(device => {
                          const Icon = deviceIcons[device];
                          return (
                            <div key={device} className="flex items-center space-x-3 p-3 rounded-lg border bg-gray-50/50">
                              <Checkbox
                                id={device}
                                checked={formData.devices.includes(device)}
                                onCheckedChange={(checked) => handleDeviceChange(device, checked)}
                                disabled={isGenerating}
                              />
                              <Icon className="h-5 w-5 text-gray-600" />
                              <Label htmlFor={device} className="flex-1 cursor-pointer">
                                {deviceLabels[device] || device}
                              </Label>
                            </div>
                          );
                        })}
                      </div>
                    </div>

                    <Button 
                      type="submit" 
                      className="w-full h-12 text-lg bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700"
                      disabled={isGenerating}
                    >
                      {isGenerating ? (
                        <div className="flex items-center space-x-2">
                          <div className="animate-spin rounded-full h-5 w-5 border-2 border-white border-t-transparent"></div>
                          <span>Generating...</span>
                        </div>
                      ) : (
                        <div className="flex items-center space-x-2">
                          <Camera className="h-5 w-5" />
                          <span>Generate Screenshots</span>
                        </div>
                      )}
                    </Button>
                  </form>
                </CardContent>
              </Card>

              {/* Current Project Status */}
              <Card className="shadow-xl border-0 bg-white/80 backdrop-blur-sm">
                <CardHeader>
                  <CardTitle className="flex items-center space-x-2 text-2xl">
                    <ImageIcon className="h-6 w-6 text-green-600" />
                    <span>Generation Status</span>
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  {currentProject ? (
                    <div className="space-y-6">
                      <div className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
                        <div>
                          <h3 className="font-semibold">{currentProject.project_name}</h3>
                          <p className="text-sm text-gray-600">{currentProject.website_url}</p>
                        </div>
                        <div className="flex items-center space-x-2">
                          {getStatusIcon(currentProject.status)}
                          <Badge variant={currentProject.status === 'completed' ? 'default' : 'secondary'}>
                            {currentProject.status}
                          </Badge>
                        </div>
                      </div>

                      {currentProject.status === 'processing' && (
                        <div className="space-y-2">
                          <div className="flex justify-between text-sm">
                            <span>Processing devices...</span>
                            <span>{Object.keys(currentProject.screenshots || {}).length} / {currentProject.devices.length}</span>
                          </div>
                          <Progress 
                            value={(Object.keys(currentProject.screenshots || {}).length / currentProject.devices.length) * 100} 
                            className="h-3"
                          />
                        </div>
                      )}

                      {currentProject.status === 'completed' && (
                        <div className="space-y-4">
                          <Alert>
                            <CheckCircle className="h-4 w-4" />
                            <AlertDescription>
                              Screenshots generated successfully! You can now download them.
                            </AlertDescription>
                          </Alert>
                          
                          <div className="space-y-3">
                            {currentProject.devices.map(device => (
                              <div key={device} className="flex items-center justify-between p-3 border rounded-lg">
                                <div className="flex items-center space-x-3">
                                  {React.createElement(deviceIcons[device], { className: "h-5 w-5" })}
                                  <span className="font-medium capitalize">{device}</span>
                                </div>
                                <div className="flex space-x-2">
                                  <Button
                                    size="sm"
                                    variant="outline"
                                    onClick={() => downloadFile(currentProject.id, device, 'screenshot')}
                                  >
                                    <Download className="h-4 w-4 mr-1" />
                                    Screenshot
                                  </Button>
                                  <Button
                                    size="sm"
                                    onClick={() => downloadFile(currentProject.id, device, 'mockup')}
                                  >
                                    <Download className="h-4 w-4 mr-1" />
                                    Mockup
                                  </Button>
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="text-center py-12 text-gray-500">
                      <Camera className="h-16 w-16 mx-auto mb-4 opacity-50" />
                      <p>No active generation. Submit the form to start.</p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {/* Projects Tab */}
          <TabsContent value="projects">
            <Card className="shadow-xl border-0 bg-white/80 backdrop-blur-sm">
              <CardHeader>
                <CardTitle className="flex items-center justify-between">
                  <div className="flex items-center space-x-2">
                    <Folder className="h-6 w-6" />
                    <span>My Projects</span>
                  </div>
                  <Badge variant="secondary">{userProjects.length} projects</Badge>
                </CardTitle>
                <CardDescription>
                  View and manage your screenshot projects
                </CardDescription>
              </CardHeader>
              <CardContent>
                {userProjects.length > 0 ? (
                  <div className="space-y-4">
                    {userProjects.map((project) => (
                      <div key={project.id} className="border rounded-lg p-6 hover:shadow-md transition-shadow">
                        <div className="flex items-start justify-between mb-4">
                          <div className="flex-1">
                            <div className="flex items-center space-x-3 mb-2">
                              <h3 className="text-lg font-semibold">{project.project_name}</h3>
                              {getStatusIcon(project.status)}
                              <Badge variant={project.status === 'completed' ? 'default' : 'secondary'}>
                                {project.status}
                              </Badge>
                            </div>
                            <div className="flex items-center space-x-2 text-gray-600 mb-2">
                              <Globe className="h-4 w-4" />
                              <a 
                                href={project.website_url} 
                                target="_blank" 
                                rel="noopener noreferrer"
                                className="hover:text-blue-600 hover:underline"
                              >
                                {project.website_url}
                              </a>
                              <ExternalLink className="h-3 w-3" />
                            </div>
                            <div className="flex items-center space-x-4 text-sm text-gray-500">
                              <span>Created: {new Date(project.created_at).toLocaleDateString()}</span>
                              {project.completed_at && (
                                <span>Completed: {new Date(project.completed_at).toLocaleDateString()}</span>
                              )}
                            </div>
                          </div>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => deleteProject(project.id)}
                            className="text-red-600 hover:text-red-700 hover:bg-red-50"
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>

                        <div className="flex flex-wrap gap-2 mb-4">
                          {project.devices.map(device => (
                            <Badge key={device} variant="outline" className="flex items-center space-x-1">
                              {React.createElement(deviceIcons[device], { className: "h-3 w-3" })}
                              <span>{device}</span>
                            </Badge>
                          ))}
                        </div>

                        {project.status === 'completed' && Object.keys(project.screenshots || {}).length > 0 && (
                          <>
                            <Separator className="my-4" />
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                              {Object.keys(project.screenshots).map(device => (
                                <div key={device} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                                  <div className="flex items-center space-x-2">
                                    {React.createElement(deviceIcons[device], { className: "h-4 w-4" })}
                                    <span className="capitalize text-sm font-medium">{device}</span>
                                  </div>
                                  <div className="flex space-x-1">
                                    <Button
                                      size="sm"
                                      variant="ghost"
                                      onClick={() => downloadFile(project.id, device, 'screenshot')}
                                      className="h-8 px-2"
                                    >
                                      <Download className="h-3 w-3" />
                                    </Button>
                                    <Button
                                      size="sm"
                                      variant="ghost"
                                      onClick={() => downloadFile(project.id, device, 'mockup')}
                                      className="h-8 px-2"
                                    >
                                      <ImageIcon className="h-3 w-3" />
                                    </Button>
                                  </div>
                                </div>
                              ))}
                            </div>
                          </>
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-center py-12 text-gray-500">
                    <Folder className="h-16 w-16 mx-auto mb-4 opacity-50" />
                    <p className="text-lg mb-2">No projects yet</p>
                    <p>Create your first project using the Generate tab.</p>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>

      <Toaster />
    </div>
  );
}

export default App;