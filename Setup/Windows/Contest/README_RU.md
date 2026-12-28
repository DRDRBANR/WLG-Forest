# Конкурсная сборка Win64

Игроку достаточно [готового архива](https://github.com/DRDRBANR/WLG-Forest/releases/download/v1.0.0/WLG-Forest-Windows.zip). Распакуйте его и откройте WLGForest.exe.

## Повторная сборка для разработчика

Используется установленный Unreal Engine 5.9 с поддержкой Win64 и шаблонами персонажей, Visual Studio 2022 с инструментами C++ и Windows SDK. Проект собирается в отдельной папке Local. Движок и модуль NVIDIA не пересобираются. В этом варианте карта L_Story использует DirectX 11 и штатный лес Unreal.

Выполните из корня проекта в PowerShell.

```powershell
git lfs pull origin
.\WLG-UE.cmd --status
.\WLG-UE.cmd --python Setup\Windows\Contest\package_player.py
```

Если UE установлен в другом месте, после имени скрипта укажите `--engine "D:\Epic Games\UE_5.9"`. Нужна папка, содержащая Engine и Templates. Путь к ZIP выводится в конце. Скрипт не загружает файлы на GitHub.

Для проверки извлеките архив за пределами исходного проекта. Запустите корневой EXE через общую очередь. В журнале ожидаются `WLG_RECORDINGS indexed=125`, `WLG_STORY cues=16`, у сушилки `VO_12b voiced=1`. При тесте со звуком не используйте режим benchmark, он выключает звуковое устройство.
