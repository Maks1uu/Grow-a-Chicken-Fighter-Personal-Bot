# Grow a Chicken Fighter — CV Automation Bot

> **Project Status:** This project was built and actively used during the peak popularity of *Grow a Chicken Fighter* (Roblox). Because the bot relies on screen template matching, subsequent game UI updates may have made some secondary flows outdated or require re-capturing UI templates using `kreator.py`. The core rebirth automation loop, state machine, and remote telemetry architecture remain preserved as originally designed.

A Windows desktop automation tool built in Python that combines real-time computer vision, low-level Win32 input simulation, a multithreaded Tkinter interface, and remote monitoring/control via Discord.

## Key Features

* **Core Rebirth Automation & State Machine:** Manages the main gameplay loop (`ENTER_TOWER` → `CLIMBING` → `RECOVERING`), detects rebirth readiness, handles confirmation retries, and dismisses post-rebirth popups.
* **Real-Time Computer Vision:** Captures screen frames with `mss` and detects game UI states using OpenCV template matching (`cv2.TM_CCOEFF_NORMED`). Includes a standalone `kreator.py` utility for re-capturing template crops on different setups or after game updates.
* **Low-Level Windows Input & Stability:** Uses `ctypes` Win32 `mouse_event` with DPI awareness, cursor anti-hover positioning, Windows sleep prevention (`SetThreadExecutionState`), stationary Anti-AFK routines, and disconnect recovery.
* **Multithreaded Desktop GUI:** Built with `tkinter`, allowing live editing of the rebirth counter and recovery timer, `F8` global toggle hotkey, hard state reset, and a redirected live console log without blocking the main loop.
* **Discord Telemetry & Remote Control:**
  * **Webhooks:** Sends rich embeds with current rebirth number, cycle duration, and session average.
  * **Bot Commands:** Supports remote management via `!start`, `!stop`, `!reset`, `!status`, and `!screen` (captures and uploads a live screenshot).

## Tech Stack

* **Language:** Python 3
* **Computer Vision & Capture:** OpenCV (`opencv-python`), NumPy, `mss`
* **OS Integration & Input:** Win32 API (`ctypes`, `pywin32`), `keyboard`, `PyAutoGUI`
* **UI & Concurrency:** `tkinter`, `threading`
* **Integrations & Config:** `discord.py`, `requests`, `python-dotenv`

## Display & Window Requirements

The bundled `template_*.png` assets are strictly calibrated for the following Windows setup:

* **Display Resolution:** 1920×1080
* **Windows Display Scaling:** **125%**
* **Roblox Window Size:** **Minimum (smallest) window size**

Because OpenCV template matching is scale-sensitive, running Roblox fullscreen, in a resized window, or at a different Windows scaling percentage will prevent UI elements from matching unless you re-capture the templates with `kreator.py` / `kreator.exe`.

## Quick Start

### Option 1: Pre-built Windows Release (`.exe`)
1. Download and extract the latest `.zip` archive from the **Releases** tab.
2. *(Optional)* To enable Discord notifications and remote commands, copy `.env.example` to `.env` in the same folder as `rebirth_bot.exe` and fill in your credentials:
   ```env
   DISCORD_BOT_TOKEN=your_bot_token_here
   DISCORD_WEBHOOK_URL=your_webhook_url_here
   ```
3. Set Windows scaling to **125%**, resize the Roblox client to its **smallest window size**, and run `rebirth_bot.exe` (use `kreator.exe` if you need to re-capture any `template_*.png` files for another setup).

> **Note:** Unsigned PyInstaller executables that capture the screen and simulate keyboard/mouse input may trigger false positives in Windows Defender / SmartScreen.

<details>
<summary><strong>How to set up Discord Webhook & Bot Token (click to expand)</strong></summary>

1. **Create a Discord Webhook (for rebirth notifications):**
   * Open your private Discord server → right-click a text channel → **Edit Channel** → **Integrations** → **Webhooks**.
   * Click **New Webhook**, then **Copy Webhook URL**.

2. **Create a Discord Bot (for `!start`, `!stop`, `!screen` commands):**
   * Go to the [Discord Developer Portal](https://discord.com/developers/applications) and click **New Application**.
   * Open the **Bot** tab on the left → click **Reset Token** and copy your token.
   * Scroll down to **Privileged Gateway Intents**, enable **Message Content Intent**, and click **Save Changes** *(required for reading `!` commands)*.
   * Go to **OAuth2** → **URL Generator**:
     * Under **Scopes**, check `bot`.
     * Under **Bot Permissions**, check `View Channels`, `Send Messages`, `Attach Files`, and `Read Message History`.
   * Open the generated URL at the bottom and invite the bot to your private server.

3. **Save credentials in `.env`:**
   * Copy `.env.example` and rename it to `.env` (in the same folder as `rebirth_bot.exe` / `rebirth_bot.py`).
   * Paste both values inside without quotes or extra spaces:
     ```env
     DISCORD_BOT_TOKEN=paste_your_bot_token_here
     DISCORD_WEBHOOK_URL=paste_your_webhook_url_here
     ```

</details>

### Option 2: Run from Source
```bash
git clone [https://github.com/Maks1uu/Grow-a-Chicken-Fighter-Personal-Bot.git](https://github.com/Maks1uu/Grow-a-Chicken-Fighter-Personal-Bot.git)
cd Grow-a-Chicken-Fighter-Personal-Bot
pip install -r requirements.txt
python rebirth_bot.py
```

## Disclaimer

Created for personal use and educational/portfolio purposes to explore computer vision pipelines, OS-level automation, and asynchronous Discord integrations.