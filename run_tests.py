#!/usr/bin/env python3
"""
RBAC Test Runner Script

This script sets up the test environment, runs all RBAC test categories,
generates coverage reports, and cleans up test data.

Usage:
    python run_tests.py [options]

Options:
    --category CATEGORY    Run specific test category (unit, integration, security, e2e, all)
    --coverage            Generate coverage report (default: True)
    --verbose             Run tests in verbose mode
    --parallel            Run tests in parallel (where possible)
    --clean-only          Only clean up test data without running tests
    --setup-only          Only set up test environment without running tests
    --no-cleanup          Skip cleanup after tests
    --html-report         Generate HTML coverage report
    --fail-fast           Stop on first test failure
"""

import argparse
import asyncio
import os
import sys
import subprocess
import shutil
from pathlib import Path
from typing import List, Optional, Dict, Any
import tempfile
import sqlite3


class RBACTestRunner:
    """Test runner for RBAC functionality with comprehensive setup and cleanup."""
    
    def __init__(self):
        self.project_root = Path(__file__).parent
        self.test_dir = self.project_root / "tests"
        self.test_db_files = [
            "test_rbac.db",
            "test_rbac.db-shm", 
            "test_rbac.db-wal"
        ]
        self.test_chroma_dir = "test_chroma_db"
        self.coverage_dir = self.project_root / "htmlcov"
        
    def setup_test_environment(self) -> bool:
        """Set up the test environment."""
        print("🔧 Setting up test environment...")
        
        try:
            # Clean up any existing test artifacts
            self.cleanup_test_data()
            
            # Create test directories
            test_dirs = [
                self.test_chroma_dir,
                "uploads/test",
                "logs/test"
            ]
            
            for test_dir in test_dirs:
                test_path = self.project_root / test_dir
                test_path.mkdir(parents=True, exist_ok=True)
                print(f"  ✅ Created test directory: {test_dir}")
            
            # Set test environment variables
            test_env_vars = {
                "ENVIRONMENT": "testing",
                "DATABASE_URL": "sqlite+aiosqlite:///./test_rbac.db",
                "SECRET_KEY": "test-secret-key-for-rbac-testing",
                "CHROMA_PERSIST_DIRECTORY": "./test_chroma_db",
                "LOG_LEVEL": "WARNING",  # Reduce log noise during tests
                "TESTING": "true"
            }
            
            for key, value in test_env_vars.items():
                os.environ[key] = value
                print(f"  ✅ Set environment variable: {key}")
            
            print("✅ Test environment setup completed")
            return True
            
        except Exception as e:
            print(f"❌ Failed to set up test environment: {e}")
            return False
    
    def cleanup_test_data(self) -> bool:
        """Clean up test data and artifacts."""
        print("🧹 Cleaning up test data...")
        
        try:
            # Remove test database files
            for db_file in self.test_db_files:
                db_path = self.project_root / db_file
                if db_path.exists():
                    db_path.unlink()
                    print(f"  ✅ Removed test database: {db_file}")
            
            # Remove test ChromaDB directory
            chroma_path = self.project_root / self.test_chroma_dir
            if chroma_path.exists():
                shutil.rmtree(chroma_path)
                print(f"  ✅ Removed test ChromaDB directory: {self.test_chroma_dir}")
            
            # Remove test upload directories
            test_upload_dirs = [
                "uploads/test",
                "logs/test"
            ]
            
            for upload_dir in test_upload_dirs:
                upload_path = self.project_root / upload_dir
                if upload_path.exists():
                    shutil.rmtree(upload_path)
                    print(f"  ✅ Removed test directory: {upload_dir}")
            
            # Remove pytest cache
            pytest_cache = self.project_root / ".pytest_cache"
            if pytest_cache.exists():
                shutil.rmtree(pytest_cache)
                print("  ✅ Removed pytest cache")
            
            print("✅ Test data cleanup completed")
            return True
            
        except Exception as e:
            print(f"❌ Failed to clean up test data: {e}")
            return False
    
    def check_dependencies(self) -> bool:
        """Check if required test dependencies are installed."""
        print("📦 Checking test dependencies...")
        
        required_packages = [
            "pytest",
            "pytest-asyncio", 
            "pytest-cov",
            "httpx",
            "sqlalchemy",
            "fastapi"
        ]
        
        missing_packages = []
        
        for package in required_packages:
            try:
                __import__(package.replace("-", "_"))
                print(f"  ✅ {package}")
            except ImportError:
                missing_packages.append(package)
                print(f"  ❌ {package} (missing)")
        
        if missing_packages:
            print(f"\n❌ Missing required packages: {', '.join(missing_packages)}")
            print("Install them with: pip install " + " ".join(missing_packages))
            return False
        
        print("✅ All test dependencies are available")
        return True
    
    def run_test_category(
        self, 
        category: str, 
        verbose: bool = False,
        parallel: bool = False,
        fail_fast: bool = False,
        coverage: bool = True
    ) -> bool:
        """Run tests for a specific category."""
        print(f"🧪 Running {category} tests...")
        
        # Define test categories and their paths
        test_categories = {
            "unit": "tests/unit/",
            "integration": "tests/integration/",
            "security": "tests/security/",
            "e2e": "tests/e2e/",
            "all": "tests/"
        }
        
        if category not in test_categories:
            print(f"❌ Unknown test category: {category}")
            return False
        
        test_path = test_categories[category]
        
        # Build pytest command
        cmd = ["python", "-m", "pytest"]
        
        # Add test path
        cmd.append(test_path)
        
        # Add markers for specific categories (except 'all')
        if category != "all":
            cmd.extend(["-m", category])
        
        # Add coverage options
        if coverage:
            cmd.extend([
                "--cov=app",
                "--cov-report=term-missing",
                "--cov-report=html:htmlcov",
                f"--cov-fail-under=80"
            ])
        
        # Add verbosity
        if verbose:
            cmd.append("-v")
        else:
            cmd.append("-q")
        
        # Add parallel execution
        if parallel and category in ["unit", "integration"]:
            try:
                import pytest_xdist
                cmd.extend(["-n", "auto"])
                print("  🚀 Running tests in parallel")
            except ImportError:
                print("  ⚠️ pytest-xdist not available, running sequentially")
        
        # Add fail fast
        if fail_fast:
            cmd.append("-x")
        
        # Add other useful options
        cmd.extend([
            "--tb=short",
            "--strict-markers",
            "--disable-warnings"
        ])
        
        try:
            print(f"  📋 Command: {' '.join(cmd)}")
            result = subprocess.run(
                cmd,
                cwd=self.project_root,
                capture_output=False,
                text=True
            )
            
            if result.returncode == 0:
                print(f"✅ {category.title()} tests passed")
                return True
            else:
                print(f"❌ {category.title()} tests failed (exit code: {result.returncode})")
                return False
                
        except Exception as e:
            print(f"❌ Failed to run {category} tests: {e}")
            return False
    
    def generate_coverage_report(self, html: bool = False) -> bool:
        """Generate coverage report."""
        print("📊 Generating coverage report...")
        
        try:
            # Generate terminal report
            cmd = ["python", "-m", "coverage", "report", "--show-missing"]
            result = subprocess.run(cmd, cwd=self.project_root, capture_output=True, text=True)
            
            if result.returncode == 0:
                print("✅ Coverage report generated")
                print("\n" + "="*50)
                print("COVERAGE REPORT")
                print("="*50)
                print(result.stdout)
                
                # Generate HTML report if requested
                if html:
                    html_cmd = ["python", "-m", "coverage", "html"]
                    html_result = subprocess.run(html_cmd, cwd=self.project_root)
                    
                    if html_result.returncode == 0:
                        print(f"✅ HTML coverage report generated: {self.coverage_dir}/index.html")
                    else:
                        print("⚠️ Failed to generate HTML coverage report")
                
                return True
            else:
                print(f"❌ Failed to generate coverage report: {result.stderr}")
                return False
                
        except Exception as e:
            print(f"❌ Failed to generate coverage report: {e}")
            return False
    
    def run_all_tests(
        self, 
        verbose: bool = False,
        parallel: bool = False,
        fail_fast: bool = False,
        coverage: bool = True,
        html_report: bool = False
    ) -> Dict[str, bool]:
        """Run all test categories in sequence."""
        print("🚀 Running complete RBAC test suite...")
        
        categories = ["unit", "integration", "security", "e2e"]
        results = {}
        
        for category in categories:
            print(f"\n{'='*60}")
            print(f"RUNNING {category.upper()} TESTS")
            print(f"{'='*60}")
            
            success = self.run_test_category(
                category=category,
                verbose=verbose,
                parallel=parallel,
                fail_fast=fail_fast,
                coverage=coverage
            )
            
            results[category] = success
            
            if not success and fail_fast:
                print(f"❌ Stopping test execution due to {category} test failures")
                break
        
        # Generate final coverage report
        if coverage:
            print(f"\n{'='*60}")
            print("GENERATING FINAL COVERAGE REPORT")
            print(f"{'='*60}")
            self.generate_coverage_report(html=html_report)
        
        return results
    
    def print_test_summary(self, results: Dict[str, bool]) -> None:
        """Print a summary of test results."""
        print(f"\n{'='*60}")
        print("RBAC TEST SUITE SUMMARY")
        print(f"{'='*60}")
        
        total_categories = len(results)
        passed_categories = sum(1 for success in results.values() if success)
        
        for category, success in results.items():
            status = "✅ PASSED" if success else "❌ FAILED"
            print(f"  {category.upper():12} {status}")
        
        print(f"\nOverall: {passed_categories}/{total_categories} test categories passed")
        
        if passed_categories == total_categories:
            print("🎉 All RBAC tests passed successfully!")
        else:
            print("⚠️ Some RBAC tests failed. Please review the output above.")
        
        # Print additional information
        print(f"\n📁 Test artifacts:")
        if self.coverage_dir.exists():
            print(f"  Coverage report: {self.coverage_dir}/index.html")
        print(f"  Test logs: Check console output above")
        print(f"  Test database: Cleaned up automatically")


def main():
    """Main entry point for the test runner."""
    parser = argparse.ArgumentParser(
        description="RBAC Test Runner - Comprehensive testing for domain-based access control",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run_tests.py                          # Run all tests with coverage
  python run_tests.py --category unit          # Run only unit tests
  python run_tests.py --verbose --html-report  # Run with verbose output and HTML report
  python run_tests.py --clean-only             # Only clean up test data
  python run_tests.py --setup-only             # Only set up test environment
        """
    )
    
    parser.add_argument(
        "--category",
        choices=["unit", "integration", "security", "e2e", "all"],
        default="all",
        help="Test category to run (default: all)"
    )
    
    parser.add_argument(
        "--coverage",
        action="store_true",
        default=True,
        help="Generate coverage report (default: True)"
    )
    
    parser.add_argument(
        "--no-coverage",
        action="store_true",
        help="Skip coverage report generation"
    )
    
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Run tests in verbose mode"
    )
    
    parser.add_argument(
        "--parallel",
        action="store_true",
        help="Run tests in parallel (where possible)"
    )
    
    parser.add_argument(
        "--clean-only",
        action="store_true",
        help="Only clean up test data without running tests"
    )
    
    parser.add_argument(
        "--setup-only",
        action="store_true",
        help="Only set up test environment without running tests"
    )
    
    parser.add_argument(
        "--no-cleanup",
        action="store_true",
        help="Skip cleanup after tests"
    )
    
    parser.add_argument(
        "--html-report",
        action="store_true",
        help="Generate HTML coverage report"
    )
    
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="Stop on first test failure"
    )
    
    args = parser.parse_args()
    
    # Handle coverage flags
    coverage = args.coverage and not args.no_coverage
    
    # Initialize test runner
    runner = RBACTestRunner()
    
    print("🔒 RBAC Test Suite Runner")
    print("=" * 50)
    
    # Handle special modes
    if args.clean_only:
        success = runner.cleanup_test_data()
        sys.exit(0 if success else 1)
    
    if args.setup_only:
        success = runner.setup_test_environment()
        sys.exit(0 if success else 1)
    
    # Check dependencies
    if not runner.check_dependencies():
        sys.exit(1)
    
    # Set up test environment
    if not runner.setup_test_environment():
        sys.exit(1)
    
    try:
        # Run tests
        if args.category == "all":
            results = runner.run_all_tests(
                verbose=args.verbose,
                parallel=args.parallel,
                fail_fast=args.fail_fast,
                coverage=coverage,
                html_report=args.html_report
            )
            runner.print_test_summary(results)
            
            # Exit with error if any tests failed
            if not all(results.values()):
                sys.exit(1)
        else:
            success = runner.run_test_category(
                category=args.category,
                verbose=args.verbose,
                parallel=args.parallel,
                fail_fast=args.fail_fast,
                coverage=coverage
            )
            
            if coverage and args.html_report:
                runner.generate_coverage_report(html=True)
            
            if not success:
                sys.exit(1)
    
    finally:
        # Clean up unless explicitly disabled
        if not args.no_cleanup:
            runner.cleanup_test_data()
    
    print("\n✅ RBAC test execution completed successfully!")


if __name__ == "__main__":
    main()
