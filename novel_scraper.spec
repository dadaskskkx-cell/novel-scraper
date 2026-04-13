# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import rapidocr_onnxruntime

rapidocr_base = Path(rapidocr_onnxruntime.__file__).resolve().parent
datas = [
    (str(rapidocr_base / "config.yaml"), "rapidocr_onnxruntime"),
    (str(rapidocr_base / "models"), "rapidocr_onnxruntime/models"),
    (str(rapidocr_base / "ch_ppocr_cls"), "rapidocr_onnxruntime/ch_ppocr_cls"),
    (str(rapidocr_base / "ch_ppocr_det"), "rapidocr_onnxruntime/ch_ppocr_det"),
    (str(rapidocr_base / "ch_ppocr_rec"), "rapidocr_onnxruntime/ch_ppocr_rec"),
    (str(rapidocr_base / "cal_rec_boxes"), "rapidocr_onnxruntime/cal_rec_boxes"),
    (str(rapidocr_base / "utils"), "rapidocr_onnxruntime/utils"),
]

a = Analysis(
    ["novel_scraper.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="小说抓取工具",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    [(r'adb_standalone\adb.exe', 'adb.exe', 'DATA')],
    [(r'adb_standalone\AdbWinApi.dll', 'AdbWinApi.dll', 'DATA')],
    [(r'adb_standalone\AdbWinUsbApi.dll', 'AdbWinUsbApi.dll', 'DATA')],
    [(r'一键抓取小说.bat', '一键抓取小说.bat', 'DATA')],
    strip=False,
    upx=True,
    upx_exclude=[],
    name="小说抓取工具",
)
