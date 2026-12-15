
from pyvcam import pvc
from pyvcam.camera import Camera
from pyvcam import constants as const
from datetime import datetime, timezone
import threading
import time


# Sicherheitsgrenze für die Belichtungszeit in Sekunden (1 Stunde),
# auch wenn PVCAM einen noch größeren Wert erlauben würde.
MAX_EXPOSURE_LIMIT_S = 3600.0

# Wird verwendet, falls PVCAM den Höchstwert nicht liefern kann.
FALLBACK_EXPOSURE_MAX_S = 20.0

# Läuft eine abgebrochene Belichtung nur noch so kurz aus, wartet ein neues
# StartExposure einfach darauf, statt einen Fehler zu melden (Sekunden).
SHORT_WAIT_S = 3.0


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
        self.exposure_max = FALLBACK_EXPOSURE_MAX_S
        self.abort_requested = False
        # Voraussichtliches Ende der laufenden Belichtung (time.monotonic()).
        self.exposure_end = 0.0
        # Für LastExposureDuration / LastExposureStartTime.
        # None = seit dem Start des Servers noch keine Belichtung.
        self.last_exposure_duration = None
        self.last_exposure_start = None
        # Von NINA gesetzte Bildgröße (NumX/NumY, in gebinnten Pixeln).
        # None = volles Bild zum aktuellen Binning.
        self.num_x = None
        self.num_y = None
        # Von NINA gesetzter Bildanfang (StartX/StartY). Bisher nur 0 nutzbar,
        # andere Werte lehnt StartExposure ab (noch keine Teilbilder).
        self.start_x = 0
        self.start_y = 0
        # Pixelgröße (X, Y) in Mikrometern, beim Verbinden aus PVCAM gelesen.
        # None = konnte nicht gelesen werden.
        self.pixel_size = None
        # Trennen im Hintergrund (während eine Belichtung noch ausläuft).
        self.disconnecting = False
        self.close_thread = None

    def open(self):
        # Läuft noch ein Trennen im Hintergrund? Erst fertig werden lassen.
        # (Außerhalb des Locks, denn close() braucht den Lock selbst.)
        # Nur kurz warten (wie bei start_exposure), sonst sofort eine klare
        # Meldung – langes Warten würde den Server blockieren und in NINA
        # zu einem Timeout führen.
        thread = self.close_thread
        if thread is not None and thread.is_alive():
            remaining = self.remaining_exposure_s()
            if remaining > SHORT_WAIT_S:
                raise RuntimeError(
                    "Die Kamera wird noch getrennt (Belichtung läuft noch ca. "
                    f"{remaining:.0f} s aus). Bitte danach erneut verbinden."
                )
            print("Warte, bis das Trennen im Hintergrund fertig ist...")
            thread.join(timeout=SHORT_WAIT_S + 5)
            if thread.is_alive():
                raise RuntimeError(
                    "Die Kamera wird noch getrennt. Bitte gleich erneut verbinden."
                )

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

                # Einmalig beim Verbinden auslesen – nicht während einer
                # Belichtung, damit PVCAM dann nicht gestört wird.
                self.exposure_max = self._read_exposure_max()
                print("Maximale Belichtungszeit:", self.exposure_max, "s")

                self.pixel_size = self._read_pixel_size()
                print("Pixelgröße (µm):", self.pixel_size)

                # Frischer Zustand bei jedem Verbinden (wie es ASCOM erwartet):
                # Binning 1x1, volles Bild, Start 0/0, noch keine Belichtung.
                self.cam.binning = (1, 1)
                self.binning = (1, 1)
                self.num_x = None
                self.num_y = None
                self.start_x = 0
                self.start_y = 0
                self.last_exposure_duration = None
                self.last_exposure_start = None
                self.image_ready = False
                self.last_image = None

            except Exception:
                self.close()
                raise

    def _read_exposure_max(self):
        """Liest die maximale Belichtungszeit (in Sekunden) aus PVCAM."""
        try:
            # Der Treiber übergibt Belichtungszeiten in Millisekunden.
            if self.cam.exp_res != const.EXP_RES_ONE_MILLISEC:
                print("WARNUNG: Belichtungsauflösung ist nicht Millisekunden!")

            max_ms = self.cam.get_param(
                const.PARAM_EXPOSURE_TIME, const.ATTR_MAX
            )
            return min(max_ms / 1000.0, MAX_EXPOSURE_LIMIT_S)

        except Exception as ex:
            print("Maximale Belichtungszeit nicht lesbar, verwende",
                  FALLBACK_EXPOSURE_MAX_S, "s:", ex)
            return FALLBACK_EXPOSURE_MAX_S

    def _read_pixel_size(self):
        """Liest die Pixelgröße (X, Y) in Mikrometern aus PVCAM.

        Bevorzugt den Pixelabstand (..._DIST, "Pitch"), sonst die Größe
        der lichtempfindlichen Fläche (..._SIZE). PVCAM liefert Nanometer.
        Gibt None zurück, wenn nichts lesbar ist.
        """
        result = []
        for axis, params in (
            ("X", (const.PARAM_PIX_SER_DIST, const.PARAM_PIX_SER_SIZE)),
            ("Y", (const.PARAM_PIX_PAR_DIST, const.PARAM_PIX_PAR_SIZE)),
        ):
            value_nm = None
            for param in params:
                try:
                    value = self.cam.get_param(param)
                    if value:
                        value_nm = value
                        break
                except Exception:
                    pass  # Parameter nicht verfügbar -> nächsten versuchen

            if value_nm is None:
                print("Pixelgröße", axis, "nicht lesbar.")
                return None

            result.append(value_nm / 1000.0)  # Nanometer -> Mikrometer

        return tuple(result)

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

            # Nach einer Binning-Änderung wieder das volle Bild verwenden.
            self.num_x = None
            self.num_y = None

            print("Binning eingestellt:", binning)

    def full_frame_size(self):
        """Volle Bildgröße (Breite, Höhe) beim aktuellen Binning."""
        self._check_connection()
        width, height = self.cam.sensor_size
        return width // self.binning[0], height // self.binning[1]

            

    def remaining_exposure_s(self):
        """Wie viele Sekunden die laufende Belichtung noch ungefähr dauert."""
        return max(0.0, self.exposure_end - time.monotonic())

    def start_exposure(self, seconds):
        # Läuft eine abgebrochene Belichtung nur noch kurz aus, darauf warten.
        # (Außerhalb des Locks: join() gibt Python frei, der Thread kann
        # seine Zustände setzen.)
        thread = self.capture_thread
        if (self.exposure_running and self.abort_requested
                and thread is not None
                and self.remaining_exposure_s() <= SHORT_WAIT_S):
            thread.join(timeout=SHORT_WAIT_S + 2)

        with self.lock:
            self._check_connection()

            if self.disconnecting:
                raise RuntimeError("Die Kamera wird gerade getrennt.")

            if self.exposure_running:
                if self.abort_requested:
                    raise RuntimeError(
                        "Die abgebrochene Belichtung läuft noch ca. "
                        f"{self.remaining_exposure_s():.0f} s aus "
                        "(die Kamera kann nicht früher stoppen). "
                        "Bitte kurz warten."
                    )
                raise RuntimeError("Es läuft bereits eine Aufnahme.")

            if seconds <= 0:
                raise ValueError("Belichtungszeit muss größer als 0 sein.")

            if seconds > self.exposure_max:
                raise ValueError(
                    f"Belichtungszeit darf höchstens {self.exposure_max} s sein."
                )

            milliseconds = round(seconds * 1000)

            # Volles Bild oder Teilbild in PVCAM einstellen.
            self._apply_roi()

            self.last_image = None
            self.image_ready = False
            self.exposure_error = None
            self.abort_requested = False
            self.exposure_running = True

            self.capture_thread = threading.Thread(
                target=self._collect_frame,
                args=(milliseconds, seconds),
                daemon=True
            )
            self.capture_thread.start()

            print("Belichtung gestartet:", seconds, "Sekunden")

    def _apply_roi(self):
        """Stellt in PVCAM das volle Bild oder das Teilbild aus StartX/Y, NumX/Y ein.

        Wird nur aus start_exposure() aufgerufen, wenn keine Belichtung läuft.
        Die Grenzen hat camera.py (StartExposure) schon geprüft.
        """
        bx, by = self.binning
        full_x, full_y = self.full_frame_size()
        nx = self.num_x if self.num_x is not None else full_x
        ny = self.num_y if self.num_y is not None else full_y

        # Immer erst zurück aufs volle Bild, sonst hängt pyvcam ein
        # zweites ROI an, statt das alte zu ersetzen.
        self.cam.reset_rois()
        # pyvcam merkt sich das Binning je ROI-Objekt; das Vollbild-ROI kann
        # noch ein altes Binning tragen. Deshalb neu setzen (nur in pyvcam,
        # die Kamera selbst wird dabei nicht angesprochen).
        self.cam.binning = self.binning

        if (self.start_x, self.start_y, nx, ny) != (0, 0, full_x, full_y):
            # pyvcam rechnet in Sensorpixeln (ohne Binning).
            self.cam.set_roi(self.start_x * bx, self.start_y * by, nx * bx, ny * by)
            print(f"Teilbild: Start {self.start_x}/{self.start_y}, "
                  f"Größe {nx}x{ny} bei Binning {bx}x{by}")

    def _collect_frame(self, milliseconds, seconds):
        try:
            # Wurde schon abgebrochen, bevor die Aufnahme überhaupt startete?
            if self.abort_requested:
                raise RuntimeError("Abgebrochen vor dem Start.")

            # Startzeitpunkt (UTC) und Dauer für LastExposure... merken.
            self.last_exposure_start = datetime.now(timezone.utc)
            self.last_exposure_duration = seconds
            self.exposure_end = time.monotonic() + seconds

            self.cam.start_seq(
                exp_time=milliseconds,
                num_frames=1,
                reset_frame_counter=True
            )

            frame, fps, frame_count = self.cam.poll_frame(
                timeout_ms=milliseconds + 60000
            )

            image = frame["pixel_data"].copy()

            self.cam.finish()

            with self.lock:
                aborted = self.abort_requested
                if aborted:
                    # Belichtung wurde abgebrochen: Bild verwerfen.
                    self.last_image = None
                    self.image_ready = False
                else:
                    self.last_image = image
                    self.image_ready = True
                self.exposure_running = False

            if aborted:
                print("Abgebrochene Belichtung beendet, Bild verworfen.")
            else:
                print("Bild empfangen:", image.shape)

        except Exception as ex:
            try:
                self.cam.finish()
            except Exception:
                pass

            with self.lock:
                self.image_ready = False
                self.exposure_running = False

                if self.abort_requested:
                    # Gewollter Abbruch durch den Benutzer: kein Fehler.
                    self.exposure_error = None
                    print("Belichtung wurde abgebrochen.")
                else:
                    self.exposure_error = str(ex)
                    print("PVCAM-Aufnahmefehler:", ex)

    def abort_exposure(self):
        """Bricht eine laufende Belichtung ab (ohne Bild) – "weicher" Abbruch.

        Die Iris 15 kann eine Belichtung nicht vorzeitig stoppen: Jeder
        PVCAM-Abbruch (finish/abort) wartet bis zum Belichtungsende und hält
        dabei ganz Python an (gemessen mit diagnose_abort.py). Deshalb wird
        hier nur markiert, dass das Bild verworfen werden soll, und sofort
        geantwortet. Die Belichtung läuft im Hintergrund zu Ende.
        """
        with self.lock:
            self._check_connection()

            if not self.exposure_running:
                return  # Nichts zu tun – laut ASCOM kein Fehler.

            self.abort_requested = True

        print("Abbruch angefordert – Belichtung läuft noch ca.",
              round(self.remaining_exposure_s()), "s im Hintergrund aus,",
              "das Bild wird verworfen.")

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

    def disconnect_async(self):
        """Trennen, ohne auf eine laufende Belichtung zu warten.

        Ohne Belichtung wird sofort geschlossen (wie close()). Läuft eine
        Belichtung, wird sie verworfen und die Kamera in einem Hintergrund-
        Thread geschlossen, sobald sie ausgelaufen ist. So antwortet der
        Server sofort und NINA läuft nicht in ein Timeout.
        """
        with self.lock:
            if self.disconnecting:
                return  # Trennen läuft schon.
            running = self.exposure_running and self.cam is not None
            if running:
                self.disconnecting = True

        if not running:
            self.close()
            return

        print("Trennen angefordert – die Kamera wird nach dem Ende der "
              "Belichtung im Hintergrund geschlossen.")
        self.close_thread = threading.Thread(
            target=self._close_in_background, daemon=True
        )
        self.close_thread.start()

    def _close_in_background(self):
        try:
            self.close()
        except Exception as ex:
            print("Fehler beim Trennen im Hintergrund:", ex)
        finally:
            self.disconnecting = False

    def close(self):
        # Eine laufende Belichtung kann die Kamera nicht vorzeitig stoppen.
        # Deshalb: Bild verwerfen lassen und auf das Ende des Aufnahme-Threads
        # warten. Erst danach darf PVCAM beendet werden, sonst greift der
        # Thread noch auf eine geschlossene Kamera zu.
        # (Außerhalb des Locks; join() gibt Python frei, der Server bleibt
        # erreichbar.)
        thread = self.capture_thread
        if self.exposure_running and self.cam is not None:
            try:
                self.abort_exposure()
            except Exception as ex:
                print("Abbruch beim Trennen fehlgeschlagen:", ex)

            if thread is not None:
                remaining = self.remaining_exposure_s()
                print(f"Warte bis zu {remaining + 10:.0f} s auf das Ende "
                      "der laufenden Belichtung...")
                thread.join(timeout=remaining + 10)

        with self.lock:
            if self.cam is not None:
                try:
                    # Nur zur Sicherheit, falls der Thread nicht rechtzeitig
                    # fertig wurde.
                    if self.exposure_running:
                        try:
                            self.cam.finish()
                        except Exception:
                            pass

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
