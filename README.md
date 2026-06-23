# Antigravity Touch Bar Quota Widget

A BetterTouchTool (BTT) Touch Bar widget to display live Antigravity remaining quota percentages (weekly and hourly limits) for Gemini and Claude models. The widget is configured to display **only when the Antigravity application window is frontmost and active on screen**.

## Features

- **Model Separation**: Displays remaining quotas for Gemini (`G`) and Claude (`C`) side-by-side.
- **Refresh Countdowns**: Automatically shows countdown timers (e.g. `(4h10m)` or `(3d8h)`) when limits are partially or fully exhausted.
- **Auto-Centered & Scaled Layout**: Set to font size `16` and height `30` to fit the Touch Bar perfectly.
- **Interactive Action**: Click the widget on the Touch Bar to launch or bring the Antigravity application to focus.
- **App-Scoped Visibility**: Hidden automatically when you switch to other applications.

---

## Prerequisites

1. **MacBook with Touch Bar** (physical or virtual).
2. **BetterTouchTool (BTT)** installed.
3. **Python 3** with the `websocket-client` package:
   ```bash
   pip3 install websocket-client
   ```
4. **Antigravity App** running on your Mac (which automatically writes its remote debugging port to `~/Library/Application Support/Antigravity/DevToolsActivePort`).

---

## Installation

### Step 1: Deploy the Scraper Script

1. Create a folder named `~/.antigravity-touchbar/` on your Mac.
2. Save [get_quotas.py](get_quotas.py) inside that folder:
   ```bash
   mkdir -p ~/.antigravity-touchbar
   cp get_quotas.py ~/.antigravity-touchbar/get_quotas.py
   ```

### Step 2: Import into BetterTouchTool

1. Download [AntigravityTouchbar.bttpreset](AntigravityTouchbar.bttpreset).
2. Open BetterTouchTool.
3. Go to **Presets** (top right) -> **Import Preset...** and select the downloaded `.bttpreset` file.
4. Enable the preset.

### Step 3: Configure Python Path in BTT (If Needed)

By default, the imported widget runs:
```applescript
do shell script "/usr/bin/python3 ~/.antigravity-touchbar/get_quotas.py"
```

Because BTT runs in a non-interactive shell without user PATH variables, you might need to adjust the path to your `python3` binary:
1. Open Terminal and check your python3 path:
   ```bash
   which python3
   ```
2. In BetterTouchTool, select **Antigravity** in the sidebar, open the **Touch Bar** tab, select the widget, and edit the AppleScript code to point to your exact `python3` path.

---

## How It Works

1. The widget connects via Chrome DevTools Protocol (CDP) WebSocket using the dynamic port from `DevToolsActivePort`.
2. It executes a JavaScript scraper that invisibly opens the Settings -> Models modal, extracts the weekly and 5-hour limit percentages/refresh times, closes the modal, and returns the JSON layout to BTT.
3. If Antigravity is closed or offline, the widget displays `Antigravity Offline`.
