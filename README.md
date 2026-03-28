# 🐳 MicroKube — Lightweight Container Orchestration Tool

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python)
![Bash](https://img.shields.io/badge/Bash-5.0+-green?logo=gnubash)
![License](https://img.shields.io/badge/License-MIT-green)

> **Fusion: Linux + Networking + Container Technology**

A lightweight container orchestration tool built on Linux namespaces and cgroups. Features service discovery, health monitoring, load balancing, rolling deployments, and a web management UI. Think "mini Kubernetes" for single-node or small cluster deployments.

## ✨ Features

- **Container Lifecycle** — Create, start, stop, restart, remove containers
- **Linux Namespaces** — PID, network, mount, UTS, IPC namespace isolation  
- **Cgroups v2** — CPU, memory, I/O resource limits
- **Service Discovery** — DNS-based service discovery with Consul-like interface
- **Load Balancing** — Round-robin and least-connections algorithms
- **Health Checks** — HTTP, TCP, and command-based health monitoring
- **Rolling Deployments** — Zero-downtime container updates
- **Networking** — Virtual bridge networking with port mapping
- **Volume Management** — Bind mounts and named volumes
- **Web UI** — Management dashboard with real-time updates

## 🚀 Quick Start

```bash
pip install -r requirements.txt
# Deploy a service
python -m src.main deploy --name web --image nginx --replicas 3 --port 8080:80
# List services
python -m src.main ps
# Scale
python -m src.main scale --name web --replicas 5
# Health status
python -m src.main health
```

## 📦 Structure

```
MicroKube/
├── src/
│   ├── main.py
│   ├── runtime/
│   │   ├── container.py           # Container lifecycle management
│   │   ├── namespace_manager.py   # Linux namespace isolation
│   │   └── cgroup_manager.py      # Resource limits via cgroups v2
│   ├── networking/
│   │   ├── bridge.py              # Virtual bridge networking
│   │   ├── port_mapper.py         # Port forwarding
│   │   └── dns_resolver.py        # Service discovery DNS
│   ├── orchestration/
│   │   ├── scheduler.py           # Container placement
│   │   ├── load_balancer.py       # Request distribution
│   │   └── rolling_update.py      # Zero-downtime deployments
│   ├── health/
│   │   └── health_checker.py      # Multi-protocol health checks
│   └── api/
│       └── server.py
├── scripts/
│   ├── setup-networking.sh
│   └── microkube.service
├── requirements.txt
└── LICENSE
```
