#!/bin/bash
# turns ALL of Bandya off: folds the arm, then closes the app, voice, ears, camera and AI model. Touches nothing else.
cd "$(dirname "$(readlink -f "$0")")"; D=$PWD
mine() {      # only Bandya's own programs: "python ... app.py", "python body.py", and the AI model in this folder
  for p in $(pgrep -u "$USER" 'python|ollama|llama'); do
    case "$(readlink /proc/$p/exe)" in "$D"/bin/*) echo $p; continue;; esac
    [ "$(readlink /proc/$p/cwd)" = "$D" ] && tr '\0' '\n' 2>/dev/null < /proc/$p/cmdline | grep -qxE '(.*/bandya/)?(app|body)\.py' && echo $p
  done
}
say() { echo "$1"; command -v notify-send >/dev/null && notify-send -i face-devilish Bandya "$1"; }
[ -z "$(mine)" ] && { say "Bandya is already off."; exit 0; }
for p in $(mine); do tr '\0' ' ' < /proc/$p/cmdline | grep -q 'app\.py' && kill -TERM $p; done
for i in $(seq 50); do [ -z "$(mine)" ] && break; sleep .5; done
L=$(mine); if [ -n "$L" ]; then kill -TERM $L; sleep 3; L=$(mine); [ -n "$L" ] && kill -KILL $L; sleep 1; fi
[ -z "$(mine)" ] && say "Bandya is fully off." || { say "Something of Bandya is still running."; exit 1; }
