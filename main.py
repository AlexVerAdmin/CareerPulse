import sys
import os
import customtkinter as ctk
from PIL import Image
from dotenv import load_dotenv

# Add src to python path to allow absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from utils.security import verify_authenticity

def main():
    # Проверка подлинности (только для официальных версий с GitHub)
    is_verified = verify_authenticity()
    
    load_dotenv()
    
    # Windows Taskbar Icon Fix: set AppUserModelID
    if sys.platform == "win32":
        try:
            import ctypes
            myappid = 'veremeienko.careerpulse.owl.1.0'
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
        except:
            pass
            
    # Set theme early
    ctk.set_appearance_mode("light")

    # Delayed import of the main app class
    from gui.app_window import CareerPulseApp
    
    # 1. Create the main app but keep it hidden
    app = CareerPulseApp()
    app.is_verified = is_verified
    app.withdraw()

    # 2. Create Splash as a Toplevel of the main app
    splash = ctk.CTkToplevel(app)
    splash.overrideredirect(True)
    splash.attributes("-topmost", True)
    splash.configure(fg_color="white")
    
    # Center splash
    s_width, s_height = 400, 400
    screen_w = splash.winfo_screenwidth()
    screen_h = splash.winfo_screenheight()
    x = (screen_w // 2) - (s_width // 2)
    y = (screen_h // 2) - (s_height // 2)
    splash.geometry(f"{s_width}x{s_height}+{x}+{y}")

    # Logo
    img_path = os.path.join(os.path.dirname(__file__), "Сова.png")
    if not os.path.exists(img_path):
        img_path = os.path.join(os.path.dirname(__file__), "assets", "Сова.png")
        
    try:
        if os.path.exists(img_path):
            img = Image.open(img_path)
            logo = ctk.CTkImage(light_image=img, dark_image=img, size=(300, 300))
            ctk.CTkLabel(splash, image=logo, text="", fg_color="white").pack(expand=True)
    except Exception as e:
        print(f"Splash error: {e}")

    # 3. Transition function
    def startup():
        try:
            if splash.winfo_exists():
                splash.destroy()
            app.deiconify()
            app.focus_force()
        except:
            pass

    # Show splash for 1.5 seconds, then switch
    app.after(1500, startup)
    
    app.mainloop()

if __name__ == "__main__":
    main()
