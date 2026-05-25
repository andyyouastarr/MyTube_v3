# MyTube

Небольшое Windows-приложение для скачивания видео или аудио с YouTube для личного использования.

[English version / Английская версия](README.md)

## Скачать

Для обычного использования скачайте последний установщик для Windows:

[Скачать MyTube.exe](https://github.com/andyyouastarr/MyTube_v3/releases/latest/download/MyTube.exe)

Если прямая ссылка не сработала, откройте страницу последнего релиза и скачайте `MyTube.exe` из блока Assets:

[Последний релиз](https://github.com/andyyouastarr/MyTube_v3/releases/latest)

## Исходный код

Скачать весь исходный код ZIP-архивом:

[Скачать исходный код](https://github.com/andyyouastarr/MyTube_v3/archive/refs/heads/main.zip)

Или клонировать репозиторий:

```powershell
git clone https://github.com/andyyouastarr/MyTube_v3.git
cd MyTube_v3
```

## Возможности

- Скачивание видео в лучшем доступном качестве.
- Скачивание только аудио в лучшем доступном качестве.
- Выбор папки сохранения перед каждой загрузкой.
- Графический интерфейс с прогрессом, скоростью и ETA.
- Windows-установщик, в который входят приложение, assets, `ffmpeg` и `deno`.

## Запуск из исходного кода

Установить зависимости:

```powershell
python -m pip install -U -r requirements.txt
```

Запустить UI:

```powershell
python .\ui\app.py
```

Запустить консольную тестовую версию:

```powershell
python .\download_youtube.py
```

## Сборка

Собрать папку Windows-приложения с `MyTube.exe`:

```powershell
python -m pip install -U -r requirements-build.txt
.\scripts\build_exe.ps1
```

Собрать один установочный файл:

```powershell
.\scripts\build_installer.ps1
```

Готовый установщик будет создан здесь:

```text
release\MyTube.exe
```

Для сборки установщика нужен Inno Setup.

## Примечания

Приложение использует `yt-dlp` для скачивания и `ffmpeg` для склейки видео и аудио в высоком качестве. YouTube часто меняет механику отдачи видео, поэтому при сборке из исходного кода важно держать `yt-dlp` обновленным.
