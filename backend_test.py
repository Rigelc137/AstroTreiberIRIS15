
from camera_backend import Iris15
import tifffile

try:
    with Iris15() as camera:

        camera.set_exposure(100)
        camera.set_binning(1, 1)

        frame = camera.capture()

        tifffile.imwrite("backend_test.tif", frame)

        print("Bild gespeichert: backend_test.tif")

except Exception as error:
    print("FEHLER:", error)
