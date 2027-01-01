# SPDX-License-Identifier: GPL-3.0-or-later
"""The viewer's window. Plain SDL: it makes the picture larger, turns it, and says which keys were pressed"""
import ctypes
import sys

try:
    import sdl2
except ImportError:
    sys.exit("STOPPED: this computer needs SDL for the window: sudo apt install python3-sdl2")

KEYS = {sdl2.SDLK_F9: "video", sdl2.SDLK_F10: "turn", sdl2.SDLK_F11: "full", sdl2.SDLK_ESCAPE: "quit"}


class Window:
    def __init__(self, title, turn):
        sdl2.SDL_SetHint(sdl2.SDL_HINT_RENDER_SCALE_QUALITY, b"nearest")        # Sharp dots
        if sdl2.SDL_Init(sdl2.SDL_INIT_VIDEO):
            sys.exit(f"STOPPED: no window possible: {sdl2.SDL_GetError().decode()}")
        self.title, self.turn, self.shape, self.texture = title, turn, None, None
        self.window = self.renderer = None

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
        """Does the window's own work, returns what is left for the viewer: "video" or "quit" """
        event, wishes = sdl2.SDL_Event(), []
        while sdl2.SDL_PollEvent(event):
            wish = None
            if event.type == sdl2.SDL_QUIT:
                wish = "quit"
            elif event.type == sdl2.SDL_KEYDOWN and not event.key.repeat:
                wish = KEYS.get(event.key.keysym.sym)
            elif event.type == sdl2.SDL_WINDOWEVENT:
                self.draw()
            if wish == "turn":
                self.turn = (self.turn + 1) % 4
                self.draw()
            elif wish == "full":
                full = sdl2.SDL_GetWindowFlags(self.window) & sdl2.SDL_WINDOW_FULLSCREEN_DESKTOP
                sdl2.SDL_SetWindowFullscreen(self.window, 0 if full else sdl2.SDL_WINDOW_FULLSCREEN_DESKTOP)
            elif wish:
                wishes.append(wish)
        return wishes

    def close(self):
        sdl2.SDL_Quit()
