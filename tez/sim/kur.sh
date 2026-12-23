#!/usr/bin/env bash
# Makes the worlds in tez/sim/worlds/, the models in tez/sim/models/ and the airframes in tez/sim/airframes/
# visible to PX4 and builds the Gazebo plugins in tez/sim/plugins/, so that `make px4_sitl gz_<model>_<world>`
# works. Puts the short commands of tez/sim/komutlar/ (sim_rota, sim_dur, sim_kayit ...) into ~/.local/bin, so that
# they run in every terminal, from any folder. Run after cloning the repository and building PX4 once
# (make px4_sitl), and after every `git pull`. With --denetle it changes nothing and checks the set-up instead.
set -e
shopt -s nullglob  # a folder with nothing to link gives no names, not the pattern itself ("*.sdf")

REPO="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
# kur.sh --denetle (sim_kur --denetle): only looks at what this script sets up and says what is wrong
# (tez/sim/kurulum_denetimi.py); it changes nothing and needs no PX4 build, so it comes before anything else.
if [ "${1:-}" = --denetle ]; then
    shift
    exec python3 -B "$REPO/tez/sim/kurulum_denetimi.py" "$@"
fi
OUR_WORLDS="$REPO/tez/sim/worlds"
PX4_WORLDS="$REPO/Tools/simulation/gz/worlds"
OUR_MODELS="$REPO/tez/sim/models"
PX4_MODELS="$REPO/Tools/simulation/gz/models"
OUR_AIRFRAMES="$REPO/tez/sim/airframes"
PX4_AIRFRAMES="$REPO/ROMFS/px4fmu_common/init.d-posix/airframes"
BUILD_AIRFRAMES="$REPO/build/px4_sitl_default/etc/init.d-posix/airframes"
# --git-path finds the exclude file git really reads, also in a git worktree (whose own git folder has none)
REPO_EXCLUDE="$(git -C "$REPO" rev-parse --path-format=absolute --git-path info/exclude)"
OUR_PLUGINS="$REPO/tez/sim/plugins"
PX4_PLUGINS="$REPO/build/px4_sitl_default/src/modules/simulation/gz_plugins"
EXCLUDE="$(git -C "$REPO/Tools/simulation/gz" rev-parse --path-format=absolute --git-path info/exclude)"
OUR_COMMANDS="$REPO/tez/sim/komutlar"
# Where Ubuntu looks for a user's own programs: ~/.profile puts this folder on the PATH at login, if it is there then
BIN="$HOME/.local/bin"

# The airframes and the plugins are linked into PX4's build folder, and the make targets of the worlds appear when
# that build is configured again (the end of this script): PX4 has to be built first. This is checked before
# anything is linked, so that a run without a build leaves nothing half done. The file is looked for, not the
# folder: an older kur.sh made a part of build/px4_sitl_default itself.
if [ ! -f "$REPO/build/px4_sitl_default/CMakeCache.txt" ]; then
    echo "HATA: PX4 henüz derlenmemiş ($REPO/build/px4_sitl_default yok ya da eksik)."
    echo "Önce deponun kökünde make px4_sitl çalıştır, sonra bu betiği yeniden çalıştır."
    exit 1
fi

# A link whose file is gone (a world, model, airframe or plugin that was removed from tez/sim or renamed) is
# removed, with its exclude line. Only broken links that point into tez/sim or build/tez_sim_plugins of this
# repository are touched: PX4's own files and any other link are left alone.
remove_broken_links() {  # <folder> [<exclude file> <prefix of the lines in it>]
    local link line
    for link in "$1"/*; do
        if [ ! -L "$link" ] || [ -e "$link" ]; then
            continue
        fi
        case "$(readlink "$link")" in
        "$REPO/tez/sim/"* | "$REPO/build/tez_sim_plugins/"*) ;;
        *) continue ;;
        esac
        rm "$link"
        if [ -n "${2:-}" ]; then
            line="$3$(basename "$link")"
            grep -vxF -- "$line" "$2" > "$2.kur" || true
            cat "$2.kur" > "$2"
            rm -f "$2.kur"
        fi
        echo "bağlantı (symlink) silindi: $(basename "$link") (gösterdiği dosya artık yok)"
    done
}
remove_broken_links "$PX4_WORLDS" "$EXCLUDE" worlds/
remove_broken_links "$PX4_MODELS" "$EXCLUDE" models/
remove_broken_links "$PX4_AIRFRAMES" "$REPO_EXCLUDE" ROMFS/px4fmu_common/init.d-posix/airframes/
remove_broken_links "$BUILD_AIRFRAMES"
remove_broken_links "$PX4_PLUGINS"
# The same for the short commands, but a link into any tez/sim/komutlar folder counts: ~/.local/bin is outside the
# repository, so a link of a clone that was moved or deleted is broken there too. Nothing else in it is touched.
for link in "$BIN"/*; do
    if [ -L "$link" ] && [ ! -e "$link" ] && [[ "$(readlink "$link")" == */tez/sim/komutlar/* ]]; then
        rm "$link"
        echo "kısa komut silindi: $(basename "$link") (gösterdiği dosya artık yok)"
    fi
done

for world in "$OUR_WORLDS"/*.sdf; do
    name="$(basename "$world")"
    if [ -e "$PX4_WORLDS/$name" ] && [ ! -L "$PX4_WORLDS/$name" ]; then
        echo "ATLANDI $name: PX4'te bu adla bir dünya zaten var"
        continue
    fi
    ln -sfn "$world" "$PX4_WORLDS/$name"
    grep -qxF "worlds/$name" "$EXCLUDE" || echo "worlds/$name" >> "$EXCLUDE"
    echo "PX4'e tanıtıldı: $name"
done

for model in "$OUR_MODELS"/*/; do
    name="$(basename "$model")"
    if [ -e "$PX4_MODELS/$name" ] && [ ! -L "$PX4_MODELS/$name" ]; then
        echo "ATLANDI $name: PX4'te bu adla bir model zaten var"
        continue
    fi
    ln -sfn "${model%/}" "$PX4_MODELS/$name"
    grep -qxF "models/$name" "$EXCLUDE" || echo "models/$name" >> "$EXCLUDE"
    echo "PX4'e tanıtıldı: $name"
done

# An airframe is needed in two places: next to PX4's own airframes, where the build finds the model names for
# the make targets, and in the build folder, where PX4 looks for it when it starts.
for airframe in "$OUR_AIRFRAMES"/*; do
    name="$(basename "$airframe")"
    # A name with a dot (<airframe>.post: what PX4 runs after its MAVLink links) is no airframe for PX4 (rcS skips it)
    # and only PX4's start reads it: it goes into the build folder only. Next to PX4's own airframes the CMake of the
    # gz bridge would make make targets of it, as of every *_gz_* file there (gz_x500_kamera_35.post_duz_alan).
    if [[ "$name" == *.* ]]; then
        if [ -e "$BUILD_AIRFRAMES/$name" ] && [ ! -L "$BUILD_AIRFRAMES/$name" ]; then
            echo "ATLANDI $name: PX4'te bu adla bir dosya zaten var"
        elif [ -d "$BUILD_AIRFRAMES" ]; then
            ln -sfn "$airframe" "$BUILD_AIRFRAMES/$name"
            echo "PX4'e tanıtıldı: $name"
        else
            echo "NOT: $name henüz hazır değil: PX4'ü bir kez derle (make px4_sitl), sonra bu betiği yeniden çalıştır"
        fi
        continue
    fi
    if [ -e "$PX4_AIRFRAMES/$name" ] && [ ! -L "$PX4_AIRFRAMES/$name" ]; then
        echo "ATLANDI $name: PX4'te bu adla bir airframe zaten var"
        continue
    fi
    ln -sfn "$airframe" "$PX4_AIRFRAMES/$name"
    grep -qxF "ROMFS/px4fmu_common/init.d-posix/airframes/$name" "$REPO_EXCLUDE" || echo "ROMFS/px4fmu_common/init.d-posix/airframes/$name" >> "$REPO_EXCLUDE"
    if [ -d "$BUILD_AIRFRAMES" ]; then
        ln -sfn "$airframe" "$BUILD_AIRFRAMES/$name"
        echo "PX4'e tanıtıldı: $name"
    else
        echo "NOT: $name henüz hazır değil: PX4'ü bir kez derle (make px4_sitl), sonra bu betiği yeniden çalıştır"
    fi
done

# A file of the same name in ~/.local/bin, or a link that shows somewhere else (e.g. another clone of the
# repository), belongs to someone else and is left as it is.
mkdir -p "$BIN"
commands=()
for command in "$OUR_COMMANDS"/*; do
    name="$(basename "$command")"
    if [ -L "$BIN/$name" ] && [ "$(readlink -f "$BIN/$name")" != "$(readlink -f "$command")" ]; then
        echo "ATLANDI $name: $BIN/$name başka bir yeri gösteriyor ($(readlink "$BIN/$name")); dokunulmadı."
        echo "        Bu depodakini kullanmak için onu sil (rm $BIN/$name), sonra bu betiği yeniden çalıştır"
        continue
    fi
    if [ -e "$BIN/$name" ] && [ ! -L "$BIN/$name" ]; then
        echo "ATLANDI $name: $BIN'de bu adla bir dosya var; dokunulmadı"
        continue
    fi
    ln -sfn "$command" "$BIN/$name"
    case "$name" in
    ozet | karsilastir) ;;  # sim_ozet and sim_karsilastir by their old names: linked, not told
    *) commands+=("$name") ;;
    esac
done

for plugin in "$OUR_PLUGINS"/*/; do
    name="$(basename "$plugin")"
    out="$REPO/build/tez_sim_plugins/$name"
    if ! output="$(cmake -S "$plugin" -B "$out" -DCMAKE_BUILD_TYPE=Release 2>&1 && cmake --build "$out" 2>&1)"; then
        echo "$output"
        echo "HATA: $name eklentisi derlenemedi"
        exit 1
    fi
    mkdir -p "$PX4_PLUGINS"
    for library in "$out"/lib*.so; do
        library_name="$(basename "$library")"
        if [ -e "$PX4_PLUGINS/$library_name" ] && [ ! -L "$PX4_PLUGINS/$library_name" ]; then
            echo "ATLANDI $library_name: PX4'te bu adla bir eklenti zaten var"
            continue
        fi
        ln -sfn "$library" "$PX4_PLUGINS/$library_name"
    done
    echo "derlendi $name"
done

# PX4 lists the worlds only while configuring the build; configure again so the new make targets exist.
# The output of the configure step is shown only if it fails.
if [ -f "$REPO/build/px4_sitl_default/CMakeCache.txt" ]; then
    if ! output="$(cmake "$REPO/build/px4_sitl_default" 2>&1)"; then
        echo "$output"
        echo "HATA: PX4 derlemesi yapılandırılamadı"
        exit 1
    fi
fi
echo "kısa komutlar (her klasörden; ne yaptığı: <komut> --help): ${commands[*]}"
case ":$PATH:" in
*":$BIN:"*) ;;
*)
    echo "NOT: $BIN PATH'te değil: kısa komutlar için oturumu kapatıp aç (Ubuntu ~/.profile ekler)."
    echo "     Beklemeden yalnız bu terminalde kullanmak için: source ~/.profile"
    ;;
esac
echo "bitti"
