
from pyvcam import pvc
from pyvcam.camera import Camera
import time

cam = None
pvc_initialized = False

try:
    print("Initialisiere PVCAM...")
    pvc.init_pvcam()
    pvc_initialized = True

    cameras = list(Camera.detect_camera())

    if not cameras:
        raise RuntimeError("Keine Kamera gefunden!")

    cam = cameras[0]
    cam.open()

    print("Kamera geöffnet:", cam.name)

    # Belichtungszeit: 1000 Millisekunden = 1 Sekunde
    exposure_ms = 1000

    print("Starte asynchrone Aufnahme...")
    start_time = time.time()

    cam.start_seq(
        exp_time=exposure_ms,
        num_frames=1,
        reset_frame_counter=True
    )

    print("Aufnahme wurde gestartet.")

    # Auf den Abschluss der Aufnahme warten
    while True:
        status = cam.check_frame_status()
        print("Kamerastatus:", status)

        if status in ("READOUT_COMPLETE", "FRAME_AVAILABLE"):
            break

        if status == "READOUT_FAILED":
            raise RuntimeError("Die Aufnahme ist fehlgeschlagen!")

        time.sleep(0.1)

    # Fertiges Bild abholen
    frame, fps, frame_count = cam.poll_frame(timeout_ms=1000)

    cam.finish()

    image = frame["pixel_data"]

    print("\nAufnahme erfolgreich!")
    print("Bildgröße:", image.shape)
    print("Datentyp:", image.dtype)
    print("Bildrate:", fps)
    print("Frame:", frame_count)
    print("Gesamtdauer:", round(time.time() - start_time, 2), "Sekunden")

finally:
    if cam is not None:
        if cam.is_open:
            cam.close()

    if pvc_initialized:
        pvc.uninit_pvcam()

    print("PVCAM beendet.")
