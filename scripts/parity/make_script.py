#!/usr/bin/env python3
"""Writes the demo script both phones are compared on: the App Store demo data
plus the states it lacks. Usage: make_script.py OUT.json (sample data only)."""
import json, sys
from pathlib import Path

script = json.loads((Path(__file__).parent.parent / "app-store/demo-script.json").read_text())
LONG = "Comparing every train, bus and ferry between Lisbon, Porto and the Azores for spring"
script["chats"].insert(0, {"title": LONG, "turns": [{"match": "every train, bus and ferry", "prompt":
    "Compare every train, bus and ferry between Lisbon, Porto and the Azores for spring, with prices and how long each one takes.",
    "steps": [{"content": "## Short answer\n\nTrain to Porto, then fly.\n\n| Leg | Time | Price |\n|---|---|---|\n| Lisbon to Porto, train | 2 h 50 | €33 |\n| Lisbon to Porto, bus | 3 h 30 | €9 |\n| Porto to Ponta Delgada, flight | 2 h 25 | €61 |\n\n```python\ntotal = 33 + 61\nprint(f\"one way: {total} euros, averylongidentifierthatdoesnotwrap_{total}\")\n```\n\n1. Book the train two weeks ahead.\n2. Keep one spare day for weather.\n\n> Ferries only run between the islands.\n\nMore at [the rail site](https://example.com/rail)."}]}]})
# Sent live by live.py once the app is ready to look: never seeded.
script["parity_live"] = [
    {"title": "Water bill question", "turns": [
        {"match": "late water bill", "prompt": "What happens with a late water bill?", "steps": [{"content": "Usually a small fee after 30 days."}]},
        {"match": "write that down for me", "prompt": "Please write that down for me.", "steps": [{"error": 400}]}]},
    {"title": "Clean up old mockups", "turns": [
        {"match": "which mockups are old", "prompt": "Which mockups are old?", "steps": [{"content": "Everything in `mockups/2025-old`."}]},
        {"match": "clear out the old mockups", "prompt": "Clear out the old mockups.", "steps": [
            {"content": "Sure, removing last year's mockups now.", "tool_calls": [{"name": "terminal", "arguments": {"command": "rm -rf mockups/2025-old"}}]},
            {"content": "Done."}]}]},
    {"title": "Read the whole lease", "turns": [
        {"match": "got my lease", "prompt": "I got my lease today.", "steps": [{"content": "Send it over when you're ready."}]},
        {"match": "go through it line by line", "prompt": "Go through it line by line.", "steps": [
            {"delay": 5, "reasoning": "Read each clause in order.", "content": "Clause by clause:\n\n" + "".join(f"{n}. Clause {n} is standard.\n" for n in range(1, 160))}]}]},
    {"title": "Plant names", "turns": [
        {"match": "a name for my fern", "prompt": "Pick a name for my fern.", "steps": [{"content": "Fernando."}]},
        {"match": "and ten more names", "prompt": "And ten more names?", "steps": [
            {"delay": 4, "content": "Basil, Moss, Ivy, Reed, Sage, Clover, Juniper, Olive, Willow and Aspen. " * 8}]}]},
]
script["replies"] = script.get("replies", []) + script["parity_live"]
Path(sys.argv[1]).write_text(json.dumps(script))
