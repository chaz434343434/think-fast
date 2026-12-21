"""Everything the build, the updater and the CC Game Launcher need to know about this game."""
GAME_ID = "think-fast"               # the tag the launcher looks for; never change it
NAME = "Think Fast"
VERSION = "1.0.0"
REPO = "chaz434343434/think-fast"
EXE = "ThinkFast.exe"
ENTRY = "thinkfast.py"
DATA = []
EXCLUDE = ["PIL", "tkinter", "matplotlib", "scipy", "PyInstaller"]
SELFTEST = ["--selftest", "{out}"]
