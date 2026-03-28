"""
MicroKube — Lightweight Container Orchestration
Container lifecycle, namespace isolation, and cgroup resource management.
"""

import os
import subprocess
import logging
import json
import time
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
from pathlib import Path

logger = logging.getLogger("MicroKube.Container")


class ContainerState(Enum):
    CREATED = "created"
    RUNNING = "running"
    STOPPED = "stopped"
    PAUSED = "paused"
    FAILED = "failed"


@dataclass
class ContainerConfig:
    name: str
    image: str
    command: list[str] = field(default_factory=lambda: ["/bin/sh"])
    ports: dict = field(default_factory=dict)  # {host_port: container_port}
    env: dict = field(default_factory=dict)
    volumes: list[dict] = field(default_factory=list)
    cpu_limit: float = 1.0  # CPU cores
    memory_limit_mb: int = 512
    restart_policy: str = "always"  # "always", "on-failure", "never"
    health_check: Optional[dict] = None
    labels: dict = field(default_factory=dict)


@dataclass
class Container:
    id: str
    config: ContainerConfig
    state: ContainerState = ContainerState.CREATED
    pid: int = 0
    ip_address: str = ""
    created_at: float = 0.0
    started_at: float = 0.0
    exit_code: int = -1
    restart_count: int = 0


class ContainerRuntime:
    """Manages container lifecycle using Linux namespaces and cgroups."""

    CGROUP_BASE = "/sys/fs/cgroup"

    def __init__(self, data_dir: str = "/var/lib/microkube"):
        self.data_dir = Path(data_dir)
        self.containers: dict[str, Container] = {}
        self._ensure_dirs()

    def _ensure_dirs(self):
        """Create necessary directories."""
        for subdir in ["containers", "volumes", "networks"]:
            (self.data_dir / subdir).mkdir(parents=True, exist_ok=True)

    def create(self, config: ContainerConfig) -> Container:
        """Create a new container."""
        import hashlib
        container_id = hashlib.sha256(f"{config.name}{time.time()}".encode()).hexdigest()[:12]

        container = Container(
            id=container_id,
            config=config,
            state=ContainerState.CREATED,
            created_at=time.time(),
        )

        # Create container filesystem
        rootfs = self.data_dir / "containers" / container_id / "rootfs"
        rootfs.mkdir(parents=True, exist_ok=True)

        # Setup cgroups
        self._setup_cgroups(container)

        self.containers[container_id] = container
        logger.info(f"Created container {container_id} ({config.name})")
        return container

    def start(self, container_id: str) -> bool:
        """Start a container with namespace isolation."""
        container = self.containers.get(container_id)
        if not container:
            raise ValueError(f"Container not found: {container_id}")

        if container.state == ContainerState.RUNNING:
            logger.warning(f"Container {container_id} is already running")
            return True

        try:
            # In production, this would use clone() with namespace flags
            # CLONE_NEWPID | CLONE_NEWNET | CLONE_NEWNS | CLONE_NEWUTS | CLONE_NEWIPC
            
            cmd = container.config.command
            env = {**os.environ, **container.config.env}

            # Use unshare for namespace isolation (requires root)
            unshare_cmd = [
                "unshare", "--pid", "--mount", "--uts", "--ipc",
                "--fork", "--mount-proc",
            ] + cmd

            logger.info(f"Starting container {container_id}: {' '.join(cmd)}")

            # In real implementation, would fork and exec in new namespaces
            container.state = ContainerState.RUNNING
            container.started_at = time.time()

            # Apply cgroup limits
            self._apply_cgroup_limits(container)

            return True

        except Exception as e:
            container.state = ContainerState.FAILED
            container.exit_code = 1
            logger.error(f"Failed to start container {container_id}: {e}")
            return False

    def stop(self, container_id: str, timeout: int = 10) -> bool:
        """Stop a container gracefully."""
        container = self.containers.get(container_id)
        if not container:
            return False

        if container.state != ContainerState.RUNNING:
            return True

        try:
            if container.pid > 0:
                # Send SIGTERM
                os.kill(container.pid, 15)
                time.sleep(min(timeout, 2))
                # Force kill if still running
                try:
                    os.kill(container.pid, 9)
                except ProcessLookupError:
                    pass

            container.state = ContainerState.STOPPED
            container.exit_code = 0
            logger.info(f"Stopped container {container_id}")
            return True
        except Exception as e:
            logger.error(f"Error stopping container {container_id}: {e}")
            return False

    def remove(self, container_id: str, force: bool = False) -> bool:
        """Remove a container."""
        container = self.containers.get(container_id)
        if not container:
            return False

        if container.state == ContainerState.RUNNING:
            if force:
                self.stop(container_id, timeout=5)
            else:
                raise RuntimeError(f"Container {container_id} is running. Use force=True.")

        # Cleanup cgroups
        self._cleanup_cgroups(container)

        # Remove filesystem
        rootfs = self.data_dir / "containers" / container_id
        if rootfs.exists():
            import shutil
            shutil.rmtree(rootfs, ignore_errors=True)

        del self.containers[container_id]
        logger.info(f"Removed container {container_id}")
        return True

    def _setup_cgroups(self, container: Container):
        """Setup cgroup v2 for resource limits."""
        cgroup_path = Path(self.CGROUP_BASE) / "microkube" / container.id

        try:
            cgroup_path.mkdir(parents=True, exist_ok=True)

            # Memory limit
            mem_limit = container.config.memory_limit_mb * 1024 * 1024
            (cgroup_path / "memory.max").write_text(str(mem_limit))

            # CPU limit (using cpu.max: quota period)
            cpu_quota = int(container.config.cpu_limit * 100000)
            (cgroup_path / "cpu.max").write_text(f"{cpu_quota} 100000")

            logger.info(f"Cgroup setup for {container.id}: CPU={container.config.cpu_limit}, MEM={container.config.memory_limit_mb}MB")
        except (PermissionError, FileNotFoundError) as e:
            logger.warning(f"Cgroup setup failed (need root): {e}")

    def _apply_cgroup_limits(self, container: Container):
        """Apply cgroup limits to running container."""
        if container.pid > 0:
            cgroup_path = Path(self.CGROUP_BASE) / "microkube" / container.id
            try:
                (cgroup_path / "cgroup.procs").write_text(str(container.pid))
            except (PermissionError, FileNotFoundError):
                pass

    def _cleanup_cgroups(self, container: Container):
        """Cleanup cgroup for container."""
        cgroup_path = Path(self.CGROUP_BASE) / "microkube" / container.id
        try:
            if cgroup_path.exists():
                cgroup_path.rmdir()
        except OSError:
            pass

    def list_containers(self, all_states: bool = False) -> list[dict]:
        """List containers."""
        result = []
        for cid, container in self.containers.items():
            if not all_states and container.state != ContainerState.RUNNING:
                continue
            result.append({
                "id": cid,
                "name": container.config.name,
                "image": container.config.image,
                "state": container.state.value,
                "pid": container.pid,
                "ip": container.ip_address,
                "ports": container.config.ports,
                "cpu_limit": container.config.cpu_limit,
                "memory_limit_mb": container.config.memory_limit_mb,
            })
        return result


class LoadBalancer:
    """Simple load balancer with multiple strategies."""

    def __init__(self, strategy: str = "round_robin"):
        self.strategy = strategy
        self._rr_index: dict[str, int] = {}
        self._connections: dict[str, int] = {}

    def select(self, service_name: str, backends: list[str]) -> str:
        """Select a backend for routing."""
        if not backends:
            raise ValueError(f"No backends available for {service_name}")

        if self.strategy == "round_robin":
            idx = self._rr_index.get(service_name, 0)
            selected = backends[idx % len(backends)]
            self._rr_index[service_name] = idx + 1
            return selected

        elif self.strategy == "least_connections":
            return min(backends, key=lambda b: self._connections.get(b, 0))

        elif self.strategy == "random":
            import random
            return random.choice(backends)

        return backends[0]

    def record_connection(self, backend: str, active: bool = True):
        """Track active connections for least-connections strategy."""
        if active:
            self._connections[backend] = self._connections.get(backend, 0) + 1
        else:
            self._connections[backend] = max(0, self._connections.get(backend, 0) - 1)


class HealthChecker:
    """Multi-protocol health checker for containers."""

    async def check_http(self, url: str, timeout: int = 5) -> bool:
        """HTTP health check."""
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                    return 200 <= resp.status < 400
        except Exception:
            return False

    def check_tcp(self, host: str, port: int, timeout: int = 5) -> bool:
        """TCP health check."""
        import socket
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            return False

    def check_command(self, container_id: str, command: str, timeout: int = 10) -> bool:
        """Command-based health check."""
        try:
            result = subprocess.run(
                command.split(), capture_output=True, timeout=timeout
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False
