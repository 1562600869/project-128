#!/usr/bin/env python3
"""
轻量级进程守护监控脚本
监听指定进程名，若进程不存在则自动重启并记录日志到文件。
支持配置重试间隔和最大重启次数，命令行参数解析。
仅使用 Python 标准库，无需安装第三方依赖。
"""

import argparse
import logging
import platform
import subprocess
import sys
import time


def setup_logger(log_file: str) -> logging.Logger:
    """配置日志记录器，同时输出到文件和控制台。"""
    logger = logging.getLogger("process_guardian")
    logger.setLevel(logging.INFO)

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger


def is_process_running(process_name: str) -> bool:
    """检查指定名称的进程是否正在运行（跨平台，纯标准库实现）。"""
    try:
        if platform.system() == "Windows":
            # Windows: 使用 tasklist 命令
            result = subprocess.run(
                ["tasklist", "/FI", f"IMAGENAME eq {process_name}"],
                capture_output=True, text=True, timeout=10,
            )
            # tasklist 输出中包含进程名则表示进程存在
            return process_name.lower() in result.stdout.lower()
        else:
            # macOS / Linux: 使用 pgrep 按进程名精确匹配
            result = subprocess.run(
                ["pgrep", "-x", process_name],
                capture_output=True, text=True, timeout=10,
            )
            return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False


def restart_process(command: str, logger: logging.Logger) -> bool:
    """尝试重启进程，返回是否成功。"""
    try:
        subprocess.Popen(
            command, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        # 等待短暂时间让进程启动
        time.sleep(1)
        return True
    except Exception as e:
        logger.error(f"重启进程失败: {e}")
        return False


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""
    parser = argparse.ArgumentParser(
        description="轻量级进程守护监控脚本：监听指定进程，自动重启并记录日志"
    )
    parser.add_argument(
        "-n", "--name", required=True, help="要监控的进程名称"
    )
    parser.add_argument(
        "-c", "--command", required=True, help="重启进程的命令"
    )
    parser.add_argument(
        "-i", "--interval", type=int, default=5, help="检查间隔（秒），默认 5"
    )
    parser.add_argument(
        "-m", "--max-restarts", type=int, default=10,
        help="最大重启次数，默认 10（0 表示无限）"
    )
    parser.add_argument(
        "-l", "--log-file", default="process_guardian.log",
        help="日志文件路径，默认 process_guardian.log"
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logger = setup_logger(args.log_file)

    process_name = args.name
    command = args.command
    interval = args.interval
    max_restarts = args.max_restarts
    restart_count = 0

    logger.info(f"进程守护启动 | 监控进程: {process_name} | 重启命令: {command}")
    logger.info(
        f"检查间隔: {interval}s | 最大重启次数: "
        f"{max_restarts if max_restarts > 0 else '无限'}"
    )

    try:
        while True:
            if not is_process_running(process_name):
                logger.warning(f"进程 [{process_name}] 未运行")

                if max_restarts > 0 and restart_count >= max_restarts:
                    logger.error(
                        f"已达最大重启次数 ({max_restarts})，停止守护"
                    )
                    sys.exit(1)

                restart_count += 1
                limit_str = str(max_restarts) if max_restarts > 0 else "∞"
                logger.info(f"尝试重启 ({restart_count}/{limit_str})...")

                if restart_process(command, logger):
                    if is_process_running(process_name):
                        logger.info(f"进程 [{process_name}] 重启成功")
                    else:
                        logger.error(
                            f"进程 [{process_name}] 重启后仍未检测到运行"
                        )
                else:
                    logger.error(f"进程 [{process_name}] 重启失败")
            else:
                # 进程正常运行时重置计数器
                if restart_count > 0:
                    logger.info(
                        f"进程 [{process_name}] 运行正常，重置重启计数"
                    )
                    restart_count = 0

            time.sleep(interval)

    except KeyboardInterrupt:
        logger.info("收到中断信号，守护脚本退出")


if __name__ == "__main__":
    main()
