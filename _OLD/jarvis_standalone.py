"""
jarvis_standalone.py - JARVIS STANDALONE
=========================================
Version hoÃ n toÃ n Ä‘á»™c láº­p, KHÃ”NG cáº§n main.py
Chá»‰ cáº§n: voice_module.py, windows_control.py (optional)
"""

import sys
import logging
import argparse

# ==================== ENCODING FIX (Windows UTF-8) ====================
import os
if sys.platform == "win32":
    # Force UTF-8 for Windows Terminal
    os.system("chcp 65001 > nul 2>&1")
    
    # Reconfigure streams
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
            sys.stderr.reconfigure(encoding='utf-8')
            if hasattr(sys.stdin, 'reconfigure'):
                sys.stdin.reconfigure(encoding='utf-8')
        except:
            pass
    
    # Set environment
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    os.environ['PYTHONUTF8'] = '1'

from typing import Optional

# Fix encoding
if sys.platform == "win32":
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')

# Config
CONFIG = {
    "chat_model": "qwen2.5:7b",
    "max_history": 10,
    "log_file": "jarvis.log",
}

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(CONFIG["log_file"], encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

print("ðŸ”§ Loading modules...")

# Import modules (optional)
VOICE_AVAILABLE = False
WINDOWS_AVAILABLE = False

try:
    from voice_module import speech_to_text_vad, speak
    VOICE_AVAILABLE = True
    print("âœ… Voice")
except:
    print("âš ï¸  Voice not available")

try:
    from windows_control import open_app, focus_window, close_window, type_text, press_hotkey
    WINDOWS_AVAILABLE = True
    print("âœ… Windows")
except:
    print("âš ï¸  Windows not available")

try:
    import ollama
    CHAT_AVAILABLE = True
    print("âœ… Chat")
except:
    CHAT_AVAILABLE = False
    print("âŒ Chat not available - Install: pip install ollama")
    sys.exit(1)

print()

# Conversation History
class ConversationHistory:
    def __init__(self, max_history=10):
        self.max_history = max_history
        self.messages = []
    
    def add_user_message(self, content):
        self.messages.append({"role": "user", "content": content})
        self._trim()
    
    def add_assistant_message(self, content):
        self.messages.append({"role": "assistant", "content": content})
        self._trim()
    
    def get_messages(self):
        return self.messages.copy()
    
    def clear(self):
        self.messages = []
    
    def _trim(self):
        if len(self.messages) > self.max_history:
            self.messages = self.messages[-self.max_history:]

# Exit command check
def is_exit_command(text):
    """Check if input is exit command"""
    import unicodedata
    normalized = unicodedata.normalize('NFC', text).lower().strip()
    
    exit_commands = ["exit", "quit", "thoÃ¡t", "thoat", "q", "bye"]
    
    for cmd in exit_commands:
        if normalized == cmd or cmd in normalized:
            return True
    return False

# JARVIS Main Class
class JarvisStandalone:
    def __init__(self, mode="text"):
        self.mode = mode
        self.history = ConversationHistory(CONFIG["max_history"])
        self.running = True
        logger.info(f"Initialized - Mode: {mode}")
    
    def get_input(self):
        """Get input from user"""
        
        # TEXT MODE
        if self.mode == "text":
            try:
                return input("\nBáº¡n: ").strip()
            except:
                return None
        
        # VOICE MODE
        elif self.mode == "voice":
            if not VOICE_AVAILABLE:
                print("âŒ Voice khÃ´ng kháº£ dá»¥ng")
                return None
            
            try:
                print("ðŸŽ™ï¸  Äang nghe...")
                text = speech_to_text_vad()
                if text:
                    print(f"ðŸ—£ï¸  Báº¡n: {text}")
                return text
            except Exception as e:
                logger.error(f"Voice error: {e}")
                return None
        
        # HYBRID MODE
        else:
            if VOICE_AVAILABLE:
                try:
                    print("ðŸŽ™ï¸  Nghe... (Ctrl+C Ä‘á»ƒ gÃµ)")
                    text = speech_to_text_vad()
                    if text:
                        print(f"ðŸ—£ï¸  Báº¡n: {text}")
                        return text
                except KeyboardInterrupt:
                    print()
                except:
                    pass
            
            try:
                return input("\nBáº¡n: ").strip()
            except:
                return None
    
    def send_output(self, text):
        """Send output to user"""
        print(f"Jarvis: {text}")
        
        # TEXT MODE - khÃ´ng nÃ³i
        if self.mode == "text":
            return
        
        # VOICE/HYBRID - nÃ³i
        if VOICE_AVAILABLE and self.mode in ["voice", "hybrid"]:
            try:
                speak(text)
            except:
                pass
    
    def chat(self, user_input):
        """Chat with LLM"""
        
        # Add to history
        self.history.add_user_message(user_input)
        
        # Prepare messages
        messages = [
            {"role": "system", "content": "Báº¡n lÃ  JARVIS - trá»£ lÃ½ AI thÃ´ng minh. Tráº£ lá»i ngáº¯n gá»n, tá»± nhiÃªn."}
        ]
        messages.extend(self.history.get_messages())
        
        # Call LLM
        try:
            response = ollama.chat(
                model=CONFIG["chat_model"],
                messages=messages
            )
            
            reply = response["message"]["content"]
            
            # Add to history
            self.history.add_assistant_message(reply)
            
            return reply
            
        except Exception as e:
            logger.exception("Chat error")
            return f"âŒ Lá»—i: {e}"
    
    def handle_windows_command(self, user_input):
        """Handle Windows control commands"""
        
        if not WINDOWS_AVAILABLE:
            return "âŒ Windows control khÃ´ng kháº£ dá»¥ng"
        
        text_lower = user_input.lower()
        
        try:
            # Open app
            if "má»Ÿ" in text_lower or "open" in text_lower:
                if "notepad" in text_lower:
                    open_app("notepad")
                    return "âœ… ÄÃ£ má»Ÿ Notepad"
                elif "calculator" in text_lower or "calc" in text_lower:
                    open_app("calculator")
                    return "âœ… ÄÃ£ má»Ÿ Calculator"
                elif "chrome" in text_lower:
                    open_app("chrome")
                    return "âœ… ÄÃ£ má»Ÿ Chrome"
            
            # Type text
            elif "gÃµ" in text_lower or "type" in text_lower:
                # Extract text to type (simple parsing)
                if '"' in user_input:
                    parts = user_input.split('"')
                    if len(parts) >= 2:
                        text_to_type = parts[1]
                        type_text(text_to_type, app_name="notepad")
                        return f"âœ… ÄÃ£ gÃµ: {text_to_type}"
            
            # Hotkey
            elif "nháº¥n" in text_lower or "press" in text_lower:
                if "enter" in text_lower:
                    press_hotkey("enter")
                    return "âœ… ÄÃ£ nháº¥n Enter"
                elif "ctrl" in text_lower and "c" in text_lower:
                    press_hotkey("ctrl", "c")
                    return "âœ… ÄÃ£ nháº¥n Ctrl+C"
            
            # Close window
            elif "Ä‘Ã³ng" in text_lower or "close" in text_lower:
                if "notepad" in text_lower:
                    close_window("notepad")
                    return "âœ… ÄÃ£ Ä‘Ã³ng Notepad"
            
            return None  # KhÃ´ng match command nÃ o
            
        except Exception as e:
            logger.exception("Windows command error")
            return f"âŒ Lá»—i: {e}"
    
    def run(self):
        """Main loop"""
        
        print("="*60)
        print("ðŸ¤– JARVIS STANDALONE")
        print("="*60)
        print(f"  Mode: {self.mode.upper()}")
        print(f"  Voice: {'âœ…' if VOICE_AVAILABLE else 'âŒ'}")
        print(f"  Windows: {'âœ…' if WINDOWS_AVAILABLE else 'âŒ'}")
        print("="*60)
        print("\nðŸ’¡ Commands:")
        print("  â€¢ exit, quit, thoÃ¡t, q - ThoÃ¡t")
        print("  â€¢ clear - XÃ³a lá»‹ch sá»­")
        print("  â€¢ history - Xem lá»‹ch sá»­")
        print("="*60)
        print()
        
        self.send_output("Xin chÃ o! TÃ´i lÃ  Jarvis. TÃ´i cÃ³ thá»ƒ giÃºp gÃ¬ cho báº¡n?")
        
        while self.running:
            try:
                user_input = self.get_input()
                
                if not user_input:
                    continue
                
                # Exit command
                if is_exit_command(user_input):
                    logger.info("Exiting...")
                    self.send_output("Táº¡m biá»‡t!")
                    self.running = False
                    break
                
                # Clear history
                elif user_input.lower() == "clear":
                    self.history.clear()
                    print("âœ… ÄÃ£ xÃ³a lá»‹ch sá»­")
                    continue
                
                # Show history
                elif user_input.lower() == "history":
                    msgs = self.history.get_messages()
                    print(f"\nðŸ“œ Lá»‹ch sá»­ ({len(msgs)} messages):")
                    for i, m in enumerate(msgs, 1):
                        role = "Báº¡n" if m["role"] == "user" else "Jarvis"
                        content = m["content"][:80]
                        if len(m["content"]) > 80:
                            content += "..."
                        print(f"  {i}. {role}: {content}")
                    continue
                
                # Try Windows control first
                win_result = self.handle_windows_command(user_input)
                if win_result:
                    self.send_output(win_result)
                    continue
                
                # Otherwise, chat
                response = self.chat(user_input)
                self.send_output(response)
                
            except KeyboardInterrupt:
                print("\nâš ï¸  Ctrl+C")
                self.send_output("Táº¡m biá»‡t!")
                break
            
            except Exception as e:
                logger.exception("Main loop error")
                print(f"âŒ Lá»—i: {e}")
        
        logger.info("Program ended")
        print("\nâœ… ÄÃ£ thoÃ¡t chÆ°Æ¡ng trÃ¬nh")

# Main
def main():
    parser = argparse.ArgumentParser(description="JARVIS Standalone")
    parser.add_argument("--mode", choices=["text", "voice", "hybrid"], 
                       default="text", help="Input/output mode")
    args = parser.parse_args()
    
    try:
        jarvis = JarvisStandalone(mode=args.mode)
        jarvis.run()
    except Exception as e:
        logger.exception("Fatal error")
        print(f"âŒ Fatal: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()