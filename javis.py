import os
import sys
import speech_recognition as sr
import pyttsx3
import random
import time
import re
import webbrowser
import urllib.parse
import urllib.request
import urllib.error
import json
import datetime
import math
import threading
import tkinter as tk
from tkinter import simpledialog

try:
    import winsound
except ImportError:
    winsound = None

MEMORY_FILE = "memory.json"

memory = {
    "facts": {}
}

orb_canvas = None
orb_oval = None
orb_inner = None
orb_glow = None
orb_text = None
orb_status_label = None
orb_animation_id = None
orb_animation_step = 0
orb_animation_mode = "idle"
orb_state = "idle"


def load_memory():
    if not os.path.exists(MEMORY_FILE):
        return {"facts": {}}

    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
        if isinstance(data, dict) and "facts" in data:
            return data
    except Exception:
        pass
    return {"facts": {}}


def save_memory():
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as file:
            json.dump(memory, file, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Failed to save memory: {e}")


def get_memory_fact(key):
    return memory.get("facts", {}).get(key)


def set_memory_fact(key, value):
    if "facts" not in memory:
        memory["facts"] = {}
    memory["facts"][key] = value
    save_memory()


# ---------------------------
# Initialize TTS Engine
# ---------------------------
engine = pyttsx3.init()
engine.setProperty('rate', 150)
engine.setProperty('volume', 1.0)


def set_orb_state(state, message=None):
    global orb_state
    orb_state = state

    if orb_status_label is not None:
        if message is not None:
            orb_status_label.config(text=message)
        else:
            label_text = {
                "idle": "Ready",
                "listening": "Listening",
                "thinking": "Thinking",
                "speaking": "Speaking"
            }.get(state, "Ready")
            orb_status_label.config(text=label_text)

    if orb_canvas is None or orb_oval is None or orb_inner is None or orb_glow is None:
        return

    if state == "idle":
        fill = "#0A8CF0"
        glow = "#69D9FF"
        core = "#003F73"
        pulse_strength = 0.12
    elif state == "listening":
        fill = "#21C6FF"
        glow = "#86F1FF"
        core = "#0072C6"
        pulse_strength = 0.18
    elif state == "thinking":
        fill = "#8A5CFF"
        glow = "#D2C5FF"
        core = "#4B2CBE"
        pulse_strength = 0.16
    else:
        fill = "#1AEFFF"
        glow = "#C0FFFF"
        core = "#007FE8"
        pulse_strength = 0.22

    orb_canvas.itemconfig(orb_oval, fill=fill, outline=glow, width=5)
    orb_canvas.itemconfig(orb_inner, fill=core, outline=glow, width=2)
    orb_canvas.itemconfig(orb_glow, outline=glow, width=4)
    orb_canvas.itemconfig(orb_text, fill="white")

    return pulse_strength


def start_orb_animation(mode="speaking"):
    global orb_animation_id, orb_animation_step, orb_animation_mode
    if orb_canvas is None:
        return

    if orb_animation_id is not None:
        orb_canvas.after_cancel(orb_animation_id)
        orb_animation_id = None

    orb_animation_mode = mode
    orb_animation_step = 0
    set_orb_state(mode)

    def animate():
        global orb_animation_id, orb_animation_step
        if orb_canvas is None:
            return

        pulse = math.sin(orb_animation_step * 0.18)
        pulse_strength = set_orb_state(orb_animation_mode)
        base_radius = 46
        pulse_radius = base_radius + (pulse_strength * 18 * (1 + pulse))
        inner_radius = base_radius - 20 + (pulse_strength * 12 * (1 + pulse))
        center_x = 80
        center_y = 80

        glow_radius = pulse_radius + 12
        orb_canvas.coords(orb_glow,
                          center_x - glow_radius,
                          center_y - glow_radius,
                          center_x + glow_radius,
                          center_y + glow_radius)
        orb_canvas.coords(orb_oval,
                          center_x - pulse_radius,
                          center_y - pulse_radius,
                          center_x + pulse_radius,
                          center_y + pulse_radius)
        orb_canvas.coords(orb_inner,
                          center_x - inner_radius,
                          center_y - inner_radius,
                          center_x + inner_radius,
                          center_y + inner_radius)

        text_offset = pulse * 1.8
        orb_canvas.coords(orb_text, center_x + text_offset, center_y)
        orb_animation_step += 1
        orb_animation_id = orb_canvas.after(45, animate)

    orb_animation_id = orb_canvas.after(0, animate)


def stop_orb_animation():
    global orb_animation_id
    if orb_canvas is None:
        return
    if orb_animation_id is not None:
        orb_canvas.after_cancel(orb_animation_id)
        orb_animation_id = None
    set_orb_state("idle", "Ready")
    start_orb_animation("idle")


def play_audio_feedback(kind):
    if winsound is None or os.name != 'nt':
        return

    patterns = {
        "listening": [(440, 80), (660, 100)],
        "thinking": [(500, 60), (560, 60), (620, 70)],
        "speaking": [(330, 70), (440, 90), (550, 110)]
    }

    for frequency, duration in patterns.get(kind, []):
        try:
            winsound.Beep(frequency, duration)
        except Exception:
            break


def speak(text):
    """Speak text aloud and optionally print it"""
    print(f"TRON: {text}")  # optional for debug
    set_orb_state("speaking", "Speaking")
    start_orb_animation("speaking")
    play_audio_feedback("speaking")
    engine.say(text)
    engine.runAndWait()
    stop_orb_animation()
    time.sleep(0.3)

# ---------------------------
# Listen Function
# ---------------------------
def listen():
    recognizer = sr.Recognizer()
    recognizer.pause_threshold = 0.7
    recognizer.dynamic_energy_threshold = True

    set_orb_state("listening", "Listening")
    start_orb_animation("listening")
    play_audio_feedback("listening")

    try:
        with sr.Microphone() as source:
            print("Listening...")
            recognizer.adjust_for_ambient_noise(source, duration=1.0)
            audio = recognizer.listen(source, timeout=8, phrase_time_limit=10)

        command = recognizer.recognize_google(audio).lower().strip()
        print(f"You: {command}")
        set_orb_state("thinking", "Thinking")
        start_orb_animation("thinking")
        play_audio_feedback("thinking")
        return command

    except (AttributeError, sr.RequestError, sr.UnknownValueError, sr.WaitTimeoutError) as e:
        if isinstance(e, AttributeError) and "PyAudio" in str(e):
            speak("Speech recognition is not available due to missing PyAudio. Switching to text input mode.")
            command = input("Type your command: ").lower().strip()
            print(f"You: {command}")
            return command
        elif isinstance(e, sr.WaitTimeoutError):
            speak("I did not hear anything. Please try again.")
            return ""
        elif isinstance(e, sr.UnknownValueError):
            speak("Sorry, I could not understand that. Please repeat.")
            return ""
        elif isinstance(e, sr.RequestError):
            speak(f"Speech service error. {str(e)}")
            return ""
        else:
            speak("Speech recognition error. Switching to text input.")
            command = input("Type your command: ").lower().strip()
            print(f"You: {command}")
            return command

# ---------------------------
# Response Functions
# ---------------------------
def respond_to_greeting(command):
    greetings = ["hello", "hi", "hey", "greetings", "good morning", "good afternoon", "good evening"]
    if any(g in command for g in greetings):
        response = random.choice([
            "Hello Kim! How can I help you?",
            "Hi there! What do you need?",
            "Hey Kim! How's it going?"
        ])
        speak(response)
        return True
    return False

def respond_to_how_are_you(command):
    phrases = ["how are you", "how's it going", "how are you doing", "how you doing"]
    if any(p in command for p in phrases):
        response = random.choice([
            "I'm doing great, thanks for asking!",
            "Always ready to help you!",
            "Doing fine, how about you?"
        ])
        speak(response)
        return True
    return False

def respond_to_whats_up(command):
    phrases = ["what's up", "whats up", "what is up", "sup"]
    if any(p in command for p in phrases):
        speak("Just here to assist you. What do you need?")
        return True
    return False

def respond_to_thanks(command):
    phrases = ["thank you", "thanks", "thx", "appreciate it"]
    if any(p in command for p in phrases):
        response = random.choice([
            "You're welcome!",
            "No problem at all!",
            "Happy to help!",
            "Anytime, Kim!"
        ])
        speak(response)
        return True
    return False

def respond_to_name_query(command):
    phrases = ["what is your name", "what's your name", "your name", "who are you", "tell me your name"]
    if any(p in command for p in phrases):
        speak("I am TRON, your personal voice assistant.")
        return True
    return False

def respond_to_creator_query(command):
    phrases = ["who made you", "who created you", "who built you", "who developed you"]
    if any(p in command for p in phrases):
        speak("I was created by you, Kim. I am your voice assistant running on your computer.")
        return True
    return False

def respond_to_joke(command):
    phrases = ["joke", "tell me a joke", "make me laugh", "funny"]
    if any(p in command for p in phrases):
        jokes = [
            "Why did the programmer quit his job? Because he didn't get arrays.",
            "Why do programmers prefer dark mode? Because light attracts bugs.",
            "I would tell you a UDP joke, but you might not get it.",
            "How many programmers does it take to change a light bulb? None, that's a hardware problem!"
        ]
        speak(random.choice(jokes))
        return True
    return False

def respond_to_time(command):
    if "time" in command:
        current_time = time.strftime("%I:%M %p")
        speak(f"The current time is {current_time}")
        return True
    return False

def respond_to_date(command):
    if "date" in command:
        current_date = time.strftime("%A, %B %d, %Y")
        speak(f"Today is {current_date}")
        return True
    return False

def search_wikipedia(command):
    query = re.sub(r'^(tell me about|search for|what is|who is|define|give me information about)\s+', '', command)
    query = re.sub(r'\?$', '', query).strip()
    if not query:
        return False

    api_url = "https://en.wikipedia.org/w/api.php"
    params = {
        'action': 'query',
        'format': 'json',
        'prop': 'extracts',
        'exintro': '1',
        'explaintext': '1',
        'redirects': '1',
        'titles': query,
        'formatversion': '2'
    }
    url = api_url + "?" + urllib.parse.urlencode(params)

    try:
        with urllib.request.urlopen(url, timeout=8) as response:
            data = json.load(response)
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError):
        return False

    pages = data.get('query', {}).get('pages', [])
    if not pages:
        return False

    page = pages[0]
    if page.get('missing') or not page.get('extract'):
        return False

    extract = page['extract'].strip()
    if not extract:
        return False

    summary = extract.split('\n')[0]
    speak(summary)
    return True


def is_browser_command(command):
    browser_phrases = [
        "open browser",
        "open the browser",
        "go to browser",
        "browse",
        "open google",
        "search online",
        "search on google",
        "google search",
        "open web",
        "open website",
        "go to website"
    ]
    return any(phrase in command for phrase in browser_phrases)


def extract_browser_query(command):
    patterns = [
        "open browser for ",
        "search online for ",
        "search on google for ",
        "google search for ",
        "open google for ",
        "browse ",
        "open website ",
        "go to website "
    ]
    for pattern in patterns:
        if pattern in command:
            return command.split(pattern, 1)[1].strip()
    return command


def strip_tags(text):
    cleaned = re.sub(r'<[^>]+>', ' ', text)
    return ' '.join(cleaned.split())


def search_duckduckgo(command):
    query = command.strip()
    if not query:
        return False

    api_url = "https://api.duckduckgo.com/"
    params = {
        'q': query,
        'format': 'json',
        'no_redirect': '1',
        'no_html': '1',
        'skip_disambig': '1'
    }
    url = api_url + "?" + urllib.parse.urlencode(params)

    try:
        with urllib.request.urlopen(url, timeout=8) as response:
            data = json.load(response)
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError):
        data = {}

    answer = data.get('Answer') or data.get('AbstractText') or data.get('Definition')
    if answer:
        answer = ' '.join(answer.split())
        speak(answer)
        return True

    related = data.get('RelatedTopics', [])
    if isinstance(related, list):
        for item in related:
            if isinstance(item, dict) and item.get('Text'):
                speak(item['Text'])
                return True

    return False


def search_web_html(command):
    query = re.sub(r'^(search the web|look up|search online|google)\b\s+', '', command).strip()
    query = re.sub(r'[?]+$', '', query).strip()
    if not query:
        return False

    search_url = "https://duckduckgo.com/html/?q=" + urllib.parse.quote_plus(query)

    try:
        with urllib.request.urlopen(search_url, timeout=10) as response:
            html = response.read().decode('utf-8', errors='ignore')
    except (urllib.error.URLError, urllib.error.HTTPError):
        return False

    result_pattern = re.compile(
        r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?'
        r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
        re.IGNORECASE | re.DOTALL
    )

    matches = result_pattern.findall(html)
    if matches:
        title = strip_tags(matches[0][1]).strip()
        snippet = strip_tags(matches[0][2]).strip()
        if title and snippet:
            answer = f"{title}. {snippet}"
            speak(answer)
            return True

    fallback_pattern = re.compile(
        r'<a[^>]+class="result__a"[^>]*>(.*?)</a>.*?'
        r'<div[^>]+class="result__snippet"[^>]*>(.*?)</div>',
        re.IGNORECASE | re.DOTALL
    )
    fallback = fallback_pattern.search(html)
    if fallback:
        title = strip_tags(fallback.group(1)).strip()
        snippet = strip_tags(fallback.group(2)).strip()
        if title and snippet:
            answer = f"{title}. {snippet}"
            speak(answer)
            return True

    return False


def get_openai_response(command):
    try:
        import openai
    except ImportError:
        return None

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    openai.api_key = api_key
    try:
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": "You are TRON, a helpful assistant. Answer the user clearly and politely."},
                {"role": "user", "content": command}
            ],
            temperature=0.7,
            max_tokens=250,
            n=1
        )
        answer = response.choices[0].message.content.strip()
        return answer
    except Exception:
        return None


def chat_gpt_answer(command):
    answer = get_openai_response(command)
    if answer:
        speak(answer)
        return True
    return False


def respond_to_help(command):
    phrases = ["help", "what can you do", "what do you do", "how can you help", "assist me"]
    if any(p in command for p in phrases):
        speak("I can answer questions, search the web silently in the background, tell jokes, give the time and date, open the browser on demand, and even set myself to run at startup if you ask.")
        return True
    return False


def handle_startup_command(command):
    phrases = [
        "run at startup",
        "start with windows",
        "launch on startup",
        "enable startup",
        "start automatically",
        "run automatically",
        "run by itself",
        "auto start",
        "auto startup"
    ]
    if any(p in command for p in phrases):
        enable_startup_run()
        return True
    return False


def enable_startup_run():
    if os.name != 'nt':
        speak("Auto-start is only supported on Windows right now.")
        return

    startup_dir = os.path.join(os.getenv('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup')
    if not os.path.isdir(startup_dir):
        speak("I could not find your Windows startup folder.")
        return

    script_path = os.path.abspath(__file__)
    python_path = sys.executable
    shortcut_path = os.path.join(startup_dir, 'tron_startup.bat')
    try:
        with open(shortcut_path, 'w', encoding='utf-8') as file:
            file.write(f"@echo off\n")
            file.write(f"cd /d \"{os.path.dirname(script_path)}\"\n")
            file.write(f"start \"TRON\" \"{python_path}\" \"{script_path}\"\n")
        speak("I have placed a startup script in your Windows startup folder. TRON will now run when you sign in.")
    except Exception as e:
        speak(f"I could not enable startup mode. {str(e)}")


def search_background_answer(command):
    if chat_gpt_answer(command):
        return True
    if search_wikipedia(command):
        return True
    if search_duckduckgo(command):
        return True
    return False

def close_browser():
    """Close open web browsers"""
    browsers = ["chrome.exe", "firefox.exe", "msedge.exe", "iexplore.exe", "opera.exe"]
    closed_any = False
    
    for browser in browsers:
        try:
            os.system(f"taskkill /IM {browser} /F 2>nul")
            closed_any = True
        except Exception:
            pass
    
    if closed_any:
        speak("I have closed the web browsers for you.")
        return True
    else:
        speak("No open browsers found to close.")
        return False


def respond_to_close_browser(command):
    """Handle commands to close web browsers"""
    phrases = ["close browser", "close the browser", "shut down browser", "kill browser", "stop browser", "close chrome", "close firefox", "close edge"]
    if any(p in command for p in phrases):
        close_browser()
        return True
    return False

memory = load_memory()


def respond_to_memory_command(command):
    """Handle commands like 'remember that ...' and save them to memory"""
    if "remember that" not in command and not command.startswith("remember "):
        return False

    phrase = re.sub(r'^(remember that|remember)\s+', '', command).strip()
    if not phrase:
        speak("What would you like me to remember?")
        return True

    patterns = [
        (r'^my name is (.+)$', 'name'),
        (r'^i am (.+)$', 'identity'),
        (r'^i like (.+)$', 'likes'),
        (r'^i love (.+)$', 'likes'),
        (r'^i hate (.+)$', 'dislikes'),
        (r'^i live in (.+)$', 'location'),
        (r'^my favorite (?:color|food|movie|song|game) is (.+)$', 'favorite')
    ]

    for pattern, key in patterns:
        match = re.match(pattern, phrase)
        if match:
            value = match.group(1).strip()
            set_memory_fact(key, value)
            speak(f"Okay, I will remember that your {key.replace('_', ' ')} is {value}.")
            return True

    key = f"note_{len(memory['facts']) + 1}"
    set_memory_fact(key, phrase)
    speak("Okay, I will remember that.")
    return True


def respond_to_memory_query(command):
    """Answer questions based on saved memory facts"""
    if any(phrase in command for phrase in ["what is my name", "who am i", "my name"]):
        name = get_memory_fact('name')
        if name:
            speak(f"Your name is {name}.")
            return True
    if any(phrase in command for phrase in ["what do i like", "what do i love", "favorite", "my favorite"]):
        likes = get_memory_fact('likes') or get_memory_fact('favorite')
        if likes:
            speak(f"You like {likes}.")
            return True
    if any(phrase in command for phrase in ["where do i live", "where am i from", "my location"]):
        location = get_memory_fact('location')
        if location:
            speak(f"You live in {location}.")
            return True
    if any(phrase in command for phrase in ["what do you remember", "what do you know about me", "what do you know about kim"]):
        facts = memory.get('facts', {})
        if facts:
            summary = '. '.join(f"{k.replace('_', ' ').capitalize()}: {v}" for k, v in facts.items())
            speak(f"I remember the following: {summary}.")
        else:
            speak("I don't remember anything about you yet.")
        return True
    return False


def check_exit_command(command):
    exit_words = ["stop", "exit", "quit", "goodbye", "bye", "see you", "farewell"]
    if any(word in command for word in exit_words):
        speak("Goodbye Kim. Have a great day!")
        return True
    return False


def process_command(command):
    if not command:
        return False

    if check_exit_command(command):
        return True

    if (respond_to_greeting(command) or
        respond_to_how_are_you(command) or
        respond_to_whats_up(command) or
        respond_to_thanks(command) or
        respond_to_help(command) or
        respond_to_name_query(command) or
        respond_to_creator_query(command) or
        respond_to_joke(command) or
        respond_to_time(command) or
        respond_to_date(command) or
        respond_to_memory_query(command) or
        respond_to_memory_command(command) or
        respond_to_close_browser(command) or
        handle_startup_command(command)):
        return False

    if is_browser_command(command):
        query = extract_browser_query(command)
        speak("Opening the browser for you.")
        webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}")
        return False

    if re.search(r'\b(what|who|how|why|when|where)\b|\?$', command):
        if search_background_answer(command):
            return False
        speak("I couldn't find a direct answer from the background search. If you want, say 'open browser' or 'search online' and I will browse for you.")
        return False

    if re.search(r'\b(jarvis|tron)\b', command):
        speak("Yes Kim? I am listening. How can I assist you?")
        return False

    speak("I don't have a response for that yet, but I'm learning. Can you try asking me something else?")
    return False


# ---------------------------
# Main Loop
# ---------------------------
def main():
    speak("Hello Kim. I am your voice assistant TRON. How can I help you today?")

    while True:
        command = listen()

        if not command:
            continue

        # Exit check
        if check_exit_command(command):
            break

        # Response handlers
        if (respond_to_greeting(command) or
            respond_to_how_are_you(command) or
            respond_to_whats_up(command) or
            respond_to_thanks(command) or
            respond_to_help(command) or
            respond_to_name_query(command) or
            respond_to_creator_query(command) or
            respond_to_joke(command) or
            respond_to_time(command) or
            respond_to_date(command) or
            respond_to_memory_query(command) or
            respond_to_memory_command(command) or
            respond_to_close_browser(command) or
            handle_startup_command(command)):
            continue

        # Browser command
        if is_browser_command(command):
            query = extract_browser_query(command)
            speak("Opening the browser for you.")
            webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}")
            continue

        # Background search for questions
        if re.search(r'\b(what|who|how|why|when|where)\b|\?$', command):
            if search_background_answer(command):
                continue
            speak("I couldn't find a direct answer from the background search. If you want, say 'open browser' or 'search online' and I will browse for you.")
            continue

        # Respond to direct name call
        if re.search(r'\b(jarvis|tron)\b', command):
            speak("Yes Kim? I am listening. How can I assist you?")
            continue

        # Default fallback
        speak("I don't have a response for that yet, but I'm learning. Can you try asking me something else?")


def run_gui():
    global orb_canvas, orb_oval, orb_inner, orb_glow, orb_text, orb_status_label

    root = tk.Tk()
    root.title("TRON Orb")
    root.geometry("160x160+200+200")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.wm_attributes("-transparentcolor", "black")
    root.config(bg="black")

    canvas = tk.Canvas(root, width=160, height=160, bg="black", highlightthickness=0)
    canvas.pack()

    orb_canvas = canvas
    orb_glow = canvas.create_oval(6, 6, 154, 154, outline="#00B0FF", width=4, fill="")
    orb_oval = canvas.create_oval(20, 20, 140, 140, fill="#0A8CF0", outline="#69D9FF", width=5)
    orb_inner = canvas.create_oval(42, 42, 118, 118, fill="#003F73", outline="#7EDCFF", width=2)
    orb_text = canvas.create_text(80, 80, text="J", fill="white", font=("Segoe UI", 40, "bold"))

    orb_status_label = tk.Label(root, text="Ready", bg="black", fg="#BFF4FF", font=("Segoe UI", 8, "bold"))
    orb_status_label.place(x=58, y=140)

    def ask_command(event=None):
        set_orb_state("listening", "Listening")
        root.update_idletasks()
        command = simpledialog.askstring("TRON", "Ask TRON:", parent=root)
        if command:
            set_orb_state("thinking", "Thinking")
            def worker():
                should_exit = process_command(command.lower().strip())
                set_orb_state("idle", "Ready")
                if should_exit:
                    root.after(0, root.quit)
            threading.Thread(target=worker, daemon=True).start()
        else:
            set_orb_state("idle", "Ready")

    def start_move(event):
        root.mouse_x = event.x
        root.mouse_y = event.y

    def on_move(event):
        x = event.x_root - root.mouse_x
        y = event.y_root - root.mouse_y
        root.geometry(f"+{x}+{y}")

    canvas.bind("<Button-1>", ask_command)
    canvas.bind("<ButtonPress-3>", start_move)
    canvas.bind("<B3-Motion>", on_move)
    root.bind("<Escape>", lambda e: root.quit())

    set_orb_state("idle", "Ready")
    start_orb_animation("idle")
    speak("Hello Kim. TRON is now running as an orb. Right-click and drag to move me. Left-click to ask.")
    root.mainloop()

if __name__ == "__main__":
    try:
        run_gui()
    except KeyboardInterrupt:
        speak("Goodbye!")