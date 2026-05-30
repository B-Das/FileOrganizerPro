import os
import shutil
import time
from pathlib import Path
import datetime
from organize import organize_files_backend

# Setup paths
base_path = Path(r"c:\Users\biraj\Documents\python scripts")
test_src = base_path / "test_source"
test_dst = base_path / "test_dest"

def clean_sandboxes():
    """Wipes out directories to ensure a clean state."""
    for folder in [test_src, test_dst]:
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True, exist_ok=True)

def populate_test_files():
    """Populates the source sandbox with files representing various test cases."""
    clean_sandboxes()
    
    # 1. YYYY-MM-DD Regex File
    f1 = test_src / "2024-11-05_receipt.txt"
    f1.write_text("Receipt content 2024")
    
    # 2. DD-MM-YYYY Regex File
    f2 = test_src / "30_08_2025_invoice.txt"
    f2.write_text("Invoice content 2025")
    
    # 3. File with no date in filename (OS timestamp fallback test)
    f3 = test_src / "plain_document.txt"
    f3.write_text("Document metadata fallback content")
    mock_dt = datetime.datetime(2023, 6, 15, 12, 0).timestamp()
    os.utime(f3, (mock_dt, mock_dt))

    print("[SUCCESS] Sandbox populated with test files.")

def run_dry_run_test():
    populate_test_files()
    
    logs = []
    def log_cb(msg):
        msg_clean = msg.replace("❌", "ERR").replace("📁", "DIR").replace("🔍", "DRY").replace("✅", "OK")
        logs.append(msg_clean)
        print(f" LOG: {msg_clean}")
        
    def progress_cb(current, total):
        print(f" Progress: {current}/{total}")
        
    finished_status = []
    def finish_cb(success, transaction_log):
        finished_status.append((success, transaction_log))
        
    print("\n--- Running Organizer Backend in DRY RUN Mode ---")
    organize_files_backend(
        source_input=str(test_src),
        destination_input=str(test_dst),
        mode="Move",
        is_dry_run=True,
        output_callback=log_cb,
        progress_callback=progress_cb,
        finish_callback=finish_cb
    )
    
    success, transaction_log = finished_status[0]
    print(f"\nResult: {'Success' if success else 'Failure'}")
    print(f"Transaction Log: {transaction_log}")
    
    # Verification checks for dry run
    print("\n--- Running Dry Run Verification Checks ---")
    
    # In a dry run, source files must STILL exist
    src_f1 = test_src / "2024-11-05_receipt.txt"
    src_f2 = test_src / "30_08_2025_invoice.txt"
    src_f3 = test_src / "plain_document.txt"
    
    # In a dry run, destination files must NOT exist
    dest_f1 = test_dst / "2024" / "11" / "2024-11-05_receipt.txt"
    dest_f2 = test_dst / "2025" / "08" / "30_08_2025_invoice.txt"
    dest_f3 = test_dst / "2023" / "06" / "plain_document.txt"
    
    all_passed = True
    
    # Check that source files still exist
    for path in [src_f1, src_f2, src_f3]:
        exists = path.exists()
        print(f" Source File {path.name} exists: {exists} (Expected: True)")
        if not exists:
            all_passed = False
            
    # Check that destination files do NOT exist
    for path in [dest_f1, dest_f2, dest_f3]:
        exists = path.exists()
        print(f" Destination File {path.name} exists: {exists} (Expected: False)")
        if exists:
            all_passed = False
            
    if all_passed:
        print("\nALL DRY RUN VERIFICATION CHECKS PASSED!")
    else:
        print("\nSOME DRY RUN VERIFICATION CHECKS FAILED.")

if __name__ == "__main__":
    run_dry_run_test()
