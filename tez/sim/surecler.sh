# shellcheck shell=bash
# The processes of the sim, read from /proc. sim-ac, sim-kapat and pencere.sh read this file (source) for its functions.
#
# Gazebo: PX4 starts it in the background (px4-rc.gzsim: "gz sim ... -s <world> &", and "gz sim -g &" for its window)
# and leaves it when PX4 ends. Gazebo ends on Ctrl+C (SIGINT) and SIGTERM, but not on SIGHUP, which is what the
# processes of a terminal get when the terminal is closed or breaks down: gz is a Ruby program, Ruby acts on SIGHUP
# only between two steps of its own, and the server is one long step (runServer). Left alone, the world goes on
# without its autopilot, the motors turning as last commanded. close_gazebo closes it.

GZ_WAIT=5  # [s] what gz sim gives its own server and window after Ctrl+C before it kills them (cmdsim8.rb, killProcess)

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

# Whether process <pid> still runs and is the one that started at <start> (field 22, in clock ticks since the
# computer started): a pid given to another process since then has another start time; a zombie has ended (only its
# parent has not taken note yet).
runs_since() {
    local fields
    read -r -a fields <<< "$(proc_stat "$1")"
    [ "${#fields[@]}" -ge 20 ] && [ "${fields[19]}" = "$2" ] && [ "${fields[0]}" != Z ]
}

# A line on the terminal, if it is still there: after SIGHUP it may be gone, and the line is lost, not an error
say() {
    echo "$@" 2> /dev/null || true
}

# Sets GAZEBO_ROLE if process <pid> is Gazebo of the world <world> (the real path of a .sdf file, or of a folder: any
# world in it): "sunucu" for gz sim ... -s <world>, "arayuz" for gz sim -g (PX4 gives the window no world). gz writes
# its command line as its title, "gz sim ...", all in one word (/usr/bin/gz: Process.setproctitle); a stand-in of the
# tests keeps its words apart: both are read as words.
gazebo_role() {
    local pid="$1" world="$2" part parts=() line="" words=() i path
    GAZEBO_ROLE=""
    mapfile -d '' -t parts 2> /dev/null < "/proc/$pid/cmdline" || return 1
    for part in "${parts[@]}"; do
        if [ -n "$part" ]; then
            line+="${line:+ }$part"
        fi
    done
    read -r -a words <<< "$line"
    for ((i = 0; i + 1 < ${#words[@]}; i++)); do
        if [ "${words[i]##*/}" = gz ] && [ "${words[i + 1]}" = sim ]; then
            break
        fi
    done
    [ $((i + 1)) -lt ${#words[@]} ] || return 1
    if [[ $line == *" -s "* ]]; then
        path="${line##* -s }"  # PX4 gives the world last: gz sim ... -s <world>
        [[ $path == /* ]] || path="/proc/$pid/cwd/$path"
        path="$(readlink -f -- "$path")" || return 1
        if [ -d "$world" ]; then
            [[ $path == "$world"/*.sdf ]] || return 1
        else
            [ "$path" = "$world" ] || return 1
        fi
        GAZEBO_ROLE=sunucu
    elif [[ "$line " == *" -g "* ]]; then
        GAZEBO_ROLE=arayuz
    else
        return 1  # gz sim --versions, --help ...
    fi
}

# Whether the environment of process <pid> holds <mark> ("NAME=value"). A program that sets it (sim-ac, sim-baslat)
# hands it down to all it starts: make, PX4, the shell PX4 starts Gazebo with, Gazebo. gz's title does not reach it:
# the title is shorter than the words it replaces ("ruby /usr/bin/gz sim ..."), and Ruby writes it over them only.
has_mark() {
    local variable variables=()
    mapfile -d '' -t variables 2> /dev/null < "/proc/$1/environ" || return 1
    for variable in "${variables[@]}"; do
        if [ "$variable" = "$2" ]; then
            return 0
        fi
    done
    return 1
}

# The Gazebo processes of the user whose environment holds <mark> and whose world is <world> (gazebo_role):
# "<pid> <start> <role>" a line each
gazebo_of() {
    local mark="$1" world entry pid start
    world="$(readlink -f -- "$2")" || return 0
    for entry in /proc/[0-9]*; do
        pid="${entry#/proc/}"
        if [ -O "$entry" ] && gazebo_role "$pid" "$world" && has_mark "$pid" "$mark" &&
            start="$(stat_field "$pid" 22)"; then
            echo "$pid $start $GAZEBO_ROLE"
        fi
    done
}

# Closes the Gazebo of gazebo_of <mark> <world> as gz sim closes its own: Ctrl+C (SIGINT, on which it ends cleanly),
# and SIGKILL to what still runs GZ_WAIT seconds later. Says first <what> and the pids. Ends with 1 if there was none.
close_gazebo() {
    local what="$1" found=() item pid start pids=() alive=() looks
    mapfile -t found < <(gazebo_of "$2" "$3")
    [ ${#found[@]} -gt 0 ] || return 1
    for item in "${found[@]}"; do
        read -r pid start _ <<< "$item"
        pids+=("$pid")
        kill -INT "$pid" 2> /dev/null || true
    done
    say "$what (pid ${pids[*]}); kapatılıyor."
    # A look every 0.2 s, GZ_WAIT * 5 times: at least GZ_WAIT seconds
    for ((looks = GZ_WAIT * 5; looks >= 0; looks--)); do
        alive=()
        for item in "${found[@]}"; do
            read -r pid start _ <<< "$item"
            if runs_since "$pid" "$start"; then
                alive+=("$pid")
            fi
        done
        if [ ${#alive[@]} -eq 0 ] || [ "$looks" -eq 0 ]; then
            break
        fi
        sleep 0.2
    done
    if [ ${#alive[@]} -eq 0 ]; then
        say "Gazebo kapandı."
        return 0
    fi
    for item in "${found[@]}"; do
        read -r pid start _ <<< "$item"
        if runs_since "$pid" "$start"; then
            kill -KILL "$pid" 2> /dev/null || true
        fi
    done
    say "NOT: Gazebo $GZ_WAIT saniyede kapanmadı; zorla kapatıldı (SIGKILL): pid ${alive[*]}"
}
