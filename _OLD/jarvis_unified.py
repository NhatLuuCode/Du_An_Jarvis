"""
jarvis_final.py - FIX ENCODING ISSUE
=====================================
Fix: Hỗ trợ nhiều cách thoát, xử lý encoding tiếng Việt
"""

import sys
import io
import logging
import argparse
from typing import Optional, Dict, List

# Fix encoding cho Windows console
if sys.platform == "win32":
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')

# Config
CONFIG = {
    "chat_model": "qwen2.5:7b",
    "max_history": 10,
    "enable_streaming": True,
    "log_file": "jarvis.log",
    "log_level": "INFO",
}

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(CONFIG["log_file"], encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Import modules
print("🔧 Loading modules...")

RAG_AVAILABLE = False
VOICE_AVAILABLE = False
WINDOWS_AVAILABLE = False
EXECUTOR_AVAILABLE = False

try:
    from _OLD.main import two_stage_search
    RAG_AVAILABLE = True
    print("✅ RAG")
except:
    print("⚠️  RAG not available")

try:
    from voice_module import speech_to_text_vad, speak
    VOICE_AVAILABLE = True
    print("✅ Voice")
except:
    print("⚠️  Voice not available")

try:
    from _OLD.windows_control import open_app, focus_window, close_window, type_text, press_hotkey, move_mouse, click, scroll, screenshot
    WINDOWS_AVAILABLE = True
    print("✅ Windows")
except:
    print("⚠️  Windows not available")

try:
    from _OLD.llm_executor import execute_llm_json, create_command_json, format_result
    EXECUTOR_AVAILABLE = True
    print("✅ Executor")
except:
    print("⚠️  Executor not available")

try:
    import ollama, json, re
    CHAT_AVAILABLE = True
    print("✅ Chat")
except:
    CHAT_AVAILABLE = False
    print("❌ Chat not available")

print()

# System prompt
SYSTEM_PROMPT = """Bạn là JARVIS.

Khi tìm kiếm info:
```json
{"type": "rag_query", "query": "câu hỏi"}
```

Khi điều khiển máy:
```json
{"type": "computer_control", "action": {"function": "open_app", "args": {"app_name": "notepad"}}}
```

Chat thường: trả lời tự nhiên.
"""

# History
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

# Extract JSON
def extract_json(response):
    import re
    match = re.search(r'```json\s*(\{.*?\})\s*```', response, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except:
            pass
    match = re.search(r'\{.*?\}', response, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except:
            pass
    return None

# Normalize Vietnamese text
def normalize_vietnamese(text):
    """Chuẩn hóa text tiếng Việt để so sánh"""
    import unicodedata
    # Normalize to NFC (composed form)
    normalized = unicodedata.normalize('NFC', text)
    return normalized.lower().strip()

# Check exit command
def is_exit_command(text):
    """
    Check nếu là lệnh thoát
    Hỗ trợ nhiều biến thể encoding
    """
    normalized = normalize_vietnamese(text)
    
    # Danh sách các cách thoát
    exit_commands = [
        # Tiếng Anh
        "exit",
        "quit",
        "bye",
        "q",
        
        # Tiếng Việt (các biến thể encoding)
        "thoat",  # Không dấu
        "thoát",  # UTF-8
        normalize_vietnamese("thoát"),  # Normalized
        
        # Thêm các biến thể khác
        "tạm biệt",
        "tam biet",
    ]
    
    # Check exact match
    for cmd in exit_commands:
        if normalized == normalize_vietnamese(cmd):
            logger.info(f"Exit command detected: '{text}' matched '{cmd}'")
            return True
    
    # Check contains (cho phép "thoát đi", "exit now", etc.)
    simple_exits = ["exit", "quit", "thoat"]
    for cmd in simple_exits:
        if cmd in normalized:
            logger.info(f"Exit command detected: '{text}' contains '{cmd}'")
            return True
    
    return False

# JARVIS
class JarvisUnified:
    def __init__(self, mode="text"):
        self.mode = mode
        self.history = ConversationHistory(CONFIG["max_history"])
        self.running = True
        logger.info(f"Mode: {mode}")
    
    def get_input(self):
        """Get input with encoding fix"""
        
        if self.mode == "text":
            try:
                user_input = input("\nBạn: ").strip()
                # Log để debug
                logger.debug(f"Input: '{user_input}' (len={len(user_input)})")
                return user_input
            except Exception as e:
                logger.error(f"Input error: {e}")
                return None
        
        elif self.mode == "voice":
            if not VOICE_AVAILABLE:
                print("❌ Voice không khả dụng")
                return None
            
            try:
                print("🎙️  Đang nghe...")
                text = speech_to_text_vad()
                if text:
                    print(f"🗣️  Bạn: {text}")
                return text
            except Exception as e:
                logger.error(f"Voice error: {e}")
                return None
        
        else:  # hybrid
            if VOICE_AVAILABLE:
                try:
                    print("🎙️  Nghe... (Ctrl+C để gõ)")
                    text = speech_to_text_vad()
                    if text:
                        print(f"🗣️  Bạn: {text}")
                        return text
                except KeyboardInterrupt:
                    print()
                except:
                    pass
            
            try:
                return input("\nBạn: ").strip()
            except:
                return None
    
    def send_output(self, text):
        """Send output"""
        print(f"Jarvis: {text}")
        
        if self.mode == "text":
            return  # Không nói
        
        elif self.mode == "voice":
            if VOICE_AVAILABLE:
                try:
                    speak(text)
                except Exception as e:
                    print(f"   (TTS error: {e})")
        
        else:  # hybrid
            if VOICE_AVAILABLE:
                try:
                    speak(text)
                except:
                    pass
    
    def process_input(self, user_input):
        self.history.add_user_message(user_input)
        
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(self.history.get_messages())
        
        try:
            response = ollama.chat(
                model=CONFIG["chat_model"],
                messages=messages
            )
            reply = response["message"]["content"]
            
            return self._handle_response(reply)
        except Exception as e:
            return f"❌ Lỗi: {e}"
    
    def _handle_response(self, response):
        self.history.add_assistant_message(response)
        
        json_data = extract_json(response)
        
        if not json_data:
            return response
        
        resp_type = json_data.get("type")
        
        if resp_type == "rag_query":
            if not RAG_AVAILABLE:
                return "❌ RAG không khả dụng"
            query = json_data.get("query", "")
            try:
                answer, sources, stats = two_stage_search(query, verbose=False)
                result = f"\n📚 {answer}"
                if sources:
                    result += f"\n📖 Nguồn: {sources[0]['text'][:100]}..."
                result += f"\n⚡ ({stats['stage1_time'] + stats['stage2_time']:.2f}s)"
                return result
            except Exception as e:
                return f"❌ RAG error: {e}"
        
        elif resp_type == "computer_control":
            if not EXECUTOR_AVAILABLE:
                return "❌ Executor không khả dụng"
            action = json_data.get("action", {})
            function = action.get("function")
            args = action.get("args", {})
            try:
                cmd = create_command_json(function, **args)
                result = execute_llm_json(cmd)
                return format_result(result)
            except Exception as e:
                return f"❌ Error: {e}"
        
        return response
    
    def run(self):
        print("="*60)
        print("🤖 JARVIS (ENCODING FIXED)")
        print("="*60)
        print(f"  Mode: {self.mode.upper()}")
        print(f"  RAG: {'✅' if RAG_AVAILABLE else '❌'}")
        print(f"  Voice: {'✅' if VOICE_AVAILABLE else '❌'}")
        print(f"  Windows: {'✅' if WINDOWS_AVAILABLE else '❌'}")
        print("="*60)
        print("\n💡 Commands:")
        print("  • exit, quit, thoát, q - Thoát")
        print("  • clear - Xóa lịch sử")
        print("  • history - Xem lịch sử")
        print("="*60)
        print()
        
        self.send_output("Xin chào! Gõ 'exit' hoặc 'thoát' để thoát.")
        
        while self.running:
            try:
                user_input = self.get_input()
                
                if not user_input:
                    continue
                
                # FIX: Dùng hàm is_exit_command() thay vì check trực tiếp
                if is_exit_command(user_input):
                    logger.info("Exiting...")
                    self.send_output("Tạm biệt!")
                    self.running = False
                    break  # Thoát ngay
                
                elif user_input.lower() == "clear":
                    self.history.clear()
                    print("✅ Đã xóa lịch sử")
                    continue
                
                elif user_input.lower() == "history":
                    msgs = self.history.get_messages()
                    print(f"\n📜 Lịch sử ({len(msgs)} messages):")
                    for i, m in enumerate(msgs, 1):
                        role = "Bạn" if m["role"] == "user" else "Jarvis"
                        print(f"  {i}. {role}: {m['content'][:80]}...")
                    continue
                
                response = self.process_input(user_input)
                self.send_output(response)
                
            except KeyboardInterrupt:
                print("\n⚠️  Ctrl+C")
                self.send_output("Tạm biệt!")
                break
            except Exception as e:
                logger.exception("Error")
                print(f"❌ Lỗi: {e}")
        
        logger.info("Program ended")
        print("\n✅ Đã thoát chương trình")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["text", "voice", "hybrid"], 
                       default="text")
    args = parser.parse_args()
    
    try:
        jarvis = JarvisUnified(mode=args.mode)
        jarvis.run()
    except Exception as e:
        logger.exception("Fatal")
        print(f"❌ Fatal: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()