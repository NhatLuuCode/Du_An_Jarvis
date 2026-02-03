"""
encoding_fix.py - SỬA LỖI ENCODING MỘT LẦN DUY NHẤT
====================================================
Import file này ĐẦU TIÊN trong mọi file Python
Giải quyết vấn đề chữ tiếng Việt bị lỗi trên Windows

Cách dùng:
    import encoding_fix  # Dòng đầu tiên
    # ... code của bạn
"""

import sys
import io

def fix_encoding():
    """Sửa encoding một lần cho toàn bộ chương trình"""
    
    # 1. Đặt UTF-8 cho Windows Console
    if sys.platform == "win32":
        try:
            import ctypes
            # SetConsoleCP và SetConsoleOutputCP = 65001 (UTF-8)
            ctypes.windll.kernel32.SetConsoleCP(65001)
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        except Exception as e:
            print(f"⚠️  Cảnh báo: Không đặt được console UTF-8: {e}")
    
    # 2. Cấu hình lại stdout/stderr/stdin với UTF-8
    try:
        # Dùng TextIOWrapper để đảm bảo UTF-8
        sys.stdout = io.TextIOWrapper(
            sys.stdout.buffer,
            encoding='utf-8',
            errors='replace',
            line_buffering=True
        )
        
        sys.stderr = io.TextIOWrapper(
            sys.stderr.buffer,
            encoding='utf-8',
            errors='replace',
            line_buffering=True
        )
        
        if hasattr(sys.stdin, 'buffer'):
            sys.stdin = io.TextIOWrapper(
                sys.stdin.buffer,
                encoding='utf-8',
                errors='replace'
            )
    except Exception as e:
        print(f"⚠️  Cảnh báo: Không cấu hình được streams: {e}")
    
    # 3. Đặt encoding mặc định cho Python
    import locale
    try:
        # Thử đặt locale UTF-8
        locale.setlocale(locale.LC_ALL, '')
    except:
        pass

# Tự động chạy khi import
fix_encoding()

# Kiểm tra
if __name__ == "__main__":
    print("=" * 70)
    print("🧪 KIỂM TRA ENCODING")
    print("=" * 70)
    
    # Test tiếng Việt
    test_text = "Xin chào! Đây là JARVIS - Trợ lý AI thông minh 🤖"
    print(f"\n✅ Test text: {test_text}")
    
    # Test ký tự đặc biệt
    special = "Các ký tự: áàảãạ âấầẩẫậ ăắằẳẵặ éèẻẽẹ êếềểễệ"
    print(f"✅ Test đặc biệt: {special}")
    
    # Test emoji
    emoji = "🎯 🚀 ✅ ❌ ⚠️  💾 🐌 🔥"
    print(f"✅ Test emoji: {emoji}")
    
    print("\n" + "=" * 70)
    print("✅ Encoding đã được sửa thành công!")
    print("=" * 70)