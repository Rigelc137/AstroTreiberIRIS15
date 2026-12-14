
from pyvcam import pvc
from pyvcam.camera import Camera
import tifffile

print("Initialisiere PVCAM...")

try:
    pvc.init_pvcam()

    cam = next(Camera.detect_camera())
    cam.open()

    print("Kamera:", cam.name)
    print("Starte Aufnahme...")

    frame = cam.get_frame(exp_time=100)

    print("Aufnahme erfolgreich!")
    print("Bildgroesse:", frame.shape)
    print("Datentyp:", frame.dtype)

    tifffile.imwrite("iris15_test.tif", frame)

    print("Bild gespeichert: iris15_test.tif")

    cam.close()

finally:
    pvc.uninit_pvcam()

print("Fertig!")
