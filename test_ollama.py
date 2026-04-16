import ollama
import json

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "get_risk_or_return",
            "description": "Get the risk or return metric for a specific fund or model.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entity_name": {
                        "type": "string",
                        "description": "The name of the fund or model (e.g., 'Fund A', 'Fund B', 'Model X')"
                    },
                    "metric": {
                        "type": "string",
                        "enum": ["risk", "return"],
                        "description": "The specific metric to retrieve, either 'risk' or 'return'"
                    }
                },
                "required": ["entity_name", "metric"]
            }
        }
    }
]

messages = [{"role": "user", "content": "What is the return of Fund A?"}]

response = ollama.chat(
    model="llama3.2",
    messages=messages,
    tools=TOOLS_SCHEMA
)

print(json.dumps(response, indent=2))
