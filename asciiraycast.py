#!/usr/bin/env python3
"""
ASCII Raycast Engine in Python (terminal)
Controls:
  W - move forward
  S - move backward
  A - rotate left
  D - rotate right
  Q - strafe left
  E - strafe right
  Esc or Ctrl-C - quit

Requirements:
  - Unix: built-in `curses`
  - Windows: `pip install windows-curses` (then run normally)
"""
import math
import curses
import time

# ---------------------------
# CONFIG
# ---------------------------
MAP = [
    "################",
    "#..............#",
    "#..##..........#",
    "#..##..###.....#",
    "#......#.......#",
    "#......#..##...#",
    "#..##..#..##...#",
    "#..##.....##...#",
    "#.......##.....#",
    "#..............#",
    "################",
]

MAP_WIDTH = len(MAP[0])
MAP_HEIGHT = len(MAP)

# Player start

player_x = 2.5
player_y = 2.5
player_ang = 0.0

FOV = math.radians(60)          # Field of view (radians)
MAX_DEPTH = 20.0                # Maximum cast distance
MOVE_SPEED = 3.5                # Units per second
ROT_SPEED = math.radians(90)    # Radians per second

# Shading: Denser characters represent closer walls.
# From near -> far: Full block to light dot/space.
DENSITY = "█▓▒░.: "

# Columns per screen column. Lower the value for faster rendering.
COLUMN_STEP = 1 # Ray per terminal column.
# ---------------------------

def in_bounds(x,y):
    return 0 <= int(x) < MAP_WIDTH and 0 <= int(y) < MAP_HEIGHT

def is_wall(x,y):
    if not in_bounds(x, y):
        return True
    return MAP[int(y)][int(x)] == '#'

def cast_ray(px, py, angle):
    """
    DDA raycast. Returns distance, hit_x, hit_y, side.
    """

    sin_a = math.sin(angle)
    cos_a = math.cos(angle)

    # Step sizes. Determine vertical/horizontal intersections and choose the nearest one.

    dist = 0.0

    # Ray unit direction.
    rx = cos_a
    ry = sin_a

    # DDA (grid stepping) increments.
    map_x = int(px)
    map_y = int(py)

    # Length from one x-side to next x-side.
    delta_dist_x = abs(1/rx) if rx != 0 else 1e30
    delta_dist_y = abs(1/ry) if ry != 0 else 1e30

    # Step direction and initial sideDist.
    if rx < 0:
        step_x = -1
        side_dist_x = (px - map_x) * delta_dist_x
    else:
        step_x = 1
        side_dist_x = (map_x + 1.0 - px) * delta_dist_x
    if ry < 0:
        step_y = -1
        side_dist_y = (py - map_y) * delta_dist_y
    else:
        step_y = 1
        side_dist_y = (map_y + 1.0 - py) * delta_dist_y

    hit = False
    side = 0      # 0 for vertical hit (x), 1 for horizontal hit (y)
    
    while not hit and dist < MAX_DEPTH:
        if side_dist_x < side_dist_y:
            side_dist_x += delta_dist_x
            map_x += step_x
            dist = side_dist_x - delta_dist_x
            side = 0
        else:
            side_dist_y += delta_dist_y
            map_y += step_y
            dist = side_dist_y - delta_dist_y
            side = 1
        
        if map_x < 0 or map_x >= MAP_WIDTH or map_y < 0 or map_y >= MAP_HEIGHT:
            hit = True
            break
        if MAP[map_y][map_x] == '#':
            hit = True
            break
    
    # Exact hit position.
    hit_x = px + rx * dist
    hit_y = py + ry * dist
    return dist, hit_x, hit_y, side

def shade_char(distance, max_dist=MAX_DEPTH):
    """
    Pick a character from DENSITY based on distance.
    """

    t = distance / max_dist
    if t < 0:
        t = 0
    if t > 1:
        t = 1
    idx = int(t * (len(DENSITY) - 1))
    return DENSITY[idx]

def render_frame(stdscr, width, height, px, py, pa):
    """
    Render the scene into the curses window.
    """

    half_h = height // 2

    # Precompute values.
    fov = FOV
    col_width = width
    for col in range(0, col_width, COLUMN_STEP):
        # Map column to angle.
        camera_x = (2 * col / col_width - 1)
        ray_angle = pa + math.atan(camera_x * math.tan(fov/2))

        dist, hx, hy, side = cast_ray(px, py, ray_angle)
        dist *= math.cos(ray_angle - pa)

        # Determine wall slice height. Bigger when closer.
        # Adjust a scale so it looks good in terminal.
        # wall_height is measured in rows.
        if dist <= 0:
            wall_height = height
        else:
            # Wall height is 1.0 in world units.
            wall_height = int((height * 1.0) / (dist + 0.0001))

        if wall_height > height:
            wall_height = height
        
        # Choose character based on distance.
        ch = shade_char(dist)
        if side == 1:
            # Slightly dim horizontal faces.
            # Pick next lighter character if possible.
            offset = 1
            idx = DENSITY.find(ch)
            if idx != -1:
                chi = min(len(DENSITY) - 1, idx + offset)
                ch = DENSITY[chi]
        # Compute vertical span
        top = half_h - wall_height // 2
        bottom = half_h + wall_height // 2
        # Draw vertical column by writing characters in rows.
        for row in range(height):
            try:
                if row < top:
                    # Ceiling.
                    stdscr.addch(row, col, ' ')
                elif row > bottom:
                    # Floor.
                    stdscr.addch(row, col, '.')
                else:
                    stdscr.addch(row, col, ch)
            except curses.error:
                # Ignore out of bounds drawing errors.
                pass
    # Draw HUD.
    status = f"X:{px:.2f} Y:{py:.2f} A:{math.degrees(pa) % 360:.1f} FPS:{render_frame.fps:.1f}"
    try:
        stdscr.addstr(0, 0, status[:width-1])
    except curses.error:
        pass

render_frame.fps = 0.0

def main(stdscr):
    # Curses setup.
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.keypad(True)
    last_time = time.time()
    fps_smooth = 0.0

    global player_x, player_y, player_ang
    px = player_x
    py = player_y
    pa = player_ang

    try:
        while True:
            now = time.time()
            dt = now - last_time
            last_time = now
            if dt <= 0:
                dt = 0.0001
            # Screen size
            height, width = stdscr.getmaxyx()
            # Reserve minimal size
            if height < 10 or width < 20:
                stdscr.clear()
                stdscr.addstr(0,0, "Terminal too small.")
                stdscr.refresh()
                time.sleep(0.2)
                continue

            # Input handling
            k = stdscr.getch()
            # Convert curses codes to characters where possible.
            if k != -1:
                if k in (ord('w'), ord('W')):
                    # Move
                    nx = px + math.cos(pa) * MOVE_SPEED * dt
                    ny = py + math.sin(pa) * MOVE_SPEED * dt
                    # Collision
                    if not is_wall(nx, ny):
                        px, py = nx, ny
                elif k in (ord('s'), ord('S')):
                    nx = px - math.cos(pa) * MOVE_SPEED * dt
                    ny = py - math.sin(pa) * MOVE_SPEED * dt
                    if not is_wall(nx, ny):
                        px, py = nx, ny

                elif k in (ord('a'), ord('A')):
                    pa -= ROT_SPEED * dt
                elif k in (ord('d'), ord('D')):
                    pa += ROT_SPEED * dt
                
                # Strafe
                elif k in (ord('q'), ord('Q')):
                    nx = px - math.sin(pa) * MOVE_SPEED * dt
                    ny = py + math.cos(pa) * MOVE_SPEED * dt
                    if not is_wall(nx, ny):
                        px, py = nx, ny
                elif k in (ord('e'), ord('E')):
                    nx = px + math.sin(pa) * MOVE_SPEED * dt
                    ny = py - math.cos(pa) * MOVE_SPEED * dt
                    if not is_wall(nx, ny):
                        px, py = nx, ny
                elif k in (27,):
                    break
                elif k in (3,):
                    break

            # Render
            stdscr.erase()
            render_frame(stdscr, width-1, height-1, px, py, pa)

            # Draw minimap.
            nm_x = width - MAP_WIDTH - 2
            nm_y = 1
            if nm_x > 0:
                for r, line in enumerate(MAP):
                    try:
                        stdscr.addstr(nm_y + r, nm_x, line)
                    except curses.error:
                        pass
                # Player marker.
                try:
                    stdscr.addch(nm_y + int(py), nm_x + int(px), 'P')
                except curses.error:
                    pass

            stdscr.refresh()

            # Update fps smoothing.
            fps = 1.0 / dt if dt > 0 else 0.0
            fps_smooth = fps_smooth * 0.85 + fps * 0.15
            render_frame.fps = fps_smooth

            # Cap to 60 fps.
            time.sleep(max(0.0, 1.0 / 60.0 -(time.time() - now)))
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    curses.wrapper(main)