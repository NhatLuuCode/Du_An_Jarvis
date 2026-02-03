# ==================== INTEGRATION EXAMPLE ====================
# Cách tích hợp config.yaml vào jarvis_unified.py
# =============================================================

"""
BƯỚC 1: Import config_loader
"""
from config_loader import load_config

"""
BƯỚC 2: Load config (ở đầu file, thay vì hardcode CONFIG dict)
"""
# OLD (hardcoded):
# CONFIG = {
#     "mode": "hybrid",
#     "chat_model": "qwen2.5:7b",
#     ...
# }

# NEW (từ YAML):
try:
    config = load_config(profile="default")
    print("✅ Config loaded from config.yaml")
except Exception as e:
    print(f"⚠️  Config error: {e}")
    print("   Using default hardcoded config")
    # Fallback to hardcoded config
    config = None

"""
BƯỚC 3: Dùng config trong code
"""
# OLD:
# model_name = CONFIG["chat_model"]

# NEW:
if config:
    model_name = config.get("models.chat", "qwen2.5:7b")
    rag_enabled = config.get("rag.enabled", True)
    voice_enabled = config.get("voice.enabled", True)
else:
    model_name = "qwen2.5:7b"
    rag_enabled = True
    voice_enabled = True

"""
BƯỚC 4: Apply profile từ command line
"""
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--mode", choices=["text", "voice", "hybrid"])
parser.add_argument("--profile", choices=["minimal", "full", "voice_only", "text_only"])
args = parser.parse_args()

# Load config với profile
config = load_config(profile=args.profile) if args.profile else load_config()

# Override mode nếu có
if args.mode:
    config.set("general.mode", args.mode)

"""
BƯỚC 5: Example sử dụng trong class
"""
class JarvisUnified:
    def __init__(self, config):
        self.config = config
        
        # Load settings từ config
        self.mode = config.get("general.mode", "hybrid")
        self.chat_model = config.get("models.chat")
        self.whisper_model = config.get("models.whisper")
        
        # RAG settings
        self.rag_enabled = config.get("rag.enabled", True)
        if self.rag_enabled:
            self.pdf_path = config.get("rag.pdf_path")
            self.group_size = config.get("rag.group_size", 10)
            self.top_k_fine = config.get("rag.top_k_fine", 5)
        
        # Voice settings
        self.voice_enabled = config.get("voice.enabled", True)
        if self.voice_enabled:
            self.use_vad = config.get("voice.use_vad", True)
            self.tts_voice = config.get("voice.tts_voice")
        
        # Windows settings
        self.windows_enabled = config.get("windows.enabled", True)
        if self.windows_enabled:
            self.allowed_apps = config.get("windows.allowed_apps", {})
            self.blacklist = config.get("windows.blacklist", [])
    
    def run(self):
        print(f"🤖 JARVIS - Mode: {self.mode}")
        print(f"  • Chat model: {self.chat_model}")
        print(f"  • RAG: {'✅' if self.rag_enabled else '❌'}")
        print(f"  • Voice: {'✅' if self.voice_enabled else '❌'}")
        print(f"  • Windows: {'✅' if self.windows_enabled else '❌'}")
        # ... rest of code

"""
BƯỚC 6: Main function hoàn chỉnh
"""
def main():
    # Parse args
    parser = argparse.ArgumentParser(description="JARVIS Unified System")
    parser.add_argument("--config", default="config.yaml", help="Config file path")
    parser.add_argument("--profile", help="Config profile to use")
    parser.add_argument("--mode", choices=["text", "voice", "hybrid"])
    args = parser.parse_args()
    
    # Load config
    try:
        config = load_config(config_path=args.config, profile=args.profile)
        print(f"✅ Config loaded: {args.config}")
        if args.profile:
            print(f"   Profile: {args.profile}")
    except Exception as e:
        print(f"❌ Config error: {e}")
        return
    
    # Override mode if specified
    if args.mode:
        config.set("general.mode", args.mode)
    
    # Initialize JARVIS
    jarvis = JarvisUnified(config)
    jarvis.run()

if __name__ == "__main__":
    main()

"""
BƯỚC 7: Usage examples
"""
# 1. Dùng config mặc định
# python jarvis_unified.py

# 2. Dùng profile minimal (laptop yếu)
# python jarvis_unified.py --profile minimal

# 3. Dùng profile full (máy mạnh)
# python jarvis_unified.py --profile full

# 4. Override mode
# python jarvis_unified.py --profile minimal --mode text

# 5. Dùng config file khác
# python jarvis_unified.py --config custom_config.yaml

"""
BƯỚC 8: Kiểm tra config hiện tại
"""
# Test config
# python config_loader.py
# → Hiển thị config hiện tại + test profiles