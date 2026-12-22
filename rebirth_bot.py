import os

from dotenv import load_dotenv
import time
import random
import sys
import requests
import threading
import tkinter as tk
from tkinter import ttk
from pathlib import Path

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

import cv2
import numpy as np
import mss
import pyautogui
pyautogui.FAILSAFE = False  # <--- WYŁĄCZENIE BŁĘDU ROGU EKRANU
import keyboard

try:
    import win32gui
    import win32con
    import win32process
    import win32api
except ImportError:
    win32gui = None

if getattr(sys, "frozen", False):
    SCRIPT_DIR = Path(sys.executable).resolve().parent
else:
    SCRIPT_DIR = Path(__file__).resolve().parent

env_path = SCRIPT_DIR / ".env"
load_dotenv(env_path)

# ====== DISCORD WEBHOOK (Do wysyłania ładnych powiadomień) ======
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")

# ====== DISCORD BOT (Do odbierania komend sterujących) ======
DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN")

# ====== ZMIENNE GLOBALNE (Sterowane z GUI) ======
CURRENT_REBIRTH = 1570
RECOVERY_WAIT_SECONDS = 47 

# ====== SZABLONY OBRAZKOW ======
TEMPLATE_REBIRTH = SCRIPT_DIR / "template_rebirth.png"
TEMPLATE_CONFIRM = SCRIPT_DIR / "template_confirm.png"
TEMPLATE_ENTER_TOWER = SCRIPT_DIR / "template_enter_tower.png"
TEMPLATE_DEFEAT_DISMISS = SCRIPT_DIR / "template_defeat_dismiss.png"
TEMPLATE_CONTINUE_CLIMB = SCRIPT_DIR / "template_continue_climb.png"
TEMPLATE_ROBUX_WARNING = SCRIPT_DIR / "template_robux_warning.png"
TEMPLATE_ROBUX_X = SCRIPT_DIR / "template_robux_x.png"
TEMPLATE_MILESTONES = SCRIPT_DIR / "template_milestones.png"
TEMPLATE_CLAIM_ALL = SCRIPT_DIR / "template_claim_all.png"
TEMPLATE_RECONNECT = SCRIPT_DIR / "template_reconnect.png"
TEMPLATE_REBIRTH_READY = SCRIPT_DIR / "template_rebirth_ready.png"
TEMPLATE_RETREAT = SCRIPT_DIR / "template_retreat.png"
TEMPLATE_ENTER_TOWER_ALT = SCRIPT_DIR / "template_enter_tower_alt.png"  # opcjonalny - wariant "zawieszonego" hover
TEMPLATE_REBIRTH_CONTINUE = SCRIPT_DIR / "template_rebirth_continue.png"
TEMPLATE_REBIRTH_CLOSE_X = SCRIPT_DIR / "template_rebirth_close_x.png"

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004

MAX_CLIMB_WAIT_SECONDS = 300   
ENTER_TOWER_STUCK_SECONDS = 90  # jesli tyle czasu utkniemy w ENTER_TOWER - odswiez kursor i alarmuj
ENABLE_FEEDER_AUTO_UPGRADE = True  
FEEDER_KEY = "e"
FEEDER_PRESS_INTERVAL = (0.01, 0.05)

MATCH_THRESHOLD = 0.85
REBIRTH_MATCH_THRESHOLD = 0.70  
TOWER_CHECK_INTERVAL = (1.0, 2.0)
PANEL_OPEN_WAIT = (0.8, 1.3)
COOLDOWN_AFTER_REBIRTH = 5.0

# ====== STAN BOTA ======
running = False
program_closing = False
bot_needs_reset = False

session_rebirths = 0
session_total_time = 0.0

template_rebirth = None
template_confirm = None
template_enter_tower = None
template_defeat_dismiss = None
template_continue_climb = None
template_robux_warning = None
template_robux_x = None
template_milestones = None
template_claim_all = None
template_reconnect = None
template_rebirth_ready = None
template_retreat = None
template_enter_tower_alt = None
template_rebirth_continue = None
template_rebirth_close_x = None

last_feeder_check = 0.0
last_stuck_alert_time = 0.0
STUCK_ALERT_COOLDOWN = 600  # nie czesciej niz raz na 10 min, zeby nie zasypac Discorda
feeder_blocked = False
feeder_cooldown_until = 0.0
last_rebirth_time = 0.0
last_anti_afk_time = 0.0


def load_template(path, required=True):
    if not path.exists():
        if required:
            print(f"[BLAD] Nie ma takiego pliku: {path}")
        return None
    # ZMIANA: Wracamy do IMREAD_COLOR
    img = cv2.imread(str(path), cv2.IMREAD_COLOR) 
    if img is None:
        if required:
            print(f"[BLAD] Nie da się odczytać: {path}")
        return None
    return img


def format_time(seconds):
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h}h {m}m {s}s"
    return f"{m}m {s}s"


def send_discord_webhook(rebirth_num, duration_sec, avg_time_sec):
    if not DISCORD_WEBHOOK_URL:
        return
        
    time_str = format_time(duration_sec)
    avg_str = format_time(avg_time_sec)
    
    data = {
        "username": "Chicken Bot",
        "embeds": [
            {
                "title": "🚀 Nowy Rebirth Wbity!",
                "color": 5814783,
                "fields": [
                    {"name": "🏆 Aktualny poziom", "value": f"**Rebirth #{rebirth_num}**", "inline": True},
                    {"name": "⏱️ Czas cyklu", "value": time_str, "inline": True},
                    {"name": "📊 Średnia z sesji", "value": avg_str, "inline": False}
                ],
                "footer": {"text": "Automatyzacja farmy zakończona sukcesem"}
            }
        ]
    }
    
    try:
        requests.post(DISCORD_WEBHOOK_URL, json=data, timeout=5)
        print("[Discord] Powiadomienie wysłane!")
    except Exception as e:
        print(f"[Discord] Błąd podczas wysyłania: {e}")


def send_discord_alert(message):
    if not DISCORD_WEBHOOK_URL:
        return
    data = {
        "username": "Chicken Bot",
        "embeds": [
            {
                "title": "⚠️ Bot utknął",
                "description": message,
                "color": 15158332,
            }
        ],
    }
    try:
        requests.post(DISCORD_WEBHOOK_URL, json=data, timeout=5)
    except Exception as e:
        print(f"[Discord] Błąd podczas wysyłania alertu: {e}")


def grab_screen(sct, monitor):
    shot = sct.grab(monitor)
    img = np.array(shot)
    # ZMIANA: Wracamy do COLOR_BGRA2BGR
    return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)


def find_on_screen(screen_img, template_img, threshold=MATCH_THRESHOLD):
    result = cv2.matchTemplate(screen_img, template_img, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    if max_val >= threshold:
        h, w = template_img.shape[:2]
        cx = max_loc[0] + random.randint(int(w * 0.3), int(w * 0.7))
        cy = max_loc[1] + random.randint(int(h * 0.3), int(h * 0.7))
        return (cx, cy), max_val
    return None, max_val


def human_click(x, y):
    screen_width = 1920
    screen_height = 1080
    abs_x = int((x * 65535) / screen_width)
    abs_y = int((y * 65535) / screen_height)

    # 1. Najazd myszką na cel
    ctypes.windll.user32.mouse_event(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, abs_x, abs_y, 0, 0)
    time.sleep(0.15)
    ctypes.windll.user32.mouse_event(MOUSEEVENTF_MOVE, 1, 1, 0, 0)
    time.sleep(0.2)
    
    # 2. Kliknięcie
    ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    time.sleep(0.15)
    ctypes.windll.user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    time.sleep(0.1)
    
    # 3. ANTY-HOVER (Poprawione na 150, 150)
    pyautogui.moveTo(150, 150)


def maybe_upgrade_feeder():
    global last_feeder_check, feeder_blocked, feeder_cooldown_until
    if not ENABLE_FEEDER_AUTO_UPGRADE or feeder_blocked:
        return
    now = time.time()
    if now < feeder_cooldown_until:
        return
    if now - last_feeder_check < random.uniform(*FEEDER_PRESS_INTERVAL):
        return
    last_feeder_check = now
    keyboard.press_and_release(FEEDER_KEY)


def anti_afk_movement():
    global last_anti_afk_time
    now = time.time()
    if now - last_anti_afk_time > 840:
        print("[BOT] Wykonuję stacjonarny Anti-AFK (skok + obrót kamery)...")
        
        # Skok w miejscu
        keyboard.press('space')
        time.sleep(0.1)
        keyboard.release('space')
        
        time.sleep(0.2)
        
        # Obrót kamery w prawo...
        keyboard.press('right')
        time.sleep(0.15)
        keyboard.release('right')
        
        time.sleep(0.1)
        
        # ...i powrót kamery w lewo do punktu wyjścia
        keyboard.press('left')
        time.sleep(0.15)
        keyboard.release('left')
        
        last_anti_afk_time = now
        print("[BOT] Anti-AFK zakończony.")


def try_reconnect(sct, monitor):
    screen = grab_screen(sct, monitor)
    pos, score = find_on_screen(screen, template_reconnect, threshold=0.85)
    if pos:
        print(f"[BOT] Wykryto wyrzucenie z serwera. Klikam Reconnect (pewność {score:.2f})")
        human_click(*pos)
        print("[BOT] Czekam 20 sekund na ponowne załadowanie gry...")
        time.sleep(20.0)
        pyautogui.moveTo(150, 150)
        return True
    return False


def try_dismiss_defeat(sct, monitor):
    screen = grab_screen(sct, monitor)
    pos, score = find_on_screen(screen, template_defeat_dismiss)
    if not pos:
        return False
    print(f"[BOT] Popup porazki (pewnosc {score:.2f}) -> zamykam")
    human_click(*pos)
    time.sleep(random.uniform(*PANEL_OPEN_WAIT))
    return True


def try_continue_climb(sct, monitor):
    screen = grab_screen(sct, monitor)
    pos, score = find_on_screen(screen, template_continue_climb)
    if not pos:
        return False
    print(f"[BOT] Wybor startu Tower (pewnosc {score:.2f}) -> celuje w żółty przycisk")
    target_x = pos[0] + 180
    target_y = pos[1] + 25
    human_click(target_x, target_y)
    time.sleep(random.uniform(*PANEL_OPEN_WAIT))
    return True

def wait_and_click_template(sct, monitor, template, label, timeout=8.0, threshold=0.75, max_clicks=3):
    if template is None:
        return False

    deadline = time.time() + timeout
    clicks = 0

    while time.time() < deadline and clicks < max_clicks and running and not program_closing:
        screen = grab_screen(sct, monitor)
        pos, score = find_on_screen(screen, template, threshold=threshold)
        if pos:
            time.sleep(0.2)  # chwila na dokończenie animacji wyskakiwania
            print(f"[BOT] Klikam {label} (pewność {score:.2f}, próba {clicks + 1}/{max_clicks})")
            human_click(*pos)
            clicks += 1
            time.sleep(0.6)

            # Sprawdzenie, czy przycisk zniknął po kliknięciu
            screen_after = grab_screen(sct, monitor)
            pos_after, _ = find_on_screen(screen_after, template, threshold=threshold)
            if not pos_after:
                return True
        else:
            if clicks > 0:
                return True
            time.sleep(0.25)

    if clicks == 0:
        print(f"[BOT] Nie znaleziono {label} w ciągu {timeout:.0f}s.")
    return clicks > 0


def dismiss_post_rebirth_popups(sct, monitor):
    wait_and_click_template(
        sct, monitor, template_rebirth_continue, "CONTINUE (po rebirthie)", timeout=10.0, threshold=0.75
    )
    wait_and_click_template(
        sct, monitor, template_rebirth_close_x, "X (zamknięcie po rebirthie)", timeout=8.0, threshold=0.75
    )

def try_rebirth(sct, monitor):
    global CURRENT_REBIRTH, last_rebirth_time, app
    global session_rebirths, session_total_time
    
    screen = grab_screen(sct, monitor)
    pos, score = find_on_screen(screen, template_rebirth, threshold=REBIRTH_MATCH_THRESHOLD)
    
    if not pos:
        return False
        
    print(f"[BOT] Wykrzyknik gotowy (pewność {score:.2f}) -> klikam jajko")
    target_x = pos[0] - 10
    target_y = pos[1] + 30
    human_click(target_x, target_y)
    pyautogui.moveTo(150, 150) # Anty-hover
    
    print("[BOT] Czekam na pełne załadowanie panelu (4 sekundy)...")
    time.sleep(4.0) 
    
    # --- NOWY SYSTEM UPARTEGO KLIKANIA REBIRTHA ---
    for proba in range(1, 3):
        screen2 = grab_screen(sct, monitor)
        pos2, score2 = find_on_screen(screen2, template_confirm, threshold=0.75) 
        
        if pos2:
            print(f"[BOT] Widzę przycisk POTWIERDŹ. Zaczynam klikać do oporu!")
            klikniecia = 0
            
            while klikniecia < 15:
                human_click(*pos2)
                pyautogui.moveTo(150, 150) # Anty-hover po każdym kliku
                time.sleep(0.6) # Krótka przerwa na reakcję gry
                
                # Sprawdzamy, czy przycisk zniknął
                screen_check = grab_screen(sct, monitor)
                pos_check, _ = find_on_screen(screen_check, template_confirm, threshold=0.75)
                
                if not pos_check:
                    print(f"[BOT] Przycisk zniknął! Rebirth wykonany.")
                    CURRENT_REBIRTH += 1
                    
                    # Zliczanie średniej
                    duration = time.time() - last_rebirth_time
                    last_rebirth_time = time.time()
                    
                    session_rebirths += 1
                    session_total_time += duration
                    avg_duration = session_total_time / session_rebirths
                    
                    if app: app.update_rebirth_ui(CURRENT_REBIRTH)
                    
                    # NOWE: klikamy CONTINUE, a potem X
                    dismiss_post_rebirth_popups(sct, monitor)
                    
                    send_discord_webhook(CURRENT_REBIRTH, duration, avg_duration)
                    
                    time.sleep(COOLDOWN_AFTER_REBIRTH)
                    return True
                
                klikniecia += 1
                print(f"[BOT] Gra blokuje Rebirth... klikam ponownie ({klikniecia}/15)")
            
            print("[BOT] Poddaję się po 15 próbach. Odrzucam Rebirth.")
            break # Wychodzi z pętli do sprawdzania Milestones/krzyżyka
        time.sleep(0.5)
        
    # -----------------------------------------------
        
    print("[BOT] Brak zielonego przycisku Rebirth na ekranie. Szukam Milestones...")
    screen3 = grab_screen(sct, monitor)
    pos_mile, score_mile = find_on_screen(screen3, template_milestones, threshold=0.65)
    
    if pos_mile:
        print(f"[BOT] Znalazłem MILESTONES (pewność {score_mile:.2f}) -> celuję w środek przycisku")
        target_x = pos_mile[0] - 40
        target_y = pos_mile[1] + 15
        human_click(target_x, target_y)
        pyautogui.moveTo(150, 150) # Anty-hover
        time.sleep(1.5) 
        
        screen4 = grab_screen(sct, monitor)
        pos_claim, score_claim = find_on_screen(screen4, template_claim_all, threshold=0.65)
        if pos_claim:
            print(f"[BOT] Odbieram darmowe nagrody CLAIM ALL (pewność {score_claim:.2f})!")
            human_click(*pos_claim)
            pyautogui.moveTo(150, 150) # Anty-hover
            time.sleep(1.5)
            
        print("[BOT] Sprzątam po nagrodach -> Klikam krzyżyk DWA RAZY.")
        for i in range(2):
            screen_x = grab_screen(sct, monitor)
            pos_x, score_x = find_on_screen(screen_x, template_robux_x, threshold=0.70)
            if pos_x:
                print(f"[BOT] Zamykam okno {i+1}/2 (pewność X: {score_x:.2f})")
                human_click(*pos_x)
            else:
                human_click(100, 100) 
            pyautogui.moveTo(150, 150) # Anty-hover
            time.sleep(1.0)
            
        return False
            
    print("[BOT] Nic do zrobienia w panelu. Zamykam go jednym X.")
    screen_end = grab_screen(sct, monitor)
    pos_x, _ = find_on_screen(screen_end, template_robux_x, threshold=0.70)
    if pos_x:
        human_click(*pos_x)
    else:
        human_click(100, 100) 
        
    pyautogui.moveTo(150, 150) # Anty-hover
    time.sleep(1.0)
    return False


def try_dismiss_robux(sct, monitor, current_state):
    global feeder_blocked, feeder_cooldown_until
    screen = grab_screen(sct, monitor)
    pos_warning, _ = find_on_screen(screen, template_robux_warning, threshold=0.80)
    if pos_warning:
        pos_x, score_x = find_on_screen(screen, template_robux_x, threshold=0.75)
        if pos_x:
            print(f"[BOT] Potwierdzono okno Robux - zamykam (pewność X: {score_x:.2f})")
            human_click(*pos_x)
            if current_state != "CLIMBING":
                print("[BOT] Brak kasy. Blokuję ulepszanie na stałe.")
                feeder_blocked = True 
            else:
                cooldown = random.uniform(10.0, 12.0)
                print(f"[BOT] Brak kasy. Wstrzymuję klawisz 'E' na {cooldown:.1f} sekund.")
                feeder_cooldown_until = time.time() + cooldown
            return True
    return False


def toggle_bot():
    global running
    running = not running
    status = "WŁĄCZONY" if running else "ZATRZYMANY"
    print(f"\n[BOT] {status} (F8 = przełącz)")
    if app: app.update_btn_ui()

# ====== ZDALNE STEROWANIE DISCORD ======
def discord_bot_thread_loop():
    global bot_needs_reset, running, CURRENT_REBIRTH
    
    if not DISCORD_BOT_TOKEN:
        print("[Discord] Brak tokena - moduł nasłuchujący wyłączony.")
        return
        
    try:
        import discord
        import asyncio
        
        asyncio.set_event_loop(asyncio.new_event_loop())
        
        intents = discord.Intents.default()
        intents.message_content = True 
        client = discord.Client(intents=intents)

        @client.event
        async def on_ready():
            print(f"\n[Discord] 🤖 Moduł sterujący podłączony pomyślnie jako: {client.user}")
            print(f"[Discord] Bot nasłuchuje komend: !start, !stop, !reset, !status, !screen")

        @client.event
        async def on_message(message):
            global running, bot_needs_reset, CURRENT_REBIRTH
            
            if message.author == client.user:
                return

            if message.content == '!reset':
                bot_needs_reset = True
                running = True
                print("\n[Discord] 📱 Zlecono zdalny RESTART!")
                await message.channel.send("✅ Bot został twardo zresetowany i wznowił pracę!")
                
            elif message.content == '!stop':
                running = False
                print("\n[Discord] 📱 Zlecono zatrzymanie bota!")
                await message.channel.send("🛑 Bot bezpiecznie zatrzymany.")

            elif message.content == '!start':
                running = True
                print("\n[Discord] 📱 Zlecono wznowienie bota!")
                await message.channel.send("▶️ Bot wznowił pracę.")
                
            elif message.content == '!status':
                status = "🟢 Działa" if running else "🔴 Zatrzymany"
                await message.channel.send(f"Status: {status}\nAktualny cel: Rebirth #{CURRENT_REBIRTH}")
                
            elif message.content == '!screen':
                print("\n[Discord] 📸 Generuję zrzut ekranu dla serwera Discord...")
                await message.channel.send("📸 Trwa robienie zdjęcia...")
                try:
                    with mss.mss() as sct:
                        monitor = sct.monitors[1]
                        shot = sct.grab(monitor)
                        img = np.array(shot)
                        # Specjalna konwersja na BGR, żeby kolory na zdjęciu nie były zepsute
                        img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
                        screen_path = str(SCRIPT_DIR / "discord_screen.png")
                        cv2.imwrite(screen_path, img_bgr)
                    
                    with open(screen_path, "rb") as f:
                        picture = discord.File(f)
                        await message.channel.send(file=picture)
                except Exception as e:
                    print(f"[BŁĄD DISCORD] Nie udało się zrobić zrzutu: {e}")
                    await message.channel.send("❌ Błąd! Nie udało się zrobić zrzutu ekranu.")

        print("[Discord] Próbuję nawiązać połączenie z serwerami Discorda...")
        client.run(DISCORD_BOT_TOKEN, log_handler=None)
        
    except ImportError:
        print("\n[BŁĄD KRYTYCZNY DISCORD] Brak biblioteki!")
        print("Wpisz w terminalu dokładnie: pip install discord.py")
    except Exception as e:
        print(f"\n[BŁĄD DISCORD] Logowanie nieudane: {e}")
        print("Sprawdź TOKEN oraz czy zaznaczyłeś 'MESSAGE CONTENT INTENT' w zakładce Bot na portalu dewelopera!")

def focus_roblox_window():
    if win32gui is not None:
        hwnd = win32gui.FindWindow(None, "Roblox")
        if hwnd:
            try:
                # Wymusza przywrócenie okna gry na sam wierzch
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(hwnd)
                time.sleep(0.5) # Czeka ułamek sekundy na reakcję Windowsa
            except Exception as e:
                print(f"[BOT] Błąd aktywacji okna: {e}")

# ====== LOGIKA W TLE (WĄTEK) ======
def bot_thread_loop():
    global template_rebirth, template_confirm, template_enter_tower
    global template_defeat_dismiss, template_continue_climb
    global template_robux_warning, template_robux_x
    global template_milestones, template_claim_all, template_reconnect
    global template_rebirth_ready, template_retreat
    global feeder_blocked, feeder_cooldown_until, last_rebirth_time, last_anti_afk_time
    global program_closing, bot_needs_reset
    global session_rebirths, session_total_time
    global template_rebirth_continue, template_rebirth_close_x

    if sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000002 | 0x80000000 | 0x00000001)

    template_rebirth = load_template(TEMPLATE_REBIRTH)
    template_confirm = load_template(TEMPLATE_CONFIRM)
    template_enter_tower = load_template(TEMPLATE_ENTER_TOWER)
    template_defeat_dismiss = load_template(TEMPLATE_DEFEAT_DISMISS)
    template_continue_climb = load_template(TEMPLATE_CONTINUE_CLIMB)
    template_robux_warning = load_template(TEMPLATE_ROBUX_WARNING)
    template_robux_x = load_template(TEMPLATE_ROBUX_X)
    template_milestones = load_template(TEMPLATE_MILESTONES)
    template_claim_all = load_template(TEMPLATE_CLAIM_ALL)
    template_reconnect = load_template(TEMPLATE_RECONNECT, required=False)
    template_rebirth_ready = load_template(TEMPLATE_REBIRTH_READY, required=False)
    template_retreat = load_template(TEMPLATE_RETREAT, required=False)
    template_rebirth_continue = load_template(TEMPLATE_REBIRTH_CONTINUE)
    template_rebirth_close_x = load_template(TEMPLATE_REBIRTH_CLOSE_X)

    keyboard.add_hotkey("F8", toggle_bot)
    
    state = "ENTER_TOWER"
    state_started_at = 0.0
    feeder_blocked = False 
    feeder_cooldown_until = 0.0
    
    last_rebirth_time = time.time()
    last_anti_afk_time = time.time()

    try:
        with mss.MSS() as sct:
            monitor = sct.monitors[1]

            while not program_closing:
                if bot_needs_reset:
                    state = "ENTER_TOWER"
                    feeder_blocked = False
                    feeder_cooldown_until = 0.0
                    last_rebirth_time = time.time()
                    last_anti_afk_time = time.time()
                    session_rebirths = 0
                    session_total_time = 0.0
                    bot_needs_reset = False
                    pyautogui.moveTo(150, 150) # Bezpieczniejsze porzucenie kursora
                    focus_roblox_window()
                    print("[BOT] Stan zresetowany! Statystyki wyzerowane. Zaczynam od nowa w trybie ENTER_TOWER.")

                if not running:
                    time.sleep(0.2)
                    continue
                    
                anti_afk_movement()
                
                if template_reconnect is not None and try_reconnect(sct, monitor):
                    state = "ENTER_TOWER"
                    continue

                maybe_upgrade_feeder()

                if try_dismiss_robux(sct, monitor, state):
                    continue

                # ============================================================
                # GLOBALNE WYKRYWANIE REBIRTHA (działa niezależnie od stanu)
                # ============================================================
                screen = grab_screen(sct, monitor)
                
                if template_rebirth_ready is not None and template_retreat is not None:
                    pos_ready, _ = find_on_screen(screen, template_rebirth_ready, threshold=0.80)
                    if pos_ready:
                        print("[BOT] Wykryto REBIRTH READY na ekranie! Przerywam aktualną akcję.")
                        pos_retreat, _ = find_on_screen(screen, template_retreat, threshold=0.75)
                        if pos_retreat:
                            human_click(*pos_retreat)
                            print("[BOT] Kliknięto RETREAT. Czekam 10 sekund...")
                            pyautogui.moveTo(150, 150)
                            time.sleep(10.0)
                            
                        # Niezależnie od tego, czy był na wieży, wymusza Rebirth
                        if try_rebirth(sct, monitor):
                            state = "ENTER_TOWER"
                        else:
                            state = "RECOVERING"
                        state_started_at = time.time()
                        continue
                
                # Dodatkowe sprawdzenie, czy wisi sam wykrzyknik
                pos_rebirth_excl, _ = find_on_screen(screen, template_rebirth, threshold=REBIRTH_MATCH_THRESHOLD)
                if pos_rebirth_excl:
                    if try_rebirth(sct, monitor):
                        state = "ENTER_TOWER"
                    else:
                        state = "RECOVERING"
                    state_started_at = time.time()
                    continue
                # ============================================================

                if try_continue_climb(sct, monitor):
                    feeder_blocked = False
                    feeder_cooldown_until = 0.0 
                    continue

                if try_dismiss_defeat(sct, monitor):
                    print("[BOT] Wyszedlem z Tower - sprawdzam rebirth / nagrody")
                    if try_rebirth(sct, monitor):
                        state = "ENTER_TOWER"
                    else:
                        state = "RECOVERING"
                    state_started_at = time.time()
                    continue

                if state == "ENTER_TOWER":
                    pos, score = find_on_screen(screen, template_enter_tower)
                    if pos:
                        print(f"[BOT] Wchodze na Tower (pewnosc {score:.2f})")
                        human_click(*pos)
                        feeder_blocked = False
                        feeder_cooldown_until = 0.0 
                        state = "CLIMBING"
                        state_started_at = time.time()
                        time.sleep(1.5)

                elif state == "CLIMBING":
                    # Stoper przerywania wieży
                    if time.time() - state_started_at > MAX_CLIMB_WAIT_SECONDS:
                        if try_rebirth(sct, monitor):
                            state = "ENTER_TOWER"
                        else:
                            state = "RECOVERING"
                        state_started_at = time.time()
                    else:
                        time.sleep(random.uniform(*TOWER_CHECK_INTERVAL))

                elif state == "RECOVERING":
                    remaining = RECOVERY_WAIT_SECONDS - (time.time() - state_started_at)
                    if remaining <= 0:
                        print("[BOT] Czas regeneracji minal, wracam na Tower")
                        state = "ENTER_TOWER"
                    else:
                        time.sleep(min(remaining, 1.0))
    except Exception as e:
        print(f"[BŁĄD KRYTYCZNY] {e}")
    finally:
        if sys.platform == "win32":
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)

# ====== KLASA INTERFEJSU GRAFICZNEGO ======
class RedirectText:
    def __init__(self, text_widget):
        self.text_widget = text_widget
    def write(self, string):
        self.text_widget.insert(tk.END, string)
        self.text_widget.see(tk.END) 
    def flush(self):
        pass

class BotGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Grow a Chicken Fighter - Bot")
        self.root.geometry("500x520")
        self.root.configure(bg="#2b2b2b")
        self.root.resizable(False, False)

        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TLabel", background="#2b2b2b", foreground="#ffffff", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 12, "bold"))

        frame_settings = tk.Frame(root, bg="#2b2b2b", pady=10)
        frame_settings.pack(fill=tk.X, padx=20)

        ttk.Label(frame_settings, text="Aktualny Rebirth:").grid(row=0, column=0, sticky="w", pady=5)
        self.entry_rebirth = ttk.Entry(frame_settings, width=10, justify="center")
        self.entry_rebirth.insert(0, str(CURRENT_REBIRTH))
        self.entry_rebirth.grid(row=0, column=1, padx=10, pady=5)

        ttk.Label(frame_settings, text="Czas regeneracji (s):").grid(row=1, column=0, sticky="w", pady=5)
        self.entry_recovery = ttk.Entry(frame_settings, width=10, justify="center")
        self.entry_recovery.insert(0, str(RECOVERY_WAIT_SECONDS))
        self.entry_recovery.grid(row=1, column=1, padx=10, pady=5)

        self.btn_start = tk.Button(root, text="START BOT (F8)", font=("Segoe UI", 14, "bold"), 
                                   bg="#28a745", fg="white", activebackground="#218838", activeforeground="white",
                                   command=self.btn_toggle_click, relief="flat", height=2)
        self.btn_start.pack(fill=tk.X, padx=20, pady=(10, 5))

        self.btn_restart = tk.Button(root, text="RESTART BOTA (Twardy Reset)", font=("Segoe UI", 11, "bold"), 
                                   bg="#007bff", fg="white", activebackground="#0056b3", activeforeground="white",
                                   command=self.btn_restart_click, relief="flat", height=1)
        self.btn_restart.pack(fill=tk.X, padx=20, pady=(0, 15))

        ttk.Label(root, text="Konsola logów bota:").pack(anchor="w", padx=20)
        self.console = tk.Text(root, height=12, bg="#1e1e1e", fg="#00ff00", font=("Consolas", 9), relief="flat")
        self.console.pack(fill=tk.BOTH, padx=20, pady=(0, 20), expand=True)

        sys.stdout = RedirectText(self.console)

        print("Gotowe! Aby sterować z discorda wpisz na czacie: !start, !stop, !reset, !status, !screen")

        self.bot_thread = threading.Thread(target=bot_thread_loop, daemon=True)
        self.bot_thread.start()
        
        self.discord_thread = threading.Thread(target=discord_bot_thread_loop, daemon=True)
        self.discord_thread.start()
        
        self.check_status()

    def update_rebirth_ui(self, new_val):
        self.entry_rebirth.delete(0, tk.END)
        self.entry_rebirth.insert(0, str(new_val))

    def btn_toggle_click(self):
        toggle_bot() 
        self.update_btn_ui()

    def btn_restart_click(self):
        global running, bot_needs_reset, CURRENT_REBIRTH, RECOVERY_WAIT_SECONDS
        print("\n[GUI] Wymuszono twardy restart bota...")
        try:
            CURRENT_REBIRTH = int(self.entry_rebirth.get())
            RECOVERY_WAIT_SECONDS = int(self.entry_recovery.get())
        except ValueError:
            print("[BLAD] Wprowadzono niepoprawne liczby w ustawieniach!")
            return
        bot_needs_reset = True
        running = True
        self.update_btn_ui()

    def update_btn_ui(self):
        global CURRENT_REBIRTH, RECOVERY_WAIT_SECONDS
        if running:
            try:
                CURRENT_REBIRTH = int(self.entry_rebirth.get())
                RECOVERY_WAIT_SECONDS = int(self.entry_recovery.get())
            except ValueError:
                print("[BLAD] Błąd odczytu GUI.")
                toggle_bot()
                return
            self.btn_start.config(text="STOP BOT (F8)", bg="#dc3545", activebackground="#c82333")
            self.entry_rebirth.config(state="disabled")
            self.entry_recovery.config(state="disabled")
        else:
            self.btn_start.config(text="START BOT (F8)", bg="#28a745", activebackground="#218838")
            self.entry_rebirth.config(state="normal")
            self.entry_recovery.config(state="normal")

    def check_status(self):
        if running and self.btn_start.cget("text") == "START BOT (F8)":
            self.update_btn_ui()
        elif not running and self.btn_start.cget("text") == "STOP BOT (F8)":
            self.update_btn_ui()
        self.root.after(200, self.check_status)

app = None

def on_closing():
    global program_closing, running
    running = False
    program_closing = True
    root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = BotGUI(root)
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()