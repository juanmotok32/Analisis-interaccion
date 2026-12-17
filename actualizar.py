"""Al abrir el analizador revisa si hay una versión nueva en GitHub y ofrece descargarla (git pull)."""
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox


def _git(carpeta, *args, timeout=30):
    r = subprocess.run(["git", "-C", str(carpeta), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},   # sin credenciales no se queda esperando
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip() or f"git {args[0]} falló")
    return r.stdout.strip()


def novedades(carpeta):
    """Lista de commits nuevos en GitHub que no están acá ([] si está al día o no se pudo revisar)."""
    try:
        _git(carpeta, "fetch", "--quiet")
        if _git(carpeta, "merge-base", "HEAD", "@{u}") != _git(carpeta, "rev-parse", "HEAD"):
            return []      # hay cambios locales sin subir: mejor no tocar nada
        return [l for l in _git(carpeta, "log", "--format=%s", "HEAD..@{u}").splitlines() if l]
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return []          # sin git, sin internet o no es un repo: sigue igual


def revisar(root, carpeta, log):
    def en_hilo():
        nuevos = novedades(carpeta)
        if nuevos:
            root.after(0, lambda: preguntar(root, carpeta, nuevos, log))
    threading.Thread(target=en_hilo, daemon=True).start()


def preguntar(root, carpeta, nuevos, log):
    v = tk.Toplevel(root)
    v.title("Actualización")
    v.configure(bg="#f4f5f9", padx=22, pady=18)
    v.resizable(False, False)
    v.transient(root)
    tk.Label(v, text="Hay una nueva versión disponible", font=("Segoe UI", 13, "bold"), bg="#f4f5f9", fg="#1e1b4b").pack(anchor="w")
    tk.Label(v, text="Cambios:\n" + "\n".join("• " + " ".join(n.split()[:8]) + ("…" if len(n.split()) > 8 else "") for n in nuevos[:8]) + (f"\n… y {len(nuevos) - 8} más" if len(nuevos) > 8 else ""),
             justify="left", wraplength=480, font=("Segoe UI", 9), bg="#f4f5f9", fg="#3d4250").pack(anchor="w", pady=(8, 14))
    fila = tk.Frame(v, bg="#f4f5f9")
    fila.pack(anchor="e")

    def descargar():
        v.destroy()
        try:
            _git(carpeta, "pull", "--ff-only", timeout=120)
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:
            log(f"No se pudo actualizar: {e}", "err")
            messagebox.showerror("No se pudo actualizar", f"{e}\n\nProbá con «git pull» en la carpeta del analizador.", parent=root)
            return
        messagebox.showinfo("Actualizado", "Listo, se descargó la versión nueva. El analizador se reinicia.", parent=root)
        root.destroy()
        os.execv(sys.executable, [sys.executable, *sys.argv])   # arranca de nuevo con el código nuevo

    tk.Button(fila, text="Denegar", font=("Segoe UI", 10), relief="flat", bg="#e9ecf1", padx=16, pady=6,
              cursor="hand2", command=v.destroy).pack(side="left", padx=(0, 10))
    tk.Button(fila, text="Descargar", font=("Segoe UI", 10, "bold"), relief="flat", bg="#2e9d4a", fg="#fff",
              activebackground="#257f3c", activeforeground="#fff", padx=16, pady=6, cursor="hand2", command=descargar).pack(side="left")
    v.grab_set()
