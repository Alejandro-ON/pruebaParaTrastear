#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
============================================================
 AUTOCLICKER RÁPIDO
============================================================
 Requisitos:
     pip install pynput

 Uso con interfaz gráfica:
     python autoclicker.py

 Uso sin interfaz (consola):
     python autoclicker.py --nogui --cps 50
     python autoclicker.py --nogui --cps 0 --button right --limit 500

 Hotkeys globales (funcionan aunque la ventana no tenga foco):
     F6  -> activar / desactivar el clicado
     F8  -> salir del programa

 Notas de rendimiento:
   - CPS = 0 significa "sin límite": clica tan rápido como pueda
     el sistema operativo (normalmente 5.000-30.000 CPS reales).
   - Con CPS > 0 se usa un temporizador de alta precisión
     (perf_counter + busy-wait) porque time.sleep() en Windows
     tiene una resolución de ~15 ms y arruinaría la cadencia.
============================================================
"""

import argparse
import platform
import sys
import threading
import time

try:
    from pynput.mouse import Button, Controller as MouseController
    from pynput.keyboard import Key, Listener as KeyboardListener
except ImportError:
    sys.exit("Falta la dependencia. Instálala con:  pip install pynput")

# En Windows subimos la resolución del temporizador del sistema a 1 ms.
if platform.system() == "Windows":
    try:
        import ctypes
        ctypes.windll.winmm.timeBeginPeriod(1)
    except Exception:
        pass


BUTTONS = {
    "left": Button.left,
    "right": Button.right,
    "middle": Button.middle,
}


# ============================================================
#  MOTOR DE CLICADO
# ============================================================
class Clicker(threading.Thread):
    """Hilo dedicado que hace los clicks. Se controla con un Event."""

    def __init__(self):
        super().__init__(daemon=True)
        self.mouse = MouseController()
        self.active = threading.Event()   # True -> clicando
        self.alive = True

        # Parámetros configurables en caliente
        self.interval = 0.01              # segundos entre clicks (0 = máximo)
        self.button = Button.left
        self.clicks_per_event = 1         # 1 = simple, 2 = doble click
        self.limit = 0                    # 0 = infinito
        self.count = 0                    # contador total de clicks

    # ---------- espera de alta precisión ----------
    @staticmethod
    def _precise_wait(target):
        """Espera hasta perf_counter() >= target con error < ~0.2 ms."""
        while True:
            remaining = target - time.perf_counter()
            if remaining <= 0:
                return
            if remaining > 0.0015:
                # Dormimos el grueso, dejando 1 ms de margen
                time.sleep(remaining - 0.001)
            else:
                # Último tramo: busy-wait, cediendo CPU al planificador
                for _ in range(60):
                    if time.perf_counter() >= target:
                        return

    # ---------- bucle principal ----------
    def run(self):
        while self.alive:
            self.active.wait()            # bloquea hasta que se active
            if not self.alive:
                break

            session_clicks = 0
            next_t = time.perf_counter()

            while self.active.is_set() and self.alive:
                self.mouse.click(self.button, self.clicks_per_event)
                self.count += self.clicks_per_event
                session_clicks += self.clicks_per_event

                if self.limit and session_clicks >= self.limit:
                    self.active.clear()
                    break

                if self.interval <= 0:
                    continue              # velocidad máxima, sin esperas

                next_t += self.interval
                now = time.perf_counter()
                if next_t <= now:
                    next_t = now          # no acumular retraso si vamos justos
                else:
                    self._precise_wait(next_t)

    # ---------- control ----------
    def toggle(self):
        if self.active.is_set():
            self.active.clear()
        else:
            self.active.set()
        return self.active.is_set()

    def stop(self):
        self.alive = False
        self.active.set()                 # desbloquea el wait() para salir


# ============================================================
#  ESCUCHA DE HOTKEYS
# ============================================================
def start_hotkeys(on_toggle, on_quit, toggle_key=Key.f6, quit_key=Key.f8):
    def on_press(key):
        if key == toggle_key:
            on_toggle()
        elif key == quit_key:
            on_quit()
            return False                  # detiene el listener
    listener = KeyboardListener(on_press=on_press)
    listener.daemon = True
    listener.start()
    return listener


# ============================================================
#  MODO CONSOLA
# ============================================================
def run_console(args):
    clicker = Clicker()
    clicker.interval = 0.0 if args.cps <= 0 else 1.0 / args.cps
    clicker.button = BUTTONS[args.button]
    clicker.clicks_per_event = 2 if args.double else 1
    clicker.limit = args.limit
    clicker.start()

    stop_flag = threading.Event()

    def toggle():
        state = clicker.toggle()
        print(f"[{'ON ' if state else 'OFF'}]  clicks totales: {clicker.count}")

    def quit_app():
        stop_flag.set()

    start_hotkeys(toggle, quit_app)

    velocidad = "MÁXIMA" if args.cps <= 0 else f"{args.cps} CPS"
    print("=" * 46)
    print(f"  Autoclicker listo  |  velocidad: {velocidad}")
    print(f"  Botón: {args.button}  |  Límite: {args.limit or 'sin límite'}")
    print("  F6 = activar/desactivar     F8 = salir")
    print("=" * 46)

    try:
        while not stop_flag.is_set():
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        clicker.stop()
        print(f"\nSaliendo. Clicks totales: {clicker.count}")


# ============================================================
#  MODO GRÁFICO
# ============================================================
def run_gui():
    import tkinter as tk

    BG      = "#16181d"
    PANEL   = "#1e2128"
    FG      = "#e6e8ee"
    MUTED   = "#8b91a1"
    ACCENT  = "#5aa9ff"
    GREEN   = "#3ddc84"
    RED     = "#ff5f56"

    clicker = Clicker()
    clicker.start()

    root = tk.Tk()
    root.title("Autoclicker")
    root.configure(bg=BG)
    root.resizable(False, False)

    def label(parent, text, **kw):
        return tk.Label(parent, text=text, bg=kw.pop("bg", BG),
                        fg=kw.pop("fg", MUTED), font=kw.pop("font",
                        ("Segoe UI", 9)), **kw)

    def entry(parent, var, width=8):
        return tk.Entry(parent, textvariable=var, width=width, bg=PANEL,
                        fg=FG, insertbackground=FG, relief="flat",
                        justify="center", font=("Consolas", 11),
                        highlightthickness=1, highlightbackground="#2c313c",
                        highlightcolor=ACCENT)

    wrap = tk.Frame(root, bg=BG, padx=18, pady=16)
    wrap.pack()

    tk.Label(wrap, text="AUTOCLICKER", bg=BG, fg=FG,
             font=("Segoe UI Semibold", 15)).grid(row=0, column=0,
             columnspan=2, pady=(0, 2))
    label(wrap, "F6 activar/desactivar  ·  F8 salir").grid(
        row=1, column=0, columnspan=2, pady=(0, 14))

    # --- velocidad ---
    cps_var = tk.StringVar(value="20")
    label(wrap, "Clicks por segundo  (0 = máximo)").grid(
        row=2, column=0, sticky="w", pady=4)
    entry(wrap, cps_var).grid(row=2, column=1, sticky="e", pady=4)

    # --- botón del ratón ---
    btn_var = tk.StringVar(value="left")
    label(wrap, "Botón del ratón").grid(row=3, column=0, sticky="w", pady=4)
    btn_menu = tk.OptionMenu(wrap, btn_var, "left", "right", "middle")
    btn_menu.configure(bg=PANEL, fg=FG, activebackground=ACCENT, relief="flat",
                       highlightthickness=0, width=7, font=("Segoe UI", 9))
    btn_menu["menu"].configure(bg=PANEL, fg=FG)
    btn_menu.grid(row=3, column=1, sticky="e", pady=4)

    # --- doble click ---
    dbl_var = tk.BooleanVar(value=False)
    tk.Checkbutton(wrap, text="Doble click", variable=dbl_var, bg=BG, fg=MUTED,
                   selectcolor=PANEL, activebackground=BG, activeforeground=FG,
                   relief="flat", highlightthickness=0,
                   font=("Segoe UI", 9)).grid(row=4, column=0, sticky="w",
                   pady=4)

    # --- límite ---
    lim_var = tk.StringVar(value="0")
    label(wrap, "Límite de clicks (0 = ∞)").grid(row=5, column=0,
                                                 sticky="w", pady=4)
    entry(wrap, lim_var).grid(row=5, column=1, sticky="e", pady=4)

    # --- estado ---
    status = tk.Label(wrap, text="DETENIDO", bg=BG, fg=RED,
                      font=("Segoe UI Semibold", 13))
    status.grid(row=6, column=0, columnspan=2, pady=(14, 0))

    counter = label(wrap, "0 clicks")
    counter.grid(row=7, column=0, columnspan=2, pady=(0, 10))

    def apply_settings():
        """Lee los campos y los aplica al motor. Devuelve True si son válidos."""
        try:
            cps = float(cps_var.get().replace(",", "."))
            lim = int(lim_var.get())
        except ValueError:
            status.config(text="VALORES INVÁLIDOS", fg=RED)
            return False
        clicker.interval = 0.0 if cps <= 0 else 1.0 / cps
        clicker.button = BUTTONS[btn_var.get()]
        clicker.clicks_per_event = 2 if dbl_var.get() else 1
        clicker.limit = max(0, lim)
        return True

    def toggle():
        if not clicker.active.is_set():
            if not apply_settings():
                return
        clicker.toggle()

    toggle_btn = tk.Button(wrap, text="INICIAR  (F6)", command=toggle,
                           bg=ACCENT, fg="#0d1117", relief="flat",
                           font=("Segoe UI Semibold", 10), pady=7,
                           activebackground="#7dbcff", cursor="hand2")
    toggle_btn.grid(row=8, column=0, columnspan=2, sticky="ew")

    # Refresco de la UI (el hotkey corre en otro hilo, así que solo sondeamos)
    def refresh():
        on = clicker.active.is_set()
        status.config(text="CLICANDO" if on else "DETENIDO",
                      fg=GREEN if on else RED)
        toggle_btn.config(text="PARAR  (F6)" if on else "INICIAR  (F6)")
        counter.config(text=f"{clicker.count} clicks")
        root.after(60, refresh)

    def quit_app():
        clicker.stop()
        root.quit()

    start_hotkeys(lambda: root.after(0, toggle), lambda: root.after(0, quit_app))
    root.protocol("WM_DELETE_WINDOW", quit_app)
    refresh()
    root.mainloop()


# ============================================================
#  ENTRADA
# ============================================================
def main():
    p = argparse.ArgumentParser(description="Autoclicker rápido v1")
    p.add_argument("--nogui", action="store_true", help="modo consola")
    p.add_argument("--cps", type=float, default=20,
                   help="clicks por segundo (0 = velocidad máxima)")
    p.add_argument("--button", choices=list(BUTTONS), default="left")
    p.add_argument("--double", action="store_true", help="doble click")
    p.add_argument("--limit", type=int, default=0,
                   help="parar tras N clicks (0 = infinito)")
    args = p.parse_args()

    if args.nogui:
        run_console(args)
    else:
        run_gui()


if __name__ == "__main__":
    main()
