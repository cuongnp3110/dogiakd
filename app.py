import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import os
import sys

# Thêm thư mục exe vào sys.path để tìm pywinauto/comtypes khi chạy từ exe
if getattr(sys, 'frozen', False):
    sys.path.insert(0, os.path.dirname(sys.executable))

import subprocess
import shutil
import zipfile
import tempfile
import configparser

import helper.functions as fn
from helper import ui
from helper.functions import (
    get_app_dir, VERSION, _parse_ver,
    fetch_customer_list, get_customer_completions,
    CHI_NHANH_MAP,
)

from tabs import farm, agency, customer_gr, so_phu, supplement


# ==================== Cập nhật phần mềm ====================
def update_app():
    """Kiểm tra và tải bản cập nhật từ shared folder"""

    progress_win = tk.Toplevel(root)
    progress_win.title("Cập nhật phần mềm")
    progress_win.resizable(False, False)
    progress_win.configure(bg=ui.SURFACE)
    progress_win.transient(root)
    progress_win.grab_set()
    progress_win.update_idletasks()
    ui.center_on(progress_win, root, ui.px(420), ui.px(130))

    lbl_progress = ui.label(progress_win, "Đang kiểm tra phiên bản...")
    lbl_progress.pack(fill=tk.X, padx=ui.px(20), pady=(ui.px(22), ui.px(10)))

    progress_bar = ttk.Progressbar(progress_win, mode="determinate", style="Brand.Horizontal.TProgressbar")
    progress_bar.pack(fill=tk.X, padx=ui.px(20), pady=(0, ui.px(8)))

    lbl_percent = ui.label(progress_win, "0%", fg=ui.MUTED, font=ui.FONT_SMALL)
    lbl_percent.pack(fill=tk.X, padx=ui.px(20))
    progress_win.update()

    def _set_progress(text, value):
        lbl_progress.config(text=text)
        progress_bar["value"] = value
        lbl_percent.config(text=f"{int(value)}%")
        progress_win.update()

    try:
        config = configparser.ConfigParser()
        config.read(os.path.join(get_app_dir(), "config.ini"))
        share_path = config.get("UPDATE", "share", fallback=r"\\172.0.1.103\kinhdoanh\DoGiaKD_Source")
        share_pass = config.get("UPDATE", "password", fallback="")

        print(f"[UPDATE] VERSION hiện tại: {VERSION}")
        print(f"[UPDATE] Share path: {share_path}")

        version_file = os.path.join(share_path, "version.txt")
        print(f"[UPDATE] Version file: {version_file}")
        _set_progress("Đang kết nối server...", 5)

        if not os.path.exists(version_file):
            print(f"[UPDATE] Không thấy version.txt, thử net use...")
            try:
                parts = share_path.strip("\\").split("\\")
                net_share = "\\\\" + parts[0] + "\\" + parts[1] if len(parts) >= 2 else share_path
                print(f"[UPDATE] net use \"{net_share}\"")
                result = subprocess.run(
                    f'net use "{net_share}" "{share_pass}" /persistent:no',
                    shell=True, capture_output=True, timeout=10, text=True)
                print(f"[UPDATE] net use stdout: {result.stdout.strip()}")
                print(f"[UPDATE] net use stderr: {result.stderr.strip()}")
                print(f"[UPDATE] net use returncode: {result.returncode}")
            except Exception as e:
                print(f"[UPDATE] net use exception: {e}")
        else:
            print(f"[UPDATE] version.txt tìm thấy OK")

        _set_progress("Đang kiểm tra phiên bản...", 15)

        if not os.path.exists(version_file):
            print(f"[UPDATE] LỖI: Vẫn không thấy version.txt")
            progress_win.destroy()
            messagebox.showerror("Lỗi", f"Không thể kết nối server cập nhật:\n{share_path}")
            return

        with open(version_file, "r", encoding="utf-8-sig") as f:
            latest_version = f.read().strip()
        print(f"[UPDATE] Phiên bản mới nhất trên server: {repr(latest_version)}")
        print(f"[UPDATE] Phiên bản hiện tại: {repr(VERSION)}")

        if _parse_ver(latest_version) <= _parse_ver(VERSION):
            print(f"[UPDATE] Đang dùng bản mới nhất, không cần cập nhật")
            progress_win.destroy()
            messagebox.showinfo("Cập nhật", f"Bạn đang dùng phiên bản mới nhất ({VERSION})")
            return

        _set_progress(f"Tìm thấy phiên bản mới: {latest_version}", 20)

        ver_parts = latest_version.split(".")
        zip_candidates = [
            "DoGiaKD.zip",
            f"DoGiaKD_v{latest_version}.zip",
            f"DoGiaKD_v{'.'.join(ver_parts[:2])}.zip" if len(ver_parts) >= 2 else None,
            f"DoGiaKD_v{ver_parts[0]}.zip" if ver_parts else None,
        ]
        zip_file = None
        for name in zip_candidates:
            if name is None:
                continue
            candidate = os.path.join(share_path, name)
            exists = os.path.exists(candidate)
            print(f"[UPDATE] Thử tìm: {candidate} -> {exists}")
            if exists:
                zip_file = candidate
                break
        if not zip_file:
            print(f"[UPDATE] LỖI: Không tìm thấy file zip")
            progress_win.destroy()
            messagebox.showerror("Lỗi", "Không tìm thấy file cập nhật trên server")
            return

        zip_size = os.path.getsize(zip_file)
        print(f"[UPDATE] Tìm thấy zip: {zip_file} ({zip_size / 1024 / 1024:.1f} MB)")
        _set_progress(f"Đang tải ({zip_size / 1024 / 1024:.1f} MB)...", 25)

        app_dir = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else get_app_dir()
        temp_dir = os.path.join(tempfile.gettempdir(), "DoGiaKD_update")
        print(f"[UPDATE] App dir: {app_dir}")
        print(f"[UPDATE] Temp dir: {temp_dir}")

        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
        os.makedirs(temp_dir, exist_ok=True)

        print(f"[UPDATE] Đang copy zip...")
        temp_zip = os.path.join(temp_dir, "DoGiaKD.zip")
        copied = 0
        chunk_size = 1024 * 256
        with open(zip_file, "rb") as src, open(temp_zip, "wb") as dst:
            while True:
                chunk = src.read(chunk_size)
                if not chunk:
                    break
                dst.write(chunk)
                copied += len(chunk)
                pct = 25 + int((copied / zip_size) * 55)
                _set_progress(
                    f"Đang tải: {copied / 1024 / 1024:.1f} / {zip_size / 1024 / 1024:.1f} MB",
                    min(pct, 80))
        print(f"[UPDATE] Copy xong: {temp_zip} ({os.path.getsize(temp_zip) / 1024 / 1024:.1f} MB)")

        _set_progress("Đang giải nén...", 85)

        extract_dir = os.path.join(temp_dir, "extracted")
        if os.path.exists(extract_dir):
            shutil.rmtree(extract_dir, ignore_errors=True)
        with zipfile.ZipFile(temp_zip, "r") as zf:
            zf.extractall(extract_dir)
        print(f"[UPDATE] Giải nén xong: {extract_dir}")

        src_dir = extract_dir
        sub = os.path.join(extract_dir, "DoGiaKD")
        if os.path.isdir(sub):
            src_dir = sub

        _set_progress("Đang chuẩn bị cập nhật...", 90)

        # Tạo batch script để thay thế file sau khi app tắt
        pid = os.getpid()
        exe_path = sys.executable if getattr(sys, 'frozen', False) else ""
        bat_path = os.path.join(temp_dir, "do_update.bat")

        bat_content = f'''@echo off
chcp 65001 >nul
echo Đang chờ ứng dụng đóng...

:wait_loop
tasklist /FI "PID eq {pid}" 2>NUL | find /I "{pid}" >NUL
if not errorlevel 1 (
    timeout /t 1 /nobreak >nul
    goto wait_loop
)

echo Đang cập nhật file...
xcopy /E /Y /Q "{src_dir}\\*" "{app_dir}\\"
if errorlevel 1 (
    echo Cập nhật thất bại!
    pause
    exit /b 1
)

echo Cập nhật thành công!
'''
        if exe_path:
            bat_content += f'start "" "{exe_path}"\n'
        bat_content += f'''
rd /S /Q "{extract_dir}" 2>nul
del /Q "{temp_zip}" 2>nul
(goto) 2>nul & del "%~f0"
'''

        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(bat_content)

        print(f"[UPDATE] Batch script: {bat_path}")

        _set_progress(f"Cập nhật phiên bản {latest_version} – đang khởi động lại...", 100)
        progress_win.update()
        import time
        time.sleep(0.5)
        progress_win.destroy()

        confirm = messagebox.askyesno(
            "Cập nhật",
            f"Đã tải xong phiên bản {latest_version}.\n\n"
            "Ứng dụng sẽ đóng và tự khởi động lại.\nBạn có muốn tiếp tục?")
        if not confirm:
            shutil.rmtree(temp_dir, ignore_errors=True)
            return

        # Chạy batch script rồi tắt app
        subprocess.Popen(
            f'cmd /c "{bat_path}"',
            shell=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        root.destroy()
        sys.exit(0)

    except Exception as ex:
        print(f"[UPDATE] EXCEPTION: {ex}")
        import traceback
        traceback.print_exc()
        try:
            progress_win.destroy()
        except Exception:
            pass
        messagebox.showerror("Lỗi", f"Cập nhật thất bại:\n{ex}")


# ==================== Giao diện ====================
ui.init_dpi()
if not getattr(sys, 'frozen', False):
    # Chạy bằng python app.py: tách khỏi nhóm Python để taskbar dùng logo của app.
    # Bản exe đã có icon riêng nên không cần (đặt ID sẽ làm lệch shortcut đã ghim).
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Vemedim.DoGiaKD")
    except Exception:
        pass
root = tk.Tk()
ui.init(root)
root.title("Quản lý đổ giá trực tiếp")
# Không cao / rộng hơn màn hình để dòng trạng thái luôn nhìn thấy
_w = min(ui.px(1360), root.winfo_screenwidth() - ui.px(40))
_h = min(ui.px(900), root.winfo_screenheight() - ui.px(110))
root.geometry(f"{_w}x{_h}+{(root.winfo_screenwidth() - _w) // 2}+{ui.px(20)}")
root.minsize(min(ui.px(960), _w), min(ui.px(600), _h))

_icon_path = os.path.join(get_app_dir(), "logo.ico")
if os.path.exists(_icon_path):
    root.iconbitmap(default=_icon_path)  # default: áp dụng cho cả các cửa sổ con

# ---- Thanh tab ----
tab_bar = tk.Frame(root, bg=ui.SURFACE)
tab_bar.pack(fill=tk.X)
ui.button(tab_bar, "Cập nhật phiên bản", update_app).pack(
    side=tk.RIGHT, padx=(ui.px(12), ui.px(16)), pady=ui.px(8))
ui.label(tab_bar, f"Phiên bản {VERSION}", fg=ui.MUTED, font=ui.FONT_SMALL).pack(side=tk.RIGHT)
tk.Frame(root, bg=ui.BORDER, height=1).pack(fill=tk.X)

TAB_NAMES = {
    "A": "Đổ giá trang trại",
    "B": "Đổ giá đại lý",
    "C": "Đổ giá nhóm KH",
    "D": "SO Phụ",
    "E": "Bổ sung mã SP",
}
frames = {}
tab_buttons = {}
tab_lines = {}
current_tab = None


def switch_tab(tab_name):
    global current_tab
    if current_tab == tab_name:
        return
    if current_tab:
        frames[current_tab].pack_forget()
        tab_buttons[current_tab].state(["!selected"])
        tab_lines[current_tab].config(bg=ui.SURFACE)
    current_tab = tab_name
    frames[tab_name].pack(fill=tk.BOTH, expand=True)
    tab_buttons[tab_name].state(["selected"])
    tab_lines[tab_name].config(bg=ui.BRAND)


for _i, (_key, _text) in enumerate(TAB_NAMES.items()):
    _cell = tk.Frame(tab_bar, bg=ui.SURFACE)
    _cell.pack(side=tk.LEFT, anchor=tk.S, padx=(ui.px(8) if _i == 0 else 0, 0))
    tab_buttons[_key] = ttk.Button(_cell, text=_text, style="Nav.TButton", cursor="hand2",
                                   command=lambda k=_key: switch_tab(k))
    tab_buttons[_key].pack()
    tab_lines[_key] = tk.Frame(_cell, bg=ui.SURFACE, height=ui.px(3))
    tab_lines[_key].pack(fill=tk.X, padx=ui.px(12))
    frames[_key] = tk.Frame(root, bg=ui.BG)

# ---- Build các Tab ----
tab_a = farm.build(root, frames["A"])
tab_b = agency.build(root, frames["B"])
tab_c = customer_gr.build(root, frames["C"])
tab_d = so_phu.build(root, frames["D"])
tab_e = supplement.build(root, frames["E"])
switch_tab("A")

# ---- Global paste (Ctrl+V) ----
def global_paste(event):
    focused = root.focus_get()
    if focused in (tab_a.entry_makh, tab_a.entry_masp, tab_b.entry_so, tab_d.entry_main, tab_d.entry_sub, tab_e.entry_main_e):
        return  # Để Entry xử lý paste bình thường
    if current_tab == "B":
        return tab_b.paste_and_select_b(event)
    if current_tab == "C":
        return tab_c.paste_and_select_c(event)
    if current_tab == "D":
        return tab_d.paste_and_select_sub(event)
    if current_tab == "E":
        return tab_e.paste_and_select_e(event)
    return tab_a.paste_and_select(event)
root.bind("<Control-v>", global_paste)

# Focus vào ô mã KH khi mở app
tab_a.entry_makh.focus_set()

# Tải danh sách KH trong thread sau khi UI sẵn sàng
def _init_load():
    tab_a.show_loading("Đang tải danh sách khách hàng")
    def _do():
        fetch_customer_list()
        def _done():
            tab_a.hide_loading()
            _default = CHI_NHANH_MAP.get(tab_a.cmb_chinhanh.get(), "")
            tab_a.entry_makh.completions = get_customer_completions(_default)
            tab_a.lbl_status.config(text=f"  Đã tải {len(fn.ALL_CUSTOMERS)} khách hàng")
        root.after(0, _done)
    threading.Thread(target=_do, daemon=True).start()

root.after(100, _init_load)

root.mainloop()
