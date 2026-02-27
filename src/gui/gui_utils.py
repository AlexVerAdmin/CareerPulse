import customtkinter as ctk
from tkinter import Menu
import tkinter as tk

def add_context_menu(widget):
    """Adds a standard Right-Click context menu (Copy/Cut/Paste/Select All) to a CTK widget."""
    
    # Identify the actual underlying tkinter widget for event generation
    target = widget
    if hasattr(widget, "_entry"):
        target = widget._entry
    elif hasattr(widget, "_textbox"):
        target = widget._textbox

    menu = Menu(target, tearoff=0)
    
    def clipboard_copy(event=None):
        try:
            # If there's a selection, use it.
            if hasattr(target, "tag_ranges") and target.tag_ranges("sel"): # Textbox
                text = target.get("sel.first", "sel.last")
            elif hasattr(target, "selection_present") and target.selection_present(): # Entry
                text = target.get()
                # entry.get() gets everything, we need selection only
                if hasattr(target, "index"):
                    start = target.index("sel.first")
                    end = target.index("sel.last")
                    text = text[start:end]
            else:
                return "break"
                
            if text:
                widget.clipboard_clear()
                widget.clipboard_append(text)
        except:
            # Fallback to system event
            target.event_generate("<<Copy>>")
        return "break"

    def clipboard_cut(event=None):
        clipboard_copy()
        try:
            if hasattr(target, "delete"):
                if hasattr(target, "tag_ranges") and target.tag_ranges("sel"):
                    target.delete("sel.first", "sel.last")
                elif hasattr(target, "selection_present") and target.selection_present():
                    target.delete("sel.first", "sel.last")
        except:
            target.event_generate("<<Cut>>")
        return "break"

    def clipboard_paste(event=None):
        try:
            text = widget.clipboard_get()
            if text:
                if hasattr(target, "tag_ranges") and target.tag_ranges("sel"):
                    target.delete("sel.first", "sel.last")
                elif hasattr(target, "selection_present") and target.selection_present():
                    target.delete("sel.first", "sel.last")
                
                if hasattr(target, "insert"):
                    if hasattr(target, "index"): # Entry
                        target.insert(target.index("insert"), text)
                    else: # Textbox
                        target.insert("insert", text)
        except:
            target.event_generate("<<Paste>>")
        return "break"

    def clipboard_select_all(event=None):
        target.focus_set()
        if hasattr(widget, "select_range"): # For CTKEntry
            widget.select_range(0, "end")
            widget.icursor("end")
        elif hasattr(widget, "tag_add"): # For CTKTextbox
            widget.tag_add("sel", "1.0", "end")
        return "break"

    menu.add_command(label="Copy", command=clipboard_copy)
    menu.add_command(label="Cut", command=clipboard_cut)
    menu.add_command(label="Paste", command=clipboard_paste)
    menu.add_separator()
    menu.add_command(label="Select All", command=clipboard_select_all)

    def show_menu(event):
        target.focus_set()
        # Small delay for popup
        menu.tk_popup(event.x_root, event.y_root)
        return "break"

    # Bind right click
    widget.bind("<Button-3>", show_menu)
    if target != widget:
        target.bind("<Button-3>", show_menu)
    
    # Ensure hotkeys work on the widget level too
    for w in [widget, target]:
        w.bind("<Control-a>", clipboard_select_all)
        w.bind("<Control-A>", clipboard_select_all)
        w.bind("<Control-c>", clipboard_copy)
        w.bind("<Control-C>", clipboard_copy)
        w.bind("<Control-v>", clipboard_paste)
        w.bind("<Control-V>", clipboard_paste)
        w.bind("<Control-x>", clipboard_cut)
        w.bind("<Control-X>", clipboard_cut)



def make_label_copyable(label):
    """Allows copying CTKLabel text by right-clicking it."""
    
    target = label
    if hasattr(label, "_label"):
        target = label._label

    menu = Menu(target, tearoff=0)
    
    def copy_action():
        text = label.cget("text")
        # Strip system icons/tags if present in the text
        if " #" in text: # System ID format: "... #123"
            text = text.split("#")[-1].strip()
        
        label.clipboard_clear()
        label.clipboard_append(text)
    
    menu.add_command(label="Copy Text", command=copy_action)
    
    def show_menu(event):
        target.after(10, lambda: menu.tk_popup(event.x_root, event.y_root))
        return "break"
        
    label.bind("<Button-3>", show_menu)
    if target != label:
        target.bind("<Button-3>", show_menu)

# --- Silent Messageboxes Implementation ---
# To avoid the system alert sound on Windows

class _SilentDialog(ctk.CTkToplevel):
    def __init__(self, master, title, message, type="info", buttons=["OK"]):
        if master is None:
            try:
                # Try to use existing root if possible
                master = tk._default_root
            except:
                pass
        
        super().__init__(master)
        self.title(title)
        self.message = message
        self.result = None
        
        # Geometry
        width, height = 350, 180
        if master:
            x = master.winfo_x() + (master.winfo_width() // 2) - (width // 2)
            y = master.winfo_y() + (master.winfo_height() // 2) - (height // 2)
            self.geometry(f"{width}x{height}+{x}+{y}")
        else:
            self.geometry(f"{width}x{height}")
            
        self.attributes("-topmost", True)
        self.resizable(False, False)
        self.grab_set()

        # Content
        color = "#2E7D32" if type == "info" else ("#C62828" if type == "error" else "#EF6C00")
        
        self.frame = ctk.CTkFrame(self, corner_radius=10)
        self.frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.lbl = ctk.CTkLabel(self.frame, text=message, wraplength=300, font=ctk.CTkFont(size=13))
        self.lbl.pack(expand=True, padx=20, pady=20)
        
        self.btn_frame = ctk.CTkFrame(self.frame, fg_color="transparent")
        self.btn_frame.pack(side="bottom", fill="x", pady=10)
        
        for btn_text in buttons:
            btn = ctk.CTkButton(self.btn_frame, text=btn_text, width=80, 
                               fg_color=color, hover_color=color,
                               command=lambda t=btn_text: self._on_click(t))
            btn.pack(side="right" if len(buttons) == 1 else "left", expand=True, padx=10)

        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Return>", lambda e: self._on_click(buttons[0]))
        
    def _on_click(self, value):
        self.result = (value.lower() == "yes" or value.lower() == "ok")
        self.destroy()

def showinfo(title, message, master=None):
    _SilentDialog(master, title, message, type="info").wait_window()

def showwarning(title, message, master=None):
    _SilentDialog(master, title, message, type="warning").wait_window()

def showerror(title, message, master=None):
    _SilentDialog(master, title, message, type="error").wait_window()

def askyesno(title, message, master=None):
    dialog = _SilentDialog(master, title, message, type="warning", buttons=["Yes", "No"])
    dialog.wait_window()
    return dialog.result

# An object that mimics tkinter.messagebox for easy replacement
class _MessageboxReplacement:
    def __init__(self, info, warn, err, q):
        self.showinfo = info
        self.showwarning = warn
        self.showerror = err
        self.askyesno = q

messagebox = _MessageboxReplacement(showinfo, showwarning, showerror, askyesno)


