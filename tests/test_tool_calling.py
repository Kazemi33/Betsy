"""Step 0 of decision log #2: can my school models (Portkey) call a tool?

One request per model, with one fake tool. Pass = the model answers with a tool call
to list_low_stock_parts instead of plain text.

    python tests/test_tool_calling.py
"""
import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

APP_DIR = Path(__file__).resolve().parent.parent
load_dotenv(APP_DIR / ".env")

MODELS = ["DeepSeek-V4-Flash", "openai/gpt-oss-120b"]

TOOLS = [{
    "type": "function",
    "function": {
        "name": "list_low_stock_parts",
        "description": "Find purchased parts where the stock is below the reorder point.",
        "parameters": {
            "type": "object",
            "properties": {
                "max_results": {"type": "integer", "description": "How many parts to return."},
            },
            "required": [],
        },
    },
}]

QUESTION = "Which parts will run out soon? Use your tools."

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"), base_url="https://api.portkey.ai/v1")
results = []

for model in MODELS:
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": QUESTION}],
            tools=TOOLS,
            max_tokens=300,
        )
        message = response.choices[0].message
        calls = [{"name": c.function.name, "arguments": c.function.arguments} for c in message.tool_calls or []]
        passed = any(c["name"] == "list_low_stock_parts" for c in calls)
        result = {
            "model": model,
            "answered_by": response.model,  # Portkey can silently use another model
            "passed": passed,
            "tool_calls": calls,
            "text": message.content,
            "tokens": response.usage.total_tokens if response.usage else None,
        }
    except Exception as error:
        result = {"model": model, "passed": False, "error": str(error)}
    results.append(result)
    print(json.dumps(result, indent=2))

out = APP_DIR / "tests" / "results" / f"tool_calling_{datetime.now():%Y%m%d_%H%M%S}.json"
out.write_text(json.dumps(results, indent=2), encoding="utf8")
print("saved", out)
