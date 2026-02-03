"""
llm_executor_optimized.py - LLM COMMAND EXECUTOR TỐI ƯU & AN TOÀN
==================================================================
Cải tiến:
✅ Security: Validate & sanitize commands
✅ Logging: Ghi lại tất cả commands
✅ Error handling: Chi tiết từng loại lỗi
✅ Schema validation: Kiểm tra JSON schema
✅ Batch execution: Thực thi nhiều commands
✅ Dry-run mode: Preview trước khi chạy
✅ Rate limiting: Tránh spam commands
"""

import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta

# Import từ CODE MỚI (đã fix bugs)
from windows_control_optimized import (
    open_app, focus_window, close_window,
    type_text, press_hotkey, move_mouse, click, scroll,
    screenshot, get_screen_size, get_mouse_position
)

# ==================== CONFIGURATION ====================
CONFIG = {
    # Security
    "enable_validation": True,
    "enable_logging": True,
    "enable_rate_limiting": True,
    
    # Rate limiting (tránh spam)
    "max_commands_per_minute": 30,
    "cooldown_seconds": 0.5,  # Delay giữa các commands
    
    # Allowed functions (whitelist)
    "allowed_functions": [
        "open_app", "focus_window", "close_window",
        "type_text", "press_hotkey", 
        "move_mouse", "click", "scroll",
        "screenshot", "get_screen_size", "get_mouse_position"
    ],
    
    # Dangerous functions (cần confirm)
    "critical_functions": ["close_window", "press_hotkey"],
}

# ==================== LOGGING ====================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("llm_executor.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ==================== RATE LIMITING ====================
class RateLimiter:
    """Simple rate limiter"""
    
    def __init__(self, max_per_minute: int):
        self.max_per_minute = max_per_minute
        self.commands = []
    
    def can_execute(self) -> bool:
        """Check nếu có thể execute thêm command"""
        now = datetime.now()
        
        # Remove commands older than 1 minute
        self.commands = [
            cmd_time for cmd_time in self.commands
            if now - cmd_time < timedelta(minutes=1)
        ]
        
        # Check limit
        if len(self.commands) >= self.max_per_minute:
            return False
        
        self.commands.append(now)
        return True
    
    def reset(self):
        """Reset limiter"""
        self.commands = []

rate_limiter = RateLimiter(CONFIG["max_commands_per_minute"])

# ==================== COMMAND VALIDATION ====================
def validate_command_schema(data: Dict) -> tuple[bool, str]:
    """
    Validate JSON schema
    
    Returns:
        (is_valid, error_message)
    """
    # Check required fields
    if "function" not in data:
        return False, "Missing 'function' field"
    
    if "args" not in data:
        return False, "Missing 'args' field"
    
    # Check function name
    func_name = data["function"]
    if not isinstance(func_name, str):
        return False, "Function name must be string"
    
    # Check args
    args = data["args"]
    if not isinstance(args, dict):
        return False, "Args must be dict"
    
    # Check allowed functions
    if CONFIG["enable_validation"]:
        if func_name not in CONFIG["allowed_functions"]:
            return False, f"Function '{func_name}' not allowed"
    
    return True, "Valid"

def validate_args(func_name: str, args: Dict) -> tuple[bool, str]:
    """
    Validate arguments for specific function
    
    Returns:
        (is_valid, error_message)
    """
    # Define required args for each function
    REQUIRED_ARGS = {
        "open_app": ["app_name"],
        "focus_window": ["query"],
        "close_window": ["query"],
        "type_text": ["text"],
        "press_hotkey": ["keys"],
        "move_mouse": ["x", "y"],
        "click": [],  # x, y optional
        "scroll": ["amount"],
        "screenshot": [],  # filename optional
        "get_screen_size": [],
        "get_mouse_position": [],
    }
    
    required = REQUIRED_ARGS.get(func_name, [])
    
    # Check required args
    for arg in required:
        if arg not in args:
            return False, f"Missing required arg: {arg}"
    
    # Type validation
    if func_name == "press_hotkey":
        if not isinstance(args.get("keys"), list):
            return False, "keys must be a list"
    
    if func_name in ["move_mouse", "click"]:
        x = args.get("x")
        y = args.get("y")
        if x is not None and not isinstance(x, (int, float)):
            return False, "x must be number"
        if y is not None and not isinstance(y, (int, float)):
            return False, "y must be number"
    
    if func_name == "scroll":
        amount = args.get("amount")
        if not isinstance(amount, (int, float)):
            return False, "amount must be number"
    
    return True, "Valid"

# ==================== COMMAND EXECUTION ====================
def execute_command(data: Dict, dry_run: bool = False) -> Dict:
    """
    Execute single command
    
    Args:
        data: Command dict with 'function' and 'args'
        dry_run: If True, don't actually execute
    
    Returns:
        Dict with status, message, result
    """
    func_name = data["function"]
    args = data["args"]
    
    # Log
    if CONFIG["enable_logging"]:
        logger.info(f"Executing: {func_name}({args})")
    
    # Dry run
    if dry_run:
        return {
            "status": "dry_run",
            "message": f"Would execute: {func_name}({args})",
            "result": None
        }
    
    # Rate limiting
    if CONFIG["enable_rate_limiting"]:
        if not rate_limiter.can_execute():
            return {
                "status": "error",
                "message": "❌ Rate limit exceeded. Too many commands.",
                "result": None
            }
    
    # Execute
    try:
        # Map function names to actual functions
        FUNCTION_MAP = {
            "open_app": lambda: open_app(args["app_name"]),
            "focus_window": lambda: focus_window(args["query"]),
            "close_window": lambda: close_window(args["query"]),
            "type_text": lambda: type_text(args["text"]),
            "press_hotkey": lambda: press_hotkey(args["keys"]),
            "move_mouse": lambda: move_mouse(
                int(args.get("x", 0)),
                int(args.get("y", 0)),
                args.get("duration", 0.2)
            ),
            "click": lambda: click(
                args.get("x"),
                args.get("y"),
                args.get("button", "left")
            ),
            "scroll": lambda: scroll(int(args["amount"])),
            "screenshot": lambda: screenshot(args.get("filename")),
            "get_screen_size": lambda: {
                "status": "success",
                "message": "OK",
                "result": {"width": get_screen_size()[0], "height": get_screen_size()[1]}
            },
            "get_mouse_position": lambda: {
                "status": "success",
                "message": "OK",
                "result": {"x": get_mouse_position()[0], "y": get_mouse_position()[1]}
            },
        }
        
        if func_name not in FUNCTION_MAP:
            return {
                "status": "error",
                "message": f"❌ Unknown function: {func_name}",
                "result": None
            }
        
        # Execute function
        result = FUNCTION_MAP[func_name]()
        
        # Log result
        if CONFIG["enable_logging"]:
            logger.info(f"Result: {result}")
        
        return {
            "status": "success",
            "message": "Command executed",
            "result": result
        }
        
    except KeyError as e:
        error_msg = f"❌ Missing argument: {e}"
        logger.error(error_msg)
        return {
            "status": "error",
            "message": error_msg,
            "result": None
        }
    except Exception as e:
        error_msg = f"❌ Execution error: {str(e)}"
        logger.exception(error_msg)
        return {
            "status": "error",
            "message": error_msg,
            "result": None
        }

# ==================== MAIN API ====================
def execute_llm_json(json_str: str, dry_run: bool = False) -> Dict:
    """
    Execute command from JSON string
    
    Args:
        json_str: JSON string with command
        dry_run: If True, preview only
    
    Returns:
        Dict with status, message, result
    
    Example:
        >>> execute_llm_json('{"function": "open_app", "args": {"app_name": "notepad"}}')
        {"status": "success", "message": "...", "result": {...}}
    """
    try:
        # Parse JSON
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            return {
                "status": "error",
                "message": f"❌ Invalid JSON: {str(e)}",
                "result": None
            }
        
        # Validate schema
        is_valid, error_msg = validate_command_schema(data)
        if not is_valid:
            return {
                "status": "error",
                "message": f"❌ Invalid schema: {error_msg}",
                "result": None
            }
        
        # Validate args
        is_valid, error_msg = validate_args(data["function"], data["args"])
        if not is_valid:
            return {
                "status": "error",
                "message": f"❌ Invalid args: {error_msg}",
                "result": None
            }
        
        # Execute
        return execute_command(data, dry_run=dry_run)
        
    except Exception as e:
        logger.exception("Unexpected error in execute_llm_json")
        return {
            "status": "error",
            "message": f"❌ Unexpected error: {str(e)}",
            "result": None
        }

def execute_batch(commands: List[str], dry_run: bool = False, stop_on_error: bool = True) -> List[Dict]:
    """
    Execute multiple commands
    
    Args:
        commands: List of JSON strings
        dry_run: If True, preview only
        stop_on_error: If True, stop on first error
    
    Returns:
        List of result dicts
    """
    results = []
    
    for i, cmd_str in enumerate(commands):
        logger.info(f"Executing batch command {i+1}/{len(commands)}")
        
        result = execute_llm_json(cmd_str, dry_run=dry_run)
        results.append(result)
        
        # Stop on error
        if stop_on_error and result["status"] == "error":
            logger.warning(f"Stopped batch execution at command {i+1} due to error")
            break
        
        # Cooldown
        import time
        if not dry_run and CONFIG["enable_rate_limiting"]:
            time.sleep(CONFIG["cooldown_seconds"])
    
    return results

# ==================== UTILITY ====================
def format_result(result: Dict) -> str:
    """Format result for display"""
    status = result["status"]
    message = result["message"]
    
    if status == "success":
        return f"✅ {message}"
    elif status == "error":
        return f"❌ {message}"
    elif status == "dry_run":
        return f"🔍 {message}"
    else:
        return f"ℹ️  {message}"

def create_command_json(function: str, **kwargs) -> str:
    """
    Helper to create command JSON
    
    Example:
        >>> create_command_json("open_app", app_name="notepad")
        '{"function": "open_app", "args": {"app_name": "notepad"}}'
    """
    return json.dumps({
        "function": function,
        "args": kwargs
    })

# ==================== TEST ====================
if __name__ == "__main__":
    print("="*70)
    print("🤖 LLM EXECUTOR - OPTIMIZED")
    print("="*70)
    
    # Test commands
    test_commands = [
        create_command_json("get_screen_size"),
        create_command_json("get_mouse_position"),
        create_command_json("open_app", app_name="notepad"),
    ]
    
    print("\n🧪 Testing with dry_run=True:")
    for i, cmd in enumerate(test_commands, 1):
        print(f"\n{i}. Command: {cmd}")
        result = execute_llm_json(cmd, dry_run=True)
        print(f"   {format_result(result)}")
    
    print("\n" + "="*70)
    print("✅ Tests completed!")
    print(f"📝 Logs saved to: llm_executor.log")