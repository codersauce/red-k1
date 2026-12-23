"""Capture a small offline CLI report from independently redirected streams."""

from contextlib import ExitStack
import os
import pty
import select
import subprocess
import tty


def capture(argv, root, env, terminals=()):
    # These reports are smaller than a terminal's output buffer. Keep the
    # slave open through the last read. macOS can drop bytes on last close.
    with ExitStack() as stack:
        masters = {}
        targets = {1: subprocess.PIPE, 2: subprocess.PIPE}
        for fd in terminals:
            master, slave = pty.openpty()
            stack.callback(os.close, master)
            stack.callback(os.close, slave)
            tty.setraw(slave)
            masters[fd] = master
            targets[fd] = slave
        proc = subprocess.run(
            argv, cwd=root, env=env, stdin=subprocess.DEVNULL,
            stdout=targets[1], stderr=targets[2], timeout=10,
        )

        def read(fd, pipe):
            if fd not in masters:
                return pipe
            master = masters[fd]
            data = bytearray()
            while select.select([master], [], [], 0)[0]:
                block = os.read(master, 4096)
                if not block:
                    break
                data.extend(block)
            return bytes(data)

        return proc.returncode, read(1, proc.stdout), read(2, proc.stderr)
