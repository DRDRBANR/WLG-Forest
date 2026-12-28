"""Offline Windows handover check. Read-only. No uploads, launches, or Git network operations."""
import argparse
import codecs
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time

KIT = Path(__file__).resolve().parents[1]
REFERENCE = KIT / "inventory/FILES.json"

def plain(path):
    s = path.lstat()
    return not (stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 1024)

def check_files(base, manifest):
    bad, endings, good = [], 0, 0
    for name, row in manifest["files"].items():
        rel = Path(name)
        if rel.anchor or ".." in rel.parts or "\\" in name or ":" in name:
            raise ValueError("Invalid manifest entry")
        path = base / rel
        try:
            if not all(plain(p) for p in (path, *[base/r for r in rel.parents if r != Path('.')])):
                bad.append((name, "link"))
                continue
            if not path.is_file() or path.stat().st_size > max(2048, row['bytes']*2):
                bad.append((name, "type or size"))
                continue
            with path.open('rb') as f:
                digest = hashlib.file_digest(f, 'sha256').hexdigest()
            if digest == row["sha256"]:
                good += 1
            elif "lf_sha256" in row and hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest() == row["lf_sha256"]:
                endings += 1
            else:
                with path.open('rb') as f:
                    pointer = f.read(48).startswith(b'version https://git-lfs.github.com/spec/')
                bad.append((name, "LFS pointer" if pointer else "differs"))
        except OSError as exc:
            bad.append((name, type(exc).__name__))
    print(f"Files in baseline {manifest['commit'][:7]}: {len(manifest['files'])}, byte match: {good}, "
          f"EOL only: {endings}, review: {len(bad)}")
    for name, reason in bad[:24]:
        print("  ",reason, name)
    if bad:
        print("Differences can be later work. Never reset or overwrite files to match this historical snapshot.")
    return not bad

def describe(path):
    if not path.is_file():
        return 'missing'
    with path.open('rb') as f:
        start = f.read(4)
    for bom,name in [(codecs.BOM_UTF32_LE,'UTF-32 LE'),(codecs.BOM_UTF32_BE,'UTF-32 BE'),
                     (codecs.BOM_UTF16_LE,'UTF-16 LE'),(codecs.BOM_UTF16_BE,'UTF-16 BE'),
                     (codecs.BOM_UTF8,'UTF-8 BOM')]:
        if start.startswith(bom):
            return name + ' [' + start.hex(' ') + ']'
    return ('empty' if not start else 'no known BOM [' + start.hex(' ') + ']')

def read_events(folder, pattern, build=False):
    found=[p for p in folder.glob(pattern) if p.is_file() and plain(p)]
    if not found:
        print('No log:', pattern)
        return
    log=max(found,key=lambda f:f.stat().st_mtime_ns)
    print(time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(log.stat().st_mtime)), log)
    # No raw user log lines in this report. Use line numbers for inspection locally.
    tokens=re.compile(r'WLG_(?:ENTRY|LOFT|STOP|START|STORY|SWITCH|RESOLVE|STORM|CUT|SESSION_END|RANGE|VIEW|DRAW|TEMPORAL|MAP)\b')
    errors=re.compile(r'JsonReaderException|0xFF\b|(?:fatal )?error\s+(?:C|LNK|MSB|D|UHT)[0-9]{4}\b|'
                      r'Result:\s*(?:Succeeded|Failed)|\b(?:error|ошибка)\s*:|CMake Error|GPU timeout|'
                      r'Device Removed|DXGI_ERROR_[A-Z_]+|GPUCrash|Fatal error|FailedDueToEngineChange',re.I)
    events,issues={},[]
    with log.open(encoding='utf-8-sig',errors='replace') as f:
        for i,line in enumerate(f,1):
            m = tokens.search(line)
            if m and not build:
                data = re.findall(r'\b(?:beat|stage|enabled|trees|preview|individual|stable|abi|TSR|groups|cues)=[A-Za-z0-9_.-]{1,28}\b|\b(?:loft|crossed|noticed|native|merged|entered|ready)\b',line[m.end():])
                tag=m[0]+(' '+' '.join(data[:4]) if data else '')
                events[tag]=i
            m = errors.search(line)
            if m and len(issues)<6 and 'warning ' not in line.lower():
                issues.append((i,m[0]))
    for i,token in issues:
        print(f'  L{i}: {token}')
    for tag,i in sorted(events.items(),key=lambda x:x[1])[-18:]:
        print(f'  L{i}: {tag}')
    if not events and not issues:
        print("  No matching markers. Inspect the file locally.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=KIT.parent)
    parser.add_argument('--engine',type=Path)
    parser.add_argument('--files',action='store_true',help='check baseline using SHA256, reads about 817 MB')
    parser.add_argument('--logs',action='store_true',help='list log markers only, never raw lines')
    parser.add_argument('--kit',action='store_true',help='verify the transfer kit, excluding checksum file')
    opts=parser.parse_args()
    if opts.kit:
        ok=True
        for line in (KIT/'SHA256SUMS.txt').read_text(encoding="utf-8").splitlines():
            sha,name=line.split("  ",1)
            p=(KIT/name).resolve(strict=True)
            if not p.is_relative_to(KIT) or not p.is_file():
                raise ValueError("Invalid kit path")
            with p.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=sha:
                    ok=False
                    print('Changed', name)
        print("Transfer kit:", "OK" if ok else "review changes")
        return 0 if ok else 1
    base=opts.root.expanduser().resolve()
    if not (base/'Open-WLG-Editor.cmd').is_file():
        print('WLG root not found, specify --root PATH:', base)
        return 2
    engine = opts.engine or base.parent/'UE-WLG59'
    project = base/'Local/TemporalForest'
    manifest = json.loads(REFERENCE.read_text(encoding='utf-8'))
    print('WLG', base)
    print('Free GiB:', round(shutil.disk_usage(base).free/2**30,1))
    print('Reference:',manifest['commit'])
    if (base/'.git').exists() and shutil.which('git'):
        result=subprocess.run(['git','--no-optional-locks','-C',str(base),'rev-parse','--verify','HEAD'],
                              capture_output=True,text=True,errors='replace',timeout=12)
        head=result.stdout.strip()
        print('HEAD:', head if re.fullmatch('[a-fA-F0-9]{40,64}',head) else 'not resolved')
    else:
        print('No Git metadata or no Git on PATH. An exported snapshot cannot pull.')
    for path in (engine/'Engine/Binaries/Win64/UnrealEditor.exe',project/'.wlg-temporal-build.json',
                 project/'Binaries/Win64/UnrealEditor-WLGForest.dll',
                 project/'Plugins/WLGNativeForest/Binaries/Win64/UnrealEditor-WLGNativeForest.dll',
                 project/'External/NVIDIA/_bin/RelWithDebInfo/WLGRenderer.dll',
                 project/'Content/WLG_Dusk/Maps/L_Story.umap'):
        print('present' if path.is_file() else 'missing',path)
    print('Temporal WLGForest.uproject:',describe(project/'WLGForest.uproject'))
    print('File presence alone does not confirm a working build or a rendered frame.')
    if opts.logs:
        for pattern,is_build in (('Build-Temporal-*.log',True),('Native-M9-*.log',False),('Raster-M9-*.log',False)):
            read_events(project/'Saved/Logs',pattern,is_build)
        read_events(engine/'Engine/Programs/UnrealBuildTool','Log.txt',True)
    if opts.files and not check_files(base,manifest):
        return 1
    return 0

if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,OSError,subprocess.TimeoutExpired) as e:
        print("Check stopped:",e)
        sys.exit(2)
