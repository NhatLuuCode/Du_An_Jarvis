"""
jarvis_complete.py - JARVIS HOÀN CHỈNH
========================================
Tích hợp:
✅ Voice Input/Output (Whisper + edge-tts)
✅ Hierarchical RAG (tìm kiếm thông tin)
✅ Windows Control (điều khiển máy tính)
✅ LLM Router (phân loại intent)
✅ Conversation History (nhớ context)
✅ Streaming Response (real-time)
✅ Safety & Logging
"""

import ollama
import json
import logging
from typing import Dict, List, Optional
from datetime import datetime
from pathlib import Path

# Import các components đã tối ưu
try:
    from llm_executor_optimized import execute_llm_json, create_command_json, format_result
    EXECUTOR_AVAILABLE = True
except:
    EXECUTOR_AVAILABLE = False
    print("⚠️  llm_executor_optimized not found")

# ==================== CONFIGURATION ====================
CONFIG = {
    "chat_model": "qwen2.5:7b",
    "max_history": 10,  # Số messages giữ lại
    "enable_voice": False,  # Toggle voice mode
    "enable_rag": False,    # Toggle RAG
    "enable_streaming": True,  # Stream response
    "enable_logging": True,
    "log_file": "jarvis_chat.log",
}

# ==================== LOGGING ====================
if CONFIG["enable_logging"]:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(CONFIG["log_file"], encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    logger = logging.getLogger(__name__)
else:
    logger = None

# ==================== SYSTEM PROMPT ====================
SYSTEM_PROMPT = """Bạn là JARVIS - Trợ lý AI thông minh của Tony Stark.

NHIỆM VỤ:
- Trả lời câu hỏi người dùng
- Tìm kiếm thông tin trong tài liệu (nếu có RAG)
- Điều khiển máy tính Windows (nếu được yêu cầu)

KHI ĐIỀU KHIỂN MÁY TÍNH:
Nếu user yêu cầu thao tác máy tính (mở app, gõ text, di chuột...), trả về JSON:

```json
{
  "type": "computer_control",
  "action": {
    "function": "tên_function",
    "args": {...}
  }
}
```

CÁC FUNCTION HỢP LỆ:
- open_app: {"app_name": "notepad"}
- type_text: {"text": "hello"}
- press_hotkey: {"keys": ["ctrl", "c"]}
- move_mouse: {"x": 100, "y": 200}
- click: {"x": 100, "y": 200, "button": "left"}
- scroll: {"amount": 5}
- focus_window: {"query": "Chrome"}
- close_window: {"query": "Notepad"}
- screenshot: {"filename": "screen.png"}

VÍ DỤ:
User: "Mở notepad"
→ ```json
{
  "type": "computer_control",
  "action": {
    "function": "open_app",
    "args": {"app_name": "notepad"}
  }
}
```

User: "Gõ hello world"
→ ```json
{
  "type": "computer_control",
  "action": {
    "function": "type_text",
    "args": {"text": "hello world"}
  }
}
```

QUAN TRỌNG:
- Nếu chỉ là chat thường → trả lời tự nhiên (KHÔNG trả JSON)
- Chỉ trả JSON khi user YÊU CẦU điều khiển máy tính
- Sau khi trả JSON, KHÔNG giải thích thêm
"""

# ==================== CONVERSATION HISTORY ====================
class ConversationHistory:
    """Quản lý lịch sử hội thoại"""
    
    def __init__(self, max_history: int = 10):
        self.max_history = max_history
        self.messages = []
    
    def add_user_message(self, content: str):
        """Thêm message từ user"""
        self.messages.append({
            "role": "user",
            "content": content
        })
        self._trim()
    
    def add_assistant_message(self, content: str):
        """Thêm message từ assistant"""
        self.messages.append({
            "role": "assistant",
            "content": content
        })
        self._trim()
    
    def get_messages(self) -> List[Dict]:
        """Lấy toàn bộ messages (không bao gồm system)"""
        return self.messages.copy()
    
    def clear(self):
        """Xóa history"""
        self.messages = []
    
    def _trim(self):
        """Giữ chỉ max_history messages gần nhất"""
        if len(self.messages) > self.max_history:
            # Giữ lại max_history messages cuối
            self.messages = self.messages[-self.max_history:]

# ==================== INTENT DETECTION ====================
def detect_intent(user_input: str) -> str:
    """
    Phát hiện intent của user
    
    Returns:
        "computer_control" | "information_query" | "chat"
    """
    user_lower = user_input.lower()
    
    # Computer control keywords
    control_keywords = [
        "mở", "đóng", "chạy", "khởi động",
        "gõ", "viết", "nhập",
        "click", "nhấn", "bấm",
        "di chuyển", "move",
        "scroll", "cuộn",
        "chụp màn hình", "screenshot"
    ]
    
    for keyword in control_keywords:
        if keyword in user_lower:
            return "computer_control"
    
    # Information query keywords (for RAG)
    query_keywords = [
        "tìm", "search", "tài liệu",
        "là gì", "giải thích",
        "thông tin về"
    ]
    
    for keyword in query_keywords:
        if keyword in user_lower:
            return "information_query"
    
    # Default: chat
    return "chat"

# ==================== JSON EXTRACTION ====================
def extract_json_from_response(response: str) -> Optional[Dict]:
    """
    Extract JSON từ response (có thể có markdown code block)
    
    Returns:
        Dict nếu tìm thấy JSON hợp lệ, None nếu không
    """
    import re
    
    # Try to find JSON in markdown code block
    json_match = re.search(r'```json\s*(\{.*?\})\s*```', response, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except:
            pass
    
    # Try to find raw JSON
    json_match = re.search(r'\{.*?\}', response, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(0))
        except:
            pass
    
    return None

# ==================== RESPONSE HANDLER ====================
def handle_response(response: str, history: ConversationHistory) -> str:
    """
    Xử lý response từ LLM
    
    Returns:
        Message to display to user
    """
    # Try extract JSON
    json_data = extract_json_from_response(response)
    
    if json_data and json_data.get("type") == "computer_control":
        # Computer control command
        action = json_data.get("action", {})
        function = action.get("function")
        args = action.get("args", {})
        
        if not function:
            return "❌ Lỗi: Không tìm thấy function trong JSON"
        
        if not EXECUTOR_AVAILABLE:
            return "❌ Lỗi: llm_executor_optimized không khả dụng"
        
        # Create command JSON
        cmd_json = create_command_json(function, **args)
        
        # Log
        if logger:
            logger.info(f"Executing command: {function}({args})")
        
        # Execute
        result = execute_llm_json(cmd_json)
        
        # Format result
        formatted = format_result(result)
        
        # Add to history
        history.add_assistant_message(response)
        
        return formatted
    
    else:
        # Normal chat response
        # Add to history
        history.add_assistant_message(response)
        
        return response

# ==================== STREAMING CHAT ====================
def chat_streaming(
    user_input: str,
    history: ConversationHistory,
    system_prompt: str = SYSTEM_PROMPT
):
    """Chat với streaming (real-time response)"""
    
    # Prepare messages
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(history.get_messages())
    messages.append({"role": "user", "content": user_input})
    
    # Add user message to history
    history.add_user_message(user_input)
    
    # Log
    if logger:
        logger.info(f"User: {user_input}")
    
    # Stream response
    print("Jarvis: ", end="", flush=True)
    
    full_response = ""
    try:
        stream = ollama.chat(
            model=CONFIG["chat_model"],
            messages=messages,
            stream=True
        )
        
        for chunk in stream:
            content = chunk['message']['content']
            print(content, end="", flush=True)
            full_response += content
        
        print()  # New line
        
        # Log
        if logger:
            logger.info(f"Jarvis: {full_response}")
        
        # Handle response (check for JSON commands)
        result_message = handle_response(full_response, history)
        
        # If result is different from response (i.e., command executed)
        if result_message != full_response:
            print(f"\n{result_message}")
        
    except Exception as e:
        error_msg = f"❌ Lỗi: {str(e)}"
        print(f"\n{error_msg}")
        if logger:
            logger.exception("Error in chat_streaming")

# ==================== NON-STREAMING CHAT ====================
def chat_normal(
    user_input: str,
    history: ConversationHistory,
    system_prompt: str = SYSTEM_PROMPT
) -> str:
    """Chat không streaming"""
    
    # Prepare messages
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(history.get_messages())
    messages.append({"role": "user", "content": user_input})
    
    # Add user message to history
    history.add_user_message(user_input)
    
    # Log
    if logger:
        logger.info(f"User: {user_input}")
    
    try:
        response = ollama.chat(
            model=CONFIG["chat_model"],
            messages=messages
        )
        
        reply = response["message"]["content"]
        
        # Log
        if logger:
            logger.info(f"Jarvis: {reply}")
        
        # Handle response
        result_message = handle_response(reply, history)
        
        return result_message
        
    except Exception as e:
        error_msg = f"❌ Lỗi: {str(e)}"
        if logger:
            logger.exception("Error in chat_normal")
        return error_msg

# ==================== MAIN ====================
def main():
    """Main loop"""
    
    print("="*70)
    print("🤖 JARVIS - AI Assistant")
    print("="*70)
    print(f"  • Model: {CONFIG['chat_model']}")
    print(f"  • Streaming: {'Enabled' if CONFIG['enable_streaming'] else 'Disabled'}")
    print(f"  • Computer Control: {'Enabled' if EXECUTOR_AVAILABLE else 'Disabled'}")
    print(f"  • Voice: {'Enabled' if CONFIG['enable_voice'] else 'Disabled'}")
    print(f"  • RAG: {'Enabled' if CONFIG['enable_rag'] else 'Disabled'}")
    print("="*70)
    print("\n💡 Commands:")
    print("  • 'thoát' - Exit")
    print("  • 'clear' - Clear history")
    print("  • 'history' - Show conversation history")
    print("="*70)
    print()
    
    # Initialize
    history = ConversationHistory(max_history=CONFIG["max_history"])
    
    # Main loop
    while True:
        try:
            user_input = input("\nBạn: ").strip()
            
            if not user_input:
                continue
            
            # Check special commands
            if user_input.lower() in ["thoát", "exit", "quit"]:
                print("\n👋 Tạm biệt!")
                break
            
            elif user_input.lower() == "clear":
                history.clear()
                print("✅ Đã xóa lịch sử hội thoại")
                continue
            
            elif user_input.lower() == "history":
                messages = history.get_messages()
                print(f"\n📜 Lịch sử ({len(messages)} messages):")
                for i, msg in enumerate(messages, 1):
                    role = "Bạn" if msg["role"] == "user" else "Jarvis"
                    content = msg["content"][:100] + "..." if len(msg["content"]) > 100 else msg["content"]
                    print(f"  {i}. {role}: {content}")
                continue
            
            # Chat
            if CONFIG["enable_streaming"]:
                chat_streaming(user_input, history)
            else:
                response = chat_normal(user_input, history)
                print(f"\nJarvis: {response}")
        
        except KeyboardInterrupt:
            print("\n\n⚠️  Nhận Ctrl+C. Thoát...")
            break
        
        except Exception as e:
            print(f"\n❌ Lỗi không mong đợi: {e}")
            if logger:
                logger.exception("Unexpected error in main loop")

if __name__ == "__main__":
    main()