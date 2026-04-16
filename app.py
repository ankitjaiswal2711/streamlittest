from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import ollama
import json
from typing import List

# Initialize FastAPI application with a title
app = FastAPI(title="Ollama Financial Chat API")

# Define the structure for an individual message in the chat
class Message(BaseModel):
    role: str
    content: str

# Define the structure for the incoming chat request
class ChatRequest(BaseModel):
    messages: List[Message]
    model: str = "llama3.2" # Suggest using a tool-calling capable model like llama3.2

# Internal Mock APIs
def get_risk_or_return(entity_name: str, metric: str) -> str:
    """Internal API to get the risk or return of a fund or model."""

    print ("get_risk_or_return")
    # Mock data source simulating a database or external service
    data = {
        "fund a": {"name": "fund a", "return": 15, "return_str": "15%"},
        "fund b": {"name": "fund b", "return": 11, "return_str": "11%"},
        "fund c": {"name": "fund c", "return": 8, "return_str": "8%"},
        "fund d": {"name": "fund d", "return": 2, "return_str": "2%"},
        "model x": {"name": "model x", "return": 5, "return_str": "5%"}
    }
    
    # Retrieve the entity and metric, handling case-insensitivity
    entity = data.get(entity_name.lower())
    if entity:
        value = entity.get(metric.lower())
        if value:
            # Return the result as a JSON string
            return json.dumps({"entity": entity_name, "metric": metric, "value": value})
    
    # Return an error message if the entity or metric is not found
    return json.dumps({"error": f"Could not find {metric} for {entity_name}"})

def get_all_funds_performance() -> str:
    """Internal API to retrieve the return metrics for all available funds to allow comparison."""
    
    print ("get_all_funds_performance")

    # Mock database query that returns everything
    data = {
        "fund a": {"name": "fund a", "return": 15, "return_str": "15%"},
        "fund b": {"name": "fund b", "return": 11, "return_str": "11%"},
        "fund c": {"name": "fund c", "return": 8, "return_str": "8%"},
        "fund d": {"name": "fund d", "return": 2, "return_str": "2%"},
        "model x": {"name": "model x", "return": 5, "return_str": "5%"}
    }
    return json.dumps(data)

# A registry mapping tool names to their corresponding Python functions
AVAILABLE_TOOLS = {
    "get_risk_or_return": get_risk_or_return,
    "get_all_funds_performance": get_all_funds_performance
}

# Define the tool schema for Ollama to understand what tools are available and how to use them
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
    },
    {
        "type": "function",
        "function": {
            "name": "get_all_funds_performance",
            "description": "Retrieve the performance and return metrics for all available funds. Use this to compare funds or find top performers.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    }
]

@app.post("/chat")
def chat_endpoint(request: ChatRequest):
    """
    Endpoint to handle chat requests. It forwards the request to Ollama,
    handles any tool calls requested by the model, and returns the final response.
    """
    print ("Called endpoint '/chat'")
    # Convert incoming messages from Pydantic models to a list of dictionaries
    messages = [{"role": m.role, "content": m.content} for m in request.messages]
    
    # Inject a system prompt to establish the assistant's persona and mandate greetings
    # This ensures the model behaves as a helpful financial assistant
    if not any(m['role'] == 'system' for m in messages):
         messages.insert(0, {
             "role": "system", 
             "content": "You are a helpful and polite assistant."
         })

    try:
        print("message=",messages)
        # Make the first call to the Ollama using the library
        response = ollama.chat(
            model=request.model,
            messages=messages
            #tools=TOOLS_SCHEMA
        )
        
        print ("first response: ",response)

        # In the Python library, response is a dict-like object
        message = response.get("message", {})

        # Check if Ollama decided to call a tool based on the user's prompt
        if message.get("tool_calls"):
            # Add the assistant's tool call request to the message history so context is maintained
            messages.append(message)
         
            # Process each requested tool call
            for tool_call in message["tool_calls"]:
                function_name = tool_call["function"]["name"]
                arguments = tool_call["function"]["arguments"]
                
                # Verify the requested tool is available in our registry
                if function_name in AVAILABLE_TOOLS:
                    # Execute our internal API function with the provided arguments
                    tool_response = AVAILABLE_TOOLS[function_name](**arguments)
                    
                    # Add the result of the tool execution as a new 'tool' role message
                    messages.append({
                        "role": "tool",
                        "content": tool_response
                    })
                    
            # Make the second call to the Ollama API to generate the final response with the tool output
            second_response = ollama.chat(
                model=request.model,
                messages=messages,
                tools=TOOLS_SCHEMA
            )
            
            print ("second response: ",second_response)

            # Return the final response generated by the model
            return {"response": second_response.get("message", {}).get("content", "")}
            
        else:
            # If no tools were called, just return the standard response from the first call
            return {"response": message.get("content", "")}
            
    except Exception as e:
        # Handle any network, model missing, or library errors gracefully
        raise HTTPException(status_code=500, detail=f"Error communicating with Ollama: {str(e)}")

@app.get("/")
def read_root():
    """Simple health check and welcome endpoint."""
    return {"message": "Welcome to the Ollama Financial Chat API. Send POST requests to /chat."}

if __name__ == "__main__":
    import uvicorn
    # Use standard uvicorn command: uvicorn app:app --reload
    # Run the FastAPI application using Uvicorn server
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)