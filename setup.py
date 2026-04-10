"""
py2app build configuration for WorkLog AI.
Run:  python setup.py py2app
"""
from setuptools import setup

APP = ["app.py"]
DATA_FILES = []
OPTIONS = {
    "argv_emulation": False,
    "emulate_shell_environment": True,
    "plist": {
        "CFBundleName": "WorkLog AI",
        "CFBundleDisplayName": "WorkLog AI",
        "CFBundleIdentifier": "com.worklogai.app",
        "CFBundleVersion": "1.0.0",
        "CFBundleShortVersionString": "1.0",
        # LSUIElement hides the app from the Dock — menubar-only
        "LSUIElement": True,
        "NSScreenCaptureUsageDescription": (
            "WorkLog AI needs screen recording access to take periodic "
            "screenshots for automatic work logging."
        ),
    },
    "packages": [
        "rumps",
        "anthropic",
        "docx",
        "PIL",
        "httpx",
        "certifi",
    ],
    "includes": [
        "docx.oxml",
        "docx.oxml.ns",
        "docx.parts",
        "docx.parts.document",
    ],
}

setup(
    app=APP,
    name="WorkLog AI",
    data_files=DATA_FILES,
    options={"py2app": OPTIONS},
    setup_requires=["py2app"],
)
