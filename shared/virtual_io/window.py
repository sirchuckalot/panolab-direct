# SPDX-License-Identifier: GPL-3.0-or-later
"""The viewer's window. Plain SDL: it makes the picture larger, turns it, and tells what keyboard, mouse and
gamepad do"""
import ctypes
import sys

import keys

try:
    import sdl2
except ImportError:
    sys.exit("STOPPED: this computer needs SDL for the window: sudo apt install python3-sdl2")

# The viewer's own keys
OWN = {sdl2.SDL_SCANCODE_F8: "mouse", sdl2.SDL_SCANCODE_F9: "video", sdl2.SDL_SCANCODE_F10: "turn", sdl2.SDL_SCANCODE_F11: "full"}
MOUSE = {sdl2.SDL_BUTTON_LEFT: 0, sdl2.SDL_BUTTON_RIGHT: 1, sdl2.SDL_BUTTON_MIDDLE: 2}
GAMEPAD = {getattr(sdl2, "SDL_CONTROLLER_BUTTON_" + name): bit for name, bit in dict(
    DPAD_RIGHT=keys.RIGHT, DPAD_LEFT=keys.LEFT, DPAD_DOWN=keys.DOWN, DPAD_UP=keys.UP, A=keys.A, B=keys.B, X=keys.X, Y=keys.Y,
    LEFTSHOULDER=keys.LB, RIGHTSHOULDER=keys.RB, BACK=keys.SELECT, START=keys.START, GUIDE=keys.GUIDE,
    LEFTSTICK=keys.L3, RIGHTSTICK=keys.R3).items()}
# For each axis: its name, and what the whole way of 32767 is divided by. Up is negative in SDL
AXES = {getattr(sdl2, "SDL_CONTROLLER_AXIS_" + name): to for name, to in dict(
    LEFTX=("pad_lx", 258), LEFTY=("pad_ly", -258), RIGHTX=("pad_rx", 258), RIGHTY=("pad_ry", -258),
    TRIGGERLEFT=("pad_lt", 128), TRIGGERRIGHT=("pad_rt", 128)).items()}


class Window:
    def __init__(self, title, turn, escape_ends):
        sdl2.SDL_SetHint(sdl2.SDL_HINT_RENDER_SCALE_QUALITY, b"nearest")        # Sharp dots
        if sdl2.SDL_Init(sdl2.SDL_INIT_VIDEO | sdl2.SDL_INIT_GAMECONTROLLER):
            sys.exit(f"STOPPED: no window possible: {sdl2.SDL_GetError().decode()}")
        self.title, self.turn, self.shape, self.texture = title, turn, None, None
        self.window = self.renderer = None
        self.escape_ends, self.caught, self.gamepads = escape_ends, False, {}

    def open(self, width, height):
        """Twice the size of the picture at first. After that it is the user's"""
        wide, high = (height, width) if self.turn % 2 else (width, height)
        middle = sdl2.SDL_WINDOWPOS_CENTERED
        self.window = sdl2.SDL_CreateWindow(self.title.encode(), middle, middle, 2*wide, 2*high, sdl2.SDL_WINDOW_RESIZABLE)
        self.renderer = sdl2.SDL_CreateRenderer(self.window, -1, 0)
        if not self.renderer:
            sys.exit(f"STOPPED: no window possible: {sdl2.SDL_GetError().decode()}")

    def show(self, width, height, dots):
        if not self.window:
            self.open(width, height)
        if self.shape != (width, height):
            if self.texture:
                sdl2.SDL_DestroyTexture(self.texture)
            self.texture = sdl2.SDL_CreateTexture(self.renderer, sdl2.SDL_PIXELFORMAT_RGB24, sdl2.SDL_TEXTUREACCESS_STREAMING,
                                                  width, height)
            self.shape = (width, height)
        sdl2.SDL_UpdateTexture(self.texture, None, (ctypes.c_char*len(dots)).from_buffer(dots), 3*width)
        self.draw()

    def draw(self):
        """As large as the window allows, in the middle, with the right proportions"""
        if not self.shape:
            return
        width, height = self.shape
        w, h = ctypes.c_int(), ctypes.c_int()
        sdl2.SDL_GetRendererOutputSize(self.renderer, w, h)
        scale = min(w.value/height, h.value/width) if self.turn % 2 else min(w.value/width, h.value/height)
        place = sdl2.SDL_Rect(round((w.value - width*scale)/2), round((h.value - height*scale)/2), round(width*scale), round(height*scale))
        sdl2.SDL_SetRenderDrawColor(self.renderer, 0, 0, 0, 255)
        sdl2.SDL_RenderClear(self.renderer)
        sdl2.SDL_RenderCopyEx(self.renderer, self.texture, None, place, 90.0*self.turn, None, sdl2.SDL_FLIP_NONE)
        sdl2.SDL_RenderPresent(self.renderer)

    def name(self, text):
        if self.window:
            sdl2.SDL_SetWindowTitle(self.window, f"{self.title}   {text}".encode())

    def events(self):
        """Does the window's own work, returns what is left for the viewer, see keys.py. And ("video",) and ("quit",)"""
        event, left = sdl2.SDL_Event(), []
        while sdl2.SDL_PollEvent(event):
            kind = event.type
            if kind == sdl2.SDL_QUIT:
                left.append(("quit",))
            elif kind in (sdl2.SDL_KEYDOWN, sdl2.SDL_KEYUP):
                key, down = event.key.keysym.scancode, kind == sdl2.SDL_KEYDOWN
                if key == sdl2.SDL_SCANCODE_ESCAPE and self.escape_ends:
                    left.append(("quit",))
                elif key not in OWN and not event.key.repeat:
                    left.append(("key", key, down))
                elif down and not event.key.repeat:
                    self.own(OWN[key], left)
            elif kind == sdl2.SDL_WINDOWEVENT:
                self.draw()
                if event.window.event == sdl2.SDL_WINDOWEVENT_FOCUS_LOST:
                    left.append(("away",))
            elif kind == sdl2.SDL_MOUSEMOTION and self.caught:
                left.append(("move", event.motion.xrel, event.motion.yrel, 0))
            elif kind == sdl2.SDL_MOUSEWHEEL and self.caught:
                left.append(("move", 0, 0, event.wheel.y))
            elif kind in (sdl2.SDL_MOUSEBUTTONDOWN, sdl2.SDL_MOUSEBUTTONUP) and self.caught and event.button.button in MOUSE:
                left.append(("button", MOUSE[event.button.button], kind == sdl2.SDL_MOUSEBUTTONDOWN))
            elif kind == sdl2.SDL_CONTROLLERDEVICEADDED:
                gamepad = sdl2.SDL_GameControllerOpen(event.cdevice.which)
                if gamepad:
                    self.gamepads[sdl2.SDL_JoystickInstanceID(sdl2.SDL_GameControllerGetJoystick(gamepad))] = gamepad
                    print(f"Gamepad: {(sdl2.SDL_GameControllerName(gamepad) or b'without a name').decode()}", flush=True)
            elif kind == sdl2.SDL_CONTROLLERDEVICEREMOVED:
                sdl2.SDL_GameControllerClose(self.gamepads.pop(event.cdevice.which, None))
                left += [("pad", bit, False) for bit in GAMEPAD.values()] + [("stick", name, 0) for name, _ in AXES.values()]
            elif kind in (sdl2.SDL_CONTROLLERBUTTONDOWN, sdl2.SDL_CONTROLLERBUTTONUP) and event.cbutton.button in GAMEPAD:
                left.append(("pad", GAMEPAD[event.cbutton.button], kind == sdl2.SDL_CONTROLLERBUTTONDOWN))
            elif kind == sdl2.SDL_CONTROLLERAXISMOTION and event.caxis.axis in AXES:
                name, whole = AXES[event.caxis.axis]
                left.append(("stick", name, max(-127, min(255, int(event.caxis.value/whole)))))
        return left

    def own(self, wish, left):
        if wish == "turn":
            self.turn = (self.turn + 1) % 4
            self.draw()
        elif wish == "full" and self.window:
            full = sdl2.SDL_GetWindowFlags(self.window) & sdl2.SDL_WINDOW_FULLSCREEN_DESKTOP
            sdl2.SDL_SetWindowFullscreen(self.window, 0 if full else sdl2.SDL_WINDOW_FULLSCREEN_DESKTOP)
        elif wish == "mouse":
            self.caught = not self.caught
            sdl2.SDL_SetRelativeMouseMode(sdl2.SDL_TRUE if self.caught else sdl2.SDL_FALSE)
            if not self.caught:
                left += [("button", bit, False) for bit in MOUSE.values()]
        elif wish == "video":
            left.append(("video",))

    def close(self):
        sdl2.SDL_Quit()
