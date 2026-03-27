import os
import webbrowser
import time
import subprocess
import sys

def run_app():
    # Mở trình duyệt sau 2 giây
    def open_browser():
        time.sleep(2)
        webbrowser.open('http://127.0.0.1:5000')
    
    # Chạy mở trình duyệt trong thread riêng
    import threading
    threading.Thread(target=open_browser).start()
    
    # Chạy ứng dụng Flask
    from app import app
    app.run(debug=False, host='127.0.0.1', port=5000)

if __name__ == '__main__':
    try:
        run_app()
    except KeyboardInterrupt:
        print("\nĐã dừng ứng dụng!")
        sys.exit(0)