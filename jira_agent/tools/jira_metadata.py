"""Lesende Erkundung: Projekte und erlaubte Eingaben aus Jira statt aus Modellwissen."""
from __future__ import annotations

from jira_agent.tools import ToolContext, tool


def value_format(schema: dict) -> str | None:
    """Jira REST shape for writing a field, so the model does not guess (e.g. checklist items use "name")."""
    kind, items = schema.get("type"), schema.get("items")
    if items == "checklist-item":
        return '[{"name": "Item text", "checked": false}]; every item needs a non-empty "name"'
    if kind == "user":
        return '{"name": "<username from jira_find_user>"}; never the display name'
    if kind == "date":
        return '"YYYY-MM-DD"'
    if kind == "datetime":
        return '"YYYY-MM-DDThh:mm:ss.000+0000"'
    if kind == "priority":
        return '{"name": "<priority name>"}'
    if kind == "array" and items in ("version", "component"):
        return '[{"name": "<allowed value name>"}]'
    if kind == "array" and items == "option":
        return '[{"value": "<allowed value>"}]'
    if kind == "option":
        return '{"value": "<allowed value>"}'
    if kind == "array" and items == "string":
        return '["text", ...]'
    return None


def field_summary(field_id: str, meta: dict, value_query: str = "", value_offset: int = 0) -> dict:
    values = meta.get("allowedValues", [])
    if value_query:
        values = [x for x in values if any(value_query.casefold() in str(x.get(k, "")).casefold()
                                         for k in ("id", "name", "value", "key", "displayName"))]
    offset = max(0, value_offset)
    summary = {"id": field_id, "name": meta.get("name"), "required": meta.get("required", False),
               "schema": meta.get("schema", {}), "operations": meta.get("operations", []),
               "has_default": meta.get("hasDefaultValue", False),
               "allowed_values": [{k: v for k, v in x.items() if k in
                                   ("id", "name", "value", "key", "displayName")} for x in values[offset:offset + 30]],
               "allowed_values_total": len(values), "allowed_values_offset": offset,
               "allowed_values_truncated": len(values) > offset + 30,
               "autocomplete_url": meta.get("autoCompleteUrl")}
    shape = value_format(meta.get("schema") or {})
    if shape:
        summary["value_format"] = shape
    return summary


def summarize_fields(fields: list[tuple[str, dict]], field_id: str, value_query: str, value_offset: int) -> dict:
    if field_id:
        match = next((meta for key, meta in fields if key == field_id), None)
        if match is None:
            raise ValueError(f"Field {field_id} is unavailable here.")
        return {"fields": [field_summary(field_id, match, value_query, value_offset)]}
    return {"fields": [{"id": key, "name": meta.get("name"), "required": meta.get("required", False),
                        "schema": meta.get("schema", {}), "has_default": meta.get("hasDefaultValue", False),
                        "allowed_values_total": len(meta.get("allowedValues", [])),
                        **({"value_format": shape} if (shape := value_format(meta.get("schema") or {})) else {})}
                       for key, meta in fields],
            "hint": "Call again with field_id for allowed values; search with value_query or paginate with value_offset. "
                    "Write values exactly in the value_format shown."}


@tool(needs=["jira"])
def jira_get_myself(ctx: ToolContext) -> dict:
    """Identifies the connected Jira user for 'I', 'me' and 'my issues'."""
    user = ctx.jira.myself()
    return {k: user.get(k) for k in ("name", "key", "displayName", "active")}


@tool(needs=["jira"])
def jira_my_projects(ctx: ToolContext, max_results: int = 10, check_create: bool = False) -> dict:
    """Lists the projects the user actually works in, based on their most recently updated tickets
    (assignee or reporter), most tickets first. Use this for 'my projects' or 'where am I active'.
    jira_list_projects instead lists ALL visible projects and says nothing about the user's activity.

    max_results: projects to return, 1 to 20
    check_create: also check the 'Create Issues' permission per project; use it before proposing a project for a new ticket"""
    size = max(1, min(int(max_results), 20))
    projects = ctx.jira.my_projects()[:size]
    if check_create:
        projects = [{**p, "can_create": ctx.jira.can_create(p["key"])} for p in projects]
    return {"projects": projects,
            "basis": "the user's 100 most recently updated tickets as assignee or reporter",
            "hint": ("Projects without tickets in that sample are not listed; they are not necessarily inactive. "
                     "Say 'based on your recent tickets', not that you know all their projects."
                     + (" Offer only projects with can_create=true for new tickets." if check_create else ""))}


@tool(needs=["jira"])
def jira_list_projects(ctx: ToolContext, query: str = "", max_results: int = 30, start_at: int = 0) -> dict:
    """Find accessible projects by key or name. This lists ALL projects the user can see, alphabetically; it does
    not show where the user is active (use jira_my_projects for that).
    For multiword searches with no exact/substring match,
    provide alternative candidates containing individual search words, without guessing a project key.

    query: project key, full name or a distinctive word from the name
    max_results: projects per call, 1 to 100
    start_at: zero-based position; use next_start_at if truncated"""
    if start_at < 0:
        raise ValueError("start_at must not be negative.")
    needle = (query or "").strip().casefold()
    projects = ctx.jira.projects()
    matches = [p for p in projects if not needle or
               needle in str(p.get("key") or "").casefold() or needle in str(p.get("name") or "").casefold()]
    approximate = False
    if needle and not matches:
        tokens = [token for token in needle.split() if len(token) >= 3]
        if len(tokens) > 1:
            matches = [p for p in projects if any(token in str(p.get("key") or "").casefold()
                       or token in str(p.get("name") or "").casefold() for token in tokens)]
            approximate = bool(matches)
    size = max(1, min(int(max_results), 100))
    page = matches[start_at:start_at + size]
    end = start_at + len(page)
    return {"projects": page, "total": len(matches), "start_at": start_at,
            "truncated": end < len(matches), "next_start_at": end if end < len(matches) else None,
            "approximate_matches": approximate,
            "hint": "Candidates only; confirm the project name/key before searching." if approximate else ""}

@tool(needs=["jira"])
def jira_list_issue_types(ctx: ToolContext, project: str) -> dict:
    """Lists issue types available for creation in a project, including IDs for required-field queries.

    project: project key from jira_list_projects, e.g. ABC"""
    return {"issue_types": [{k: t.get(k) for k in ("id", "name", "subtask")}
                            for t in ctx.jira.project_issue_types(project)]}


@tool(needs=["jira"])
def jira_get_create_fields(ctx: ToolContext, project: str, issue_type_id: str, field_id: str = "",
                           value_query: str = "", value_offset: int = 0) -> dict:
    """Returns required fields, field types and allowed values BEFORE creating an issue.
    First obtain the issue type ID with jira_list_issue_types. Ask for missing required information.

    project: project key
    issue_type_id: numeric issue type ID from jira_list_issue_types
    field_id: optional field ID for allowed values; empty returns the field overview
    value_query: optional search text within allowed field values
    value_offset: start position in allowed values; at most 30 per call"""
    fields = [(f.get("fieldId") or f.get("key") or "", f)
              for f in ctx.jira.create_fields(project, issue_type_id)]
    return summarize_fields(fields, field_id, value_query, value_offset)


@tool(needs=["jira"])
def jira_get_edit_fields(ctx: ToolContext, issue_key: str, field_id: str = "",
                         value_query: str = "", value_offset: int = 0) -> dict:
    """Lists editable fields and allowed values for an existing issue.

    issue_key: issue key, e.g. ABC-123
    field_id: specific field ID for values; empty returns the field overview
    value_query: optional search text within allowed values
    value_offset: start position in allowed values; at most 30 per call"""
    return summarize_fields(list(ctx.jira.edit_fields(issue_key).items()), field_id, value_query, value_offset)


@tool(needs=["jira"])
def jira_list_transitions(ctx: ToolContext, issue_key: str) -> dict:
    """Lists available status transitions. jira_set_status must use one of these transitions.

    issue_key: issue key, e.g. ABC-123"""
    transitions = ctx.jira.transitions(issue_key)
    for transition in transitions:
        transition["fields"] = [field_summary(key, meta) for key, meta in transition["fields"].items()]
    return {"transitions": transitions}


@tool(needs=["jira"])
def jira_list_priorities(ctx: ToolContext) -> dict:
    """Lists Jira priorities with actual names and IDs. Do not translate or guess them."""
    return {"priorities": [{k: p.get(k) for k in ("id", "name", "description")}
                           for p in ctx.jira.priorities()]}


@tool(needs=["jira"])
def jira_list_link_types(ctx: ToolContext) -> dict:
    """Lists issue link types with inward/outward direction, e.g. Blocks / blocks / is blocked by."""
    return {"link_types": ctx.jira.link_types()}


@tool(needs=["jira"])
def jira_get_comments(ctx: ToolContext, issue_key: str, max_results: int = 20) -> dict:
    """Reads comments on an issue.

    issue_key: issue key
    max_results: number of comments, 1 to 50"""
    return {"comments": ctx.jira.comments(issue_key, max(1, min(max_results, 50)))}
