"""
check_system.py - KIỂM TRA HỆ THỐNG TRƯỚC KHI CHẠY
===================================================
Kiểm tra tất cả dependencies và điều kiện cần thiết
Tránh crash giữa chừng

Cách dùng:
    from check_system import kiem_tra_he_thong
    
    if __name__ == "__main__":
        kiem_tra_he_thong()  # Chạy đầu tiên
        # ... code chính
"""

import sys
import os
from pathlib import Path
from typing import List, Tuple

# Import encoding fix trước
try:
    import encoding_fix
except:
    print("⚠️  Không tìm thấy encoding_fix.py")

def kiem_tra_phien_ban_python() -> Tuple[bool, str]:
    """Kiểm tra phiên bản Python >= 3.8"""
    if sys.version_info < (3, 8):
        return False, f"❌ Python {sys.version_info.major}.{sys.version_info.minor} quá cũ. Cần Python 3.8+"
    return True, f"✅ Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"

def kiem_tra_thu_vien() -> Tuple[bool, List[str]]:
    """
    Kiểm tra các thư viện bắt buộc
    
    Returns:
        (tat_ca_ok, danh_sach_thieu)
    """
    bat_buoc = {
        # Core
        'ollama': 'pip install ollama',
        
        # RAG
        'chromadb': 'pip install chromadb',
        'pdfplumber': 'pip install pdfplumber',
        
        # Voice (optional nhưng nên có)
        'whisper': 'pip install openai-whisper',
        'sounddevice': 'pip install sounddevice',
        
        # Windows control (optional)
        'pyautogui': 'pip install pyautogui',
        'pygetwindow': 'pip install pygetwindow',
    }
    
    thieu = []
    co = []
    
    for module, lenh_cai in bat_buoc.items():
        try:
            __import__(module)
            co.append(module)
        except ImportError:
            thieu.append((module, lenh_cai))
    
    # In kết quả
    if co:
        print(f"\n📦 Đã cài ({len(co)}/{len(bat_buoc)}):")
        for mod in co:
            print(f"   ✅ {mod}")
    
    if thieu:
        print(f"\n❌ Thiếu thư viện ({len(thieu)}):")
        for mod, cmd in thieu:
            print(f"   • {mod}")
            print(f"     Cài: {cmd}")
    
    return len(thieu) == 0, thieu

def kiem_tra_ollama_server() -> Tuple[bool, str]:
    """Kiểm tra Ollama server đang chạy"""
    try:
        import requests
        
        response = requests.get(
            "http://localhost:11434/api/tags",
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            models = data.get("models", [])
            
            msg = f"✅ Ollama đang chạy ({len(models)} models)"
            
            # Liệt kê models
            if models:
                model_names = [m.get("name", "unknown") for m in models]
                print(f"\n🤖 Models có sẵn:")
                for name in model_names:
                    print(f"   • {name}")
            
            return True, msg
        else:
            return False, f"❌ Ollama lỗi: HTTP {response.status_code}"
            
    except ImportError:
        return False, "❌ Thiếu thư viện 'requests'. Cài: pip install requests"
    
    except requests.exceptions.ConnectionError:
        return False, "❌ Ollama chưa chạy. Khởi động: ollama serve"
    
    except Exception as e:
        return False, f"❌ Lỗi kết nối Ollama: {e}"

def kiem_tra_gpu() -> Tuple[bool, str]:
    """Kiểm tra GPU (không bắt buộc)"""
    try:
        import torch
        
        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            vram = torch.cuda.get_device_properties(0).total_memory / (1024**3)
            return True, f"✅ GPU: {gpu_name} ({vram:.1f}GB VRAM)"
        else:
            return False, "⚠️  Không có GPU - sẽ dùng CPU (chậm hơn)"
            
    except ImportError:
        return False, "⚠️  PyTorch chưa cài - không thể dùng GPU"
    
    except Exception as e:
        return False, f"⚠️  Lỗi kiểm tra GPU: {e}"

def kiem_tra_file_pdf(duong_dan: str = None) -> Tuple[bool, str]:
    """Kiểm tra file PDF tồn tại"""
    if not duong_dan:
        # Thử các đường dẫn phổ biến
        duong_dan_thuong = [
            "DATA/tailieu.pdf",
            "tailieu.pdf",
            "data/tailieu.pdf",
        ]
        
        for path in duong_dan_thuong:
            if Path(path).exists():
                duong_dan = path
                break
    
    if duong_dan and Path(duong_dan).exists():
        size = Path(duong_dan).stat().st_size / (1024**2)
        return True, f"✅ PDF: {duong_dan} ({size:.1f}MB)"
    else:
        return False, "⚠️  Không tìm thấy file PDF (không bắt buộc)"

def kiem_tra_he_thong(yeu_cau_pdf: bool = False) -> bool:
    """
    Kiểm tra toàn bộ hệ thống
    
    Args:
        yeu_cau_pdf: Có bắt buộc phải có file PDF không
    
    Returns:
        True nếu mọi thứ OK, False nếu thiếu thứ quan trọng
    """
    print("=" * 70)
    print("🔍 KIỂM TRA HỆ THỐNG JARVIS")
    print("=" * 70)
    
    ket_qua = []
    
    # 1. Python version
    ok, msg = kiem_tra_phien_ban_python()
    print(f"\n{msg}")
    ket_qua.append(ok)
    
    # 2. Thư viện
    print("\n" + "-" * 70)
    ok, thieu = kiem_tra_thu_vien()
    ket_qua.append(ok)
    
    # 3. Ollama
    print("\n" + "-" * 70)
    ok, msg = kiem_tra_ollama_server()
    print(f"\n{msg}")
    ket_qua.append(ok)
    
    # 4. GPU (không bắt buộc)
    print("\n" + "-" * 70)
    ok, msg = kiem_tra_gpu()
    print(f"\n{msg}")
    # Không thêm vào ket_qua vì GPU không bắt buộc
    
    # 5. File PDF (tùy chọn)
    if yeu_cau_pdf:
        print("\n" + "-" * 70)
        ok, msg = kiem_tra_file_pdf()
        print(f"\n{msg}")
        ket_qua.append(ok)
    
    # Tổng kết
    print("\n" + "=" * 70)
    
    if all(ket_qua):
        print("✅ HỆ THỐNG SẴN SÀNG!")
        print("=" * 70)
        return True
    else:
        print("❌ HỆ THỐNG CHƯA ĐỦ ĐIỀU KIỆN")
        print("=" * 70)
        print("\n🔧 CÁCH SỬA:")
        print("1. Cài đầy đủ thư viện bị thiếu (xem danh sách ở trên)")
        print("2. Khởi động Ollama: ollama serve")
        print("3. Chạy lại chương trình")
        print()
        return False

# Test
if __name__ == "__main__":
    thanh_cong = kiem_tra_he_thong(yeu_cau_pdf=False)
    
    if thanh_cong:
        print("\n🎉 Có thể chạy JARVIS ngay!")
    else:
        print("\n⛔ Chưa thể chạy JARVIS. Vui lòng sửa các lỗi trên.")
        sys.exit(1)