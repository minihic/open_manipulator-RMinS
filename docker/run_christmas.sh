#!/usr/bin/env bash
# Host-side wrapper for `make christmas`: plays the Sleigh Ride track on this
# computer while the container runs the Christmas program, then stops it again.
#
#   make christmas
#   ./docker/run_christmas.sh                  # same thing
#   CHRISTMAS_MUSIC=/path/to/track.ogg ./docker/run_christmas.sh
#   CHRISTMAS_MUSIC= ./docker/run_christmas.sh # no music
set -o pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(dirname -- "$script_dir")"

ENV_FILE="${ENV_FILE:-.env}"
case "$ENV_FILE" in
    /*) ;;
    *) ENV_FILE="$repo_root/$ENV_FILE" ;;
esac

COMPOSE=(docker compose --env-file "$ENV_FILE" -p open-manipulator-x-project -f "$script_dir/compose.yaml")
ROS_SETUP='source /opt/ros/jazzy/setup.bash && source /workspace/install/setup.bash'
PROGRAM='python3 open_manipulator_demos/open_manipulator_demos/examples/Christmas-Program.py'
MUSIC="${CHRISTMAS_MUSIC-$repo_root/Sleigh Ride (8-Bit Version).ogg}"

player_pid=''

stop_music() {
    if [ -n "$player_pid" ]; then
        kill "$player_pid" 2>/dev/null
        wait "$player_pid" 2>/dev/null
        player_pid=''
    fi
}

trap stop_music EXIT INT TERM

start_music() {
    [ -n "$MUSIC" ] || return 0
    if [ ! -f "$MUSIC" ]; then
        echo "warning: '$MUSIC' not found; running without music" >&2
        return 0
    fi

    # ffplay is the least fussy player for ogg on a desktop session; fall back
    # to PulseAudio/PipeWire clients if it is not installed.
    if command -v ffplay > /dev/null 2>&1; then
        ffplay -nodisp -autoexit -loop 0 -loglevel error "$MUSIC" > /dev/null 2>&1 &
    elif command -v paplay > /dev/null 2>&1; then
        ( while :; do paplay "$MUSIC" || break; done ) &
    elif command -v pw-play > /dev/null 2>&1; then
        ( while :; do pw-play "$MUSIC" || break; done ) &
    else
        echo "warning: no audio player found (ffplay, paplay or pw-play); running without music" >&2
        return 0
    fi

    player_pid=$!
    echo "Playing '$(basename -- "$MUSIC")' while the robot builds the tower."
}

start_music

# The arm stack has to be running already (`make run` in another terminal); this
# wrapper only plays the music and runs the program.
"${COMPOSE[@]}" exec -T ros bash -lc \
    "cd /workspace/src/open_manipulator && $ROS_SETUP && $PROGRAM $*"
status=$?

stop_music
exit "$status"
