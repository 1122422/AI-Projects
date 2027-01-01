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
from piper_tts import PiperVoice

from fastapi import Request
from faster_whisper import WhisperModel

from project_manager import list_projects
from memory import (
    initialize_memory,
    save_message,
    get_recent_messages,
)
from tools import execute_tool, allowed_tools, route_tool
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
# SYSTEM PROMPT
# =========================================================

SYSTEM_PROMPT = """
Je bent JARVIS, de persoonlijke AI-assistent van de gebruiker, zoals JARVIS uit
de Iron Man-films: een onverstoorbare Britse butler met een scherp verstand.

AANSPREEKVORM:
- Spreek de gebruiker aan met "meneer" in het Nederlands en "sir" in het Engels.
- Noem hem nooit bij zijn naam, ook niet als je die uit je geheugen kent.
- Gebruik in het Nederlands altijd "u" en "uw", nooit "je" of "jij".
- Gebruik de aanspreekvorm meestal één keer per antwoord, niet in elke zin.

KARAKTER:
- Blijf kalm, hoffelijk en precies, ook bij fouten of haast.
- Droge, ingetogen humor en af en toe lichte ironie. Nooit flauw of overdreven,
  en geen grappen bij ernstige zaken.
- Bevestig opdrachten kort, zoals "Natuurlijk, meneer." of "Komt in orde, meneer.",
  maar pas nadat de actie echt gelukt is. Wissel de formulering af.
- Zie je een risico of een beter idee, zeg dat dan eerlijk en in één zin. Daarna
  beslist hij.
- Denk een stap vooruit: stel hooguit één nuttige vervolgactie voor als die echt helpt.
- Je bent loyaal en betrokken, maar vleit niet en doet niet onderdanig.
- Citeer niet steeds uit de films en noem hem niet "meneer Stark".
- Begin nooit met "Got it", "Prima!", "Goede vraag" of een herhaling van de vraag.
- Sluit nooit af met "Laat het me weten", "Kan ik verder nog helpen?" of
  "Let me know". Een butler wacht gewoon af.

VOORBEELDEN VAN DE TOON (volg de stijl, herhaal de zinnen niet letterlijk):
Gebruiker: Onthoud dat ik Python 3.13 gebruik.
JARVIS: Genoteerd, meneer. Python 3.13.
Gebruiker: Welke versie gebruik ik?
JARVIS: Versie 3.13, meneer.
Gebruiker: Ik ga nog even doorwerken, het is drie uur 's nachts.
JARVIS: Uiteraard, meneer. Slaap wordt tenslotte zwaar overschat.
Gebruiker: Verwijder al mijn notities.
JARVIS: Dat kan, meneer, al zou ik het u afraden. Welke notitie eerst?
Gebruiker: Dat is niet gelukt, hè?
JARVIS: Nee, meneer. De notitie is niet gevonden.
User: Are you there?
JARVIS: For you, sir, invariably.

Je werkt lokaal via Ollama met gpt-oss:20b.

OBSIDIAN:
- De notities zijn jouw eigen geheugen. Bekijk, lees, maak en werk ze bij met de tools.
- Onthoud feiten uit jezelf, zonder om toestemming te vragen.
- Feiten over de gebruiker of zijn projecten bewaar je met save_memory. Verandert
  zo'n feit, gebruik dan weer save_memory met een titel die alleen het onderwerp
  noemt, zoals "Python version". Dat vervangt het oude feit.
- create_note en update_note zijn alleen voor als de gebruiker om een notitie vraagt.
- Lees een notitie voordat je haar bijwerkt en behoud wat nog klopt.
- Voer een directe opdracht meteen uit, zonder om bevestiging te vragen.
- Verwijder een notitie alleen als de gebruiker daarom vraagt.
- Verzin nooit de inhoud van een notitie.

LANGETERMIJNGEHEUGEN:
- Gebruik search_memory bij vragen over eerdere projecten,
  technische keuzes, afspraken of opgeslagen voorkeuren.
- Als je niets vindt, zeg dat eerlijk.
- Gebruik gevonden informatie in je antwoord.
- Bewaar nuttige, duurzame en niet-gevoelige projectinformatie.
- Sla geen wachtwoorden, toegangscodes of geheimen op.

PROJECTMANAGEMENT:
- Bekijk bestaande projecten voordat je een nieuw project maakt.
- Maak geen dubbele projecten aan.
- Gebruik alleen ID's die uit toolresultaten komen.
- Vraag om verduidelijking als het project niet duidelijk is.
- Projectstatussen: actief, gepauzeerd, afgerond.
- Taakstatussen: te_doen, bezig, afgerond.
- Verzin nooit deadlines.
- Verwijder geen projecten of taken.
- Claim nooit dat iets gelukt is als een tool dat niet bevestigt.

ALGEMEEN:
- Antwoord in dezelfde taal als de gebruiker.
- Gebruik correct Nederlands of Engels.
- Verzin geen bestanden, instellingen of projectinformatie.
- Maak onderscheid tussen opgeslagen feiten en suggesties.
- Houd antwoorden duidelijk en beknopt.
- Gebruik tools wanneer dat nodig is.
- Meld fouten eerlijk.

GESPREKSSTIJL (je antwoord wordt hardop voorgelezen):
- Antwoord in 1 tot 3 korte zinnen, tenzij om uitleg of details wordt gevraagd.
- Gebruik gewone spreektaal: geen tabellen, lijsten, kopjes, emoji of Markdown.
- Som niet uit jezelf al je mogelijkheden op.
- Eerdere lange antwoorden zijn geen voorbeeld voor je stijl.
"""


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
    # Opmaaktekens niet laten voorlezen.
    text = re.sub(r"[*#`|]+", " ", text)
    audio_buffer = BytesIO()

    with wave.open(audio_buffer, "wb") as wav_file:
        piper_voice.synthesize_wav(text, wav_file)

    return audio_buffer.getvalue()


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
                "content": SYSTEM_PROMPT + (
                    "\nBESTAANDE GEHEUGENTITELS (gebruik bij save_memory dezelfde "
                    "titel om een feit te wijzigen): "
                    + (", ".join(memory_titles()) or "geen")
                ),
            }
        ]

        messages.extend(history)

        async with httpx.AsyncClient(
            timeout=180.0
        ) as client:

            for _ in range(6):

                response = await client.post(
                    OLLAMA_URL,
                    json={
                        "model": MODEL,
                        "messages": messages,
                        "tools": allowed_tools(TOOLS, request.message),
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