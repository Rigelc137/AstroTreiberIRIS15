
from pyvcam import pvc
from pyvcam.camera import Camera
import threading


class Iris15:
    def __init__(self):
        self.cam = None
        self.initialized = False
        self.exposure_running = False
        self.image_ready = False
        self.last_image = None
        self.binning = (1, 1)
        self.lock = threading.RLock()
        self.capture_thread = None
        self.exposure_error = None

    def open(self):
        with self.lock:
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

    def set_binning(self, x, y):
        """Stellt das horizontale und vertikale Binning ein."""

        with self.lock:
            self._check_connection()

            if self.exposure_running:
                raise RuntimeError(
                    "Binning kann während einer Aufnahme nicht geändert werden."
                )

            binning = (int(x), int(y))

            if binning not in self.cam.binnings:
                raise ValueError(
                    f"Binning {binning} wird nicht unterstützt."
                )

            self.cam.binning = binning
            self.binning = binning

            print("Binning eingestellt:", binning)

            

    def start_exposure(self, seconds):
        with self.lock:
            self._check_connection()

            if self.exposure_running:
                raise RuntimeError("Es läuft bereits eine Aufnahme.")

            if seconds <= 0:
                raise ValueError("Belichtungszeit muss größer als 0 sein.")

            milliseconds = round(seconds * 1000)

            self.last_image = None
            self.image_ready = False
            self.exposure_error = None
            self.exposure_running = True

            self.capture_thread = threading.Thread(
                target=self._collect_frame,
                args=(milliseconds, seconds),
                daemon=True
            )
            self.capture_thread.start()

            print("Belichtung gestartet:", seconds, "Sekunden")

    def _collect_frame(self, milliseconds, seconds):
        try:
            print("DEBUG: Vor start_seq")

            self.cam.start_seq(
                exp_time=milliseconds,
                num_frames=1,
                reset_frame_counter=True
            )

            print("DEBUG: start_seq erfolgreich")

            status = self.cam.check_frame_status()
            print("DEBUG: Aufnahmestatus:", status)

            frame, fps, frame_count = self.cam.poll_frame(
                timeout_ms=milliseconds + 60000
            )

            print("DEBUG: poll_frame erfolgreich")

            image = frame["pixel_data"].copy()

            self.cam.finish()

            with self.lock:
                self.last_image = image
                self.image_ready = True
                self.exposure_running = False

            print("Bild empfangen:", image.shape)

        except Exception as ex:
            try:
                self.cam.finish()
            except Exception:
                pass

            with self.lock:
                self.exposure_error = str(ex)
                self.image_ready = False
                self.exposure_running = False

            print("PVCAM-Aufnahmefehler:", ex)

    def check_image_ready(self):
        with self.lock:
            self._check_connection()

            if self.exposure_error is not None:
                raise RuntimeError(
                    "PVCAM-Aufnahme fehlgeschlagen: "
                    + self.exposure_error
                )

            return self.image_ready




    def get_image(self):
        with self.lock:
            self._check_connection()

            if not self.check_image_ready():
                raise RuntimeError("Das Bild ist noch nicht fertig.")

            return self.last_image


    def _check_connection(self):
        if self.cam is None or not self.cam.is_open:
            raise RuntimeError("Kamera ist nicht geöffnet.")

    def close(self):
        with self.lock:
            if self.cam is not None:
                try:
                    if self.exposure_running:
                        self.cam.finish()

                    self.cam.close()
                    print("Kamera geschlossen.")

                finally:
                    self.cam = None
                    self.exposure_running = False
                    self.image_ready = False
                    self.last_image = None

            if self.initialized:
                pvc.uninit_pvcam()
                self.initialized = False
                print("PVCAM beendet.")

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
