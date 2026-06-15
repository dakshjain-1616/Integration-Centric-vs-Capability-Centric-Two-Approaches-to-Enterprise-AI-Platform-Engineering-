"""Dashboard renderings — ASCII dashboards for engineering and executive views."""

from __future__ import annotations

import time
from typing import Any


class DashboardRenderer:
    """Renders ASCII dashboards for metrics visualization."""

    @staticmethod
    def render_engineering_dashboard(metrics_snapshot: dict[str, Any], cost_summary: dict[str, Any], trace_summary: dict[str, Any]) -> str:
        """Render an engineering-focused dashboard."""
        now = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
        lines = [
            "╔═══════════════════════════════════════════════════════════════╗",
            "║              ENGINEERING DASHBOARD — NEO MCP PLATFORM         ║",
            f"║              {now:^47}║",
            "╚═══════════════════════════════════════════════════════════════╝",
            "",
            "📊 METRICS OVERVIEW",
            f"  Tool Calls:     {metrics_snapshot.get('counters', {}).get('tool_calls', 0):>10}",
            f"  Errors:         {metrics_snapshot.get('counters', {}).get('errors', 0):>10}",
            f"  Success Rate:   {metrics_snapshot.get('counters', {}).get('success_rate', 100):>9.1f}%",
            f"  Active Servers: {metrics_snapshot.get('gauges', {}).get('active_servers', 0):>10}",
            "",
            "💰 COST SUMMARY",
            f"  Total Cost:     ${cost_summary.get('total_cost', 0):>8.2f}",
            f"  Operations:     {cost_summary.get('total_operations', 0):>10}",
            "",
            "🔍 RECENT TRACES",
        ]
        for trace in trace_summary.get("recent_traces", [])[-3:]:
            status_icon = "✅" if trace.get("status") == "completed" else "❌"
            lines.append(f"  {status_icon} {trace.get('name',''):25s} {trace.get('duration_ms',0):>8.1f}ms")
        lines.extend([
            "",
            "⚡ PERFORMANCE",
            f"  Avg Latency:    {metrics_snapshot.get('histograms', {}).get('latency_ms', [0])[-1:][0]:>8.1f}ms" if metrics_snapshot.get('histograms', {}).get('latency_ms') else "  Avg Latency:     N/A",
            f"  P99 Latency:    {sorted(metrics_snapshot.get('histograms', {}).get('latency_ms', [0]))[-1:][0]:>8.1f}ms" if metrics_snapshot.get('histograms', {}).get('latency_ms') else "  P99 Latency:     N/A",
        ])
        return "\n".join(lines)

    @staticmethod
    def render_executive_dashboard(metrics_snapshot: dict[str, Any], cost_summary: dict[str, Any], audit_stats: dict[str, Any]) -> str:
        """Render an executive-focused dashboard."""
        now = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
        lines = [
            "╔═══════════════════════════════════════════════════════════════╗",
            "║           EXECUTIVE DASHBOARD — NEO MCP PLATFORM              ║",
            f"║              {now:^47}║",
            "╚═══════════════════════════════════════════════════════════════╝",
            "",
            "📈 PLATFORM HEALTH",
            f"  Availability:   {metrics_snapshot.get('gauges', {}).get('uptime_pct', 99.9):>5.1f}%",
            f"  Total Users:    {metrics_snapshot.get('gauges', {}).get('active_users', 0):>10}",
            f"  Active Servers: {metrics_snapshot.get('gauges', {}).get('active_servers', 0):>10}",
            "",
            "💰 PLATFORM COSTS",
            f"  Total Spend:    ${cost_summary.get('total_cost', 0):>8.2f}",
            f"  By Server:",
        ]
        for server, cost in cost_summary.get("by_server", {}).items():
            lines.append(f"    {server:20s} ${cost:>8.2f}")
        lines.extend([
            "",
            "🔐 AUDIT OVERVIEW",
            f"  Total Events:   {audit_stats.get('total_events', 0):>10}",
            f"  By Status:      {audit_stats.get('by_status', {})}",
        ])
        return "\n".join(lines)

    @staticmethod
    def render_system_health(health_results: list[dict[str, Any]]) -> str:
        """Render a system health overview."""
        lines = [
            "╔═══════════════════════════════════════════════════════════════╗",
            "║                    SYSTEM HEALTH STATUS                       ║",
            "╚═══════════════════════════════════════════════════════════════╝",
            "",
        ]
        for result in health_results:
            icon = "✅" if result.get("status") == "healthy" else "❌"
            lines.append(f"  {icon} {result.get('server', 'unknown'):30s} {result.get('status', 'unknown'):10s}")
        up_count = sum(1 for r in health_results if r.get("status") == "healthy")
        lines.append(f"\n  {up_count}/{len(health_results)} servers healthy")
        return "\n".join(lines)