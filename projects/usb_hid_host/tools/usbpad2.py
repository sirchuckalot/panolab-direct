# The four things the first gamepad run could not show. Everything else is taken from usbpad.py. It only reads.
src = open("projects/usb_hid_host/tools/usbpad.py").read()
exec(src.split('print("\\n>>> SWITCH')[0])
STEPS = (("PUSH THE LEFT STICK STRAIGHT IN until it clicks, twice", lambda g: bits(g) >= 1),
    ("PUSH THE RIGHT STICK STRAIGHT IN until it clicks, twice", lambda g: bits(g) >= 1),
    ("LEFT STICK straight DOWN, all the way, then let go. Once", lambda g: max(r[4] for r in g) > 0xf0),
    ("RIGHT STICK straight DOWN, all the way, then let go. Once", lambda g: max(r[6] for r in g) > 0xf0))
exec("result = []" + src.split("result = []")[1])
