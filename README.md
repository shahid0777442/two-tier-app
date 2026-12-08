# Laptop Store: Two-Tier Flask + MySQL on Kubernetes (KIND) in AWS EC2

A laptop inventory web app (add, edit, delete, search) deployed as a **two-tier application** on a **three-node KIND cluster** running on a single **AWS EC2** instance. The frontend (Flask) and the database (MySQL) live in separate Kubernetes namespaces, the password is held in a Secret, and MySQL data is kept on a PersistentVolumeClaim.

![Laptop Store running on Kubernetes](docs/images/screenshots/app_browser.png)

> A full 19-page write-up with every step is in [`docs/Laptop-Store-Project-Report.docx`](docs/Laptop-Store-Project-Report.docx).

## Contents

1. [Architecture](#architecture)
2. [Tech stack](#tech-stack)
3. [Repository layout](#repository-layout)
4. [Quick start](#quick-start)
5. [Step-by-step deployment](#step-by-step-deployment)
6. [Verification](#verification)
7. [Troubleshooting](#troubleshooting-issues-we-actually-hit)
8. [Security notes and next steps](#security-notes-and-next-steps)
9. [Cleanup](#cleanup)

## Architecture

![Architecture](docs/images/diagrams/diagram_architecture.png)

Only the Flask service is exposed outside the cluster (NodePort **30080**). MySQL has a ClusterIP service and is reachable only from inside the cluster.

### Request flow

![Request flow](docs/images/diagrams/diagram_request_flow.png)

### Workflow and image delivery

![Workflow](docs/images/diagrams/diagram_workflow.png)

![Image pipeline](docs/images/diagrams/diagram_image_pipeline.png)

## Tech stack

| Layer | Technology | Version / detail |
|---|---|---|
| Cloud | AWS EC2 | Ubuntu 24.04 LTS, region ap-southeast-2 |
| Container runtime | Docker (`docker.io`) | 29.1.3 |
| Cluster | KIND + kubectl | KIND v0.34.0, kubectl v1.37.3, node image v1.37.0 |
| Frontend | Python 3.9, Flask | Flask 3.0.3, PyMySQL 1.1.1 |
| Backend | MySQL | `mysql:8` |
| Storage | KIND local-path provisioner | 1Gi PVC, StorageClass `standard` |

## Repository layout

```
laptop-store-k8s-kind/
├── app/
│   ├── app.py                 # Flask app (reads config from environment)
│   ├── requirements.txt
│   ├── Dockerfile
│   └── templates/index.html
├── k8s/
│   ├── kind-config.yaml       # 1 control-plane + 2 workers, hostPort 30080
│   ├── namespaces/            # flask-app, mysql-db
│   ├── mysql-db/              # pvc, deployment, service, secret.example.yaml
│   └── flask-app/             # deployment, service (NodePort 30080)
├── scripts/deploy.sh          # one-shot deploy
└── docs/
    ├── Laptop-Store-Project-Report.docx
    └── images/                # diagrams and screenshots used in this README
```

## Quick start

On an Ubuntu host with Docker, `kind` and `kubectl` installed (see [Step 1 to 3](#step-by-step-deployment)):

```bash
git clone https://github.com/<your-username>/laptop-store-k8s-kind.git
cd laptop-store-k8s-kind

# 1. Build and push the Flask image (use your own Docker Hub account)
docker build -t <dockerhub-username>/flask-two-tier:latest app/
docker login -u <dockerhub-username>
docker push <dockerhub-username>/flask-two-tier:latest
sed -i 's#shahid00777/flask-two-tier#<dockerhub-username>/flask-two-tier#' k8s/flask-app/deployment.yaml

# 2. Create the cluster and deploy both tiers
export MYSQL_ROOT_PASSWORD='choose-a-password'
./scripts/deploy.sh
```

Open `http://<EC2_PUBLIC_IP>:30080`. The EC2 security group must allow inbound TCP **30080** (and **22** for SSH).

## Step-by-step deployment

### Step 1: Launch EC2
Ubuntu 24.04 LTS, `t2.medium` (2 vCPU, 4 GB RAM), key pair of your choice. Security group inbound: **22** (SSH) and **30080** (application).

```bash
ssh -i <key>.pem ubuntu@<EC2_PUBLIC_IP>
```

### Step 2: Install Docker
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y docker.io git
sudo systemctl start docker && sudo systemctl enable docker
sudo usermod -aG docker $USER
newgrp docker
docker --version
```

### Step 3: Install kubectl and KIND
```bash
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x kubectl && sudo mv kubectl /usr/local/bin/kubectl
curl -Lo ./kind https://kind.sigs.k8s.io/dl/latest/kind-linux-amd64
chmod +x ./kind && sudo mv ./kind /usr/local/bin/kind
kubectl version --client && kind version
```

![Versions](docs/images/screenshots/term_versions.png)

### Step 4: Create the cluster
```bash
kind create cluster --name two-tier-cluster --config k8s/kind-config.yaml
kubectl get nodes
```

![Cluster creation](docs/images/screenshots/term_kind_create.png)

![Nodes ready](docs/images/screenshots/term_nodes_ready.png)

### Step 5: Namespaces
```bash
kubectl apply -f k8s/namespaces/
kubectl get ns
```

![Namespaces](docs/images/screenshots/term_namespaces.png)

### Step 6: Build and push the image
```bash
docker build -t <dockerhub-username>/flask-two-tier:latest app/
docker login -u <dockerhub-username>
docker push <dockerhub-username>/flask-two-tier:latest
```

![Docker build](docs/images/screenshots/term_build.png)

![Docker push](docs/images/screenshots/term_push.png)

### Step 7: Deploy MySQL (namespace `mysql-db`)
Secrets are namespace-scoped, so the password Secret is created in **both** namespaces (the deploy script does this):

```bash
export MYSQL_ROOT_PASSWORD='choose-a-password'
for ns in mysql-db flask-app; do
  kubectl create secret generic mysql-secret -n $ns --from-literal=password="$MYSQL_ROOT_PASSWORD"
done
kubectl apply -f k8s/mysql-db/pvc.yaml -f k8s/mysql-db/deployment.yaml -f k8s/mysql-db/service.yaml
kubectl rollout status deploy/mysql -n mysql-db --timeout=180s
```

### Step 8: Deploy Flask (namespace `flask-app`)
```bash
kubectl apply -f k8s/flask-app/
kubectl rollout status deploy/flask-deployment -n flask-app --timeout=180s
```

![Secret and environment rollout](docs/images/screenshots/term_secret_env.png)

## Verification

```bash
kubectl get pods,svc -n flask-app
kubectl get pods,svc -n mysql-db
kubectl logs deploy/flask-deployment -n flask-app --tail=30
curl -i http://localhost:30080
```

![Pods and services](docs/images/screenshots/term_final.png)

![Flask logs](docs/images/screenshots/term_logs.png)

![Default namespace cleaned, HTTP 200](docs/images/screenshots/term_cleanup.png)

### Persistent storage

```bash
kubectl get pvc -n mysql-db
kubectl delete pod -l app=mysql -n mysql-db       # Deployment recreates it on the same PVC
kubectl rollout status deploy/mysql -n mysql-db --timeout=180s
```

![PVC](docs/images/screenshots/term_pvc.png)

### Final state

| Resource | Namespace | Name | State |
|---|---|---|---|
| Nodes | cluster | control-plane, worker, worker2 | 3 Ready |
| Deployment | flask-app | flask-deployment | 1/1 Running |
| Service | flask-app | flask-service | NodePort 5000:30080 |
| Deployment | mysql-db | mysql | 1/1 Running |
| Service | mysql-db | mysql | ClusterIP 3306 |
| Secret | mysql-db, flask-app | mysql-secret | Created |
| PVC | mysql-db | mysql-pvc | Bound, 1Gi |

## Troubleshooting: issues we actually hit

| # | Problem | Cause | Fix |
|---|---|---|---|
| 1 | `kind create cluster`: `open kind-config.yml: no such file` | Config saved under another name | Create the file, re-run |
| 2 | `cd app: No such file or directory` | Repo was flat; Dockerfile at the root | Build from the folder that holds the Dockerfile |
| 3 | `docker push`: `insufficient_scope: authorization failed` | Not logged in to Docker Hub | `docker logout`, then `docker login -u <user>`, push again |
| 4 | Flask pod `Error` then `CrashLoopBackOff` | Env var name in manifest did not match what the app reads (`MYSQL_DB` vs `MYSQL_DATABASE`) | Use `MYSQL_DATABASE` |
| 5 | `ValueError: invalid literal for int(): 'tcp://10.96.223.79:3306'` | A Service named `mysql` makes Kubernetes inject `MYSQL_PORT=tcp://<ip>:3306` | Set `MYSQL_PORT: "3306"` explicitly (or `enableServiceLinks: false`) |
| 6 | `curl: Recv failure: Connection reset by peer` on 30080 | Flask pod was crashing | Fixed by 4 and 5 |
| 7 | Service NodePort 30007 but KIND maps 30080 | Port mismatch | Set `nodePort: 30080` |
| 8 | Flask in `flask-app` could not reach the database | Missing host/Secret; Secrets do not cross namespaces | Use the full DNS name and create the Secret in `flask-app` |
| 9 | First deployment landed in `default` | No namespace in manifests | Redeploy into `flask-app` / `mysql-db`, delete the old resources |
| 10 | Data lost on MySQL pod restart | No volume | Add `mysql-pvc` and the `Recreate` strategy |

Evidence from the session:

![CrashLoopBackOff](docs/images/screenshots/term_crash.png)

![ValueError](docs/images/screenshots/term_valueerror.png)

![Fix verified](docs/images/screenshots/term_fix.png)

## Security notes and next steps

- Passwords live in Kubernetes Secrets. Never commit real passwords (`secret.example.yaml` is a template only).
- `docker login` stores credentials unencrypted; use a Personal Access Token and a credential helper.
- The app connects as `root`. For production create a dedicated MySQL user limited to one database.
- Restrict ports 22 and 30080 in the security group to known IP ranges; add HTTPS via an Ingress.
- Flask's built-in server is for development; use Gunicorn in production.
- Add resource requests/limits, a Flask readiness probe, more replicas (`kubectl scale`) and a HorizontalPodAutoscaler.
- KIND storage is lost when the cluster is deleted; use Amazon RDS or EBS-backed volumes with backups in production.
- Automate build, push and deploy with GitHub Actions, then move the same manifests to AWS EKS.

## Cleanup

```bash
kind delete cluster --name two-tier-cluster
```

Stop or terminate the EC2 instance when you are done to avoid cost.

> Terminal images in this repository are rendered from the recorded session log of the EC2 host (long commands wrapped, password masked). The browser screenshot is a real capture.
