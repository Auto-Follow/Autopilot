#!/usr/bin/env bash
# The window of sim-baslat: its run folder, its tabs, and how their processes are found again. sim-baslat and
# sim-kapat read this file (source) for the functions; the terminal runs it once for each tab, as sim-baslat wrote in
# the terminal's configuration: pencere.sh sekme <SIM|YON|KONUM|KOMUT>.
#
# A tab is a pane of the Terminator window, or a tab of the GNOME Terminal window. Each one writes into the run folder:
#   <TAB>.kabuk    "<pid> <start>": the process the terminal started for the tab. Its program runs under it; when the
#                  program ends, it becomes the shell of the tab (exec: the same process).
#   <TAB>.program  "<pid> <start> <process group>": the program (sim-ac, sim-yon, sim-konum), while it runs.
# <start> is when the process started (field 22 of /proc/<pid>/stat, in clock ticks since the computer started). A pid
# that was given to another process since then has another start time: a record never names a process it was not
# written for.

TABS=(SIM YON KONUM KOMUT)  # also the names of their files

# The title of a tab
tab_title() {
    case "$1" in
    YON) echo YÖN ;;
    *) echo "$1" ;;
    esac
}

# The run folder: in the user's runtime folder (/run/user/<uid>: only the user's, emptied at logout), else in /tmp
run_folder() {
    echo "${XDG_RUNTIME_DIR:-/tmp}/sim-baslat-${USER:-$(id -un)}"
}

# Whether the run folder is a folder of the user's own, not a link (in /tmp anyone could have made one first)
own_folder() {
    [ -d "$1" ] && [ ! -L "$1" ] && [ -O "$1" ]
}

# The fields of /proc/<pid>/stat from the third one on (state, parent, process group, session, terminal, foreground
# group of the terminal ...: field n is word n-3), or nothing and 1 if there is no such process. The second field, the
# program's name in parentheses, may itself hold spaces and ")": the fields are read after the last ")".
proc_stat() {
    local stat
    [[ $1 =~ ^[0-9]+$ ]] || return 1
    stat="$(cat "/proc/$1/stat" 2> /dev/null)" || return 1
    echo "${stat##*) }"
}

# Field <n> of /proc/<pid>/stat: 5 process group, 6 session, 8 foreground group of its terminal, 22 start time
stat_field() {
    local fields
    read -r -a fields <<< "$(proc_stat "$1")"
    [ "${#fields[@]}" -gt $(($2 - 3)) ] || return 1
    echo "${fields[$(($2 - 3))]}"
}

# Prints the record in <file> ("<pid> <start> ...") if the process it names still runs: the same pid, the same start
# time, and not ended (a zombie has ended; only its parent has not taken note yet).
read_record() {
    local pid start rest fields
    read -r pid start rest 2> /dev/null < "$1" || return 1
    [[ $start =~ ^[0-9]+$ ]] || return 1
    read -r -a fields <<< "$(proc_stat "$pid")"
    [ "${#fields[@]}" -ge 20 ] && [ "${fields[19]}" = "$start" ] && [ "${fields[0]}" != Z ] || return 1
    echo "$pid $start${rest:+ $rest}"
}

# Writes the record of the process <pid> into <file>, with more fields if given; whole or not at all, because
# sim-kapat may read it at any moment.
write_record() {
    local file="$1" pid="$2" start
    shift 2
    start="$(stat_field "$pid" 22)" || return 1
    echo "$pid $start${*:+ $*}" > "$file.yeni"
    mv -f "$file.yeni" "$file"
}

# Whether the sim window is open: one of its tabs, or one of their programs, still runs
window_open() {
    local tab
    for tab in "${TABS[@]}"; do
        if read_record "$1/$tab.kabuk" > /dev/null || read_record "$1/$tab.program" > /dev/null; then
            return 0
        fi
    done
    return 1
}

if [ "${BASH_SOURCE[0]}" != "$0" ]; then
    return 0  # read by sim-baslat or sim-kapat: only the functions above
fi

# --- One tab, run by the terminal -------------------------------------------------------------------------------------

set -e
if [ "${1:-}" != sekme ] || [ $# -ne 2 ] || [[ " ${TABS[*]} " != *" $2 "* ]] || [ -z "${SIM_PENCERE_KLASOR:-}" ]; then
    echo "Kullanım: pencere.sh sekme <SIM|YON|KONUM|KOMUT>"
    echo "sim-baslat'ın penceresi bunu her sekme için kendisi çalıştırır; elle değil, sim-baslat ile açın."
    exit 1
fi
TAB="$2"
REPO="$(readlink -f "$(dirname "$(readlink -f "$0")")/../..")"
COMMANDS="$REPO/tez/sim/komutlar"
RUN="$SIM_PENCERE_KLASOR"
# What sim-baslat was given, written by it: SIM_AC (the words for sim-ac), WORLD (the Gazebo world), SCRIPTS (the
# words for sim-yon and sim-konum: --dunya <world> if a world was given), WHERE (its folder) and WINDOW (Terminator
# or GNOME Terminal)
# shellcheck source=/dev/null
. "$RUN/ayar"
title="$(tab_title "$TAB")"
write_record "$RUN/$TAB.kabuk" $$
printf '\033]0;%s\007' "$title"  # the terminal's title: the tab's name in GNOME Terminal, the window's in Terminator
cd "$WHERE" 2> /dev/null || cd

# The shell the user types into, in place of this script (the same process): it reads ~/.bashrc as the shell of any
# terminal does, and keeps the title of the tab (pencere.bashrc).
open_shell() {
    export SIM_SEKME_BASLIGI="$title"
    exec bash --rcfile "$REPO/tez/sim/pencere.bashrc" -i
}

# The test PX4 makes before it goes on (px4-rc.gzsim, "Waiting for Gazebo world"): the world answers for its scene
world_is_up() {
    gz service -i --service "/world/$WORLD/scene/info" 2>&1 | grep -q "Service providers"
}

case "$TAB" in
SIM) program=(sim-ac "${SIM_AC[@]}") ;;
YON) program=(sim-yon "${SCRIPTS[@]}") ;;
KONUM) program=(sim-konum "${SCRIPTS[@]}") ;;
KOMUT)
    echo "Komutları buraya yazın: sim-kalk, sim-rota takip_testi, sim-kare, sim-kayit"
    echo "Simi kapatmak için: sim-kapat"
    if [ "$WINDOW" = Terminator ]; then
        echo "Bölmeler: başlığından sürükleyip başka bir bölmenin üstüne bırakın, yer değiştirir; aradaki çizgiyi"
        echo "sürükleyin, boyutu değişir."
    else
        echo "Sekmeler: bir sekmeyi pencereden dışarı sürükleyin, ayrı pencere olur; geri sürükleyince yine sekme olur."
    fi
    echo "Kopyala: Ctrl+Shift+C · Yapıştır: Ctrl+Shift+V (ya da sağ tık; seçip orta tık da yapıştırır)"
    open_shell
    ;;
esac
shown="${program[*]}"

# sim-yon and sim-konum start when Gazebo's world is up. PX4 starts Gazebo only if no world seems to run: if anything
# listens to /world/<world>/clock, as sim-yon does from its first moment, PX4 takes the world for running, does not
# start Gazebo and waits for it in vain ("gazebo already running world", then "Waiting for Gazebo world").
if [ "$TAB" != SIM ]; then
    stopped=""
    trap 'stopped=1' INT
    echo "$shown, Gazebo dünyası ($WORLD) açılınca başlar: SIM'de sim-ac onu açıyor. Beklemeyi durdurmak için: Ctrl+C"
    until [ -n "$stopped" ] || world_is_up; do
        sleep 1 || true
    done
    if [ -n "$stopped" ]; then
        echo "Bekleme durduruldu. Başlatmak için burada: $shown"
        open_shell
    fi
fi

# Ctrl+C reaches the program and this shell; "trap :" makes the shell go on (a handler, not '' (ignore): the program
# would inherit that, and Ctrl+C would not stop it). The program runs in a subshell, which writes down its own pid
# and process group and then becomes the program (exec: the same pid). Not in the background (&): a shell without
# job control makes what it starts in the background ignore Ctrl+C.
trap : INT
(
    write_record "$RUN/$TAB.program" "$BASHPID" "$(stat_field "$BASHPID" 5)"
    exec "$COMMANDS/${program[0]}" "${program[@]:1}"
) || true
rm -f "$RUN/$TAB.program"
echo
echo "$shown kapandı. Yeniden başlatmak için burada: $shown"
if [ "$TAB" = SIM ] && read_record "$RUN/YON.program" > /dev/null; then
    echo "Önce YÖN'de sim-yon'u Ctrl+C ile durdurun: o açıkken PX4 Gazebo'yu açık sanar ve açmaz (\"Waiting for"
    echo "Gazebo world\"). sim-ac Gazebo'yu açınca YÖN'de yeniden: sim-yon${SCRIPTS[*]:+ ${SCRIPTS[*]}}"
fi
open_shell
