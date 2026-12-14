
from pyvcam import pvc
from pyvcam.camera import Camera
import threading
import time

cam = None

def capture():
    try:
        print("Thread: Starte Aufnahme")

        cam.start_seq(
            exp_time=2000,
            num_frames=1,
            reset_frame_counter=True
        )

        print("Thread: Status:", cam.check_frame_status())
        print("Thread: Warte auf Bild")

        frame, fps, frame_count = cam.poll_frame(timeout_ms=62000)

        print("Thread: Bild empfangen:", frame["pixel_data"].shape)

        cam.finish()

    except Exception as ex:
        print("Thread-Fehler:", repr(ex))

        try:
            cam.finish()
        except Exception:
            pass


try:
    print("PVCAM initialisieren...")
    pvc.init_pvcam()

    cameras = list(Camera.detect_camera())
    cam = cameras[0]
    cam.open()

    print("Kamera geöffnet:", cam.name)

    thread = threading.Thread(target=capture)
    thread.start()

    while thread.is_alive():
        thread.join(timeout=0.5)

    print("Test beendet.")

finally:
    if cam is not None:
        try:
            cam.close()
        except Exception:
            pass

    pvc.uninit_pvcam()
    print("PVCAM beendet.")
