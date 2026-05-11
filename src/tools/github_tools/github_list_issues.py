"""
GitHub Tool: List Issues
Lists issues from a GitHub repository with optional filtering
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from mcp.server.fastmcp import FastMCP
from src.providers.github.github_api import github_api_get
from src.config.github_config import get_github_config, extract_repo_info


def register(mcp: FastMCP) -> None:
    """
    Register the github_list_issues tool with the MCP server.
    
    Enables the LLM to list and filter GitHub issues from the configured repository.
    """

    @mcp.tool(name="github_list_issues")
    async def github_list_issues(
        state: str = "open",
        labels: Optional[str] = None,
        assignee: Optional[str] = None,
        milestone: Optional[str] = None,
        sort: str = "created",
        direction: str = "desc",
        per_page: int = 30,
        page: int = 1,
    ) -> Dict[str, Any]:
        """
        List issues from the configured GitHub repository with optional filters.

        Args:
            state: Filter by state - "open", "closed", or "all" (default: "open")
            labels: Comma-separated list of label names to filter by (e.g., "bug,enhancement")
            assignee: Filter by assignee username. Use "none" for unassigned, "*" for any assigned.
            milestone: Filter by milestone number or "*" for any, "none" for no milestone
            sort: Sort field - "created", "updated", or "comments" (default: "created")
            direction: Sort direction - "asc" or "desc" (default: "desc")
            per_page: Number of results per page, max 100 (default: 30)
            page: Page number for pagination (default: 1)

        Returns:
            Dictionary with list of issues and pagination info

        Raises:
            RuntimeError: If the GitHub API request fails
        """

        cfg = get_github_config()
        owner, repo = extract_repo_info(cfg.repo_url)

        # Build query parameters
        params: Dict[str, Any] = {
            "state": state,
            "sort": sort,
            "direction": direction,
            "per_page": min(per_page, 100),
            "page": page,
        }

        if labels:
            params["labels"] = labels
        if assignee:
            params["assignee"] = assignee
        if milestone:
            params["milestone"] = milestone

        try:
            issues_data = await github_api_get(
                f"/repos/{owner}/{repo}/issues",
                params=params,
            )
        except Exception as e:
            raise RuntimeError(f"Failed to list issues: {str(e)}") from e

        # Filter out pull requests - WHY: GitHub's issues endpoint also returns PRs,
        # identified by the presence of a "pull_request" key
        issues_only = [i for i in issues_data if "pull_request" not in i]

        # Format the response
        formatted_issues: List[Dict[str, Any]] = []
        for issue in issues_only:
            formatted_issues.append({
                "number": issue.get("number"),
                "title": issue.get("title"),
                "state": issue.get("state"),
                "author": issue.get("user", {}).get("login"),
                "assignees": [a.get("login") for a in issue.get("assignees", [])],
                "labels": [l.get("name") for l in issue.get("labels", [])],
                "milestone": issue.get("milestone", {}).get("title") if issue.get("milestone") else None,
                "comments": issue.get("comments", 0),
                "created_at": issue.get("created_at"),
                "updated_at": issue.get("updated_at"),
                "url": issue.get("html_url"),
            })

        return {
            "success": True,
            "owner": owner,
            "repo": repo,
            "state_filter": state,
            "count": len(formatted_issues),
            "page": page,
            "per_page": per_page,
            "issues": formatted_issues,
        }
