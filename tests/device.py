"""A stand-in for the way the desktop app lets a chat reach the computer.

stage copies a file from the computer and gives its modified time. commit puts
files back, all or none, and refuses when a file changed since it was staged or
when a "new" file is already there. This models what was seen in real chats; it
is not the app itself.
"""
import os
import shutil
import sys


class Refused(Exception):
    pass


class Device:
    def __init__(self, computer, uploads):
        self.computer, self.uploads = computer, uploads

    def stage(self, name):
        source = os.path.join(self.computer, *name.split("/"))
        target = os.path.join(self.uploads, *name.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        modified = os.stat(source).st_mtime_ns
        shutil.copyfile(source, target)
        return modified

    def commit(self, files):
        """files: list of (name on the computer, local path, expected time or None)"""
        for name, _, expected in files:
            target = os.path.join(self.computer, *name.split("/"))
            there = os.path.exists(target)
            if expected is None and there:
                raise Refused(f"{name} exists already; expected modified time is needed")
            if expected is not None and (not there or os.stat(target).st_mtime_ns != expected):
                raise Refused(f"{name} changed since it was staged")
        for name, local, expected in files:
            target = os.path.join(self.computer, *name.split("/"))
            if not os.path.isdir(os.path.dirname(target)):
                raise Refused(f"no folder for {name}")
            shutil.copyfile(local, target)
            os.utime(target, ns=(Device.tick(), Device.tick()))

    _clock = 1_700_000_000_000_000_000

    @staticmethod
    def tick():
        Device._clock += 1_000_000
        return Device._clock
