
from pyvcam import pvc
from pyvcam.camera import Camera


class Iris15:

    def __init__(self):
        self.cam = None
        self.initialized = False

    def open(self):
        """Initialisiert PVCAM und öffnet die Iris 15."""

        if self.cam is not None:
            return

        print("Initialisiere PVCAM...")
        pvc.init_pvcam()
        self.initialized = True

        try:
            cameras = list(Camera.detect_camera())

            if not cameras:
                raise RuntimeError("Keine Photometrics-Kamera gefunden!")

            self.cam = cameras[0]
            self.cam.open()

            print("Kamera geöffnet:", self.cam.name)
            print("Sensorgröße:", self.cam.sensor_size)

        except Exception:
            self.close()
            raise

    def set_exposure(self, milliseconds):
        """Legt die Belichtungszeit in Millisekunden fest."""

        self._check_connection()

        if milliseconds <= 0:
            raise ValueError("Belichtungszeit muss größer als 0 sein.")

        self.cam.exp_time = int(milliseconds)
        print("Belichtungszeit:", milliseconds, "ms")

    def set_binning(self, x, y):
        """Legt das horizontale und vertikale Binning fest."""

        self._check_connection()

        binning = (int(x), int(y))

        if binning not in self.cam.binnings:
            raise ValueError(f"Binning {binning} wird nicht unterstützt.")

        self.cam.binning = binning
        print("Binning eingestellt:", binning)

    def capture(self):
        """Nimmt ein Einzelbild auf und gibt die Bilddaten zurück."""

        self._check_connection()

        print("Aufnahme läuft...")

        frame = self.cam.get_frame()

        print("Aufnahme abgeschlossen.")
        print("Bildgröße:", frame.shape)
        print("Datentyp:", frame.dtype)

        return frame

    def _check_connection(self):
        if self.cam is None or not self.cam.is_open:
            raise RuntimeError("Kamera ist nicht geöffnet.")

    def close(self):
        """Schließt Kamera und PVCAM sauber."""

        if self.cam is not None:
            try:
                self.cam.close()
                print("Kamera geschlossen.")
            finally:
                self.cam = None

        if self.initialized:
            pvc.uninit_pvcam()
            self.initialized = False
            print("PVCAM beendet.")

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
