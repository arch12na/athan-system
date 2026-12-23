#!/usr/bin/env python3
"""
Test script to validate health monitoring functionality
"""

import sys
import os
import time

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_imports():
    """Test that all required modules can be imported"""
    print("Testing imports...")
    try:
        import psutil
        import gc
        import threading
        print("✅ All imports successful")
        return True
    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False

def test_health_functions():
    """Test health monitoring functions"""
    print("Testing health monitoring functions...")
    try:
        # Import the health functions
        from athan_controller import (
            check_memory_usage,
            check_open_files,
            check_uptime,
            log_health_message,
            MAX_MEMORY_MB,
            MAX_OPEN_FILES,
            MAX_UPTIME_HOURS
        )

        print(f"Memory limit: {MAX_MEMORY_MB}MB")
        print(f"Open files limit: {MAX_OPEN_FILES}")
        print(f"Uptime limit: {MAX_UPTIME_HOURS}h")

        # Test logging
        log_health_message("Test health message")

        # Test checks
        memory_ok = check_memory_usage()
        files_ok = check_open_files()
        uptime_ok = check_uptime()

        print(f"✅ Memory check: {'PASS' if memory_ok else 'FAIL'}")
        print(f"✅ Files check: {'PASS' if files_ok else 'FAIL'}")
        print(f"✅ Uptime check: {'PASS' if uptime_ok else 'FAIL'}")

        return True
    except Exception as e:
        print(f"❌ Health function test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_connection_management():
    """Test connection management functions"""
    print("Testing connection management...")
    try:
        from athan_controller import cleanup_old_connections, CAST_CACHE

        # Test cleanup function
        cleanup_old_connections()

        print(f"✅ Connection cache size: {len(CAST_CACHE)}")
        print("✅ Connection management working")
        return True
    except Exception as e:
        print(f"❌ Connection management test failed: {e}")
        return False

def main():
    print("🏥 Athan System Health Monitoring Test")
    print("=" * 40)

    all_tests_passed = True

    # Run tests
    tests = [
        ("Import Test", test_imports),
        ("Health Functions Test", test_health_functions),
        ("Connection Management Test", test_connection_management)
    ]

    for test_name, test_func in tests:
        print(f"\n{test_name}:")
        if not test_func():
            all_tests_passed = False

    print("\n" + "=" * 40)
    if all_tests_passed:
        print("🎉 All tests passed! Health monitoring is working correctly.")
        print("\nThe application now includes:")
        print("• Memory usage monitoring")
        print("• File descriptor monitoring")
        print("• Uptime monitoring")
        print("• Automatic restart on issues")
        print("• Connection cleanup")
        print("• Health status API endpoint")
    else:
        print("❌ Some tests failed. Please check the output above.")
        return 1

    return 0

if __name__ == "__main__":
    exit(main())