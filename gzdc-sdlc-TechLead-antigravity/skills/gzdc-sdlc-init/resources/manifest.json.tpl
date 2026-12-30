{
  "projectName": "my-project",
  "projectCode": "PRJ",
  "currentVersion": "0.1.0",
  "hubConfigRevision": "",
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
    "devBranch": "develop",
    "worktreeRoot": "../.WorkTree"
  },
  "designPreview": {
    "targetDir": "/var/www/html/prototypes/prj",
    "domainPrefix": "https://proto.example.com/prj"
  },
  "environments": {
    "dev": {
      "kind": "docker",
      "host": "192.168.1.10",
      "deploy_dir": "/opt/deploy/my-project"
    },
    "prd": {
      "kind": "k8s",
      "kube_context": "prod-aks",
      "registry": "registry.example.com",
      "namespace": "my-project"
    }
  }
}
