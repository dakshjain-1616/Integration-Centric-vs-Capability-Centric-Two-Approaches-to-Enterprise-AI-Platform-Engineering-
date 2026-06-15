"""Project Phoenix demo workflow — 8-step investigation."""

from __future__ import annotations

from .workflow import (
    WorkflowDefinition,
    create_notification_step,
    create_tool_step,
)


def create_phoenix_investigation_workflow() -> WorkflowDefinition:
    """Create the Project Phoenix investigation workflow.

    This 8-step workflow investigates Project Phoenix status:
    1. Search Jira for Project Phoenix issues
    2. Read GitHub commits and PRs for phoenix repos
    3. Search Slack for project discussions
    4. Review Confluence architecture and planning docs
    5. Query PostgreSQL for project metrics
    6. Generate findings report (LLM analysis)
    7. Draft executive summary (LLM analysis)
    8. Notify stakeholders
    """
    wf = WorkflowDefinition(
        name="Project Phoenix Investigation",
        description="Comprehensive investigation of Project Phoenix status across all enterprise systems",
        version="1.0.0",
        tags=["phoenix", "investigation", "demo"],
    )

    # Step 1: Search Jira for Project Phoenix issues
    step1 = create_tool_step(
        name="search_jira_issues",
        tool_name="search_issues",
        tool_args={"project": "PHOENIX", "query": "phoenix"},
    )

    # Step 2: Read GitHub commits and PRs
    step2a = create_tool_step(
        name="list_github_commits",
        tool_name="list_commits",
        tool_args={"repo": "phoenix-platform", "branch": "main"},
        depends_on=[],
    )

    step2b = create_tool_step(
        name="list_github_prs",
        tool_name="list_pull_requests",
        tool_args={"repo": "phoenix-platform", "state": "open"},
        depends_on=[],
    )

    # Step 3: Search Slack for project discussions
    step3 = create_tool_step(
        name="search_slack_discussions",
        tool_name="search_messages",
        tool_args={"query": "phoenix project", "channel": "phoenix-project"},
        depends_on=[],
    )

    # Step 4: Review Confluence documentation
    step4a = create_tool_step(
        name="search_confluence_pages",
        tool_name="search_pages",
        tool_args={"query": "phoenix architecture", "space": "PHOENIX"},
    )

    step4b = create_tool_step(
        name="get_architecture_page",
        tool_name="get_page",
        tool_args={"page_id": "P001"},
        depends_on=[],
    )

    step4c = create_tool_step(
        name="get_sprint_planning",
        tool_name="get_page",
        tool_args={"page_id": "P002"},
        depends_on=[],
    )

    # Step 5: Query database for project metrics
    step5 = create_tool_step(
        name="query_project_metrics",
        tool_name="query_database",
        tool_args={"query": "select * from daily_metrics order by date desc limit 7"},
        depends_on=[],
    )

    # Step 6: Generate findings (LLM analysis step)
    step6 = create_tool_step(
        name="generate_findings",
        tool_name="health_check",  # Use a simple tool as proxy for LLM query
        tool_args={"step": "analysis"},
        depends_on=["search_jira_issues", "list_github_commits",
                     "search_slack_discussions", "search_confluence_pages",
                     "query_project_metrics"],
        on_failure="skip",
    )

    # Step 7: Draft executive summary
    step7 = create_tool_step(
        name="draft_executive_summary",
        tool_name="health_check",
        tool_args={"step": "summary"},
        depends_on=["generate_findings"],
        on_failure="skip",
    )

    # Step 8: Notify stakeholders
    step8 = create_notification_step(
        name="notify_stakeholders",
        message="Project Phoenix investigation complete. Findings and executive summary are ready.",
        channel="phoenix-project",
        depends_on=["draft_executive_summary"],
    )

    # Add all steps
    for step in [step1, step2a, step2b, step3, step4a, step4b, step4c,
                  step5, step6, step7, step8]:
        wf.add_step(step)

    return wf


def create_customer_health_workflow() -> WorkflowDefinition:
    """Create a customer health check workflow across CRM systems."""
    wf = WorkflowDefinition(
        name="Customer Health Check",
        description="Multi-system customer account health assessment",
        tags=["customer", "health", "crm"],
    )

    step1 = create_tool_step(
        name="search_accounts",
        tool_name="search_accounts",
        tool_args={"query": "acme"},
    )

    step2 = create_tool_step(
        name="get_opportunities",
        tool_name="search_opportunities",
        tool_args={"account": "ACC-001"},
        depends_on=["search_accounts"],
    )

    step3 = create_tool_step(
        name="check_customer_db",
        tool_name="query_database",
        tool_args={"query": "select * from customers limit 5"},
    )

    wf.add_step(step1)
    wf.add_step(step2)
    wf.add_step(step3)

    return wf


# Alias for test compatibility
create_phoenix_workflow = create_phoenix_investigation_workflow

# Registry of available demo workflows
DEMO_WORKFLOWS: dict[str, WorkflowDefinition] = {
    "phoenix_investigation": create_phoenix_investigation_workflow(),
    "customer_health": create_customer_health_workflow(),
}


def get_demo_workflow(name: str = "phoenix_investigation") -> WorkflowDefinition:
    """Get a demo workflow by name."""
    return DEMO_WORKFLOWS.get(name, DEMO_WORKFLOWS["phoenix_investigation"])