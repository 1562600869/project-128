#!/usr/bin/env python3
"""
轻量级进程守护监控脚本

监听指定进程名，若进程不存在则自动重启并记录日志到文件。
支持配置重试间隔和最大重启次数。
"""

import argparse
import logging
import os
import subprocess
import sys
import time
from datetime import datetime


def setup_logging(log_file: str) -> logging.Logger:
    """配置日志输出到文件和控制台。"""
    logger = logging.getLogger("process_guard")
    logger.setLevel(logging.DEBUG)

    formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 文件 handler
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    # 控制台 handler
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(formatter)
    logger.addHandler(ch)

    return logger


def is_process_running(process_name: str) -> bool:
    """检查指定进程名是否存在于当前运行进程中。"""
    try:
        if sys.platform == "win32":
            result = subprocess.run(
                ["tasklist", "/FI", f"IMAGENAME eq {process_name}"],
                capture_output=True, text=True, timeout=10,
            )
            return process_name.lower() in result.stdout.lower()
        else:
            result = subprocess.run(
                ["pgrep", "-f", process_name],
                capture_output=True, text=True, timeout=10,
            )
            return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        logging.warning(f"检查进程时出错: {e}")
        return False


def start_process(command: str, logger: logging.Logger) -> subprocess.Popen | None:
    """启动指定命令的进程。"""
    try:
        logger.info(f"正在启动进程: {command}")
        proc = subprocess.Popen(
            command,
            shell=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        logger.info(f"进程已启动, PID: {proc.pid}")
        return proc
    except Exception as e:
        logger.error(f"启动进程失败: {e}")
        return None


def guard_process(
    process_name: str,
    command: str,
    interval: float,
    max_restarts: int,
    log_file: str,
) -> None:
    """守护主循环：监控进程，异常退出时自动重启。"""
    logger = setup_logging(log_file)
    restart_count = 0

    logger.info(f"进程守护启动 - 监控: '{process_name}', 间隔: {interval}s, 最大重启: {max_restarts}")

    try:
        while True:
            if not is_process_running(process_name):
                logger.warning(f"进程 '{process_name}' 未运行")

                if restart_count >= max_restarts:
                    logger.error(
                        f"已达到最大重启次数 ({max_restarts}), 停止守护"
                    )
                    break

                restart_count += 1
                logger.info(f"第 {restart_count}/{max_restarts} 次重启...")

                proc = start_process(command, logger)
                if proc is None:
                    logger.error("启动失败，将在下次循环重试")
            else:
                logger.debug(f"进程 '{process_name}' 正常运行中")

            time.sleep(interval)

    except KeyboardInterrupt:
        logger.info("收到退出信号，进程守护已停止")


def main():
    parser = argparse.ArgumentParser(
        description="轻量级进程守护监控脚本 - 监听指定进程，自动重启并记录日志",
    )
    parser.add_argument(
        "process_name",
        help="要监控的进程名称（用于 pgrep -f 匹配）",
    )
    parser.add_argument(
        "command",
        help="进程不存在时用于重启的命令",
    )
    parser.add_argument(
        "-i", "--interval",
        type=float,
        default=5.0,
        help="检测间隔（秒），默认 5",
    )
    parser.add_argument(
        "-m", "--max-restarts",
        type=int,
        default=10,
        help="最大重启次数，默认 10",
    )
    parser.add_argument(
        "-l", "--log-file",
        default="process_guard.log",
        help="日志文件路径，默认 process_guard.log",
    )

    args = parser.parse_args()

    guard_process(
        process_name=args.process_name,
        command=args.command,
        interval=args.interval,
        max_restarts=args.max_restarts,
        log_file=args.log_file,
    )


if __name__ == "__main__":
    main()
