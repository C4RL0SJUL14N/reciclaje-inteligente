import tkinter as tk
from tkinter import Label, Button, messagebox
from PIL import Image, ImageTk
import os
import time
import cv2
import google.generativeai as genai
import configparser
import serial
import serial.tools.list_ports

# --- Configuración de API de Gemini ---
try:
    config = configparser.ConfigParser()
    # Comprobar si el archivo existe para dar un error más claro
    if not os.path.exists('config.ini'):
        raise FileNotFoundError("No se encuentra el archivo config.ini")
    config.read('config.ini')
    api_key = config['GEMINI']['API_KEY']
    if 'INSERTA' in api_key or not api_key:
        raise ValueError("Por favor, inserta tu API_KEY en el archivo config.ini.")
    genai.configure(api_key=api_key)
except (configparser.Error, KeyError, ValueError, FileNotFoundError) as e:
    messagebox.showerror("Error de Configuración de API", f"No se pudo leer la API Key desde config.ini: {e}")
    exit()

# --- Constantes ---
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
SETUP_DIR = "c:\\Desarrollo\\Reciclaje_ai_gemini_v2\\Setup"
CAPTURED_IMAGE_PATH = "c:\\Desarrollo\\Reciclaje_ai_gemini_v2\\captured_image.jpg"

class RecyclingApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Asistente de Reciclaje IA")
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        self.image_map = {
            "Carton o Papel": ("carton.png", "cartontxt.png"),
            "Metal": ("metal.png", "metaltxt.png"),
            "Plastico": ("plastico.png", "plasticotxt.png"),
            "Riesgo Biologico": ("medical.png", "medicaltxt.png"),
            "Vidrio": ("vidrio.png", "vidriotxt.png")
        }

        self.bg_image_path = os.path.join(SETUP_DIR, "Canva.png")
        self.canvas = tk.Canvas(root, width=WINDOW_WIDTH, height=WINDOW_HEIGHT)
        self.canvas.pack()

        self.cameras = self.detect_cameras()
        self.selected_camera = tk.StringVar()

        self.setup_main_screen()
        self.setup_arduino()

    def find_arduino_port(self):
        """Encuentra el puerto COM del Arduino."""
        ports = serial.tools.list_ports.comports()
        for port in ports:
            if "Arduino" in port.description:
                return port.device
        return None

    def setup_arduino(self):
        """Configura la conexión con Arduino."""
        self.arduino_port = self.find_arduino_port()
        self.serial_connection = None
        if self.arduino_port:
            try:
                self.serial_connection = serial.Serial(self.arduino_port, 9600, timeout=1)
                time.sleep(2)  # Esperar a que la conexión se establezca
            except serial.SerialException as e:
                messagebox.showerror("Error de Arduino", f"No se pudo conectar con Arduino en {self.arduino_port}: {e}")
        else:
            messagebox.showwarning("Arduino no Encontrado", "No se encontró ningún Arduino conectado. La funcionalidad del motor estará desactivada.")

    def send_to_arduino(self, category):
        """Envía la señal correspondiente a la categoría al Arduino."""
        if not self.serial_connection:
            print("Advertencia: No hay conexión con Arduino.")
            return

        category_map = {
            "Carton o Papel": b'1',
            "Metal": b'2',
            "Plastico": b'3',
            "Riesgo Biologico": b'4',
            "Vidrio": b'5'
        }
        
        signal = category_map.get(category)
        
        if signal:
            try:
                self.serial_connection.write(signal)
                print(f"Señal '{signal.decode()}' enviada a Arduino para la categoría '{category}'.")
            except serial.SerialException as e:
                messagebox.showerror("Error de Comunicación", f"Error al enviar datos a Arduino: {e}")
        else:
            print(f"Advertencia: No hay señal definida para la categoría '{category}'.")

    def on_closing(self):
        """Maneja el cierre de la aplicación."""
        if hasattr(self, 'countdown_job'):
            self.root.after_cancel(self.countdown_job)
        if self.serial_connection and self.serial_connection.is_open:
            self.serial_connection.close()
            print("Conexión serial con Arduino cerrada.")
        self.root.destroy()

    def detect_cameras(self):
        """Detecta las cámaras disponibles en el sistema."""
        index = 0
        arr = []
        while True:
            cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                break
            else:
                arr.append(index)
            cap.release()
            index += 1
        return arr

    def setup_main_screen(self):
        """Configura la pantalla de bienvenida."""
        # Cancelar la cuenta atrás si está en curso
        if hasattr(self, 'countdown_job'):
            self.root.after_cancel(self.countdown_job)
            delattr(self, 'countdown_job')

        self.clear_canvas()
        pil_img = Image.open(self.bg_image_path)
        pil_img = pil_img.resize((WINDOW_WIDTH, WINDOW_HEIGHT), Image.Resampling.LANCZOS)
        self.bg_image = ImageTk.PhotoImage(pil_img)
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.bg_image)

        self.photo_button = Button(self.root, text="Tomar Foto", command=self.take_photo, font=("Arial", 16, "bold"), bg="#4CAF50", fg="white", relief=tk.RAISED, borderwidth=3)
        self.canvas.create_window(WINDOW_WIDTH / 2, WINDOW_HEIGHT - 70, window=self.photo_button)

        if self.cameras:
            self.selected_camera.set(self.cameras[0]) # set the default value
            self.camera_menu = tk.OptionMenu(self.root, self.selected_camera, *self.cameras)
            self.canvas.create_window(WINDOW_WIDTH / 2, WINDOW_HEIGHT - 120, window=self.camera_menu)
        else:
            messagebox.showwarning("Sin Cámaras", "No se encontraron cámaras en el sistema.")

    def take_photo(self):
        """Abre la cámara, espera 30 segundos y captura una imagen automáticamente."""
        if not self.cameras:
            messagebox.showerror("Error de Cámara", "No hay cámaras disponibles para tomar una foto.")
            return

        camera_index = int(self.selected_camera.get())
        cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)

        if not cap.isOpened():
            messagebox.showerror("Error de Cámara", f"No se pudo acceder a la cámara {camera_index}.")
            return

        start_time = time.time()
        end_time = start_time + 30
        img_captured = False
        
        window_name = "Captura automática en 30s... (ESC para cancelar)"
        cv2.namedWindow(window_name)

        while True:
            ret, frame = cap.read()
            if not ret:
                messagebox.showerror("Error de Cámara", "No se pudo leer el frame de la cámara.")
                break

            current_time = time.time()
            remaining = end_time - current_time

            if remaining <= 0:
                cv2.imwrite(CAPTURED_IMAGE_PATH, frame)
                img_captured = True
                break

            # Mostrar contador
            countdown_text = f"Capturando en {int(remaining) + 1}..."
            font = cv2.FONT_HERSHEY_SIMPLEX
            text_size = cv2.getTextSize(countdown_text, font, 1, 2)[0]
            text_x = (frame.shape[1] - text_size[0]) // 2
            text_y = 50
            cv2.putText(frame, countdown_text, (text_x, text_y), font, 1, (0, 0, 255), 2)
            
            cv2.imshow(window_name, frame)

            key = cv2.waitKey(1) & 0xFF
            if key == 27: # ESC
                break
        
        cap.release()
        cv2.destroyAllWindows()

        if img_captured:
            self.run_ai_classification()

    def run_ai_classification(self):
        """Prepara y ejecuta la clasificación de la imagen con Gemini."""
        self.show_loading_screen()
        self.root.update()

        try:
            img = Image.open(CAPTURED_IMAGE_PATH)
            model = genai.GenerativeModel('gemini-2.5-flash')
            prompt = f"Analiza la imagen y clasifica el objeto principal en una de las siguientes categorías: {', '.join(self.image_map.keys())}. Responde únicamente con el nombre exacto de la categoría."
            
            response = model.generate_content([prompt, img])
            category = response.text.strip()

            if category in self.image_map:
                self.display_results(category)
            else:
                messagebox.showwarning("Clasificación no Válida", f"La IA devolvió una categoría inesperada: '{category}'. Por favor, intente con otra foto.")
                self.setup_main_screen()

        except Exception as e:
            messagebox.showerror("Error de IA", f"Ocurrió un error durante la clasificación: {e}")
            self.setup_main_screen()

    def display_results(self, category):
        """Muestra la pantalla de resultados y programa un reinicio automático."""
        self.send_to_arduino(category)
        self.clear_canvas()
        # Redibujar el fondo
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.bg_image)

        # Imagen de categoría (izquierda)
        cat_img_path = os.path.join(SETUP_DIR, self.image_map[category][0])
        pil_cat_img = Image.open(cat_img_path).resize((200, 200), Image.Resampling.LANCZOS)
        self.cat_img_tk = ImageTk.PhotoImage(pil_cat_img)
        self.canvas.create_image(75, 269, anchor=tk.NW, image=self.cat_img_tk)

        # Imagen capturada (centro)
        cap_img_path = CAPTURED_IMAGE_PATH
        pil_cap_img = Image.open(cap_img_path).resize((640, 480), Image.Resampling.LANCZOS)
        self.cap_img_tk = ImageTk.PhotoImage(pil_cap_img)
        self.canvas.create_image(319, 110, anchor=tk.NW, image=self.cap_img_tk)

        # Imagen de texto (derecha)
        txt_img_path = os.path.join(SETUP_DIR, self.image_map[category][1])
        pil_txt_img = Image.open(txt_img_path).resize((200, 200), Image.Resampling.LANCZOS)
        self.txt_img_tk = ImageTk.PhotoImage(pil_txt_img)
        self.canvas.create_image(995, 310, anchor=tk.NW, image=self.txt_img_tk)

        # Botón de reinicio
        self.reset_button = Button(self.root, text="Reiniciar Ahora", command=self.setup_main_screen, font=("Arial", 14, "bold"), bg="#f44336", fg="white")
        self.canvas.create_window(WINDOW_WIDTH / 2, WINDOW_HEIGHT - 70, window=self.reset_button)

        # Iniciar el temporizador para el reinicio automático
        self.start_auto_reset_countdown(30)

    def start_auto_reset_countdown(self, seconds):
        """Inicia la cuenta atrás para reiniciar la aplicación a la pantalla principal."""
        self.countdown_seconds = seconds
        # Etiqueta para la cuenta atrás
        self.countdown_label = Label(self.root, text=f"Reinicio automático en {self.countdown_seconds}s", font=("Arial", 12), bg="#212121", fg="white")
        self.canvas.create_window(WINDOW_WIDTH / 2, WINDOW_HEIGHT - 110, window=self.countdown_label)
        
        self.update_countdown()

    def update_countdown(self):
        """Actualiza la etiqueta de la cuenta atrás cada segundo."""
        if self.countdown_seconds > 0:
            self.countdown_label.config(text=f"Reinicio automático en {self.countdown_seconds}s")
            self.countdown_seconds -= 1
            self.countdown_job = self.root.after(1000, self.update_countdown)
        else:
            self.setup_main_screen()

    def show_loading_screen(self):
        """Muestra un mensaje de 'Clasificando...'"""
        self.clear_canvas()
        self.canvas.create_text(WINDOW_WIDTH / 2, WINDOW_HEIGHT / 2, text="Clasificando, por favor espera...", font=("Arial", 20, "bold"), fill="white")
        # Un fondo oscuro para que el texto sea legible
        self.canvas.configure(bg="#212121")

    def clear_canvas(self):
        """Limpia todos los elementos del canvas."""
        self.canvas.delete("all")
        self.canvas.configure(bg="#FFFFFF") # Restaura el fondo por defecto

if __name__ == "__main__":
    app_root = tk.Tk()
    app = RecyclingApp(app_root)
    app_root.mainloop()