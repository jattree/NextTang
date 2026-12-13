#!/usr/bin/env bash
# Build the ZX Spectrum Next core for the Tang Nano 20K (v3923).
#
# Profiles: skeleton (lists sources only) and first (the Nano shell: clocks,
# SDRAM ports A, B and C, hdmi_frame HDMI with sound, the amplifier, keys and
# the debugger over the debug UART; see nexttang_nano20k_zxnext.v).
#   build_zxnext.sh --profile first --output ABSOLUTE_EMPTY_DIR [--controls usb|db9|matrix] [--sprite-lutram 0-5] [--boot-image FILE]
# --boot-image FILE replaces the diagnostic boot ROM with an image of at most
# 8 KiB, such as the Next's own boot loader from scripts/build_next_ipl.sh
# (FILE.notice holds its licence notice), as the Console's driver does.
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
repo_root=$(cd -- "$script_dir/../.." && pwd -P)

profile=
output_dir=
boot_image=
place_option=1
map_option=1     # --map 1-4: Gowin's LUT mapping mode (2: LUT5-oriented, no more LUTs)
route_option=1   # 2026-11-12: place 1 / route 1 meets timing with nothing violated (HDMI sound
                 # +0.025 ns, 10 of 10 boots; no sound +0.284 ns, 15 of 15). Gowin's result
                 # moves with any change: check the report and boot-test every new build.
print_sources=0
# Defaults: the complete Nano image (2026-11-12): HDMI picture with sound, SD,
# keys and the debugger on the debug UART (which also reaches the BL616's USB
# serial). Booted NextZXOS 10 of 10 with a clean timing report.
controls=usb
sprite_lutram=0
audio=1          # --audio 0 none, 1 HDMI, 2 the on-board amplifier, 3 both (needs --status-line 0;
                 # 3 did not meet timing in any placement tried, 2026-11-12)
status_line=0    # --status-line 1: the debug status line (about 1,000 cells; use with --audio 0)
pi_pins=0        # --pi-pins 1: the Pi debug slave on a Pi Zero's SPI (header 25-28) instead
companion=0      # --companion 1: a USB keyboard through the BL616's FPGA-Companion firmware; the
                 # Companion then takes the Nano's USB-C port as a host (no laptop debugger on it)
word_cache=2     # --word-cache 2 or 4: the SDRAM service keeps that many words the CPU last read and
                 # answers reads of them at the official SRAM's timing (14 and 28 MHz run faster);
                 # 0: none. 2 is the default: the image in the reference board's flash uses it
esp_uart=0       # --esp-uart 2: the Next's ESP UART on header pins 71 (out) and 72 (in) for an ESP-01;
                 # 1: to the BL616 on pins 69/70 (experiments; needs --companion 1 and our BL616 firmware)
pi_i2s=0         # --pi-i2s 1: with --pi-pins 1, the Pi's I2S audio into the Next (header 77/31/42;
                 # 85% logic without --companion; with it, 88% and timing failed, 2026-11-14)
video_probe=0    # --video-probe 1: H on the debug UART, a line about the HDMI picture path
rtc=0            # --rtc 1: a real-time clock in fabric at the DS1307's address (set from the debug UART or NextZXOS)
rewind_ring=0    # --rewind-ring 1: the rewind ring's checkpoints (with --rzx 3; host/rzx_session.py --ring)
dirty_probe=0    # --dirty-probe 1: d on the debug UART, the blocks of memory written since the last d
divider_skew=0   # --divider-skew 1-3 (diagnostic): start the 7 MHz divider that many 28 MHz cycles late;
                 # 4: the 14 MHz divider one cycle late
rzx=0            # --rzx 1: the RZX input recorder on the debug UART (Z / z; host/rzx_capture.py);
                 # 2: the RZX player (P; host/rzx_play.py); 3: both
while (($#)); do
    case "$1" in
        --profile) [[ $# -ge 2 ]] || exit 2; profile=$2; shift 2 ;;
        --output) [[ $# -ge 2 ]] || exit 2; output_dir=$2; shift 2 ;;
        --place) [[ $# -ge 2 && $2 == [0-9] ]] || exit 2; place_option=$2; shift 2 ;;
        --map) [[ $# -ge 2 && $2 == [1-4] ]] || exit 2; map_option=$2; shift 2 ;;
        --route) [[ $# -ge 2 && $2 == [0-9] ]] || exit 2; route_option=$2; shift 2 ;;
        --boot-image) [[ $# -ge 2 ]] || exit 2; boot_image=$2; shift 2 ;;
        --sprite-lutram) [[ $# -ge 2 && $2 == [0-5] ]] || exit 2; sprite_lutram=$2; shift 2 ;;
        --controls) [[ $# -ge 2 && $2 =~ ^(usb|db9|matrix)$ ]] || exit 2; controls=$2; shift 2 ;;
        --audio) [[ $# -ge 2 && $2 == [0-3] ]] || exit 2; audio=$2; shift 2 ;;
        --status-line) [[ $# -ge 2 && $2 == [01] ]] || exit 2; status_line=$2; shift 2 ;;
        --pi-pins) [[ $# -ge 2 && $2 == [01] ]] || exit 2; pi_pins=$2; shift 2 ;;
        --companion) [[ $# -ge 2 && $2 == [01] ]] || exit 2; companion=$2; shift 2 ;;
        --esp-uart) [[ $# -ge 2 && $2 == [0-2] ]] || exit 2; esp_uart=$2; shift 2 ;;
        --word-cache) [[ $# -ge 2 && $2 == [024] ]] || exit 2; word_cache=$2; shift 2 ;;
        --pi-i2s) [[ $# -ge 2 && $2 == [01] ]] || exit 2; pi_i2s=$2; shift 2 ;;
        --rzx) [[ $# -ge 2 && $2 == [0-3] ]] || exit 2; rzx=$2; shift 2 ;;
        --video-probe) [[ $# -ge 2 && $2 == [01] ]] || exit 2; video_probe=$2; shift 2 ;;
        --rewind-ring) [[ $# -ge 2 && $2 == [01] ]] || exit 2; rewind_ring=$2; shift 2 ;;
        --rtc) [[ $# -ge 2 && $2 == [01] ]] || exit 2; rtc=$2; shift 2 ;;
        --dirty-probe) [[ $# -ge 2 && $2 == [01] ]] || exit 2; dirty_probe=$2; shift 2 ;;
        --divider-skew) [[ $# -ge 2 && $2 == [0-4] ]] || exit 2; divider_skew=$2; shift 2 ;;
        --toolchain|--vendor-source) [[ $# -ge 2 ]] || exit 2; shift 2 ;;
        --print-sources) print_sources=1; shift ;;
        -h|--help)
            printf '%s\n' 'usage: boards/nano20k/build_zxnext.sh --profile skeleton|first [--print-sources] [--output DIR]' \
                '       [--controls usb|db9|matrix] [--sprite-lutram 0-5] [--boot-image FILE] [--audio 0-3] [--status-line 0|1] [--pi-pins 0|1] [--companion 0|1] [--esp-uart 0-2] [--word-cache 0|2|4] [--pi-i2s 0|1] [--rzx 0-3] [--video-probe 0|1] [--rewind-ring 0|1] [--dirty-probe 0|1] [--divider-skew 0-4] [--rtc 0|1] [--place N] [--route N] [--map 1-4]'
            exit 0 ;;
        *) printf 'nano20k zxnext build: unknown argument: %s\n' "$1" >&2; exit 2 ;;
    esac
done

[[ "$profile" == skeleton || "$profile" == first ]] || {
    printf 'nano20k zxnext build: profile not implemented: %s (skeleton or first)\n' "$profile" >&2
    exit 2
}

if [[ $controls == matrix && ( $pi_pins == 1 || $pi_i2s == 1 ) ]]; then
    echo 'nano20k: matrix reuses the Pi pins and header UART. Disconnect both.' >&2
    exit 2
fi

# The machine's sources come from the Console driver's list, so the two
# boards cannot drift apart on what the shared machine is.
mapfile -t console_sources < <("$repo_root/boards/console138k/build_zxnext.sh" --profile diagnostic --print-sources)
source_files=()
for source_file in "${console_sources[@]}"; do
    case "$source_file" in
        */boards/*|*/rtl/video/*|*/rtl/memory/nexttang_block_ram.v|*/rtl/audio/nexttang_zxnext_audio_pcm.v|*/rtl/clock/nexttang_machine_clock_enables.v|*/rtl/reset/nexttang_reset_release.v) ;;
        *) source_files+=("$source_file") ;;
    esac
done
# The core's own video files are part of the machine.
for source_file in "${console_sources[@]}"; do
    case "$source_file" in
        */rtl/video/layer2.vhd|*/rtl/video/lores.vhd|*/rtl/video/sprites.vhd|*/rtl/video/tilemap.vhd|*/rtl/video/zxula_timing.vhd|*/rtl/video/zxula.vhd)
            source_files+=("$source_file") ;;
    esac
done
source_files+=(
    "$repo_root/rtl/reset/nexttang_reset_release.v"
    "$repo_root/rtl/clock/nexttang_machine_clock_enables.v"
    "$repo_root/rtl/memory/nexttang_sdr_sdram_service.v"
    "$repo_root/rtl/input/nexttang_keyboard_matrix.v"
    "$repo_root/rtl/input/nexttang_companion_keyboard.v"
)
if [[ $controls != usb ]]; then
    source_files+=("$repo_root/rtl/input/nexttang_direct_controls.v")
fi
source_files+=(
    "$repo_root/rtl/input/nexttang_usb_keyboard_matrix.v"
    "$repo_root/rtl/input/nexttang_usb_next_keyboard.v"
    "$repo_root/rtl/input/keymaps.vhd"
    "$repo_root/rtl/input/membrane.vhd"
    "$repo_root/rtl/peripherals/nexttang_rtc.v"
    "$repo_root/rtl/debug/nexttang_rzx_logger.v"
    "$repo_root/rtl/debug/nexttang_rzx_uart.v"
    "$repo_root/rtl/debug/nexttang_rzx_play_link.v"
    "$repo_root/rtl/debug/nexttang_rzx_player.vhd"
    "$repo_root/rtl/debug/nexttang_video_probe.v"
    "$repo_root/rtl/debug/nexttang_dirty_blocks.v"
    "$repo_root/rtl/debug/nexttang_dirty_probe.v"
    "$repo_root/rtl/debug/nexttang_rewind_store.v"
    "$repo_root/rtl/debug/nexttang_ring_control.v"
    "$repo_root/rtl/video/hdmi_frame.vhd"
    "$repo_root/rtl/video/nexttang_tmds_encoder.v"
    "$repo_root/rtl/video/nexttang_hdmi_island_timing.v"
    "$repo_root/rtl/video/nexttang_hdmi_audio_out.sv"
    "$repo_root/rtl/video/hdmi/packet_picker.sv"
    "$repo_root/rtl/video/hdmi/packet_assembler.sv"
    "$repo_root/rtl/video/hdmi/audio_clock_regeneration_packet.sv"
    "$repo_root/rtl/video/hdmi/audio_sample_packet.sv"
    "$repo_root/rtl/video/hdmi/auxiliary_video_information_info_frame.sv"
    "$repo_root/rtl/video/hdmi/source_product_description_info_frame.sv"
    "$repo_root/rtl/video/hdmi/audio_info_frame.sv"
    "$repo_root/rtl/video/hdmi/tmds_channel.sv"
    "$repo_root/rtl/audio/nexttang_zxnext_audio_pcm.v"
    "$repo_root/rtl/audio/nexttang_i2s_transmitter.v"
    "$repo_root/boards/nano20k/nexttang_nano20k_zxnext.v"
    "$repo_root/boards/nano20k/nano20k_v3923.cst"
    "$repo_root/boards/nano20k/nano20k_zxnext.sdc"
    "$repo_root/boards/nano20k/nano20k_zxnext.gsc"
)
# the Console's list may already carry some of these
mapfile -t source_files < <(printf '%s\n' "${source_files[@]}" | awk '!seen[$0]++')

if ((print_sources)); then
    printf '%s\n' nexttang_nano20k_zxnext "${source_files[@]}"
    exit 0
fi

if [[ "$profile" == skeleton ]]; then
    printf '%s\n' 'nano20k zxnext build: the skeleton profile only lists sources (--print-sources)' >&2
    exit 2
fi
[[ "$output_dir" == /* && -d "$output_dir" ]] || {
    printf '%s\n' 'nano20k zxnext build: --output must be an existing absolute directory' >&2
    exit 2
}
[[ -z $(find "$output_dir" -mindepth 1 -maxdepth 1 -print -quit) ]] || {
    printf 'nano20k zxnext build: output directory is not empty: %s\n' "$output_dir" >&2
    exit 2
}
base_name=nexttang_nano20k_zxnext
if [[ -n "$boot_image" ]]; then
    [[ "$boot_image" == /* && -s "$boot_image" && -s "$boot_image.notice" ]] || {
        printf '%s\n' 'nano20k zxnext build: --boot-image needs an absolute FILE and FILE.notice' >&2
        exit 2
    }
    python3 "$repo_root/scripts/build_diagnostic_boot.py" --binary "$boot_image" \
        --notice-file "$boot_image.notice" --output "$output_dir/bootrom.vhd" || exit 1
    for i in "${!source_files[@]}"; do
        [[ "${source_files[$i]}" == */rtl/core/nexttang_diagnostic_bootrom.vhd ]] && source_files[i]="$output_dir/bootrom.vhd"
    done
fi
if [[ "$esp_uart" == 1 && "$companion" != 1 ]]; then
    printf '%s\n' 'nano20k zxnext build: --esp-uart 1 (to the BL616) needs --companion 1' >&2
    exit 2
fi
if [[ "$audio" != 0 && "$status_line" == 1 ]]; then
    printf '%s\n' 'nano20k zxnext build: sound and the status line do not fit together (--audio 0 or --status-line 0)' >&2
    exit 2
fi
# The build options are localparams in the shell; a copy carries the chosen values.
shell_source="$repo_root/boards/nano20k/nexttang_nano20k_zxnext.v"
# Generate the mode definitions and matching pin file together. The default
# image retains the LED outputs and must never be used with direct switches.
: >"$output_dir/nexttang_nano20k_zxnext.v"
if [[ $controls != usb ]]; then
    echo 'Experimental direct switches. Check carrier and flash fallback before connecting.' >&2
    echo '`define NEXTTANG_DB9' >>"$output_dir/nexttang_nano20k_zxnext.v"
    if [[ $controls == matrix ]]; then
        echo '`define NEXTTANG_MATRIX' >>"$output_dir/nexttang_nano20k_zxnext.v"
    fi
    base_pins="$repo_root/boards/nano20k/nano20k_v3923.cst"
    pins="$output_dir/nano20k_$controls.cst"
    awk -v mode="$controls" '
        /^IO_(LOC|PORT) "led\[/ { next }
        mode == "matrix" && /^IO_(LOC|PORT) "(pi_|debug_uart_|sd_dat[12]")/ { next }
        /^IO_/ { print }
    ' "$base_pins" >"$pins"
    cat "$repo_root/boards/nano20k/nano20k_$controls.cst" >>"$pins"
    for i in "${!source_files[@]}"; do
        [[ "${source_files[$i]}" == "$base_pins" ]] && source_files[i]="$pins"
    done
fi
sed -e "s/^    localparam integer AUDIO = [0-3];/    localparam integer AUDIO = $audio;/" \
    -e "s/^    localparam integer STATUS_LINE = [01];/    localparam integer STATUS_LINE = $status_line;/" \
    -e "s/^    localparam integer PI_SPI_PINS = [01];/    localparam integer PI_SPI_PINS = $pi_pins;/" \
    -e "s/^    localparam integer COMPANION = [01];/    localparam integer COMPANION = $companion;/" \
    -e "s/^    localparam integer ESP_UART = [0-2];/    localparam integer ESP_UART = $esp_uart;/" \
    -e "s/^    localparam integer WORD_CACHE = [024];/    localparam integer WORD_CACHE = $word_cache;/" \
    -e "s/^    localparam integer PI_I2S = [01];/    localparam integer PI_I2S = $pi_i2s;/" \
    -e "s/^    localparam integer RZX = [0-3];/    localparam integer RZX = $rzx;/" \
    -e "s/^    localparam integer VIDEO_PROBE = [01];/    localparam integer VIDEO_PROBE = $video_probe;/" \
    -e "s/^    localparam integer REWIND_RING = [01];/    localparam integer REWIND_RING = $rewind_ring;/" \
    -e "s/^    localparam integer RTC = [01];/    localparam integer RTC = $rtc;/" \
    -e "s/^    localparam integer DIRTY_PROBE = [01];/    localparam integer DIRTY_PROBE = $dirty_probe;/" \
    -e "s/^    localparam integer DIVIDER_SKEW = [0-4];/    localparam integer DIVIDER_SKEW = $divider_skew;/" \
    "$shell_source" >>"$output_dir/nexttang_nano20k_zxnext.v"
for option in "AUDIO = $audio" "STATUS_LINE = $status_line" "PI_SPI_PINS = $pi_pins" "COMPANION = $companion" "ESP_UART = $esp_uart" "WORD_CACHE = $word_cache" \
              "PI_I2S = $pi_i2s" "RZX = $rzx" "VIDEO_PROBE = $video_probe" "REWIND_RING = $rewind_ring" "RTC = $rtc" "DIRTY_PROBE = $dirty_probe" "DIVIDER_SKEW = $divider_skew"; do
    grep -q "^    localparam integer $option;" "$output_dir/nexttang_nano20k_zxnext.v" || {
        printf 'nano20k zxnext build: could not set %s in the shell\n' "$option" >&2; exit 1; }
done
for i in "${!source_files[@]}"; do
    [[ "${source_files[$i]}" == "$shell_source" ]] && source_files[i]="$output_dir/nexttang_nano20k_zxnext.v"
done
# Without the status line its registers are gone, and so are the SDC lines naming them.
if [[ "$status_line" == 0 ]]; then
    sdc_source="$repo_root/boards/nano20k/nano20k_zxnext.sdc"
    grep -v 'machine/status_uart/' "$sdc_source" >"$output_dir/nano20k_zxnext.sdc"
    for i in "${!source_files[@]}"; do
        [[ "${source_files[$i]}" == "$sdc_source" ]] && source_files[i]="$output_dir/nano20k_zxnext.sdc"
    done
fi
# Each of the five 128 x 8 sprite attribute memories otherwise consumes a
# whole BSRAM on this part. Trade only the requested number for LUT RAM.
if ((sprite_lutram)); then
    gsc_source="$repo_root/boards/nano20k/nano20k_zxnext.gsc"
    gsc="$output_dir/nano20k_zxnext.gsc"
    cp "$gsc_source" "$gsc"
    for ((i=0; i<sprite_lutram; i++)); do
        printf 'INS "machine/core/sprite_mod/attr%d/ram" syn_ramstyle=distributed_ram;\n' "$i" >>"$gsc"
    done
    for i in "${!source_files[@]}"; do
        [[ "${source_files[$i]}" == "$gsc_source" ]] && source_files[i]="$gsc"
    done
fi
printf 'sprite_lutram=%s controls=%s word_cache=%s esp_uart=%s audio=%s status_line=%s pi_pins=%s companion=%s pi_i2s=%s rzx=%s video_probe=%s divider_skew=%s place=%s route=%s map=%s rtc=%s rewind_ring=%s dirty_probe=%s\n' "$sprite_lutram" "$controls" "$word_cache" "$esp_uart" "$audio" "$status_line" "$pi_pins" "$companion" "$pi_i2s" "$rzx" "$video_probe" "$divider_skew" \
    "$place_option" "$route_option" "$map_option" "$rtc" "$rewind_ring" "$dirty_probe" >"$output_dir/build-options.txt"
sha256sum "${source_files[@]}" >"$output_dir/source-sha256.txt"
{
    printf 'set_device -device_version C GW2AR-LV18QN88C8/I7\n'
    printf 'set_option -top_module %s\n' "$base_name"
    printf 'set_option -output_base_name %s\n' "$base_name"
    printf 'set_option -vhdl_std vhd2008\n'
    printf 'set_option -verilog_std sysv2017\n'
    printf 'set_option -gen_text_timing_rpt 1\n'
    printf 'set_option -use_sspi_as_gpio 1\n'
    printf 'set_option -map_option %s\n' "$map_option"
    printf 'set_option -place_option %s\n' "$place_option"
    printf 'set_option -route_option %s\n' "$route_option"
    # SDRAM command, address and data registers in their I/O cells, so the
    # interface timing does not move with placement (see the shell's ODDR).
    printf 'set_option -ireg_in_iob 1\n'
    printf 'set_option -oreg_in_iob 1\n'
    printf 'set_option -ioreg_in_iob 1\n'
    for source_file in "${source_files[@]}"; do
        printf 'add_file {%s}\n' "$source_file"
    done
    printf 'run all\n'
} >"$output_dir/$base_name.tcl"
cd -- "$output_dir"
gw_sh "$base_name.tcl" >build.log 2>&1 || { tail -20 build.log >&2; exit 1; }
[[ -s "impl/pnr/$base_name.fs" ]] || { printf '%s\n' 'nano20k zxnext build: no bitstream' >&2; exit 1; }
# A bitstream that misses timing is kept (placement sweeps compare them) but
# is not a success.
if ! python3 "$repo_root/scripts/check_timing.py" "impl/pnr/$base_name.tr"; then
    printf 'nano20k zxnext build: timing not met: %s\n' "$output_dir/impl/pnr/$base_name.fs" >&2
    exit 3
fi
printf 'nano20k zxnext build: %s\n' "$output_dir/impl/pnr/$base_name.fs"
