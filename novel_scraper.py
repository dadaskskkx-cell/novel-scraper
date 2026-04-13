"""
Novel Scraper v3 - DuoPlus 云手机小说抓取工具
用法:
  python novel_scraper.py                          # 交互模式
  python novel_scraper.py --device 98.98.125.9:25637  # 快速模式
  Ctrl+C 随时停止
"""

import os
import sys
import re
import time
import subprocess
import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

# 强制行缓冲，确保 exe 模式下 print 立即显示
sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

# ==================== 配置 ====================
# 默认云手机地址（可通过 --device 覆盖）
DEFAULT_DEVICE = "98.98.125.9:25637"

# 截图裁剪区域 (left, top, right, bottom)
CROP_AREA = (30, 247, 870, 1459)

# 翻页方式: swipe/tap/keyevent
TURN_TYPE = "swipe"
TURN_CMD = "780 820 140 820 220"  # 横向左滑翻页

# 翻页后等待秒数
PAGE_DELAY = 2.5

# 连续重复页停止阈值
MAX_DUPLICATE = 3

# 付费墙/非阅读页关键词
STOP_KEYWORDS = ["Activate VIP", "Subscribe", "Premium Membership", "Cancel anytime", "unlimited access"]
NON_READER_KEYWORDS = ["Summary", "Reviews", "Views", "Words", "Ongoing", "Swipe left to continue", "Continue reading"]

# 输出目录 - exe 旁边的"小说输出"文件夹，跟工具放一起
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "小说输出")

# 临时截图路径
TEMP_PNG = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "_tmp_cap.png")
# ==================== 配置结束 ====================


# ---------- ADB 工具函数 ----------

def test_adb(path):
    """验证 adb.exe 是否能正常运行"""
    try:
        r = subprocess.run([path, "version"], capture_output=True, timeout=5)
        return r.returncode == 0
    except Exception:
        return False


def find_adb():
    """搜索可用的 adb.exe"""
    candidates = []

    # 1. 程序目录 / _internal 目录
    base = os.path.dirname(os.path.abspath(sys.argv[0]))
    for d in [base, os.path.join(base, "_internal")]:
        p = os.path.join(d, "adb.exe")
        if os.path.exists(p):
            candidates.append(p)

    # 2. 模拟器路径（LDPlayer、Nox、MuMu）
    emulator_paths = [
        r"C:\leidian\LDPlayer9\adb.exe",
        r"D:\leidian\LDPlayer9\adb.exe",
        r"C:\LDPlayer9\adb.exe",
        r"D:\LDPlayer9\adb.exe",
        r"C:\leidian\LDPlayer4\adb.exe",
        r"C:\Program Files\Nox\bin\adb.exe",
        r"D:\Program Files\Nox\bin\adb.exe",
        r"C:\Nox\bin\adb.exe",
        r"D:\Nox\bin\adb.exe",
        r"C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe",
        r"D:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe",
    ]
    for p in emulator_paths:
        if os.path.exists(p):
            candidates.append(p)

    # 3. 系统 PATH
    try:
        r = subprocess.run(["where", "adb"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            for line in r.stdout.strip().split("\n"):
                p = line.strip()
                if p and p not in candidates:
                    candidates.append(p)
    except Exception:
        pass

    # 验证每个候选，返回第一个能用的
    for p in candidates:
        if test_adb(p):
            return p
        else:
            print(f"  跳过无效 ADB: {p}")

    return None


def adb(cmd, device=None):
    """执行 ADB 命令，返回 stdout 文本"""
    target = f"-s {device}" if device else ""
    try:
        r = subprocess.run(
            f'"{ADB_PATH}" {target} {cmd}',
            shell=True, capture_output=True, timeout=20
        )
        return r.stdout.decode("utf-8", errors="ignore")
    except Exception:
        return ""


def adb_connect(device_addr):
    """连接云手机，返回是否成功"""
    print(f"  连接 {device_addr} ...")
    adb(f"connect {device_addr}")

    for attempt in range(3):
        r = adb("devices")
        for line in r.splitlines():
            if device_addr in line and "device" in line:
                return True
        if attempt < 2:
            print(f"  重试连接 ({attempt + 2}/3)...")
            time.sleep(2)
            adb(f"connect {device_addr}")

    return False


def screenshot(device):
    """截取云手机屏幕，返回 PIL Image"""
    for attempt in range(2):
        subprocess.run(
            f'"{ADB_PATH}" -s {device} exec-out screencap -p > "{TEMP_PNG}"',
            shell=True, capture_output=True, timeout=15
        )
        if not os.path.exists(TEMP_PNG) or os.path.getsize(TEMP_PNG) < 1000:
            if attempt == 0:
                time.sleep(0.5)
                continue
            return None
        try:
            img = Image.open(TEMP_PNG)
            img.load()  # 验证图片完整性
            return img
        except Exception:
            if attempt == 0:
                time.sleep(0.5)
                continue
            return None
    return None


def turn_page(device):
    """执行翻页"""
    adb(f"-s {device} shell input {TURN_TYPE} {TURN_CMD}", device)


# ---------- OCR & 文本处理 ----------

def ocr_recognize(img, engine):
    """OCR 识别截图，返回文本"""
    try:
        cropped = img.crop(CROP_AREA)
        result, _ = engine(np.array(cropped))
        if not result:
            return ""
        lines = sorted(result, key=lambda x: x[0][0][1])
        return "\n".join(line[1] for line in lines)
    except Exception:
        return ""


def find_overlap_len(text1, text2):
    """计算两段文本行级重叠长度"""
    lines1 = text1.split("\n")
    lines2 = text2.split("\n")
    best = 0
    for n in range(1, min(len(lines1), len(lines2)) + 1):
        tail = lines1[-n:]
        head = lines2[:n:]
        matches = 0
        for t, h in zip(tail, head):
            tc = t.strip().replace(" ", "")
            hc = h.strip().replace(" ", "")
            if tc == hc:
                matches += 1
            elif len(tc) > 10 and len(hc) > 10:
                ratio = sum(a == b for a, b in zip(tc, hc)) / max(len(tc), len(hc))
                if ratio > 0.75:
                    matches += 1
        if matches / n > 0.6:
            best = n
    return best


def stitch(prev, new):
    """拼接两段文本，去掉重叠部分"""
    if not prev:
        return new
    n = find_overlap_len(prev, new)
    if n > 0:
        return "\n".join(new.split("\n")[n:])
    return new


def is_stop_page(text):
    """检测付费墙/推荐页"""
    lower = text.lower()
    return any(kw.lower() in lower for kw in STOP_KEYWORDS)


def is_non_reader(text):
    """检测非正文页"""
    lower = text.lower()
    return sum(1 for kw in NON_READER_KEYWORDS if kw.lower() in lower) >= 2


# ---------- 输出 ----------

def safe_filename(name):
    for ch in '<>:"/\\|?*':
        name = name.replace(ch, "_")
    return name.strip()


def save_output(book_name, author, pages, chars, full_text):
    """保存为格式化的 Markdown 和 纯文本"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 章节分割
    chapters = []
    current = []
    title = "正文"
    for line in full_text.split("\n"):
        m = re.match(r"^(Chapter\s+\d+.*)", line.strip(), re.IGNORECASE)
        if m:
            if current:
                chapters.append((title, "\n".join(current).strip()))
                current = []
            title = m.group(1)
        else:
            current.append(line)
    if current:
        chapters.append((title, "\n".join(current).strip()))
    if not chapters:
        chapters = [("正文", full_text.strip())]

    now = time.strftime("%Y-%m-%d %H:%M")

    # ====== 生成 Markdown (.md) ======
    md = ""
    md += f"# {book_name}\n\n"
    md += f"> 作者：{author}　|　抓取时间：{now}\n"
    md += f"> 共 {pages} 页，{chars} 字，{len(chapters)} 个段落\n\n"
    md += "---\n\n"

    # 目录
    if len(chapters) > 1:
        md += "## 📖 目录\n\n"
        for i, (t, _) in enumerate(chapters, 1):
            md += f"**{i}.** {t}\n\n"
        md += "---\n\n"

    # 正文
    for idx, (t, content) in enumerate(chapters, 1):
        if len(chapters) > 1:
            md += f"## 第{idx}部分 · {t}\n\n"
        md += content.strip() + "\n\n"
        if idx < len(chapters):
            md += "---\n\n"

    md_path = os.path.join(OUTPUT_DIR, f"{book_name}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)

    # ====== 生成纯文本 (.txt) ======
    txt = ""
    txt += f"《{book_name}》\n"
    txt += f"作者：{author}\n"
    txt += f"抓取时间：{now}　共{pages}页　{chars}字\n"
    txt += "=" * 50 + "\n\n"

    for idx, (t, content) in enumerate(chapters, 1):
        txt += f"{'=' * 15} {t} {'=' * 15}\n\n"
        txt += content.strip() + "\n\n"

    txt_path = os.path.join(OUTPUT_DIR, f"{book_name}.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(txt)

    return md_path, txt_path


# ---------- 主流程 ----------

def pause_exit(msg=""):
    """安全退出（兼容双击exe和命令行）"""
    if msg:
        print(msg)
    try:
        input("\n按回车退出...")
    except EOFError:
        time.sleep(5)


def main():
    print("=" * 50)
    print("  Novel Scraper v3 - DuoPlus 云手机小说抓取")
    print("=" * 50)

    # 查找 ADB
    global ADB_PATH
    ADB_PATH = find_adb()
    if not ADB_PATH:
        pause_exit("错误: 找不到 adb.exe，请确认程序目录或系统中有 adb。")
        return
    print(f"  ADB: {ADB_PATH}")

    # 解析参数
    device = DEFAULT_DEVICE
    for i, arg in enumerate(sys.argv):
        if arg == "--device" and i + 1 < len(sys.argv):
            device = sys.argv[i + 1]

    # 连接
    if not adb_connect(device):
        pause_exit("错误: 无法连接云手机，请检查:\n  1. 云手机已开启 ADB\n  2. IP 已加入白名单\n  3. VPN 已关闭")
        return
    print(f"  连接成功: {device}")

    # 初始化 OCR
    print("  初始化 OCR 引擎...")
    ocr = RapidOCR()
    print("  OCR 就绪\n")

    # 交互获取书名
    if "--device" not in sys.argv and len(sys.argv) <= 1:
        name = input("\n书名（直接回车使用时间戳）: ").strip()
        book_name = name or f"novel_{time.strftime('%Y%m%d_%H%M%S')}"
    else:
        book_name = f"novel_{time.strftime('%Y%m%d_%H%M%S')}"

    book_name = safe_filename(book_name)

    print(f"\n  书名: {book_name}")
    print(f"  翻页: 横向滑动")
    print(f"  等待: {PAGE_DELAY}秒/页")

    if "--device" in sys.argv:
        print("\n  请在云手机中打开小说并翻到起始页!")
        print("  3 秒后自动开始...")
        time.sleep(3)
    else:
        print("\n  请在云手机中打开小说并翻到起始页!")
        try:
            input("  准备好后按回车开始...")
        except EOFError:
            time.sleep(5)

    # ===== 抓取循环 =====
    full_text = ""
    prev_text = ""
    dup_count = 0
    page = 0
    total_chars = 0
    need_save = False  # 标记是否有新内容需要保存

    print("\n开始抓取... (Ctrl+C 停止)\n")

    stopped = False
    try:
        while page < 99999:
            page += 1

            # 截图
            img = screenshot(device)
            if img is None:
                print(f"  [{page}] 截图失败，跳过")
                time.sleep(1)
                continue

            # OCR
            text = ocr_recognize(img, ocr)

            # 非正文页检测（仅第1页）
            if page == 1 and is_non_reader(text):
                print("  第1页不是正文阅读页，请先进入正文再开始。")
                break

            # 空白页
            if not text.strip():
                print(f"  [{page}] 空白页")
                dup_count += 1
                if dup_count >= MAX_DUPLICATE:
                    print("  连续空白页过多，停止。")
                    break
                turn_page(device)
                time.sleep(PAGE_DELAY)
                continue

            # 付费墙
            if is_stop_page(text):
                print(f"  [{page}] 检测到付费墙，停止。")
                break

            # 去重拼接
            new = stitch(prev_text, text)
            if not new.strip():
                dup_count += 1
                print(f"  [{page}] 重复内容")
                if dup_count >= MAX_DUPLICATE:
                    print("  连续重复过多，停止。")
                    break
            else:
                dup_count = 0
                total_chars += len(new)
                full_text = (full_text + "\n" + new).strip() if full_text else new
                need_save = True
                preview = new[:60].replace("\n", " ")
                print(f"  [{page}] +{len(new)}字 (共{total_chars}字) | {preview}...")

            prev_text = text

            # 每10页自动保存一次
            if page % 10 == 0 and need_save:
                try:
                    save_output(book_name, "未知", page, total_chars, full_text)
                    print(f"  >> 已自动保存 ({page}页, {total_chars}字)")
                except Exception as e:
                    print(f"  >> 自动保存失败: {e}")
                need_save = False

            turn_page(device)
            time.sleep(PAGE_DELAY)

    except KeyboardInterrupt:
        print("\n  用户中断。")
        stopped = True

    # 清理临时文件
    for f in [TEMP_PNG]:
        try:
            os.remove(f)
        except Exception:
            pass

    # 最终保存
    print(f"\n正在保存... (共{page}页, {total_chars}字)")
    sys.stdout.flush()
    if full_text.strip():
        try:
            os.makedirs(OUTPUT_DIR, exist_ok=True)
            md_path, txt_path = save_output(book_name, "未知", page, total_chars, full_text)
            print(f"{'=' * 50}")
            print(f"  保存成功!")
            print(f"  {page}页 | {total_chars}字")
            print(f"  Markdown: {md_path}")
            print(f"  纯文本:  {txt_path}")
            print(f"{'=' * 50}")
        except Exception as e:
            print(f"保存失败: {e}")
            import traceback
            traceback.print_exc()
    else:
        print("未抓取到内容，无法保存。")

    pause_exit()


if __name__ == "__main__":
    main()
