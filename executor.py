# -*- coding: utf-8 -*-
"""
LuaRunner — тестовый запуск Lua-скриптов на ПК (вне Roblox).

Вставляешь код в редактор, жмёшь «Запустить» — видишь вывод и ошибки в консоли.
Работают Roblox-подобные вещи: loadstring, game:HttpGet, HttpService,
print/warn, wait, task.wait/spawn/defer.

Роблокс-объекты (Instance.new, Players и т.п.) вне Roblox не существуют —
тестируй чистую Lua-логику и скрипты, которые качают код по loadstring.
"""

import json
import queue
import threading
import time
import tkinter as tk
import urllib.request
from tkinter import filedialog, scrolledtext, ttk

try:
    # Lua 5.1 ближе всего к Luau: в ней есть loadstring, unpack, setfenv
    import lupa.lua51 as lua_module
except ImportError:
    import lupa as lua_module

BANNER = (
    "LuaRunner — тестовый запуск Lua-скриптов на ПК\n"
    "Поддержка: loadstring, game:HttpGet, HttpService, print/warn, wait,\n"
    "task.wait / task.spawn / task.defer\n"
    "Roblox-API (Instance.new и т.п.) вне Roblox не работает.\n"
    + "-" * 62 + "\n"
)


class LuaRunner(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("LuaRunner — тестер Lua-скриптов")
        self.geometry("880x640")
        self.out_queue = queue.Queue()
        self.busy = False

        self.lua = lua_module.LuaRuntime(unpack_returned_tuples=True)
        self._setup_lua()
        self._build_ui()

        self.log(BANNER, "info")
        self.after(80, self._poll_queue)

    # ---------------- Lua-окружение ----------------

    def _setup_lua(self):
        lg = self.lua.globals()
        lg.py_print = self._lua_print
        lg.py_http_get = self.http_get
        lg.py_wait = time.sleep
        lg.py_json_decode = self.json_decode

        self.lua.execute(r"""
            -- на случай Lua новее 5.1
            if not loadstring then loadstring = load end
            if not unpack then unpack = table.unpack end

            -- print/warn как в Roblox: любое число аргументов через пробел
            function print(...)
                local parts = {}
                for i = 1, select('#', ...) do
                    parts[i] = tostring(select(i, ...))
                end
                py_print(table.concat(parts, "  "))
            end

            warn = print

            function wait(seconds)
                py_wait(seconds or 0)
                return seconds or 0
            end

            task = {}
            function task.wait(seconds)
                py_wait(seconds or 0)
                return seconds or 0
            end

            function task.spawn(fn, ...)
                return fn(...)
            end
            task.defer = task.spawn
            task.delay = task.spawn

            game = {}
            function game:GetService(name)
                if name == "HttpService" then
                    return HttpService
                end
                error("Сервис '" .. tostring(name) .. "' не поддерживается вне Roblox", 2)
            end

            function game:HttpGet(url)
                return py_http_get(url)
            end

            HttpService = {}
            function HttpService:GetAsync(url)
                return py_http_get(url)
            end

            function HttpService:JSONDecode(text)
                return py_json_decode(text)
            end
        """)

    def _lua_print(self, text):
        # из рабочего потока кладём только в очередь — GUI трогаем в главном потоке
        self.out_queue.put(("info", str(text) + "\n"))

    def http_get(self, url):
        req = urllib.request.Request(url, headers={"User-Agent": "LuaRunner/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            return data.decode("cp1251", errors="replace")

    def json_decode(self, text):
        return self.lua.table_from(json.loads(text))

    # ---------------- Интерфейс ----------------

    def _build_ui(self):
        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=6)

        self.run_btn = ttk.Button(top, text="Запустить", command=self.run_script)
        self.run_btn.pack(side="left")

        ttk.Button(top, text="Загрузить из файла", command=self.load_file).pack(side="left", padx=6)
        ttk.Button(top, text="Очистить консоль", command=self.clear_out).pack(side="left")

        ttk.Label(self, text="Код скрипта:").pack(anchor="w", padx=8)
        self.editor = tk.Text(self, font=("Consolas", 11), undo=True, wrap="none", height=14)
        self.editor.pack(fill="both", expand=True, padx=8)

        ttk.Label(self, text="Консоль вывода:").pack(anchor="w", padx=8, pady=(6, 0))
        self.out = scrolledtext.ScrolledText(self, font=("Consolas", 11), wrap="word", height=12)
        self.out.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.out.tag_configure("info", foreground="#1a1a1a")
        self.out.tag_configure("err", foreground="#c0392b")
        self.out.configure(state="disabled")

    def log(self, text, kind="info"):
        self.out.configure(state="normal")
        self.out.insert("end", text, kind)
        self.out.see("end")
        self.out.configure(state="disabled")

    def clear_out(self):
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")
        self.out.configure(state="disabled")

    def load_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("Lua скрипты", "*.lua *.luau"), ("Все файлы", "*.*")]
        )
        if not path:
            return
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", content)

    # ---------------- Запуск ----------------

    def run_script(self):
        if self.busy:
            self.log("[Скрипт ещё выполняется]\n", "err")
            return
        code = self.editor.get("1.0", "end-1c").strip()
        if not code:
            self.log("[Скрипт пустой]\n", "err")
            return
        self.busy = True
        self.run_btn.configure(state="disabled")
        self.log(">>> Запуск скрипта...\n", "info")
        threading.Thread(target=self._worker, args=(code,), daemon=True).start()

    def _worker(self, code):
        try:
            self.lua.execute(code)
            self.out_queue.put(("info", "[Скрипт завершился без ошибок]\n"))
        except Exception as exc:
            self.out_queue.put(("err", "[Ошибка] %s\n" % exc))
        finally:
            self.busy = False
            self.out_queue.put(("__done__", ""))

    def _poll_queue(self):
        try:
            while True:
                kind, text = self.out_queue.get_nowait()
                if kind == "__done__":
                    self.run_btn.configure(state="normal")
                else:
                    self.log(text, kind)
        except queue.Empty:
            pass
        self.after(80, self._poll_queue)


if __name__ == "__main__":
    LuaRunner().mainloop()
