
from pyvcam import pvc
from pyvcam.camera import Camera
from pyvcam import constants as const

cam = None

try:
    pvc.init_pvcam()
    cam = next(Camera.detect_camera())
    cam.open()

    print("\n===== IRIS 15 – BELICHTUNGSGRENZEN =====\n")

    # Aktuelle Belichtungsauflösung
    resolution = cam.exp_res
    print("Belichtungsmodus:", resolution)
    print("Auflösungen:", cam.exp_resolutions)

    # Minimale und maximale Belichtungszeit direkt aus PVCAM
    minimum = cam.get_param(
        const.PARAM_EXPOSURE_TIME,
        const.ATTR_MIN
    )

    maximum = cam.get_param(
        const.PARAM_EXPOSURE_TIME,
        const.ATTR_MAX
    )

    current = cam.get_param(
        const.PARAM_EXPOSURE_TIME,
        const.ATTR_CURRENT
    )

    print("\nMinimale Belichtungszeit:", minimum)
    print("Maximale Belichtungszeit:", maximum)
    print("Aktuelle Belichtungszeit:", current)

    if resolution == 0:
        print("\nEinheit: Millisekunden")
        print("Minimum in Sekunden:", minimum / 1000)
        print("Maximum in Sekunden:", maximum / 1000)

    elif resolution == 1:
        print("\nEinheit: Mikrosekunden")
        print("Minimum in Sekunden:", minimum / 1_000_000)
        print("Maximum in Sekunden:", maximum / 1_000_000)

    else:
        print("\nUnbekannte Belichtungsauflösung.")

finally:
    if cam is not None and cam.is_open:
        cam.close()

    pvc.uninit_pvcam()

print("\nDiagnose abgeschlossen.")
