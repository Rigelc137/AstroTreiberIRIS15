
from pyvcam import pvc
from pyvcam.camera import Camera

def pruefen(cam, name, eigenschaft):
    try:
        wert = getattr(cam, eigenschaft)
        print(f"{name}: {wert}")
    except Exception as e:
        print(f"{name}: Nicht verfügbar ({type(e).__name__})")

try:
    pvc.init_pvcam()
    cam = next(Camera.detect_camera())
    cam.open()

    print("\n===== IRIS 15: FUNKTIONSUMFANG =====\n")

    pruefen(cam, "Binning-Modi", "binnings")
    pruefen(cam, "Bit-Tiefe", "bit_depth")
    pruefen(cam, "Belichtungsmodi", "exp_modes")
    pruefen(cam, "Belichtungsauflösung", "exp_res")
    pruefen(cam, "Temperatur", "temp")
    pruefen(cam, "Temperatur-Sollwert", "temp_setpoint")
    pruefen(cam, "Lüftermodi", "fan_speeds")
    pruefen(cam, "Readout-Zeit", "readout_time")
    pruefen(cam, "Firmware", "firmware_version")

    cam.close()

finally:
    pvc.uninit_pvcam()

print("\nDiagnose abgeschlossen.")
