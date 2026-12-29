# LuaRunner — тестер Lua-скриптов на ПК

Мини-программа под Windows: запускаешь exe, вставляешь скрипт (в том числе
через `loadstring(game:HttpGet(...))`), жмёшь «Запустить» и смотришь вывод.
Roblox для этого не нужен.

## Как собрать exe через GitHub Actions

1. Создай репозиторий на GitHub (например, `luarunner`).
2. Загрузи в него файлы так, чтобы структура была такой:

   ```
   executor.py
   requirements.txt
   .github/workflows/build.yml
   ```

3. Открой вкладку **Actions** → выбери workflow **Build EXE** → **Run workflow**.
   (Он также запустится сам после каждого push.)
4. Когда сборка закончится (2–4 минуты), открой её, внизу в разделе
   **Artifacts** скачай **LuaRunner** — там будет готовый `LuaRunner.exe`.
5. Запусти exe. Появится окно: редактор кода сверху, консоль снизу.

## Как проверить локально без сборки

Нужен установленный Python:

```
pip install lupa
python executor.py
```

## Что работает, что нет

Работает:

- чистая Lua-логика: переменные, функции, таблицы, циклы, math, string и т.д.;
- `loadstring(...)(...)`;
- `game:HttpGet("url")` и `HttpService:GetAsync(url)` — скачивание текста по ссылке;
- `HttpService:JSONDecode(text)`;
- `print`, `warn`, `wait`, `task.wait`, `task.spawn/defer`.

Не работает (вне Roblox их физически нет):

- `Instance.new`, Players, workspace, RemoteEvent, FireServer и прочий
  Roblox-объектный API;
- скрипты, которые рисуют GUI в игре или дергают игровые объекты.

## Пример теста

Вставь в редактор и запусти:

```lua
print("привет из LuaRunner")

local f = loadstring("return 2 + 2 * 10")
print("результат:", f())

local code = game:HttpGet("https://raw.githubusercontent.com/lua/demo/master/test.lua")
print("скачано байт:", #code)
```

## Важно

Программа исполняет любой код, который ты в неё вставляешь, с правами твоего
аккаунта Windows. Запускай только свой код или код из источников, которым
доверяешь: скрипты с loadstring могут делать на твоём ПК что угодно.
