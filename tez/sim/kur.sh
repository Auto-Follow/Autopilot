#!/usr/bin/env bash
# Makes the worlds in tez/sim/worlds/ and the models in tez/sim/models/ visible to PX4 and builds the Gazebo
# plugins in tez/sim/plugins/, so that `make px4_sitl gz_x500_<world>` works. Run after cloning the repository
# and after every `git pull`.
set -e

REPO="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
OUR_WORLDS="$REPO/tez/sim/worlds"
PX4_WORLDS="$REPO/Tools/simulation/gz/worlds"
OUR_MODELS="$REPO/tez/sim/models"
PX4_MODELS="$REPO/Tools/simulation/gz/models"
OUR_PLUGINS="$REPO/tez/sim/plugins"
PX4_PLUGINS="$REPO/build/px4_sitl_default/src/modules/simulation/gz_plugins"
EXCLUDE="$(git -C "$REPO/Tools/simulation/gz" rev-parse --absolute-git-dir)/info/exclude"

for world in "$OUR_WORLDS"/*.sdf; do
    name="$(basename "$world")"
    if [ -e "$PX4_WORLDS/$name" ] && [ ! -L "$PX4_WORLDS/$name" ]; then
        echo "SKIPPED $name: PX4 already has a world with this name"
        continue
    fi
    ln -sfn "$world" "$PX4_WORLDS/$name"
    grep -qxF "worlds/$name" "$EXCLUDE" || echo "worlds/$name" >> "$EXCLUDE"
    echo "linked $name"
done

for model in "$OUR_MODELS"/*/; do
    name="$(basename "$model")"
    if [ -e "$PX4_MODELS/$name" ] && [ ! -L "$PX4_MODELS/$name" ]; then
        echo "SKIPPED $name: PX4 already has a model with this name"
        continue
    fi
    ln -sfn "${model%/}" "$PX4_MODELS/$name"
    grep -qxF "models/$name" "$EXCLUDE" || echo "models/$name" >> "$EXCLUDE"
    echo "linked $name"
done

for plugin in "$OUR_PLUGINS"/*/; do
    name="$(basename "$plugin")"
    out="$REPO/build/tez_sim_plugins/$name"
    if ! output="$(cmake -S "$plugin" -B "$out" -DCMAKE_BUILD_TYPE=Release 2>&1 && cmake --build "$out" 2>&1)"; then
        echo "$output"
        echo "ERROR: could not build the plugin $name"
        exit 1
    fi
    mkdir -p "$PX4_PLUGINS"
    ln -sfn "$out"/lib*.so "$PX4_PLUGINS/"
    echo "built $name"
done

# PX4 lists the worlds only while configuring the build; configure again so the new make targets exist.
# The output of the configure step is shown only if it fails.
if [ -f "$REPO/build/px4_sitl_default/CMakeCache.txt" ]; then
    if ! output="$(cmake "$REPO/build/px4_sitl_default" 2>&1)"; then
        echo "$output"
        echo "ERROR: could not configure the PX4 build"
        exit 1
    fi
fi
echo "done"
