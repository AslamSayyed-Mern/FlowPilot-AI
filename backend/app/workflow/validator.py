from collections import defaultdict, deque

from app.workflow.registry import get_node_meta
from app.workflow.schema import ValidationIssue, ValidationResult, WorkflowDefinition


def validate_workflow(definition: WorkflowDefinition) -> ValidationResult:
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    node_map = {}
    for node in definition.nodes:
        if node.id in node_map:
            errors.append(
                ValidationIssue(
                    severity="error",
                    node_id=node.id,
                    code="DUPLICATE_NODE_ID",
                    message=f"Duplicate node id '{node.id}'.",
                )
            )
            continue
        node_map[node.id] = node

        meta = get_node_meta(node.type)
        if not meta:
            errors.append(
                ValidationIssue(
                    severity="error",
                    node_id=node.id,
                    code="UNSUPPORTED_NODE_TYPE",
                    message=f"Node '{node.label}' uses unsupported type '{node.type}'.",
                )
            )
            continue

        if meta.category != node.category:
            errors.append(
                ValidationIssue(
                    severity="error",
                    node_id=node.id,
                    code="CATEGORY_MISMATCH",
                    message=f"Node '{node.id}' has category '{node.category}' but '{node.type}' is '{meta.category}'.",
                )
            )

        for req_key in meta.required_config:
            val = node.config.get(req_key)
            if val is None or val == "" or val == []:
                errors.append(
                    ValidationIssue(
                        severity="error",
                        node_id=node.id,
                        code="MISSING_CONFIG",
                        message=f"Node '{node.label}' is missing required configuration '{req_key}'.",
                    )
                )

    triggers = [n for n in definition.nodes if n.category == "trigger"]
    if len(triggers) == 0:
        errors.append(
            ValidationIssue(
                severity="error",
                code="MISSING_TRIGGER",
                message="Workflow must include at least one trigger node.",
            )
        )
    elif len(triggers) > 1:
        warnings.append(
            ValidationIssue(
                severity="warning",
                code="MULTIPLE_TRIGGERS",
                message="Workflow has multiple trigger nodes; only the primary trigger will start runs.",
            )
        )

    # Validate edges and build adjacency for cycle / connectivity checks
    adj: dict[str, list[str]] = defaultdict(list)
    indegree: dict[str, int] = {nid: 0 for nid in node_map}
    edge_ids: set[str] = set()

    for edge in definition.edges:
        if edge.id in edge_ids:
            errors.append(
                ValidationIssue(
                    severity="error",
                    code="DUPLICATE_EDGE_ID",
                    message=f"Duplicate edge id '{edge.id}'.",
                )
            )
        edge_ids.add(edge.id)

        if edge.source not in node_map:
            errors.append(
                ValidationIssue(
                    severity="error",
                    code="INVALID_EDGE_SOURCE",
                    message=f"Edge '{edge.id}' references unknown source node '{edge.source}'.",
                )
            )
            continue
        if edge.target not in node_map:
            errors.append(
                ValidationIssue(
                    severity="error",
                    code="INVALID_EDGE_TARGET",
                    message=f"Edge '{edge.id}' references unknown target node '{edge.target}'.",
                )
            )
            continue
        if edge.source == edge.target:
            errors.append(
                ValidationIssue(
                    severity="error",
                    node_id=edge.source,
                    code="SELF_LOOP",
                    message=f"Node '{edge.source}' cannot connect to itself.",
                )
            )
            continue

        adj[edge.source].append(edge.target)
        indegree[edge.target] += 1

    # Cycle detection (Kahn's algorithm)
    queue = deque([nid for nid, deg in indegree.items() if deg == 0])
    visited = 0
    while queue:
        curr = queue.popleft()
        visited += 1
        for nxt in adj[curr]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)

    if visited < len(node_map):
        errors.append(
            ValidationIssue(
                severity="error",
                code="CIRCULAR_DEPENDENCY",
                message="Workflow contains a circular dependency (cycle).",
            )
        )

    # Connectivity from primary trigger
    if triggers and len(node_map) > 1:
        reachable: set[str] = set()
        bfs = deque([triggers[0].id])
        while bfs:
            curr = bfs.popleft()
            if curr in reachable:
                continue
            reachable.add(curr)
            for nxt in adj[curr]:
                bfs.append(nxt)

        for nid, node in node_map.items():
            if nid not in reachable:
                warnings.append(
                    ValidationIssue(
                        severity="warning",
                        node_id=nid,
                        code="DISCONNECTED_NODE",
                        message=f"Node '{node.label}' is not reachable from the trigger.",
                    )
                )

    return ValidationResult(valid=len(errors) == 0, errors=errors, warnings=warnings)
