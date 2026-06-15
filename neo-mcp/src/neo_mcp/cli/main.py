"""CLI tool for platform administration."""

from __future__ import annotations

import json
import sys
from typing import Any

import httpx
import click


BASE_URL = "http://localhost:8000"


@click.group()
@click.option("--base-url", default=BASE_URL, help="Platform API base URL")
@click.pass_context
def cli(ctx: click.Context, base_url: str) -> None:
    """Neo MCP Platform CLI — administer the enterprise MCP platform."""
    ctx.ensure_object(dict)
    ctx.obj["base_url"] = base_url


@cli.command()
@click.pass_context
def health_check(ctx: click.Context) -> None:
    """Check platform health."""
    base = ctx.obj["base_url"]
    try:
        r = httpx.get(f"{base}/health", timeout=10)
        click.echo(json.dumps(r.json(), indent=2))
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.argument("name")
@click.argument("url")
@click.option("--description", default="", help="Server description")
@click.pass_context
def register_server(ctx: click.Context, name: str, url: str, description: str) -> None:
    """Register a new MCP server."""
    import httpx
    base = ctx.obj["base_url"]
    try:
        r = httpx.post(f"{base}/api/v1/servers?name={name}&url={url}&description={description}", timeout=10)
        click.echo(json.dumps(r.json(), indent=2))
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.pass_context
def list_servers(ctx: click.Context) -> None:
    """List registered MCP servers."""
    import httpx
    base = ctx.obj["base_url"]
    try:
        r = httpx.get(f"{base}/api/v1/servers", timeout=10)
        data = r.json()
        servers = data.get("servers", [])
        if not servers:
            click.echo("No servers registered.")
            return
        for s in servers:
            click.echo(f"  {s.get('name', '?'):20s} {s.get('url', '?'):30s} {s.get('health_status', '?'):10s}")
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.pass_context
def list_tools(ctx: click.Context) -> None:
    """List all available tools from registered servers."""
    import httpx
    base = ctx.obj["base_url"]
    try:
        r = httpx.get(f"{base}/api/v1/tools", timeout=10)
        data = r.json()
        tools = data.get("tools", [])
        if not tools:
            click.echo("No tools available.")
            return
        for t in tools:
            click.echo(f"  {t.get('server', '?'):20s} {t.get('name', '?'):30s}")
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.argument("policy_name")
@click.argument("effect", type=click.Choice(["allow", "deny", "require_approval"]))
@click.pass_context
def apply_policy(ctx: click.Context, policy_name: str, effect: str) -> None:
    """Apply a policy to the platform."""
    click.echo(f"Policy '{policy_name}' with effect '{effect}' applied (stub).")
    click.echo("Use the Platform API for full policy management.")


@cli.command()
@click.argument("workflow_name")
@click.pass_context
def run_workflow(ctx: click.Context, workflow_name: str) -> None:
    """Execute a workflow."""
    import httpx
    base = ctx.obj["base_url"]
    try:
        r = httpx.post(f"{base}/api/v1/workflows/execute?workflow_name={workflow_name}", timeout=30)
        click.echo(json.dumps(r.json(), indent=2))
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.argument("name")
@click.argument("item_type")
@click.argument("description")
@click.option("--author", default="admin", help="Item author")
@click.option("--team", default="", help="Team name")
@click.pass_context
def publish_agent(ctx: click.Context, name: str, item_type: str, description: str, author: str, team: str) -> None:
    """Publish an agent/tool/workflow to the marketplace."""
    import httpx
    base = ctx.obj["base_url"]
    params = f"name={name}&item_type={item_type}&description={description}&author={author}&team={team}"
    try:
        r = httpx.post(f"{base}/api/v1/marketplace/publish?{params}", timeout=10)
        click.echo(json.dumps(r.json(), indent=2))
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option("--event-type", default=None, help="Filter by event type")
@click.option("--user-id", default=None, help="Filter by user ID")
@click.option("--limit", default=50, help="Number of events to return")
@click.pass_context
def query_audit(ctx: click.Context, event_type: str | None, user_id: str | None, limit: int) -> None:
    """Query audit logs."""
    import httpx
    base = ctx.obj["base_url"]
    params = {}
    if event_type:
        params["event_type"] = event_type
    if user_id:
        params["user_id"] = user_id
    params["limit"] = limit
    try:
        r = httpx.get(f"{base}/api/v1/audit", params=params, timeout=10)
        click.echo(json.dumps(r.json(), indent=2))
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


def main() -> None:
    cli(obj={})


if __name__ == "__main__":
    main()