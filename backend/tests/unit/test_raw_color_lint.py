"""Lint guard test ensuring zero hardcoded raw hex colors exist in frontend feature code."""

import re
from pathlib import Path
import pytest

HEX_COLOR_PATTERN = re.compile(r'#[0-9a-fA-F]{3,8}\b')

# Files allowed to declare hex values (the token definition and showcase)
EXEMPT_FILES = {
    'tokens.ts',
    'echartsTheme.ts',
    'DesignSystem.tsx', # Displays palette swatches and contrast table
}

def test_no_raw_hex_colors_in_frontend_feature_code():
    frontend_src = Path('frontend/src')
    if not frontend_src.exists():
        frontend_src = Path('../frontend/src')
    assert frontend_src.exists(), "frontend/src must exist"

    violations = []

    for file_path in frontend_src.rglob('*'):
        if not file_path.is_file() or file_path.suffix not in ('.ts', '.tsx'):
            continue
        if file_path.name in EXEMPT_FILES:
            continue

        lines = file_path.read_text(encoding='utf-8').splitlines()
        for line_no, line in enumerate(lines, 1):
            # Skip comments or imports
            stripped = line.strip()
            if stripped.startswith('//') or stripped.startswith('/*') or stripped.startswith('*'):
                continue

            matches = HEX_COLOR_PATTERN.findall(line)
            # Filter out URL hashes or anchor fragments like #page= or #company
            color_matches = [
                m for m in matches 
                if not line.count(f'#{m}') and m not in ('#page', '#company', '#review', '#ingest', '#coverage', '#health', '#design')
            ]
            if color_matches:
                violations.append(f"{file_path}:{line_no}: Found raw hex colors {color_matches} in: {line.strip()}")

    assert not violations, f"Raw color lint guard failed with violations:\n" + "\n".join(violations)

