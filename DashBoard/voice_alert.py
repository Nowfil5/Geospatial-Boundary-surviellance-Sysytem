import time
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import pyttsx3  

class VirtualBoatUnit:
    def __init__(self, root):
        self.root = root
        self.root.title("Geospatial Boundary Surveillance - Virtual Boat Unit")
        self.root.geometry("600x450")
        self.root.configure(bg="#1e1e2e")

        # Audio Engine Initialization
        self.engine = pyttsx3.init()
        self.engine.setProperty('rate', 160)  
        
        self.is_playing = False
        self.current_priority = 3  # 1 = Critical, 2 = Warning, 3 = Info
        
        # Alert Database (Command : (Spoken Text, Priority Level))
        self.alert_db = {
            "BOUNDARY_WARNING": ("Warning! International maritime boundary nearby. Turn back immediately.", 1),
            "TURN_LEFT": ("Alert! Turn left immediately towards Indian coastal waters.", 1),
            "WAVE_HIGH": ("Caution. High wave warning ahead. Reduce boat speed.", 2),
            "SYSTEM_READY": ("Geospatial surveillance system online. GPS calibration complete.", 3)
        }

        self.setup_ui()
        
    def setup_ui(self):
        # Header
        header = tk.Label(self.root, text="LoRa Voice Alert Simulator (v4.2)", 
                          font=("Helvetica", 16, "bold"), bg="#1e1e2e", fg="#cdd6f4")
        header.pack(pady=15)

        # Status Panel
        self.status_var = tk.StringVar(value="System Idle | Listening for LoRa Packets...")
        status_bar = tk.Label(self.root, textvariable=self.status_var, 
                              font=("Consolas", 11), bg="#313244", fg="#a6e3a1", pady=8)
        status_bar.pack(fill=tk.X, padx=20, pady=10)

        # Control Frame (Simulated LoRa Transmissions)
        ctrl_frame = tk.LabelFrame(self.root, text=" Simulate Incoming LoRa Alert Packets ", 
                                   font=("Helvetica", 11, "bold"), bg="#1e1e2e", fg="#89b4fa", padx=15, pady=15)
        ctrl_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        # Simulation Buttons
        btn_styles = [
            ("VOICE_ALERT,BOUNDARY_WARNING", "#f38ba8", lambda: self.receive_lora_packet("VOICE_ALERT,BOUNDARY_WARNING")),
            ("VOICE_ALERT,TURN_LEFT", "#fab387", lambda: self.receive_lora_packet("VOICE_ALERT,TURN_LEFT")),
            ("VOICE_ALERT,WAVE_HIGH", "#f9e2af", lambda: self.receive_lora_packet("VOICE_ALERT,WAVE_HIGH")),
            ("VOICE_ALERT,SYSTEM_READY", "#89dceb", lambda: self.receive_lora_packet("VOICE_ALERT,SYSTEM_READY"))
        ]

        for text, color, cmd in btn_styles:
            btn = tk.Button(ctrl_frame, text=f"Broadcast: [{text}]", font=("Consolas", 10, "bold"),
                            bg=color, fg="#11111b", activebackground=color, relief=tk.FLAT, 
                            cursor="hand2", command=cmd, pady=6)
            btn.pack(fill=tk.X, pady=6)

    def receive_lora_packet(self, raw_packet):
        """Simulates the ESP32 parsing an incoming LoRa ASCII string."""
        self.status_var.set(f"[RX] Packet Received: {raw_packet}")
        self.root.update()
        
        if not raw_packet.startsWith("VOICE_ALERT,") if hasattr(raw_packet, 'startsWith') else not raw_packet.startswith("VOICE_ALERT,"):
            return

        command = raw_packet.split(",")[1].strip()
        
        if command in self.alert_db:
            speech_text, priority = self.alert_db[command]
            self.trigger_audio_alert(command, speech_text, priority)
        else:
            self.status_var.set("[ERR] Unknown command payload dropped.")

    def trigger_audio_alert(self, command, text, priority):
        """Handles priority interruption and triggers audio asynchronously."""
        if self.is_playing and priority >= self.current_priority:
            self.status_var.set(f"[SUPPRESSED] {command} (Lower/Equal priority while active)")
            return

        # Execute audio in a separate thread to prevent GUI freezing
        threading.Thread(target=self._play_audio_thread, args=(command, text, priority), daemon=True).start()

    def _play_audio_thread(self, command, text, priority):
        self.is_playing = True
        self.current_priority = priority
        self.status_var.set(f"[PLAYING P{priority}] Alert: {command}...")
        
        # --- NOTE FOR MP3 INTEGRATION ---
        # To use real Tamil/local language MP3 files instead of TTS:
        # 1. import pygame
        # 2. pygame.mixer.init()
        # 3. pygame.mixer.music.load(f"mp3/{command}.mp3")
        # 4. pygame.mixer.music.play()
        # --------------------------------
        
        self.engine.say(text)
        self.engine.runAndWait()
        
        time.sleep(0.5)  # Buffer delay
        self.is_playing = False
        self.current_priority = 3
        self.status_var.set("System Idle | Listening for LoRa Packets...")

if __name__ == "__main__":
    root = tk.Tk()
    app = VirtualBoatUnit(root)
    root.mainloop()