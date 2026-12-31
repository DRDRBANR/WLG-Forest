# «За дровами с огоньком» · Windows x64 · v1.0.2

## Играть без сборки

1. [Скачайте WLG-Forest-Windows.zip](https://github.com/DRDRBANR/WLG-Forest/releases/latest/download/WLG-Forest-Windows.zip) из последнего опубликованного выпуска. Для конкретной версии выберите её по тегу в [Releases](https://github.com/DRDRBANR/WLG-Forest/releases). `Code → Download ZIP` содержит исходники.
2. Выберите **Извлечь всё** и укажите новую папку на локальном диске.
3. Откройте **WLGForest.exe** в корне распакованной игры. Оставьте рядом `Engine`, `WLGForest` и `NOTICES.txt`. Игроку не нужны Unreal Editor, Git или компилятор.

## Свои телеканалы

В поставку входят пять клипов WELOVEGAMES и встроенный канал с огнём в камине. В папке с корневым EXE откройте `WLGForest\TV`. Скопируйте туда обычные файлы MP4 без подпапок и ярлыков. Рекомендуются видео H.264 и звук AAC. В `Links.txt` можно добавить прямые ссылки на MP4, каждую с новой строки. Файл сохраняйте в UTF-8, до 64 КиБ.

```text
Зимний день | https://example.org/winter.mp4
https://example.org/snow.mp4
```

Замените примеры своими адресами. Нужен `https://` и путь до файла с расширением `.mp4`. Параметры после `?` допустимы. Страницы видеосервисов не подходят.

Канал 0 — встроенный камин. Дальше идут до 64 каналов суммарно, сначала по именам файлов, затем по порядку ссылок. `06 Зимний день.mp4` отображается как «Зимний день», `02.mp4` — «Видео 2». На диване **E** позволяет сесть и встать, **← / →** или колесо мыши переключают каналы, **T** управляет питанием, **F** раскрывает экран и возвращает в комнату. Список читается при первом переключении. Чтобы обновить его после добавления видео, встаньте, сядьте снова и переключите канал.

## Собрать версию для Windows

Сборка использует установленный **Unreal Engine 5.9**, Win64 **Development**, **DirectX 11** и карту `/Game/WLG_Dusk/Maps/L_Story`. Код игры компилируется отдельно. Пересборка движка и модули NVIDIA не требуются. Параметры рендера заданы в [DefaultEngine.ini](Config/DefaultEngine.ini).

Понадобятся Git for Windows с Git LFS, Visual Studio 2022 с инструментами C++ и Windows SDK, установленная версия UE 5.9 с Win64, встроенным Python, Interchange и шаблонами персонажей. Проверьте наличие `Engine\Build\InstalledBuild.txt` и `Templates\TemplateResources\High\Characters\Content\Mannequins` в одной установке. Используйте рабочую копию нужной ревизии со всеми ресурсами LFS.

Выполняйте блоки по порядку в одном окне PowerShell из корня репозитория. Подставьте свой каталог UE, содержащий `Engine` и `Templates`. `WLG_UE` выбирает Python для общей очереди, а `--engine` передаёт ту же установку обоим скриптам. Без `--engine` они ищут UE в `%USERPROFILE%\Epic Games\UE_5.9`.

```powershell
.\WLG-Team.cmd
git lfs pull origin
if ($LASTEXITCODE -ne 0) { throw 'Проверьте Git LFS' }
$env:WLG_UE = 'D:\Epic Games\UE_5.9'
.\WLG-UE.cmd --status
```

Без сети используйте `.\WLG-Team.cmd --offline` и пропустите загрузку Git LFS только при наличии всех ресурсов на диске.

Соблюдайте [общую очередь Unreal](../../../AGENTS.md). Дождитесь окончания других прогонов. Не меняйте исходники до завершения упаковки.

### 1. Импорт сцен

```powershell
.\WLG-UE.cmd --python Setup\Windows\Contest\stage_loft.py --engine "$env:WLG_UE"
if ($LASTEXITCODE -ne 0) { throw 'Импорт не завершён' }
```

[stage_loft.py](stage_loft.py) создаёт отдельный проект `Local\WLG-Loft-…`, импортирует лофт, портал, дом Джуса и дверь, кота, причал, персонажей, лесопилку и фонарь. Скопируйте путь из последней строки успешного запуска. Проверьте в этой папке `verified.json`, а в `import.log` — `WLG_YARD ready` и `WLG_LOFT_STAGE ready`.

### 2. Сборка и упаковка

```powershell
$loft = Read-Host 'Вставьте путь к папке WLG-Loft-… без кавычек'
if (-not (Test-Path -LiteralPath (Join-Path $loft 'verified.json'))) { throw 'Не найден verified.json' }
.\WLG-UE.cmd --status
.\WLG-UE.cmd --python Setup\Windows\Contest\package_player.py --engine "$env:WLG_UE" --loft "$loft"
if ($LASTEXITCODE -ne 0) { throw 'Не используйте незавершённую сборку' }
```

`--loft` принимает **папку** с манифестом. Без этого аргумента [package_player.py](package_player.py) берёт самый свежий `verified.json` в `Local\WLG-Loft-*`. При расхождении хешей импорт нужно повторить. Для правок только игрового C++ при неизменных ресурсах и импорте достаточно второго этапа.

Скрипт сверяет [StoryAssets.json](../../../Gameplay/Winter/StoryAssets.json), готовит маршрут роя, устанавливает ресурсы персонажа и запускает BuildCookRun с `-build -cook -stage -pak -compressed -archive`. Флаги `-dx11` и `-windowed` относятся к запуску игры. Публикации нет.

В строке `Working folder` указан новый каталог `Local\Player-…`. В нём `Ready\Windows` содержит распакованную игру. Для передачи используйте **WLG-Forest-Windows.zip** из последней строки успешного запуска.

## Проверить перед передачей

- Сверьте `ProjectVersion` в [DefaultGame.ini](Config/DefaultGame.ini), его копии `Local\Player-…\WLGForest\Config\DefaultGame.ini` и номер на заставке. Для финальной v1.0.2 ожидается `1.0.2`.
- Упаковщик проверяет CRC записей ZIP. После прерывания даже существующий ZIP может быть неполным. Отдавайте только архив, путь к которому упаковщик напечатал в конце.
- Звук и графика добавляются **после** BuildCookRun в `WLGForest\Design\Exports`. Для этого набора ожидаются `Voices\Voices.csv`, 135 WAV и 16 файлов `LS_Apartment\Art`, включая `Fireplace.zlib`, изображения меню и шрифты. Из них 120 WAV перечислены в таблицах Voices и Foley, ещё восемь подхватываются только при наличии на диске, семь музыкальных треков — по маске. Пропущенные файлы не влияют на CRC остальных записей.
- В папке WLGForest/TV находятся пять MP4, пустой Links.txt и инструкция. Упаковщик сверяет имена файлов и SHA-256 по [перечню клипов](../../../Design/Exports/LS_Apartment/TV/channels.json). Сами ролики находятся в Git LFS в той же папке, что и перечень. Локальные каналы разработчика в архив не попадают.

### Быстрая проверка состава ZIP

Этот блок читает архив без извлечения. Количество файлов соответствует набору v1.0.2.

```powershell
$file = Read-Host 'Полный путь к WLG-Forest-Windows.zip без кавычек'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($file)
try {
    $paths = @($zip.Entries | Where-Object Length -gt 0 | Select-Object -ExpandProperty FullName)
    $base = 'WLGForest/Design/Exports'
    foreach ($path in 'WLGForest.exe','NOTICES.txt','WLGForest/Binaries/Win64/WLGForest.exe',
             'WLGForest/Content/Paks/WLGForest-Windows.pak',"$base/Voices/Voices.csv",
             "$base/LS_Apartment/Art/Fireplace.zlib",'WLGForest/TV/Как смотреть.txt') {
        if ($path -cnotin $paths) { throw "Нет файла $path" }
    }
    if (-not ($paths -like 'Engine/*')) { throw 'Нет файлов Engine' }
    $wav = @($paths -like "$base/LS_*/Audio/*.wav")
    if ($wav.Count -ne 135 -or @($wav -like '*/MX_*.wav').Count -ne 7) { throw 'Проверьте WAV' }
    foreach ($key in 'FX_Guards','FX_Siren','VO_02b','VO_12d','VO_12e','VO_12f','VO_12g','VO_12h') {
        if (-not ($wav -like "*/$($key)_*.wav")) { throw "Нет записи $key" }
    }
    if (@($paths -like "$base/LS_Apartment/Art/*").Count -ne 16) { throw 'Проверьте Art' }
    $links = $zip.GetEntry('WLGForest/TV/Links.txt')
    if (!$links -or $links.Length -or @($paths -like 'WLGForest/TV/*.mp4').Count -ne 5) { throw 'Проверьте комплект TV' }
    'Основные файлы на месте'
} finally {
    $zip.Dispose()
}
```

### Пробный запуск

Распакуйте ZIP в новую папку **вне репозитория**. Иначе игра может найти отсутствующие ресурсы в исходном `Design\Exports`. Для проверки разработчиком укажите путь к распакованной игре.

```powershell
$game = Read-Host 'Папка с корневым WLGForest.exe без кавычек'
.\WLG-UE.cmd --status
.\WLG-UE.cmd -- "$game\WLGForest.exe" -dx11 -windowed -ResX=1280 -ResY=720 -log
```

Ожидаются `D3D11RHI`, `WLG_MENU title art=1 logo=1 hinge=1`, `WLG_STORY cues=15`, `WLG_RECORDINGS indexed=135` и `WLG_LOFT television ready`. Проверьте камин, звук и реплику у запертой двери (`play=VO_12h`). У сушилки ожидается `VO_12b voiced=1`. Для проверки звука исключите `-benchmark`, `-NoSound` и `-AudioMixerNull`.
