import sys
import time
import pygame
import serial
import serial.tools.list_ports

# =========================================================
# CONFIGURATION
# =========================================================

WIDTH = 1000
HEIGHT = 750
FPS = 60

SERIAL_PORT = "COM13"
BAUD_RATE = 115200

SERVO_NAMES = [
    "Pitch 1",
    "Yaw 1",
    "Pitch 2",
    "Yaw 2",
    "Pitch 3",
    "Yaw 3",
]

# =========================================================
# PYGAME INITIALIZATION
# =========================================================

pygame.init()
pygame.font.init()

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("SNAKE ROBOT CONTROLLER")

clock = pygame.time.Clock()

FONT = pygame.font.SysFont("Arial", 18)
TITLE = pygame.font.SysFont("Arial", 28, bold=True)
SMALL = pygame.font.SysFont("Arial", 14)

BG = (22, 27, 38)
PANEL = (35, 43, 58)
WHITE = (240, 240, 240)
BLUE = (60, 145, 240)
GREEN = (40, 190, 120)
RED = (220, 65, 65)
GREY = (120, 130, 145)

# =========================================================
# GLOBAL STATE
# =========================================================

ser = None
ports = []
selected_port = -1

status = "DISCONNECTED"
log_messages = []

servo_values = [90] * 6
dragging = None

servo_dirty = False
last_servo_send = 0.0
SERVO_SEND_DELAY = 0.15

running = True

# =========================================================
# LOGGING
# =========================================================

def log(message):
    timestamp = time.strftime("%H:%M:%S")
    log_messages.append(f"[{timestamp}] {message}")
    del log_messages[:-7]
    print(message)


# =========================================================
# SERIAL PORT DISCOVERY
# =========================================================

def refresh_ports():
    global ports, selected_port

    previous_port = (
        ports[selected_port]
        if 0 <= selected_port < len(ports)
        else SERIAL_PORT
    )

    ports = [
        p.device
        for p in serial.tools.list_ports.comports()
    ]

    if SERIAL_PORT in ports:
        selected_port = ports.index(SERIAL_PORT)

    elif previous_port in ports:
        selected_port = ports.index(previous_port)

    else:
        selected_port = 0 if ports else -1

    log("Available ports: " + str(ports))

    if SERIAL_PORT not in ports:
        log(f"WARNING: {SERIAL_PORT} was not detected.")


# =========================================================
# SERIAL CONNECTION
# =========================================================

def connect_serial():
    global ser, status

    if ser is not None and ser.is_open:
        disconnect_serial()
        return

    if selected_port < 0 or selected_port >= len(ports):
        status = "NO COM PORT"
        log("No COM port available.")
        return

    port = ports[selected_port]

    try:
        ser = serial.Serial(
            port=port,
            baudrate=BAUD_RATE,
            timeout=0,
            write_timeout=0.5
        )

        status = f"CONNECTED: {port}"

        log(f"Connected to {port} at {BAUD_RATE} baud.")

        # ESP32 can reset when its serial port opens.
        pygame.time.set_timer(
            pygame.USEREVENT + 1,
            1800,
            loops=1
        )

    except serial.SerialException as error:
        ser = None
        status = "CONNECTION ERROR"
        log(f"Connection error: {error}")


def disconnect_serial():
    global ser, status

    if ser is not None:
        try:
            if ser.is_open:
                ser.close()
        except serial.SerialException:
            pass

    ser = None
    status = "DISCONNECTED"
    log("Serial disconnected.")


# =========================================================
# PY SERIAL TRANSMISSION
# =========================================================

def send_serial(command):
    if ser is None or not ser.is_open:
        log(f"Not connected. Command not sent: {command}")
        return

    try:
        message = command + "\n"

        ser.write(message.encode("utf-8"))

        log("TX: " + command)

    except serial.SerialException as error:
        log(f"Serial transmission error: {error}")
        disconnect_serial()


def read_serial():
    if ser is None or not ser.is_open:
        return

    try:
        waiting = ser.in_waiting

        if waiting > 0:
            data = ser.read(waiting).decode(
                "utf-8",
                errors="replace"
            )

            for line in data.splitlines():
                if line.strip():
                    log("RX: " + line.strip())

    except serial.SerialException as error:
        log(f"Serial reception error: {error}")
        disconnect_serial()


# =========================================================
# SERVO COMMANDS
# =========================================================

def servo_command():
    values = ",".join(str(value) for value in servo_values)

    return "A," + values


def send_servo_angles():
    global servo_dirty, last_servo_send

    send_serial(servo_command())

    servo_dirty = False
    last_servo_send = time.time()


def center_all_servos():
    global servo_values, servo_dirty

    servo_values = [90] * 6

    send_servo_angles()

    log("All six servo positions set to 90 degrees.")


# =========================================================
# DRAWING FUNCTIONS
# =========================================================

def draw_text(text, x, y, color=WHITE, font=FONT):
    image = font.render(str(text), True, color)
    screen.blit(image, (x, y))


def draw_button(rect, text, color):
    pygame.draw.rect(
        screen,
        color,
        rect,
        border_radius=8
    )

    image = FONT.render(text, True, WHITE)

    screen.blit(
        image,
        image.get_rect(center=rect.center)
    )


def draw_panel(rect):
    pygame.draw.rect(
        screen,
        PANEL,
        rect,
        border_radius=12
    )


def draw_slider(y, name, value):
    x = 310
    width = 570

    draw_text(name, 70, y - 12)

    track = pygame.Rect(
        x,
        y,
        width,
        8
    )

    pygame.draw.rect(
        screen,
        GREY,
        track,
        border_radius=5
    )

    knob_x = x + int(width * value / 180)

    pygame.draw.rect(
        screen,
        BLUE,
        (x, y, knob_x - x, 8),
        border_radius=5
    )

    pygame.draw.circle(
        screen,
        WHITE,
        (knob_x, y + 4),
        11
    )

    draw_text(
        f"{value}°",
        910,
        y - 12,
        BLUE
    )


# =========================================================
# BUTTON DEFINITIONS
# =========================================================

connect_button = pygame.Rect(700, 105, 170, 42)
refresh_button = pygame.Rect(510, 105, 160, 42)

forward_button = pygame.Rect(150, 235, 200, 55)
reverse_button = pygame.Rect(400, 235, 200, 55)
stop_button = pygame.Rect(650, 235, 200, 55)

center_button = pygame.Rect(200, 630, 220, 42)
send_button = pygame.Rect(460, 630, 220, 42)


# =========================================================
# MAIN GUI
# =========================================================

def main():

    global running
    global dragging
    global servo_dirty
    global selected_port

    refresh_ports()

    log("Snake Robot GUI started.")
    log("Initial servo angles: 90,90,90,90,90,90")

    while running:

        screen.fill(BG)

        # -------------------------------------------------
        # HEADER
        # -------------------------------------------------

        draw_text(
            "SNAKE ROBOT CONTROLLER",
            50,
            25,
            WHITE,
            TITLE
        )

        draw_text(
            "ESP32 DEV MODULE | PYSERIAL | 115200 BAUD",
            53,
            65,
            GREY,
            SMALL
        )

        # -------------------------------------------------
        # CONNECTION PANEL
        # -------------------------------------------------

        draw_panel(
            pygame.Rect(40, 90, 920, 90)
        )

        current_port = (
            ports[selected_port]
            if 0 <= selected_port < len(ports)
            else "No COM port"
        )

        draw_text(
            "PORT: " + current_port,
            65,
            115
        )

        status_color = (
            GREEN if ser is not None and ser.is_open
            else RED
        )

        draw_text(
            "STATUS: " + status,
            65,
            145,
            status_color
        )

        draw_button(
            refresh_button,
            "REFRESH PORTS",
            BLUE
        )

        draw_button(
            connect_button,
            "DISCONNECT" if ser is not None and ser.is_open
            else "CONNECT",
            GREEN
        )

        # -------------------------------------------------
        # MOTOR PANEL
        # -------------------------------------------------

        draw_panel(
            pygame.Rect(40, 195, 920, 125)
        )

        draw_text(
            "MOTOR COMMANDS",
            65,
            207,
            WHITE,
            TITLE
        )

        draw_button(
            forward_button,
            "W - FORWARD",
            GREEN
        )

        draw_button(
            reverse_button,
            "S - REVERSE",
            BLUE
        )

        draw_button(
            stop_button,
            "X - STOP",
            RED
        )

        # -------------------------------------------------
        # SERVO PANEL
        # -------------------------------------------------

        draw_panel(
            pygame.Rect(40, 335, 920, 285)
        )

        draw_text(
            "SERVO CONTROLS",
            65,
            350,
            WHITE,
            TITLE
        )

        for i in range(6):

            y = 410 + i * 32

            draw_slider(
                y,
                SERVO_NAMES[i],
                servo_values[i]
            )

        draw_button(
            center_button,
            "CENTER ALL - 90°",
            BLUE
        )

        draw_button(
            send_button,
            "SEND ANGLES",
            GREEN
        )

        # -------------------------------------------------
        # SERIAL MONITOR
        # -------------------------------------------------

        draw_panel(
            pygame.Rect(40, 650, 920, 85)
        )

        draw_text(
            "SERIAL MONITOR",
            60,
            655,
            WHITE,
            FONT
        )

        for i, message in enumerate(log_messages[-3:]):

            draw_text(
                message[:110],
                60,
                680 + i * 17,
                GREY,
                SMALL
            )

        # -------------------------------------------------
        # EVENT HANDLING
        # -------------------------------------------------

        for event in pygame.event.get():

            if event.type == pygame.QUIT:

                running = False

            elif event.type == pygame.USEREVENT + 1:

                # Send initial neutral angles after ESP32 reset.
                send_servo_angles()

            elif event.type == pygame.KEYDOWN:

                if event.key == pygame.K_ESCAPE:

                    running = False

                elif event.key == pygame.K_w:

                    send_serial("W")

                elif event.key == pygame.K_s:

                    send_serial("S")

                elif event.key == pygame.K_x:

                    send_serial("STOP")

                elif event.key == pygame.K_LEFTBRACKET:

                    if ports:
                        selected_port = max(
                            0,
                            selected_port - 1
                        )

                elif event.key == pygame.K_RIGHTBRACKET:

                    if ports:
                        selected_port = min(
                            len(ports) - 1,
                            selected_port + 1
                        )

            elif event.type == pygame.MOUSEBUTTONDOWN:

                if event.button == 1:

                    pos = event.pos

                    if connect_button.collidepoint(pos):

                        connect_serial()

                    elif refresh_button.collidepoint(pos):

                        refresh_ports()

                    elif forward_button.collidepoint(pos):

                        send_serial("W")

                    elif reverse_button.collidepoint(pos):

                        send_serial("S")

                    elif stop_button.collidepoint(pos):

                        send_serial("STOP")

                    elif center_button.collidepoint(pos):

                        center_all_servos()

                    elif send_button.collidepoint(pos):

                        send_servo_angles()

                    else:

                        for i in range(6):

                            y = 410 + i * 32

                            track = pygame.Rect(
                                300,
                                y - 8,
                                590,
                                24
                            )

                            if track.collidepoint(pos):

                                dragging = i

            elif event.type == pygame.MOUSEBUTTONUP:

                if event.button == 1:
                    dragging = None

            elif event.type == pygame.MOUSEMOTION:

                if dragging is not None:

                    mouse_x = event.pos[0]

                    relative = max(
                        0,
                        min(570, mouse_x - 310)
                    )

                    servo_values[dragging] = round(
                        relative / 570 * 180
                    )

                    servo_dirty = True

        # -------------------------------------------------
        # AUTOMATIC SERVO TRANSMISSION
        # -------------------------------------------------

        if (
            servo_dirty
            and time.time() - last_servo_send > SERVO_SEND_DELAY
        ):

            send_servo_angles()

        # -------------------------------------------------
        # SERIAL RECEPTION
        # -------------------------------------------------

        read_serial()

        pygame.display.flip()

        clock.tick(FPS)

    # -----------------------------------------------------
    # SHUTDOWN
    # -----------------------------------------------------

    if ser is not None and ser.is_open:

        try:
            ser.write(b"STOP\n")
            ser.close()

        except serial.SerialException:
            pass

    pygame.quit()
    sys.exit(0)


# =========================================================
# PROGRAM ENTRY POINT
# =========================================================

if __name__ == "__main__":

    print("Starting Snake Robot Controller...")

    try:
        main()

    except Exception as error:

        print("ERROR:", repr(error))

        if ser is not None and ser.is_open:
            ser.close()

        pygame.quit()

        input("Press Enter to exit...")
A