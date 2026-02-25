import os
import datetime

class AppLogger:
    def __init__(self, log_dir="data", log_name="app.log", max_lines=1000):
        self.log_dir = log_dir
        self.log_path = os.path.join(log_dir, log_name)
        self.max_lines = max_lines
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir)
        
        # Initial cleanup if file too big
        self._trim_log()

    def _trim_log(self):
        """Cleans up the log file if it exceeds the line limit."""
        if os.path.exists(self.log_path):
            with open(self.log_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            if len(lines) > self.max_lines:
                # Keep the last 20% to avoid full deletion
                keep_lines = lines[-(self.max_lines // 5):]
                with open(self.log_path, 'w', encoding='utf-8') as f:
                    f.writelines(keep_lines)
                self.log("LOG ROTATED: Old entries cleared.")

    def log(self, message, level="INFO"):
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        record = f"[{timestamp}] [{level}] {message}\n"
        
        # Periodic trim during runtime (roughly every 50 logs)
        if hasattr(self, 'log_counter'):
            self.log_counter += 1
        else:
            self.log_counter = 0
            
        if self.log_counter > 50:
            self._trim_log()
            self.log_counter = 0

        # Write to file
        with open(self.log_path, 'a', encoding='utf-8') as f:
            f.write(record)
        
        # Display in terminal for real-time progress
        print(record.strip())

    def clear(self):
        """Manually clear the log file."""
        with open(self.log_path, 'w', encoding='utf-8') as f:
            f.write(f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [INFO] Logs cleared manually.\n")

# Global singleton
logger = AppLogger()
