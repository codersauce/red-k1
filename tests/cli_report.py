"""Capture offline CLI reports from independently redirected streams."""

from contextlib import ExitStack
import os
import pty
import select
import subprocess
import time
import tty


def capture(argv, root, env, terminals=()):
    with ExitStack() as stack:
        sources = {}
        targets = {1: subprocess.PIPE, 2: subprocess.PIPE}
        for fd in terminals:
            master, slave = pty.openpty()
            # macOS can discard pending output on the last slave close.
            stack.callback(os.close, master)
            stack.callback(os.close, slave)
            tty.setraw(slave)
            sources[master] = fd
            targets[fd] = slave
        proc = stack.enter_context(subprocess.Popen(
            argv, cwd=root, env=env, stdin=subprocess.DEVNULL,
            stdout=targets[1], stderr=targets[2],
        ))
        for fd, pipe in enumerate((proc.stdout, proc.stderr), 1):
            if pipe is not None:
                sources[pipe.fileno()] = fd
        outputs = {1: bytearray(), 2: bytearray()}
        deadline = time.monotonic() + 10
        try:
            # A full manual page can exceed a PTY buffer. Drain both
            # streams while the child is running and once more on exit.
            while sources:
                if time.monotonic() >= deadline:
                    raise subprocess.TimeoutExpired(argv, 10)
                finished = proc.poll() is not None
                ready = select.select(list(sources), [], [], 0 if finished else 0.005)[0]
                if finished and not ready:
                    break
                for source in ready:
                    block = os.read(source, 16384)
                    if block:
                        outputs[sources[source]].extend(block)
                    else:
                        del sources[source]
            return proc.wait(timeout=2), bytes(outputs[1]), bytes(outputs[2])
        finally:
            if proc.poll() is None:
                proc.terminate()
