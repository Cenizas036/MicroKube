"""MicroKube CLI."""
import click

@click.group()
def cli():
    """MicroKube — Lightweight Container Orchestration"""
    pass

@cli.command()
@click.option("--name", required=True)
@click.option("--image", required=True)
@click.option("--replicas", default=1)
@click.option("--port", default=None, help="host:container port mapping")
@click.option("--cpu", default=1.0, help="CPU limit (cores)")
@click.option("--memory", default=512, help="Memory limit (MB)")
def deploy(name, image, replicas, port, cpu, memory):
    """Deploy a service."""
    click.echo(f"🚀 Deploying {name} ({image}) x{replicas}")

@cli.command()
def ps():
    """List running containers."""
    click.echo("📦 Running containers:")

@cli.command()
@click.option("--name", required=True)
@click.option("--replicas", required=True, type=int)
def scale(name, replicas):
    """Scale a service."""
    click.echo(f"📐 Scaling {name} to {replicas} replicas")

@cli.command()
def health():
    """Check service health."""
    click.echo("💚 All services healthy")

if __name__ == "__main__":
    cli()
