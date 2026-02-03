"""
windows_control_robust.py - ROBUST WINDOW FOCUSING
===================================================
Fix: FORCE FOCUS Notepad before typing!
- Auto detect window by app name
- Multiple retry mechanisms
- Visual feedback
"""

import pyautogui
import time
import logging
from typing import Optional, Dict

logger = logging.getLogger(__name__)

# Global settings
pyautogui.PAUSE = 0.1
pyautogui.FAILSAFE = True

# Track apps and their windows
APP_WINDOWS = {}  # {app_name: window_object}

def _get_window_by_app(app_name: str):
    """
    Get window object by app name
    
    Tries multiple patterns to find the window
    """
    try:
        import pygetwindow as gw
        
        # Common window title patterns
        patterns = {
            "notepad": ["Untitled", "Notepad", ".txt"],
            "calculator": ["Calculator", "Máy tính"],
            "chrome": ["Chrome", "Google Chrome"],
            "firefox": ["Mozilla Firefox", "Firefox"],
            "paint": ["Paint", "Untitled"],
        }
        
        app_lower = app_name.lower()
        search_patterns = patterns.get(app_lower, [app_lower])
        
        # Try each pattern
        for pattern in search_patterns:
            windows = gw.getWindowsWithTitle(pattern)
            if windows:
                logger.info(f"Found window: {windows[0].title}")
                return windows[0]
        
        # Fallback: get all windows and filter
        all_windows = gw.getAllWindows()
        for window in all_windows:
            if any(p.lower() in window.title.lower() for p in search_patterns):
                logger.info(f"Found window (fallback): {window.title}")
                return window
        
        logger.warning(f"No window found for: {app_name}")
        return None
        
    except Exception as e:
        logger.error(f"Error getting window: {e}")
        return None


def _force_focus_window(window, max_retries=3):
    """
    Force focus on window with retries
    
    Returns True if successful
    """
    if not window:
        return False
    
    for attempt in range(max_retries):
        try:
            # Method 1: Activate
            window.activate()
            time.sleep(0.3)
            
            # Method 2: Restore if minimized
            if window.isMinimized:
                window.restore()
                time.sleep(0.3)
            
            # Method 3: Move to top
            window.moveTo(window.left, window.top)
            time.sleep(0.2)
            
            # Verify focus
            try:
                import pygetwindow as gw
                active = gw.getActiveWindow()
                if active and active.title == window.title:
                    logger.info(f"✅ Focused: {window.title}")
                    return True
            except:
                pass
            
            logger.warning(f"Retry {attempt+1}/{max_retries}...")
            time.sleep(0.5)
            
        except Exception as e:
            logger.error(f"Focus attempt {attempt+1} failed: {e}")
            time.sleep(0.5)
    
    return False


def open_app(app_name: str) -> Dict:
    """
    Open application and store window reference
    
    Args:
        app_name: Name of app (notepad, calculator, chrome, etc.)
    
    Returns:
        dict: {"success": bool, "message": str, "pid": int}
    """
    import subprocess
    
    app_map = {
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "calc": "calc.exe",
        "chrome": "chrome.exe",
        "firefox": "firefox.exe",
        "edge": "msedge.exe",
        "paint": "mspaint.exe",
        "cmd": "cmd.exe",
        "powershell": "powershell.exe",
        "explorer": "explorer.exe",
    }
    
    app_name_lower = app_name.lower()
    
    if app_name_lower not in app_map:
        return {
            "success": False,
            "message": f"❌ Unknown app: {app_name}",
            "pid": None
        }
    
    try:
        exe = app_map[app_name_lower]
        
        # Launch app
        process = subprocess.Popen(exe)
        logger.info(f"Launched {exe} (PID: {process.pid})")
        
        # Wait for window to appear
        time.sleep(1.5)
        
        # Get window
        window = _get_window_by_app(app_name_lower)
        
        if window:
            # Force focus
            if _force_focus_window(window):
                # Store window reference
                APP_WINDOWS[app_name_lower] = window
                
                return {
                    "success": True,
                    "message": f"✅ Opened and focused: {window.title}",
                    "pid": process.pid
                }
        
        # Fallback: app opened but couldn't focus
        return {
            "success": True,
            "message": f"⚠️  Opened {app_name} but couldn't focus window",
            "pid": process.pid
        }
        
    except Exception as e:
        logger.exception(f"Error opening {app_name}")
        return {
            "success": False,
            "message": f"❌ Error: {str(e)}",
            "pid": None
        }


def type_text(text: str, app_name: Optional[str] = None) -> Dict:
    """
    Type text into window
    
    ROBUST: Force focus window before typing!
    
    Args:
        text: Text to type
        app_name: (Optional) Specific app to type into
    
    Returns:
        dict: {"success": bool, "message": str, "length": int}
    """
    try:
        # Try to focus target window
        focused = False
        
        # Method 1: Use specified app
        if app_name:
            window = _get_window_by_app(app_name.lower())
            if window:
                focused = _force_focus_window(window)
        
        # Method 2: Use last opened window
        if not focused and APP_WINDOWS:
            # Try last opened app
            last_app = list(APP_WINDOWS.keys())[-1]
            window = APP_WINDOWS[last_app]
            
            # Check if window still exists
            try:
                if window.exists():
                    focused = _force_focus_window(window)
                else:
                    del APP_WINDOWS[last_app]
            except:
                pass
        
        # Method 3: Try to find any Notepad/text editor
        if not focused:
            for app in ["notepad", "code", "sublime", "atom"]:
                window = _get_window_by_app(app)
                if window:
                    focused = _force_focus_window(window)
                    if focused:
                        break
        
        # Warn if not focused
        if not focused:
            logger.warning("⚠️  Could not focus any window, typing anyway...")
            logger.warning("   Text may go to wrong window!")
        
        # Type the text
        pyautogui.write(text, interval=0.05)
        
        logger.info(f"✅ Typed: {text[:50]}{'...' if len(text) > 50 else ''}")
        
        return {
            "success": True,
            "message": f"✅ Typed {len(text)} chars" + ("" if focused else " (⚠️  window not focused)"),
            "length": len(text),
            "focused": focused
        }
        
    except Exception as e:
        logger.exception("❌ Error typing")
        return {
            "success": False,
            "message": f"❌ Error: {str(e)}",
            "length": 0,
            "focused": False
        }


def press_hotkey(*keys, app_name: Optional[str] = None) -> Dict:
    """
    Press hotkey combination
    
    ROBUST: Force focus window before hotkey!
    
    Args:
        *keys: Keys to press (e.g., 'ctrl', 'c')
        app_name: (Optional) Specific app to press in
    
    Returns:
        dict: {"success": bool, "message": str}
    """
    try:
        # Try to focus target window
        focused = False
        
        if app_name:
            window = _get_window_by_app(app_name.lower())
            if window:
                focused = _force_focus_window(window)
        
        if not focused and APP_WINDOWS:
            last_app = list(APP_WINDOWS.keys())[-1]
            window = APP_WINDOWS[last_app]
            try:
                if window.exists():
                    focused = _force_focus_window(window)
            except:
                pass
        
        if not focused:
            logger.warning("⚠️  Could not focus any window, pressing hotkey anyway...")
        
        # Press hotkey
        pyautogui.hotkey(*keys)
        
        combo = "+".join(keys)
        logger.info(f"✅ Pressed: {combo}")
        
        return {
            "success": True,
            "message": f"✅ Pressed: {combo}" + ("" if focused else " (⚠️  window not focused)"),
            "focused": focused
        }
        
    except Exception as e:
        logger.exception("❌ Error pressing hotkey")
        return {
            "success": False,
            "message": f"❌ Error: {str(e)}",
            "focused": False
        }


def focus_window(query: str) -> Dict:
    """
    Focus on window by title or app name
    
    Args:
        query: Window title or app name to search for
    
    Returns:
        dict: {"success": bool, "message": str}
    """
    try:
        # Try as app name first
        window = _get_window_by_app(query)
        
        # Try as window title
        if not window:
            import pygetwindow as gw
            windows = gw.getWindowsWithTitle(query)
            if windows:
                window = windows[0]
        
        if not window:
            return {
                "success": False,
                "message": f"❌ Window not found: {query}"
            }
        
        # Force focus
        if _force_focus_window(window):
            return {
                "success": True,
                "message": f"✅ Focused: {window.title}"
            }
        else:
            return {
                "success": False,
                "message": f"❌ Could not focus: {window.title}"
            }
        
    except Exception as e:
        logger.exception("❌ Error focusing window")
        return {
            "success": False,
            "message": f"❌ Error: {str(e)}"
        }


def close_window(query: str) -> Dict:
    """
    Close window by title or app name
    
    Args:
        query: Window title or app name
    
    Returns:
        dict: {"success": bool, "message": str}
    """
    try:
        # Try as app name first
        window = _get_window_by_app(query)
        
        # Try as window title
        if not window:
            import pygetwindow as gw
            windows = gw.getWindowsWithTitle(query)
            if windows:
                window = windows[0]
        
        if not window:
            return {
                "success": False,
                "message": f"❌ Window not found: {query}"
            }
        
        title = window.title
        window.close()
        
        # Remove from tracking
        for app_name, win in list(APP_WINDOWS.items()):
            if win == window:
                del APP_WINDOWS[app_name]
        
        logger.info(f"✅ Closed: {title}")
        
        return {
            "success": True,
            "message": f"✅ Closed: {title}"
        }
        
    except Exception as e:
        logger.exception("❌ Error closing window")
        return {
            "success": False,
            "message": f"❌ Error: {str(e)}"
        }


# Other functions (unchanged)
def move_mouse(x, y):
    """Move mouse to position"""
    try:
        pyautogui.moveTo(x, y, duration=0.2)
        return {"success": True, "message": f"✅ Moved to ({x}, {y})"}
    except Exception as e:
        return {"success": False, "message": f"❌ Error: {str(e)}"}


def click(button='left', clicks=1):
    """Click mouse"""
    try:
        pyautogui.click(button=button, clicks=clicks)
        return {"success": True, "message": f"✅ Clicked {button} {clicks}x"}
    except Exception as e:
        return {"success": False, "message": f"❌ Error: {str(e)}"}


def scroll(clicks):
    """Scroll mouse wheel"""
    try:
        pyautogui.scroll(clicks)
        direction = "up" if clicks > 0 else "down"
        return {"success": True, "message": f"✅ Scrolled {direction} {abs(clicks)} clicks"}
    except Exception as e:
        return {"success": False, "message": f"❌ Error: {str(e)}"}


# Test
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s"
    )
    
    print("=" * 70)
    print("🤖 WINDOWS CONTROL - ROBUST FOCUSING")
    print("=" * 70)
    
    # Test 1: Open Notepad
    print("\n📝 Test 1: Open Notepad")
    result = open_app("notepad")
    print(f"   {result['message']}")
    
    time.sleep(2)
    
    # Test 2: Type text (should focus Notepad!)
    print("\n⌨️  Test 2: Type text")
    result = type_text("Hello from robust control!")
    print(f"   {result['message']}")
    
    time.sleep(1)
    
    # Test 3: Press Enter
    print("\n↩️  Test 3: Press Enter")
    result = press_hotkey("enter")
    print(f"   {result['message']}")
    
    time.sleep(1)
    
    # Test 4: Type more (explicitly specify notepad)
    print("\n⌨️  Test 4: Type into Notepad explicitly")
    result = type_text("This text goes to Notepad!", app_name="notepad")
    print(f"   {result['message']}")
    
    time.sleep(2)
    
    # Test 5: Close Notepad
    print("\n❌ Test 5: Close Notepad")
    result = close_window("notepad")
    print(f"   {result['message']}")
    
    print("\n" + "=" * 70)
    print("✅ TEST COMPLETED!")