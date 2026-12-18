import logging
import os
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

try:
    from winotify import Notification
    HAS_WINOTIFY = True
except ImportError:
    HAS_WINOTIFY = False

logger = logging.getLogger(__name__)


def _open_path(path: Path) -> None:
    try:
        os.startfile(path)  # Windows
    except Exception as exc:
        logger.warning(f"Não foi possível abrir {path}: {exc}")


def notify_user(
    title: str,
    message: str,
    downloads_folder: Path,
    log_file: Path,
    icon_file: Path | None = None,
) -> None:
    """Exibe toast nativo com ícone/ação; se falhar, abre um card Tkinter estilizado."""
    if HAS_WINOTIFY:
        try:
            toast = Notification(
                app_id="Limpador de Duplicatas",
                title=title,
                msg=message,
                icon=str(icon_file) if icon_file and icon_file.exists() else "",
            )
            toast.add_actions(label="Abrir _Review", launch=str(downloads_folder / "_Review"))
            toast.add_actions(label="Ver log", launch=str(log_file))
            toast.show()
            return
        except Exception as exc:
            logger.warning(f"Falha ao exibir toast nativo: {exc}")

    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg="#1E1B2E")

    width, height = 360, 136
    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    x = screen_w - width - 20
    y = screen_h - height - 64
    root.geometry(f"{width}x{height}+{x}+{y}")

    accent = tk.Frame(root, bg="#F472B6", width=6)
    accent.pack(side="left", fill="y")

    body = tk.Frame(root, bg="#1E1B2E", padx=14, pady=12)
    body.pack(side="left", fill="both", expand=True)

    header = tk.Frame(body, bg="#1E1B2E")
    header.pack(fill="x")

    tk.Label(
        header,
        text=title,
        bg="#1E1B2E",
        fg="#FDF2F8",
        font=("Segoe UI", 10, "bold"),
        anchor="w",
    ).pack(side="left")

    tk.Button(
        header,
        text="✕",
        bg="#1E1B2E",
        fg="#F9A8D4",
        activebackground="#312B4A",
        activeforeground="#FFFFFF",
        relief="flat",
        bd=0,
        command=root.destroy,
    ).pack(side="right")

    tk.Label(
        body,
        text=message,
        bg="#1E1B2E",
        fg="#E9D5FF",
        font=("Segoe UI", 9),
        wraplength=310,
        justify="left",
        anchor="w",
    ).pack(fill="x", pady=(6, 10))

    actions = tk.Frame(body, bg="#1E1B2E")
    actions.pack(fill="x")

    tk.Button(
        actions,
        text="Abrir _Review",
        bg="#EC4899",
        fg="#FFFFFF",
        activebackground="#DB2777",
        activeforeground="#FFFFFF",
        relief="flat",
        padx=10,
        pady=3,
        font=("Segoe UI", 8, "bold"),
        command=lambda: (_open_path(downloads_folder / "_Review"), root.destroy()),
    ).pack(side="left", padx=(0, 8))

    tk.Button(
        actions,
        text="Ver log",
        bg="#312B4A",
        fg="#F5D0FE",
        activebackground="#433B63",
        activeforeground="#FFFFFF",
        relief="flat",
        padx=10,
        pady=3,
        font=("Segoe UI", 8),
        command=lambda: (_open_path(log_file), root.destroy()),
    ).pack(side="left")

    root.after(7000, root.destroy)
    root.mainloop()
