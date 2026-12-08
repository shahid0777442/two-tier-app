# Laptop Store: Two-Tier Flask + MySQL on Kubernetes (KIND) in AWS EC2

Laptop inventory ki CRUD web app (Add / Edit / Delete / Search). Frontend Flask hai, backend MySQL.

## Project Structure

```
laptop-store/
├── two-tier-app/
│   ├── app.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── templates/index.html
└── k8s-manifests/
    ├── kind-config.yaml
    ├── namespaces/{flask-app.yaml, mysql-db.yaml}
    ├── mysql-db/{secret-pvc.yaml, deployment.yaml, service.yaml}
    └── flask-app/{deployment.yaml, service.yaml}
```

## Step 1: EC2 Launch
- AWS Console -> EC2 -> Launch instance
- Name: `kind-laptop-store`, AMI: Ubuntu 22.04, Type: t2.medium, 20 GB storage
- Security group inbound: SSH 22, HTTP 80, Custom TCP 5000, Custom TCP 30007
- `ssh -i mykey.pem ubuntu@<EC2_PUBLIC_IP>`

## Step 2: Docker install
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y docker.io git unzip
sudo systemctl enable --now docker
sudo usermod -aG docker $USER
newgrp docker
docker --version
```

## Step 3: kubectl aur KIND
```bash
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x kubectl && sudo mv kubectl /usr/local/bin/
curl -Lo ./kind https://kind.sigs.k8s.io/dl/latest/kind-linux-amd64
chmod +x kind && sudo mv kind /usr/local/bin/
kubectl version --client && kind version
```

## Step 4: Project EC2 par laana
Zip apne laptop se copy karein:
```bash
scp -i mykey.pem laptop-store.zip ubuntu@<EC2_PUBLIC_IP>:~
ssh -i mykey.pem ubuntu@<EC2_PUBLIC_IP>
unzip laptop-store.zip && cd laptop-store
```
(Ya GitHub par push karke `git clone` kar lein.)

## Step 5: KIND cluster
```bash
kind create cluster --name two-tier-cluster --config k8s-manifests/kind-config.yaml
kubectl cluster-info
kubectl get nodes
```
3 nodes (1 control-plane + 2 worker) `Ready` hone chahiye.

## Step 6: Namespaces
```bash
kubectl apply -f k8s-manifests/namespaces/
kubectl get ns
```

## Step 7: Docker image build aur push
```bash
cd two-tier-app
docker login
docker build -t <dockerhub-username>/laptop-store:latest .
docker push <dockerhub-username>/laptop-store:latest
cd ..
```
Phir `k8s-manifests/flask-app/deployment.yaml` mein `<dockerhub-username>` apne username se badal dein:
```bash
sed -i 's/<dockerhub-username>/YOUR_USERNAME/' k8s-manifests/flask-app/deployment.yaml
```

*(Docker Hub ke bagair: `kind load docker-image laptop-store:latest --name two-tier-cluster`, phir manifest mein image `laptop-store:latest` aur `imagePullPolicy: IfNotPresent` rakhein.)*

## Step 8: MySQL deploy (pehle backend)
```bash
kubectl apply -f k8s-manifests/mysql-db/
kubectl get pods -n mysql-db -w      # Running 1/1 ka intezar (~30-60 sec)
```

## Step 9: Flask deploy
```bash
kubectl apply -f k8s-manifests/flask-app/
kubectl get pods -n flask-app
kubectl get svc -n flask-app
```

## Step 10: Application access
Browser mein: `http://<EC2_PUBLIC_IP>:30007`

Agar NodePort na chale to port-forward:
```bash
kubectl port-forward --address 0.0.0.0 svc/flask-service 5000:5000 -n flask-app
```
phir `http://<EC2_PUBLIC_IP>:5000`.

## Step 11: Verify
```bash
curl http://localhost:30007/health          # {"status":"ok"}
kubectl logs -n flask-app deploy/flask-deployment
kubectl exec -n mysql-db deploy/mysql-deployment -- \
  mysql -ulaptopuser -plaptoppass laptopdb -e "SELECT id,brand,model,price FROM laptops;"
```
UI se laptop add/edit/delete karke DB mein check karein.

## Step 12: Scaling demo (project ka scalability point)
```bash
kubectl scale deploy flask-deployment -n flask-app --replicas=4
kubectl get pods -n flask-app -o wide
```
Ek pod delete karein, Kubernetes khud naya bana dega (high availability).

## Troubleshooting
| Masla | Hal |
|---|---|
| Flask pod `CrashLoopBackOff` | `kubectl logs`; MySQL ready hone ka intezar, app khud 30 baar retry karti hai |
| `ImagePullBackOff` | Docker Hub username/image name check karein, image public ho |
| Site khul nahi rahi | Security group mein 30007 ya 5000 open karein |
| Data gayab | PVC `kubectl get pvc -n mysql-db` check karein |

## Cleanup
```bash
kind delete cluster --name two-tier-cluster
```
EC2 instance stop/terminate karna na bhoolein (cost).

## Notes
- Passwords demo ke liye hain; production mein strong secrets use karein.
- KIND ka default storage class cluster ke andar PVC deta hai, cluster delete hone par data bhi jayega.
- Aage ka rasta: AWS EKS, RDS, CI/CD (GitHub Actions).
