from __future__ import annotations

import queue
import re
import sys
import threading
import ctypes
from collections import deque
from pathlib import Path
from tkinter import Canvas, Entry, Label, StringVar, TclError, Tk, Toplevel, filedialog, messagebox, ttk

from PIL import Image, ImageDraw, ImageFilter, ImageTk

def app_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))

    return Path(__file__).resolve().parents[1]


PROJECT_ROOT = app_base_dir()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from download_youtube import download_audio, download_video, installed_yt_dlp_version  # noqa: E402


ASSET_DIR = PROJECT_ROOT / "ui" / "assets"
APP_ICON = ASSET_DIR / "app_icon.ico"
SPLASH_BG = ASSET_DIR / "splash_bg.png"
SPLASH_LOGO = ASSET_DIR / "splash_logo.png"
ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*m")
PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)%")
WM_SETICON = 0x0080
ICON_SMALL = 0
ICON_BIG = 1
ICON_SMALL2 = 2
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
SM_CXICON = 11
SM_CYICON = 12
SM_CXSMICON = 49
SM_CYSMICON = 50


def set_windows_app_id() -> None:
    if sys.platform != "win32":
        return

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MyTube.Downloader")
    except Exception:
        pass


class DownloaderApp:
    def __init__(self) -> None:
        set_windows_app_id()

        self.root = Tk()
        self.root.title("My Tube")
        self.root.geometry("760x500")
        self.root.minsize(680, 460)
        self.root.configure(bg="#13070a")

        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.url_var = StringVar()
        self.status_var = StringVar(value="Готово к загрузке")
        self.progress_var = StringVar(value="")
        self.is_downloading = False
        self.active_mode = "video"

        self.bg_image: ImageTk.PhotoImage | None = None
        self.logo_image: ImageTk.PhotoImage | None = None
        self.app_icon_image: ImageTk.PhotoImage | None = None
        self.app_icon_handles: list[int] = []

        self._set_window_icon(self.root)

        self._configure_styles()
        self._build_main_window()
        self._poll_events()

    def run(self) -> None:
        self.root.withdraw()
        self._show_splash()
        self.root.mainloop()

    def _show_splash(self) -> None:
        splash = Toplevel(self.root)
        splash.overrideredirect(True)
        splash.configure(bg="#13070a")

        width, height = 520, 360
        x = (splash.winfo_screenwidth() - width) // 2
        y = (splash.winfo_screenheight() - height) // 2
        splash.geometry(f"{width}x{height}+{x}+{y}")

        self._set_window_icon(splash)

        canvas = Canvas(splash, width=width, height=height, highlightthickness=0, bg="#13070a")
        canvas.pack(fill="both", expand=True)

        splash_image = self._make_splash_image(width, height)
        canvas.image = splash_image
        canvas.create_image(0, 0, anchor="nw", image=splash_image)

        splash.after(1000, lambda: self._finish_splash(splash))

    def _finish_splash(self, splash: Toplevel) -> None:
        splash.destroy()
        self.root.deiconify()
        self._set_window_icon(self.root)
        self.root.lift()
        self.root.focus_force()

    def _make_splash_image(self, width: int, height: int) -> ImageTk.PhotoImage:
        bg = Image.open(SPLASH_BG).convert("RGB").resize((width, height), Image.LANCZOS)
        overlay = Image.new("RGBA", (width, height), (58, 8, 18, 86))
        image = Image.alpha_composite(bg.convert("RGBA"), overlay)

        logo_size = 150
        logo = Image.open(SPLASH_LOGO).convert("RGBA").resize((logo_size, logo_size), Image.LANCZOS)
        logo = self._remove_edge_background(logo)
        image.alpha_composite(logo, ((width - logo_size) // 2, 72))

        draw = ImageDraw.Draw(image)
        draw.text((width // 2, 250), "My Tube", anchor="mm", fill=(255, 240, 244), font_size=28)
        draw.text((width // 2, 286), "Video downloader", anchor="mm", fill=(230, 190, 200), font_size=14)
        return ImageTk.PhotoImage(image)

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            "Red.Horizontal.TProgressbar",
            troughcolor="#2a1118",
            background="#ff4769",
            bordercolor="#2a1118",
            lightcolor="#ff7890",
            darkcolor="#cf2447",
            thickness=10,
        )

    def _build_main_window(self) -> None:
        self.canvas = Canvas(self.root, highlightthickness=0, bg="#13070a")
        self.canvas.pack(fill="both", expand=True)

        self.content = self.canvas.create_window(0, 0, anchor="nw")
        self.root.bind("<Configure>", self._render_layout)

        self.card = Canvas(self.canvas, highlightthickness=0, bg="#13070a")
        self.canvas.itemconfigure(self.content, window=self.card)

        self.logo_label = Label(self.card, bg="#250d14")
        self.title_label = Label(
            self.card,
            text="My Tube",
            font=("Segoe UI Variable Display", 26, "bold"),
            fg="#fff6f8",
            bg="#250d14",
            anchor="w",
        )
        self.subtitle_label = Label(
            self.card,
            text="Быстрое скачивание YouTube-видео в лучшем доступном качестве",
            font=("Segoe UI", 11),
            fg="#d8b9c0",
            bg="#250d14",
            anchor="nw",
            justify="left",
        )
        self.url_entry = Entry(
            self.card,
            textvariable=self.url_var,
            font=("Segoe UI", 12),
            fg="#fff8fa",
            bg="#32151d",
            insertbackground="#fff8fa",
            relief="flat",
            borderwidth=0,
        )
        self.url_entry.insert(0, "")
        self._bind_entry_shortcuts(self.url_entry)
        self.root.bind_all("<Control-KeyPress>", self._handle_control_shortcut, add="+")

        self.download_button = Label(
            self.card,
            text="Скачать видео",
            font=("Segoe UI", 12, "bold"),
            fg="#fff8fa",
            bg="#bd1f43",
            cursor="hand2",
            padx=18,
            pady=10,
        )
        self.download_button.bind("<Button-1>", lambda _event: self._start_download("video"))
        self.download_button.bind("<Enter>", lambda _event: self._hover_button(self.download_button, "#d72b50"))
        self.download_button.bind("<Leave>", lambda _event: self._restore_button_colors())

        self.audio_button = Label(
            self.card,
            text="Скачать только аудио",
            font=("Segoe UI", 11, "bold"),
            fg="#fff8fa",
            bg="#6f1b31",
            cursor="hand2",
            padx=18,
            pady=10,
        )
        self.audio_button.bind("<Button-1>", lambda _event: self._start_download("audio"))
        self.audio_button.bind("<Enter>", lambda _event: self._hover_button(self.audio_button, "#8e2540"))
        self.audio_button.bind("<Leave>", lambda _event: self._restore_button_colors())

        self.status_label = Label(
            self.card,
            textvariable=self.status_var,
            font=("Segoe UI", 10),
            fg="#f4d6dc",
            bg="#250d14",
            anchor="w",
        )
        self.progress_label = Label(
            self.card,
            textvariable=self.progress_var,
            font=("Segoe UI", 10),
            fg="#bfa0a8",
            bg="#250d14",
            anchor="e",
        )
        self.progress = ttk.Progressbar(
            self.card,
            style="Red.Horizontal.TProgressbar",
            mode="determinate",
            maximum=100,
            value=0,
        )

        for widget in (
            self.logo_label,
            self.title_label,
            self.subtitle_label,
            self.url_entry,
            self.download_button,
            self.audio_button,
            self.status_label,
            self.progress_label,
            self.progress,
        ):
            widget.place(x=0, y=0)

        self._load_logo()
        self._set_initial_note()

    def _render_layout(self, _event=None) -> None:
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        if width <= 1 or height <= 1:
            return

        self.bg_image = self._make_main_background(width, height)
        self.canvas.delete("bg")
        self.canvas.create_image(0, 0, anchor="nw", image=self.bg_image, tags="bg")
        self.canvas.tag_lower("bg")

        card_width = min(620, width - 56)
        card_height = 310
        card_x = (width - card_width) // 2
        card_y = max(64, (height - card_height) // 2)
        self.canvas.coords(self.content, card_x, card_y)
        self.card.configure(width=card_width, height=card_height, bg="#250d14")

        padding = 34
        self.logo_label.place(x=padding, y=32, width=72, height=72)
        self.title_label.place(x=padding + 92, y=34, width=card_width - padding * 2 - 92, height=34)
        subtitle_width = card_width - padding * 2 - 92
        self.subtitle_label.configure(wraplength=subtitle_width)
        self.subtitle_label.place(x=padding + 92, y=72, width=subtitle_width, height=44)

        input_y = 132
        self.url_entry.place(x=padding, y=input_y, width=card_width - padding * 2, height=44)

        button_y = 194
        button_gap = 12
        audio_button_width = 190
        video_button_width = 150
        self.audio_button.place(x=card_width - padding - audio_button_width, y=button_y, width=audio_button_width, height=44)
        self.download_button.place(
            x=card_width - padding - audio_button_width - button_gap - video_button_width,
            y=button_y,
            width=video_button_width,
            height=44,
        )

        status_width = card_width - padding * 2 - video_button_width - audio_button_width - button_gap * 2
        self.status_label.place(x=padding, y=204, width=max(150, status_width), height=24)
        self.progress.place(x=padding, y=260, width=card_width - padding * 2, height=10)
        self.progress_label.place(x=padding, y=276, width=card_width - padding * 2, height=20)

    def _make_main_background(self, width: int, height: int) -> ImageTk.PhotoImage:
        base = Image.open(SPLASH_BG).convert("RGB").resize((width, height), Image.LANCZOS)
        base = base.filter(ImageFilter.GaussianBlur(16))
        image = Image.alpha_composite(base.convert("RGBA"), Image.new("RGBA", (width, height), (16, 5, 8, 178)))

        glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(glow)
        draw.ellipse((width - 300, -130, width + 160, 310), fill=(170, 25, 62, 88))
        draw.ellipse((-180, height - 260, 280, height + 160), fill=(110, 12, 42, 92))
        glow = glow.filter(ImageFilter.GaussianBlur(42))
        image.alpha_composite(glow)

        card_width = min(620, width - 56)
        card_height = 310
        card_x = (width - card_width) // 2
        card_y = max(64, (height - card_height) // 2)

        glass = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(glass)
        draw.rounded_rectangle(
            (card_x, card_y, card_x + card_width, card_y + card_height),
            radius=26,
            fill=(42, 13, 22, 194),
            outline=(255, 196, 210, 44),
            width=1,
        )
        draw.rounded_rectangle(
            (card_x + 1, card_y + 1, card_x + card_width - 1, card_y + 78),
            radius=25,
            fill=(255, 255, 255, 22),
        )
        image.alpha_composite(glass)
        return ImageTk.PhotoImage(image)

    def _load_logo(self) -> None:
        logo = Image.open(SPLASH_LOGO).convert("RGBA").resize((72, 72), Image.LANCZOS)
        self.logo_image = ImageTk.PhotoImage(self._remove_edge_background(logo))
        self.logo_label.configure(image=self.logo_image)

    def _set_window_icon(self, window: Tk | Toplevel) -> None:
        if not APP_ICON.exists():
            return

        try:
            window.iconbitmap(default=str(APP_ICON))
        except TclError:
            pass

        try:
            if self.app_icon_image is None:
                icon = Image.open(APP_ICON).convert("RGBA").resize((256, 256), Image.LANCZOS)
                self.app_icon_image = ImageTk.PhotoImage(icon)
            window.iconphoto(True, self.app_icon_image)
        except Exception:
            pass

        self._set_windows_taskbar_icon(window)

    def _set_windows_taskbar_icon(self, window: Tk | Toplevel) -> None:
        if sys.platform != "win32":
            return

        try:
            window.update_idletasks()
            user32 = ctypes.windll.user32
            hwnd = window.winfo_id()
            parent_hwnd = user32.GetParent(hwnd)
            if parent_hwnd:
                hwnd = parent_hwnd

            icon_path = str(APP_ICON.resolve())
            big_icon = user32.LoadImageW(
                None,
                icon_path,
                IMAGE_ICON,
                user32.GetSystemMetrics(SM_CXICON),
                user32.GetSystemMetrics(SM_CYICON),
                LR_LOADFROMFILE,
            )
            small_icon = user32.LoadImageW(
                None,
                icon_path,
                IMAGE_ICON,
                user32.GetSystemMetrics(SM_CXSMICON),
                user32.GetSystemMetrics(SM_CYSMICON),
                LR_LOADFROMFILE,
            )

            if big_icon:
                self.app_icon_handles.append(big_icon)
                user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, big_icon)
            if small_icon:
                self.app_icon_handles.append(small_icon)
                user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, small_icon)
                user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL2, small_icon)
        except Exception:
            pass

    def _remove_edge_background(self, image: Image.Image) -> Image.Image:
        image = image.convert("RGBA")
        pixels = image.load()
        width, height = image.size
        visited: set[tuple[int, int]] = set()
        pending: deque[tuple[int, int]] = deque()

        for x in range(width):
            pending.append((x, 0))
            pending.append((x, height - 1))
        for y in range(height):
            pending.append((0, y))
            pending.append((width - 1, y))

        def is_background(x: int, y: int) -> bool:
            red, green, blue, alpha = pixels[x, y]
            return alpha > 0 and red > 185 and green > 185 and blue > 185 and max(red, green, blue) - min(red, green, blue) < 45

        while pending:
            x, y = pending.popleft()
            if (x, y) in visited or not (0 <= x < width and 0 <= y < height):
                continue

            visited.add((x, y))
            if not is_background(x, y):
                continue

            pixels[x, y] = (255, 255, 255, 0)
            pending.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))

        return image

    def _bind_entry_shortcuts(self, entry: Entry) -> None:
        bindings = {
            "<Control-c>": self._copy_entry_text,
            "<Control-C>": self._copy_entry_text,
            "<Control-Cyrillic_es>": self._copy_entry_text,
            "<Control-v>": self._paste_entry_text,
            "<Control-V>": self._paste_entry_text,
            "<Control-Cyrillic_em>": self._paste_entry_text,
            "<Control-x>": self._cut_entry_text,
            "<Control-X>": self._cut_entry_text,
            "<Control-Cyrillic_che>": self._cut_entry_text,
            "<Control-a>": self._select_entry_text,
            "<Control-A>": self._select_entry_text,
            "<Control-Cyrillic_ef>": self._select_entry_text,
        }

        for sequence, handler in bindings.items():
            entry.bind(sequence, handler)

        entry.bind("<<Copy>>", self._copy_entry_text)
        entry.bind("<<Paste>>", self._paste_entry_text)
        entry.bind("<<Cut>>", self._cut_entry_text)
        entry.bind("<<SelectAll>>", self._select_entry_text)

    def _handle_control_shortcut(self, event) -> str | None:
        if self.root.focus_get() is not self.url_entry:
            return None

        action = self._shortcut_action(event)
        if action == "copy":
            return self._copy_entry_text()
        if action == "paste":
            return self._paste_entry_text()
        if action == "cut":
            return self._cut_entry_text()
        if action == "select_all":
            return self._select_entry_text()

        return None

    def _shortcut_action(self, event) -> str | None:
        keysym = str(getattr(event, "keysym", "")).lower()
        keycode = getattr(event, "keycode", None)

        if keysym in {"c", "cyrillic_es"} or keycode == 67:
            return "copy"
        if keysym in {"v", "cyrillic_em"} or keycode == 86:
            return "paste"
        if keysym in {"x", "cyrillic_che"} or keycode == 88:
            return "cut"
        if keysym in {"a", "cyrillic_ef"} or keycode == 65:
            return "select_all"

        return None

    def _copy_entry_text(self, _event=None) -> str:
        try:
            text = self.url_entry.selection_get()
        except TclError:
            return "break"

        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        return "break"

    def _cut_entry_text(self, _event=None) -> str:
        try:
            text = self.url_entry.selection_get()
            start = self.url_entry.index("sel.first")
            end = self.url_entry.index("sel.last")
        except TclError:
            return "break"

        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.url_entry.delete(start, end)
        return "break"

    def _paste_entry_text(self, _event=None) -> str:
        try:
            text = self.root.clipboard_get()
        except TclError:
            return "break"

        try:
            start = self.url_entry.index("sel.first")
            end = self.url_entry.index("sel.last")
            self.url_entry.delete(start, end)
        except TclError:
            pass

        self.url_entry.insert("insert", text)
        return "break"

    def _select_entry_text(self, _event=None) -> str:
        self.url_entry.select_range(0, "end")
        self.url_entry.icursor("end")
        return "break"

    def _set_initial_note(self) -> None:
        version = installed_yt_dlp_version()
        if version and version < (2026, 3, 17):
            self.status_var.set("Рекомендуется обновить yt-dlp: python -m pip install -U -r requirements.txt")

    def _start_download(self, mode: str) -> None:
        if self.is_downloading:
            return

        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Нет ссылки", "Вставьте ссылку на YouTube-видео.")
            return

        output_dir = filedialog.askdirectory(parent=self.root, title="Выберите папку для сохранения")
        if not output_dir:
            return

        self.is_downloading = True
        self.active_mode = mode
        self._set_buttons_busy()
        self.progress.configure(value=0, mode="determinate")
        self.progress_var.set("")
        self.status_var.set("Подготовка загрузки...")

        worker = threading.Thread(
            target=self._download_worker,
            args=(url, Path(output_dir), mode),
            daemon=True,
        )
        worker.start()

    def _download_worker(self, url: str, output_dir: Path, mode: str) -> None:
        def progress_callback(status: dict) -> None:
            self.events.put(("progress", status.copy()))

        def status_callback(message: str) -> None:
            self.events.put(("status", message))

        try:
            if mode == "audio":
                download_audio(url, output_dir, progress_callback=progress_callback, status_callback=status_callback)
            else:
                download_video(url, output_dir, progress_callback=progress_callback, status_callback=status_callback)
        except Exception as exc:
            self.events.put(("error", str(exc)))
            return

        self.events.put(("done", {"output_dir": output_dir, "mode": mode}))

    def _poll_events(self) -> None:
        try:
            while True:
                event, payload = self.events.get_nowait()
                self._handle_event(event, payload)
        except queue.Empty:
            pass

        self.root.after(100, self._poll_events)

    def _handle_event(self, event: str, payload: object) -> None:
        if event == "status":
            self.status_var.set(str(payload))
            return

        if event == "progress":
            self._update_progress(payload)
            return

        if event == "done":
            self._finish_download()
            result = payload if isinstance(payload, dict) else {"output_dir": payload, "mode": "video"}
            media_name = "Аудио" if result.get("mode") == "audio" else "Видео"
            self.status_var.set(f"Готово. Сохранено в: {result.get('output_dir')}")
            messagebox.showinfo("Загрузка завершена", f"{media_name} сохранено в:\n{result.get('output_dir')}")
            return

        if event == "error":
            self._finish_download()
            self.status_var.set("Не удалось скачать файл")
            messagebox.showerror("Ошибка загрузки", str(payload))

    def _update_progress(self, payload: object) -> None:
        if not isinstance(payload, dict):
            return

        status = payload.get("status")
        if status == "finished":
            self.status_var.set("Файл скачан. Обработка...")
            self.progress.configure(value=100)
            self.progress_var.set("Обработка файла")
            return

        if status != "downloading":
            return

        total = payload.get("total_bytes") or payload.get("total_bytes_estimate")
        downloaded = payload.get("downloaded_bytes") or 0
        if total:
            self.progress.configure(value=min(100, downloaded / total * 100))

        percent = self._clean_progress_text(payload.get("_percent_str", ""))
        percent_value = self._extract_percent(percent)
        if percent_value is not None:
            self.progress.configure(value=percent_value)

        speed = self._clean_progress_text(payload.get("_speed_str", ""))
        eta = self._clean_progress_text(payload.get("_eta_str", ""))
        text = " | ".join(part for part in (percent, speed, f"ETA {eta}" if eta else "") if part)
        self.progress_var.set(text)
        self.status_var.set("Скачивание...")

    def _clean_progress_text(self, value: object) -> str:
        return ANSI_ESCAPE_RE.sub("", str(value)).strip()

    def _extract_percent(self, value: str) -> float | None:
        match = PERCENT_RE.search(value)
        if not match:
            return None

        return min(100.0, max(0.0, float(match.group(1))))

    def _hover_button(self, button: Label, color: str) -> None:
        if not self.is_downloading:
            button.configure(bg=color)

    def _restore_button_colors(self) -> None:
        if self.is_downloading:
            self._set_buttons_busy()
            return

        self.download_button.configure(bg="#bd1f43")
        self.audio_button.configure(bg="#6f1b31")

    def _set_buttons_busy(self) -> None:
        if self.active_mode == "audio":
            self.download_button.configure(text="Скачать видео", bg="#4e1b28")
            self.audio_button.configure(text="Загрузка...", bg="#73172c")
            return

        self.download_button.configure(text="Загрузка...", bg="#73172c")
        self.audio_button.configure(text="Скачать только аудио", bg="#4e1b28")

    def _finish_download(self) -> None:
        self.is_downloading = False
        self.download_button.configure(text="Скачать видео", bg="#bd1f43")
        self.audio_button.configure(text="Скачать только аудио", bg="#6f1b31")


def main() -> None:
    DownloaderApp().run()


if __name__ == "__main__":
    main()
