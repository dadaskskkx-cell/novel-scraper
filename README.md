# Novel Scraper - DuoPlus 云手机小说抓取工具

通过 ADB 连接 DuoPlus 云手机，自动截图 + OCR 识别，抓取小说文字内容。

## 功能

- 自动连接 DuoPlus 云手机（ADB 远程连接）
- 截图 + RapidOCR 识别文字
- 自动翻页（横向滑动）+ 智能去重拼接
- VIP 付费墙 / 非正文页自动检测停止
- 每 10 页自动保存，防止数据丢失
- 输出 Markdown (.md) 和纯文本 (.txt) 两种格式

## 环境要求

- Python 3.10+
- DuoPlus 云手机（已开启 ADB）
- 公网 IP 已加入 DuoPlus 白名单

## 安装依赖

```bash
pip install rapidocr_onnxruntime pillow numpy pyinstaller
```

## 使用方式

### 方式一：一键启动（推荐）

双击 `一键抓取小说.bat`，自动连接云手机并开始抓取。

### 方式二：命令行

```bash
# 快速模式（指定设备）
python novel_scraper.py --device 98.98.125.9:25637

# 交互模式
python novel_scraper.py
```

按 `Ctrl+C` 停止抓取，程序会自动保存已抓取的内容。

## 打包成 exe

```bash
pyinstaller novel_scraper.spec
```

打包后需要将 `adb.exe`、`AdbWinApi.dll`、`AdbWinUsbApi.dll` 复制到 `dist/小说抓取工具/_internal/` 目录下。

## 输出

抓取完成后，文件保存在程序目录下的 `小说输出/` 文件夹：

- `书名.md` — Markdown 格式，带章节目录
- `书名.txt` — 纯文本格式

## 配置

在 `novel_scraper.py` 顶部可修改：

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `DEFAULT_DEVICE` | 云手机 ADB 地址 | `98.98.125.9:25637` |
| `CROP_AREA` | 截图裁剪区域 | `(30, 247, 870, 1459)` |
| `TURN_CMD` | 翻页滑动参数 | `780 820 140 820 220` |
| `PAGE_DELAY` | 翻页等待秒数 | `2.5` |
| `MAX_DUPLICATE` | 连续重复页停止阈值 | `3` |
