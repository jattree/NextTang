# Shared inputs for the ZXNext trace runners. The clock-test ROM replaces
# the board ROM. The harness always uses the current enable generator, even
# when replaying a revision from before that entity existed.
plan=$("$repo_root/boards/console138k/build_zxnext.sh" --profile diagnostic --print-sources)
core_sources=()
while IFS= read -r source_file; do
    case "$source_file" in
        */nexttang_diagnostic_bootrom.vhd|*/nexttang_zxnext_cpu_enables.vhd|*/nexttang_rzx_player.vhd) ;;
        *.vhd) core_sources+=("$source_file") ;;
    esac
done <<<"$plan"

# GHDL resolves the player even for runs with playback disabled.
sim_sources=(
    "$repo_root/rtl/clock/nexttang_zxnext_cpu_enables.vhd"
    "$repo_root/rtl/debug/nexttang_rzx_player.vhd"
    "$repo_root/tests/sim/zxnext/cpu_clock_reference_pkg.vhd"
)
