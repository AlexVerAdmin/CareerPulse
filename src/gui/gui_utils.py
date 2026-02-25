import customtkinter as ctk
from tkinter import Menu
import tkinter as tk

def add_context_menu(widget):
    """Adds a standard Right-Click context menu (Copy/Cut/Paste/Select All) to a CTK widget."""
    
    # Identify the actual underlying tkinter widget for event generation
    # CustomTkinter widgets are wrappers: CTKEntry -> _entry, CTKTextbox -> _textbox
    target = widget
    if hasattr(widget, "_entry"):
        target = widget._entry
    elif hasattr(widget, "_textbox"):
        target = widget._textbox

    # Create the menu using the target's master to ensure it belongs to the same window
    menu = Menu(target, tearoff=0)
    
    def clipboard_copy(event=None):
        try:
            # Try manual copy first if possible for better reliability
            if hasattr(target, "selection_get"):
                try:
                    selected = target.selection_get()
                    if selected:
                        widget.clipboard_clear()
                        widget.clipboard_append(selected)
                        return "break"
                except: pass
            target.event_generate("<<Copy>>")
        except: pass
        return "break"

    def clipboard_cut(event=None):
        target.event_generate("<<Cut>>")
        return "break"

    def clipboard_paste(event=None):
        target.event_generate("<<Paste>>")
        return "break"

    def clipboard_select_all(event=None):
        if hasattr(widget, "select_range"): # For CTKEntry
            widget.select_range(0, "end")
            if hasattr(widget, "icursor"):
                widget.icursor("end")
        elif hasattr(widget, "tag_add"): # For CTKTextbox
            widget.tag_add("sel", "1.0", "end")
        elif hasattr(target, "selection_range"): # fallback for raw entry
            target.selection_range(0, "end")
        return "break"

    menu.add_command(label="Copy", command=clipboard_copy)
    menu.add_command(label="Cut", command=clipboard_cut)
    menu.add_command(label="Paste", command=clipboard_paste)
    menu.add_separator()
    menu.add_command(label="Select All", command=clipboard_select_all)

    def show_menu(event):
        # Force focus to the underlying widget so events are received correctly
        target.focus_set()
        # Small delay to ensure focus is processed on some systems
        target.after(10, lambda: menu.tk_popup(event.x_root, event.y_root))
        return "break"

    # Bind right click to both the wrapper and the target to ensure it catches clicks
    widget.bind("<Button-3>", show_menu)
    if target != widget:
        target.bind("<Button-3>", show_menu)
    
    # Explicitly bind hotkeys to target (inner widget) as CTK often blocks them
    target.bind("<Control-a>", clipboard_select_all)
    target.bind("<Control-A>", clipboard_select_all)
    target.bind("<Control-c>", clipboard_copy)
    target.bind("<Control-C>", clipboard_copy)
    target.bind("<Control-v>", clipboard_paste)
    target.bind("<Control-V>", clipboard_paste)
    target.bind("<Control-x>", clipboard_cut)
    target.bind("<Control-X>", clipboard_cut)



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


