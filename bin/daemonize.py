#!/usr/bin/env python3
"""Start one command as a detached Unix daemon and record its PID."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> None:
    if len(sys.argv) < 4:
        raise SystemExit("usage: daemonize.py PID_FILE LOG_FILE COMMAND [ARG ...]")

    pid_file = Path(sys.argv[1]).resolve()
    log_file = Path(sys.argv[2]).resolve()
    command = sys.argv[3:]

    first_pid = os.fork()
    if first_pid:
        _, status = os.waitpid(first_pid, 0)
        raise SystemExit(os.waitstatus_to_exitcode(status))

    os.setsid()
    second_pid = os.fork()
    if second_pid:
        os._exit(0)

    os.chdir("/")
    os.umask(0o077)
    stdin_fd = os.open(os.devnull, os.O_RDONLY)
    log_fd = os.open(log_file, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    os.dup2(stdin_fd, 0)
    os.dup2(log_fd, 1)
    os.dup2(log_fd, 2)
    if stdin_fd > 2:
        os.close(stdin_fd)
    if log_fd > 2:
        os.close(log_fd)

    temporary_pid_file = pid_file.with_suffix(pid_file.suffix + ".tmp")
    temporary_pid_file.write_text(f"{os.getpid()}\n", encoding="ascii")
    temporary_pid_file.replace(pid_file)
    os.execv(command[0], command)


if __name__ == "__main__":
    main()
