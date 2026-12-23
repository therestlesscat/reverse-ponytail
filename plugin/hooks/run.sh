#!/bin/sh
# reverse-ponytail's launcher (#17): finds a Python 3.8 or newer and runs the plugin's program
# plugin/lib/<name>.py with it, the hook's input and the other arguments passed through.
#
#   sh run.sh <name> [arguments]
#
# It looks for python3, then python, then `py -3`, each where the PATH has it. It passes over, without
# starting it, a program that runs no Python: Windows' App Installer redirector, a link into the
# Microsoft.DesktopAppInstaller package, and macOS's /usr/bin/python3 when Apple's Command Line Tools
# are missing, which would offer to install them. Each other candidate is run once, with no input, to
# check its version; it prints its own path, and the program runs by that path, so an alias or a shim
# is passed through once. Where no Python is found it fails open: at a session's start (`load`) it
# says so in one JSON line, which both agents hand to the session and show to the user; a plugin
# command says so on stderr and exits 3; any other hook does nothing.
# REVERSE_PONYTAIL_TEST_MACOS_SHIM names the shim's path for the launcher's own tests.

what=$1
[ $# -gt 0 ] && shift
case $0 in */*) lib=${0%/*}/../lib ;; *) lib=../lib ;; esac
shim=${REVERSE_PONYTAIL_TEST_MACOS_SHIM:-/usr/bin/python3}
# Windows' Python Install Manager, asked for a Python where none is installed, would install one (#28).
PYTHON_MANAGER_AUTOMATIC_INSTALL=false
export PYTHON_MANAGER_AUTOMATIC_INSTALL
check='import sys
ok = sys.version_info >= (3, 8)
sys.stdout.write(sys.executable if ok else str())
sys.exit(0 if ok else 1)'

found=
for name in python3 python py; do
  p=$(command -v "$name" 2>/dev/null) || continue
  case $(readlink "$p" 2>/dev/null) in *Microsoft.DesktopAppInstaller*) continue ;; esac
  if [ "$p" = "$shim" ] && [ "$(uname 2>/dev/null)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1; then
    continue
  fi
  if [ "$name" = py ]; then exe=$("$p" -3 -c "$check" </dev/null 2>/dev/null) || continue
  else exe=$("$p" -c "$check" </dev/null 2>/dev/null) || continue
  fi
  found=${exe:-$p}
  break
done

if [ -n "$found" ]; then
  PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 exec "$found" "$lib/$what.py" "$@"
fi
off="reverse-ponytail: the plugin's hooks are off: no Python 3.8 or newer was found as python3, python or py. Install Python 3, then start a new session."
case $what in
  load) printf '{"systemMessage": "%s", "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "%s"}}\n' "$off" "$off" ;;
  check-settings|check-keys) printf '%s\n' "$off" >&2; exit 3 ;;
esac
exit 0
