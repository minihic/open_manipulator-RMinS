#!/usr/bin/env bash
# Host-side wrapper for `make christmas`: plays the Sleigh Ride track on this
# computer while the container runs the Christmas program.
#
# The music is never cut off mid-track: it loops while the robot works, and when
# the program ends the wrapper lets the pass that is already playing finish
# before it exits. The arm keeps holding its final pose while that happens.
#
#   make christmas
#   ./docker/run_christmas.sh                  # same thing
#   CHRISTMAS_MUSIC=/path/to/track.ogg ./docker/run_christmas.sh
#   CHRISTMAS_MUSIC_LOOP=0 ./docker/run_christmas.sh   # one pass, no looping
#   CHRISTMAS_MUSIC= ./docker/run_christmas.sh         # no music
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
MUSIC_LOOP="${CHRISTMAS_MUSIC_LOOP:-1}"

stop_flag="$(mktemp -t christmas-music.XXXXXX)"
rm -f "$stop_flag"
player_pid=''

stop_music() {
    [ -n "$player_pid" ] || return 0
    kill "$player_pid" 2>/dev/null
    pkill -P "$player_pid" 2>/dev/null
    wait "$player_pid" 2>/dev/null
    player_pid=''
}

cleanup() {
    stop_music
    rm -f "$stop_flag"
}
trap cleanup EXIT INT TERM

# One pass of the track. `ffplay` is the least fussy ogg player on a desktop
# session; PulseAudio/PipeWire clients are the fallback.
play_once() {
    if command -v ffplay > /dev/null 2>&1; then
        ffplay -nodisp -autoexit -loglevel error "$MUSIC"
    elif command -v paplay > /dev/null 2>&1; then
        paplay "$MUSIC"
    elif command -v pw-play > /dev/null 2>&1; then
        pw-play "$MUSIC"
    else
        return 127
    fi
}

music_loop() {
    while [ ! -e "$stop_flag" ] && play_once; do :; done
}

start_music() {
    [ -n "$MUSIC" ] || return 0
    if [ ! -f "$MUSIC" ]; then
        echo "warning: '$MUSIC' not found; running without music" >&2
        return 0
    fi
    if ! command -v ffplay > /dev/null 2>&1 &&
        ! command -v paplay > /dev/null 2>&1 &&
        ! command -v pw-play > /dev/null 2>&1; then
        echo "warning: no audio player found (ffplay, paplay or pw-play); running without music" >&2
        return 0
    fi

    echo "Playing '$(basename -- "$MUSIC")' while the robot builds the tower."
    if [ "$MUSIC_LOOP" = 0 ]; then
        play_once > /dev/null 2>&1 &
    else
        music_loop > /dev/null 2>&1 &
    fi
    player_pid=$!
}

start_music

# The arm stack has to be running already (`make run` in another terminal); this
# wrapper only plays the music and runs the program.
"${COMPOSE[@]}" exec -T ros bash -lc \
    "cd /workspace/src/open_manipulator && $ROS_SETUP && $PROGRAM $*"
status=$?

# Ask the loop to stop after the pass it is playing, then wait for that pass to
# reach its end - the track is never cut off mid-song.
if [ -n "$player_pid" ] && kill -0 "$player_pid" 2>/dev/null; then
    touch "$stop_flag"
    echo "Robot finished; letting the music play to the end..."
    wait "$player_pid" 2>/dev/null
fi
player_pid=''

exit "$status"
