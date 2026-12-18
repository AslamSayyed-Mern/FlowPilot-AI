import copy
import json
import re
from typing import Any, Protocol

import httpx

from app.core.config import get_settings
from app.workflow.registry import list_registered_nodes
from app.workflow.templates import BUILTIN_TEMPLATES


class LLMProvider(Protocol):
    async def generate_workflow(self, instruction: str) -> dict[str, Any]: ...
    async def refine_workflow(self, existing: dict[str, Any], instruction: str) -> dict[str, Any]: ...
    async def explain_workflow(self, existing: dict[str, Any]) -> str: ...
    async def troubleshoot(self, workflow: dict[str, Any], execution_summary: dict[str, Any], question: str) -> dict[str, Any]: ...
    async def run_ai_node(self, node_type: str, config: dict[str, Any], text: str) -> dict[str, Any]: ...


_RUNTIME_AI_CONFIG: dict[str, str] = {}


def set_runtime_ai_config(provider: str, api_key: str | None = None) -> None:
    _RUNTIME_AI_CONFIG["provider"] = provider.lower().strip()
    if api_key is not None:
        _RUNTIME_AI_CONFIG["api_key"] = api_key.strip()


def get_runtime_ai_status() -> dict[str, Any]:
    settings = get_settings()
    provider = _RUNTIME_AI_CONFIG.get("provider") or settings.llm_provider.lower()
    has_key = bool(
        _RUNTIME_AI_CONFIG.get("api_key")
        or (provider == "gemini" and settings.gemini_api_key)
        or (provider == "openai" and settings.openai_api_key)
    )
    return {"provider": provider, "configured": provider == "fake" or has_key}


class FakeLLMProvider:
    """Deterministic offline provider for local dev and automated tests."""

    async def generate_workflow(self, instruction: str) -> dict[str, Any]:
        text = instruction.lower()
        if "invoice" in text:
            tpl = copy.deepcopy(BUILTIN_TEMPLATES["invoice_processing"]["definition"])
            explanation = (
                "This workflow watches Gmail for incoming invoices, extracts attachment text, "
                "uses AI to parse vendor/number/date/total, validates required fields, appends a row to Google Sheets "
                "(with human approval), and sends a Telegram notification."
            )
            clarifications: list[str] = []
        elif "lead" in text or "webhook" in text:
            tpl = copy.deepcopy(BUILTIN_TEMPLATES["lead_management"]["definition"])
            explanation = (
                "This workflow listens for inbound webhooks, validates lead contact fields, "
                "saves the lead to Google Sheets, and notifies your sales channel on Telegram."
            )
            clarifications = []
        elif "daily" in text or "report" in text or "schedule" in text:
            tpl = copy.deepcopy(BUILTIN_TEMPLATES["daily_business_report"]["definition"])
            explanation = (
                "This workflow runs on a daily schedule, prepares business metrics, generates an AI executive summary, "
                "requests human approval, and emails the report via Gmail."
            )
            clarifications = []
        else:
            tpl = copy.deepcopy(BUILTIN_TEMPLATES["email_notification"]["definition"])
            tpl["name"] = instruction[:60].strip() or "Custom Automation"
            explanation = (
                "Generated a structured automation from your instruction using Gmail trigger, AI classification & summary, "
                "and a human-approved Telegram notification."
            )
            clarifications = ["Confirm target Gmail query or Telegram chat ID if you want to filter specific messages."]

        return {
            "workflow": tpl,
            "explanation": explanation,
            "clarifications": clarifications,
        }

    async def refine_workflow(self, existing: dict[str, Any], instruction: str) -> dict[str, Any]:
        updated = copy.deepcopy(existing)
        text = instruction.lower()
        nodes: list[dict[str, Any]] = updated.get("nodes", [])
        edges: list[dict[str, Any]] = updated.get("edges", [])

        # Detect condition + approval refinement e.g. "Add a condition so that invoices above 10000 require manual approval"
        amount_match = re.search(r"(\d[\d,]*)", instruction.replace("₹", "").replace("$", ""))
        threshold = int(amount_match.group(1).replace(",", "")) if amount_match else 10000

        if "condition" in text or "above" in text or "greater" in text or "approval" in text:
            # Find first action node (prefer sheets or gmail.send or last action)
            target_idx = next(
                (i for i, n in enumerate(nodes) if n.get("type") in ("action.sheets.append_row", "action.gmail.send", "action.telegram.send")),
                len(nodes) - 1,
            )
            target_node = nodes[target_idx]
            target_node["approval"] = {
                "requires_approval": True,
                "risk_level": "high",
                "description": f"Manual approval required by rule: {instruction[:120]}",
            }

            if ("condition" in text or "above" in text or "greater" in text) and not any(
                n.get("type") == "logic.condition" for n in nodes
            ):
                cond_id = f"cond_{len(nodes) + 1}"
                cond_node = {
                    "id": cond_id,
                    "type": "logic.condition",
                    "category": "condition",
                    "label": f"Amount > {threshold}",
                    "position": {
                        "x": float(target_node.get("position", {}).get("x", 600)) - 140,
                        "y": float(target_node.get("position", {}).get("y", 140)) + 90,
                    },
                    "config": {
                        "field": "n3.extracted.total_amount",
                        "operator": "gt",
                        "value": threshold,
                    },
                }
                # Rewire incoming edge to target_node -> cond_node -> target_node (true branch)
                incoming = [e for e in edges if e.get("target") == target_node["id"]]
                if incoming:
                    src = incoming[0]["source"]
                    edges = [e for e in edges if e.get("id") != incoming[0]["id"]]
                    edges.append({"id": f"e_{src}_{cond_id}", "source": src, "target": cond_id})
                    edges.append(
                        {
                            "id": f"e_{cond_id}_{target_node['id']}",
                            "source": cond_id,
                            "target": target_node["id"],
                            "condition_branch": "true",
                            "label": f"> {threshold}",
                        }
                    )
                nodes.insert(target_idx, cond_node)
                updated["nodes"] = nodes
                updated["edges"] = edges

            return {
                "workflow": updated,
                "explanation": f"Added condition (> {threshold}) and enabled manual approval on '{target_node['label']}'.",
                "clarifications": [],
            }

        # Fallback refinement: update description/label
        updated["description"] = f"{updated.get('description', '')} | Refined: {instruction}".strip(" |")
        return {
            "workflow": updated,
            "explanation": f"Updated workflow based on instruction: {instruction}",
            "clarifications": [],
        }

    async def explain_workflow(self, existing: dict[str, Any]) -> str:
        name = existing.get("name", "Workflow")
        nodes = existing.get("nodes", [])
        labels = [n.get("label", n.get("type", "step")) for n in nodes]
        return f"{name} executes {len(nodes)} steps in sequence: " + " -> ".join(labels) + "."

    async def troubleshoot(
        self,
        workflow: dict[str, Any],
        execution_summary: dict[str, Any],
        question: str,
    ) -> dict[str, Any]:
        failed_steps = [s for s in execution_summary.get("steps", []) if s.get("status") == "failed"]
        if failed_steps:
            step = failed_steps[0]
            node_id = step.get("node_id")
            err = step.get("error_message") or "Unknown error"
            return {
                "failed_node_id": node_id,
                "root_cause": f"Node '{node_id}' failed with error: {err}",
                "meaning": "The step encountered an invalid input, missing integration configuration, or transient external API error.",
                "suggested_fixes": [
                    "Check the node configuration and required fields.",
                    "Verify the integration connection is active in Integrations.",
                    "If the error was transient (timeout/5xx), retrying this execution is safe.",
                ],
                "safe_to_retry": True,
            }
        return {
            "failed_node_id": None,
            "root_cause": "No failed step found in the execution logs.",
            "meaning": f"Execution status is '{execution_summary.get('status', 'unknown')}'.",
            "suggested_fixes": ["Inspect step outputs or approval status for details."],
            "safe_to_retry": False,
        }

    async def run_ai_node(self, node_type: str, config: dict[str, Any], text: str) -> dict[str, Any]:
        return {}


class GeminiLLMProvider:
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self.models = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-flash-latest"]

    async def _call_json(self, prompt: str) -> dict[str, Any]:
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            for model in self.models:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.api_key}"
                resp = await client.post(url, json=body)
                if resp.status_code in (404, 429, 503):
                    continue
                resp.raise_for_status()
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(text)
        raise RuntimeError("All Gemini models unavailable.")

    async def generate_workflow(self, instruction: str) -> dict[str, Any]:
        nodes_meta = json.dumps(list_registered_nodes(), indent=2)
        prompt = (
            "You are FlowPilot AI. Generate a valid WorkflowDefinition v1 JSON object using ONLY registered node types.\n"
            f"Registered nodes:\n{nodes_meta}\n\n"
            f"User instruction: {instruction}\n\n"
            'Return JSON: {"workflow": <WorkflowDefinition>, "explanation": "...", "clarifications": []}'
        )
        return await self._call_json(prompt)

    async def refine_workflow(self, existing: dict[str, Any], instruction: str) -> dict[str, Any]:
        nodes_meta = json.dumps(list_registered_nodes(), indent=2)
        prompt = (
            "Modify the existing WorkflowDefinition v1 according to the instruction using ONLY registered node types.\n"
            f"Registered nodes:\n{nodes_meta}\n\n"
            f"Existing workflow:\n{json.dumps(existing)}\n\n"
            f"Refinement instruction: {instruction}\n\n"
            'Return JSON: {"workflow": <WorkflowDefinition>, "explanation": "...", "clarifications": []}'
        )
        return await self._call_json(prompt)

    async def explain_workflow(self, existing: dict[str, Any]) -> str:
        res = await self._call_json(
            f'Explain this workflow in 2-3 clear sentences. Return JSON {{"explanation": "..."}}:\n{json.dumps(existing)}'
        )
        return str(res.get("explanation", ""))

    async def troubleshoot(
        self,
        workflow: dict[str, Any],
        execution_summary: dict[str, Any],
        question: str,
    ) -> dict[str, Any]:
        prompt = (
            "Analyze this failed workflow execution and explain what failed, why, and whether retry is safe.\n"
            f"Question: {question}\nWorkflow: {json.dumps(workflow)}\nExecution: {json.dumps(execution_summary)}\n"
            'Return JSON: {"failed_node_id": str|null, "root_cause": str, "meaning": str, "suggested_fixes": [str], "safe_to_retry": bool}'
        )
        return await self._call_json(prompt)

    async def run_ai_node(self, node_type: str, config: dict[str, Any], text: str) -> dict[str, Any]:
        if node_type == "ai.extract":
            fields = config.get("fields") or []
            prompt = (
                f"Extract these fields from the text: {json.dumps(fields)}.\n"
                f"Instructions: {config.get('instructions', '')}\n"
                f"Text:\n{text}\n\n"
                'Return ONLY JSON: {"extracted": {<field>: <value>}}'
            )
            return await self._call_json(prompt)
        if node_type == "ai.classify":
            categories = config.get("categories") or ["general"]
            prompt = (
                f"Classify the text into one of these categories: {json.dumps(categories)}.\n"
                f"Text:\n{text}\n\n"
                'Return ONLY JSON: {"category": "<chosen>", "confidence": 0.95}'
            )
            return await self._call_json(prompt)
        if node_type == "ai.summarize":
            prompt = (
                f"Summarize the following content in style '{config.get('style', 'concise')}' "
                f"(max {config.get('max_words', 120)} words).\nContent:\n{text}\n\n"
                'Return ONLY JSON: {"summary": "..."}'
            )
            return await self._call_json(prompt)
        return {}


class OpenAILLMProvider:
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def _call_json(self, prompt: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": "gpt-4o-mini",
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return json.loads(content)

    async def generate_workflow(self, instruction: str) -> dict[str, Any]:
        nodes_meta = json.dumps(list_registered_nodes(), indent=2)
        prompt = (
            "Generate a valid WorkflowDefinition v1 JSON using ONLY registered node types.\n"
            f"Registered nodes:\n{nodes_meta}\nInstruction: {instruction}\n"
            'Return JSON: {"workflow": <WorkflowDefinition>, "explanation": "...", "clarifications": []}'
        )
        return await self._call_json(prompt)

    async def refine_workflow(self, existing: dict[str, Any], instruction: str) -> dict[str, Any]:
        prompt = (
            f"Modify this WorkflowDefinition v1:\n{json.dumps(existing)}\nInstruction: {instruction}\n"
            'Return JSON: {"workflow": <WorkflowDefinition>, "explanation": "...", "clarifications": []}'
        )
        return await self._call_json(prompt)

    async def explain_workflow(self, existing: dict[str, Any]) -> str:
        res = await self._call_json(
            f'Explain this workflow concisely. Return JSON {{"explanation": "..."}}:\n{json.dumps(existing)}'
        )
        return str(res.get("explanation", ""))

    async def troubleshoot(
        self,
        workflow: dict[str, Any],
        execution_summary: dict[str, Any],
        question: str,
    ) -> dict[str, Any]:
        prompt = (
            f"Question: {question}\nWorkflow: {json.dumps(workflow)}\nExecution: {json.dumps(execution_summary)}\n"
            'Return JSON: {"failed_node_id": str|null, "root_cause": str, "meaning": str, "suggested_fixes": [str], "safe_to_retry": bool}'
        )
        return await self._call_json(prompt)

    async def run_ai_node(self, node_type: str, config: dict[str, Any], text: str) -> dict[str, Any]:
        if node_type == "ai.extract":
            fields = config.get("fields") or []
            return await self._call_json(
                f'Extract fields {json.dumps(fields)} from:\n{text}\nReturn JSON: {{"extracted": {{...}}}}'
            )
        if node_type == "ai.classify":
            categories = config.get("categories") or ["general"]
            return await self._call_json(
                f'Classify into {json.dumps(categories)}:\n{text}\nReturn JSON: {{"category": "...", "confidence": 0.9}}'
            )
        if node_type == "ai.summarize":
            return await self._call_json(
                f'Summarize concisely:\n{text}\nReturn JSON: {{"summary": "..."}}'
            )
        return {}


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    provider = (_RUNTIME_AI_CONFIG.get("provider") or settings.llm_provider).lower()
    runtime_key = _RUNTIME_AI_CONFIG.get("api_key", "")
    if provider == "gemini" and (runtime_key or settings.gemini_api_key):
        return GeminiLLMProvider(runtime_key or settings.gemini_api_key)
    if provider == "openai" and (runtime_key or settings.openai_api_key):
        return OpenAILLMProvider(runtime_key or settings.openai_api_key)
    return FakeLLMProvider()
