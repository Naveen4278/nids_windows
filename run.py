import os
import sys
import time
import subprocess
import webbrowser
import signal

def main():
    root_dir = os.path.dirname(os.path.abspath(__file__))
    is_win = sys.platform.startswith("win")
    
    python_bin = sys.executable
    venv_dir = os.path.join(root_dir, ".venv")
    if os.path.isdir(venv_dir):
        if is_win:
            candidate = os.path.join(venv_dir, "Scripts", "python.exe")
        else:
            candidate = os.path.join(venv_dir, "bin", "python")
        if os.path.isfile(candidate):
            python_bin = candidate
            
    env_file = os.path.join(root_dir, ".env")
    env_example = os.path.join(root_dir, ".env.example")
    if not os.path.exists(env_file) and os.path.exists(env_example):
        with open(env_example, "r") as src, open(env_file, "w") as dst:
            dst.write(src.read())

    print("Enhanced NIDS - Starting Services...")
    print(f"Using Python: {python_bin}")

    backend_cmd = [python_bin, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8080"]
    frontend_cmd = ["npm", "run", "dev"]
    frontend_dir = os.path.join(root_dir, "frontend")

    backend_proc = subprocess.Popen(backend_cmd, cwd=root_dir)
    frontend_proc = subprocess.Popen(frontend_cmd, cwd=frontend_dir, shell=is_win)

    def shutdown(signum, frame):
        print("\nStopping Enhanced NIDS...")
        backend_proc.terminate()
        frontend_proc.terminate()
        backend_proc.wait()
        frontend_proc.wait()
        print("Services stopped.")
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    time.sleep(3)
    try:
        webbrowser.open("http://localhost:3000")
    except Exception:
        pass

    print("\nEnhanced NIDS is running!")
    print("Frontend: http://localhost:3000")
    print("Backend:  http://localhost:8080")
    print("Press Ctrl+C to terminate.")

    while True:
        if backend_proc.poll() is not None:
            frontend_proc.terminate()
            break
        if frontend_proc.poll() is not None:
            backend_proc.terminate()
            break
        time.sleep(1)

if __name__ == "__main__":
    main()

