import os
import zipfile
import sys

def create_windows_package():
    root_dir = os.path.dirname(os.path.abspath(__file__))
    output_filename = "nids_windows.zip"
    output_path = os.path.join(root_dir, output_filename)
    
    exclude_dirs = {
        ".venv",
        "node_modules",
        ".next",
        "__pycache__",
        ".pytest_cache",
        ".git",
        ".idea",
        ".vscode",
    }
    
    exclude_extensions = {".pyc", ".pyo", ".pyd", ".log"}
    
    print(f"Creating lightweight Windows transfer package: {output_filename}...")
    file_count = 0
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for dirpath, dirnames, filenames in os.walk(root_dir):
            dirnames[:] = [d for d in dirnames if d not in exclude_dirs]
            for filename in filenames:
                if filename == output_filename:
                    continue
                _, ext = os.path.splitext(filename)
                if ext.lower() in exclude_extensions:
                    continue
                abs_path = os.path.join(dirpath, filename)
                rel_path = os.path.relpath(abs_path, root_dir)
                zf.write(abs_path, rel_path)
                file_count += 1
                
    size_mb = os.path.getsize(output_path) / (1024 * 1024)
    print(f"Successfully packaged {file_count} files into {output_filename} ({size_mb:.2f} MB)")
    print("Transfer this file to Windows, extract it, and run: node dev.js (or run.bat)")

if __name__ == "__main__":
    create_windows_package()

