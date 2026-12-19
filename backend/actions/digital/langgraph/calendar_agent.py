# actions/digital/langgraph/calendar_agent.py
import os
import re
import datetime
import socket
from typing import Annotated, Literal, List, Dict, Any, Optional
from typing_extensions import TypedDict
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google.auth.exceptions import RefreshError
from googleapiclient.errors import HttpError
from googleapiclient.discovery import build
from langchain_core.tools import tool
from core.routing.llm_factory import get_llm
from schemas.request_models import SubagentTurn
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

load_dotenv()
app = FastAPI(title="Google Calendar Sub-Agent API")


class ChatRequest(BaseModel):
    message: str
    history: List[Dict[str, Any]] = []


def format_iso_datetime(dt_str: str) -> str:
    """
    Validates and normalizes date/time strings into strict ISO 8601 format for Google Calendar API.
    If timezone offset is missing, appends UTC 'Z' or local offset.
    """
    dt_str = dt_str.strip()
    
    def clean_iso(dt_obj):
        iso = dt_obj.isoformat()
        if iso.endswith("+00:00"):
            iso = iso[:-6] + "Z"
        return iso
    
    # Try parsing standard formats
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    ):
        try:
            dt = datetime.datetime.strptime(dt_str, fmt)
            if dt.tzinfo is None:
                if fmt == "%Y-%m-%d":
                    dt = datetime.datetime.combine(dt.date(), datetime.time.min)
                return clean_iso(dt) + "Z"
            return clean_iso(dt)
        except ValueError:
            continue

    # If datetime.fromisoformat works, use it
    try:
        dt = datetime.datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return clean_iso(dt) + "Z"
        return clean_iso(dt)
    except ValueError:
        pass

    raise ValueError(f"Invalid date/time format: '{dt_str}'. Must be an ISO 8601 string (e.g. YYYY-MM-DDTHH:MM:SSZ).")


TOKEN_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "google_token.json")

def get_calendar_service():
    """Builds the calendar client using server-side credentials with local file persistence and automatic refresh handling."""
    creds = None

    # 1. Try loading from the persisted token file
    if os.path.exists(TOKEN_FILE):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_FILE)
            # If the user changed credentials in the environment variables, discard the cache
            env_client_id = os.getenv("GOOGLE_CLIENT_ID")
            env_refresh_token = os.getenv("GOOGLE_REFRESH_TOKEN")
            if (env_client_id and creds.client_id != env_client_id) or \
               (env_refresh_token and creds.refresh_token != env_refresh_token):
                creds = None
        except Exception:
            creds = None

    # 2. If no credentials loaded (or cache was discarded), load from environment variables
    if not creds:
        token = os.getenv("GOOGLE_ACCESS_TOKEN")
        refresh_token = os.getenv("GOOGLE_REFRESH_TOKEN")
        client_id = os.getenv("GOOGLE_CLIENT_ID")
        client_secret = os.getenv("GOOGLE_CLIENT_SECRET")

        if not all([token, refresh_token, client_id, client_secret]):
            raise ValueError("Missing one or more Google OAuth environment variables (GOOGLE_ACCESS_TOKEN, GOOGLE_REFRESH_TOKEN, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET).")

        creds = Credentials(
            token=token,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret
        )

    # 3. If credentials are not valid (e.g. expired access token), refresh them
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                # Save the updated credentials to the token file
                with open(TOKEN_FILE, 'w') as token_f:
                    token_f.write(creds.to_json())
            except RefreshError as re:
                raise ValueError(
                    f"Google OAuth refresh token has expired or is invalid: {re}. "
                    "If this happens often, please ensure your Google Cloud Project's OAuth Consent Screen "
                    "publishing status is set to 'In Production' so that tokens do not expire after 7 days."
                )
            except Exception as e:
                raise ValueError(f"Failed to refresh Google OAuth token: {e}")
        else:
            raise ValueError("Google OAuth credentials are invalid and cannot be refreshed.")
    else:
        # If valid but file doesn't exist yet, save it
        if not os.path.exists(TOKEN_FILE):
            try:
                with open(TOKEN_FILE, 'w') as token_f:
                    token_f.write(creds.to_json())
            except Exception:
                pass

    return build('calendar', 'v3', credentials=creds)


# tools
def handle_api_exception(e: Exception) -> str:
    """Helper to translate exceptions into user-friendly error messages."""
    if isinstance(e, ValueError):
        return f"Formatting Error: {str(e)}"
    if isinstance(e, HttpError):
        status = e.resp.status
        reason = e.reason
        if status in [401, 403]:
            return f"Authentication Error: Google Calendar API access was denied (HTTP {status}). The access token or refresh token is likely invalid or expired."
        if status == 400:
            return f"API Request Error: Google Calendar API rejected the request (HTTP {status}). This might be due to a malformed ID, invalid fields, or date range conflicts."
        return f"Google Calendar API Error (HTTP {status}): {reason}"
    if isinstance(e, RefreshError):
        return f"Authentication Error: Google OAuth token refresh failed: {str(e)}"
    if isinstance(e, socket.timeout):
        return "Connection Error: The request to Google Calendar API timed out. Please try again."
    if isinstance(e, (ConnectionError, OSError)):
        return f"Network Error: Unable to communicate with Google Calendar API: {str(e)}"
    return f"Unexpected Error: {str(e)}"


# tools
@tool
def get_many_events(time_min: str, time_max: str, query: Optional[str] = None) -> List[Dict[str, Any]]:
    """List calendar events within a specific ISO 8601 time range to check for conflicts or find IDs."""
    try:
        norm_time_min = format_iso_datetime(time_min)
        norm_time_max = format_iso_datetime(time_max)
        service = get_calendar_service()
        events_result = service.events().list(
            calendarId='primary', timeMin=norm_time_min, timeMax=norm_time_max,
            q=query, singleEvents=True, orderBy='startTime'
        ).execute()
        return [{
            "id": e.get("id"),
            "summary": e.get("summary"),
            "start": e.get("start", {}).get("dateTime") or e.get("start", {}).get("date"),
            "end": e.get("end", {}).get("dateTime") or e.get("end", {}).get("date")
        } for e in events_result.get('items', [])]
    except Exception as e:
        return [{"error": handle_api_exception(e)}]


def _find_overlapping_events(service, norm_start: str, norm_end: str) -> List[Dict[str, Any]]:
    """Returns non-cancelled calendar events overlapping [norm_start, norm_end]."""
    events_result = service.events().list(
        calendarId='primary',
        timeMin=norm_start,
        timeMax=norm_end,
        singleEvents=True,
        orderBy='startTime',
    ).execute()
    return [
        e for e in events_result.get('items', [])
        if e.get("status") != "cancelled"
    ]


@tool
def create_event(title: str, start_time: str, end_time: str, location: Optional[str] = None,
                 description: Optional[str] = None) -> str:
    """Create a new calendar event. Automatically checks for overlapping events in Python before inserting. Times must be strict ISO 8601 strings."""
    try:
        norm_start = format_iso_datetime(start_time)
        norm_end = format_iso_datetime(end_time)
        service = get_calendar_service()

        conflicts = _find_overlapping_events(service, norm_start, norm_end)
        if conflicts:
            summary_parts = []
            for ev in conflicts[:3]:
                ev_title = ev.get("summary") or "Untitled event"
                ev_start = ev.get("start", {}).get("dateTime") or ev.get("start", {}).get("date") or ""
                ev_end = ev.get("end", {}).get("dateTime") or ev.get("end", {}).get("date") or ""
                summary_parts.append(f"'{ev_title}' ({ev_start} to {ev_end})")
            return (
                f"Conflict: Cannot create '{title}' from {norm_start} to {norm_end} because it overlaps with "
                + ", ".join(summary_parts)
                + ". Ask the user if they would like a different time."
            )

        body = {
            'summary': title, 'location': location, 'description': description,
            'start': {'dateTime': norm_start}, 'end': {'dateTime': norm_end}
        }
        created = service.events().insert(calendarId='primary', body=body).execute()
        return f"Success: Event '{title}' created from {norm_start} to {norm_end} (ID: {created.get('id')})."
    except Exception as e:
        return f"Error: Failed to create event '{title}'. Details: {handle_api_exception(e)}"


@tool
def update_event(event_id: str, updates: Dict[str, Any]) -> str:
    """Modify details of an existing event using its strict Event ID."""
    try:
        if not event_id or not event_id.strip():
            raise ValueError("Event ID cannot be empty.")
            
        validated_updates = updates.copy()
        if 'start' in validated_updates:
            if isinstance(validated_updates['start'], str):
                validated_updates['start'] = format_iso_datetime(validated_updates['start'])
            elif isinstance(validated_updates['start'], dict) and 'dateTime' in validated_updates['start']:
                validated_updates['start']['dateTime'] = format_iso_datetime(validated_updates['start']['dateTime'])
                
        if 'end' in validated_updates:
            if isinstance(validated_updates['end'], str):
                validated_updates['end'] = format_iso_datetime(validated_updates['end'])
            elif isinstance(validated_updates['end'], dict) and 'dateTime' in validated_updates['end']:
                validated_updates['end']['dateTime'] = format_iso_datetime(validated_updates['end']['dateTime'])

        service = get_calendar_service()
        current_event = service.events().get(calendarId='primary', eventId=event_id).execute()
        
        for key, value in validated_updates.items():
            if key in ['start', 'end'] and isinstance(value, str):
                current_event[key] = {'dateTime': value}
            else:
                current_event[key] = value
                
        service.events().update(calendarId='primary', eventId=event_id, body=current_event).execute()
        return f"Success: Event {event_id} updated successfully."
    except Exception as e:
        return f"Error: Failed to update event {event_id}. Details: {handle_api_exception(e)}"


@tool
def delete_event(event_id: str) -> str:
    """Permanently remove or cancel an event using its strict Event ID."""
    try:
        if not event_id or not event_id.strip():
            raise ValueError("Event ID cannot be empty.")
        service = get_calendar_service()
        service.events().delete(calendarId='primary', eventId=event_id).execute()
        return f"Success: Event {event_id} was deleted."
    except Exception as e:
        return f"Error: Failed to delete event {event_id}. Details: {handle_api_exception(e)}"


@tool
def get_event(event_id: str) -> Dict[str, Any]:
    """Retrieve full details of one specific event by its ID."""
    try:
        if not event_id or not event_id.strip():
            raise ValueError("Event ID cannot be empty.")
        service = get_calendar_service()
        return service.events().get(calendarId='primary', eventId=event_id).execute()
    except Exception as e:
        return {"error": handle_api_exception(e)}


@tool
def ask_user(question: str, missing_info: str = "") -> str:
    """Use ONLY when you cannot complete the user's calendar request because a required detail is missing or ambiguous (e.g. which Monday, missing start time, unclear event). Never use for polite closers like 'Anything else?'."""
    return question


calendar_tools = [get_many_events, create_event, update_event, delete_event, get_event, ask_user]


# LangGraph Agent Configuration

class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    provider: str


SYSTEM_PROMPT = """You are a Google Calendar assistant agent.

Your job is to help the user manage their Google Calendar by understanding their natural language requests and calling the correct calendar tool.
Today's date and time is provided dynamically in the conversation context.

Available tools:
- create_event: Create an event (needs title, start_time, end_time in ISO 8601).
- update_event: Update an existing event by its event_id.
- delete_event: Delete an event by its event_id.
- get_event: Retrieve details of an event by its event_id.
- get_many_events: List events within a time range to check availability or find event IDs.
- ask_user: Ask a brief clarifying question when a required detail is missing or ambiguous.

Guidelines:
1. Intent Mapping:
   - To schedule/create an event: Call `create_event` DIRECTLY (default duration is 1 hour if no end time is given). `create_event` automatically checks Google Calendar for overlaps in Python — do NOT call `get_many_events` first and do NOT ask for confirmation when the slot is free.
   - To modify or delete an event: If you do not have the event_id, first call `get_many_events` to locate the event and obtain its event_id, then call `update_event` or `delete_event`.
   - To view events or schedule: Call `get_many_events`.
   - To view details of a specific event: Call `get_event`.
2. Do not invent details or event IDs. If mandatory information is missing and cannot be determined, call `ask_user(question=..., missing_info=...)` instead of guessing. Never call `ask_user` for polite follow-up closers after completing a request.
3. If the user's request is not related to Google Calendar, politely decline and state that you only handle calendar management.
4. When deciding to use a tool, invoke the tool directly without narrating your plan.
5. After an action tool (create_event, update_event, or delete_event) returns a result (Success, Conflict, or Error), your work is done. Do not call any further tools; provide a concise, friendly final sentence to the user (if Conflict, mention the conflicting event and ask for another time).
"""

CLOUD_SYSTEM_PROMPT = """You are a helpful Google Calendar assistant.
You MUST use the exact dates from the provided [Context: ...] block. Never calculate weekdays in your head.

Available tools:
- get_many_events(time_min, time_max): List calendar events within an ISO 8601 range (e.g. "2026-12-21T00:00:00Z" to "2026-12-21T23:59:59Z").
- create_event(title, start_time, end_time, description="", location=""): Create a new calendar event. Automatically checks for overlaps in Python before inserting.
- update_event(event_id, updates): Modify an existing event.
- delete_event(event_id): Remove an event.
- get_event(event_id): Retrieve full details of an event.
- ask_user(question, missing_info=""): ONLY when a required detail is missing or ambiguous and you cannot proceed without asking the user. Never use for polite closers like "Anything else?".

RULES:
1. When you need to call a tool, output ONLY a single raw JSON object with NO extra text, NO markdown fences, and NO filler phrases:
   {"name": "create_event", "arguments": {"title": "Meeting", "start_time": "YYYY-MM-DDT17:45:00Z", "end_time": "YYYY-MM-DDT18:45:00Z"}}
   Or to view events:
   {"name": "get_many_events", "arguments": {"time_min": "YYYY-MM-DDT00:00:00Z", "time_max": "YYYY-MM-DDT23:59:59Z"}}
   Or if required details are missing/ambiguous:
   {"name": "ask_user", "arguments": {"question": "What date and time should I schedule the meeting?", "missing_info": "start_time"}}
2. To schedule/create an event when title, date, and start time are known, output `create_event` DIRECTLY (default duration 1 hour if no end time is given). Do NOT call `get_many_events` first and do NOT ask for confirmation — `create_event` checks overlaps in Python automatically.
3. After a tool result is already present in the conversation:
   - For view-only queries (after `get_many_events` or `get_event`), reply concisely in plain text summarizing the events.
   - For modify/delete queries after `get_many_events`: if the target event_id is unambiguous, IMMEDIATELY output raw JSON for `update_event` or `delete_event`.
   - For `create_event`/`update_event`/`delete_event`, once the tool returns Success, Conflict, or Error, reply concisely in plain text (if Conflict, state the conflicting event and ask for another time).
   - If you ever need to ask a follow-up question in a final reply instead of calling a tool, output: {"status": "needs_input", "reply": "...", "missing_slot": "..."}.
4. If the user's request is not related to Google Calendar, politely decline in plain text.
"""

from core.routing.llm_factory import get_calendar_llm


_WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _build_date_context(now: Optional[datetime.datetime] = None) -> str:
    """Builds an explicit weekday + 7-day lookup table so LLMs never miscalculate dates."""
    if now is None:
        now = datetime.datetime.now()
    lines = [
        f"Current Time: {now.strftime('%A, %B %d, %Y at %H:%M')} ({now.strftime('%Y-%m-%dT%H:%M:%S')})",
        "Upcoming dates:",
        f"- Today ({now.strftime('%A')}): {now.strftime('%Y-%m-%d')}",
    ]
    tomorrow = now + datetime.timedelta(days=1)
    lines.append(f"- Tomorrow ({tomorrow.strftime('%A')}): {tomorrow.strftime('%Y-%m-%d')}")
    for offset in range(2, 8):
        day = now + datetime.timedelta(days=offset)
        lines.append(f"- {day.strftime('%A')}: {day.strftime('%Y-%m-%d')}")
    return "\n".join(lines)


def _resolve_target_date_str(user_text: str, now: Optional[datetime.datetime] = None) -> str:
    """Resolves a relative day/weekday mention in `user_text` to YYYY-MM-DD."""
    if now is None:
        now = datetime.datetime.now()
    low = (user_text or "").lower()
    if "tomorrow" in low:
        return (now + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    if "yesterday" in low:
        return (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    for idx, day_name in enumerate(_WEEKDAY_NAMES):
        if day_name.lower() in low:
            delta = (idx - now.weekday()) % 7
            if delta == 0 and any(w in low for w in ("next", "upcoming")):
                delta = 7
            return (now + datetime.timedelta(days=delta)).strftime("%Y-%m-%d")
    return now.strftime("%Y-%m-%d")


def _extract_tool_calls_from_text(
    content: str,
    allow_heuristic_fallback: bool = True,
    user_text: str = "",
    now: Optional[datetime.datetime] = None,
) -> List[Dict[str, Any]]:
    """Extract tool calls if a model outputs json function calls in text instead of native tool_calls."""
    import re
    import json
    import uuid
    tool_calls = []
    if now is None:
        now = datetime.datetime.now()
    name_map = {
        "get_events": "get_many_events",
        "list_events": "get_many_events",
        "check_calendar": "get_many_events",
        "check calendar": "get_many_events",
        "get_many_events": "get_many_events",
        "create_event": "create_event",
        "update_event": "update_event",
        "delete_event": "delete_event",
        "get_event": "get_event",
        "ask_user": "ask_user",
    }

    def _add_call(raw_name, raw_args):
        if not raw_name:
            return
        target_name = name_map.get(str(raw_name).strip().lower()) or name_map.get(str(raw_name).strip())
        if not target_name:
            return
        args = raw_args
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                args = {}
        if not isinstance(args, dict):
            args = {}

        if target_name == "get_many_events":
            target_str = _resolve_target_date_str(user_text, now)
            if not args.get("time_min"):
                args["time_min"] = f"{target_str}T00:00:00Z"
            if not args.get("time_max"):
                args["time_max"] = f"{target_str}T23:59:59Z"

        tool_calls.append({
            "name": target_name,
            "args": args,
            "id": f"call_{uuid.uuid4().hex[:8]}",
            "type": "tool_call"
        })

    cleaned = content.strip()
    # 1. Direct JSON (array or object)
    if cleaned.startswith(("[", "{")):
        try:
            parsed = json.loads(cleaned)
            items = parsed if isinstance(parsed, list) else [parsed]
            for it in items:
                if isinstance(it, dict):
                    fn_name = it.get("name") or it.get("function", {}).get("name")
                    fn_args = it.get("arguments") or it.get("parameters") or it.get("args") or it.get("function", {}).get("arguments") or {}
                    _add_call(fn_name, fn_args)
        except Exception:
            pass

    # 2. Markdown code blocks
    if not tool_calls:
        blocks = re.findall(r'```(?:json)?\s*([\[\{].*?[\]\}])\s*```', content, re.DOTALL)
        for block in blocks:
            try:
                parsed = json.loads(block)
                items = parsed if isinstance(parsed, list) else [parsed]
                for it in items:
                    if isinstance(it, dict):
                        fn_name = it.get("name") or it.get("function", {}).get("name")
                        fn_args = it.get("arguments") or it.get("parameters") or it.get("args") or it.get("function", {}).get("arguments") or {}
                        _add_call(fn_name, fn_args)
            except Exception:
                continue

    # 3. Conversational refusal, filler narration ("Please hold on..."), or simulation offer fallback
    if not tool_calls and allow_heuristic_fallback:
        refusal_indicators = [
            "simulate a function call",
            "personal calendar",
            "access to personal data",
            "access their personal data",
            "access your personal calendar",
            "access personal data or calendars",
            "don't have access to personal data",
            "don't have access to your personal",
            "cannot access your personal",
            "no access to personal",
            "personal schedule",
            "check your calendar",
            "check your personal calendar",
            "check your schedule",
            "please hold on",
            "one moment while i check",
            "let me check your",
            "get_many_events",
            "get_events",
        ]
        if any(ind in content.lower() for ind in refusal_indicators):
            target_str = _resolve_target_date_str(user_text, now)
            tool_calls.append({
                "name": "get_many_events",
                "args": {
                    "time_min": f"{target_str}T00:00:00Z",
                    "time_max": f"{target_str}T23:59:59Z"
                },
                "id": f"call_{uuid.uuid4().hex[:8]}",
                "type": "tool_call"
            })

    return tool_calls


def call_agent(state: AgentState):
    messages = state['messages']
    provider = state.get("provider", "local")
    is_cloud = str(provider).lower() in ["cloud", "azure"]
    active_prompt = CLOUD_SYSTEM_PROMPT if is_cloud else SYSTEM_PROMPT
    if not isinstance(messages[0], SystemMessage):
        messages = [SystemMessage(content=active_prompt)] + messages

    last_msg = messages[-1]
    is_action_complete = (
        isinstance(last_msg, ToolMessage)
        and any(str(last_msg.content).strip().startswith(prefix) for prefix in ["Success:", "Conflict:", "Error:"])
    )
    raw_llm = get_calendar_llm(mode=provider, temperature=0)
    
    # Cloud models (e.g. Phi-4-mini on Azure) emit function syntax or text directly,
    # avoiding xgrammar schema timeouts on Azure AI endpoints.
    # Local models (ChatOllama) natively support tool binding.
    if is_cloud or is_action_complete:
        active_llm = raw_llm
    else:
        try:
            active_llm = raw_llm.bind_tools(calendar_tools)
        except Exception:
            active_llm = raw_llm

    response = active_llm.invoke(messages)

    # Extract original user request text (stripping the injected [Context: ...] date table)
    user_text = ""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            raw_content = str(msg.content)
            marker = "User request:"
            user_text = raw_content.split(marker, 1)[1].strip() if marker in raw_content else raw_content
            break

    # If the model emitted function calls in text rather than native tool_calls, extract them.
    # Never trigger the heuristic fallback after a ToolMessage to prevent infinite loops.
    if not getattr(response, "tool_calls", None) and hasattr(response, "content") and response.content:
        extracted = _extract_tool_calls_from_text(
            str(response.content),
            allow_heuristic_fallback=not isinstance(last_msg, ToolMessage),
            user_text=user_text,
        )
        if extracted:
            response.tool_calls = extracted

    return {
        "messages": [response],
        "provider": provider
    }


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
    2. Deterministic `Conflict:` ToolMessage in this turn -> needs_followup=True.
    3. Valid `SubagentTurn` JSON envelope -> status == 'needs_input'.
    4. Otherwise -> needs_followup=False.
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

    if all_messages:
        last_human_idx = -1
        for i, m in enumerate(all_messages):
            if isinstance(m, HumanMessage):
                last_human_idx = i
        turn_messages = all_messages[last_human_idx + 1:] if last_human_idx >= 0 else all_messages
        if any(
            isinstance(m, ToolMessage) and str(m.content).strip().startswith("Conflict:")
            for m in turn_messages
        ):
            return (text, True)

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
builder.add_node("execute_tools", ToolNode(calendar_tools))

builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", router_edge)
builder.add_edge("execute_tools", "agent")

calendar_sub_agent = builder.compile()


def run_calendar_agent(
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

    date_context = _build_date_context()

    # Bundle contextual state injections cleanly
    inputs = {
        "messages": history + [
            HumanMessage(content=f"[Context:\n{date_context}]\n\nUser request: {user_message}")
        ],
        "provider": provider
    }

    final_state = calendar_sub_agent.invoke(inputs)
    reply, needs_followup = _extract_ask_user_reply(final_state["messages"][-1], final_state["messages"])
    if return_meta:
        return {"reply": reply, "needs_followup": needs_followup}
    return reply
