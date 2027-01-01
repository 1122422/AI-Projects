
const chatForm = document.getElementById("chat-form");
const messageInput = document.getElementById("message-input");
const sendButton = document.getElementById("send-button");
const chatMessages = document.getElementById("chat-messages");

const connectionStatus = document.getElementById("connection-status");
const apiStatus = document.getElementById("api-status");
const projectList = document.getElementById("project-list");

const micButton = document.getElementById("mic-button");
const micStatus = document.getElementById("mic-status");
const voiceButton = document.getElementById("voice-button");
const nlButton = document.getElementById("lang-nl");
const enButton = document.getElementById("lang-en");
const languageStatus = document.getElementById("language-status");

let currentLanguage = "nl-NL";
let microphoneEnabled = false;
let voiceEnabled = true;
let recognition = null;
let recognitionRunning = false;
let isSpeaking = false;
let restartTimer = null;

// =================================
// CHAT
// =================================

function addMessage(role, text) {
    const message = document.createElement("div");
    message.className = `message ${role}-message`;

    const avatar = document.createElement("div");
    avatar.className = "message-avatar";
    avatar.textContent = role === "assistant" ? "J" : "U";

    const content = document.createElement("div");
    content.className = "message-content";

    const name = document.createElement("strong");
    name.textContent = role === "assistant" ? "JARVIS" : "JIJ";

    const paragraph = document.createElement("p");
    paragraph.textContent = text;

    content.appendChild(name);
    content.appendChild(paragraph);
    message.appendChild(avatar);
    message.appendChild(content);

    chatMessages.appendChild(message);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function checkConnection() {
    try {
        const response = await fetch("/health");

        if (!response.ok) throw new Error("API niet beschikbaar");

        const data = await response.json();

        connectionStatus.textContent = "JARVIS ONLINE";
        apiStatus.textContent = data.status;
    } catch (error) {
        connectionStatus.textContent = "GEEN VERBINDING";
        apiStatus.textContent = "Offline";
    }
}

async function sendMessage(message) {
    sendButton.disabled = true;
    sendButton.textContent = "BEZIG...";

    try {
        const languageInstruction =
            currentLanguage === "en-US"
                ? "Answer in English. "
                : "Antwoord in het Nederlands. ";

        const response = await fetch("/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                message: languageInstruction + message
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Er ging iets mis.");
        }

        const reply = data.reply || "Geen antwoord ontvangen.";
        addMessage("assistant", reply);

        if (voiceEnabled) {
            speakText(reply);
        }

    } catch (error) {
        addMessage("assistant", `Verbindingsfout: ${error.message}`);
    } finally {
        sendButton.disabled = false;
        sendButton.textContent = "VERSTUUR";
        messageInput.focus();
    }
}

chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = messageInput.value.trim();
    if (!message) return;

    addMessage("user", message);
    messageInput.value = "";

    await sendMessage(message);
});

// =================================
// TAALINSTELLINGEN
// =================================

function updateLanguageUI() {
    const english = currentLanguage === "en-US";

    nlButton.classList.toggle("active", !english);
    enButton.classList.toggle("active", english);

    languageStatus.textContent = english ? "English" : "Nederlands";

    if (recognition) {
        recognition.lang = currentLanguage;
    }
}

function switchLanguage(language) {
    if (language !== "nl-NL" && language !== "en-US") return;

    currentLanguage = language;
    updateLanguageUI();

    const confirmation = language === "en-US"
        ? "Of course, sir. I will speak English from now on."
        : "Natuurlijk, meneer. Ik spreek vanaf nu Nederlands.";

    speakText(confirmation);
}

nlButton.addEventListener("click", () => {
    switchLanguage("nl-NL");
});

enButton.addEventListener("click", () => {
    switchLanguage("en-US");
});

// =================================
// GESPROKEN ANTWOORDEN
// =================================


async function speakText(text) {
    if (!voiceEnabled || isSpeaking || !text.trim()) return;

    isSpeaking = true;

    if (recognition && recognitionRunning) {
        recognition.stop();
    }

    try {
        const response = await fetch("/tts", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ text })
        });

        if (!response.ok) {
            throw new Error("Piper kon geen audio genereren.");
        }

        const audioBlob = await response.blob();
        const audioUrl = URL.createObjectURL(audioBlob);
        const audio = new Audio(audioUrl);

        audio.onended = () => {
            URL.revokeObjectURL(audioUrl);
            isSpeaking = false;
            restartRecognition();
        };

        audio.onerror = () => {
            URL.revokeObjectURL(audioUrl);
            isSpeaking = false;
            restartRecognition();
            console.error("Fout bij het afspelen van Jarvis-audio.");
        };

        await audio.play();

    } catch (error) {
        console.error("Jarvis spraakfout:", error);
        isSpeaking = false;
        restartRecognition();
    }
}


voiceButton.addEventListener("click", () => {
    voiceEnabled = !voiceEnabled;

    voiceButton.classList.toggle("active", voiceEnabled);
    voiceButton.setAttribute("aria-pressed", String(voiceEnabled));

    voiceButton.textContent = voiceEnabled
        ? "🔊 STEM AAN"
        : "🔇 STEM UIT";

if (!voiceEnabled) {
    isSpeaking = false;
    restartRecognition();
}
});

// =================================
// MICROFOON EN SPRAAKHERKENNING
// =================================

function updateMicrophoneUI(enabled, status) {
    microphoneEnabled = enabled;

    micButton.textContent = enabled
        ? "🎤 MICROFOON AAN"
        : "🎤 MICROFOON UIT";

    micButton.classList.toggle("active", enabled);
    micButton.setAttribute("aria-pressed", String(enabled));

    micStatus.textContent = status;
}

function stopMicrophone() {
    microphoneEnabled = false;
    clearTimeout(restartTimer);

    if (recognition && recognitionRunning) {
        recognition.stop();
    }

    updateMicrophoneUI(false, "Microfoon uitgeschakeld.");
}

function restartRecognition() {
    if (!microphoneEnabled || isSpeaking || recognitionRunning) return;

    clearTimeout(restartTimer);

    restartTimer = setTimeout(() => {
        startRecognition();
    }, 300);
}

function handleVoiceCommand(text) {
    const command = text.toLowerCase().trim();

    // MUTE
    if (/\b(mute|dempen|stilte|stop listening|stop met luisteren)\b/.test(command)) {
        stopMicrophone();
        return true;
    }

    // ENGLISH
    if (
        command.includes("let's speak english") ||
        command.includes("switch to english") ||
        command.includes("speak english") ||
        command.includes("speak in english") ||
        command.includes("spreek engels") ||
        command.includes("laten we engels praten")
    ) {
        currentLanguage = "en-US";
        updateLanguageUI();
        speakText("Of course, sir. I will speak English from now on.");
        return true;
    }

    // DUTCH
    if (
        command.includes("laten we nederlands praten") ||
        command.includes("laten we nederlands spreken") ||
        command.includes("switch to dutch") ||
        command.includes("speak dutch") ||
        command.includes("spreek nederlands") ||
        command.includes("spreek maar nederlands")
    ) {
        currentLanguage = "nl-NL";
        updateLanguageUI();
        speakText("Natuurlijk, meneer. Ik spreek vanaf nu Nederlands.");
        return true;
    }

    return false;
}

function startRecognition() {
    if (!microphoneEnabled || isSpeaking || recognitionRunning) return;

    const SpeechRecognition =
        window.SpeechRecognition ||
        window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
        updateMicrophoneUI(
            false,
            "Spraakherkenning niet beschikbaar in deze browser."
        );
        return;
    }

    if (!recognition) {
        recognition = new SpeechRecognition();

        recognition.continuous = true;
        recognition.interimResults = false;

        recognition.onstart = () => {
            recognitionRunning = true;
            updateMicrophoneUI(true, "JARVIS luistert...");
        };

        recognition.onresult = async (event) => {
            for (let i = event.resultIndex; i < event.results.length; i++) {
                if (!event.results[i].isFinal) continue;

                const transcript =
                    event.results[i][0].transcript.trim();

                if (!transcript) continue;

                if (handleVoiceCommand(transcript)) {
                    return;
                }

                addMessage("user", transcript);
                await sendMessage(transcript);
            }
        };

        recognition.onerror = (event) => {
            console.error("Spraakherkenning:", event.error);

            if (
                event.error === "not-allowed" ||
                event.error === "service-not-allowed"
            ) {
                stopMicrophone();
                updateMicrophoneUI(false, "Microfoontoegang geweigerd.");
            } else if (event.error === "audio-capture") {
                stopMicrophone();
                updateMicrophoneUI(false, "Geen microfoon gevonden.");
            } else {
                micStatus.textContent = "Spraakstatus: " + event.error;
            }
        };

        recognition.onend = () => {
            recognitionRunning = false;
            restartRecognition();
        };
    }

    recognition.lang = currentLanguage;

    try {
        recognition.start();
    } catch (error) {
        console.error("Microfoon starten:", error);
    }
}

micButton.addEventListener("click", () => {
    if (microphoneEnabled) {
        stopMicrophone();
        return;
    }

    updateMicrophoneUI(true, "Microfoon starten...");
    startRecognition();
});

// =================================
// PROJECTEN
// =================================

async function loadProjects() {
    projectList.innerHTML = "";

    const loading = document.createElement("p");
    loading.className = "muted";
    loading.textContent = "Projecten laden...";
    projectList.appendChild(loading);

    try {
        const response = await fetch("/projects");

        if (!response.ok) {
            throw new Error("Projecten konden niet worden geladen.");
        }

        const projects = await response.json();
        projectList.replaceChildren();

        if (!projects.length) {
            const empty = document.createElement("p");
            empty.className = "muted";
            empty.textContent = "Nog geen projecten aangemaakt.";
            projectList.appendChild(empty);
            return;
        }

        projects.forEach((project) => {
            const item = document.createElement("div");
            item.className = "project-item";

            const title = document.createElement("h4");
            title.textContent = project.name;

            const description = document.createElement("p");
            description.textContent =
                project.description || "Geen beschrijving";

            const progress = document.createElement("p");
            progress.textContent =
                `${project.completed_tasks || 0} van ${project.total_tasks || 0} taken afgerond`;

            const status = document.createElement("span");
            status.className = "project-status";
            status.textContent = project.status;

            item.append(title, description, progress, status);
            projectList.appendChild(item);
        });

    } catch (error) {
        projectList.replaceChildren();

        const errorMessage = document.createElement("p");
        errorMessage.className = "muted";
        errorMessage.textContent = error.message;

        projectList.appendChild(errorMessage);
    }
}

// =================================
// INITIALISATIE
// =================================

updateLanguageUI();
updateMicrophoneUI(false, "Microfoon uitgeschakeld.");

checkConnection();
loadProjects();
