#!/usr/bin/env python3
"""
Convert asciinema .cast file to MP4 video.

Uses pyte for terminal emulation and PIL + moviepy for video generation.

Usage:
    python scripts/utils/cast_to_mp4.py videos/demo.cast videos/demo.mp4
    python scripts/utils/cast_to_mp4.py videos/demo.cast videos/demo.mp4 --resolution 1920x1080

Requirements:
    pip install pyte pillow moviepy

Output:
    16:9 aspect ratio video suitable for Keynote/PowerPoint presentations.
    Default resolution: 1280x720 (720p)

Author: AgenticCRE team
"""

import json
import sys
from pathlib import Path
from typing import List, Tuple, Optional
import tempfile
import os

import pyte
from PIL import Image, ImageDraw, ImageFont


# Terminal color palette (monokai-ish)
COLORS = {
    'black': (39, 40, 34),
    'red': (249, 38, 114),
    'green': (166, 226, 46),
    'yellow': (244, 191, 117),
    'blue': (102, 217, 239),
    'magenta': (174, 129, 255),
    'cyan': (161, 239, 228),
    'white': (248, 248, 242),
    'default': (248, 248, 242),
    'brightblack': (117, 113, 94),
    'brightred': (249, 38, 114),
    'brightgreen': (166, 226, 46),
    'brightyellow': (244, 191, 117),
    'brightblue': (102, 217, 239),
    'brightmagenta': (174, 129, 255),
    'brightcyan': (161, 239, 228),
    'brightwhite': (249, 248, 245),
}

BG_COLOR = (39, 40, 34)  # Monokai background

# 16:9 aspect ratio resolutions
RESOLUTIONS = {
    '720p': (1280, 720),
    '1080p': (1920, 1080),
    '4k': (3840, 2160),
}


def get_color(color_name: str, default: Tuple[int, int, int]) -> Tuple[int, int, int]:
    """Convert pyte color name to RGB tuple."""
    if not color_name or color_name == 'default':
        return default

    # Handle hex RGB strings from pyte (e.g. "870000" for 256-color dark_red)
    if isinstance(color_name, str) and len(color_name) == 6:
        try:
            r = int(color_name[0:2], 16)
            g = int(color_name[2:4], 16)
            b = int(color_name[4:6], 16)
            return (r, g, b)
        except ValueError:
            pass

    # Handle indexed colors
    if isinstance(color_name, int) or (isinstance(color_name, str) and color_name.isdigit()):
        idx = int(color_name)
        # Basic 16 colors
        if idx < 16:
            color_names = ['black', 'red', 'green', 'yellow', 'blue', 'magenta', 'cyan', 'white',
                          'brightblack', 'brightred', 'brightgreen', 'brightyellow',
                          'brightblue', 'brightmagenta', 'brightcyan', 'brightwhite']
            return COLORS.get(color_names[idx], default)
        # 256 color palette (simplified)
        return default

    return COLORS.get(color_name.lower(), default)


def render_screen_to_image(
    screen: pyte.Screen,
    font_size: int = 14,
    padding: int = 20,
    target_width: Optional[int] = None,
    target_height: Optional[int] = None,
) -> Image.Image:
    """
    Render pyte screen to PIL Image.

    If target_width and target_height are specified, the image will be
    scaled/padded to fit exactly that resolution (for 16:9 output).
    """
    # Try to load a monospace font
    try:
        font = ImageFont.truetype("/usr/share/fonts/liberation-mono/LiberationMono-Regular.ttf", font_size)
    except:
        try:
            font = ImageFont.truetype("/usr/share/fonts/dejavu/DejaVuSansMono.ttf", font_size)
        except:
            font = ImageFont.load_default()

    # Calculate character dimensions
    bbox = font.getbbox("M")
    char_width = bbox[2] - bbox[0]
    char_height = int(font_size * 1.4)  # Line height

    # Calculate terminal content dimensions
    content_width = screen.columns * char_width
    content_height = screen.lines * char_height

    # If target dimensions specified, calculate padding to center content
    if target_width and target_height:
        img_width = target_width
        img_height = target_height
        # Center the terminal content
        padding_x = max(padding, (target_width - content_width) // 2)
        padding_y = max(padding, (target_height - content_height) // 2)
    else:
        img_width = content_width + 2 * padding
        img_height = content_height + 2 * padding
        padding_x = padding
        padding_y = padding

    # Create image with background color
    img = Image.new('RGB', (img_width, img_height), BG_COLOR)
    draw = ImageDraw.Draw(img)

    # Render each character
    for y in range(screen.lines):
        for x in range(screen.columns):
            char = screen.buffer[y][x]

            # Get colors
            fg = get_color(char.fg, COLORS['default'])
            bg = get_color(char.bg, BG_COLOR)

            # Handle reverse video (swap fg/bg)
            if char.reverse:
                fg, bg = bg, fg

            # Calculate position
            px = padding_x + x * char_width
            py = padding_y + y * char_height

            # Draw background if different from default
            if bg != BG_COLOR:
                draw.rectangle(
                    [px, py, px + char_width, py + char_height],
                    fill=bg
                )

            # Draw character
            if char.data and char.data != ' ':
                if char.bold:
                    # Simulate bold by drawing twice
                    draw.text((px, py), char.data, font=font, fill=fg)
                    draw.text((px + 1, py), char.data, font=font, fill=fg)
                else:
                    draw.text((px, py), char.data, font=font, fill=fg)

    return img


def cast_to_mp4(
    cast_path: Path,
    mp4_path: Path,
    font_size: int = 14,
    fps: int = 10,
    max_frames: int = 0,  # 0 = no limit
    resolution: str = '1080p',  # 720p, 1080p, or 4k
):
    """
    Convert asciinema cast file to MP4.

    Parameters:
        cast_path: Path to .cast file
        mp4_path: Output MP4 path
        font_size: Font size for rendering (default 14)
        fps: Frames per second (default 10)
        max_frames: Maximum frames to render (0 = no limit)
        resolution: Output resolution - '720p', '1080p', or '4k' (default '1080p')
    """
    from moviepy import ImageSequenceClip

    # Get target resolution
    if resolution in RESOLUTIONS:
        target_width, target_height = RESOLUTIONS[resolution]
    elif 'x' in resolution:
        target_width, target_height = map(int, resolution.split('x'))
    else:
        target_width, target_height = RESOLUTIONS['1080p']

    print(f"Loading cast file: {cast_path}")
    print(f"Output resolution: {target_width}x{target_height} (16:9)")

    # Read cast file
    with open(cast_path) as f:
        lines = f.readlines()

    # Parse header
    header = json.loads(lines[0])
    width = header.get('width', 80)
    height = header.get('height', 24)

    print(f"Terminal size: {width}x{height}")

    # Create terminal emulator
    screen = pyte.Screen(width, height)
    stream = pyte.Stream(screen)

    # Collect frames with timestamps
    frames_data = []  # [(timestamp, screen_copy), ...]

    for i, line in enumerate(lines[1:]):
        try:
            event = json.loads(line)
            if len(event) >= 3:
                timestamp, event_type, data = event[0], event[1], event[2]
            else:
                continue

            if event_type == 'o':  # output event
                stream.feed(data)
                # Store a copy of the screen state with timestamp
                frames_data.append((timestamp, [
                    [screen.buffer[y][x] for x in range(width)]
                    for y in range(height)
                ]))
        except json.JSONDecodeError:
            continue

    print(f"Parsed {len(frames_data)} events")

    if not frames_data:
        print("No frames to render!")
        return

    # Sample frames at target FPS
    duration = frames_data[-1][0]  # Total duration in seconds
    print(f"Recording duration: {duration:.1f}s")

    # Generate frame timestamps
    frame_times = []
    t = 0.0
    frame_interval = 1.0 / fps
    while t <= duration:
        frame_times.append(t)
        t += frame_interval

    # Apply max_frames limit
    if max_frames > 0 and len(frame_times) > max_frames:
        print(f"Limiting to {max_frames} frames")
        frame_times = frame_times[:max_frames]

    print(f"Rendering {len(frame_times)} frames at {fps} FPS")

    # Create temporary directory for frames (use TMPDIR env var if /tmp is full)
    tmpdir_base = os.environ.get("TMPDIR", None)
    with tempfile.TemporaryDirectory(dir=tmpdir_base) as tmpdir:
        frame_paths = []

        # Find the right event for each frame time
        event_idx = 0
        screen = pyte.Screen(width, height)
        stream = pyte.Stream(screen)

        # Re-read events for rendering
        events = []
        for line in lines[1:]:
            try:
                event = json.loads(line)
                if len(event) >= 3 and event[1] == 'o':
                    events.append((event[0], event[2]))
            except:
                continue

        for frame_num, frame_time in enumerate(frame_times):
            # Feed events up to this frame time
            while event_idx < len(events) and events[event_idx][0] <= frame_time:
                stream.feed(events[event_idx][1])
                event_idx += 1

            # Render frame with target resolution for 16:9 output
            img = render_screen_to_image(
                screen,
                font_size,
                target_width=target_width,
                target_height=target_height,
            )
            frame_path = os.path.join(tmpdir, f"frame_{frame_num:06d}.png")
            img.save(frame_path)
            frame_paths.append(frame_path)

            if frame_num % 50 == 0:
                print(f"  Rendered frame {frame_num}/{len(frame_times)}")

        print(f"Creating MP4 video ({target_width}x{target_height})...")

        # Create video from frames
        clip = ImageSequenceClip(frame_paths, fps=fps)
        clip.write_videofile(
            str(mp4_path),
            codec='libx264',
            fps=fps,
            preset='medium',
            logger=None,  # Suppress verbose output
        )

    print(f"Video saved to: {mp4_path}")
    print(f"Resolution: {target_width}x{target_height}, Duration: {duration:.1f}s, FPS: {fps}")


def main():
    if len(sys.argv) < 3:
        print("Usage: cast_to_mp4.py <input.cast> <output.mp4> [options]")
        print()
        print("Options:")
        print("  --fps N          Frames per second (default: 15)")
        print("  --font-size N    Font size in pixels (default: 16)")
        print("  --max-frames N   Maximum frames to render (default: unlimited)")
        print("  --resolution RES Output resolution: 720p, 1080p, 4k, or WxH (default: 1080p)")
        print()
        print("Examples:")
        print("  cast_to_mp4.py demo.cast demo.mp4")
        print("  cast_to_mp4.py demo.cast demo.mp4 --resolution 1080p --fps 15")
        print("  cast_to_mp4.py demo.cast demo.mp4 --resolution 1920x1080")
        sys.exit(1)

    cast_path = Path(sys.argv[1])
    mp4_path = Path(sys.argv[2])

    # Parse optional args - better defaults for presentations
    fps = 15
    font_size = 20  # Large font to fill 1920x1080 with minimal margins
    max_frames = 0
    resolution = '1080p'

    i = 3
    while i < len(sys.argv):
        if sys.argv[i] == '--fps' and i + 1 < len(sys.argv):
            fps = int(sys.argv[i + 1])
            i += 2
        elif sys.argv[i] == '--font-size' and i + 1 < len(sys.argv):
            font_size = int(sys.argv[i + 1])
            i += 2
        elif sys.argv[i] == '--max-frames' and i + 1 < len(sys.argv):
            max_frames = int(sys.argv[i + 1])
            i += 2
        elif sys.argv[i] == '--resolution' and i + 1 < len(sys.argv):
            resolution = sys.argv[i + 1]
            i += 2
        else:
            print(f"Unknown option: {sys.argv[i]}")
            sys.exit(1)

    if not cast_path.exists():
        print(f"Error: File not found: {cast_path}")
        sys.exit(1)

    cast_to_mp4(
        cast_path,
        mp4_path,
        font_size=font_size,
        fps=fps,
        max_frames=max_frames,
        resolution=resolution,
    )


if __name__ == '__main__':
    main()
