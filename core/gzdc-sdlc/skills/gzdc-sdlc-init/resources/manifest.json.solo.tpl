{
  "projectName": "my-project",
  "projectCode": "PRJ",
  "currentVersion": "0.1.0",
  "databases": ["main"],
  "subprojects": [
    {
      "id": "server",
      "path": "server/",
      "type": "backend",
      "status": "active",
      "has_ui": false,
      "description": "后端服务"
    },
    {
      "id": "web",
      "path": "web/",
      "type": "web",
      "status": "active",
      "has_ui": true,
      "description": "前端应用"
    }
  ],
  "activeSubprojects": ["server", "web"],
  "protectedFullPaths": ["_sdlc/deploy/db/**/full/"],
  "frozenPaths": [],
  "git": {
    "enabled": true,
    "devBranch": "dev"
  },
  "designPreview": {
    "targetDir": "/var/www/html/prototypes/prj",
    "domainPrefix": "https://proto.example.com/prj"
  },
  "environments": {
    "local": {
      "kind": "local",
      "host": "127.0.0.1"
    },
    "prd": {
      "kind": "docker",
      "host": "192.168.1.20",
      "deploy_dir": "/opt/deploy/my-project"
    }
  }
}
