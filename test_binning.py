
from pyvcam import pvc
from pyvcam.camera import Camera

try:
    pvc.init_pvcam()

    cam = next(Camera.detect_camera())
    cam.open()

    print("Kamera:", cam.name)
    print("\nTeste Binning-Modi:\n")

    modi = cam.binnings

    for bx, by in modi:
        try:
            cam.binning = (bx, by)

            frame = cam.get_frame(exp_time=100)

            print(
                f"Binning {bx}x{by}: "
                f"Bildgröße {frame.shape} "
                f"| Datentyp {frame.dtype}"
            )

        except Exception as e:
            print(f"Binning {bx}x{by}: FEHLER: {e}")

    cam.binning = (1, 1)
    print("\nBinning auf 1x1 zurückgesetzt.")

    cam.close()

finally:
    pvc.uninit_pvcam()

print("\nTest abgeschlossen.")
