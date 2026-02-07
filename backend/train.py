
import sys
import os
import time

# Ensure we can import from 'app'
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

from app.services.training_service import training_service

def console_log(msg):
    print(f"[TRAIN-CLI] {msg}")

if __name__ == "__main__":
    print("--- Manual Training Trigger ---")
    training_service.set_log_callback(console_log)
    
    # Trigger training
    started = training_service.trigger_training()
    
    if started:
        print("Training process started in background thread.")
        print("Waiting for completion (Ctrl+C to exit monitoring, training will continue)...")
        try:
            while training_service.is_training:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nMonitoring stopped. Training might still be running in background.")
    else:
        print("Could not start training (maybe already running?).")
