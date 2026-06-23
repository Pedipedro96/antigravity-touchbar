import sys
import os
import datetime
import urllib.request
import json
import websocket
import subprocess

def log_message(msg):
    home = os.path.expanduser("~")
    log_dir = os.path.join(home, ".antigravity-touchbar")
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    log_path = os.path.join(log_dir, "widget.log")
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(log_path, "a") as f:
            f.write(f"[{timestamp}] {msg}\n")
    except Exception as e:
        print(f"Failed to log: {e}", file=sys.stderr)

def get_websocket_url():
    port = 58318
    try:
        home = os.path.expanduser("~")
        port_file = os.path.join(home, "Library/Application Support/Antigravity/DevToolsActivePort")
        if os.path.exists(port_file):
            with open(port_file, "r") as f:
                port = int(f.readline().strip())
    except Exception as e:
        log_message(f"Error reading DevToolsActivePort: {e}")
        
    try:
        req = urllib.request.urlopen(f"http://localhost:{port}/json/list")
        tabs = json.loads(req.read().decode('utf-8'))
        for tab in tabs:
            if tab.get('type') == 'page' and 'webSocketDebuggerUrl' in tab:
                return tab['webSocketDebuggerUrl']
    except Exception as e:
        log_message(f"Error fetching WebSocket URL on port {port}: {e}")
    return None

def evaluate_js_async(ws_url, expression):
    try:
        ws = websocket.create_connection(ws_url, suppress_origin=True)
        payload = {
            "id": 1,
            "method": "Runtime.evaluate",
            "params": {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": True
            }
        }
        ws.send(json.dumps(payload))
        result = ws.recv()
        ws.close()
        res_json = json.loads(result)
        if 'result' in res_json and 'result' in res_json['result']:
            res = res_json['result']['result']
            if 'value' in res:
                return res['value']
            else:
                return res
    except Exception:
        pass
    return None

def format_refresh(refresh_str):
    if not refresh_str or "charged" in refresh_str.lower() or "n/a" in refresh_str.lower():
        return ""
    import re
    s = refresh_str.lower().strip()
    s = s.replace('days', 'd').replace('day', 'd')
    s = s.replace('hours', 'h').replace('hour', 'h')
    s = s.replace('minutes', 'm').replace('minute', 'm')
    s = s.replace(',', '')
    s = re.sub(r'\s*([hmd])\s*', r'\1', s)
    return "(" + s + ")"

def get_symbol(pct_str):
    try:
        val = int(pct_str.replace('%', '').strip())
    except:
        val = 100
    if val >= 81:
        return "●"
    elif val >= 36:
        return "◕"
    elif val >= 16:
        return "◔"
    else:
        return "○"

def main():
    log_message("get_quotas.py started")
    ws_url = get_websocket_url()
    if not ws_url:
        result_dict = {
            "text": "Antigravity Offline",
            "background_color": "0, 0, 0, 0",
            "font_color": "255, 255, 255, 255",
            "font_size": 14,
            "icon_path": "",
            "BTTWidgetWidth": 150
        }
        print(json.dumps(result_dict))
        log_message("Antigravity Offline")
        return

    js_code = """
    (async () => {
      let wasOpen = false;
      let style = null;
      try {
        let modelsTab = document.querySelector('[data-testid="settings-nav-item-Models"]');
        wasOpen = !!modelsTab;

        if (!wasOpen) {
          const styleId = "btt-touchbar-hide-settings";
          style = document.getElementById(styleId);
          if (!style) {
            style = document.createElement('style');
            style.id = styleId;
            style.innerHTML = `
              div.fixed.inset-0, div.fixed[class*="z-"], div[class*="animate-modal"], div[class*="Modal"], [role="dialog"] {
                opacity: 0 !important;
                visibility: hidden !important;
                pointer-events: none !important;
                transition: none !important;
                animation: none !important;
              }
              * {
                transition: none !important;
                animation-duration: 0s !important;
                animation-delay: 0s !important;
              }
            `;
            document.head.appendChild(style);
            document.body.offsetHeight;
          }

          const btn = document.querySelector('[data-testid="settings-button"]');
          if (!btn) return { error: "settings-button not found" };
          btn.click();
          for (let i = 0; i < 20; i++) {
            await new Promise(r => setTimeout(r, 100));
            modelsTab = document.querySelector('[data-testid="settings-nav-item-Models"]');
            if (modelsTab) break;
          }
        }

        if (modelsTab) modelsTab.click();
        
        let geminiHeader = null;
        let claudeHeader = null;
        for (let i = 0; i < 30; i++) {
          await new Promise(r => setTimeout(r, 100));
          geminiHeader = Array.from(document.querySelectorAll('*')).find(el => el.textContent && el.textContent.trim() === 'Gemini Models');
          claudeHeader = Array.from(document.querySelectorAll('*')).find(el => el.textContent && el.textContent.trim() === 'Claude and GPT models');
          if (geminiHeader && claudeHeader) break;
        }
        
        function extractFromHeader(headerText) {
          const header = Array.from(document.querySelectorAll('*')).find(el => el.textContent && el.textContent.trim() === headerText);
          if (!header) return null;
          
          let container = header.parentElement;
          while (container) {
            const tc = container.textContent.toLowerCase();
            if (tc.includes('weekly limit') && (tc.includes('five hour limit') || tc.includes('5-hour limit') || tc.includes('5 hour limit'))) {
              break;
            }
            container = container.parentElement;
          }
          if (!container) return null;
          
          const leafTexts = [];
          const elts = Array.from(container.querySelectorAll('*'));
          for (const el of elts) {
            if (el.tagName === 'STYLE' || el.tagName === 'SCRIPT') continue;
            if (el.children.length === 0 && el.textContent) {
              const t = el.textContent.trim();
              if (t) leafTexts.push(t);
            }
          }
          
          let weekly = null;
          let fiveHour = null;
          let weeklyRefresh = "Fully charged";
          let fiveHourRefresh = "Fully charged";
          
          const weeklyIdx = leafTexts.findIndex(t => t.toLowerCase().includes('weekly limit'));
          if (weeklyIdx !== -1) {
            for (let i = weeklyIdx + 1; i < weeklyIdx + 6; i++) {
              if (i < leafTexts.length) {
                const text = leafTexts[i];
                const lt = text.toLowerCase();
                if (lt.includes('refresh in ') || lt.includes('refreshes in ')) {
                  const idx = lt.includes('refresh in ') ? lt.indexOf('refresh in ') + 11 : lt.indexOf('refreshes in ') + 13;
                  weeklyRefresh = text.substring(idx).split(/ if on /i)[0].replace('.', '').trim();
                }
                if (lt.includes('hit your weekly limit')) {
                  weekly = "0%";
                  break;
                }
                if (text.endsWith('%')) {
                  weekly = text;
                  break;
                }
              }
            }
          }
          
          const fiveHourIdx = leafTexts.findIndex(t => t.toLowerCase().includes('five hour limit') || t.toLowerCase().includes('5-hour limit') || t.toLowerCase().includes('5 hour limit'));
          if (fiveHourIdx !== -1) {
            for (let i = fiveHourIdx + 1; i < fiveHourIdx + 6; i++) {
              if (i < leafTexts.length) {
                const text = leafTexts[i];
                const lt = text.toLowerCase();
                if (lt.includes('refresh in ') || lt.includes('refreshes in ')) {
                  const idx = lt.includes('refresh in ') ? lt.indexOf('refresh in ') + 11 : lt.indexOf('refreshes in ') + 13;
                  fiveHourRefresh = text.substring(idx).split(/ if on /i)[0].replace('.', '').trim();
                }
                if (lt.includes('hit your 5-hour limit') || lt.includes('hit your 5 hour limit') || lt.includes('hit your five hour limit')) {
                  fiveHour = "0%";
                  break;
                }
                if (text.endsWith('%')) {
                  fiveHour = text;
                  break;
                }
              }
            }
          }
          
          return { weekly, fiveHour, weeklyRefresh, fiveHourRefresh };
        }
        
        const gemini = extractFromHeader('Gemini Models');
        const claude = extractFromHeader('Claude and GPT models');
        
        return { gemini, claude };
      } catch (err) {
        return { error: err.toString() };
      } finally {
        if (!wasOpen) {
          const closeBtn = document.querySelector('[aria-label="Close"]') || 
                           document.querySelector('button.close') || 
                           Array.from(document.querySelectorAll('button')).find(b => b.textContent.trim() === '✕' || b.textContent.trim() === 'X');
          if (closeBtn) {
            closeBtn.click();
            for (let i = 0; i < 20; i++) {
              const modal = document.querySelector('[role="dialog"]') || 
                            document.querySelector('[data-testid="settings-nav-item-Models"]') ||
                            document.querySelector('div.fixed.inset-0');
              if (!modal) break;
              await new Promise(r => setTimeout(r, 50));
            }
          }
          if (style) {
            style.remove();
          }
        }
      }
    })()
    """
    
    res = evaluate_js_async(ws_url, js_code)
    log_message(f"Raw scraper output: {res}")
    if not res or 'error' in res or not res.get('gemini') or not res.get('claude'):
        result_dict = {
            "text": "Syncing...",
            "background_color": "0, 0, 0, 0",
            "font_color": "161, 161, 170, 255",
            "font_size": 14,
            "icon_path": "",
            "BTTWidgetWidth": 120
        }
        print(json.dumps(result_dict))
        log_message(f"Syncing. Res was: {res}")
        return
        
    g = res['gemini']
    c = res['claude']
    
    g_w_pct = g.get('weekly') or "100%"
    g_w_ref = format_refresh(g.get('weeklyRefresh'))
    
    g_5_pct = g.get('fiveHour') or "100%"
    g_5_ref = format_refresh(g.get('fiveHourRefresh'))
    
    g_5_ref_raw = g.get('fiveHourRefresh') or ""
    if g_w_pct == "0%" or "does not apply" in g_5_ref_raw.lower() or "does not currently apply" in g_5_ref_raw.lower():
        g_5_pct = "0%"
        g_5_ref = ""
        
    c_w_pct = c.get('weekly') or "100%"
    c_w_ref = format_refresh(c.get('weeklyRefresh'))
    
    c_5_pct = c.get('fiveHour') or "100%"
    c_5_ref = format_refresh(c.get('fiveHourRefresh'))
    
    c_5_ref_raw = c.get('fiveHourRefresh') or ""
    if c_w_pct == "0%" or "does not apply" in c_5_ref_raw.lower() or "does not currently apply" in c_5_ref_raw.lower():
        c_5_pct = "0%"
        c_5_ref = ""

    # Gemini string
    g_parts = [f"G: {g_w_pct}"]
    if g_w_ref:
        g_parts.append(g_w_ref)
    g_parts.append(f"· {g_5_pct}")
    if g_5_ref:
        g_parts.append(g_5_ref)
    g_str = " ".join(g_parts)

    # Claude string
    c_parts = [f"C: {c_w_pct}"]
    if c_w_ref:
        c_parts.append(c_w_ref)
    c_parts.append(f"· {c_5_pct}")
    if c_5_ref:
        c_parts.append(c_5_ref)
    c_str = " ".join(c_parts)

    text_str = f"{g_str}  |  {c_str}"
    
    result_dict = {
        "text": text_str,
        "background_color": "0, 0, 0, 0",  # Transparent
        "font_color": "244, 244, 245, 255", # Zinc-100
        "font_size": 16
    }
    
    print(json.dumps(result_dict))
    log_message(f"Success: {text_str}")

if __name__ == "__main__":
    main()
