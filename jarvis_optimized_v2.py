"""
jarvis_optimized_v2.py - JARVIS PRIME v1.1 "MEMORY"
====================================================
✨ NEW: Conversation Memory
✅ Nhớ tên, sở thích người dùng
✅ Phân biệt chat thường vs RAG query
✅ Sử dụng context từ lịch sử
✅ Trả lời tự nhiên hơn
"""

# QUAN TRỌNG: Import encoding fix ĐẦU TIÊN
import encoding_fix

import sys
import argparse
import logging
import re
import time
from pathlib import Path
from typing import Optional, Dict, List

# Import các module đã tối ưu
from check_system import kiem_tra_he_thong
from rag_optimized import RAGOptimized
from windows_control_v2 import open_app, type_text, press_hotkey, close_window

# ==================== CONVERSATION MEMORY ====================
class ConversationMemory:
    """
    Quản lý lịch sử hội thoại & thông tin cá nhân
    """
    
    def __init__(self, max_history: int = 10):
        self.max_history = max_history
        self.messages = []  # Lịch sử chat
        self.facts = {}     # Thông tin cá nhân (tên, sở thích...)
    
    def add_user_message(self, content: str):
        """Thêm tin nhắn user"""
        self.messages.append({"role": "user", "content": content})
        self._trim_history()
        self._extract_facts(content)
    
    def add_assistant_message(self, content: str):
        """Thêm tin nhắn assistant"""
        self.messages.append({"role": "assistant", "content": content})
        self._trim_history()
    
    def get_messages(self) -> List[Dict]:
        """Lấy lịch sử"""
        return self.messages.copy()
    
    def get_context(self) -> str:
        """Lấy context từ lịch sử gần nhất"""
        recent = self.messages[-6:] if len(self.messages) > 6 else self.messages
        context_parts = []
        for msg in recent:
            role = "Bạn" if msg["role"] == "user" else "Jarvis"
            context_parts.append(f"{role}: {msg['content']}")
        return "\n".join(context_parts)
    
    def clear(self):
        """Xóa lịch sử"""
        self.messages = []
        self.facts = {}
    
    def _trim_history(self):
        """Giới hạn số lượng tin nhắn"""
        if len(self.messages) > self.max_history:
            self.messages = self.messages[-self.max_history:]
    
    def _extract_facts(self, text: str):
        """
        Trích xuất thông tin cá nhân từ câu nói
        Ví dụ: "tên tôi là X", "tôi thích Y"
        """
        text_lower = text.lower()
        
        # BỎ QUA câu hỏi (có dấu ?)
        if '?' in text:
            return
        
        # BỎ QUA nếu có từ khóa câu hỏi
        question_words = ['gì', 'ai', 'đâu', 'nào', 'sao', 'thế nào', 'như thế nào', 'bao nhiêu']
        if any(qw in text_lower for qw in question_words):
            return
        
        # Phát hiện tên - CHO PHÉP NHIỀU DẤU CÁCH
        name_patterns = [
            r'tên\s+(?:tôi|mình|em)\s+là\s+([^\n.!?]+)',
            r'(?:tôi|mình|em)\s+tên\s+là\s+([^\n.!?]+)',
            r'(?:tôi|mình|em)\s+là\s+([^\n.!?]+)',
        ]
        
        for pattern in name_patterns:
            match = re.search(pattern, text_lower)
            if match:
                name = match.group(1).strip()
                # Bỏ các từ thừa
                name = re.sub(r'\s+(đây|nha|nhé|ạ|à|gì|ai)$', '', name)
                # Bỏ dấu cách thừa
                name = ' '.join(name.split())
                if len(name) > 1 and len(name) < 50:
                    self.facts['name'] = name
                    break
        
        # Phát hiện sở thích
        like_patterns = [
            r"(?:tôi|mình) thích ([^\n.!?]+)",
            r"(?:tôi|mình) yêu ([^\n.!?]+)",
        ]
        
        for pattern in like_patterns:
            match = re.search(pattern, text_lower)
            if match:
                like = match.group(1).strip()
                if len(like) > 1 and len(like) < 100:
                    if 'likes' not in self.facts:
                        self.facts['likes'] = []
                    if like not in self.facts['likes']:
                        self.facts['likes'].append(like)
                    break
    
    def get_fact(self, key: str) -> Optional[str]:
        """Lấy thông tin cá nhân"""
        return self.facts.get(key)
    
    def has_facts(self) -> bool:
        """Kiểm tra có thông tin cá nhân không"""
        return len(self.facts) > 0


# ==================== CẤU HÌNH ====================
class JarvisConfig:
    """Cấu hình JARVIS"""
    
    # Paths
    PDF_PATH = Path("DATA/tailieu.pdf")
    CHROMA_DIR = Path("chroma_jarvis")
    LOG_FILE = "jarvis_optimized_v2.log"
    
    # Models
    CHAT_MODEL = "qwen2.5:7b"
    EMBED_MODEL = "nomic-embed-text:latest"
    
    # RAG
    USE_KEYWORD_FILTER = True
    TOP_K = 5
    
    # Chat
    MAX_HISTORY = 10


# ==================== LOGGING ====================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(JarvisConfig.LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


# ==================== QUERY CLASSIFIER ====================
def classify_query(query: str, memory: ConversationMemory) -> str:
    """
    Phân loại câu hỏi - THỨ TỰ ƯU TIÊN:
    1. Personal (cao nhất)
    2. Remember
    3. Greeting  
    4. RAG
    5. Chat (thấp nhất)
    """
    query_lower = query.lower().strip()
    # Normalize spaces
    query_normalized = re.sub(r'\s+', ' ', query_lower)
    
    # ===== 1. PERSONAL (Hỏi về thông tin đã nhớ) =====
    # PHẢI CHECK TRƯỚC để tránh RAG cướp mất!
    personal_patterns = [
        r'tên\s+(?:tôi|mình|em)\s+(?:là\s+)?gì',           # "tên tôi là gì", "tên tôi gì"
        r'(?:tôi|mình|em)\s+tên\s+(?:là\s+)?gì',           # "tôi tên là gì"
        r'(?:tôi|mình|em)\s+là\s+ai',                       # "tôi là ai" (câu hỏi)
        r'(?:tôi|mình|em)\s+thích\s+(?:\w+\s+)?gì',        # "tôi thích gì", "tôi thích ăn gì"
        r'(?:tôi|mình|em)\s+yêu\s+(?:\w+\s+)?gì',          # "tôi yêu gì"
        r'biết\s+tên\s+(?:tôi|mình|em)',                   # "biết tên tôi không"
    ]
    if any(re.search(p, query_normalized) for p in personal_patterns):
        return 'personal'
    
    # ===== 2. REMEMBER (Người dùng cho biết thông tin) =====
    # KHÔNG có từ khóa câu hỏi
    question_words = ['gì', 'ai', 'đâu', 'nào', 'sao', 'như thế nào', 'thế nào', 'không']
    has_question = any(qw in query_normalized for qw in question_words)
    
    if not has_question and '?' not in query_lower:
        remember_patterns = [
            r'tên\s+(?:tôi|mình|em)\s+là\s+\w+',         # "tên tôi là X"
            r'(?:tôi|mình|em)\s+tên\s+(?:là\s+)?\w+',    # "tôi tên X"
            r'(?:tôi|mình|em)\s+(?:là\s+)?\w+',          # "tôi là X"
            r'(?:tôi|mình|em)\s+thích\s+[\w\s]+',        # "tôi thích X"
            r'(?:tôi|mình|em)\s+yêu\s+[\w\s]+',          # "tôi yêu X"
        ]
        # Loại trừ greeting
        is_greeting_like = any(word in query_normalized for word in ['chào', 'hello', 'hi'])
        
        if not is_greeting_like:
            if any(re.search(p, query_normalized) for p in remember_patterns):
                return 'remember'
    
    # ===== 3. GREETING (Chào hỏi đơn giản) =====
    # KHÔNG có dấu ?
    if '?' not in query_lower:
        greeting_words = ['xin chào', 'hello', 'hi', 'chào bạn', 'chào jarvis']
        standalone_greetings = [
            r'\bchào\b',
            r'\bê\b',
            r'\bnày\b',
        ]
        
        is_greeting = any(g in query_normalized for g in greeting_words)
        is_greeting = is_greeting or any(re.search(p, query_normalized) for p in standalone_greetings)
        
        # Phải ngắn và KHÔNG chứa pattern remember/personal
        if is_greeting and len(query_normalized) < 30:
            # Loại trừ remember patterns
            has_remember = re.search(r'(?:tên|tôi|mình)\s+(?:là|thích)', query_normalized)
            if not has_remember:
                return 'greeting'
    
    # ===== 4. RAG (Tìm trong PDF) =====
    # CHỈ match nếu KHÔNG phải câu hỏi cá nhân
    rag_keywords = [
        'nghiên cứu', 'định nghĩa', 'giải thích', 'phân tích',
        'nêu', 'cho biết', 'tìm hiểu',
        'gdp', 'kinh tế', 'chính trị', 'marx', 'giá trị',
        'thặng dư', 'thị trường', 'hàng hóa', 'lao động'
    ]
    
    # "là gì" CHỈ là RAG nếu KHÔNG hỏi về bản thân
    if 'là gì' in query_normalized:
        personal_subjects = ['tên', 'tôi', 'mình', 'em']
        is_personal_question = any(subj in query_normalized for subj in personal_subjects)
        if not is_personal_question:
            return 'rag'
    
    # Check các keyword RAG khác
    if any(kw in query_normalized for kw in rag_keywords):
        return 'rag'
    
    # ===== 5. CHAT (Default) =====
    return 'chat'


# ==================== JARVIS MAIN CLASS ====================
class JarvisOptimizedV2:
    """JARVIS với Conversation Memory"""
    
    def __init__(self, config: JarvisConfig, skip_check=False, use_rag=True, use_windows=True):
        self.config = config
        self.use_rag = use_rag
        self.use_windows = use_windows
        self.memory = ConversationMemory(max_history=config.MAX_HISTORY)
        self.rag = None
        self.running = True
        
        # System check
        if not skip_check:
            print("🔍 Đang kiểm tra hệ thống...\n")
            if not kiem_tra_he_thong():
                print("\n❌ Hệ thống chưa sẵn sàng. Vui lòng kiểm tra lại!")
                sys.exit(1)
        
        # Init RAG
        if self.use_rag:
            self._init_rag()
        
        logger.info(f"JARVIS v2 khởi tạo - Mode: text")
    
    def _init_rag(self):
        """Khởi tạo RAG"""
        print("\n🧠 Khởi động RAG...")
        print(f"📂 PDF: {self.config.PDF_PATH}")
        print(f"🗄️  ChromaDB: {self.config.CHROMA_DIR}")
        
        try:
            self.rag = RAGOptimized(
                pdf_path=str(self.config.PDF_PATH),
                chroma_dir=str(self.config.CHROMA_DIR),
                embed_model=self.config.EMBED_MODEL
            )
            
            if not self.rag.collection.count():
                print("\n📦 Index chưa có, đang tạo mới...")
                self.rag.build_index()
            else:
                print(f"\n✅ Đã load index có sẵn ({self.rag.collection.count()} chunks)")
            
            print("✅ RAG sẵn sàng!")
            
        except Exception as e:
            logger.exception("Lỗi khởi tạo RAG")
            print(f"\n⚠️  RAG không khả dụng: {e}")
            self.rag = None
            self.use_rag = False
    
    def handle_greeting(self, query: str) -> str:
        """Xử lý lời chào"""
        name = self.memory.get_fact('name')
        if name:
            return f"Xin chào, {name.title()}! Tôi có thể giúp gì cho bạn?"
        else:
            return "Xin chào! Tôi là JARVIS. Tôi có thể giúp gì cho bạn?"
    
    def handle_remember(self, query: str) -> str:
        """Xử lý khi user nói về bản thân"""
        name = self.memory.get_fact('name')
        likes = self.memory.get_fact('likes')
        
        responses = []
        
        if name:
            responses.append(f"Rất vui được làm quen, {name.title()}!")
        
        if likes:
            like_str = ", ".join(likes)
            responses.append(f"Tôi sẽ nhớ là bạn thích {like_str}.")
        
        if responses:
            return " ".join(responses)
        else:
            return "Vâng, tôi đã ghi nhớ!"
    
    def handle_personal(self, query: str) -> str:
        """Xử lý câu hỏi về thông tin cá nhân"""
        query_lower = query.lower()
        
        # Hỏi tên - CHECK CHÍNH XÁC
        if re.search(r'tên (?:tôi|mình|em) (?:là gì|gì)', query_lower) or \
           re.search(r'(?:tôi|mình|em) tên gì', query_lower):
            name = self.memory.get_fact('name')
            if name:
                return f"Tên bạn là {name.title()}."
            else:
                return "Tôi chưa biết tên bạn. Bạn có thể cho tôi biết không?"
        
        # Hỏi "tôi là ai"
        if re.search(r'(?:tôi|mình|em) (?:là ai|ai)', query_lower):
            name = self.memory.get_fact('name')
            if name:
                return f"Bạn là {name.title()}."
            else:
                return "Tôi chưa biết bạn là ai. Bạn có thể giới thiệu không?"
        
        # Hỏi sở thích
        if 'thích' in query_lower:
            likes = self.memory.get_fact('likes')
            if likes:
                like_str = ", ".join(likes)
                return f"Bạn thích {like_str}."
            else:
                return "Tôi chưa biết bạn thích gì. Bạn có thể chia sẻ không?"
        
        # Default - tổng hợp facts
        if self.memory.has_facts():
            facts_str = []
            name = self.memory.get_fact('name')
            if name:
                facts_str.append(f"tên là {name.title()}")
            likes = self.memory.get_fact('likes')
            if likes:
                facts_str.append(f"thích {', '.join(likes)}")
            
            if facts_str:
                return f"Tôi biết bạn {' và '.join(facts_str)}."
        
        return "Tôi chưa biết thông tin về bạn. Hãy chia sẻ với tôi nhé!"
    
    def handle_rag(self, query: str) -> str:
        """Xử lý câu hỏi cần tìm trong PDF"""
        if not self.use_rag or not self.rag:
            return self.handle_chat(query)
        
        try:
            answer, sources, stats = self.rag.search(
                query,
                top_k=self.config.TOP_K,
                use_keyword_filter=self.config.USE_KEYWORD_FILTER
            )
            
            # Hiển thị stats
            total_time = stats.get('total_time', 0)
            chunks_used = stats.get('chunks_used', 0)
            print(f"   ⚡ {total_time:.2f}s ({chunks_used} chunks)")
            
            # Hiển thị nguồn
            if sources and "Không tìm thấy" not in answer:
                print(f"\n   📚 Nguồn:")
                for i, src in enumerate(sources[:2], 1):
                    preview = src['text'][:60] + "..." if len(src['text']) > 60 else src['text']
                    print(f"      {i}. Trang {src.get('page', '?')}: {preview}")
            
            return answer
            
        except Exception as e:
            logger.exception("Lỗi RAG")
            return f"❌ Lỗi tìm kiếm: {str(e)}"
    
    def handle_chat(self, query: str) -> str:
        """Xử lý chat thường (không cần RAG)"""
        try:
            import ollama
            
            # Chuẩn bị context
            context = self.memory.get_context()
            
            # SYSTEM PROMPT - FORCE TIẾNG VIỆT
            system_parts = [
                "Bạn là JARVIS - trợ lý AI thông minh, thân thiện.",
                "LUÔN LUÔN trả lời bằng TIẾNG VIỆT.",
                "Trả lời NGẮN GỌN, TỰ NHIÊN, không dài dòng."
            ]
            
            if self.memory.has_facts():
                name = self.memory.get_fact('name')
                if name:
                    system_parts.append(f"Tên người dùng: {name}")
                likes = self.memory.get_fact('likes')
                if likes:
                    system_parts.append(f"Sở thích: {', '.join(likes)}")
            
            system_prompt = " ".join(system_parts)
            
            # Tạo messages
            messages = [
                {"role": "system", "content": system_prompt}
            ]
            
            # Thêm context nếu có
            if context:
                messages.append({"role": "system", "content": f"Lịch sử gần đây:\n{context}"})
            
            # Thêm câu hỏi hiện tại
            messages.append({"role": "user", "content": query})
            
            # Gọi LLM với nhiệt độ thấp = ổn định hơn
            response = ollama.chat(
                model=self.config.CHAT_MODEL,
                messages=messages,
                options={
                    "temperature": 0.3,  # Giảm từ 0.7 → 0.3 để ổn định
                    "num_ctx": 2048
                }
            )
            
            answer = response['message']['content'].strip()
            
            # KIỂM TRA tiếng Trung rò rỉ
            chinese_chars = re.findall(r'[\u4e00-\u9fff]', answer)
            if len(chinese_chars) > 5:  # Nếu có > 5 ký tự Trung
                # Fallback về câu trả lời an toàn
                return "Tôi là JARVIS, trợ lý AI của bạn. Tôi có thể giúp gì cho bạn?"
            
            return answer
            
        except Exception as e:
            logger.exception("Lỗi chat")
            return f"❌ Lỗi: {str(e)}"
    
    def handle_windows(self, query: str) -> Optional[str]:
        """Xử lý lệnh Windows"""
        if not self.use_windows:
            return None
        
        query_lower = query.lower()
        
        try:
            # Mở app
            if "mở" in query_lower or "open" in query_lower:
                for app in ["notepad", "calculator", "calc", "chrome", "paint"]:
                    if app in query_lower or (app == "calc" and "máy tính" in query_lower):
                        result = open_app(app)
                        return result.get("message", "✅ Đã mở")
            
            # Gõ chữ - HỖ TRỢ NHIỀU ĐỊNH DẠNG
            if "gõ" in query_lower or "type" in query_lower:
                text = None
                
                # Thử tìm trong dấu ngoặc kép tiếng Anh
                match = re.search(r'"([^"]+)"', query)
                if match:
                    text = match.group(1)
                
                # Thử tìm trong dấu ngoặc kép tiếng Việt
                if not text:
                    match = re.search(r'"([^"]+)"', query)
                    if match:
                        text = match.group(1)
                
                # Thử lấy phần sau "gõ" (nếu không có ngoặc)
                if not text:
                    match = re.search(r'gõ\s+(.+)', query, re.IGNORECASE)
                    if match:
                        text = match.group(1).strip()
                        # Bỏ dấu ngoặc nếu có
                        text = text.strip('"\'""')
                
                if text:
                    # Gõ text
                    result = type_text(text)
                    
                    # TỰ ĐỘNG ENTER sau khi gõ (xuống dòng)
                    if result.get("success"):
                        time.sleep(0.2)
                        # QUAN TRỌNG: Nhấn enter vào cùng app!
                        press_hotkey("enter", app_name="notepad")
                        return result.get("message", "✅ Đã gõ") + " (đã xuống dòng)"
                    
                    return result.get("message", "✅ Đã gõ")
                else:
                    return "❌ Không tìm thấy text cần gõ. Thử: 'gõ \"text\"' hoặc 'gõ text'"
            
            # Nhấn phím
            if "nhấn" in query_lower or "press" in query_lower:
                keys_map = {
                    "enter": ["enter"],
                    "ctrl c": ["ctrl", "c"],
                    "ctrl v": ["ctrl", "v"],
                    "tab": ["tab"],
                }
                
                for key_name, keys in keys_map.items():
                    if key_name in query_lower:
                        result = press_hotkey(*keys)
                        return result.get("message", f"✅ Đã nhấn: {key_name}")
            
            # Đóng
            if "đóng" in query_lower or "close" in query_lower:
                for app in ["notepad", "calculator", "chrome"]:
                    if app in query_lower:
                        result = close_window(app)
                        return result.get("message", "✅ Đã đóng")
            
            return None
            
        except Exception as e:
            logger.exception("Lỗi Windows control")
            return f"❌ Lỗi: {str(e)}"
    
    def process_query(self, query: str) -> str:
        """Xử lý câu hỏi"""
        # Thêm vào memory
        self.memory.add_user_message(query)
        
        # ===== QUAN TRỌNG: CHECK WINDOWS COMMAND TRƯỚC CLASSIFY! =====
        # Tránh "gõ chào" bị nhầm thành greeting
        if self.use_windows:
            query_lower = query.lower()
            windows_triggers = ["mở", "open", "gõ", "type", "nhấn", "press", "đóng", "close"]
            if any(trigger in query_lower for trigger in windows_triggers):
                win_result = self.handle_windows(query)
                if win_result:
                    self.memory.add_assistant_message(win_result)
                    return win_result
        
        # Phân loại
        query_type = classify_query(query, self.memory)
        
        # DEBUG: Log query type
        logger.info(f"Query: '{query}' → Type: {query_type}")
        
        # Xử lý theo loại
        if query_type == 'greeting':
            answer = self.handle_greeting(query)
        
        elif query_type == 'remember':
            answer = self.handle_remember(query)
        
        elif query_type == 'personal':
            answer = self.handle_personal(query)
        
        elif query_type == 'rag':
            # Thử Windows command trước
            win_result = self.handle_windows(query)
            if win_result:
                answer = win_result
            else:
                answer = self.handle_rag(query)
        
        else:  # chat
            # Thử Windows command trước
            win_result = self.handle_windows(query)
            if win_result:
                answer = win_result
            else:
                answer = self.handle_chat(query)
        
        # Lưu answer vào memory
        self.memory.add_assistant_message(answer)
        
        return answer
    
    def run(self):
        """Main loop"""
        print("\n" + "="*70)
        print("🤖 JARVIS PRIME v1.1 \"MEMORY\" - Sẵn sàng!")
        print("="*70)
        print(f"  Mode: TEXT")
        print(f"  RAG: {'✅' if self.use_rag else '❌'}")
        print(f"  Windows: {'✅' if self.use_windows else '❌'}")
        print(f"  Memory: ✅ (Nhớ tên, sở thích)")
        print("="*70)
        print("\n💡 Lệnh:")
        print("  • exit/quit/thoát - Thoát")
        print("  • clear - Xóa lịch sử & memory")
        print("  • history - Xem lịch sử")
        print("\n🪟 Windows:")
        print("  • 'mở notepad' - Mở Notepad")
        print("  • 'gõ \"text\"' - Gõ chữ")
        print("  • 'nhấn enter' - Nhấn phím")
        print("="*70)
        
        while self.running:
            try:
                query = input("\n😊 Bạn: ").strip()
                
                if not query:
                    continue
                
                # Exit
                if query.lower() in ['exit', 'quit', 'thoát', 'q']:
                    print("\n👋 Tạm biệt!")
                    self.running = False
                    break
                
                # Clear
                elif query.lower() == 'clear':
                    self.memory.clear()
                    print("✅ Đã xóa lịch sử & memory")
                    continue
                
                # History
                elif query.lower() == 'history':
                    msgs = self.memory.get_messages()
                    print(f"\n📜 Lịch sử ({len(msgs)} tin nhắn):")
                    for i, msg in enumerate(msgs, 1):
                        role = "Bạn" if msg["role"] == "user" else "Jarvis"
                        content = msg["content"][:80]
                        if len(msg["content"]) > 80:
                            content += "..."
                        print(f"  {i}. {role}: {content}")
                    
                    # Hiển thị facts
                    if self.memory.has_facts():
                        print(f"\n🧠 Thông tin đã nhớ:")
                        name = self.memory.get_fact('name')
                        if name:
                            print(f"  • Tên: {name}")
                        likes = self.memory.get_fact('likes')
                        if likes:
                            print(f"  • Thích: {', '.join(likes)}")
                    continue
                
                # Process query
                answer = self.process_query(query)
                print(f"🤖 Jarvis: {answer}")
                
            except KeyboardInterrupt:
                print("\n\n⚠️  Ctrl+C - Đang thoát...")
                self.running = False
                break
            
            except Exception as e:
                logger.exception("Lỗi main loop")
                print(f"\n❌ Lỗi: {e}")
                continue
        
        print("\n✅ Đã thoát. Hẹn gặp lại!")


# ==================== MAIN ====================
def main():
    parser = argparse.ArgumentParser(description="JARVIS PRIME v1.1 - With Memory")
    parser.add_argument("--skip-check", action="store_true", help="Bỏ qua kiểm tra hệ thống")
    parser.add_argument("--no-rag", action="store_true", help="Tắt RAG")
    parser.add_argument("--no-windows", action="store_true", help="Tắt Windows control")
    parser.add_argument("--pdf", type=str, help="Đường dẫn PDF tùy chỉnh")
    
    args = parser.parse_args()
    
    # Override config
    if args.pdf:
        JarvisConfig.PDF_PATH = Path(args.pdf)
    
    # Run JARVIS
    try:
        jarvis = JarvisOptimizedV2(
            config=JarvisConfig,
            skip_check=args.skip_check,
            use_rag=not args.no_rag,
            use_windows=not args.no_windows
        )
        jarvis.run()
    except Exception as e:
        logger.exception("Fatal error")
        print(f"\n❌ Lỗi nghiêm trọng: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()