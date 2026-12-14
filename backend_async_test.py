
import time
from camera_backend_async import Iris15

with Iris15() as camera:

    camera.start_exposure(1.0)

    print("Aufnahme läuft im Hintergrund...")

    while not camera.check_image_ready():
        print("Warte auf Bild...")
        time.sleep(0.1)

    print("Bild ist bereit!")

    image = camera.get_image()

    print("Bildgröße:", image.shape)
    print("Datentyp:", image.dtype)
    print("Minimum:", image.min())
    print("Maximum:", image.max())

    print("Test abgeschlossen.")
