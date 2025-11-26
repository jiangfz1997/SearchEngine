import subprocess
import time
import sys
import os
import threading

# --- Configuration ---
NUM_WORKERS = 4
CONTROLLER_SCRIPT = "controller.py"
WORKER_SCRIPT = "worker.py"
LOG_DIR = "pr_logs"
MONITOR_INTERVAL = 0.5  # Time interval (in seconds) for monitoring log files

# --- Global process list ---
processes = []


def cleanup():
    """Terminates all running child processes."""
    print("\n[Monitor] Terminating all child processes...")
    for p in processes:
        if p.poll() is None:  # Check if process is still running
            p.terminate()
            p.wait()
    print("[Monitor] Cleanup complete.")


def start_process(name, args, log_file_name):
    """
    Starts a child process and redirects its stdout/stderr to a dedicated log file.

    Args:
        name (str): The logical name of the process (e.g., "Worker 0").
        args (list): The command and arguments for Popen.
        log_file_name (str): The name of the log file in LOG_DIR.
    """
    log_path = os.path.join(LOG_DIR, log_file_name)

    # Critical Fix: Redirect stdout and stderr directly to a file.
    # This delegates I/O handling to the OS, preventing cross-talk between pipes.
    with open(log_path, 'w', encoding='utf-8') as log_file:
        process = subprocess.Popen(
            [sys.executable, *args],
            stdout=log_file,
            stderr=subprocess.STDOUT,
            text=True,
            # Ensure the child process output is encoded as UTF-8
            encoding='utf-8'
        )
        processes.append(process)
        print(f"[Monitor] Starting {name} ({args[0]}): Output redirected to {log_path}")
        return process


def monitor_files(log_files):
    """Continuously monitors log files for new content and prints it to the console."""

    # Store file handles for monitoring
    file_handles = {}

    for name, path in log_files.items():
        # Open in read mode, seek to the end to only read new content
        f = open(path, 'r', encoding='utf-8')
        f.seek(0, 2)
        file_handles[name] = f

    print("\n" + "=" * 50)
    print("[Monitor] Starting real-time log file monitoring...")
    print("=" * 50)

    try:
        # Loop while any process is still running
        while any(p.poll() is None for p in processes):

            for name, f in file_handles.items():
                new_data = f.read()  # Read new content since last seek
                if new_data:
                    # Print new content line by line with the process name label
                    for line in new_data.splitlines():
                        sys.stdout.write(f"[{name}] {line}\n")
                    sys.stdout.flush()

            time.sleep(MONITOR_INTERVAL)

    except Exception as e:
        print(f"\n[Monitor] Monitoring thread error: {e}")
    finally:
        for f in file_handles.values():
            f.close()
        print("\n[Monitor] Monitoring thread exiting.")


if __name__ == "__main__":

    # Ensure log directory exists and is ready
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR, exist_ok=True)

    log_files = {}

    try:
        # 1. Start Worker processes
        for i in range(NUM_WORKERS):
            name = f"Worker {i}"
            log_name = f"worker_{i}.log"
            start_process(name, [WORKER_SCRIPT, str(i), str(NUM_WORKERS)], log_name)
            log_files[name] = os.path.join(LOG_DIR, log_name)

        # 2. Start Controller process
        name = "Controller"
        log_name = "controller.log"
        start_process(name, [CONTROLLER_SCRIPT], log_name)
        log_files[name] = os.path.join(LOG_DIR, log_name)

        # 3. Start the file monitoring thread
        monitor_thread = threading.Thread(target=monitor_files, args=(log_files,))
        monitor_thread.start()

        # 4. Wait for all processes to complete
        while any(p.poll() is None for p in processes):
            time.sleep(1)

        monitor_thread.join()  # Wait for the monitor thread to finish cleanup

        # 5. Report exit codes
        print("\n" + "=" * 50)
        print("[Monitor] All processes have exited.")
        for i, p in enumerate(processes):
            name = "Controller" if i == NUM_WORKERS else f"Worker {i}"
            print(f"[{name}] Exit Code: {p.returncode}")
        print("=" * 50)

    except KeyboardInterrupt:
        print("\n[Monitor] Received interrupt signal (Ctrl+C).")
    except Exception as e:
        print(f"\n[Monitor] Fatal error occurred: {e}")
    finally:
        # 6. Final cleanup
        cleanup()