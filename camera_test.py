
from pyvcam import pvc
from pyvcam.camera import Camera

print("Initialisiere PVCAM...")

camera_open = False

try:
    pvc.init_pvcam()
    print("PVCAM erfolgreich initialisiert.")

    print("Suche nach Photometrics-Kameras...")
    cameras = list(Camera.detect_camera())

    if not cameras:
        print("FEHLER: Keine Kamera gefunden.")
    else:
        for cam in cameras:
            print("Kamera gefunden:", cam.name)

        cam = cameras[0]

        print("Oeffne Kamera...")
        cam.open()
        camera_open = True

        print("ERFOLG: Kamera wurde geoeffnet!")
        print("Kameraname:", cam.name)

except Exception as error:
    print("FEHLER:", repr(error))

finally:
    if camera_open:
        cam.close()
        print("Kamera geschlossen.")

    try:
        pvc.uninit_pvcam()
    except Exception:
        pass

print("Test beendet.")
