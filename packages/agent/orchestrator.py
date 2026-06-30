import json
from typing import Any

from core.settings import settings
from openai import OpenAI
from sqlalchemy.orm import Session

from agent.tools import SYSTEM_PROMPT, TOOL_DEFINITIONS, execute_tool


def run_agent_chat(
    db: Session,
    messages: list[dict[str, str]],
    max_turns: int = 5,
) -> dict[str, Any]:
    if not settings.openai_api_key:
        return _fallback_response(db, messages)

    client = OpenAI(api_key=settings.openai_api_key)
    conversation = [{"role": "system", "content": SYSTEM_PROMPT}, *messages]
    tool_calls_log: list[dict[str, Any]] = []

    for _ in range(max_turns):
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=conversation,
            tools=TOOL_DEFINITIONS,
            tool_choice="auto",
        )
        message = response.choices[0].message

        if message.tool_calls:
            conversation.append(
                {
                    "role": "assistant",
                    "content": message.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in message.tool_calls
                    ],
                }
            )
            for tc in message.tool_calls:
                result = execute_tool(db, tc.function.name, tc.function.arguments)
                tool_calls_log.append({"tool": tc.function.name, "result_preview": result[:500]})
                conversation.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result,
                    }
                )
            continue

        return {
            "reply": message.content or "",
            "tool_calls": tool_calls_log,
            "mode": "openai",
        }

    return {
        "reply": "I need more steps to complete this request. Please try a simpler question.",
        "tool_calls": tool_calls_log,
        "mode": "openai",
    }


def _fallback_response(db: Session, messages: list[dict[str, str]]) -> dict[str, Any]:
    """Deterministic fallback when no OpenAI key is configured."""
    from agent.tools import get_drift, get_portfolio_summary

    last = messages[-1]["content"].lower() if messages else ""
    tool_calls_log: list[dict[str, Any]] = []

    if "drift" in last or "allocation" in last or "overweight" in last:
        result = get_drift(db)
        tool_calls_log.append({"tool": "get_drift", "result_preview": json.dumps(result)[:500]})
        items = result.get("items", [])
        lines = [
            f"Portfolio drift analysis (max drift: {result.get('max_drift_pct')}%, "
            f"needs rebalance: {result.get('needs_rebalance')}):"
        ]
        for item in items:
            lines.append(
                f"- {item['asset_class']}: {item['current_pct']}% current vs "
                f"{item['target_pct']}% target (delta {item['delta_pct']:+.1f}%)"
            )
        reply = "\n".join(lines)
    else:
        result = get_portfolio_summary(db)
        tool_calls_log.append(
            {"tool": "get_portfolio_summary", "result_preview": json.dumps(result)[:500]}
        )
        total = result.get("total_value", 0)
        alloc = result.get("allocation_by_asset_class", {}).get("percentages", {})
        alloc_lines = ", ".join(f"{k}: {v:.1f}%" for k, v in alloc.items())
        reply = (
            f"Portfolio summary: ${total:,.2f} total across "
            f"{result.get('holdings_count', 0)} holdings. "
            f"Allocation: {alloc_lines}. "
            f"(Set OPENAI_API_KEY for full conversational agent.)"
        )

    return {"reply": reply, "tool_calls": tool_calls_log, "mode": "fallback"}
