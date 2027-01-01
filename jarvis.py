from contextlib import asynccontextmanager
from io import BytesIO
import json
import re
import wave

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from piper_tts import PiperVoice, SynthesisConfig
import numpy as np

from fastapi import Request
from faster_whisper import WhisperModel

from config import ENGLISH_ONLY, VOICE_EFFECT, VOICE_LENGTH_SCALE, GREETING
from extras import greeting
from persona import build_system_prompt
from voice_effects import clean_for_speech, jarvis_effect
from project_manager import list_projects
from memory import (
    initialize_memory,
    save_message,
    get_recent_messages,
)
from tools import (
    execute_tool,
    allowed_tools,
    route_tool,
    tools_after_web,
    may_write_after_web,
    WEB_TOOLS,
    WRITE_TOOLS,
)
from long_term_memory import memory_titles


# =========================================================
# CONFIGURATIE
# =========================================================

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
MODEL = "gpt-oss:20b"

PIPER_MODEL = "voices/jarvis-high.onnx"

piper_voice = None
whisper_model = None


# =========================================================
# LIVE STATUS
# =========================================================

JARVIS_STATUS = {
    "state": "standby",
    "message": "Systeem gereed",
    "tool": None,
}


def set_jarvis_status(state, message, tool=None):
    JARVIS_STATUS.update({
        "state": state,
        "message": message,
        "tool": tool,
    })

    print(
        f"JARVIS STATUS: {state} - {message}",
        flush=True,
    )


# =========================================================
# TOOLS VOOR OLLAMA
# =========================================================

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_briefing",
            "description": "Status report: time, open tasks and system facts.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the internet for current or unknown facts.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_page",
            "description": "Read the text of a page from a web_search result.",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string"}},
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_news",
            "description": (
                "Recent news from many news sites. Give a topic for a country, "
                "person or subject; leave it out for world headlines."
            ),
            "parameters": {
                "type": "object",
                "properties": {"topic": {"type": "string"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Current weather for a city.",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_notes",
            "description": "Bekijk alle notities in de Obsidian-vault.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_note",
            "description": "Lees een bestaande Obsidian-notitie.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_note",
            "description": "Maak een nieuwe Obsidian-notitie zonder bestaande te overschrijven.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["name", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_note",
            "description": "Vervang de volledige inhoud van een bestaande notitie. Lees de notitie eerst. De oude versie blijft bewaard.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["name", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_note",
            "description": "Verwijder een notitie. Alleen als de gebruiker daar in dit bericht om vraagt.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_memory",
            "description": "Bewaar een feit, of vervang het door dezelfde onderwerptitel opnieuw te gebruiken. Alleen niet-gevoelige informatie.",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {
                        "type": "string",
                        "enum": ["projecten", "techniek", "voorkeuren"],
                    },
                    "title": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["category", "title", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_memory",
            "description": "Zoek informatie in het permanente JARVIS-geheugen.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_project",
            "description": "Maak een nieuw project aan.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_projects",
            "description": "Bekijk alle projecten.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_project_status",
            "description": "Wijzig de status van een project.",
            "parameters": {
                "type": "object",
                "properties": {
                    "project_id": {"type": "integer"},
                    "status": {
                        "type": "string",
                        "enum": ["actief", "gepauzeerd", "afgerond"],
                    },
                },
                "required": ["project_id", "status"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_task",
            "description": "Voeg een taak toe aan een project.",
            "parameters": {
                "type": "object",
                "properties": {
                    "project_id": {"type": "integer"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "deadline": {"type": "string"},
                },
                "required": ["project_id", "title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_tasks",
            "description": "Bekijk bestaande taken.",
            "parameters": {
                "type": "object",
                "properties": {
                    "project_id": {"type": "integer"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_task_status",
            "description": "Wijzig de status van een taak.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "integer"},
                    "status": {
                        "type": "string",
                        "enum": ["te_doen", "bezig", "afgerond"],
                    },
                },
                "required": ["task_id", "status"],
            },
        },
    },
]


# =========================================================
# STARTUP EN SHUTDOWN
# =========================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    global piper_voice

    await initialize_memory()

    print("JARVIS: Britse stem laden...", flush=True)

    piper_voice = await run_in_threadpool(
        PiperVoice.load,
        PIPER_MODEL,
    )

    print("JARVIS: Stem gereed.", flush=True)

    set_jarvis_status("standby", "Systeem gereed")

    yield

    set_jarvis_status("standby", "Systeem afgesloten")


app = FastAPI(
    title="JARVIS",
    lifespan=lifespan,
)


# =========================================================
# STATISCHE BESTANDEN
# =========================================================

app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static",
)


# =========================================================
# REQUEST MODELLEN
# =========================================================

class ChatRequest(BaseModel):
    message: str


class TTSRequest(BaseModel):
    text: str


# =========================================================
# PIPER TTS
# =========================================================

def generate_wav(text: str):
    text = clean_for_speech(text)
    audio_buffer = BytesIO()

    with wave.open(audio_buffer, "wb") as wav_file:
        piper_voice.synthesize_wav(
            text,
            wav_file,
            syn_config=SynthesisConfig(length_scale=VOICE_LENGTH_SCALE),
        )

    if not VOICE_EFFECT:
        return audio_buffer.getvalue()

    with wave.open(BytesIO(audio_buffer.getvalue()), "rb") as source:
        params = source.getparams()
        samples = np.frombuffer(source.readframes(source.getnframes()), dtype=np.int16)

    processed = BytesIO()

    with wave.open(processed, "wb") as output:
        output.setparams(params)
        output.writeframes(jarvis_effect(samples, params.framerate).tobytes())

    return processed.getvalue()


@app.post("/tts")
async def text_to_speech(request: TTSRequest):
    if piper_voice is None:
        raise HTTPException(
            status_code=503,
            detail="JARVIS-stem is nog niet geladen.",
        )

    if not request.text.strip():
        raise HTTPException(
            status_code=400,
            detail="Geen tekst ontvangen.",
        )

    set_jarvis_status("speaking", "JARVIS spreekt")

    try:
        audio = await run_in_threadpool(
            generate_wav,
            request.text,
        )

        return Response(
            content=audio,
            media_type="audio/wav",
        )

    finally:
        set_jarvis_status("standby", "Systeem gereed")


# =========================================================
# SPRAAKHERKENNING - FASTER WHISPER
# =========================================================

def load_whisper():
    global whisper_model

    if whisper_model is None:
        print("JARVIS: spraakherkenning laden...", flush=True)

        whisper_model = WhisperModel(
            "base",
            device="cpu",
            compute_type="int8",
        )

        print("JARVIS: spraakherkenning gereed.", flush=True)

    return whisper_model


def transcribe_audio(audio_data, language):
    import io

    model = load_whisper()

    if ENGLISH_ONLY:
        language = "en"

    segments, info = model.transcribe(
        io.BytesIO(audio_data),
        language=language if language in ("nl", "en") else None,
        vad_filter=True,
    )

    return " ".join(
        segment.text.strip()
        for segment in segments
    ).strip()


@app.post("/stt")
async def speech_to_text(
    request: Request,
    language: str = "nl",
):
    audio_data = await request.body()

    if not audio_data:
        raise HTTPException(
            status_code=400,
            detail="Geen audio ontvangen.",
        )

    set_jarvis_status(
        "listening",
        "Spraak herkennen",
    )

    try:
        recognized_text = await run_in_threadpool(
            transcribe_audio,
            audio_data,
            language,
        )

        if not recognized_text:
            return {"text": ""}

        print(
            "JARVIS STT:",
            recognized_text,
            flush=True,
        )

        return {"text": recognized_text}

    except Exception as error:
        print("JARVIS STT ERROR:", error, flush=True)

        raise HTTPException(
            status_code=500,
            detail=f"Spraakherkenning mislukt: {error}",
        )

    finally:
        set_jarvis_status(
            "standby",
            "Systeem gereed",
        )


# =========================================================
# BASISROUTES
# =========================================================

@app.get("/")
async def home():
    return FileResponse("templates/index.html")


@app.get("/health")
async def health():
    return {
        "status": "JARVIS online",
        "memory": "active",
        "model": MODEL,
        "voice": "British Piper",
    }


@app.get("/greeting")
async def get_greeting():
    if not GREETING:
        return {"reply": ""}

    reply = await run_in_threadpool(greeting)
    await save_message("assistant", reply)

    return {"reply": reply}


@app.get("/status")
async def get_status():
    return dict(JARVIS_STATUS)


# =========================================================
# PROJECTEN EN TAKEN
# =========================================================

@app.get("/projects")
async def get_projects():
    return list_projects()


@app.get("/tasks")
async def get_tasks(project_id: int | None = None):
    arguments = {}

    if project_id is not None:
        arguments["project_id"] = project_id

    return execute_tool("list_tasks", arguments)


# =========================================================
# OBSIDIAN EN GEHEUGEN
# =========================================================

@app.get("/notes")
async def get_notes():
    return execute_tool("list_notes", {})


@app.get("/notes/read")
async def get_note(name: str):
    if not name.strip():
        raise HTTPException(
            status_code=400,
            detail="Geef een notitienaam op.",
        )

    return execute_tool(
        "read_note",
        {"name": name},
    )


@app.get("/memory/search")
async def search_saved_memory(query: str):
    if not query.strip():
        raise HTTPException(
            status_code=400,
            detail="Geef een zoekterm op.",
        )

    return execute_tool(
        "search_memory",
        {"query": query},
    )


# =========================================================
# CHAT MET OLLAMA
# =========================================================

@app.post("/chat")
async def chat(request: ChatRequest):

    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Geen bericht ontvangen.",
        )

    set_jarvis_status(
        "thinking",
        "Bericht verwerken",
    )

    try:
        await save_message(
            "user",
            request.message,
        )

        history = await get_recent_messages(
            limit=10,
        )

        messages = [
            {
                "role": "system",
                "content": build_system_prompt(memory_titles()),
            }
        ]

        messages.extend(history)

        async with httpx.AsyncClient(
            timeout=180.0
        ) as client:

            used_web = False

            for _ in range(6):
                offered = allowed_tools(TOOLS, request.message)

                if used_web:
                    offered = tools_after_web(offered, request.message)

                response = await client.post(
                    OLLAMA_URL,
                    json={
                        "model": MODEL,
                        "messages": messages,
                        "tools": offered,
                        "stream": False,
                        # Minder lang nadenken en het model geladen houden.
                        "think": "low",
                        "keep_alive": "30m",
                    },
                )

                response.raise_for_status()

                data = response.json()

                # Ollama geeft tijden in nanoseconden.
                print(
                    "JARVIS TIJD: model laden "
                    f"{data.get('load_duration', 0) / 1e9:.1f} s, totaal "
                    f"{data.get('total_duration', 0) / 1e9:.1f} s",
                    flush=True,
                )
                assistant_message = data["message"]

                tool_calls = assistant_message.get(
                    "tool_calls",
                    [],
                )

                # GEEN TOOLS MEER NODIG
                if not tool_calls:

                    set_jarvis_status(
                        "thinking",
                        "Antwoord voorbereiden",
                    )

                    reply = assistant_message.get(
                        "content",
                        "",
                    )

                    await save_message(
                        "assistant",
                        reply,
                    )

                    set_jarvis_status(
                        "standby",
                        "Systeem gereed",
                    )

                    return {
                        "reply": reply,
                    }

                # TOOL CALLS UITVOEREN
                messages.append(assistant_message)

                for tool_call in tool_calls:

                    function = tool_call["function"]
                    name = function["name"]

                    if name in (
                        "search_memory",
                        "read_note",
                        "list_notes",
                    ):
                        set_jarvis_status(
                            "memory",
                            "Geheugen doorzoeken",
                            name,
                        )

                    elif name in WEB_TOOLS:
                        set_jarvis_status(
                            "tools",
                            "Op internet zoeken",
                            name,
                        )

                    else:
                        set_jarvis_status(
                            "tools",
                            "Functie uitvoeren",
                            name,
                        )

                    print(
                        f"JARVIS gebruikt tool: [{name}]",
                        flush=True,
                    )

                    arguments = function.get(
                        "arguments",
                        {},
                    )

                    try:
                        name, arguments = route_tool(
                            name,
                            arguments,
                            request.message,
                        )

                        if (
                            used_web
                            and name in WRITE_TOOLS
                            and not may_write_after_web(request.message)
                        ):
                            raise PermissionError(
                                "Web content cannot cause changes. "
                                "Ask the user first."
                            )

                        if name in WEB_TOOLS:
                            used_web = True

                        result = execute_tool(
                            name,
                            arguments,
                            request.message,
                        )

                        result_text = json.dumps(
                            {"result": result},
                            ensure_ascii=False,
                            default=str,
                        )

                    except Exception as error:

                        print(
                            f"JARVIS TOOL ERROR [{name}]: {error}",
                            flush=True,
                        )

                        result_text = json.dumps(
                            {
                                "error": str(error),
                                "instructie": "De actie is NIET gelukt. Zeg dat eerlijk.",
                            },
                            ensure_ascii=False,
                        )

                    messages.append({
                        "role": "tool",
                        "tool_name": name,
                        "content": result_text,
                    })

                set_jarvis_status(
                    "thinking",
                    "Resultaten verwerken",
                )

            raise HTTPException(
                status_code=500,
                detail="JARVIS heeft de maximale toolrondes bereikt.",
            )

    except HTTPException:

        set_jarvis_status(
            "error",
            "Er is een systeemfout",
        )

        raise

    except httpx.HTTPError as error:

        set_jarvis_status(
            "error",
            "Ollama niet bereikbaar",
        )

        raise HTTPException(
            status_code=503,
            detail=f"Ollama niet bereikbaar: {error}",
        )

    except Exception as error:

        set_jarvis_status(
            "error",
            "Interne fout",
        )

        print(
            f"JARVIS ERROR: {error}",
            flush=True,
        )

        raise HTTPException(
            status_code=500,
            detail=f"Interne JARVIS-fout: {error}",
        )