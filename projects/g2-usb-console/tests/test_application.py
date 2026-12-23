# SPDX-License-Identifier: GPL-3.0-or-later
from test_microsequencer import main
from shared.usb_host.application_host import ApplicationHost

if __name__ == "__main__":
    ApplicationHost().get_fragment()
    main(application=True)
