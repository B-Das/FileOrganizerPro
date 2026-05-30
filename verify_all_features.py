import os
import shutil
import time
import datetime
from pathlib import Path
from organize import organize_files_backend, get_file_date, extract_date_patterns

# Setup base and test directories
base_path = Path(r"c:\Users\biraj\Documents\python scripts")
test_src = base_path / "test_source"
test_dst = base_path / "test_dest"

def clean_sandboxes():
    """Wipes out directories to ensure a clean state."""
    for folder in [test_src, test_dst]:
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True, exist_ok=True)

def test_date_extraction_logic():
    print("\n==================================================")
    print("TESTING DATE EXTRACTION UTILITIES")
    print("==================================================")
    clean_sandboxes()
    
    # 1. Test YYYY-MM-DD filename extraction
    f1 = test_src / "2021-04-12_report.pdf"
    f1.write_text("dummy content")
    y, m = get_file_date(f1)
    print(f"YYYY-MM-DD extraction: Got Year={y}, Month={m} (Expected: 2021, 04)")
    assert y == "2021" and m == "04", "YYYY-MM-DD failed"

    # 2. Test DD-MM-YYYY filename extraction
    f2 = test_src / "25_12_2022_gift_list.txt"
    f2.write_text("dummy content")
    y, m = get_file_date(f2)
    print(f"DD-MM-YYYY extraction: Got Year={y}, Month={m} (Expected: 2022, 12)")
    assert y == "2022" and m == "12", "DD-MM-YYYY failed"

    # 3. Test YYYY-MM filename extraction
    f3 = test_src / "2020-09_archive.zip"
    f3.write_text("dummy content")
    y, m = get_file_date(f3)
    print(f"YYYY-MM extraction: Got Year={y}, Month={m} (Expected: 2020, 09)")
    assert y == "2020" and m == "09", "YYYY-MM failed"

    # 4. Test OS Metadata Fallback extraction
    f4 = test_src / "plain_photo.jpg"
    f4.write_text("dummy content")
    mock_dt = datetime.datetime(2018, 7, 19, 14, 30).timestamp()
    os.utime(f4, (mock_dt, mock_dt))
    y, m = get_file_date(f4)
    print(f"OS fallback extraction: Got Year={y}, Month={m} (Expected: 2018, 07)")
    assert y == "2018" and m == "07", "OS fallback extraction failed"

    print("[SUCCESS] Date extraction tests passed!")

def test_dry_run_vs_actual_copy():
    print("\n==================================================")
    print("TESTING DRY RUN VS ACTUAL COPY OPERATION")
    print("==================================================")
    clean_sandboxes()
    
    # Populate test files
    f1 = test_src / "2024-01-10_invoice.pdf"
    f1.write_text("Invoice info")
    f2 = test_src / "2025-05-20_receipt.txt"
    f2.write_text("Receipt info")
    
    logs = []
    def log_cb(msg):
        logs.append(msg)
        
    finished_status = []
    def finish_cb(success, transaction_log):
        finished_status.append((success, transaction_log))
        
    # --- PHASE 1: DRY RUN (Copy Mode) ---
    print("Running Dry Run Copy...")
    organize_files_backend(
        source_input=str(test_src),
        destination_input=str(test_dst),
        mode="Copy",
        is_dry_run=True,
        use_size_partitioning=False,
        partition_limit_value=0.0,
        partition_limit_unit="MB",
        output_callback=log_cb,
        progress_callback=lambda c, t: None,
        finish_callback=finish_cb
    )
    
    success, tx_log = finished_status[0]
    assert success, "Dry run failed"
    print(f"Dry Run returned {len(tx_log)} virtual transactions.")
    
    # Assert no files were physically copied and source files still exist
    assert f1.exists() and f2.exists(), "Source files vanished during dry run"
    dest_files = [f for f in test_dst.rglob("*") if f.is_file()]
    assert len(dest_files) == 0, "Files were physically copied during Dry Run!"
    print("[SUCCESS] Dry Run successfully verified (no files modified).")
    
    # --- PHASE 2: ACTUAL COPY ---
    print("Running Actual Copy...")
    logs.clear()
    finished_status.clear()
    organize_files_backend(
        source_input=str(test_src),
        destination_input=str(test_dst),
        mode="Copy",
        is_dry_run=False,
        use_size_partitioning=False,
        partition_limit_value=0.0,
        partition_limit_unit="MB",
        output_callback=log_cb,
        progress_callback=lambda c, t: None,
        finish_callback=finish_cb
    )
    
    success, tx_log = finished_status[0]
    assert success, "Actual copy failed"
    
    # Assert files exist in destination
    cf1 = test_dst / "2024" / "01" / "2024-01-10_invoice.pdf"
    cf2 = test_dst / "2025" / "05" / "2025-05-20_receipt.txt"
    assert cf1.exists() and cf2.exists(), "Actual copy files are missing from destination"
    assert f1.exists() and f2.exists(), "Source files were deleted in copy mode!"
    print("[SUCCESS] Actual Copy verified (files copied correctly, sources preserved).")

def test_dry_run_vs_actual_move_with_duplicate_resolution():
    print("\n==================================================")
    print("TESTING ACTUAL MOVE AND DUPLICATE RESOLUTION")
    print("==================================================")
    clean_sandboxes()
    
    # Create two duplicate files that resolve to the same date subfolder
    sub_folder1 = test_src / "sub1"
    sub_folder1.mkdir()
    sub_folder2 = test_src / "sub2"
    sub_folder2.mkdir()
    
    dup1 = sub_folder1 / "2024-02-14_photo.png"
    dup1.write_text("Photo content A")
    
    dup2 = sub_folder2 / "2024-02-14_photo.png"
    dup2.write_text("Photo content B")
    
    logs = []
    def log_cb(msg):
        logs.append(msg)
        
    finished_status = []
    def finish_cb(success, transaction_log):
        finished_status.append((success, transaction_log))
        
    # Run Move with duplicates
    print("Running Move operations...")
    organize_files_backend(
        source_input=str(test_src),
        destination_input=str(test_dst),
        mode="Move",
        is_dry_run=False,
        use_size_partitioning=False,
        partition_limit_value=0.0,
        partition_limit_unit="MB",
        output_callback=log_cb,
        progress_callback=lambda c, t: None,
        finish_callback=finish_cb
    )
    
    success, tx_log = finished_status[0]
    assert success, "Move failed"
    
    # Sources should be deleted because it is MOVE mode
    assert not dup1.exists() and not dup2.exists(), "Source files were not deleted in Move mode"
    
    # Destination should contain the first photo and the second photo with a suffix
    dest_photo1 = test_dst / "2024" / "02" / "2024-02-14_photo.png"
    dest_photo2 = test_dst / "2024" / "02" / "2024-02-14_photo_1.png"
    
    assert dest_photo1.exists() and dest_photo2.exists(), "Destination duplicate paths do not exist"
    assert dest_photo1.read_text() == "Photo content A", "First duplicate file corrupted"
    assert dest_photo2.read_text() == "Photo content B", "Second duplicate file suffix resolution failed"
    print("[SUCCESS] Move with duplicate suffix resolution verified successfully.")

def test_size_partitioning_and_oversize_protection():
    print("\n==================================================")
    print("TESTING SIZE PARTITIONING & OVERSIZE ISOLATION")
    print("==================================================")
    clean_sandboxes()
    
    # Create 4 files, each exactly 1 MB, plus one 3.5 MB file (oversize for a 3MB cap)
    
    f1 = test_src / "2026-03-01_file1.dat"
    f1.write_text("A" * 1024 * 1024) # 1 MB
    
    f2 = test_src / "2026-03-02_file2.dat"
    f2.write_text("B" * 1024 * 1024) # 1 MB
    
    f3 = test_src / "2026-03-03_file3.dat"
    f3.write_text("C" * 1024 * 1024) # 1 MB
    
    f4 = test_src / "2026-03-04_file4.dat"
    f4.write_text("D" * 1024 * 1024) # 1 MB
    
    # This file exceeds the 3 MB cap entirely
    f_huge = test_src / "2026-03-05_huge.dat"
    f_huge.write_text("H" * int(3.5 * 1024 * 1024)) # 3.5 MB
    
    # Force oldest_doc to be oldest via OS timestamp modification fallback (Year 2010)
    f_old = test_src / "oldest_doc.txt"
    f_old.write_text("O" * 1024 * 1024) # 1 MB
    mock_dt = datetime.datetime(2010, 5, 20, 10, 0).timestamp()
    os.utime(f_old, (mock_dt, mock_dt))
    
    # We have six files total.
    # Chronological sort order should be:
    # 1. oldest_doc.txt (2010-05) - 1MB
    # 2. file1.dat (2026-03) - 1MB
    # 3. file2.dat (2026-03) - 1MB
    # 4. file3.dat (2026-03) - 1MB
    # 5. file4.dat (2026-03) - 1MB
    # 6. huge.dat (2026-03) - 3.5MB
    
    # Expected Volume Distribution (3MB Partition Limit):
    # - Volume 1: oldest_doc (1MB), file1 (1MB), file2 (1MB). Cumulative = 3MB. Fits perfectly!
    # - Volume 2: file3 (1MB), file4 (1MB). Cumulative = 2MB. (file5/huge exceeds, and huge is oversize)
    # - Volume 3 (Isolated Volume): huge (3.5MB) due to oversize protection!
    
    logs = []
    def log_cb(msg):
        # Strip emoji
        msg_clean = msg
        for emoji, rep in [("❌", "ERR"), ("📁", "DIR"), ("🔍", "DRY"), ("✅", "OK"), ("📦", "PART"), ("⚠️", "WARN")]:
            msg_clean = msg_clean.replace(emoji, rep)
        msg_clean = msg_clean.encode('ascii', errors='ignore').decode('ascii')
        logs.append(msg_clean)
        
    finished_status = []
    def finish_cb(success, transaction_log):
        finished_status.append((success, transaction_log))
        
    print("Running Size Partitioning Sort...")
    organize_files_backend(
        source_input=str(test_src),
        destination_input=str(test_dst),
        mode="Copy",
        is_dry_run=False,
        use_size_partitioning=True,
        partition_limit_value=3.0,
        partition_limit_unit="MB",
        output_callback=log_cb,
        progress_callback=lambda c, t: None,
        finish_callback=finish_cb
    )
    
    success, tx_log = finished_status[0]
    assert success, "Size partitioning failed"
    
    # Verify file paths in destination
    # Volume 1:
    v1_old = test_dst / "Volume_1" / "2010" / "05" / "oldest_doc.txt"
    v1_f1 = test_dst / "Volume_1" / "2026" / "03" / "2026-03-01_file1.dat"
    v1_f2 = test_dst / "Volume_1" / "2026" / "03" / "2026-03-02_file2.dat"
    
    # Volume 2:
    v2_f3 = test_dst / "Volume_2" / "2026" / "03" / "2026-03-03_file3.dat"
    v2_f4 = test_dst / "Volume_2" / "2026" / "03" / "2026-03-04_file4.dat"
    
    # Volume 3:
    v3_huge = test_dst / "Volume_3" / "2026" / "03" / "2026-03-05_huge.dat"
    
    assert v1_old.exists(), "oldest_doc.txt not in Volume_1"
    assert v1_f1.exists(), "file1.dat not in Volume_1"
    assert v1_f2.exists(), "file2.dat not in Volume_1"
    assert v2_f3.exists(), "file3.dat not in Volume_2"
    assert v2_f4.exists(), "file4.dat not in Volume_2"
    assert v3_huge.exists(), "huge.dat not in Volume_3 (oversize protection failed)"
    
    print("[SUCCESS] Size Partitioning & Oversize Protection verified successfully!")

def test_undo_revert_transactions():
    print("\n==================================================")
    print("TESTING TRANSACTION REVERT (UNDO) LOGIC")
    print("==================================================")
    clean_sandboxes()
    
    # Create test source files
    f1 = test_src / "2024-05-01_invoice.pdf"
    f1.write_text("Invoice content")
    f2 = test_src / "2025-06-02_receipt.txt"
    f2.write_text("Receipt content")
    
    finished_status = []
    def finish_cb(success, transaction_log):
        finished_status.append((success, transaction_log))
        
    # --- Undo Move Test ---
    print("Running Move transaction...")
    organize_files_backend(
        source_input=str(test_src),
        destination_input=str(test_dst),
        mode="Move",
        is_dry_run=False,
        use_size_partitioning=False,
        partition_limit_value=0.0,
        partition_limit_unit="MB",
        output_callback=lambda msg: None,
        progress_callback=lambda c, t: None,
        finish_callback=finish_cb
    )
    
    success, tx_log = finished_status[0]
    assert success, "Move failed"
    
    # Check that source is empty and dest has files
    assert not f1.exists() and not f2.exists()
    dest_f1 = test_dst / "2024" / "05" / "2024-05-01_invoice.pdf"
    dest_f2 = test_dst / "2025" / "06" / "2025-06-02_receipt.txt"
    assert dest_f1.exists() and dest_f2.exists()
    
    # Trigger Revert Undo exactly like GUI's trigger_undo logic
    print("Undoing Move transaction...")
    reverted_count = 0
    for src, dest, mode in reversed(tx_log):
        original_path = Path(src)
        current_path = Path(dest)
        if mode == "Move":
            if current_path.exists():
                original_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(current_path), str(original_path))
                reverted_count += 1
                
    print(f"Reverted {reverted_count}/{len(tx_log)} files back to source.")
    assert f1.exists() and f2.exists(), "Files were not restored to source!"
    assert not dest_f1.exists() and not dest_f2.exists(), "Files still remain in destination!"
    print("[SUCCESS] Undo transaction restored files to original state successfully.")

def test_error_resilience():
    print("\n==================================================")
    print("TESTING ERROR HANDLING & ROBUSTNESS")
    print("==================================================")
    
    # 1. Non-existent source
    print("Testing non-existent source directory...")
    finished_status = []
    def finish_cb(success, transaction_log):
        finished_status.append((success, transaction_log))
        
    organize_files_backend(
        source_input="c:\\non_existent_folder_xyz_12345",
        destination_input=str(test_dst),
        mode="Move",
        is_dry_run=False,
        use_size_partitioning=False,
        partition_limit_value=0.0,
        partition_limit_unit="MB",
        output_callback=lambda msg: None,
        progress_callback=lambda c, t: None,
        finish_callback=finish_cb
    )
    success, tx_log = finished_status[0]
    assert not success, "Should fail when source does not exist"
    
    # 2. Source is a file, not a directory
    print("Testing source is a file...")
    finished_status.clear()
    dummy_file = test_src / "dummy.txt"
    dummy_file.write_text("Hello")
    
    organize_files_backend(
        source_input=str(dummy_file),
        destination_input=str(test_dst),
        mode="Move",
        is_dry_run=False,
        use_size_partitioning=False,
        partition_limit_value=0.0,
        partition_limit_unit="MB",
        output_callback=lambda msg: None,
        progress_callback=lambda c, t: None,
        finish_callback=finish_cb
    )
    success, tx_log = finished_status[0]
    assert not success, "Should fail when source is not a directory"
    
    # 3. Empty source directory
    print("Testing empty source directory...")
    clean_sandboxes()
    finished_status.clear()
    logs = []
    organize_files_backend(
        source_input=str(test_src),
        destination_input=str(test_dst),
        mode="Move",
        is_dry_run=False,
        use_size_partitioning=False,
        partition_limit_value=0.0,
        partition_limit_unit="MB",
        output_callback=lambda msg: logs.append(msg),
        progress_callback=lambda c, t: None,
        finish_callback=finish_cb
    )
    success, tx_log = finished_status[0]
    assert success, "Empty source should return success"
    assert len(tx_log) == 0, "No transactions should be generated for empty source"
    print("[SUCCESS] Error resilience checks passed!")

def run_all_tests():
    start_time = time.time()
    print("==================================================")
    print("BULLETPROOF FILE ORGANIZER PRO FULL-SCALE TEST SUITE")
    print("==================================================")
    
    try:
        test_date_extraction_logic()
        test_dry_run_vs_actual_copy()
        test_dry_run_vs_actual_move_with_duplicate_resolution()
        test_size_partitioning_and_oversize_protection()
        test_undo_revert_transactions()
        test_error_resilience()
        
        print("\n==================================================")
        print(f"SUCCESS: ALL TEST CASES PASSED IN {time.time() - start_time:.2f}s!")
        print("==================================================")
    except AssertionError as e:
        print("\n==================================================")
        print(f"TEST SUITE FAILURE: {e}")
        print("==================================================")
        raise

if __name__ == "__main__":
    run_all_tests()
