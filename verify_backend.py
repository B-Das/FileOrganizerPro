import os
import shutil
import time
from pathlib import Path
from organize import organize_files_backend

base_path = Path(r"c:\Users\biraj\Documents\python scripts")
test_src = base_path / "test_source"
test_dst = base_path / "test_dest"

def clean_sandboxes():
    if test_src.exists():
        shutil.rmtree(test_src)
    if test_dst.exists():
        shutil.rmtree(test_dst)
    test_src.mkdir(parents=True, exist_ok=True)
    test_dst.mkdir(parents=True, exist_ok=True)

def populate_test_files():
    clean_sandboxes()
    
    # Create 5 test files, each exactly 2 MB in size
    # With a 5 MB cap, Volume_1 should hold 2 files (4MB), Volume_2 should hold 2 files (4MB), Volume_3 should hold 1 file (2MB)
    for i in range(1, 6):
        file_path = test_src / f"file_{i}.dat"
        # Write exactly 2 * 1024 * 1024 bytes (2 MB)
        with open(file_path, "wb") as f:
            f.write(b"\0" * (2 * 1024 * 1024))
            
    # Also write one oversize file of 6 MB to test oversize protection
    oversize_file = test_src / "oversize.dat"
    with open(oversize_file, "wb") as f:
        f.write(b"\0" * (6 * 1024 * 1024))

    print("[SUCCESS] Sandbox populated with 5 files of 2MB each and 1 oversize file of 6MB.")

def run_tests():
    populate_test_files()
    
    logs = []
    def log_cb(msg):
        # Strip and replace all emojis to prevent Windows console encoding crashes
        msg_clean = msg
        for emoji, rep in [("❌", "ERR"), ("📁", "DIR"), ("🔍", "DRY"), ("✅", "OK"), ("📦", "PART"), ("⚠️", "WARN")]:
            msg_clean = msg_clean.replace(emoji, rep)
        # Strip any remaining non-ascii characters
        msg_clean = msg_clean.encode('ascii', errors='ignore').decode('ascii')
        logs.append(msg_clean)
        print(f" LOG: {msg_clean}")
        
    def progress_cb(current, total):
        pass
        
    finished_status = []
    def finish_cb(success, transaction_log):
        finished_status.append((success, transaction_log))
        
    print("\n--- Running Organizer Backend in Size Partitioning Mode (5MB Limit) ---")
    organize_files_backend(
        source_input=str(test_src),
        destination_input=str(test_dst),
        mode="Copy",  # Copy mode
        is_dry_run=False,
        use_size_partitioning=True,
        partition_limit_value=5.0,
        partition_limit_unit="MB",
        output_callback=log_cb,
        progress_callback=progress_cb,
        finish_callback=finish_cb
    )
    
    success, transaction_log = finished_status[0]
    print(f"\nResult: {'Success' if success else 'Failure'}")
    
    # Verification checks
    print("\n--- Running Verification Checks ---")
    
    # We expect:
    # file_1, file_2 -> Volume_1
    # file_3, file_4 -> Volume_2
    # file_5 -> Volume_3
    # oversize -> Volume_4
    
    # Retrieve active year and month (fallback) to assert correctly
    import datetime
    dt = datetime.datetime.now()
    cur_year = f"{dt.year:04d}"
    cur_month = f"{dt.month:02d}"

    expected_locations = {
        "file_1.dat": test_dst / "Volume_1" / cur_year / cur_month / "file_1.dat",
        "file_2.dat": test_dst / "Volume_1" / cur_year / cur_month / "file_2.dat",
        "file_3.dat": test_dst / "Volume_2" / cur_year / cur_month / "file_3.dat",
        "file_4.dat": test_dst / "Volume_2" / cur_year / cur_month / "file_4.dat",
        "file_5.dat": test_dst / "Volume_3" / cur_year / cur_month / "file_5.dat",
        "oversize.dat": test_dst / "Volume_4" / cur_year / cur_month / "oversize.dat"
    }
    
    all_passed = True
    for filename, expected_path in expected_locations.items():
        exists = expected_path.exists()
        print(f" File {filename} located in {expected_path.parent.name}: {'PASSED' if exists else 'FAILED'}")
        if not exists:
            all_passed = False
            
    if all_passed:
        print("\nALL VOLUME PARTITIONING & OVERSIZE PROTECTION TESTS PASSED!")
    else:
        print("\nSOME VERIFICATION CHECKS FAILED.")
        
    # Reverting via transaction log
    print("\n--- Testing Revert Transaction (Undo) ---")
    reverted_count = 0
    for src, dest, mode in reversed(transaction_log):
        original = Path(src)
        current = Path(dest)
        if current.exists():
            current.unlink() # delete copy
            reverted_count += 1
            
    print(f"Deleted {reverted_count} copied files from destination.")
    # Check that no physical files are left inside test_dst recursive
    remaining_files = [f for f in test_dst.rglob('*') if f.is_file()]
    if len(remaining_files) == 0:
        print("UNDO TRANSACTION RESTORED (CLEANED) FILES CORRECTLY!")
    else:
        print("UNDO TRANSACTION REVERT FAILED.")

if __name__ == "__main__":
    run_tests()
