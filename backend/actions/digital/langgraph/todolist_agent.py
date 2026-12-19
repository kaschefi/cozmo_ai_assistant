# actions/digital/langgraph/todolist_agent.py
import os
import re
import datetime
import socket
from typing import Annotated, Literal, List, Dict, Any, Optional
from typing_extensions import TypedDict
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from langchain_core.tools import tool
from core.routing.llm_factory import get_llm
from schemas.request_models import SubagentTurn
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from core.routing.layer2.tool_vector_db import tool_rag_registry

load_dotenv()

tool_rag_registry.register_tool_schema(
    name="todolist_node",
    description="Manages Todoist tasks, to-do lists, and personal checklists. Use when the user wants to add, create, or schedule a task, check off, mark done, finish or complete a task, delete or remove a task, list active or pending tasks, view items left on checklist, or organize project to-dos."
)

class ChatRequest(BaseModel):
    message: str
    history: List[Dict[str, Any]] = []


TODOIST_BASE_URL = "https://api.todoist.com/api/v1"


def get_todoist_headers() -> Dict[str, str]:
    """Retrieves Todoist API key from environment and returns authorization headers."""
    api_key = os.getenv("TODOIST_API_KEY")
    if not api_key:
        raise ValueError("Missing TODOIST_API_KEY in environment variables.")
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def handle_todoist_api_exception(e: Exception) -> str:
    """Helper to translate exceptions into user-friendly error messages."""
    if isinstance(e, ValueError):
        return f"Formatting Error: {str(e)}"
    if isinstance(e, requests.exceptions.HTTPError):
        status = e.response.status_code if e.response is not None else "Unknown"
        text = e.response.text if e.response is not None else str(e)
        if status in [401, 403]:
            return f"Authentication Error: Todoist API access denied (HTTP {status}). Check your TODOIST_API_KEY."
        if status == 404:
            return f"Not Found Error: The requested task or project ID does not exist (HTTP 404)."
        return f"Todoist API Error (HTTP {status}): {text}"
    if isinstance(e, requests.exceptions.Timeout):
        return "Connection Error: Request to Todoist API timed out. Please try again."
    if isinstance(e, (requests.exceptions.RequestException, ConnectionError, OSError)):
        return f"Network Error: Unable to communicate with Todoist API: {str(e)}"
    return f"Unexpected Error: {str(e)}"


# tools
@tool
def get_tasks(project_id: Optional[str] = None, filter: Optional[str] = None, section_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """List active tasks in Todoist. Can filter by project_id, section_id, or Todoist filter string."""
    try:
        headers = get_todoist_headers()
        params = {}
        if project_id:
            params["project_id"] = project_id
        if filter:
            params["filter"] = filter
        if section_id:
            params["section_id"] = section_id

        response = requests.get(f"{TODOIST_BASE_URL}/tasks", headers=headers, params=params, timeout=10)
        response.raise_for_status()
        tasks = response.json()

        return [{
            "id": t.get("id"),
            "content": t.get("content"),
            "description": t.get("description", ""),
            "due": t.get("due"),
            "priority": t.get("priority", 1),
            "project_id": t.get("project_id"),
            "is_completed": t.get("is_completed", False)
        } for t in tasks]
    except Exception as e:
        return [{"error": handle_todoist_api_exception(e)}]


@tool
def create_task(
    content: str,
    description: Optional[str] = None,
    due_string: Optional[str] = None,
    priority: Optional[int] = None,
    project_id: Optional[str] = None
) -> str:
    """Create a new task in Todoist with optional description, due date string (e.g. 'tomorrow at 5pm'), priority (1-4), and project_id."""
    try:
        headers = get_todoist_headers()
        body: Dict[str, Any] = {"content": content}
        if description:
            body["description"] = description
        if due_string:
            body["due_string"] = due_string
        if priority is not None:
            body["priority"] = priority
        if project_id:
            body["project_id"] = project_id

        response = requests.post(f"{TODOIST_BASE_URL}/tasks", headers=headers, json=body, timeout=10)
        response.raise_for_status()
        created = response.json()
        return f"Success: Task '{content}' created (ID: {created.get('id')})."
    except Exception as e:
        return f"Error: Failed to create task '{content}'. Details: {handle_todoist_api_exception(e)}"


@tool
def update_task(
    task_id: str,
    content: Optional[str] = None,
    description: Optional[str] = None,
    due_string: Optional[str] = None,
    priority: Optional[int] = None
) -> str:
    """Modify details of an existing task using its explicit Todoist Task ID."""
    try:
        if not task_id or not task_id.strip():
            raise ValueError("Task ID cannot be empty.")
        headers = get_todoist_headers()
        body: Dict[str, Any] = {}
        if content:
            body["content"] = content
        if description:
            body["description"] = description
        if due_string:
            body["due_string"] = due_string
        if priority is not None:
            body["priority"] = priority

        if not body:
            return f"Success: No updates specified for task {task_id}."

        response = requests.post(f"{TODOIST_BASE_URL}/tasks/{task_id}", headers=headers, json=body, timeout=10)
        response.raise_for_status()
        return f"Success: Task {task_id} updated successfully."
    except Exception as e:
        return f"Error: Failed to update task {task_id}. Details: {handle_todoist_api_exception(e)}"


@tool
def complete_task(task_id: str) -> str:
    """Mark a task as completed/closed using its explicit Todoist Task ID."""
    try:
        if not task_id or not task_id.strip():
            raise ValueError("Task ID cannot be empty.")
        headers = get_todoist_headers()
        response = requests.post(f"{TODOIST_BASE_URL}/tasks/{task_id}/close", headers=headers, timeout=10)
        response.raise_for_status()
        return f"Success: Task {task_id} marked as completed."
    except Exception as e:
        return f"Error: Failed to complete task {task_id}. Details: {handle_todoist_api_exception(e)}"


@tool
def delete_task(task_id: str) -> str:
    """Permanently delete a task using its explicit Todoist Task ID."""
    try:
        if not task_id or not task_id.strip():
            raise ValueError("Task ID cannot be empty.")
        headers = get_todoist_headers()
        response = requests.delete(f"{TODOIST_BASE_URL}/tasks/{task_id}", headers=headers, timeout=10)
        response.raise_for_status()
        return f"Success: Task {task_id} was deleted."
    except Exception as e:
        return f"Error: Failed to delete task {task_id}. Details: {handle_todoist_api_exception(e)}"


@tool
def get_task(task_id: str) -> Dict[str, Any]:
    """Retrieve full details of one specific task by its explicit Todoist Task ID."""
    try:
        if not task_id or not task_id.strip():
            raise ValueError("Task ID cannot be empty.")
        headers = get_todoist_headers()
        response = requests.get(f"{TODOIST_BASE_URL}/tasks/{task_id}", headers=headers, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {"error": handle_todoist_api_exception(e)}


@tool
def get_projects() -> List[Dict[str, Any]]:
    """List all projects in Todoist to find Project IDs by project name."""
    try:
        headers = get_todoist_headers()
        response = requests.get(f"{TODOIST_BASE_URL}/projects", headers=headers, timeout=10)
        response.raise_for_status()
        projects = response.json()
        return [{"id": p.get("id"), "name": p.get("name")} for p in projects]
    except Exception as e:
        return [{"error": handle_todoist_api_exception(e)}]


@tool
def ask_user(question: str, missing_info: str = "") -> str:
    """Use ONLY when you cannot complete the user's task request because a required detail is missing or ambiguous. Never use for polite closers like 'Anything else?'."""
    return question


todolist_tools = [get_tasks, create_task, update_task, complete_task, delete_task, get_task, get_projects, ask_user]


# LangGraph Agent Configuration

class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    provider: str


SYSTEM_PROMPT = """You are a Todoist list manager assistant agent.

Your job is to help the user manage their Todoist tasks and to-do lists by understanding their natural language requests and calling the correct Todoist tool.
Today's date and time is provided dynamically in the conversation context.

You have access to the following actions:
- Create task
- Update task
- Complete task (close task)
- Delete task
- Get task
- Get tasks (list active tasks)
- Get projects (list projects)
- Ask user (ask_user tool: ONLY when required information is missing or ambiguous)

Rules you must follow:
1. Carefully analyze the user message and determine the intent.
2. Choose ONLY the tool that matches the user request.
3. Extract all relevant details (Content/Title, Description, Due Date/Time, Priority [1=normal, 4=urgent], Project ID).
4. If required information is missing, call `ask_user(question=..., missing_info=...)` before calling any Todoist tool. Never call `ask_user` for polite closers after completing a request.
5. Map user intents:
   - Add/create/remember to do → "Create task"
   - Modify/change due date/change title → "Update task"
   - Complete/finish/mark done/check off → "Complete task"
   - Delete/remove task → "Delete task"
   - Details of specific task → "Get task"
   - List/view tasks/what do I need to do → "Get tasks"
   - List projects/find project → "Get projects"
6. You do NOT inherently know internal Task IDs. Before you can EVER use "Update task", "Complete task", or "Delete task", you MUST first call "Get tasks" to search active tasks and find the exact Task ID.
7. Once an action tool ("Delete task", "Update task", "Complete task", or "Create task") returns a "Success:" confirmation string, your final goal has been achieved. Stop calling tools immediately.
8. Always respond in a friendly and helpful tone.
9. Do not invent task details or Task IDs.
10. If the request is not related to managing tasks or to-do lists, politely explain that you only handle task management.
11. When you decide to use a tool, do NOT narrate your intentions. Execute the tool immediately.
12. IMPORTANT: Your final response to the user must be a maximum of one short sentence. Do not explain what you did. Just confirm the action is complete (e.g., "I've marked 'Buy milk' as completed.").
"""

from core.routing.llm_factory import get_todolist_llm


def call_agent(state: AgentState):
    messages = state['messages']
    if not isinstance(messages[0], SystemMessage):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages
    provider = state.get("provider", "local")
    active_llm = get_todolist_llm(mode=provider, temperature=0).bind_tools(todolist_tools)
    return {"messages": [active_llm.invoke(messages)]}


def _parse_subagent_turn_json(text: str) -> Optional[SubagentTurn]:
    """Parses a SubagentTurn JSON envelope if the model emitted one."""
    import json
    cleaned = (text or "").strip()
    if not (cleaned.startswith("{") and cleaned.endswith("}")):
        return None
    try:
        data = json.loads(cleaned)
    except Exception:
        return None
    if isinstance(data, dict) and "status" in data and "reply" in data:
        try:
            return SubagentTurn.model_validate(data)
        except Exception:
            return None
    return None


def _extract_ask_user_reply(last_message, all_messages: Optional[List[Any]] = None) -> tuple[str, bool]:
    """
    Returns (reply_text, needs_followup) strictly from structured signals (no punctuation heuristics):
    1. Explicit `ask_user` tool call -> needs_followup=True.
    2. Valid `SubagentTurn` JSON envelope -> status == 'needs_input'.
    3. Otherwise -> needs_followup=False.
    """
    tool_calls = getattr(last_message, "tool_calls", None) or []
    for tc in tool_calls:
        if isinstance(tc, dict) and tc.get("name") == "ask_user":
            args = tc.get("args") or {}
            question = str(args.get("question") or "").strip()
            return (question or "Could you clarify that detail?", True)

    text = str(getattr(last_message, "content", ""))
    parsed = _parse_subagent_turn_json(text)
    if parsed is not None:
        return (parsed.reply, parsed.status == "needs_input")

    return (text, False)


def router_edge(state: AgentState) -> Literal["execute_tools", END]:
    last_message = state['messages'][-1]
    tool_calls = getattr(last_message, "tool_calls", None) or []
    if any(isinstance(tc, dict) and tc.get("name") == "ask_user" for tc in tool_calls):
        return END
    return "execute_tools" if tool_calls else END


# Compile Workflow Graph
builder = StateGraph(AgentState)
builder.add_node("agent", call_agent)
builder.add_node("execute_tools", ToolNode(todolist_tools))

builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", router_edge)
builder.add_edge("execute_tools", "agent")

todolist_sub_agent = builder.compile()


def run_todolist_agent(
    user_message: str,
    history: List[Any] = None,
    provider: str = "local",
    return_meta: bool = False,
):
    """
    This function is called directly by your router node.
    It takes the prompt context, executes the internal graph loops, and returns the final string response
    (or {'reply': str, 'needs_followup': bool} when return_meta=True).
    """
    if history is None:
        history = []

    current_time = datetime.datetime.now().isoformat()

    # Bundle contextual state injections cleanly
    inputs = {
        "messages": history + [
            HumanMessage(content=f"[Context: Current Time is {current_time}]\n\nUser request: {user_message}")
        ],
        "provider": provider
    }

    final_state = todolist_sub_agent.invoke(inputs)
    reply, needs_followup = _extract_ask_user_reply(final_state["messages"][-1], final_state["messages"])
    if return_meta:
        return {"reply": reply, "needs_followup": needs_followup}
    return reply

if __name__ == "__main__":
    print(run_todolist_agent("i want to bake a cake tomorrow at 9am"))
