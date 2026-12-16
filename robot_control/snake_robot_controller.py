import os
import sys
import time
import math
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import urlopen

import pygame

# Use the address printed by the ESP32 after it joins the network.
ROBOT_HOST = os.environ.get("ROBOT_HOST", "").strip()
# Phone hotspots can take noticeably longer than USB or a home router to
# answer the first request; do not treat a brief delay as a lost robot.
HTTP_TIMEOUT_SECONDS = 2.0
DESIGN_WIDTH, DESIGN_HEIGHT = 1280, 780
FPS = 60

# The mechanics use the opposite axis convention to the original GUI labels.
# This changes labels only; the PCA9685 channels and serial packet order remain
# exactly the same.
SERVO_NAMES = ["Yaw 3", "Pitch 3", "Yaw 2", "Pitch 2", "Yaw 1", "Pitch 1"]
SERVO_GROUPS = [("SEGMENT 3", 0, 1), ("SEGMENT 2", 2, 3), ("SEGMENT 1", 4, 5)]

BG = (19, 23, 32)
PANEL = (31, 38, 51)
PANEL_LIGHT = (43, 52, 68)
WHITE = (240, 243, 248)
MUTED = (160, 171, 188)
BLUE = (65, 139, 232)
GREEN = (42, 174, 112)
RED = (205, 70, 70)
TRACK = (75, 87, 105)
ORANGE = (219, 137, 46)
CYAN = (69, 205, 224)

pygame.init()
pygame.display.set_caption("Snake Robot Controller")
display_info = pygame.display.Info()
window_size = (
    min(DESIGN_WIDTH, max(320, display_info.current_w - 80)),
    min(DESIGN_HEIGHT, max(360, display_info.current_h - 110)),
)
screen = pygame.display.set_mode(window_size, pygame.RESIZABLE)
canvas = pygame.Surface((DESIGN_WIDTH, DESIGN_HEIGHT))
clock = pygame.time.Clock()

font_title = pygame.font.SysFont("Arial", 29, bold=True)
font_heading = pygame.font.SysFont("Arial", 19, bold=True)
font = pygame.font.SysFont("Arial", 16)
font_small = pygame.font.SysFont("Arial", 13)
font_button = pygame.font.SysFont("Arial", 16, bold=True)

connection_status = "DISCONNECTED"
connection_color = RED
servo_angles = [90] * 6
slider_dragging = None
servo_update_pending = False
last_servo_send_time = 0.0
active_motor_command = None
motor_speed = 255
speed_dragging = False
speed_update_pending = False
last_speed_send_time = 0.0
pitch_servos_released = False
motion_mode = None
motion_started_at = 0.0
last_motion_update = 0.0
manual_servo_overrides = set()
YAW_INDICES = (0, 2, 4)
MAX_YAW_OFFSET = 30
# Robot geometry and drive calibration.
WHEEL_DIAMETER_M = 0.070
MOTOR_RPM = 30.0
SEGMENT_LENGTH_M = 0.250
DRIVE_SPEED_MPS = math.pi * WHEEL_DIAMETER_M * MOTOR_RPM / 60.0  # 0.110 m/s

# Faster response while staying within the mechanical 90 +/- 30 degree limit.
# A 30 degree change now takes about one second instead of 1.7 seconds.
AUTO_SERVO_SPEED = 30.0
MOTION_UPDATE_INTERVAL = 1.0 / 30.0
SLITHER_OFFSET = 30.0
# A deliberately obvious travelling wave: full +/-30 degrees, one cycle every
# four seconds. Its 47 deg/s peak needs a separate higher movement limit.
SLITHER_HZ = 0.25
SLITHER_SERVO_SPEED = 50.0
CIRCLE_YAW_OFFSET = 28.0
UTURN_YAW_OFFSET = 30.0
STEERING_YAW_OFFSET = 28.0
UTURN_RADIUS_M = SEGMENT_LENGTH_M / math.radians(UTURN_YAW_OFFSET)
UTURN_RAMP_SECONDS = UTURN_YAW_OFFSET / AUTO_SERVO_SPEED
UTURN_HOLD_SECONDS = math.pi * UTURN_RADIUS_M / DRIVE_SPEED_MPS - UTURN_RAMP_SECONDS
log_messages = []
running = True


def log(message):
    stamp = time.strftime("%H:%M:%S")
    log_messages.append(f"[{stamp}] {message}")
    del log_messages[:-8]
    print(message)


def is_connected():
    return connection_status.startswith("CONNECTED")


def disconnect_robot():
    global connection_status, connection_color
    connection_status = "DISCONNECTED"
    connection_color = RED
    log("Robot disconnected.")


def connect_robot():
    global connection_status, connection_color
    if is_connected():
        disconnect_robot()
        return
    if not ROBOT_HOST:
        log("Set ROBOT_HOST to the ESP32 IP address and restart the controller.")
        return
    try:
        with urlopen(f"http://{ROBOT_HOST}/status", timeout=HTTP_TIMEOUT_SECONDS) as response:
            if response.status != 200:
                raise URLError(f"HTTP {response.status}")
        connection_status = f"CONNECTED: {ROBOT_HOST}"
        connection_color = GREEN
        log(f"Connected to robot at {ROBOT_HOST}.")
    except (URLError, OSError) as exc:
        connection_status = "CONNECTION FAILED"
        connection_color = RED
        log(f"Could not reach {ROBOT_HOST}: {exc}")


def send_command(command, log_command=True):
    if not is_connected():
        log(f"NOT SENT - Robot disconnected: {command}")
        return False
    try:
        url = f"http://{ROBOT_HOST}/command?value={quote(command, safe=',')}"
        with urlopen(url, timeout=HTTP_TIMEOUT_SECONDS) as response:
            if response.status != 200:
                raise URLError(f"HTTP {response.status}")
        if log_command:
            log(f"WIFI >> {command}")
        return True
    except (URLError, OSError) as exc:
        log(f"Wi-Fi command error: {exc}")
        disconnect_robot()
        return False


def motor_forward(from_autonomous=False):
    global active_motor_command
    if not from_autonomous:
        cancel_autonomous(center=True, stop_motor=False)
    active_motor_command = "W"
    send_command("W")


def motor_reverse():
    global active_motor_command
    cancel_autonomous(center=True, stop_motor=False)
    active_motor_command = "S"
    send_command("S")


def motor_stop():
    global active_motor_command
    active_motor_command = None
    send_command("X")


def set_motor_speed_from_mouse(mouse_x, track_x, track_width):
    global motor_speed, speed_update_pending
    fraction = max(0.0, min(1.0, (mouse_x - track_x) / track_width))
    new_speed = int(round(fraction * 255))
    if new_speed != motor_speed:
        motor_speed = new_speed
        speed_update_pending = True


def toggle_pitch_servos():
    global pitch_servos_released
    command = "PITCH_ON" if pitch_servos_released else "PITCH_OFF"
    if send_command(command):
        pitch_servos_released = not pitch_servos_released
        if not pitch_servos_released:
            send_servo_angles()


def start_autonomous(mode):
    """Start a gentle yaw-only movement and drive forward."""
    global motion_mode, motion_started_at, last_motion_update
    manual_servo_overrides.clear()
    motion_mode = mode
    motion_started_at = time.monotonic()
    last_motion_update = motion_started_at
    motor_forward(from_autonomous=True)
    log(f"Autonomous move started: {mode.upper()}.")


def cancel_autonomous(center=True, stop_motor=True):
    """Stop the current pattern; optional centering remains smooth."""
    global motion_mode, last_motion_update
    manual_servo_overrides.clear()
    if motion_mode and motion_mode != "return":
        log("Autonomous move stopped.")
    motion_mode = "return" if center else None
    last_motion_update = time.monotonic()
    if stop_motor:
        motor_stop()


def update_autonomous_motion():
    """Move only yaw joints, limited to +/- 30 degrees and a gentle speed."""
    global motion_mode, servo_update_pending, last_motion_update
    if motion_mode is None:
        return

    now = time.monotonic()
    elapsed = now - motion_started_at
    raw_dt = now - last_motion_update
    # Servo commands are whole degrees. Updating on every 60 FPS frame rounds
    # sub-degree motion back to the same value; use a 30 Hz motion step instead.
    if raw_dt < MOTION_UPDATE_INTERVAL:
        return
    dt = min(0.10, raw_dt)
    last_motion_update = now
    targets = {index: 90.0 for index in YAW_INDICES}

    if motion_mode == "slither":
        # One wavelength spans the three 25 cm sections. The peak joint speed
        # is 30 * 2*pi*0.25 = 47.1 deg/s, below SLITHER_SERVO_SPEED.
        phase = elapsed * math.tau * SLITHER_HZ
        for position, index in enumerate(YAW_INDICES):
            targets[index] = 90 + SLITHER_OFFSET * math.sin(
                phase - position * math.tau / len(YAW_INDICES)
            )
    elif motion_mode == "circle":
        # Constant curvature: R = segment_length / joint_angle = about 0.72 m.
        for index in YAW_INDICES:
            targets[index] = 90 + CIRCLE_YAW_OFFSET
    elif motion_mode == "left":
        # Gentle constant-curvature steering.  All yaw joints arrive slowly.
        for index in YAW_INDICES:
            targets[index] = 90 + STEERING_YAW_OFFSET
    elif motion_mode == "right":
        for index in YAW_INDICES:
            targets[index] = 90 - STEERING_YAW_OFFSET
    elif motion_mode == "uturn":
        uturn_duration = 2 * UTURN_RAMP_SECONDS + UTURN_HOLD_SECONDS
        if elapsed >= uturn_duration:
            cancel_autonomous(center=True, stop_motor=True)
            return
        # 30 degrees at each yaw joint gives R ~= 0.48 m. At 0.110 m/s a
        # half-circle needs ~13.6 s; including smooth ramps is ~14.6 s total.
        strength = min(1.0, elapsed / UTURN_RAMP_SECONDS,
                       (uturn_duration - elapsed) / UTURN_RAMP_SECONDS)
        for index in YAW_INDICES:
            targets[index] = 90 + UTURN_YAW_OFFSET * strength
    elif motion_mode == "return":
        if all(abs(servo_angles[index] - 90) <= 1 for index in YAW_INDICES):
            motion_mode = None
            return

    movement_speed = SLITHER_SERVO_SPEED if motion_mode == "slither" else AUTO_SERVO_SPEED
    max_change = movement_speed * dt
    changed = False
    for index, target in targets.items():
        # A dragged slider owns that one joint until the pattern is restarted
        # or stopped. The drive motor and the remaining joints keep running.
        if index in manual_servo_overrides:
            continue
        difference = target - servo_angles[index]
        if abs(difference) <= max_change:
            new_value = int(round(target))
        else:
            new_value = int(round(servo_angles[index] + math.copysign(max_change, difference)))
        new_value = max(90 - MAX_YAW_OFFSET, min(90 + MAX_YAW_OFFSET, new_value))
        if new_value != servo_angles[index]:
            servo_angles[index] = new_value
            changed = True
    if changed:
        servo_update_pending = True


def make_servo_packet():
    return "A," + ",".join(str(v) for v in servo_angles)


def send_servo_angles():
    global servo_update_pending, last_servo_send_time
    if send_command(make_servo_packet()):
        servo_update_pending = False
        last_servo_send_time = time.monotonic()


def center_all_servos():
    global servo_angles, servo_update_pending
    cancel_autonomous(center=False)
    servo_angles = [90] * 6
    servo_update_pending = False
    send_servo_angles()


def update_servo_from_mouse(index, mouse_x, track_x, track_width):
    global servo_update_pending
    fraction = max(0.0, min(1.0, (mouse_x - track_x) / track_width))
    angle = int(round(fraction * 180))
    if servo_angles[index] != angle:
        servo_angles[index] = angle
        servo_update_pending = True
    if motion_mode is not None:
        manual_servo_overrides.add(index)


def draw_text(text, x, y, color=WHITE, use_font=font):
    image = use_font.render(str(text), True, color)
    canvas.blit(image, (x, y))


def draw_panel(rect, title):
    pygame.draw.rect(canvas, PANEL, rect, border_radius=12)
    draw_text(title, rect.x + 18, rect.y + 12, WHITE, font_heading)


def draw_button(rect, label, color):
    actual = color
    if rect.collidepoint(to_canvas_position(pygame.mouse.get_pos())):
        actual = tuple(min(255, int(c * 1.12)) for c in color)
    pygame.draw.rect(canvas, actual, rect, border_radius=8)
    image = font_button.render(label, True, WHITE)
    canvas.blit(image, image.get_rect(center=rect.center))


def draw_slider(index, x, y, width):
    value = servo_angles[index]
    label_color = CYAN if index in manual_servo_overrides else WHITE
    draw_text(SERVO_NAMES[index], x, y - 5, label_color, font)
    value_image = font.render(f"{value} deg", True, BLUE)
    canvas.blit(value_image, (x + width - value_image.get_width(), y - 5))

    track_y = y + 28
    pygame.draw.rect(canvas, TRACK, (x, track_y, width, 8), border_radius=5)
    knob_x = x + int(width * value / 180)
    if knob_x > x:
        pygame.draw.rect(canvas, BLUE, (x, track_y, knob_x - x, 8), border_radius=5)
    pygame.draw.circle(canvas, WHITE, (knob_x, track_y + 4), 10)
    pygame.draw.circle(canvas, BLUE, (knob_x, track_y + 4), 5)
    return pygame.Rect(x, track_y - 12, width, 32)


def draw_speed_slider(x, y, width):
    percent = round(motor_speed * 100 / 255)
    draw_text(f"MOTOR SPEED  {percent}%", x, y, WHITE, font_small)
    track_y = y + 22
    pygame.draw.rect(canvas, TRACK, (x, track_y, width, 7), border_radius=5)
    fill_width = int(width * motor_speed / 255)
    if fill_width:
        pygame.draw.rect(canvas, ORANGE, (x, track_y, fill_width, 7), border_radius=5)
    knob_x = x + fill_width
    pygame.draw.circle(canvas, WHITE, (knob_x, track_y + 3), 9)
    pygame.draw.circle(canvas, ORANGE, (knob_x, track_y + 3), 4)
    return pygame.Rect(x, track_y - 12, width, 30)


def draw_gui():
    canvas.fill(BG)

    pygame.draw.rect(canvas, CYAN, (30, 22, 6, 46), border_radius=3)
    draw_text("SNAKE ROBOT CONTROLLER", 52, 20, WHITE, font_title)
    draw_text("ESP32 DEV MODULE  |  WI-FI CONTROL  |  HTTP COMMANDS",
              54, 58, MUTED, font_small)
    status_dot = GREEN if is_connected() else RED
    pygame.draw.circle(canvas, status_dot, (1215, 41), 7)
    draw_text("ONLINE" if is_connected() else "OFFLINE", 1230, 32, status_dot, font_small)

    draw_panel(pygame.Rect(30, 84, 1220, 82), "WI-FI CONNECTION")
    draw_text(f"Robot IP: {ROBOT_HOST or 'not set'}", 54, 128)
    refresh_rect = pygame.Rect(590, 113, 160, 40)
    connect_rect = pygame.Rect(770, 113, 170, 40)
    draw_button(refresh_rect, "CHECK ROBOT", BLUE)
    draw_button(connect_rect, "DISCONNECT" if is_connected() else "CONNECT", GREEN)
    draw_text(connection_status, 970, 128, connection_color)

    draw_panel(pygame.Rect(30, 181, 1220, 126), "MANUAL DRIVE")
    draw_text("Keyboard: W = forward     S = reverse     A = left     D = right     X = stop",
              54, 220, MUTED, font_small)
    forward_rect = pygame.Rect(85, 246, 190, 46)
    reverse_rect = pygame.Rect(325, 246, 190, 46)
    left_rect = pygame.Rect(565, 246, 190, 46)
    right_rect = pygame.Rect(805, 246, 190, 46)
    stop_rect = pygame.Rect(1045, 246, 150, 46)
    draw_button(forward_rect, "W  -  FORWARD", GREEN)
    draw_button(reverse_rect, "S  -  REVERSE", BLUE)
    draw_button(left_rect, "A  -  LEFT", ORANGE)
    draw_button(right_rect, "D  -  RIGHT", ORANGE)
    draw_button(stop_rect, "X  -  STOP", RED)
    speed_rect = draw_speed_slider(850, 204, 350)

    draw_panel(pygame.Rect(30, 322, 1220, 114), "AUTONOMOUS SNAKE MOVES")
    state_label = motion_mode.upper() if motion_mode and motion_mode != "return" else "MANUAL"
    override_label = "  |  CYAN = manual override" if manual_servo_overrides else ""
    draw_text(f"Active: {state_label}  |  Yaw only  |  90° ± 30°  |  Calibrated for 30 RPM / 70 mm wheels{override_label}",
              54, 360, MUTED, font_small)
    slither_rect = pygame.Rect(75, 383, 250, 38)
    uturn_rect = pygame.Rect(365, 383, 250, 38)
    circle_rect = pygame.Rect(655, 383, 250, 38)
    stop_move_rect = pygame.Rect(945, 383, 250, 38)
    draw_button(slither_rect, "SLITHER + FORWARD", GREEN)
    draw_button(uturn_rect, "U-TURN", ORANGE)
    draw_button(circle_rect, "MOVE IN CIRCLES", BLUE)
    draw_button(stop_move_rect, "STOP MOVE", RED)

    draw_panel(pygame.Rect(30, 451, 1220, 218), "PCA9685 - SERVO CONTROL")
    draw_text("Grouped by robot segment | Drag any slider for manual positioning",
              54, 487, MUTED, font_small)

    slider_hitboxes = []
    slider_tracks = []
    for group_index, (group_name, pitch_index, yaw_index) in enumerate(SERVO_GROUPS):
        x = 60 + group_index * 400
        pygame.draw.rect(canvas, PANEL_LIGHT, (x, 506, 365, 119), border_radius=10)
        draw_text(group_name, x + 16, 516, WHITE, font_heading)
        for row, servo_index in enumerate((pitch_index, yaw_index)):
            y = 544 + row * 43
            slider_hitboxes.append((servo_index, draw_slider(servo_index, x + 16, y, 333)))
            slider_tracks.append((servo_index, x + 16, 333))

    center_rect = pygame.Rect(415, 631, 205, 28)
    send_rect = pygame.Rect(660, 631, 205, 28)
    pitch_power_rect = pygame.Rect(905, 631, 255, 28)
    draw_button(center_rect, "CENTER ALL - 90", PANEL_LIGHT)
    draw_button(send_rect, "SEND ALL ANGLES", BLUE)
    pitch_label = "ENABLE PITCH PWM" if pitch_servos_released else "RELEASE PITCH PWM"
    draw_button(pitch_power_rect, pitch_label, ORANGE if not pitch_servos_released else GREEN)

    draw_panel(pygame.Rect(30, 684, 1220, 76), "WI-FI ACTIVITY")
    for i, message in enumerate(log_messages[-2:]):
        draw_text(message[:170], 54, 720 + i * 18, MUTED, font_small)

    scaled_width = max(1, int(DESIGN_WIDTH * min(screen.get_width() / DESIGN_WIDTH, screen.get_height() / DESIGN_HEIGHT)))
    scaled_height = max(1, int(DESIGN_HEIGHT * min(screen.get_width() / DESIGN_WIDTH, screen.get_height() / DESIGN_HEIGHT)))
    scaled = pygame.transform.smoothscale(canvas, (scaled_width, scaled_height))
    screen.fill(BG)
    screen.blit(scaled, ((screen.get_width() - scaled_width) // 2, (screen.get_height() - scaled_height) // 2))
    pygame.display.flip()

    return {
        "refresh": refresh_rect,
        "connect": connect_rect,
        "forward": forward_rect,
        "reverse": reverse_rect,
        "left": left_rect,
        "right": right_rect,
        "stop": stop_rect,
        "speed": speed_rect,
        "slither": slither_rect,
        "uturn": uturn_rect,
        "circle": circle_rect,
        "stop_move": stop_move_rect,
        "center": center_rect,
        "send": send_rect,
        "pitch_power": pitch_power_rect,
        "sliders": slider_hitboxes,
        "slider_tracks": {index: (track_x, track_width)
                          for index, track_x, track_width in slider_tracks},
    }


def handle_mouse_down(position, layout):
    global slider_dragging, speed_dragging
    if layout["refresh"].collidepoint(position):
        if is_connected():
            disconnect_robot()
        connect_robot()
    elif layout["connect"].collidepoint(position):
        connect_robot()
    elif layout["forward"].collidepoint(position):
        motor_forward()
    elif layout["reverse"].collidepoint(position):
        motor_reverse()
    elif layout["left"].collidepoint(position):
        start_autonomous("left")
    elif layout["right"].collidepoint(position):
        start_autonomous("right")
    elif layout["stop"].collidepoint(position):
        cancel_autonomous(center=True, stop_motor=True)
    elif layout["speed"].collidepoint(position):
        speed_dragging = True
        set_motor_speed_from_mouse(position[0], layout["speed"].x, layout["speed"].width)
    elif layout["slither"].collidepoint(position):
        start_autonomous("slither")
    elif layout["uturn"].collidepoint(position):
        start_autonomous("uturn")
    elif layout["circle"].collidepoint(position):
        start_autonomous("circle")
    elif layout["stop_move"].collidepoint(position):
        cancel_autonomous(center=True, stop_motor=True)
    elif layout["center"].collidepoint(position):
        center_all_servos()
    elif layout["send"].collidepoint(position):
        send_servo_angles()
    elif layout["pitch_power"].collidepoint(position):
        toggle_pitch_servos()
    else:
        for index, hitbox in layout["sliders"]:
            if hitbox.collidepoint(position):
                slider_dragging = index
                track_x, track_width = layout["slider_tracks"][index]
                update_servo_from_mouse(index, position[0], track_x, track_width)
                break


def to_canvas_position(position):
    """Convert mouse coordinates from the resized window to design coordinates."""
    scale = min(screen.get_width() / DESIGN_WIDTH, screen.get_height() / DESIGN_HEIGHT)
    offset_x = (screen.get_width() - DESIGN_WIDTH * scale) / 2
    offset_y = (screen.get_height() - DESIGN_HEIGHT * scale) / 2
    return ((position[0] - offset_x) / scale, (position[1] - offset_y) / scale)


def main():
    global running, slider_dragging, servo_update_pending, speed_dragging
    global speed_update_pending, last_speed_send_time

    log(f"GUI started. Robot host is {ROBOT_HOST}.")
    log("Initial servo positions: 90,90,90,90,90,90.")

    while running:
        layout = draw_gui()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.USEREVENT + 1:
                send_servo_angles()

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_w and not event.repeat:
                    motor_forward()
                elif event.key == pygame.K_s and not event.repeat:
                    motor_reverse()
                elif event.key == pygame.K_a and not event.repeat:
                    start_autonomous("left")
                elif event.key == pygame.K_d and not event.repeat:
                    start_autonomous("right")
                elif event.key == pygame.K_x and not event.repeat:
                    cancel_autonomous(center=True, stop_motor=True)

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                handle_mouse_down(to_canvas_position(event.pos), layout)

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                slider_dragging = None
                speed_dragging = False

            elif event.type == pygame.MOUSEMOTION and slider_dragging is not None:
                idx = slider_dragging
                track_x, track_width = layout["slider_tracks"][idx]
                update_servo_from_mouse(idx, to_canvas_position(event.pos)[0], track_x, track_width)

            elif event.type == pygame.MOUSEMOTION and speed_dragging:
                position = to_canvas_position(event.pos)
                set_motor_speed_from_mouse(position[0], layout["speed"].x, layout["speed"].width)

        update_autonomous_motion()

        if servo_update_pending and time.monotonic() - last_servo_send_time >= 0.12:
            send_servo_angles()

        if speed_update_pending and time.monotonic() - last_speed_send_time >= 0.10:
            if send_command(f"V,{motor_speed}"):
                speed_update_pending = False
                last_speed_send_time = time.monotonic()

        clock.tick(FPS)

    if is_connected():
        motor_stop()
        time.sleep(0.05)

    disconnect_robot()
    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    print("Starting Snake Robot Controller...")
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped by user.")
        disconnect_robot()
        pygame.quit()
    except Exception as exc:
        print("FATAL ERROR:", repr(exc))
        disconnect_robot()
        pygame.quit()
        input("Press Enter to close...")
